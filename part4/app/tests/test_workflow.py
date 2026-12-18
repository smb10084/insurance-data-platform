"""Use-case tests: quote -> application -> underwriting -> binder -> payment -> policy, business rules, triggers."""
from datetime import date
from decimal import Decimal
from django.contrib.auth.models import User
from django.db import connection, DatabaseError, transaction
from django.test import TestCase
from core.models import (Customer, CustomerCondition, Contract, ContractBenefit, ContractPremium, ContractingPartyInRole, ProductionCredit,
                         ModelVersion, RateAdjustment, Quote)
from workflow.models import PolicyApplication, PaymentTransaction, WorkflowEvent, RatebookRate
from workflow.services import quoting, policy, actuarial, engine

JAN = date(2027, 1, 1)


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.act = User.objects.get(username="act.patel")
        cls.uw = User.objects.get(username="uw.chen")
        actuarial.approve(ModelVersion.objects.get(version="2.0"), user=cls.act, effective_date=JAN, note="test approval")

    def quote(self, cust_id, county, hosp=1000, ci=0, tobacco=False):
        c = Customer.objects.get(pk=cust_id)
        q = quoting.create_quote(actor="t", channel="WEB", county_fips=county, first_name=c.first_name, last_name=c.last_name, dob=c.dob, email="",
                                 coverage_start=JAN, hosp_benefit=hosp, ci_amount=ci, tobacco=tobacco, customer=c)
        quoting.accept_quote(q, "t")
        return q, c


class PricingTests(Base):
    def test_price_is_ratebook_times_approved_county_factor(self):
        q, c = self.quote(13, "01073", hosp=2000, ci=20000)
        r = q.request
        factor = RateAdjustment.objects.get(model__version="2.0", county_id="01073").factor
        self.assertEqual(r.county_factor, factor)
        base = RatebookRate.objects.get(plan_name="HOSP-BASE", age_min__lte=r.issue_age, age_max__gte=r.issue_age, benefit_level=2000).monthly_premium
        self.assertEqual(r.hosp_base_premium, base)
        self.assertEqual(q.quoted_modal_premium, (base * factor).quantize(Decimal("0.01")) + r.ci_modal_premium)

    def test_explanation_adds_up_to_the_factor(self):
        q, _ = self.quote(7, "34017")
        ex = q.request.explanation
        self.assertAlmostEqual(sum(d["effect_pct"] for d in ex["drivers"]) + ex["other_pct"], (ex["factor"] - 1) * 100, places=1)
        self.assertNotIn("race", [d["measure"] for d in ex["drivers"]])

    def test_issue_age_rule(self):
        with self.assertRaises(quoting.QuoteError):
            quoting.price("34017", date(1950, 1, 1), JAN, 1000)

    def test_unrated_county_uses_neutral_factor(self):
        RateAdjustment.objects.filter(county_id="01001", status="APPROVED").update(status="SUPERSEDED")
        p = quoting.price("01001", date(1990, 1, 1), JAN, 1000)
        self.assertEqual(p["factor"], Decimal("1.0"))


class UnderwritingTests(Base):
    def submit(self, q, c, zip_code, declared=(), consent=True, ci=None):
        return policy.submit_application(q, actor="t", zip_code=zip_code, declared=list(declared), declared_none=not declared, consent=consent,
                                         tobacco=False, signed_name=f"{c.first_name} {c.last_name}", customer=c)

    def test_clean_small_case_is_straight_through_and_issues(self):
        q, c = self.quote(13, "01073", ci=10000)
        app = self.submit(q, c, "35203")
        self.assertEqual((app.uw_route, app.status), ("STP", "BINDER"))
        policy.sign_binder(app.binder, actor="t", typed_name="Sam Ortiz", agree=True)
        contract, pt = policy.pay_and_issue(app.binder, actor="t", method="CARD", number="4242424242424242")
        self.assertEqual(contract.line_of_business, "AH")
        self.assertEqual(ContractBenefit.objects.filter(contract=contract).count(), 2)
        self.assertEqual(sum(p.modal_premium for p in ContractPremium.objects.filter(contract_number=contract.pk)), q.quoted_modal_premium)
        self.assertEqual(set(ContractingPartyInRole.objects.filter(contract=contract).values_list("role", flat=True)), {"OWNER", "PAYER", "INSURED"})
        self.assertEqual(ProductionCredit.objects.filter(contract_number=contract.pk).count(), 2)
        self.assertEqual(q.request.workflow.state, "ISSUED")

    def test_nondisclosure_is_detected_from_records_on_file(self):
        q, c = self.quote(7, "34017")
        app = self.submit(q, c, "07302")
        self.assertEqual(app.uw_route, "REFER")
        self.assertEqual({f["condition"] for f in app.disclosure_findings}, {"CARDIOVASCULAR", "DIABETES"})

    def test_old_evidence_outside_lookback_is_ignored(self):
        # Shannon Lee's only record is a 2020 underwriting note: older than the 5-year look-back
        self.assertEqual(policy.evidence_on_file(Customer.objects.get(pk=1), today=date(2026, 12, 12)), {})

    def test_amount_above_automatic_limit_is_referred(self):
        q, c = self.quote(13, "01073", ci=30000)
        app = self.submit(q, c, "35203")
        self.assertTrue(any("automatic limit" in r for r in app.uw_reasons))

    def test_underwriter_decision_needs_a_note_and_writes_audit(self):
        q, c = self.quote(7, "34017")
        app = self.submit(q, c, "07302")
        with self.assertRaises(policy.PolicyError):
            policy.decide(app, user=self.uw, decision="APPROVE", note="")
        policy.decide(app, user=self.uw, decision="APPROVE_EXCL", note="ok", exclusions=["DIABETES"])
        self.assertTrue(WorkflowEvent.objects.filter(instance=q.request.workflow, actor="uw.chen", to_state="APPROVED").exists())
        self.assertEqual(app.binder.terms["exclusions"], ["Diabetes"])

    def test_zip_must_be_in_quoted_county(self):
        q, c = self.quote(13, "01073")
        with self.assertRaises(policy.PolicyError):
            self.submit(q, c, "07302")

    def test_unlicensed_state_cannot_be_written(self):
        with self.assertRaises(policy.PolicyError):
            policy.servicing_agent("TX")

    def test_ny_business_is_written_by_the_new_york_company(self):
        agent, company, wn, sit = policy.servicing_agent("NY")
        self.assertEqual((company, wn), ("NYC", "W-NY-3002"))

    def test_card_number_is_never_stored(self):
        q, c = self.quote(13, "01073")
        app = self.submit(q, c, "35203")
        policy.sign_binder(app.binder, actor="t", typed_name="Sam Ortiz", agree=True)
        policy.pay_and_issue(app.binder, actor="t", method="CARD", number="4242 4242 4242 4242")
        with connection.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM PaymentTransaction WHERE payment_token LIKE %s OR last4 <> '4242'", ["%4242424242%"])
            self.assertEqual(cur.fetchone()[0], 0)
            cur.execute("SELECT COUNT(*) FROM Contract WHERE PaymentToken LIKE %s", ["%4242424242%"])
            self.assertEqual(cur.fetchone()[0], 0)

    def test_declined_payment_keeps_binder_open(self):
        q, c = self.quote(13, "01073")
        app = self.submit(q, c, "35203")
        policy.sign_binder(app.binder, actor="t", typed_name="Sam Ortiz", agree=True)
        contract, pt = policy.pay_and_issue(app.binder, actor="t", method="CARD", number="4000000000000002")
        self.assertIsNone(contract)
        self.assertEqual(pt.status, "DECLINED")
        self.assertEqual(q.request.workflow.state, "BINDER_SIGNED")


class DatabaseRuleTests(Base):
    def test_trigger_refuses_health_data_without_consent(self):
        c = Customer.objects.create(party_type="PERSON", first_name="No", last_name="Consent", dob=date(1990, 1, 1))
        with self.assertRaises(DatabaseError), transaction.atomic():
            CustomerCondition.objects.create(customer=c, condition_id="DIABETES", source="DECLARED", first_recorded=date.today())

    def test_trigger_refuses_contract_with_wrong_line_of_business(self):
        with self.assertRaises(DatabaseError), transaction.atomic():
            Contract.objects.create(contract_number="X-1", line_of_business="LIFE", series_name="HEALTH", plan_name="HOSP-BASE",
                                    app_sign_date=JAN, issue_date=JAN, activity_status="INFORCE", billing_method="DIRECT", billing_mode="MONTHLY")

    def test_check_constraint_bounds_rate_factor(self):
        with self.assertRaises(DatabaseError), transaction.atomic():
            RateAdjustment.objects.filter(county_id="34017", model__version="2.0").update(factor=Decimal("1.5"))

    def test_workflow_refuses_illegal_transition(self):
        q, _ = self.quote(13, "01073")
        with self.assertRaises(engine.WorkflowError):
            engine.move(q.request.workflow, "ISSUED", "t")

    def test_expired_quote_cannot_be_accepted(self):
        c = Customer.objects.get(pk=13)
        q = quoting.create_quote(actor="t", channel="WEB", county_fips="01073", first_name="Sam", last_name="Ortiz", dob=c.dob, email="",
                                 coverage_start=JAN, hosp_benefit=1000, ci_amount=0, tobacco=False, customer=c)
        q.request.valid_until = date(2026, 1, 1); q.request.save()
        with self.assertRaises(quoting.QuoteError):
            quoting.accept_quote(q, "t")
        self.assertEqual(Quote.objects.get(pk=q.pk).status, "EXPIRED")


class ActuarialTests(Base):
    def test_approval_supersedes_and_withdraws(self):
        self.assertEqual(RateAdjustment.objects.filter(model__version="1.0", status="SUPERSEDED").count(), 8)
        self.assertEqual(RateAdjustment.objects.filter(model__version="1.0", status="WITHDRAWN").count(), 368)
        self.assertEqual(ModelVersion.objects.get(model_name="county_chronic_risk_index", version="1.0").status, "RETIRED")
        self.assertEqual(ModelVersion.objects.get(model_name="aps_condition_text", version="1.0").status, "APPROVED")   # other model family untouched

    def test_no_retroactive_effective_date(self):
        m = ModelVersion.objects.get(version="2.0")
        m.status = "CANDIDATE"; m.save()
        with self.assertRaises(actuarial.ApprovalError):
            actuarial.approve(m, user=self.act, effective_date=date(2026, 1, 1), note="x")
