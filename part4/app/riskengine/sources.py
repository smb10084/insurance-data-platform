"""Source specifications: how each bronze folder is parsed, validated and conformed to CountyMeasure rows.

Adding a new public release only needs a spec here (folder -> columns -> measures); no pipeline code changes.
"""
import re
import pandas as pd

# column -> (MeasureCode, scale). CHR publishes shares as proportions; the warehouse stores percent (x100), as in Part II.
CHR_FULL = {"pct_age65plus": ("CHR_AGE65", 100), "pct_rural": ("CHR_RURAL", 100), "median_hh_income": ("CHR_INCOME", 1),
            "pct_child_poverty": ("CHR_CHILD_POVERTY", 100), "pct_uninsured": ("CHR_UNINSURED", 100), "pm25_air_pollution": ("CHR_PM25", 1),
            "food_env_index": ("CHR_FOOD_ENV", 1), "pct_food_insecure": ("CHR_FOOD_INSECURE", 100), "pct_exercise_access": ("CHR_EXERCISE_ACCESS", 100),
            "life_expectancy": ("CHR_LIFE_EXP", 1)}
PLACES = {"chd_crudeprev": "PLACES_CHD", "stroke_crudeprev": "PLACES_STROKE", "diabetes_crudeprev": "PLACES_DIABETES",
          "cancer_crudeprev": "PLACES_CANCER", "highchol_crudeprev": "PLACES_HIGHCHOL", "obesity_crudeprev": "PLACES_OBESITY",
          "copd_crudeprev": "PLACES_COPD", "casthma_crudeprev": "PLACES_ASTHMA", "bphigh_crudeprev": "PLACES_BPHIGH",
          "csmoking_crudeprev": "PLACES_SMOKING", "binge_crudeprev": "PLACES_BINGE", "lpa_crudeprev": "PLACES_LPA",
          "sleep_crudeprev": "PLACES_SLEEP", "depression_crudeprev": "PLACES_DEPRESSION"}

SPECS = {
    # County Health Rankings supplemental release (raw CHR variable codes)
    "chr_supp": dict(source_code="CHR_SUPP", kind="county_measures", fips="fipscode", release_col="supplement",
                     columns={"v085_rawvalue": ("CHR_UNINSURED", 100), "v133_rawvalue": ("CHR_FOOD_ENV", 1), "v139_rawvalue": ("CHR_FOOD_INSECURE", 100)},
                     ranges={"v085_rawvalue": (0, 1), "v133_rawvalue": (0, 10), "v139_rawvalue": (0, 1)}),
    "chr": dict(source_code="CHR", kind="county_measures", fips="county_fips", release_col=None,
                columns=CHR_FULL, ranges={c: ((0, 1) if s == 100 else (0, 1e7)) for c, (m, s) in CHR_FULL.items()}),
    "cdc_places": dict(source_code="CDC_PLACES", kind="county_measures", fips="countyfips", release_col=None,
                       columns={c: (m, 1) for c, m in PLACES.items()}, ranges={c: (0, 100) for c in PLACES}),
    "ins_aps": dict(source_code="INS_APS", kind="documents"),
    # coded APS feed: statements + codes.csv (ICD-10 per statement) = labelled unstructured data; re-trains the text model
    "ins_aps_coded": dict(source_code="INS_APS_CODE", kind="coded_documents"),
}


BLOCKING_RULES = ["required_columns_present", "fips_is_known_county", "no_duplicate_county", "covers_all_counties",
                  "values_within_published_range", "release_newer_than_current"]


def period_of(spec, df, filename):
    """Release year of a file: the release column if the publisher provides one, otherwise the year in the file name."""
    if spec.get("release_col") and spec["release_col"] in df:
        return int(str(df[spec["release_col"]].dropna().iloc[0])[:4])
    m = re.search(r"(20\d\d)", filename)
    return int(m.group(1)) if m else None


def read(spec, path):
    df = pd.read_csv(path, dtype={spec["fips"]: str})
    df[spec["fips"]] = df[spec["fips"]].str.zfill(5)
    return df


def validate(spec, df, known_fips, current_period):
    """Data-quality rules. Returns [(rule, failed_records, blocking)]. A blocking failure stops the pipeline."""
    cols = list(spec["columns"])
    present = [c for c in cols if c in df.columns]
    out = [("required_columns_present", len(cols) - len(present), True)]
    if len(present) < len(cols):
        return out
    f = df[spec["fips"]]
    out.append(("fips_is_known_county", int((~f.isin(known_fips)).sum()), True))
    out.append(("no_duplicate_county", int(f.duplicated().sum()), True))
    out.append(("covers_all_counties", len(set(known_fips) - set(f)), True))
    bad_range = 0
    for c, (lo, hi) in spec["ranges"].items():
        v = pd.to_numeric(df[c], errors="coerce")
        bad_range += int(((v < lo) | (v > hi)).sum())
    out.append(("values_within_published_range", bad_range, True))
    out.append(("missing_values_kept_prior_period", int(sum(pd.to_numeric(df[c], errors="coerce").isna().sum() for c in cols)), False))
    newer = 0 if current_period is None else int(period_of(spec, df, "") is not None and period_of(spec, df, "") <= current_period)
    out.append(("release_newer_than_current", newer, True))
    return out


def conform(spec, df, period):
    """Long format rows (county_fips, measure_code, period_year, value); missing values are not loaded (prior period stays current)."""
    rows = []
    for col, (measure, scale) in spec["columns"].items():
        v = pd.to_numeric(df[col], errors="coerce")
        for fips, val in zip(df[spec["fips"]], v):
            if pd.notna(val):
                rows.append((fips, measure, period, round(float(val) * scale, 4)))
    return pd.DataFrame(rows, columns=["county_fips", "measure_code", "period_year", "value"])
