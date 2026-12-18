"""The data-driven program module (spec step 3): manages the data pipeline end to end and re-trains the model
when a source changes, with no manual step except the actuary's approval (a governance control, not a chore).

    detect -> land & catalog -> validate (DQ) -> conform to silver + warehouse -> gold features
           -> drift (PSI) -> re-train -> evaluate gates (accuracy, fairness, bounds) -> register -> route to actuary

Run it from cron / Azure WebJob / Data Factory with `python manage.py run_pipeline --trigger SCHEDULE`, from the
data-steward page, or with `--watch` to poll the bronze zone for new files.
"""
import logging
import re
import time
from datetime import date, datetime, timedelta
from decimal import Decimal
import pandas as pd
from django.db import connection, transaction
from core.models import (AssetLineage, CountyMeasure, DataAsset, DataQualityResult, Document, DocumentCondition, CustomerDocument,
                         GeoCounty, ModelVersion, Customer)
from riskengine import lake, sources, training, registry
from riskengine.features import snapshot, psi
from riskengine.models import PipelineRun, DriftResult
from riskengine.nlp import extract, confidence, METHOD
from riskengine import textmodel
from workflow.models import BusinessRule
from workflow.services import engine

log = logging.getLogger("riskengine")


class Blocked(Exception):
    pass


def _first_of_month_after(d):
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def proposal_effective_date(today=None):
    lag = int(BusinessRule.get("RATE_FILING_LAG_DAYS", 90))
    return _first_of_month_after((today or date.today()) + timedelta(days=lag - 1))


class Run:
    def __init__(self, trigger, user):
        self.rec = PipelineRun.objects.create(trigger=trigger, started_by=user)
        self.now = datetime.now().replace(microsecond=0)

    def step(self, name, fn, *a, **k):
        t0 = time.perf_counter()
        try:
            out, detail = fn(*a, **k)
            self.rec.steps.append(dict(step=name, status="OK", seconds=round(time.perf_counter() - t0, 2), detail=detail))
            return out
        except Blocked as e:
            self.rec.steps.append(dict(step=name, status="BLOCKED", seconds=round(time.perf_counter() - t0, 2), detail=str(e)))
            raise
        except Exception as e:
            self.rec.steps.append(dict(step=name, status="ERROR", seconds=round(time.perf_counter() - t0, 2), detail=repr(e)[:400]))
            raise
        finally:
            self.rec.save(update_fields=["steps"])

    def finish(self, status, summary):
        self.rec.status, self.rec.summary, self.rec.ended_at = status, summary, datetime.now()
        self.rec.save()
        log.info("pipeline run %s: %s - %s", self.rec.id, status, summary)
        return self.rec


# ---------------------------------------------------------------- steps
def detect():
    """New = a bronze file with no catalog entry, or a catalogued structured file that never reached silver
    (a run failed half-way). Files already blocked by data quality stay blocked until a corrected file is landed."""
    docs = set(Document.objects.values_list("storage_uri", flat=True))
    assets = {a.storage_uri: a for a in DataAsset.objects.filter(zone="BRONZE")}
    processed = set(AssetLineage.objects.values_list("input_asset_id", flat=True))
    blocked = set(DataQualityResult.objects.filter(passed=False, rule_name__in=sources.BLOCKING_RULES).values_list("asset_id", flat=True))
    new = []
    for folder, ingest, path in lake.bronze_files():
        spec = sources.SPECS.get(folder)
        if not spec:
            continue
        uri = lake.uri_for(path)
        if spec["kind"] == "coded_documents" and path.suffix != ".txt":
            continue                                   # codes.csv travels with the statements; read when they are catalogued
        if spec["kind"] in ("documents", "coded_documents"):
            if uri not in docs:
                new.append((folder, ingest, path))
        elif uri not in assets or (assets[uri].asset_id not in processed and assets[uri].asset_id not in blocked):
            new.append((folder, ingest, path))
    if len(new) > 10:                                   # a large delivery is summarised per folder
        groups = {}
        for f, i, p in new:
            groups.setdefault(f"{f}/ingest_date={i}", []).append(p.name)
        return new, [f"{k}: {len(v)} files ({v[0]} ... {v[-1]})" for k, v in groups.items()]
    return new, [f"{f}/ingest_date={i}/{p.name}" for f, i, p in new] or "no new files in the bronze zone"


def land(spec, path):
    df = sources.read(spec, path)
    schema = {c: str(t) for c, t in df.dtypes.items()}
    a = registry.register_asset(spec["source_code"], "BRONZE", path, "CSV", len(df), schema)
    return (a, df), f"DataAsset {a.asset_id}: {len(df)} rows, sha256 {a.content_sha256[:12]}..."


def validate(spec, asset, df, measures):
    current = (CountyMeasure.objects.filter(measure_id__in=measures).order_by("-period_year").values_list("period_year", flat=True).first())
    known = set(GeoCounty.objects.values_list("county_fips", flat=True))
    results = sources.validate(spec, df, known, current)
    now = datetime.now().replace(microsecond=0)
    DataQualityResult.objects.bulk_create([DataQualityResult(asset=asset, rule_name=r, checked_at=now, passed=(n == 0), failed_records=n)
                                           for r, n, _ in results])
    blocking = [(r, n) for r, n, b in results if b and n]
    if blocking:
        raise Blocked(f"blocking data-quality failures: {blocking}")
    return results, {r: n for r, n, _ in results}


@transaction.atomic
def conform(spec, asset, df, path):
    period = sources.period_of(spec, df, path.name)
    long = sources.conform(spec, df, period)
    sdir = lake.ensure("silver", "county_measures")
    p_csv = sdir / f"{spec['source_code'].lower()}_{period}_long.csv"
    long.to_csv(p_csv, index=False)
    s_asset = registry.register_asset(spec["source_code"], "SILVER", p_csv, "CSV", len(long),
                                      {"county_fips": "char(5)", "measure_code": "string", "period_year": "int", "value": "decimal"})
    try:
        pq = lake.ensure("silver", "parquet", "county_measures", f"source={spec['source_code']}", f"period_year={period}") / "part-0.parquet"
        long.drop(columns=["period_year"]).to_parquet(pq, index=False)
        registry.register_asset(spec["source_code"], "SILVER", pq.parent, "PARQUET", len(long))
    except Exception as e:      # pyarrow missing: CSV silver is still complete
        log.warning("parquet skipped: %s", e)
    registry.lineage([asset], s_asset, "bronze_to_silver_measures")
    # restatements (same county, measure and period already loaded) go to CountyMeasureHistory first (Part III table)
    keys = set(CountyMeasure.objects.filter(period_year=period, measure_id__in=long.measure_code.unique())
               .values_list("county_id", "measure_id", "period_year"))
    restated = [r for r in long.itertuples() if (r.county_fips, r.measure_code, r.period_year) in keys]
    if restated:
        with connection.cursor() as c:
            c.execute("INSERT INTO CountyMeasureHistory (CountyFIPS, MeasureCode, PeriodYear, MeasureValue, AssetID) "
                      "SELECT CountyFIPS, MeasureCode, PeriodYear, MeasureValue, AssetID FROM CountyMeasure WHERE PeriodYear = %s "
                      "ON DUPLICATE KEY UPDATE MeasureValue = VALUES(MeasureValue)", [period])
    CountyMeasure.objects.bulk_create(
        [CountyMeasure(county_id=r.county_fips, measure_id=r.measure_code, period_year=r.period_year, value=Decimal(str(r.value)), asset=s_asset)
         for r in long.itertuples()], batch_size=1000,
        update_conflicts=bool(restated), update_fields=["value", "asset"] if restated else None,
        unique_fields=["county", "measure", "period_year"] if restated else None)
    return s_asset, dict(period_year=period, rows=len(long), restated=len(restated), silver_asset=s_asset.asset_id,
                         measures=sorted(long.measure_code.unique()))


def build_features(inputs):
    df, periods = snapshot()
    gdir = lake.ensure("gold", "risk")
    p = gdir / f"county_features_wide_{date.today():%Y%m%d}.csv"
    cols = ["county_fips"] + sorted(c for c in df.columns if c.startswith(("PLACES_", "CHR_")))
    df[cols].to_csv(p, index=False)
    g = registry.register_asset("CDC_PLACES", "GOLD", p, "CSV", len(df), {"periods": periods})
    prior = list(DataAsset.objects.filter(zone="SILVER", file_format="CSV", storage_uri__contains="/county_measures/county_measures_long"))
    registry.lineage(list(inputs) + prior, g, "build_gold_features_latest_period")
    with connection.cursor() as c:
        c.callproc("sp_refresh_county_features")
    return (g, df), dict(gold_asset=g.asset_id, counties=len(df), periods=periods)


def drift(run, champ, cur):
    base = pd.read_csv(lake.path_for(champ.training_asset.storage_uri), dtype={"county_fips": str})
    feats = registry.model_inputs(champ)
    alert, shift = float(BusinessRule.get("DRIFT_PSI_ALERT", 0.25)), float(BusinessRule.get("DRIFT_PSI_SHIFT", 0.10))
    m = base.merge(cur[["county_fips"] + feats], on="county_fips", suffixes=("_b", "_c"))
    rows, changed = [], []
    for f in feats:
        b, c = m[f + "_b"], m[f + "_c"]
        n = int(((b - c).abs() > 1e-6).sum() + (b.isna() != c.isna()).sum())
        v = psi(b, c)
        st = "DRIFT" if v >= alert else "SHIFT" if v >= shift else "STABLE"
        rows.append(DriftResult(run=run.rec, measure_id=f, baseline_mean=Decimal(str(round(b.mean(), 4))), current_mean=Decimal(str(round(c.mean(), 4))),
                                changed_counties=n, psi=Decimal(str(round(v, 4))), status=st))
        if n:
            changed.append(f)
    DriftResult.objects.bulk_create(rows)
    return (feats, changed), {r.measure_id: dict(psi=float(r.psi), changed=r.changed_counties, status=r.status) for r in rows if r.changed_counties}


def retrain(cur, feats):
    res = training.train(cur, feats)
    return res, {k: res["metrics"][k] for k in ("r2_cv", "mae_cv", "r2_loso", "mae_loso", "calibration_gap_income")}


def gates(res, champ):
    cm = champ.metrics or {}
    mae_tol = float(BusinessRule.get("MODEL_MAE_TOLERANCE", 0.05))
    gap_max = float(BusinessRule.get("FAIRNESS_GAP_MAX", 0.25))
    champ_gap = cm.get("calibration_gap_income")
    if champ_gap is None:
        champ_gap = float(BusinessRule.get("CHAMPION_GAP_V2", 0.1759))
    f = res["factors"]
    g = [dict(gate="accuracy_loso_mae", value=res["metrics"]["mae_loso"], limit=round(cm.get("mae_loso", 9) * (1 + mae_tol), 4)),
         dict(gate="fairness_income_gap_pp", value=res["metrics"]["calibration_gap_income"], limit=round(min(gap_max, champ_gap + 0.05), 4)),
         dict(gate="factor_within_bounds", value=int(((f < training.FACTOR_MIN) | (f > training.FACTOR_MAX)).sum()), limit=0),
         dict(gate="no_protected_attributes", value=int(res["metrics"]["protected_attributes_used"]), limit=0)]
    for x in g:
        x["passed"] = bool(x["value"] <= x["limit"])
    return g, {x["gate"]: f"{x['value']} <= {x['limit']}: {'pass' if x['passed'] else 'FAIL'}" for x in g}


def rate_impact(res, champ):
    from core.models import RateAdjustment
    old = dict(RateAdjustment.objects.filter(model=champ, plan_name=registry.BASE_PLAN).values_list("county_id", "factor"))
    df = res["df"]
    d = [float(n) - float(old[f]) for f, n in zip(df.county_fips, res["factors"]) if f in old]
    s = pd.Series(d)
    f = lambda x: round(float(x), 4) if len(s) else None
    return dict(counties_compared=len(d), mean_change=f(s.mean()), max_increase=f(s.max()), max_decrease=f(s.min()),
                moved_over_2pct=int((s.abs() > 0.02).sum()))


def ingest_documents(folder, ingest, paths, actor):
    """Batch NLP over new unstructured documents dropped in bronze/ins_aps (e.g. an SFTP feed from labs/physicians)."""
    out = []
    for path in paths:
        m = re.search(r"_c(\d+)_", path.name)
        cust = Customer.objects.filter(pk=int(m.group(1))).first() if m else None
        doc = ingest_document(path, cust, actor, doc_date=date.fromisoformat(ingest))
        out.append(dict(file=path.name, document=doc.document_id, conditions=list(doc.conditions.values_list("condition_id", "negated"))))
    return out, out


@transaction.atomic
def ingest_document(path, customer, actor, doc_type="APS", doc_date=None, link_role="UNDERWRITING"):
    """Catalog one unstructured document, run NLP, store the tags. Used by the batch pipeline and by the web upload."""
    folder_asset = registry.register_asset("INS_APS", "BRONZE", path.parent, "TXT", None)
    text = path.read_text(errors="ignore")
    doc = Document.objects.create(doc_type=doc_type, asset=folder_asset, storage_uri=lake.uri_for(path), mime_type="text/plain",
                                  content_sha256=lake.sha256(path), document_date=doc_date or date.today(), classification="PHI",
                                  metadata={"ingested_by": actor, "chars": len(text)})
    DocumentCondition.objects.bulk_create([DocumentCondition(document=doc, condition_id=c, method=METHOD, negated=neg, confidence=Decimal(str(confidence(neg))))
                                           for c, neg in sorted(extract(text).items())])
    textmodel.tag(doc, text)                           # the approved condition-from-text model adds Method NLP tags
    if customer:
        CustomerDocument.objects.get_or_create(customer=customer, document=doc, defaults={"link_role": link_role})
    return doc


# ---------------------------------------------------------------- orchestration
def run(trigger="MANUAL", user="scheduler", force_retrain=False):
    r = Run(trigger, user)
    try:
        new = r.step("detect_new_files", detect)
        r.rec.new_assets = [f"{f}/ingest_date={i}/{p.name}" for f, i, p in new]
        docs = [x for x in new if sources.SPECS[x[0]]["kind"] == "documents"]
        data = [x for x in new if sources.SPECS[x[0]]["kind"] == "county_measures"]
        coded = [x for x in new if sources.SPECS[x[0]]["kind"] == "coded_documents"]
        for folder in sorted({f for f, _, _ in docs}):
            for ingest in sorted({i for f, i, _ in docs if f == folder}):
                r.step(f"nlp_documents_{folder}", ingest_documents, folder, ingest, [p for f, i, p in docs if f == folder and i == ingest], user)
        text = None
        if coded:                                       # unstructured source changed: catalogue labels, then re-train the text model if a rule is met
            for ingest in sorted({i for _, i, _ in coded}):
                r.step(f"catalog_coded_statements_{ingest}", textmodel.ingest_coded, ingest, [p for _, i, p in coded if i == ingest], user)
            text = r.step("text_model_monitor_and_retrain", textmodel.check_and_retrain, user)
            if text[1] is not None:
                r.rec.candidate = text[1]
        if not data and not force_retrain:
            if text and text[0] in ("CANDIDATE", "REJECTED", "APPROVED"):
                return r.finish(text[0], f"Text model: {text[2]}. No new county data; rate model unchanged.")
            return r.finish("NO_CHANGE", f"{len(docs) + len(coded)} new documents processed" + (f"; text model: {text[2]}" if text else "")
                            + "; no new county data, rate model unchanged.")
        silver = []
        for folder, ingest, path in data:
            spec = sources.SPECS[folder]
            asset, df = r.step(f"land_{folder}", land, spec, path)
            r.step(f"validate_{folder}", validate, spec, asset, df, [m for m, _ in spec["columns"].values()])
            silver.append(r.step(f"conform_{folder}", conform, spec, asset, df, path))
        gold, cur = r.step("build_gold_features", build_features, silver)
        champ = registry.champion()
        feats, changed = r.step("drift_check", drift, r, champ, cur)
        if not changed and not force_retrain:
            return r.finish("NO_CHANGE", "New data loaded, but no model input changed; no re-training needed.")
        res = r.step("retrain", retrain, cur, feats)
        g = r.step("evaluate_gates", gates, res, champ)
        impact = rate_impact(res, champ)
        ok = all(x["passed"] for x in g)
        version = registry.next_version()
        eff = proposal_effective_date()
        mv = r.step("register_model", lambda: (lambda m: (m, f"{m} registered as {m.status}; rate factors effective {eff} PROPOSED"))(
            registry.register(res, version, gold, "CANDIDATE" if ok else "REJECTED", g, eff, date.today(), base_model=champ,
                              run_note=f"Pipeline run {r.rec.id}. Inputs with new values: {', '.join(changed)}. Rate impact vs v{champ.version}: "
                                       f"{impact['counties_compared']} counties compared, mean change {impact['mean_change']:+.4f}, largest increase "
                                       f"{impact['max_increase']:+.4f}, largest decrease {impact['max_decrease']:+.4f}, {impact['moved_over_2pct']} counties moved more than 2%.")))
        r.step("save_artifacts", lambda: (registry.save_artifacts(res, version), "joblib models, predictions, proposals, registry JSON"))
        r.rec.candidate = mv
        if ok:
            def route():
                inst = engine.start("RATE_REVISION", f"MODEL-{mv.model_id}", "PROPOSED", user, model_id=mv.model_id, version=version,
                                    champion=champ.version, effective_date=str(eff), changed_inputs=changed, impact=impact)
                engine.add_task(inst, "Review model and rate factors", "ACTUARY", link=f"/actuary/model/{mv.model_id}/", due_days=10,
                                note=f"v{version} re-trained on new data ({', '.join(changed)} changed). Gates passed.")
                return inst, f"RATE_REVISION workflow {inst.id}; task queued for ACTUARY"
            r.step("route_for_approval", route)
            return r.finish("CANDIDATE", (f"Text model: {text[2]}. " if text else "") + f"v{version} re-trained after {', '.join(changed)} changed; all gates passed; waiting for actuary approval.")
        return r.finish("REJECTED", f"v{version} failed a gate: {[x['gate'] for x in g if not x['passed']]}; champion v{champ.version} stays in force.")
    except Blocked as e:
        inst = engine.start("DATA_REFRESH", f"RUN-{r.rec.id}", "BLOCKED", user, reason=str(e))
        engine.add_task(inst, "Resolve data-quality failure", "STEWARD", link=f"/steward/run/{r.rec.id}/", note=str(e))
        return r.finish("BLOCKED", str(e))
    except Exception as e:
        log.exception("pipeline failed")
        return r.finish("FAILED", repr(e)[:500])
