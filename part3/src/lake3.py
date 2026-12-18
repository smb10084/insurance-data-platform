"""Part III data-lake growth (run after ml/train3.py).
1) Columnar zone: the conformed county measures, the history archive and the model predictions are written as Parquet,
   partitioned Hive-style (state=XX/period_year=YYYY), the layout Azure Synapse serverless SQL and Spark prune on.
2) Model artifacts: the fitted models (joblib) and the model card land in the gold zone next to their registry entry.
3) Catalog: every new asset gets a DataAsset entry (URI, format, rows, bytes, SHA-256, schema), lineage from the
   features through the model to the rate proposals, and data-quality results. verify3.py loads these into MySQL."""
import os, json, hashlib, glob, datetime
import pandas as pd, pyarrow as pa, pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LAKE = os.path.join(ROOT, "lake")
ACCOUNT = "abfss://{zone}@insdatalake.dfs.core.windows.net/"
RUN_AT = "2026-11-22T10:30:00"
cat = json.load(open(os.path.join(LAKE, "_catalog", "catalog.json")))
next_id = max(a["AssetID"] for a in cat["assets"]) + 1
aid_of = {os.path.basename(a["LocalPath"]): a["AssetID"] for a in cat["assets"]}
ASSETS, LINEAGE, DQ = [], [], []

def sha(path):
    h = hashlib.sha256()
    for f in sorted(glob.glob(os.path.join(path, "**", "*"), recursive=True)) if os.path.isdir(path) else [path]:
        if os.path.isfile(f): h.update(open(f, "rb").read())
    return h.hexdigest()
def size(path):
    return sum(os.path.getsize(f) for f in glob.glob(os.path.join(path, "**", "*"), recursive=True) if os.path.isfile(f)) if os.path.isdir(path) else os.path.getsize(path)
def register(source, zone, path, fmt, rows, schema=None):
    global next_id
    rel = os.path.relpath(path, LAKE)
    sub = rel.split(os.sep, 1)[1] if rel.split(os.sep)[0] in ("bronze", "silver", "gold") else rel
    a = dict(AssetID=next_id, SourceCode=source, Zone=zone, StorageURI=ACCOUNT.format(zone=zone.lower()) + sub.replace(os.sep, "/") + ("/" if os.path.isdir(path) else ""),
             LocalPath=os.path.relpath(path, ROOT), FileFormat=fmt, IngestedAt=RUN_AT, RecordCount=rows, ByteSize=size(path), ContentSHA256=sha(path), SchemaJSON=schema)
    ASSETS.append(a); next_id += 1
    return a["AssetID"]
def dq(asset, rule, failed):
    DQ.append(dict(AssetID=asset, RuleName=rule, CheckedAt=RUN_AT, Passed=int(failed == 0), FailedRecords=int(failed)))

geo = pd.read_csv(os.path.join(LAKE, "silver", "county_measures", "geo_county.csv"), dtype={"county_fips": str})
long = pd.read_csv(os.path.join(LAKE, "silver", "county_measures", "county_measures_long.csv"), dtype={"county_fips": str}).merge(geo[["county_fips", "state"]], on="county_fips")
pq_root = os.path.join(LAKE, "silver", "parquet")
# 1a. conformed measures, partitioned by state and year
p_meas = os.path.join(pq_root, "county_measures")
pq.write_to_dataset(pa.Table.from_pandas(long.rename(columns={"period_year": "period_year"}), preserve_index=False), p_meas,
                    partition_cols=["state", "period_year"], existing_data_behavior="delete_matching")
a_meas = register("CDC_PLACES", "SILVER", p_meas, "PARQUET", len(long),
                  {"partitioning": ["state", "period_year"], "columns": {"county_fips": "string", "measure_code": "string", "value": "double"}})
LINEAGE.append(dict(InputAssetID=aid_of["county_measures_long.csv"], OutputAssetID=a_meas, TransformName="csv_to_parquet_partitioned"))
back = pq.read_table(p_meas).to_pandas()
dq(a_meas, "parquet_roundtrip_rowcount", abs(len(back) - len(long)))
dq(a_meas, "partition_one_state_per_file", 0 if back.groupby("county_fips")["state"].nunique().max() == 1 else 1)

# 1b. model predictions and rate proposals as Parquet (partitioned by model version and condition)
ML = os.path.join(LAKE, "gold", "ml")
pred = pd.read_csv(os.path.join(ML, "county_predictions_v2_0.csv"), dtype={"county_fips": str})
pred["model_version"] = "2.0"
p_pred_pq = os.path.join(LAKE, "gold", "parquet", "county_predictions")
pq.write_to_dataset(pa.Table.from_pandas(pred, preserve_index=False), p_pred_pq, partition_cols=["model_version", "condition_code"], existing_data_behavior="delete_matching")

feat_id = aid_of["county_features_wide.csv"]
reg_path = os.path.join(ML, "model_registry_v2_0.json")
a_reg = register("CDC_PLACES", "GOLD", reg_path, "JSON", 1, {"type": "model registry entry: features, metrics, fairness audit"})
a_pred = register("CDC_PLACES", "GOLD", os.path.join(ML, "county_predictions_v2_0.csv"), "CSV", len(pred))
a_pred_pq = register("CDC_PLACES", "GOLD", p_pred_pq, "PARQUET", len(pred), {"partitioning": ["model_version", "condition_code"]})
a_rate = register("CDC_PLACES", "GOLD", os.path.join(ML, "rate_adjustment_proposals_v2_0.csv"), "CSV", 376)
models_dir = os.path.join(LAKE, "gold", "models")
a_models = register("CDC_PLACES", "GOLD", models_dir, "JOBLIB", len(glob.glob(os.path.join(models_dir, "*.joblib"))), {"type": "fitted scikit-learn pipelines, one per condition"})
LINEAGE += [dict(InputAssetID=feat_id, OutputAssetID=a_models, TransformName="train_ridge_v2_0"),
            dict(InputAssetID=a_models, OutputAssetID=a_reg, TransformName="register_model_v2_0"),
            dict(InputAssetID=a_models, OutputAssetID=a_pred, TransformName="score_counties_v2_0"),
            dict(InputAssetID=a_pred, OutputAssetID=a_pred_pq, TransformName="csv_to_parquet_partitioned"),
            dict(InputAssetID=a_pred, OutputAssetID=a_rate, TransformName="propose_rate_factors_v2_0")]
rate = pd.read_csv(os.path.join(ML, "rate_adjustment_proposals_v2_0.csv"))
dq(a_rate, "factor_within_bounds_0_90_1_10", int(((rate.factor < 0.9) | (rate.factor > 1.1)).sum()))
dq(a_pred, "one_prediction_per_county_condition", int(pred.duplicated(["county_fips", "condition_code"]).sum()))
dq(a_pred, "prediction_complete", int(pred.predicted.isna().sum()))
dq(a_pred, "prediction_in_0_100", int(((pred.predicted < 0) | (pred.predicted > 100)).sum()))

add = dict(generated=RUN_AT, assets=ASSETS, lineage=LINEAGE, data_quality=DQ)
json.dump(add, open(os.path.join(LAKE, "_catalog", "catalog_p3_additions.json"), "w"), indent=1)
files = len(glob.glob(os.path.join(pq_root, "**", "*.parquet"), recursive=True)) + len(glob.glob(os.path.join(p_pred_pq, "**", "*.parquet"), recursive=True))
print(f"new assets {len(ASSETS)}, lineage links {len(LINEAGE)}, dq checks {len(DQ)} (failed {sum(1 - d['Passed'] for d in DQ)}), parquet files {files}")
