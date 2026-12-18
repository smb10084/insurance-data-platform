"""Small data lake for chronic-disease forecasting (Project Part II).
Zones mirror Azure Data Lake Storage Gen2 containers: bronze (raw, immutable) -> silver (cleaned, conformed) -> gold (curated, model-ready).
Real public data: CDC PLACES 2024, County Health Rankings 2025, PubMed metadata. Internal insurer data (physician statements,
wearable feeds) cannot be public, so a small, clearly labelled SYNTHETIC sample is generated for the case-study customers."""
import csv, json, hashlib, os, re, shutil, statistics, random
from datetime import date, timedelta, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
LAKE = os.path.join(os.path.dirname(HERE), "lake")
RAW = os.path.join(HERE, "raw")
ACCOUNT = "insdatalake"                       # ADLS Gen2 account name used in URIs (see azure/main.bicep)
INGEST = "2026-11-18"
RUN_AT = "2026-11-18T21:30:00"
uri = lambda zone, rel: f"abfss://{zone}@{ACCOUNT}.dfs.core.windows.net/{rel}"
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()

shutil.rmtree(LAKE, ignore_errors=True)
for z in ("bronze", "silver", "gold", "_catalog"):
    os.makedirs(os.path.join(LAKE, z), exist_ok=True)

SOURCES = [
    dict(SourceCode="CDC_PLACES", SourceName="PLACES: County Data (GIS Friendly Format), 2024 release", Publisher="CDC, Division of Population Health",
         AccessURL="https://data.cdc.gov/resource/i46a-9kgh", License="Public domain (US Government work)", RefreshCadence="ANNUAL", Classification="PUBLIC", DataSteward="Actuarial Data Office"),
    dict(SourceCode="CHR", SourceName="County Health Rankings & Roadmaps analytic data, 2025 release (v3)", Publisher="University of Wisconsin Population Health Institute",
         AccessURL="https://www.countyhealthrankings.org/sites/default/files/media/document/analytic_data2025_v3.csv", License="Free use with attribution", RefreshCadence="ANNUAL", Classification="PUBLIC", DataSteward="Actuarial Data Office"),
    dict(SourceCode="PUBMED", SourceName="PubMed bibliographic metadata (E-utilities)", Publisher="National Library of Medicine (NIH)",
         AccessURL="https://eutils.ncbi.nlm.nih.gov/entrez/eutils/", License="NLM terms; metadata only (no abstracts stored)", RefreshCadence="MONTHLY", Classification="PUBLIC", DataSteward="Product Research"),
    dict(SourceCode="HUD_ZIP", SourceName="HUD-USPS ZIP-County crosswalk (case-study ZIPs only)", Publisher="US Dept. of Housing and Urban Development",
         AccessURL="https://www.huduser.gov/portal/datasets/usps_crosswalk.html", License="Public; API token required for full file", RefreshCadence="ANNUAL", Classification="PUBLIC", DataSteward="Enterprise Data Office"),
    dict(SourceCode="INS_APS", SourceName="Attending physician statements and underwriting notes (SYNTHETIC sample)", Publisher="Insurer - Underwriting",
         AccessURL="internal://underwriting/aps", License="Internal - HIPAA PHI", RefreshCadence="DAILY", Classification="PHI", DataSteward="Chief Underwriter"),
    dict(SourceCode="INS_WELL", SourceName="Wellness-program wearable feeds (SYNTHETIC sample)", Publisher="Insurer - Wellness Program",
         AccessURL="internal://wellness/feeds", License="Internal - consent-based", RefreshCadence="DAILY", Classification="PHI", DataSteward="Wellness Program Owner"),
]
ASSETS, LINEAGE, DQ, DOCS = [], [], [], []
def register(source, zone, path, fmt, records, schema=None):
    aid = len(ASSETS) + 1
    rel = os.path.relpath(path, os.path.join(LAKE, zone.lower())).replace(os.sep, "/")
    ASSETS.append(dict(AssetID=aid, SourceCode=source, Zone=zone, StorageURI=uri(zone.lower(), rel), LocalPath=os.path.relpath(path, HERE),
                       FileFormat=fmt, IngestedAt=RUN_AT, RecordCount=records, ByteSize=os.path.getsize(path), ContentSHA256=sha(path), SchemaJSON=schema))
    return aid
def dq(aid, rule, failed):
    DQ.append(dict(AssetID=aid, RuleName=rule, CheckedAt=RUN_AT, Passed=int(failed == 0), FailedRecords=failed))
def schema_of(rows):
    return {k: ("number" if all(re.fullmatch(r"-?\d+(\.\d+)?", r[k] or "0") for r in rows) else "string") for k in rows[0]}

# ============ BRONZE: land raw files unchanged ============
def land(source, fname, fmt):
    d = os.path.join(LAKE, "bronze", source.lower(), f"ingest_date={INGEST}"); os.makedirs(d, exist_ok=True)
    p = os.path.join(d, fname); shutil.copy(os.path.join(RAW, fname), p); return p
p_places = land("CDC_PLACES", "PLACES_County_2024_GA_AL_FL_NJ_NY.csv", "CSV")
p_chr = land("CHR", "CHR_2025_county_GA_AL_FL_NJ_NY.csv", "CSV")
p_pub = land("PUBMED", "pubmed_chronic_disease_literature.jsonl", "JSONL")
places = list(csv.DictReader(open(p_places))); chr_ = list(csv.DictReader(open(p_chr))); pubs = [json.loads(l) for l in open(p_pub)]
a_places = register("CDC_PLACES", "BRONZE", p_places, "CSV", len(places), schema_of(places))
a_chr = register("CHR", "BRONZE", p_chr, "CSV", len(chr_), schema_of(chr_))
a_pub = register("PUBMED", "BRONZE", p_pub, "JSONL", len(pubs), {"pmid": "string", "condition": "string", "title": "string", "mesh": "array"})

# HUD crosswalk for the case-study ZIPs (illustrative ratios; the full HUD file is loaded in Azure with an API token)
zipdir = os.path.join(LAKE, "bronze", "hud_zip", f"ingest_date={INGEST}"); os.makedirs(zipdir, exist_ok=True)
ZIPS = [("31904", "Columbus", "GA", "13215", 1.0), ("31909", "Columbus", "GA", "13215", 1.0), ("31901", "Columbus", "GA", "13215", 1.0),
        ("35203", "Birmingham", "AL", "01073", 1.0), ("32803", "Orlando", "FL", "12095", 1.0), ("07302", "Jersey City", "NJ", "34017", 1.0),
        ("08817", "Edison", "NJ", "34023", 1.0), ("12345", "Schenectady", "NY", "36093", 1.0), ("10577", "Purchase", "NY", "36119", 1.0)]
p_zip = os.path.join(zipdir, "zip_county_case_zips.csv")
with open(p_zip, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["zip", "usps_city", "state", "county_fips", "res_ratio"]); w.writerows(ZIPS)
a_zip = register("HUD_ZIP", "BRONZE", p_zip, "CSV", len(ZIPS))

# Synthetic internal documents (clearly labelled) for case-study customers from Part I
APS = [  # (doc key, CustomerID, date, text)
 ("aps_c2_2024", 2, "2024-03-02", "SYNTHETIC SAMPLE - NOT REAL PATIENT DATA\nAttending Physician Statement\nPatient: Keith Miller (insured, policy K-1001)\nHistory: 34-year-old male. Non-smoker. BMI 31.4, consistent with obesity. Reports short sleep (5-6 h) due to shift work.\nLabs: fasting glucose 108 mg/dL (prediabetic range); LDL 162 mg/dL, hyperlipidemia noted, diet counselling given.\nPatient denies chest pain. No history of cancer. No COPD.\nPlan: lifestyle modification, recheck lipids in 6 months."),
 ("aps_c7_2023", 7, "2023-01-20", "SYNTHETIC SAMPLE - NOT REAL PATIENT DATA\nAttending Physician Statement\nPatient: James Warbucks (covered under H-2001)\nHistory: 50-year-old male, former smoker (quit 2015). Type 2 diabetes diagnosed 2019, on metformin. Hypertension controlled.\nFamily history: father with coronary artery disease.\nNo evidence of malignancy. Denies shortness of breath; COPD ruled out by spirometry.\nAssessment: diabetes mellitus type 2, cardiovascular risk elevated; dread disease rider underwritten at standard plus."),
 ("uw_c1_2020", 1, "2020-08-10", "SYNTHETIC SAMPLE - NOT REAL PATIENT DATA\nUnderwriting note - Shannon Lee, application P-3001\nApplicant declares current smoker, 10 cigarettes/day. Occasional asthma as a child, no current inhaler use.\nNo diabetes. No heart disease. Weight within normal range.\nDecision: accept at smoker rates."),
 ("aps_c13_2026", 13, "2026-03-05", "SYNTHETIC SAMPLE - NOT REAL PATIENT DATA\nAttending Physician Statement\nPatient: Sam Ortiz (policy S-4001)\nHistory: 33-year-old male. Physically inactive office worker. BMI 29.8. Blood pressure 138/88.\nNo diabetes. Negative for hyperlipidemia on last panel. Denies tobacco.\nPlan: increase physical activity; reassess blood pressure."),
]
apsdir = os.path.join(LAKE, "bronze", "ins_aps", f"ingest_date={INGEST}"); os.makedirs(apsdir, exist_ok=True)
for key, cid, dt, text in APS:
    p = os.path.join(apsdir, f"{key}.txt"); open(p, "w").write(text + "\n")
a_aps = len(ASSETS) + 1
register("INS_APS", "BRONZE", apsdir + "/" + "aps_c2_2024.txt", "TXT", 1)  # placeholder replaced below
ASSETS.pop()  # register the folder instead of a single file
folder_bytes = sum(os.path.getsize(os.path.join(apsdir, f)) for f in os.listdir(apsdir))
folder_hash = hashlib.sha256(b"".join(open(os.path.join(apsdir, f), "rb").read() for f in sorted(os.listdir(apsdir)))).hexdigest()
ASSETS.append(dict(AssetID=a_aps, SourceCode="INS_APS", Zone="BRONZE", StorageURI=uri("bronze", f"ins_aps/ingest_date={INGEST}/"),
                   LocalPath=os.path.relpath(apsdir, HERE), FileFormat="TXT", IngestedAt=RUN_AT, RecordCount=len(APS), ByteSize=folder_bytes, ContentSHA256=folder_hash,
                   SchemaJSON={"format": "free text", "pii": True}))

random.seed(42)
welldir = os.path.join(LAKE, "bronze", "ins_well", f"ingest_date={INGEST}"); os.makedirs(welldir, exist_ok=True)
WEAR = {2: ("2026-09-07", 28), 1: ("2026-09-07", 28)}   # Keith (consented) and Shannon (consent revoked mid-period)
wear_files = {}
for cid, (start, days) in WEAR.items():
    d0 = date.fromisoformat(start)
    feed = {"_note": "SYNTHETIC SAMPLE - NOT REAL DEVICE DATA", "device_id": f"WB-{1000 + cid}", "customer_ref": cid, "unit": {"steps": "count", "sleep_hours": "h", "resting_hr": "bpm"},
            "daily": [{"date": (d0 + timedelta(days=i)).isoformat(), "steps": int(random.gauss(5200 if cid == 2 else 8100, 1400)),
                       "sleep_hours": round(random.gauss(5.6 if cid == 2 else 7.1, 0.6), 1), "resting_hr": int(random.gauss(74 if cid == 2 else 66, 3))} for i in range(days)]}
    p = os.path.join(welldir, f"wearable_c{cid}.json"); json.dump(feed, open(p, "w"), indent=1); wear_files[cid] = p
a_well = len(ASSETS) + 1
ASSETS.append(dict(AssetID=a_well, SourceCode="INS_WELL", Zone="BRONZE", StorageURI=uri("bronze", f"ins_well/ingest_date={INGEST}/"), LocalPath=os.path.relpath(welldir, HERE),
                   FileFormat="JSON", IngestedAt=RUN_AT, RecordCount=len(WEAR), ByteSize=sum(os.path.getsize(p) for p in wear_files.values()),
                   ContentSHA256=hashlib.sha256(b"".join(open(wear_files[c], "rb").read() for c in sorted(wear_files))).hexdigest(),
                   SchemaJSON={"device_id": "string", "daily": [{"date": "date", "steps": "int", "sleep_hours": "float", "resting_hr": "int"}]}))

# ============ DATA QUALITY on bronze ============
fips_ok = lambda r: bool(re.fullmatch(r"\d{5}", r["countyfips"]))
dq(a_places, "fips_5_digit", sum(not fips_ok(r) for r in places))
dq(a_places, "unique_fips", len(places) - len({r["countyfips"] for r in places}))
prev_cols = [c for c in places[0] if c.endswith("_crudeprev")]
dq(a_places, "prevalence_range_0_100", sum(1 for r in places for c in prev_cols if r[c] and not 0 <= float(r[c]) <= 100))
dq(a_places, "completeness_prevalence", sum(1 for r in places for c in prev_cols if r[c] == ""))
dq(a_chr, "fips_5_digit", sum(not fips_ok(r) for r in chr_))
dq(a_chr, "join_coverage_with_places", len({r["countyfips"] for r in chr_} ^ {r["countyfips"] for r in places}))
chr_cols = [c for c in chr_[0] if c != "countyfips"]
chr_missing = sum(1 for r in chr_ for c in chr_cols if r[c] == "")
dq(a_chr, "completeness_measures", chr_missing)       # a few small counties have suppressed values (reported, not fatal)
dq(a_pub, "pmid_present", sum(1 for p in pubs if not p.get("pmid")))
dq(a_pub, "no_abstract_text_stored", sum(1 for p in pubs if "abstract" in p))

# ============ SILVER: conform to a long, typed model ============
MEASURES = [  # MeasureCode, name, unit, condition, factor, source, column, scale
 ("PLACES_CHD", "Coronary heart disease prevalence", "PERCENT", "CARDIOVASCULAR", None, "CDC_PLACES", "chd_crudeprev", 1),
 ("PLACES_STROKE", "Stroke prevalence", "PERCENT", "CARDIOVASCULAR", None, "CDC_PLACES", "stroke_crudeprev", 1),
 ("PLACES_DIABETES", "Diagnosed diabetes prevalence", "PERCENT", "DIABETES", None, "CDC_PLACES", "diabetes_crudeprev", 1),
 ("PLACES_CANCER", "Cancer (non-skin) prevalence", "PERCENT", "CANCER", None, "CDC_PLACES", "cancer_crudeprev", 1),
 ("PLACES_HIGHCHOL", "High cholesterol prevalence", "PERCENT", "HYPERLIPIDEMIA", None, "CDC_PLACES", "highchol_crudeprev", 1),
 ("PLACES_OBESITY", "Obesity prevalence", "PERCENT", "OBESITY", None, "CDC_PLACES", "obesity_crudeprev", 1),
 ("PLACES_COPD", "COPD prevalence", "PERCENT", "CHRONIC_RESP", None, "CDC_PLACES", "copd_crudeprev", 1),
 ("PLACES_ASTHMA", "Current asthma prevalence", "PERCENT", "CHRONIC_RESP", None, "CDC_PLACES", "casthma_crudeprev", 1),
 ("PLACES_BPHIGH", "High blood pressure prevalence", "PERCENT", None, "HYPERTENSION", "CDC_PLACES", "bphigh_crudeprev", 1),
 ("PLACES_SMOKING", "Current smoking", "PERCENT", None, "SMOKING", "CDC_PLACES", "csmoking_crudeprev", 1),
 ("PLACES_BINGE", "Binge drinking", "PERCENT", None, "DRINKING", "CDC_PLACES", "binge_crudeprev", 1),
 ("PLACES_LPA", "No leisure-time physical activity", "PERCENT", None, "PHYS_INACTIVITY", "CDC_PLACES", "lpa_crudeprev", 1),
 ("PLACES_SLEEP", "Short sleep (<7 h)", "PERCENT", None, "SHORT_SLEEP", "CDC_PLACES", "sleep_crudeprev", 1),
 ("PLACES_DEPRESSION", "Depression", "PERCENT", None, "EMOTIONAL", "CDC_PLACES", "depression_crudeprev", 1),
 ("CHR_AGE65", "Population aged 65 and older", "PERCENT", None, "AGE65", "CHR", "pct_age65plus", 100),
 ("CHR_RURAL", "Population living in rural areas", "PERCENT", None, "RURAL", "CHR", "pct_rural", 100),
 ("CHR_INCOME", "Median household income", "USD", None, "LIVING_STD", "CHR", "median_hh_income", 1),
 ("CHR_CHILD_POVERTY", "Children in poverty", "PERCENT", None, "POVERTY", "CHR", "pct_child_poverty", 100),
 ("CHR_UNINSURED", "Uninsured population", "PERCENT", None, "UNINSURED", "CHR", "pct_uninsured", 100),
 ("CHR_PM25", "Air pollution - fine particulate matter", "UG_M3", None, "PM25", "CHR", "pm25_air_pollution", 1),
 ("CHR_FOOD_ENV", "Food environment index (0-10)", "INDEX", None, "FOOD_ENV", "CHR", "food_env_index", 1),
 ("CHR_FOOD_INSECURE", "Food insecurity", "PERCENT", None, "FOOD_INSECURITY", "CHR", "pct_food_insecure", 100),
 ("CHR_EXERCISE_ACCESS", "Access to exercise opportunities", "PERCENT", None, "EXERCISE_ACCESS", "CHR", "pct_exercise_access", 100),
 ("CHR_LIFE_EXP", "Life expectancy", "YEARS", None, "LIFE_EXPECTANCY", "CHR", "life_expectancy", 1),
]
PERIOD = {"CDC_PLACES": 2022, "CHR": 2025}   # PLACES 2024 release uses 2022 BRFSS; CHR stored by release year
long_rows = []
for src_rows, src in ((places, "CDC_PLACES"), (chr_, "CHR")):
    for r in src_rows:
        for code, name, unit, cond, fac, s, col, scale in MEASURES:
            if s == src and r.get(col, "") != "":
                long_rows.append((r["countyfips"], code, PERIOD[src], round(float(r[col]) * scale, 4)))
os.makedirs(os.path.join(LAKE, "silver", "county_measures"), exist_ok=True)
p_long = os.path.join(LAKE, "silver", "county_measures", "county_measures_long.csv")
with open(p_long, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["county_fips", "measure_code", "period_year", "value"]); w.writerows(long_rows)
a_long = register("CDC_PLACES", "SILVER", p_long, "CSV", len(long_rows), {"county_fips": "char(5)", "measure_code": "string", "period_year": "int", "value": "decimal"})
LINEAGE += [(a_places, a_long, "bronze_to_silver_measures"), (a_chr, a_long, "bronze_to_silver_measures")]
dq(a_long, "no_duplicate_county_measure_year", len(long_rows) - len({(a, b, c) for a, b, c, _ in long_rows}))

counties = [(r["countyfips"], r["stateabbr"], r["countyname"], int(r["totalpopulation"])) for r in places]
p_cty = os.path.join(LAKE, "silver", "county_measures", "geo_county.csv")
with open(p_cty, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["county_fips", "state", "county_name", "population"]); w.writerows(counties)
a_cty = register("CDC_PLACES", "SILVER", p_cty, "CSV", len(counties)); LINEAGE.append((a_places, a_cty, "bronze_to_silver_geo"))

# Literature: normalized, plus condition tags from MeSH (structured extraction from semi-structured data)
os.makedirs(os.path.join(LAKE, "silver", "literature"), exist_ok=True)
p_lit = os.path.join(LAKE, "silver", "literature", "literature.jsonl")
with open(p_lit, "w") as f:
    for p in pubs:
        f.write(json.dumps({k: p.get(k) for k in ("pmid", "condition", "title", "journal", "year", "doi", "mesh")}) + "\n")
a_lit = register("PUBMED", "SILVER", p_lit, "JSONL", len(pubs)); LINEAGE.append((a_pub, a_lit, "bronze_to_silver_literature"))

# NLP on clinical text: dictionary matching + NegEx-style negation window (transparent and auditable)
LEX = {"CARDIOVASCULAR": r"coronary|heart disease|chest pain|cardiovascular|hypertension",
       "DIABETES": r"diabetes|metformin|prediabet",
       "CANCER": r"cancer|malignan",
       "HYPERLIPIDEMIA": r"hyperlipidemia|ldl|cholesterol|lipids",
       "OBESITY": r"obesity|bmi 3\d",
       "CHRONIC_RESP": r"copd|asthma|shortness of breath|spirometry"}
NEG = r"\b(denies|no|negative for|ruled out|no history of|no evidence of)\b[^.\n]{0,40}$"
def extract(text):
    out = {}
    for sent in re.split(r"[.\n]", text.lower()):
        if re.search(r"family history|father|mother|sibling", sent):   # experiencer is not the patient (ConText rule)
            continue
        for cond, pat in LEX.items():
            for m in re.finditer(pat, sent):
                negated = bool(re.search(NEG, sent[:m.start()])) or bool(re.search(r"ruled out", sent[m.end():]))
                prev = out.get(cond)
                if prev is None or (prev and not negated):   # a positive mention wins over a negated one
                    out[cond] = negated
    return out
os.makedirs(os.path.join(LAKE, "silver", "clinical_nlp"), exist_ok=True)
p_nlp = os.path.join(LAKE, "silver", "clinical_nlp", "document_conditions.csv")
nlp_rows = []
for key, cid, dt, text in APS:
    for cond, neg in sorted(extract(text).items()):
        nlp_rows.append((key, cid, cond, int(neg), 0.70 if neg else 0.85))
with open(p_nlp, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["doc_key", "customer_id", "condition_code", "negated", "confidence"]); w.writerows(nlp_rows)
a_nlp = register("INS_APS", "SILVER", p_nlp, "CSV", len(nlp_rows)); LINEAGE.append((a_aps, a_nlp, "nlp_condition_extraction"))

# Wearables: daily JSON -> weekly averages (semi-structured -> structured)
os.makedirs(os.path.join(LAKE, "silver", "wellness"), exist_ok=True)
p_wk = os.path.join(LAKE, "silver", "wellness", "weekly_factors.csv")
wk_rows = []
for cid, p in wear_files.items():
    daily = json.load(open(p))["daily"]
    for i in range(0, len(daily), 7):
        wk = daily[i:i + 7]
        wk_rows.append((cid, wk[0]["date"], "SHORT_SLEEP", round(statistics.mean(d["sleep_hours"] for d in wk), 2)))
        wk_rows.append((cid, wk[0]["date"], "PHYS_INACTIVITY", round(statistics.mean(d["steps"] for d in wk), 0)))
with open(p_wk, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["customer_id", "week_start", "factor_code", "value"]); w.writerows(wk_rows)
a_wk = register("INS_WELL", "SILVER", p_wk, "CSV", len(wk_rows)); LINEAGE.append((a_well, a_wk, "wearable_daily_to_weekly"))

# ============ GOLD: model-ready features and baseline risk index ============
FACTORS = {  # code: (name, class) - classes follow the spec's chronic-disease diagram
 "SMOKING": ("Smoking", "CHANGEABLE"), "DRINKING": ("Binge drinking", "CHANGEABLE"), "PHYS_INACTIVITY": ("Insufficient physical exercise", "CHANGEABLE"),
 "SHORT_SLEEP": ("Short sleep ('burn the midnight oil')", "CHANGEABLE"), "EMOTIONAL": ("Unstable emotional status (depression)", "CHANGEABLE"),
 "HYPERTENSION": ("High blood pressure", "CHANGEABLE"), "FOOD_ENV": ("Food environment (unhealthy eating)", "CHANGEABLE"),
 "FOOD_INSECURITY": ("Food insecurity", "HARD_TO_CHANGE"), "AGE65": ("Population aging (65+)", "UNCHANGEABLE"), "RURAL": ("Urbanization (share rural)", "SOCIAL_ENVIRON"),
 "LIVING_STD": ("Living standard (median income)", "HARD_TO_CHANGE"), "POVERTY": ("Poverty", "HARD_TO_CHANGE"), "UNINSURED": ("Uninsured share", "SOCIAL_ENVIRON"),
 "PM25": ("Air pollution (PM2.5)", "SOCIAL_ENVIRON"), "EXERCISE_ACCESS": ("Access to exercise opportunities", "SOCIAL_ENVIRON"), "LIFE_EXPECTANCY": ("Life expectancy", "SOCIAL_ENVIRON"),
}
CRF = {  # condition -> [(factor, direction, weight)]  (direction from the epidemiological literature; weights are a transparent baseline)
 "CARDIOVASCULAR": [("SMOKING", 1, .25), ("HYPERTENSION", 1, .25), ("PHYS_INACTIVITY", 1, .15), ("AGE65", 1, .20), ("PM25", 1, .10), ("SHORT_SLEEP", 1, .05)],
 "DIABETES": [("PHYS_INACTIVITY", 1, .30), ("FOOD_ENV", -1, .20), ("POVERTY", 1, .20), ("AGE65", 1, .15), ("SHORT_SLEEP", 1, .15)],
 "CANCER": [("SMOKING", 1, .40), ("DRINKING", 1, .20), ("AGE65", 1, .30), ("PM25", 1, .10)],
 "HYPERLIPIDEMIA": [("PHYS_INACTIVITY", 1, .35), ("FOOD_ENV", -1, .35), ("AGE65", 1, .30)],
 "OBESITY": [("PHYS_INACTIVITY", 1, .40), ("FOOD_INSECURITY", 1, .30), ("EXERCISE_ACCESS", -1, .30)],
 "CHRONIC_RESP": [("SMOKING", 1, .50), ("PM25", 1, .30), ("AGE65", 1, .20)],
}
OUTCOME = {"CARDIOVASCULAR": ["PLACES_CHD", "PLACES_STROKE"], "DIABETES": ["PLACES_DIABETES"], "CANCER": ["PLACES_CANCER"],
           "HYPERLIPIDEMIA": ["PLACES_HIGHCHOL"], "OBESITY": ["PLACES_OBESITY"], "CHRONIC_RESP": ["PLACES_COPD", "PLACES_ASTHMA"]}
F2M = {fac: code for code, _, _, cond, fac, _, _, _ in MEASURES if fac}
val = {}
for f_, m, y, v in long_rows: val[(f_, m)] = v
fips = [c[0] for c in counties]
def z(code):
    xs = [val[(f_, code)] for f_ in fips if (f_, code) in val]
    mu, sd = statistics.mean(xs), statistics.pstdev(xs) or 1
    return {f_: (val[(f_, code)] - mu) / sd for f_ in fips if (f_, code) in val}
Z = {code: z(code) for code, *_ in MEASURES}
gold_rows = []
for cond, factors in CRF.items():
    for f_ in fips:
        out_z = statistics.mean(Z[m][f_] for m in OUTCOME[cond] if f_ in Z[m])
        fz = [(d * w * Z[F2M[fac]][f_], w) for fac, d, w in factors if f_ in Z[F2M[fac]]]
        fac_z = sum(a for a, _ in fz) / sum(w for _, w in fz)
        gold_rows.append([f_, cond, round(0.6 * out_z + 0.4 * fac_z, 4)])
for cond in CRF:   # percentile ranks within scope
    sub = sorted([r for r in gold_rows if r[1] == cond], key=lambda r: r[2])
    for i, r in enumerate(sub): r.append(round(i / (len(sub) - 1), 4))
os.makedirs(os.path.join(LAKE, "gold", "risk"), exist_ok=True)
p_risk = os.path.join(LAKE, "gold", "risk", "county_risk_index_v1_0.csv")
with open(p_risk, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["county_fips", "condition_code", "risk_index", "percentile_rank"]); w.writerows(gold_rows)
a_risk = register("CDC_PLACES", "GOLD", p_risk, "CSV", len(gold_rows)); LINEAGE.append((a_long, a_risk, "baseline_risk_index_v1_0"))

feat = {}
for f_, m, y, v in long_rows: feat.setdefault(f_, {})[m] = v
p_feat = os.path.join(LAKE, "gold", "risk", "county_features_wide.csv")
cols = [c for c, *_ in MEASURES]
with open(p_feat, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["county_fips"] + cols)
    for f_ in fips: w.writerow([f_] + [feat[f_].get(c, "") for c in cols])
a_feat = register("CDC_PLACES", "GOLD", p_feat, "CSV", len(fips)); LINEAGE.append((a_long, a_feat, "pivot_features"))

# Health-plan geographic rate factors proposed from the index (bounded, require actuarial approval)
p_rate = os.path.join(LAKE, "gold", "risk", "rate_adjustment_proposals_v1_0.csv")
rate_rows = []
for f_ in fips:
    comp = statistics.mean(r[2] for r in gold_rows if r[0] == f_ and r[1] in ("CARDIOVASCULAR", "DIABETES", "CANCER"))
    rate_rows.append([f_, "AH", "HEALTH", "HOSP-BASE", round(min(1.10, max(0.90, 1 + 0.05 * comp)), 4)])
with open(p_rate, "w", newline="") as f:
    w = csv.writer(f); w.writerow(["county_fips", "lob", "series", "plan", "factor"]); w.writerows(rate_rows)
a_rate = register("CDC_PLACES", "GOLD", p_rate, "CSV", len(rate_rows)); LINEAGE.append((a_risk, a_rate, "propose_rate_factors"))
dq(a_rate, "factor_within_bounds_0_90_1_10", sum(1 for r in rate_rows if not 0.9 <= r[4] <= 1.1))

# ============ CATALOG ============
DOCS = [dict(key=k, customer=c, date=d, doc_type="APS" if k.startswith("aps") else "UW_NOTE", uri=uri("bronze", f"ins_aps/ingest_date={INGEST}/{k}.txt"),
             sha=sha(os.path.join(apsdir, f"{k}.txt")), mime="text/plain", classification="PHI") for k, c, d, _ in APS]
DOCS += [dict(key=f"wearable_c{c}", customer=c, date=WEAR[c][0], doc_type="WEARABLE", uri=uri("bronze", f"ins_well/ingest_date={INGEST}/wearable_c{c}.json"),
              sha=sha(p), mime="application/json", classification="PHI", meta={"device_id": f"WB-{1000 + c}", "days": WEAR[c][1]}) for c, p in wear_files.items()]
DOCS += [dict(key=f"pmid_{p['pmid']}", customer=None, date=f"{p['year']}-01-01", doc_type="LITERATURE", uri=uri("silver", f"literature/literature.jsonl#pmid={p['pmid']}"),
              sha=hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest(), mime="application/json", classification="PUBLIC",
              meta={"pmid": p["pmid"], "journal": p["journal"], "doi": p.get("doi"), "mesh": p["mesh"][:12], "condition": p["condition"]}) for p in pubs]
catalog = dict(lake=f"abfss://<zone>@{ACCOUNT}.dfs.core.windows.net", generated=RUN_AT, sources=SOURCES, assets=ASSETS,
               lineage=[dict(InputAssetID=a, OutputAssetID=b, TransformName=t) for a, b, t in LINEAGE], data_quality=DQ,
               measures=[dict(MeasureCode=c, MeasureName=n, Unit=u, ConditionCode=cd, FactorCode=fc, SourceCode=s, SourceColumn=col) for c, n, u, cd, fc, s, col, _ in MEASURES],
               factors={k: dict(name=v[0], cls=v[1]) for k, v in FACTORS.items()}, condition_risk_factors=CRF, documents=DOCS, zips=ZIPS,
               nlp=[dict(doc_key=a, customer_id=b, condition_code=c, negated=d, confidence=e) for a, b, c, d, e in nlp_rows],
               weekly=[dict(customer_id=a, week_start=b, factor_code=c, value=d) for a, b, c, d in wk_rows])
json.dump(catalog, open(os.path.join(LAKE, "_catalog", "catalog.json"), "w"), indent=1, default=str)
json.dump(DQ, open(os.path.join(LAKE, "_catalog", "data_quality_report.json"), "w"), indent=1)
n_files = sum(len(fs) for _, _, fs in os.walk(LAKE))
print(f"lake built: {len(ASSETS)} assets, {len(LINEAGE)} lineage edges, {len(DQ)} DQ checks ({sum(1 for d in DQ if not d['Passed'])} with findings), "
      f"{len(long_rows)} measure values, {len(gold_rows)} risk scores, {len(DOCS)} documents, {len(nlp_rows)} NLP tags, {n_files} files")
print("DQ findings:", [(d['AssetID'], d['RuleName'], d['FailedRecords']) for d in DQ if not d['Passed']])
print("NLP:", nlp_rows)
