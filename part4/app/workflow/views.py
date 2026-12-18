"""Web layer (presentation tier). Views stay thin: they check the role, call one service function (one transaction)
and render. Every list page is written to issue a constant number of SQL statements (select_related /
prefetch_related / annotate), which the X-SQL-Queries response header and tests/test_orm_queries.py check."""
from datetime import date
from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q, Avg, Prefetch
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from core.models import (Quote, ModelVersion, RateAdjustment, ModelFairnessResult, Contract, ContractBenefit, ContractPremium,
                         Document, DocumentCondition, CustomerDocument, CustomerCondition, DataAsset, DataQualityResult, DataSource,
                         AssetLineage, ChronicCondition, ModelFeature, GeoCounty)
from riskengine.models import PipelineRun, DriftResult, CountyFactorDriver
from riskengine import pipeline, textmodel
from workflow import charts
from workflow.forms import QuoteForm, ApplicationForm, DecisionForm, SignForm, PayForm, ApproveForm
from workflow.models import (QuoteRequest, PolicyApplication, Binder, WorkflowTask, WorkflowInstance, WorkflowEvent, BusinessRule, PaymentTransaction)
from workflow.services import quoting, policy, actuarial
from workflow.services.quoting import PLAIN


def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        @login_required
        def inner(request, *a, **k):
            p = getattr(request.user, "profile", None)
            if not (request.user.is_superuser or (p and p.role in roles)):
                raise PermissionDenied
            return fn(request, *a, **k)
        return inner
    return deco


def prof(request):
    return getattr(request.user, "profile", None)


def can_see_quote(request, q):
    p = prof(request)
    if request.user.is_superuser or (p and p.role in ("AGENT", "UNDERWRITER", "ACTUARY")):
        return True
    return p and p.role == "CUSTOMER" and q.customer_id == p.customer_id


# ---------------------------------------------------------------- home: one dashboard per role
@login_required
def home(request):
    p = prof(request)
    role = "ADMIN" if request.user.is_superuser and not p else p.role
    tasks = (WorkflowTask.objects.filter(status="OPEN").select_related("instance").order_by("created_at"))
    ctx = {"role": role}
    if role == "CUSTOMER":
        ctx["quotes"] = (Quote.objects.filter(customer_id=p.customer_id).select_related("county", "request", "application", "application__binder")
                         .order_by("-quote_id")[:20])
        ctx["policies"] = (Contract.objects.filter(parties__customer_id=p.customer_id, parties__role="OWNER")
                           .prefetch_related("benefits").distinct().order_by("-issue_date"))
        ctx["tasks"] = tasks.filter(role="CUSTOMER", instance__quote_request__quote__customer_id=p.customer_id)
    elif role == "AGENT":
        ctx["apps"] = (PolicyApplication.objects.filter(servicing_agent_id=p.associate_id).select_related("customer", "quote", "quote__county")
                       .order_by("-id")[:20])
        ctx["quotes"] = Quote.objects.filter(request__agent_id=p.associate_id).select_related("county", "request").order_by("-quote_id")[:20]
        ctx["tasks"] = tasks.filter(role="AGENT")
    elif role == "UNDERWRITER":
        return redirect("uw_queue")
    elif role == "ACTUARY":
        return redirect("actuary")
    elif role == "STEWARD":
        return redirect("steward")
    else:
        ctx["tasks"] = tasks
        ctx["counts"] = WorkflowInstance.objects.values("process", "state").annotate(n=Count("id")).order_by("process", "state")
    return render(request, "workflow/home.html", ctx)


# ---------------------------------------------------------------- UC-Q1 request a quote
@role_required("CUSTOMER", "AGENT")
def quote_new(request):
    p = prof(request)
    initial = {}
    if p.role == "CUSTOMER" and p.customer:
        c = p.customer
        initial = dict(first_name=c.first_name, last_name=c.last_name, dob=c.dob, email=c.email)
        z = c.residence_zip_id and c.residence_zip.zipcounty_set.first()
        if z:
            initial["county"] = z.county_id
    form = QuoteForm(request.POST or None, initial=initial)
    if p.role == "CUSTOMER":
        form.fields.pop("account")
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            q = quoting.create_quote(actor=request.user.username, channel="WEB" if p.role == "CUSTOMER" else ("WORKSITE" if d.get("account") else "AGENT"),
                                     county_fips=d["county"].county_fips, first_name=d["first_name"], last_name=d["last_name"], dob=d["dob"],
                                     email=d["email"], coverage_start=d["coverage_start"], hosp_benefit=d["hosp_benefit"], ci_amount=d["ci_amount"],
                                     tobacco=d["tobacco"], customer=p.customer if p.role == "CUSTOMER" else None,
                                     agent=p.associate if p.role == "AGENT" else None, account=d.get("account"))
            return redirect("quote_detail", q.quote_id)
        except quoting.QuoteError as e:
            form.add_error(None, str(e))
    return render(request, "workflow/quote_new.html", {"form": form})


@login_required
def quote_detail(request, quote_id):
    q = get_object_or_404(Quote.objects.select_related("county", "request", "request__model", "request__workflow", "rate_adj"), pk=quote_id)
    if not can_see_quote(request, q):
        raise PermissionDenied
    r = q.request
    ex = r.explanation
    items = [(f"{d['name']} ({d['county_value']:g} vs {d['peer_mean']:.1f})", d["effect_pct"]) for d in ex.get("drivers", [])]
    if ex.get("drivers"):
        items.append(("all other inputs and calibration", ex.get("other_pct", 0)))
    app = PolicyApplication.objects.filter(quote=q).select_related("binder").first()
    events = r.workflow.events.all()
    return render(request, "workflow/quote_detail.html", {"q": q, "r": r, "ex": ex, "chart": charts.diverging_bars(items, title="price drivers"),
                                                          "app": app, "events": events, "binder": getattr(app, "binder", None) if app else None})


@require_POST
@role_required("CUSTOMER", "AGENT")
def quote_accept(request, quote_id):
    q = get_object_or_404(Quote.objects.select_related("request", "request__workflow"), pk=quote_id)
    if not can_see_quote(request, q):
        raise PermissionDenied
    try:
        quoting.accept_quote(q, request.user.username)
        messages.success(request, "Quote accepted. Next: the application.")
        return redirect("apply", q.quote_id)
    except quoting.QuoteError as e:
        messages.error(request, str(e))
        return redirect("quote_detail", q.quote_id)


# ---------------------------------------------------------------- UC-A1 application
@role_required("CUSTOMER", "AGENT")
def apply(request, quote_id):
    q = get_object_or_404(Quote.objects.select_related("request", "county", "request__workflow"), pk=quote_id)
    if not can_see_quote(request, q):
        raise PermissionDenied
    if q.status != "ACCEPTED" or PolicyApplication.objects.filter(quote=q).exists():
        return redirect("quote_detail", q.quote_id)
    p = prof(request)
    form = ApplicationForm(request.POST or None, request.FILES or None, county=q.county, initial={"tobacco": q.request.tobacco})
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            app = policy.submit_application(q, actor=request.user.username, zip_code=d["zip_code"], declared=d["conditions"], declared_none=d["none_apply"],
                                            consent=d["consent"], tobacco=d["tobacco"], signed_name=d["signed_name"], evidence_file=d.get("evidence"),
                                            customer=p.customer if p.role == "CUSTOMER" else None,
                                            preferred_agent=p.associate if p.role == "AGENT" else None)
            if app.uw_route == "STP":
                messages.success(request, "Approved straight through. Your binder is ready to sign.")
            else:
                messages.info(request, "Thank you. Your application was sent to an underwriter for review.")
            return redirect("quote_detail", q.quote_id)
        except policy.PolicyError as e:
            form.add_error(None, str(e))
    return render(request, "workflow/apply.html", {"form": form, "q": q})


# ---------------------------------------------------------------- UC-U1 underwriting
@role_required("UNDERWRITER")
def uw_queue(request):
    model_tasks = WorkflowTask.objects.filter(role="UNDERWRITER", status="OPEN", instance__process="TEXT_MODEL").select_related("instance")
    open_tasks = (WorkflowTask.objects.filter(role="UNDERWRITER", status="OPEN", instance__process="QUOTE_TO_POLICY").select_related("instance__quote_request__quote__application__customer",
                                                                                                  "instance__quote_request__quote__county")
                  .order_by("created_at"))
    done = (PolicyApplication.objects.exclude(decision_by__in=["", "rules-engine"]).select_related("customer", "quote").order_by("-decision_at")[:10])
    stp = PolicyApplication.objects.filter(uw_route="STP").count()
    total = PolicyApplication.objects.count()
    return render(request, "workflow/uw_queue.html", {"tasks": open_tasks, "done": done, "stp": stp, "total": total,
                                                      "model_tasks": model_tasks, "text_models": ModelVersion.objects.filter(model_name=textmodel.MODEL_NAME).order_by("-model_id")})


# ---------------------------------------------------------------- UC-R3 Chief Underwriter review of the re-trained text model
@role_required("UNDERWRITER")
def text_model(request, model_id):
    m = get_object_or_404(ModelVersion, pk=model_id, model_name=textmodel.MODEL_NAME)
    if request.method == "POST" and m.status == "CANDIDATE":
        note = request.POST.get("note", "").strip()
        if request.POST.get("action") == "approve":
            old = textmodel.approve(m, request.user, note)
            messages.success(request, f"{m} approved; {', '.join(str(o) for o in old) or 'no earlier version'} retired. New statements are now tagged by v{m.version}.")
        else:
            textmodel.reject(m, request.user, note)
            messages.info(request, f"{m} rejected; the approved version stays in force.")
        return redirect("text_model", model_id=m.model_id)
    met = m.metrics or {}
    ev, cev = met.get("evaluation", {}), met.get("champion_evaluation") or {}
    sets = [("Frozen test set (first delivery)", "frozen_test"), ("New delivery test set", "new_delivery_test"), ("All test statements", "all_test")]
    rows = [(label, ev.get(k, {}).get("macro_f1"), cev.get(k, {}).get("macro_f1"), ev.get(k, {}).get("n")) for label, k in sets if k in ev]
    per = [(c, v, (cev.get("all_test", {}).get("per_condition", {}) or {}).get(c, {}), ev.get("dictionary_all_test", {}).get("per_condition", {}).get(c, {}))
           for c, v in ev.get("all_test", {}).get("per_condition", {}).items()]
    inst = WorkflowInstance.objects.filter(process="TEXT_MODEL", business_key=f"MODEL-{m.model_id}").first()
    return render(request, "workflow/text_model.html", {"m": m, "met": met, "rows": rows, "per": per, "gates": met.get("gates", []),
                                                        "dict_f1": ev.get("dictionary_all_test", {}).get("macro_f1"),
                                                        "events": inst.events.all() if inst else [], "run": PipelineRun.objects.filter(candidate=m).first()})


@role_required("UNDERWRITER")
def uw_review(request, app_id):
    app = get_object_or_404(PolicyApplication.objects.select_related("customer", "quote", "quote__county", "quote__request", "servicing_agent"), pk=app_id)
    docs = (Document.objects.filter(customerdocument__customer=app.customer).exclude(doc_type="WEARABLE")
            .prefetch_related(Prefetch("conditions", queryset=DocumentCondition.objects.select_related("condition"))).order_by("-document_date"))
    for d in docs:
        try:
            from riskengine import lake
            d.text = lake.path_for(d.storage_uri).read_text(errors="ignore")[:3000]
        except Exception:
            d.text = "(file not available in this environment)"
    names = dict(ChronicCondition.objects.values_list("condition_code", "condition_name"))
    records = CustomerCondition.objects.filter(customer=app.customer).select_related("condition").order_by("-first_recorded")
    form = DecisionForm(request.POST or None, initial={"exclusions": [f["condition"] for f in app.disclosure_findings]})
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            policy.decide(app, user=request.user, decision=d["decision"], note=d["note"], exclusions=d["exclusions"])
            messages.success(request, f"Decision recorded for application {app.id}.")
            return redirect("uw_queue")
        except policy.PolicyError as e:
            form.add_error(None, str(e))
    return render(request, "workflow/uw_review.html", {"app": app, "r": app.quote.request, "docs": docs, "records": records, "form": form,
                                                       "declared": [names[c] for c in app.declared_conditions],
                                                       "events": app.quote.request.workflow.events.all()})


# ---------------------------------------------------------------- UC-B1 binder, UC-P1 payment, UC-I1 policy
@login_required
def binder(request, number):
    b = get_object_or_404(Binder.objects.select_related("application", "application__customer", "application__quote", "application__quote__request",
                                                        "application__quote__county"), pk=number)
    if not can_see_quote(request, b.application.quote):
        raise PermissionDenied
    sign, pay = SignForm(request.POST if "sign" in request.POST else None), PayForm(request.POST if "pay" in request.POST else None)
    if request.method == "POST":
        try:
            if "sign" in request.POST and sign.is_valid():
                policy.sign_binder(b, actor=request.user.username, typed_name=sign.cleaned_data["typed_name"], agree=sign.cleaned_data["agree"])
                messages.success(request, "Binder signed. Last step: the first premium.")
                return redirect("binder", number)
            if "pay" in request.POST and pay.is_valid():
                c, pt = policy.pay_and_issue(b, actor=request.user.username, method=pay.cleaned_data["method"], number=pay.cleaned_data["number"])
                if c is None:
                    messages.error(request, f"Payment declined (ending {pt.last4}). Try another card or bank account.")
                    return redirect("binder", number)
                messages.success(request, f"Payment received. Policy {c.contract_number} is issued.")
                return redirect("policy_detail", c.contract_number)
        except policy.PolicyError as e:
            messages.error(request, str(e))
    payments = b.application.payments.order_by("-id")
    return render(request, "workflow/binder.html", {"b": b, "app": b.application, "r": b.application.quote.request, "sign": sign, "pay": pay,
                                                    "payments": payments})


@login_required
def policy_detail(request, number):
    c = get_object_or_404(Contract.objects.select_related("account").prefetch_related("benefits", "parties__customer"), pk=number)
    app = PolicyApplication.objects.filter(contract_number=number).select_related("quote__request", "servicing_agent", "binder").first()
    p = prof(request)
    if p and p.role == "CUSTOMER" and not c.parties.filter(customer_id=p.customer_id).exists():
        raise PermissionDenied
    prem = {x.benefit_seq: x for x in ContractPremium.objects.filter(contract_number=number)}
    benefits = [(b, prem.get(b.benefit_seq)) for b in c.benefits.all()]
    return render(request, "workflow/policy.html", {"c": c, "app": app, "benefits": benefits, "total": sum(x.modal_premium for x in prem.values()),
                                                    "events": app.quote.request.workflow.events.all() if app else []})


# ---------------------------------------------------------------- UC-R1 actuarial review of re-trained models
@role_required("ACTUARY")
def actuary(request):
    models = (ModelVersion.objects.exclude(model_name=textmodel.MODEL_NAME).annotate(proposed=Count("rate_adjustments", filter=Q(rate_adjustments__status="PROPOSED")),
                                            approved=Count("rate_adjustments", filter=Q(rate_adjustments__status="APPROVED")))
              .select_related("training_asset").order_by("-model_id"))
    tasks = WorkflowTask.objects.filter(role="ACTUARY", status="OPEN").select_related("instance").order_by("created_at")
    return render(request, "workflow/actuary.html", {"models": models, "tasks": tasks})


@role_required("ACTUARY")
def actuary_model(request, model_id):
    m = get_object_or_404(ModelVersion.objects.select_related("training_asset"), pk=model_id)
    champ = (ModelVersion.objects.filter(model_name=m.model_name, status="APPROVED").exclude(pk=m.pk).order_by("-model_id").first()
             or ModelVersion.objects.filter(model_name=m.model_name, model_id__lt=m.model_id).order_by("-model_id").first())
    fac = list(RateAdjustment.objects.filter(model=m).exclude(status__in=["WITHDRAWN", "REJECTED"]).values_list("county_id", "factor"))
    cfac = dict(RateAdjustment.objects.filter(model=champ).values_list("county_id", "factor")) if champ else {}
    moves = sorted(((f, float(x) - float(cfac[f])) for f, x in fac if f in cfac), key=lambda t: -abs(t[1]))[:10]
    names = {c.county_fips: str(c) for c in GeoCounty.objects.filter(county_fips__in=[f for f, _ in moves])}
    fair = list(ModelFairnessResult.objects.filter(model=m, group_attribute="INCOME_QUARTILE").order_by("group_value", "condition_id"))
    cfair = {(r.group_value, r.condition_id): r for r in ModelFairnessResult.objects.filter(model=champ, group_attribute="INCOME_QUARTILE")} if champ else {}
    by_q = {}
    for r in fair:
        by_q.setdefault(r.group_value, [float(r.mean_rate_factor), float(cfair[(r.group_value, r.condition_id)].mean_rate_factor) if (r.group_value, r.condition_id) in cfair else None])
    groups = [(g, [(v[1] - 1) * 100 if v[1] is not None else None, (v[0] - 1) * 100]) for g, v in sorted(by_q.items())]
    run = PipelineRun.objects.filter(candidate=m).first()
    drift = list(DriftResult.objects.filter(run=run).select_related("measure").order_by("-psi")) if run else []
    form = ApproveForm(request.POST or None, initial={"effective_date": (m.metrics or {}).get("effective_date_proposed") or quoting.first_of_next_month()})
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            if request.POST.get("action") == "reject":
                actuarial.reject(m, user=request.user, note=d["note"])
                messages.warning(request, f"v{m.version} rejected; its proposals are closed.")
            else:
                res = actuarial.approve(m, user=request.user, effective_date=d["effective_date"], note=d["note"])
                messages.success(request, f"v{m.version} approved: {res['approved']} county factors effective {d['effective_date']}; "
                                          f"{res['superseded']} superseded, {res['withdrawn']} stale proposals withdrawn.")
            return redirect("actuary")
        except actuarial.ApprovalError as e:
            form.add_error(None, str(e))
    from django.db.models import Case, When, IntegerField
    feats = m.features.select_related("measure").annotate(o=Case(When(role="FEATURE", then=0), When(role="TARGET", then=1), default=2,
                                                                 output_field=IntegerField())).order_by("o", "-importance", "measure_id")
    ctx = {"m": m, "champ": champ, "met": m.metrics or {}, "cmet": (champ.metrics if champ else {}) or {}, "feats": feats, "fair": fair,
           "summary": actuarial.summary(m), "drift": drift, "run": run, "form": form,
           "hist": charts.histogram_pair([cfac[f] for f in cfac], [x for _, x in fac], labels=(f"v{champ.version}" if champ else "-", f"v{m.version}")),
           "income_chart": charts.grouped_bars(groups, [f"v{champ.version}" if champ else "-", f"v{m.version}"]),
           "moves": [(names.get(f, f), d) for f, d in moves], "gates": (m.metrics or {}).get("gates", [])}
    return render(request, "workflow/actuary_model.html", ctx)


# ---------------------------------------------------------------- data steward: pipeline, quality, lineage, catalog
@role_required("STEWARD")
def steward(request):
    runs = PipelineRun.objects.select_related("candidate").order_by("-id")[:15]
    dq = (DataQualityResult.objects.select_related("asset", "asset__source").order_by("-checked_at", "asset_id")[:30])
    sources = DataSource.objects.annotate(assets=Count("dataasset")).order_by("source_code")
    tasks = WorkflowTask.objects.filter(role="STEWARD", status="OPEN").select_related("instance")
    rules = BusinessRule.objects.all()
    return render(request, "workflow/steward.html", {"runs": runs, "dq": dq, "sources": sources, "tasks": tasks, "rules": rules})


@require_POST
@role_required("STEWARD")
def steward_run(request):
    r = pipeline.run(trigger="MANUAL", user=request.user.username, force_retrain=bool(request.POST.get("force")))
    messages.info(request, f"Pipeline run {r.id}: {r.status}. {r.summary}")
    return redirect("steward_run_detail", r.id)


@role_required("STEWARD", "ACTUARY")
def steward_run_detail(request, run_id):
    r = get_object_or_404(PipelineRun.objects.select_related("candidate"), pk=run_id)
    drift = list(r.drift.select_related("measure").order_by("-psi"))
    chart = charts.hbars([(PLAIN.get(d.measure_id, d.measure_id), float(d.psi), d.status) for d in drift],
                         thresholds=[(float(BusinessRule.get("DRIFT_PSI_SHIFT", .1)), "shift 0.10"), (float(BusinessRule.get("DRIFT_PSI_ALERT", .25)), "drift 0.25")])
    gold = DataAsset.objects.filter(zone="GOLD", storage_uri__contains="county_features_wide").order_by("-asset_id").first()
    lin = (AssetLineage.objects.filter(output_asset=gold).select_related("input_asset") if gold else [])
    upstream = []
    for l in lin:
        ups = AssetLineage.objects.filter(output_asset=l.input_asset).select_related("input_asset")
        upstream.append((l, list(ups)))
    return render(request, "workflow/run_detail.html", {"r": r, "drift": drift, "chart": chart, "gold": gold, "upstream": upstream})


@login_required
def tasks(request):
    p = prof(request)
    qs = WorkflowTask.objects.select_related("instance", "assignee").order_by("-created_at")
    if not request.user.is_superuser:
        qs = qs.filter(role=p.role)
        if p.role == "CUSTOMER":
            qs = qs.filter(instance__quote_request__quote__customer_id=p.customer_id)
    return render(request, "workflow/tasks.html", {"tasks": qs[:100]})


@login_required
def process(request, inst_id):
    inst = get_object_or_404(WorkflowInstance, pk=inst_id)
    if not (request.user.is_superuser or prof(request).role in ("UNDERWRITER", "ACTUARY", "STEWARD", "AGENT")):
        raise PermissionDenied
    return render(request, "workflow/process.html", {"inst": inst, "events": inst.events.all(), "tasks": inst.tasks.select_related("assignee")})


# ---------------------------------------------------------------- scheduler entry point (Azure Data Factory, nightly)
@csrf_exempt
@require_POST
def ops_run_pipeline(request):
    """POST /ops/run-pipeline/ with header X-Pipeline-Token: expires old quotes and binders, then runs the pipeline (trigger SCHEDULE).
    No session or login: the token (a Key Vault secret) is the only credential, compared in constant time."""
    import hmac
    from django.conf import settings
    token = settings.PIPELINE_TOKEN
    if not token or not hmac.compare_digest(token, request.headers.get("X-Pipeline-Token", "")):
        return JsonResponse({"error": "forbidden"}, status=403)
    from io import StringIO
    from django.core.management import call_command
    out = StringIO()
    call_command("expire_quotes", stdout=out)                    # nightly housekeeping (BPMN timer events)
    r = pipeline.run(trigger="SCHEDULE", user="scheduler")
    return JsonResponse({"run": r.id, "status": r.status, "summary": r.summary, "housekeeping": out.getvalue().strip()})
