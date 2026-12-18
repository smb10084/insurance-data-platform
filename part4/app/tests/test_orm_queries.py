"""ORM optimization tests: page query counts stay constant as data grows (no N+1), set-based updates."""
from datetime import date
from django.contrib.auth.models import User
from django.db import connection
from django.test import TestCase, Client
from django.test.utils import CaptureQueriesContext
from core.models import Customer, Quote, ModelVersion
from workflow.services import quoting, policy, actuarial

JAN = date(2027, 1, 1)


class QueryCountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        actuarial.approve(ModelVersion.objects.get(version="2.0"), user=User.objects.get(username="act.patel"), effective_date=JAN, note="t")

    def make_referred(self, n):
        c = Customer.objects.get(pk=7)
        for _ in range(n):
            q = quoting.create_quote(actor="t", channel="WEB", county_fips="34017", first_name="James", last_name="Warbucks", dob=c.dob, email="",
                                     coverage_start=JAN, hosp_benefit=1000, ci_amount=0, tobacco=False, customer=c)
            quoting.accept_quote(q, "t")
            policy.submit_application(q, actor="t", zip_code="07302", declared=[], declared_none=True, consent=True, tobacco=False,
                                      signed_name="James Warbucks", customer=c)

    def count(self, client, url):
        with CaptureQueriesContext(connection) as ctx:
            self.assertEqual(client.get(url).status_code, 200)
        return len(ctx.captured_queries)

    def test_underwriting_queue_is_constant(self):
        cl = Client(); cl.login(username="uw.chen", password="Demo!2026")
        self.make_referred(2); small = self.count(cl, "/underwriting/")
        self.make_referred(8); large = self.count(cl, "/underwriting/")
        self.assertEqual(small, large)

    def test_customer_home_is_constant(self):
        cl = Client(); cl.login(username="james", password="Demo!2026")
        self.make_referred(1); small = self.count(cl, "/")
        self.make_referred(6); large = self.count(cl, "/")
        self.assertEqual(small, large)

    def test_naive_loop_is_n_plus_one(self):
        self.make_referred(5)
        with CaptureQueriesContext(connection) as naive:
            [(q.county.county_name, q.request.issue_age) for q in Quote.objects.filter(customer_id=7, request__isnull=False)]
        with CaptureQueriesContext(connection) as opt:
            [(q.county.county_name, q.request.issue_age) for q in Quote.objects.filter(customer_id=7, request__isnull=False).select_related("county", "request")]
        self.assertEqual(len(opt), 1)
        self.assertGreaterEqual(len(naive), 1 + 2 * 5)

    def test_quote_is_a_fixed_number_of_statements(self):
        c = Customer.objects.get(pk=13)
        with CaptureQueriesContext(connection) as ctx:
            quoting.create_quote(actor="t", channel="WEB", county_fips="01073", first_name="Sam", last_name="Ortiz", dob=c.dob, email="",
                                 coverage_start=JAN, hosp_benefit=1000, ci_amount=10000, tobacco=False, customer=c)
        self.assertLessEqual(len(ctx.captured_queries), 16)
