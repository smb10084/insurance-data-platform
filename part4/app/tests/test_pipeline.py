"""Data-driven module tests: detection, data quality, conform, drift, re-training, gates, registration, NLP."""
import shutil
from pathlib import Path
import pandas as pd
from django.conf import settings
from django.test import TransactionTestCase, TestCase
from core.models import CountyMeasure, ModelVersion, RateAdjustment, DataQualityResult, Document, DocumentCondition
from riskengine import pipeline, lake, training, registry
from riskengine.features import snapshot, psi
from riskengine.models import PipelineRun, DriftResult, CountyFactorDriver
from riskengine.nlp import extract
from workflow.models import WorkflowTask

P4 = Path(settings.BASE_DIR).parent
GOOD = P4 / "data_release" / "CHR_2026_supplement_GA_AL_FL_NJ_NY.csv"
BAD = P4 / "tests" / "fixtures" / "CHR_2026_supplement_BAD.csv"


def land(src, name, day="2026-12-12", folder="chr_supp"):
    d = lake.root() / "bronze" / folder / f"ingest_date={day}"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, d / name)
    return d / name


class NLPTests(TestCase):
    def test_negation_and_experiencer(self):
        tags = extract("Type 2 diabetes on metformin. Denies chest pain. Family history: father with colon cancer. COPD ruled out.")
        self.assertEqual(tags, {"DIABETES": False, "CARDIOVASCULAR": True, "CHRONIC_RESP": True})

    def test_positive_mention_wins(self):
        self.assertEqual(extract("No asthma as a child. Asthma diagnosed 2021, uses inhaler."), {"CHRONIC_RESP": False})

    def test_part2_documents_reproduce(self):
        """The Part IV extractor gives the same tags as Part II for the four documents in the lake."""
        part2 = Document.objects.filter(doc_type__in=["APS", "UW_NOTE"], asset__source_id="INS_APS")
        self.assertEqual(part2.count(), 4)
        for doc in part2:
            stored = dict(DocumentCondition.objects.filter(document=doc, method="KEYWORD").values_list("condition_id", "negated"))
            self.assertEqual(extract(lake.path_for(doc.storage_uri).read_text()), stored, doc.storage_uri)


class FeatureTests(TestCase):
    def test_snapshot_matches_part3_gold_table(self):
        df, periods = snapshot()
        gold = pd.read_csv(lake.root() / "gold" / "risk" / "county_features_wide.csv", dtype={"county_fips": str})
        m = df.merge(gold, on="county_fips", suffixes=("", "_g"))
        self.assertEqual(len(m), 376)
        for c in ("PLACES_DIABETES", "CHR_UNINSURED", "CHR_INCOME"):
            self.assertLess((m[c] - m[c + "_g"]).abs().max(), 1e-6, c)

    def test_psi(self):
        self.assertAlmostEqual(psi(range(100), range(100)), 0.0)
        self.assertGreater(psi(range(100), [x + 50 for x in range(100)]), 0.25)

    def test_v2_refit_reproduces_filed_factors(self):
        v2 = ModelVersion.objects.get(version="2.0")
        base = pd.read_csv(lake.path_for(v2.training_asset.storage_uri), dtype={"county_fips": str})
        geo = pd.read_csv(lake.root() / "silver" / "county_measures" / "geo_county.csv", dtype={"county_fips": str})
        res = training.train(geo.merge(base, on="county_fips"), registry.model_inputs(v2), importance_repeats=1)
        filed = dict(RateAdjustment.objects.filter(model=v2).values_list("county_id", "factor"))
        self.assertLess(max(abs(float(filed[f]) - round(float(x), 4)) for f, x in zip(res["df"].county_fips, res["factors"])), 1e-9)


class PipelineTests(TestCase):
    """Each test runs the real pipeline inside a rolled-back transaction (its own atomic blocks become savepoints)."""

    def tearDown(self):
        shutil.rmtree(lake.root() / "bronze" / "chr_supp", ignore_errors=True)

    def test_1_no_new_files_means_no_change(self):
        r = pipeline.run(trigger="TEST", user="t")
        self.assertEqual(r.status, "NO_CHANGE")

    def test_2_bad_file_is_blocked_and_routed_to_steward(self):
        land(BAD, "bad.csv")
        r = pipeline.run(trigger="TEST", user="t")
        self.assertEqual(r.status, "BLOCKED")
        failed = set(DataQualityResult.objects.filter(asset__storage_uri__endswith="bad.csv", passed=False).values_list("rule_name", flat=True))
        self.assertTrue({"values_within_published_range", "no_duplicate_county"} <= failed)
        self.assertTrue(WorkflowTask.objects.filter(role="STEWARD", status="OPEN").exists())
        self.assertFalse(CountyMeasure.objects.filter(period_year=2026).exists())
        self.assertEqual(pipeline.run(trigger="TEST", user="t").status, "NO_CHANGE")   # blocked file is not retried

    def test_3_new_release_retrains_and_waits_for_actuary(self):
        land(GOOD, GOOD.name)
        r = pipeline.run(trigger="TEST", user="t")
        self.assertEqual(r.status, "CANDIDATE", r.summary)
        self.assertEqual(CountyMeasure.objects.filter(period_year=2026).count(), 1123)   # 3 x 376 minus 5 suppressed values
        changed = set(DriftResult.objects.filter(run=r, changed_counties__gt=0).values_list("measure_id", flat=True))
        self.assertEqual(changed, {"CHR_UNINSURED", "CHR_FOOD_ENV", "CHR_FOOD_INSECURE"})
        m = r.candidate
        self.assertEqual((m.version, m.status), ("3.0", "CANDIDATE"))
        self.assertTrue(all(g["passed"] for g in m.metrics["gates"]))
        self.assertEqual(RateAdjustment.objects.filter(model=m, status="PROPOSED").count(), 376)
        self.assertEqual(CountyFactorDriver.objects.filter(model=m).count(), 376 * 14)
        self.assertTrue(WorkflowTask.objects.filter(role="ACTUARY", status="OPEN", instance__business_key=f"MODEL-{m.model_id}").exists())
        self.assertTrue((lake.root() / "gold" / "models" / "county_prevalence_v3_0_diabetes.joblib").exists())
        # the summary table pivots the LATEST period (Part IV fix of sp_refresh_county_features)
        from django.db import connection
        with connection.cursor() as c:
            c.execute("SELECT CHR_FOOD_ENV FROM mv_county_features WHERE CountyFIPS='01001'")
            self.assertAlmostEqual(float(c.fetchone()[0]), 7.1)
        self.assertEqual(pipeline.run(trigger="TEST", user="t").status, "NO_CHANGE")   # idempotent


CODED = P4 / "data_release" / "aps_coded"


def land_coded(src_day, day, only=None):
    """Copy a coded APS delivery (statements + codes.csv) into bronze/ins_aps_coded/ingest_date=<day>."""
    src, d = CODED / f"ingest_date={src_day}", lake.root() / "bronze" / "ins_aps_coded" / f"ingest_date={day}"
    d.mkdir(parents=True, exist_ok=True)
    rows = list(pd.read_csv(src / "codes.csv", dtype=str, keep_default_na=False).itertuples(index=False))
    rows = rows[:only] if only else rows
    for r in rows:
        shutil.copy(src / r.file, d / f"{day}_{r.file}")
    pd.DataFrame([(f"{day}_{r.file}", r.icd10_codes, r.code_source) for r in rows], columns=["file", "icd10_codes", "code_source"]).to_csv(d / "codes.csv", index=False)
    return d


class TextModelTests(TestCase):
    """Re-training on the UNSTRUCTURED source: coded physician statements re-train the condition-from-text model."""

    def tearDown(self):
        for day in ("2026-12-13", "2026-12-14"):
            shutil.rmtree(lake.root() / "bronze" / "ins_aps_coded" / f"ingest_date={day}", ignore_errors=True)

    def test_1_seed_trains_v1_and_tags_new_statements(self):
        from riskengine import textmodel
        v1 = textmodel.champion()
        self.assertEqual((v1.version, v1.status), ("1.0", "APPROVED"))
        self.assertEqual(Document.objects.filter(metadata__feed="ins_aps_coded").count(), 1000)
        self.assertGreaterEqual(v1.metrics["evaluation"]["frozen_test"]["macro_f1"], 0.95)
        self.assertEqual(v1.metrics["evaluation"]["checks_failed"], [])
        self.assertGreater(v1.metrics["evaluation"]["all_test"]["macro_f1"], v1.metrics["evaluation"]["dictionary_all_test"]["macro_f1"])
        p = land(P4 / "tests" / "fixtures" / "aps_elena_park.txt", "upload_c14_t1_aps.txt", folder="ins_aps")
        pipeline.run(trigger="TEST", user="t")
        doc = Document.objects.get(storage_uri=lake.uri_for(p))
        self.assertTrue(DocumentCondition.objects.filter(document=doc, method="NLP").exists())     # approved text model tags it
        p.unlink()

    def test_2_small_familiar_delivery_is_monitored_only(self):
        land_coded("2026-11-18", "2026-12-14", only=10)
        r = pipeline.run(trigger="TEST", user="t")
        self.assertEqual(r.status, "NO_CHANGE", r.summary)
        self.assertIn("no re-training rule met", r.summary)
        self.assertFalse(ModelVersion.objects.filter(model_name="aps_condition_text", version="2.0").exists())

    def test_3_new_delivery_retrains_and_waits_for_chief_underwriter(self):
        from django.contrib.auth.models import User
        from riskengine import textmodel
        land_coded("2026-12-13", "2026-12-13")
        r = pipeline.run(trigger="TEST", user="t")
        self.assertEqual(r.status, "CANDIDATE", r.summary)
        m = r.candidate
        self.assertEqual((m.model_name, m.version, m.status), ("aps_condition_text", "2.0", "CANDIDATE"))
        self.assertTrue(all(g["passed"] for g in m.metrics["gates"]), m.metrics["gates"])
        self.assertEqual(len(m.metrics["trigger"]), 2)                     # volume rule and accuracy-drop rule both met
        ev, ce = m.metrics["evaluation"], m.metrics["champion_evaluation"]
        self.assertGreater(ev["new_delivery_test"]["macro_f1"], ce["new_delivery_test"]["macro_f1"] + 0.2)
        self.assertTrue(WorkflowTask.objects.filter(role="UNDERWRITER", status="OPEN", instance__process="TEXT_MODEL").exists())
        self.assertEqual(textmodel.champion().version, "1.0")              # champion stays until approval
        self.assertEqual(pipeline.run(trigger="TEST", user="t").status, "NO_CHANGE")   # idempotent
        rate_champion = registry.champion()
        textmodel.approve(m, User.objects.get(username="uw.chen"), "test")
        self.assertEqual(textmodel.champion().version, "2.0")
        self.assertEqual(ModelVersion.objects.get(model_name="aps_condition_text", version="1.0").status, "RETIRED")
        self.assertEqual(registry.champion().status, rate_champion.status)  # the rate model family is untouched


class SchedulerEndpointTests(TestCase):
    """The nightly scheduler (Azure Data Factory) calls POST /ops/run-pipeline/ with a Key Vault token."""

    def test_token_required_and_run_recorded_as_schedule(self):
        from django.test import override_settings
        url = "/ops/run-pipeline/"
        with override_settings(PIPELINE_TOKEN=""):
            self.assertEqual(self.client.post(url, HTTP_X_PIPELINE_TOKEN="").status_code, 403)       # endpoint off without a token
        with override_settings(PIPELINE_TOKEN="s3cret-token"):
            self.assertEqual(self.client.post(url).status_code, 403)
            self.assertEqual(self.client.post(url, HTTP_X_PIPELINE_TOKEN="wrong").status_code, 403)
            self.assertEqual(self.client.get(url, HTTP_X_PIPELINE_TOKEN="s3cret-token").status_code, 405)
            r = self.client.post(url, HTTP_X_PIPELINE_TOKEN="s3cret-token")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["status"], "NO_CHANGE")
            self.assertTrue(r.json()["housekeeping"].startswith("expired"))
            self.assertEqual(PipelineRun.objects.get(pk=r.json()["run"]).trigger, "SCHEDULE")


class MySQLBulkInsertTests(TestCase):
    """Azure Database for MySQL 8.0 returns no keys from bulk_create; the coded feed must still link its labels."""

    def test_ingest_coded_without_returned_keys(self):
        from unittest import mock
        from django.db import connection
        from riskengine import textmodel
        d = land_coded("2026-11-18", "2026-12-14", only=5)
        try:
            with mock.patch.object(type(connection.features), "can_return_rows_from_bulk_insert", new_callable=mock.PropertyMock, return_value=False):
                n, _ = textmodel.ingest_coded("2026-12-14", sorted(d.glob("*.txt")), "t")
            self.assertEqual(n, 5)
            docs = Document.objects.filter(metadata__feed="ins_aps_coded", document_date="2026-12-14")
            self.assertEqual(docs.count(), 5)
            self.assertTrue(DocumentCondition.objects.filter(document__in=docs, method="KEYWORD").exists())
        finally:
            shutil.rmtree(d, ignore_errors=True)
