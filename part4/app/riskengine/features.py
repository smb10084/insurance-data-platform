"""Gold-zone feature snapshot built from the warehouse (CountyMeasure), latest release per county and measure."""
import numpy as np
import pandas as pd
from core.models import CountyMeasure, GeoCounty


def county_frame():
    return pd.DataFrame.from_records(GeoCounty.objects.values_list("county_fips", "state_code", "county_name", "population"),
                                     columns=["county_fips", "state", "county_name", "population"])


def snapshot(as_of_period=None):
    """Wide table, one row per county. ORM: one query, only the needed columns (values_list), no model instances."""
    qs = CountyMeasure.objects.all()
    if as_of_period is not None:
        qs = qs.filter(period_year__lte=as_of_period)
    long = pd.DataFrame.from_records(qs.values_list("county_id", "measure_id", "period_year", "value"),
                                     columns=["county_fips", "measure_code", "period_year", "value"])
    long["value"] = long["value"].astype(float)
    latest = long.sort_values("period_year").drop_duplicates(["county_fips", "measure_code"], keep="last")
    wide = latest.pivot(index="county_fips", columns="measure_code", values="value").reset_index()
    periods = latest.groupby("measure_code")["period_year"].max().to_dict()
    df = county_frame().merge(wide, on="county_fips", how="left")
    return df, periods


def psi(base, cur, bins=10):
    """Population Stability Index with decile bins of the baseline distribution."""
    base, cur = np.asarray(base, float), np.asarray(cur, float)
    base, cur = base[~np.isnan(base)], cur[~np.isnan(cur)]
    edges = np.unique(np.quantile(base, np.linspace(0, 1, bins + 1)))
    if len(edges) < 3:
        return 0.0
    edges[0], edges[-1] = -np.inf, np.inf
    b = np.histogram(base, edges)[0] / len(base)
    c = np.histogram(cur, edges)[0] / len(cur)
    b, c = np.clip(b, 1e-4, None), np.clip(c, 1e-4, None)
    return float(np.sum((c - b) * np.log(c / b)))
