"""Use cases UC-A1 Submit application, UC-U1 Underwrite, UC-B1 Issue / sign binder, UC-P1 Pay initial premium,
UC-I1 Issue policy. Every function is one database transaction (transaction.atomic): either the whole step is
recorded (rows, workflow state, audit event, next task) or nothing is.
"""
import hashlib
import re
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from django.db import IntegrityError, OperationalError, DatabaseError
from core.models import (Customer, CustomerConsent, CustomerCondition, CustomerDocument, DocumentCondition, ZipCounty, WritingNumber,
                         ManagerContract, Contract, ContractBenefit, ContractPremium, ContractingPartyInRole, BenefitProductionUnit,
                         ProductionCredit, License, ChronicCondition)
from workflow.models import BusinessRule, PolicyApplication, Binder, PaymentTransaction, WorkflowTask
from workflow.services import engine
from workflow.services.quoting import RIDER, BASE_PLAN, SERIES
from riskengine import lake
from riskengine.pipeline import ingest_document


class PolicyError(Exception):
    pass


# ---------------------------------------------------------------- identity, licensing, evidence
def match_or_create_customer(req, zip_code, existing=None):
    """Identity resolution (MDM-lite): same last name + date of birth + ZIP is the same person.
    Matching matters for underwriting: a returning applicant brings their evidence history."""
    if existing:
        return existing, False
    c = Customer.objects.filter(party_type="PERSON", last_name__iexact=req.last_name, dob=req.dob, residence_zip_id=zip_code).first()
    if c:
        return c, True
    return Customer.objects.create(party_type="PERSON", last_name=req.last_name, first_name=req.first_name, dob=req.dob, email=req.email or None,
                                   residence_zip_id=zip_code, preferred_language="en"), False


def servicing_agent(state, preferred=None):
    """Rule: the writing agent must hold an active licence in the applicant's state. NY business is written by the
    New York company (NYC); everything else by COL. Prefer the agent on the quote, else the licensed agent with the
    fewest open applications (simple round-robin)."""
    company = "NYC" if state == "NY" else "COL"
    wn = WritingNumber.objects.filter(company_id=company, license_state=state).select_related("associate")
    licensed = {w.associate_id: w for w in wn if License.objects.filter(associate_id=w.associate_id, license_state=state, expiration_date__isnull=True).exists()}
    if not licensed:
        raise PolicyError(f"No agent holds a {state} licence with a {company} writing number; the application cannot be written.")
    if preferred and preferred.associate_id in licensed:
        w = licensed[preferred.associate_id]
    else:
        load = {a: PolicyApplication.objects.filter(servicing_agent_id=a).exclude(status__in=["ISSUED", "DECLINED", "WITHDRAWN"]).count() for a in licensed}
        w = licensed[min(load, key=lambda a: (load[a], a))]
    mc = ManagerContract.objects.filter(company_code=w.company_id, writing_number=w.writing_number).order_by("sit_code").first()
    return w.associate, w.company_id, w.writing_number, mc.sit_code


def evidence_on_file(customer, today=None):
    """Conditions found in the applicant's documents (NLP, not negated) or recorded from an APS, within the look-back."""
    years = int(BusinessRule.get("NONDISCLOSURE_LOOKBACK_YRS", 5))
    since = (today or date.today()) - timedelta(days=365 * years)
    found = {}
    for dc in (DocumentCondition.objects.filter(document__customerdocument__customer=customer, negated=False, document__document_date__gte=since)
               .select_related("document")):
        found.setdefault(dc.condition_id, []).append(f"document {dc.document_id} ({dc.document.doc_type}, {dc.document.document_date}), "
                                                     f"NLP confidence {dc.confidence}")
    for cc in CustomerCondition.objects.filter(customer=customer, first_recorded__gte=since).exclude(source="DECLARED"):
        found.setdefault(cc.condition_id, []).append(f"{cc.source} record from {cc.first_recorded}")
    return found


# ---------------------------------------------------------------- UC-A1 submit application
@engine.atomic
def submit_application(quote, *, actor, zip_code, declared, declared_none, consent, tobacco, signed_name, evidence_file=None,
                       customer=None, preferred_agent=None):
    req = quote.request
    if quote.status != "ACCEPTED":
        raise PolicyError("Only an accepted quote can become an application.")
    if not ZipCounty.objects.filter(zip_id=zip_code, county_id=quote.county_id).exists():
        raise PolicyError(f"ZIP {zip_code} is not in {quote.county} (HUD ZIP-county crosswalk); the quote was priced for that county.")
    if tobacco != req.tobacco and req.ci_amount:
        raise PolicyError("Tobacco answer differs from the quote; please request a new quote with the correct tobacco class.")
    if not signed_name.strip() or signed_name.strip().lower() != f"{req.first_name} {req.last_name}".lower():
        raise PolicyError(f"Please sign with the applicant's full name exactly as quoted: {req.first_name} {req.last_name}.")
    if (declared or evidence_file) and not consent:
        raise PolicyError("Health-history consent is required to record declared conditions or medical evidence.")
    cust, matched = match_or_create_customer(req, zip_code, customer)
    if quote.customer_id is None:
        quote.customer = cust
        quote.save(update_fields=["customer"])
    now = datetime.now().replace(microsecond=0)
    if consent and not CustomerConsent.objects.filter(customer=cust, consent_type="HEALTH_HISTORY", revoked_at__isnull=True).exists():
        CustomerConsent.objects.create(customer=cust, consent_type="HEALTH_HISTORY", granted_at=now)
    try:   # trigger trg_health_consent is the last line of defence: no consent, no health data
        for code in declared:
            CustomerCondition.objects.get_or_create(customer=cust, condition_id=code, source="DECLARED", defaults={"first_recorded": date.today()})
    except (OperationalError, IntegrityError, DatabaseError) as e:
        raise PolicyError(f"Database refused to store health data: {e.args[-1] if e.args else e}")
    if evidence_file is not None:
        d = lake.ensure("bronze", "ins_aps", f"ingest_date={date.today()}")
        name = re.sub(r"[^A-Za-z0-9_.-]", "_", Path(evidence_file.name).stem)[:40]
        path = d / f"upload_c{cust.customer_id}_q{quote.quote_id}_{name}.txt"
        with open(path, "wb") as f:
            for chunk in evidence_file.chunks():
                f.write(chunk)
        ingest_document(path, cust, actor)
    agent, company, wnum, sit = servicing_agent(req.state_code, preferred_agent or req.agent)
    app = PolicyApplication.objects.create(quote=quote, customer=cust, residence_zip=zip_code, tobacco=tobacco, declared_conditions=list(declared),
                                           declared_none=declared_none, consent_health=consent, signed_name=signed_name.strip(),
                                           servicing_agent=agent, writing_company_code=company, writing_number=wnum, writing_sit_code=sit)
    inst = req.workflow
    engine.complete_tasks(inst, "Complete application", None, "SUBMITTED")
    engine.move(inst, "APPLIED", actor, application_id=app.id, customer_id=cust.customer_id, identity_matched=matched)
    route(app, actor)
    return app


def route(app, actor):
    """Business rules decide straight-through processing (STP) or referral to an underwriter."""
    req = app.quote.request
    reasons = []
    names = dict(ChronicCondition.objects.values_list("condition_code", "condition_name"))
    if app.declared_conditions:
        reasons.append("Applicant declared: " + ", ".join(names[c] for c in app.declared_conditions))
    evidence = evidence_on_file(app.customer)
    findings = [dict(condition=c, name=names[c], evidence=v) for c, v in sorted(evidence.items()) if c not in app.declared_conditions]
    if findings:
        reasons.append("Possible non-disclosure: evidence on file shows " + ", ".join(f["name"] for f in findings) + " not declared")
    if req.ci_amount > BusinessRule.get("UW_AUTO_MAX_CI", 25000):
        reasons.append(f"Critical-illness amount ${req.ci_amount:,} is above the ${int(BusinessRule.get('UW_AUTO_MAX_CI')):,} automatic limit")
    if req.hosp_benefit > BusinessRule.get("UW_AUTO_MAX_HOSP", 2000):
        reasons.append(f"Hospital benefit ${req.hosp_benefit:,} is above the ${int(BusinessRule.get('UW_AUTO_MAX_HOSP')):,} automatic limit")
    if req.ci_amount and req.issue_age >= BusinessRule.get("UW_AGE_REFER", 60):
        reasons.append(f"Issue age {req.issue_age} with a critical-illness rider")
    app.uw_reasons, app.disclosure_findings = reasons, findings
    inst = req.workflow
    if reasons:
        app.uw_route, app.status = "REFER", "UW_REVIEW"
        app.save()
        engine.move(inst, "UW_REVIEW", "rules-engine", reasons=reasons)
        engine.add_task(inst, "Underwrite application", "UNDERWRITER", link=f"/underwriting/{app.id}/", note="; ".join(reasons))
    else:
        app.uw_route, app.decision, app.decision_by, app.decision_at = "STP", "APPROVE", "rules-engine", datetime.now()
        app.decision_note = "Straight-through: no declared conditions, no adverse evidence, amounts within automatic limits."
        app.status = "APPROVED"
        app.save()
        engine.move(inst, "APPROVED", "rules-engine", route="STP")
        issue_binder(app, "rules-engine")


# ---------------------------------------------------------------- UC-U1 underwriting decision
@engine.atomic
def decide(app, *, user, decision, note, exclusions=()):
    if app.status != "UW_REVIEW":
        raise PolicyError("This application is not waiting for underwriting.")
    if decision not in ("APPROVE", "APPROVE_EXCL", "DECLINE"):
        raise PolicyError("Unknown decision.")
    if decision == "APPROVE_EXCL" and not exclusions:
        raise PolicyError("Choose at least one condition to exclude.")
    if not note.strip():
        raise PolicyError("A decision note is required (accountability).")
    app.decision, app.decision_by, app.decision_at, app.decision_note = decision, user.username, datetime.now(), note.strip()
    app.exclusions = list(exclusions) if decision == "APPROVE_EXCL" else []
    inst = app.quote.request.workflow
    engine.complete_tasks(inst, "Underwrite application", user, decision, note)
    if decision == "DECLINE":
        app.status = "DECLINED"; app.save()
        engine.move(inst, "DECLINED", user.username, note=note)
        return app
    app.status = "APPROVED"; app.save()
    engine.move(inst, "APPROVED", user.username, decision=decision, exclusions=app.exclusions)
    issue_binder(app, user.username)
    return app


# ---------------------------------------------------------------- UC-B1 binder
def issue_binder(app, actor):
    req = app.quote.request
    names = dict(ChronicCondition.objects.values_list("condition_code", "condition_name"))
    b = Binder.objects.create(binder_number=f"B-{date.today():%Y}-{app.id:05d}", application=app,
                              valid_until=date.today() + timedelta(days=int(BusinessRule.get("BINDER_VALID_DAYS", 30))),
                              terms=dict(plan="Hospital indemnity (HOSP-BASE)", hosp_benefit=req.hosp_benefit, ci_amount=req.ci_amount,
                                         monthly_premium=float(req.total_modal_premium), coverage_start=str(req.coverage_start),
                                         exclusions=[names[c] for c in app.exclusions],
                                         condition="Coverage is bound from the coverage start date once the binder is signed and the first premium is paid."))
    app.status = "BINDER"; app.save(update_fields=["status"])
    engine.move(req.workflow, "BINDER_ISSUED", actor, binder=b.binder_number)
    engine.add_task(req.workflow, "Sign binder and pay", "CUSTOMER" if req.channel == "WEB" else "AGENT", link=f"/binder/{b.binder_number}/")
    return b


@engine.atomic
def sign_binder(binder, *, actor, typed_name, agree):
    app, req = binder.application, binder.application.quote.request
    if binder.status != "ISSUED":
        raise PolicyError(f"Binder is {binder.status}.")
    if binder.valid_until < date.today():
        binder.status = "EXPIRED"; binder.save(); engine.move(req.workflow, "EXPIRED", "system")
        raise PolicyError("The binder has expired.")
    if not agree or typed_name.strip().lower() != f"{req.first_name} {req.last_name}".lower():
        raise PolicyError("Type the applicant's full name and accept the terms to sign.")
    binder.status, binder.signed_at, binder.signed_name = "SIGNED", datetime.now(), typed_name.strip()
    binder.save()
    engine.move(req.workflow, "BINDER_SIGNED", actor, signed_name=binder.signed_name)
    return binder


# ---------------------------------------------------------------- UC-P1 payment (tokenized) and UC-I1 issue
def luhn_ok(num):
    d = [int(x) for x in num][::-1]
    return (sum(d[0::2]) + sum(sum(divmod(2 * x, 10)) for x in d[1::2])) % 10 == 0


def tokenize(method, number):
    """Stand-in for the payment gateway (e.g. Stripe / Braintree vault): the number never reaches the database."""
    return "tok_" + hashlib.sha256(f"{method}:{number}:vault-salt".encode()).hexdigest()[:24]


@engine.atomic
def pay_and_issue(binder, *, actor, method, number):
    app, req = binder.application, binder.application.quote.request
    if binder.status != "SIGNED":
        raise PolicyError("Sign the binder first.")
    num = re.sub(r"\D", "", number or "")
    if method == "CARD" and (len(num) < 13 or not luhn_ok(num)):
        raise PolicyError("Card number is not valid.")
    if method == "ACH" and len(num) < 6:
        raise PolicyError("Bank account number is not valid.")
    token = tokenize(method, num)
    declined = num.endswith("0002")          # test number for a gateway decline
    pt = PaymentTransaction.objects.create(application=app, amount=req.total_modal_premium, method=method, payment_token=token, last4=num[-4:],
                                           status="DECLINED" if declined else "CAPTURED", gateway_ref=f"GW{app.id:06d}{PaymentTransaction.objects.count() + 1:04d}")
    if declined:
        engine.log(req.workflow, actor, "PAYMENT_DECLINED", last4=num[-4:])
        return None, pt
    engine.move(req.workflow, "PAID", actor, amount=float(pt.amount), last4=pt.last4)
    contract = issue_policy(app, pt, actor)
    return contract, pt


def issue_policy(app, pt, actor):
    """Writes the Part III policy tables. Triggers trg_contract_lob (N1) and trg_base_benefit_plan (O6) check the rows."""
    req, today = app.quote.request, date.today()
    number = f"H-{5000 + app.id}"
    c = Contract.objects.create(contract_number=number, line_of_business="AH", series_name=SERIES, plan_name=BASE_PLAN, account=req.account,
                                app_sign_date=app.submitted_at.date(), issue_date=today, activity_status="INFORCE",
                                billing_method="DIRECT" if pt.method == "CARD" else "BANKDRAFT", payment_token=pt.payment_token, billing_mode="MONTHLY")
    benefits = [(1, BASE_PLAN, req.total_modal_premium - req.ci_modal_premium)]
    if req.ci_amount:
        benefits.append((2, RIDER, req.ci_modal_premium))
    unit = ManagerContract.objects.get(company_code=app.writing_company_code, writing_number=app.writing_number, sit_code=app.writing_sit_code).hier_unit
    for seq, plan, prem in benefits:
        ContractBenefit.objects.create(contract=c, benefit_seq=seq, series_name=SERIES, plan_name=plan, writing_company_code=app.writing_company_code,
                                       writing_number=app.writing_number, writing_sit_code=app.writing_sit_code, added_date=req.coverage_start,
                                       benefit_status="ACTIVE")
        ContractPremium.objects.create(contract_number=number, benefit_seq=seq, premium_code="P01", modal_premium=prem, start_date=req.coverage_start)
        BenefitProductionUnit.objects.create(contract_number=number, benefit_seq=seq, associate=app.servicing_agent, hier_unit=unit)
        ProductionCredit.objects.create(contract_number=number, benefit_seq=seq, premium_code="P01", associate=app.servicing_agent,
                                        split_percentage=Decimal("100.00"))
    ContractingPartyInRole.objects.bulk_create([ContractingPartyInRole(contract=c, customer=app.customer, role=r, start_date=req.coverage_start)
                                                for r in ("OWNER", "PAYER", "INSURED")])
    app.status, app.contract_number = "ISSUED", number
    app.save(update_fields=["status", "contract_number"])
    engine.complete_tasks(req.workflow, "Sign binder and pay", None, "PAID")
    engine.move(req.workflow, "ISSUED", actor, contract=number)
    return c
