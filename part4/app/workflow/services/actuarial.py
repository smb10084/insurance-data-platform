"""Use case UC-R1 Approve (or reject) a re-trained model and its county rate factors (RATE_REVISION workflow).

Approval is the human control point of the pipeline: a model never prices a policy until an actuary accepts it.
All updates are set-based ORM .update() statements (one UPDATE per rule, not one per county).
"""
from datetime import date, datetime
from django.db import connection
from django.db.models import Count, Avg, Min, Max
from core.models import ModelVersion, RateAdjustment
from workflow.models import WorkflowInstance
from workflow.services import engine
from riskengine import textmodel
from workflow.services.quoting import first_of_next_month, SERIES, BASE_PLAN


class ApprovalError(Exception):
    pass


def instance_for(model):
    return WorkflowInstance.objects.filter(process="RATE_REVISION", business_key=f"MODEL-{model.model_id}").first()


def summary(model):
    return (RateAdjustment.objects.filter(model=model).values("status")
            .annotate(n=Count("rate_adj_id"), avg=Avg("factor"), lo=Min("factor"), hi=Max("factor")).order_by("status"))


@engine.atomic
def approve(model, *, user, effective_date, note):
    if model.status != "CANDIDATE":
        raise ApprovalError(f"v{model.version} is {model.status}; only a CANDIDATE can be approved.")
    if effective_date < first_of_next_month():
        raise ApprovalError("Rates cannot be made effective retroactively or mid-month; choose the first of a future month.")
    if effective_date.day != 1:
        raise ApprovalError("Rate changes take effect on the first day of a month.")
    if not note.strip():
        raise ApprovalError("An approval note is required (accountability).")
    who = user.get_full_name() or user.username
    proposed = RateAdjustment.objects.filter(model=model, status="PROPOSED")
    if not proposed.exists():
        raise ApprovalError("This model has no proposed rate factors.")
    keys = list(proposed.values_list("county_id", flat=True))
    superseded = (RateAdjustment.objects.filter(series_name=SERIES, plan_name=BASE_PLAN, county_id__in=keys, status="APPROVED",
                                                effective_date=effective_date).exclude(model=model).update(status="SUPERSEDED"))
    withdrawn = (RateAdjustment.objects.filter(series_name=SERIES, plan_name=BASE_PLAN, status="PROPOSED").exclude(model=model)
                 .filter(model__model_id__lt=model.model_id).update(status="WITHDRAWN"))
    approved = proposed.update(status="APPROVED", approved_by=who[:40], effective_date=effective_date)
    retired = ModelVersion.objects.filter(status="APPROVED").exclude(model_name=textmodel.MODEL_NAME).exclude(pk=model.pk).update(status="RETIRED")
    model.status = "APPROVED"
    model.metrics = (model.metrics or {}) | {"approved_by": who, "approved_at": datetime.now().isoformat(timespec="seconds"),
                                             "approval_note": note.strip(), "effective_date": str(effective_date)}
    model.save(update_fields=["status", "metrics"])
    with connection.cursor() as c:
        c.callproc("sp_refresh_current_rate")
    inst = instance_for(model)
    if inst:
        engine.complete_tasks(inst, "Review model and rate factors", user, "APPROVED", note)
        engine.move(inst, "APPROVED", user.username, effective_date=str(effective_date), approved=approved, superseded=superseded,
                    withdrawn=withdrawn, retired_models=retired)
    return dict(approved=approved, superseded=superseded, withdrawn=withdrawn, retired=retired)


@engine.atomic
def reject(model, *, user, note):
    if model.status != "CANDIDATE":
        raise ApprovalError("Only a CANDIDATE can be rejected.")
    if not note.strip():
        raise ApprovalError("A rejection reason is required.")
    n = RateAdjustment.objects.filter(model=model, status="PROPOSED").update(status="REJECTED")
    model.status = "REJECTED"
    model.metrics = (model.metrics or {}) | {"rejected_by": user.username, "rejection_note": note.strip()}
    model.save(update_fields=["status", "metrics"])
    inst = instance_for(model)
    if inst:
        engine.complete_tasks(inst, "Review model and rate factors", user, "REJECTED", note)
        engine.move(inst, "REJECTED", user.username, note=note)
    return n
