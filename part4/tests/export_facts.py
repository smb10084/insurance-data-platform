"""Exports the numbers the report quotes (from the demo database after the end-to-end run) to evidence/facts.json."""
import json, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "insurance_app.settings")
import django; django.setup()
from django.db import connection
from core.models import ModelVersion, RateAdjustment, DataQualityResult, CountyMeasure
from riskengine.models import PipelineRun, DriftResult
from workflow.models import QuoteRequest, PolicyApplication, WorkflowEvent, WorkflowInstance, BusinessRule, RatebookRate

f = {}
f["models"] = {m.version: dict(status=m.status, metrics=m.metrics) for m in ModelVersion.objects.exclude(model_name="aps_condition_text")}
f["text_models"] = {m.version: dict(status=m.status, metrics=m.metrics, model_id=m.model_id) for m in ModelVersion.objects.filter(model_name="aps_condition_text")}
from core.models import Document, DocumentCondition
f["text_feed"] = {str(d): Document.objects.filter(metadata__feed="ins_aps_coded", document_date=d).count()
                  for d in Document.objects.filter(metadata__feed="ins_aps_coded").values_list("document_date", flat=True).distinct()}
f["nlp_tags"] = DocumentCondition.objects.filter(method="NLP").count()
f["runs"] = [dict(id=r.id, trigger=r.trigger, status=r.status, summary=r.summary, steps=r.steps) for r in PipelineRun.objects.order_by("id")]
f["drift"] = [dict(measure=d.measure_id, base=float(d.baseline_mean), cur=float(d.current_mean), changed=d.changed_counties, psi=float(d.psi), status=d.status)
              for d in DriftResult.objects.filter(run__status="CANDIDATE").order_by("-psi")]
f["dq"] = [dict(asset=d.asset.storage_uri.rsplit("/", 1)[-1], rule=d.rule_name, failed=d.failed_records, passed=d.passed)
           for d in DataQualityResult.objects.filter(asset__source_id="CHR_SUPP", asset__zone="BRONZE").select_related("asset").order_by("asset_id", "rule_name")]
f["quotes"] = [dict(q=r.quote_id, county=str(r.quote.county), factor=float(r.county_factor), total=float(r.total_modal_premium), start=str(r.coverage_start),
                    model=r.model.version if r.model else None, hosp=r.hosp_benefit, ci=r.ci_amount, age=r.issue_age, ex=r.explanation)
               for r in QuoteRequest.objects.select_related("quote__county", "model").order_by("quote_id")]
f["apps"] = [dict(id=a.id, customer=str(a.customer), status=a.status, route=a.uw_route, reasons=a.uw_reasons, findings=a.disclosure_findings, decision=a.decision,
                  by=a.decision_by, contract=a.contract_number, company=a.writing_company_code, wn=a.writing_number) for a in PolicyApplication.objects.select_related("customer")]
f["events"] = WorkflowEvent.objects.count()
f["instances"] = list(WorkflowInstance.objects.values("process", "state").order_by("process", "state").distinct())
f["rules"] = [dict(code=r.rule_code, cat=r.category, value=float(r.value), desc=r.description, owner=r.owner) for r in BusinessRule.objects.all()]
f["ratebook_cells"] = RatebookRate.objects.count()
f["rates"] = list(RateAdjustment.objects.filter(county_id__in=["34017", "01073", "36119", "01063"]).exclude(status="WITHDRAWN")
                  .values("model__version", "county_id", "factor", "effective_date", "status").order_by("county_id", "effective_date"))
f["countymeasure_2026"] = CountyMeasure.objects.filter(period_year=2026).count()
with connection.cursor() as c:
    c.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_schema=DATABASE() AND table_type='BASE TABLE'"); f["tables"] = c.fetchone()[0]
json.dump(f, open(Path(__file__).resolve().parents[1] / "evidence" / "facts.json", "w"), indent=1, default=str)
print("facts exported:", list(f))
