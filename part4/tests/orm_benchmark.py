"""ORM and query optimization measurements for the report (Section 7). Runs against the demo database inside a
transaction that is rolled back, so it leaves no trace.  usage:  cd part4/app && python3 ../tests/orm_benchmark.py"""
import json, os, statistics, sys, time
from datetime import date
from decimal import Decimal
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "insurance_app.settings")
import django
django.setup()
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.contrib.auth.models import User
from core.models import Quote, Customer, CountyMeasure, RateAdjustment, DataAsset, ModelVersion
from workflow.services import quoting

OUT = Path(__file__).resolve().parents[1] / "evidence" / "orm_benchmark.json"
JAN = date(2027, 1, 1)


def timed(fn, reps=5):
    best, n = [], 0
    for _ in range(reps):
        with CaptureQueriesContext(connection) as ctx:
            t = time.perf_counter(); fn(); best.append((time.perf_counter() - t) * 1000)
        n = len(ctx.captured_queries)
    return dict(ms=round(statistics.median(best), 2), statements=n)


def explain(sql, params=()):
    with connection.cursor() as c:
        c.execute("EXPLAIN " + sql, params)
        cols = [d[0] for d in c.description]
        return [dict(zip(cols, r)) for r in c.fetchall()]


res = {}
with transaction.atomic():
    # demo data: 60 quotes for one customer
    if not RateAdjustment.objects.filter(status="APPROVED", model__version__in=["2.0", "3.0"]).exists():
        RateAdjustment.objects.filter(model__version="2.0").update(status="APPROVED", approved_by="bench", effective_date=JAN)
    c = Customer.objects.get(pk=7)
    for _ in range(60):
        quoting.create_quote(actor="bench", channel="WEB", county_fips="34017", first_name="James", last_name="Warbucks", dob=c.dob, email="",
                             coverage_start=JAN, hosp_benefit=1000, ci_amount=0, tobacco=False, customer=c)
    qs = lambda: Quote.objects.filter(customer_id=7, request__isnull=False)
    res["n_plus_one_quote_list"] = dict(
        naive=timed(lambda: [(q.county.county_name, q.request.issue_age, q.request.workflow.state) for q in qs()]),
        select_related=timed(lambda: [(q.county.county_name, q.request.issue_age, q.request.workflow.state)
                                      for q in qs().select_related("county", "request", "request__workflow")]))

    # bulk insert of one data release (1,123 CountyMeasure rows)
    asset = DataAsset.objects.order_by("-asset_id").first()
    rows = list(CountyMeasure.objects.filter(measure_id__in=["CHR_UNINSURED", "CHR_FOOD_ENV", "CHR_FOOD_INSECURE"], period_year=2025)
                .values_list("county_id", "measure_id", "value"))
    def loop_insert(year):
        for f, m, v in rows:
            CountyMeasure(county_id=f, measure_id=m, period_year=year, value=v, asset=asset).save(force_insert=True)
    def bulk_insert(year):
        CountyMeasure.objects.bulk_create([CountyMeasure(county_id=f, measure_id=m, period_year=year, value=v, asset=asset) for f, m, v in rows], batch_size=1000)
    res["insert_release_rows"] = dict(rows=len(rows), save_loop=timed(lambda: (loop_insert(2090), CountyMeasure.objects.filter(period_year=2090).delete()), reps=1),
                                      bulk_create=timed(lambda: (bulk_insert(2091), CountyMeasure.objects.filter(period_year=2091).delete()), reps=3))

    # approving 376 county factors
    v = ModelVersion.objects.get(version="2.0")
    def per_row():
        for ra in RateAdjustment.objects.filter(model=v):
            ra.approved_by = "bench-row"; ra.save(update_fields=["approved_by"])
    res["approve_376_factors"] = dict(per_row_save=timed(per_row, reps=1),
                                      set_based_update=timed(lambda: RateAdjustment.objects.filter(model=v).update(approved_by="bench-set"), reps=3))

    # reading the feature snapshot: model instances vs tuples
    res["read_8k_measure_values"] = dict(model_instances=timed(lambda: list(CountyMeasure.objects.all()), reps=3),
                                         values_list=timed(lambda: list(CountyMeasure.objects.values_list("county_id", "measure_id", "period_year", "value")), reps=3))

    # index use (EXPLAIN) for the two lookups on every quote
    q = RateAdjustment.objects.filter(series_name="HEALTH", plan_name="HOSP-BASE", county_id="34017", status="APPROVED", effective_date__lte=JAN).order_by("-effective_date")
    sql, params = q.query.sql_with_params()
    res["explain_rate_lookup"] = explain(sql, params)
    res["explain_rate_lookup_without_index"] = explain(sql.replace("FROM `RateAdjustment`", "FROM `RateAdjustment` IGNORE INDEX (ix_rate_lookup, fk_RateAdjustment_0)"), params)
    from workflow.models import RatebookRate
    q2 = RatebookRate.objects.filter(series_name="HEALTH", plan_name="HOSP-BASE", benefit_level=1000, tobacco=False, age_min__lte=54, age_max__gte=54, effective_date__lte=JAN)
    sql2, p2 = q2.query.sql_with_params()
    res["explain_ratebook_lookup"] = explain(sql2, p2)
    res["quote_create_statements"] = timed(lambda: quoting.create_quote(actor="bench", channel="WEB", county_fips="34017", first_name="James", last_name="Warbucks",
                                                                         dob=c.dob, email="", coverage_start=JAN, hosp_benefit=1000, ci_amount=10000, tobacco=False, customer=c), reps=5)

    # denormalization: county profile from the summary table vs pivoting the measures
    res["county_profile"] = dict(
        pivot_countymeasure=timed(lambda: list(CountyMeasure.objects.filter(county_id="34017").values_list("measure_id", "period_year", "value")), reps=20),
        summary_table=timed(lambda: connection.cursor().execute("SELECT * FROM mv_county_features WHERE CountyFIPS='34017'"), reps=20))
    transaction.set_rollback(True)

# persistent connections (CONN_MAX_AGE)
from django.db import connections
def reconnect_each():
    for _ in range(20):
        connections["default"].close(); Customer.objects.filter(pk=7).exists()
def persistent():
    for _ in range(20):
        Customer.objects.filter(pk=7).exists()
res["connections_20_requests"] = dict(new_connection_each=timed(reconnect_each, reps=3), persistent=timed(persistent, reps=3))

OUT.parent.mkdir(parents=True, exist_ok=True)
json.dump(res, open(OUT, "w"), indent=1, default=str)
for k, v in res.items():
    if not k.startswith("explain"):
        print(k, v)
for k in ("explain_rate_lookup", "explain_rate_lookup_without_index", "explain_ratebook_lookup"):
    print(k, [(r.get("table"), r.get("type"), r.get("key"), r.get("rows"), r.get("Extra")) for r in res[k]])
