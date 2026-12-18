"""Model registry writes (ModelVersion, ModelFeature, ModelFairnessResult, CountyRiskScore, RateAdjustment,
CountyFactorDriver) through the ORM, with bulk_create so a full registration is a handful of INSERT statements."""
import json
from datetime import date, datetime
from decimal import Decimal
import joblib
import numpy as np
import pandas as pd
from django.db import transaction
from core.models import (ModelVersion, ModelFeature, ModelFairnessResult, CountyRiskScore, RateAdjustment, DataAsset, AssetLineage)
from riskengine.models import CountyFactorDriver
from riskengine import lake, training

MODEL_NAME = "county_chronic_prevalence"
SERIES, BASE_PLAN = "HEALTH", "HOSP-BASE"
D = lambda x, q="0.0001": Decimal(str(x)).quantize(Decimal(q))


def champion():
    """The approved model in production, else the most recent candidate (Part III left v2.0 as CANDIDATE)."""
    qs = ModelVersion.objects.filter(model_name=MODEL_NAME)
    return qs.filter(status="APPROVED").order_by("-model_id").first() or qs.exclude(status="REJECTED").order_by("-model_id").first()


def next_version():
    majors = [int(float(v)) for v in ModelVersion.objects.filter(model_name=MODEL_NAME).values_list("version", flat=True)]
    return f"{max(majors, default=1) + 1}.0"


def model_inputs(model):
    return list(model.features.filter(role="FEATURE").order_by("measure_id").values_list("measure_id", flat=True))


def register_asset(source_code, zone, path, fmt, records, schema=None):
    path = lake.root() / path if not str(path).startswith(str(lake.root())) else path
    a, _ = DataAsset.objects.update_or_create(
        storage_uri=lake.uri_for(path),
        defaults=dict(source_id=source_code, zone=zone, file_format=fmt, ingested_at=datetime.now().replace(microsecond=0),
                      record_count=records, byte_size=path.stat().st_size if path.is_file() else None,
                      content_sha256=lake.sha256(path) if path.is_file() else "0" * 64, schema_json=schema))
    return a


def lineage(inputs, output, transform):
    AssetLineage.objects.bulk_create([AssetLineage(input_asset=i, output_asset=output, transform_name=transform) for i in inputs],
                                     ignore_conflicts=True)


@transaction.atomic
def register(result, version, training_asset, status, gates, effective_date, as_of, base_model=None, run_note=""):
    df, feats = result["df"], result["features"]
    m = result["metrics"] | {"gates": gates, "effective_date_proposed": str(effective_date), "note": run_note,
                              "reviewed_by": "Model Risk Committee (pending)", "trained_from_spec_of": str(base_model) if base_model else None}
    mv = ModelVersion.objects.create(model_name=MODEL_NAME, version=version,
                                     algorithm=f"Ridge regression per condition (scikit-learn), {len(feats)} inputs",
                                     training_asset=training_asset, trained_at=datetime.now().replace(microsecond=0), status=status, metrics=m)
    rows = [ModelFeature(model=mv, measure_id=t, role="TARGET", selection_reason=f"Predicted outcome for {c}.", importance=None)
            for c, t in training.TARGETS.items()]
    rows += [ModelFeature(model=mv, measure_id=f, role="FEATURE", importance=D(result["importance"][f], "0.00001"),
                          selection_reason=f"Approved input carried from {base_model}; refit on new data." if base_model else "Model input.")
             for f in feats]
    if base_model:   # keep the documented reasons for dropped / excluded measures
        rows += [ModelFeature(model=mv, measure_id=f.measure_id, role=f.role, selection_reason=f.selection_reason, importance=None)
                 for f in base_model.features.exclude(role__in=["TARGET", "FEATURE"])]
    ModelFeature.objects.bulk_create(rows)
    ModelFairnessResult.objects.bulk_create([
        ModelFairnessResult(model=mv, group_attribute=r.GroupAttribute, group_value=r.GroupValue, condition_id=r.ConditionCode, counties=r.Counties,
                            mean_residual=D(r.MeanResidual), mae=D(r.MAE), mean_rate_factor=D(r.MeanRateFactor))
        for r in result["fairness"].itertuples()])
    scores = []
    for cond, tgt in training.TARGETS.items():
        zc = result["z"][cond]
        rank = pd.Series(zc).rank(method="first").values
        for i, fips in enumerate(df["county_fips"]):
            scores.append(CountyRiskScore(county_id=fips, condition_id=cond, model=mv, as_of_date=as_of, risk_index=D(round(zc[i], 4)),
                                          percentile_rank=D(round((rank[i] - 1) / (len(df) - 1), 4)), observed=D(round(df[tgt][i], 4)),
                                          predicted=D(round(result["oof"][cond][i], 4)), residual=D(round(df[tgt][i] - result["oof"][cond][i], 4))))
    CountyRiskScore.objects.bulk_create(scores, batch_size=1000)
    if status == "CANDIDATE":
        RateAdjustment.objects.bulk_create([
            RateAdjustment(series_name=SERIES, plan_name=BASE_PLAN, county_id=f, effective_date=effective_date, factor=D(round(x, 4)),
                           model=mv, status="PROPOSED") for f, x in zip(df["county_fips"], result["factors"])])
    store_drivers(mv, result)
    return mv


def store_drivers(mv, result):
    dr = training.drivers(result)
    CountyFactorDriver.objects.filter(model=mv).delete()
    CountyFactorDriver.objects.bulk_create([
        CountyFactorDriver(model=mv, county_id=r.county_fips, measure_id=r.measure_code, contribution=D(r.contribution, "0.00001"),
                           county_value=D(r.county_value), peer_mean=D(r.peer_mean), rank=r.rank) for r in dr.itertuples()], batch_size=2000)
    return len(dr)


def save_artifacts(result, version):
    tag = version.replace(".", "_")
    mdir, odir = lake.ensure("gold", "models"), lake.ensure("gold", "ml")
    for cond, mdl in result["fitted"].items():
        joblib.dump(mdl, mdir / f"county_prevalence_v{tag}_{cond.lower()}.joblib")
    df = result["df"]
    pred = pd.DataFrame([dict(county_fips=f, condition_code=c, observed=round(df[t][i], 4), predicted=round(float(result["oof"][c][i]), 4))
                         for c, t in training.TARGETS.items() for i, f in enumerate(df["county_fips"])])
    p_pred = odir / f"county_predictions_v{tag}.csv"; pred.to_csv(p_pred, index=False)
    p_rate = odir / f"rate_adjustment_proposals_v{tag}.csv"
    pd.DataFrame(dict(county_fips=df.county_fips, lob="AH", series=SERIES, plan=BASE_PLAN, factor=np.round(result["factors"], 4))).to_csv(p_rate, index=False)
    p_reg = odir / f"model_registry_v{tag}.json"
    json.dump(dict(ModelName=MODEL_NAME, Version=version, Features=result["features"], Metrics=result["metrics"],
                   Fairness=result["fairness"].to_dict("records")), open(p_reg, "w"), indent=1, default=float)
    try:
        pred.to_parquet(lake.ensure("gold", "parquet", "county_predictions", f"model=v{tag}") / "part-0.parquet", index=False)
    except Exception:
        pass
    return p_pred, p_rate, p_reg
