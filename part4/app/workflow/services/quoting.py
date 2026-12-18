"""Use case UC-Q1 Request a quote / UC-Q2 Accept a quote.

Price = ratebook base premium (plan, issue-age band, benefit level, tobacco class)
        x county factor (the APPROVED RateAdjustment in force on the coverage start date, produced by the ML model)
The quote stores its explanation: base cells, factor, model version, and the inputs that moved the factor.
"""
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from django.db.models import Q
from core.models import Quote, RateAdjustment, GeoCounty, Measure
from riskengine.models import CountyFactorDriver
from workflow.models import BusinessRule, RatebookRate, QuoteRequest
from workflow.services import engine

SERIES, BASE_PLAN, RIDER = "HEALTH", "HOSP-BASE", "DREAD-DISEASE"
CENT = Decimal("0.01")
PLAIN = {"PLACES_SMOKING": "adult smoking", "PLACES_BINGE": "binge drinking", "PLACES_LPA": "physical inactivity", "PLACES_SLEEP": "short sleep",
         "PLACES_DEPRESSION": "depression", "CHR_AGE65": "population aged 65+", "CHR_RURAL": "rural population", "CHR_INCOME": "median household income",
         "CHR_CHILD_POVERTY": "child poverty", "CHR_UNINSURED": "uninsured population", "CHR_PM25": "fine-particle air pollution",
         "CHR_FOOD_ENV": "food environment index", "CHR_FOOD_INSECURE": "food insecurity", "CHR_EXERCISE_ACCESS": "access to exercise"}


class QuoteError(Exception):
    pass


def first_of_next_month(d=None):
    d = d or date.today()
    return date(d.year + (d.month == 12), d.month % 12 + 1, 1)


def age_on(dob, d):
    return d.year - dob.year - ((d.month, d.day) < (dob.month, dob.day))


def ratebook(plan, age, level, tobacco, on):
    cell = (RatebookRate.objects.filter(series_name=SERIES, plan_name=plan, benefit_level=level, tobacco=tobacco,
                                        age_min__lte=age, age_max__gte=age, effective_date__lte=on)
            .order_by("-effective_date").only("monthly_premium", "age_min", "age_max").first())
    if cell is None:
        raise QuoteError(f"No filed rate for {plan}, age {age}, benefit {level:,}, tobacco={tobacco} on {on}.")
    return cell


def county_factor(county_fips, on):
    """The approved factor in force on the coverage date. One indexed lookup on ix_rate_lookup
    (SeriesName, PlanName, CountyFIPS, Status, EffectiveDate, Factor) - a covering index, no table access."""
    ra = (RateAdjustment.objects.filter(series_name=SERIES, plan_name=BASE_PLAN, county_id=county_fips, status="APPROVED", effective_date__lte=on)
          .select_related("model").order_by("-effective_date", "-rate_adj_id").first())
    return ra


def explain(ra, county_fips, top=4):
    if ra is None:
        return dict(factor=float(BusinessRule.get("UNRATED_COUNTY_FACTOR", 1)), drivers=[], other_pct=0.0,
                    note="No approved county factor for this date: the neutral factor applies.")
    allrows = list(CountyFactorDriver.objects.filter(model_id=ra.model_id, county_id=county_fips).order_by("rank").select_related("measure"))
    rows, total = allrows[:top], sum(float(r.contribution) for r in allrows)
    drivers = [dict(measure=r.measure_id, name=PLAIN.get(r.measure_id, r.measure.measure_name), unit=r.measure.unit,
                    county_value=float(r.county_value), peer_mean=float(r.peer_mean), effect_pct=round(float(r.contribution) * 100, 2),
                    direction="higher" if r.county_value > r.peer_mean else "lower") for r in rows]
    shown = sum(d["effect_pct"] for d in drivers)
    return dict(factor=float(ra.factor), drivers=drivers, other_pct=round((float(ra.factor) - 1) * 100 - shown, 2),
                model=f"v{ra.model.version}", model_id=ra.model_id, rate_adj_id=ra.rate_adj_id, effective_date=str(ra.effective_date),
                total_model_pct=round(total * 100, 2))


def price(county_fips, dob, coverage_start, hosp_benefit, ci_amount=0, tobacco=False):
    age = age_on(dob, coverage_start)
    lo, hi = int(BusinessRule.get("MIN_ISSUE_AGE", 18)), int(BusinessRule.get("MAX_ISSUE_AGE", 64))
    if not lo <= age <= hi:
        raise QuoteError(f"Issue age {age} is outside the issue ages {lo}-{hi}.")
    hosp = ratebook(BASE_PLAN, age, hosp_benefit, False, coverage_start)
    ci = ratebook(RIDER, age, ci_amount, tobacco, coverage_start) if ci_amount else None
    ra = county_factor(county_fips, coverage_start)
    ex = explain(ra, county_fips)
    f = Decimal(str(ex["factor"]))
    hosp_m = (hosp.monthly_premium * f).quantize(CENT, ROUND_HALF_UP)
    ci_m = (ci.monthly_premium * f).quantize(CENT, ROUND_HALF_UP) if ci else Decimal("0.00")
    ex.update(age=age, age_band=f"{hosp.age_min}-{hosp.age_max}", hosp_base=float(hosp.monthly_premium), ci_base=float(ci.monthly_premium) if ci else 0.0,
              hosp_monthly=float(hosp_m), ci_monthly=float(ci_m), total=float(hosp_m + ci_m), coverage_start=str(coverage_start),
              privacy="This price uses your age, the benefits you chose, tobacco use (critical-illness rider only) and public statistics "
                      "for your county. It does not use your health history, sex, race, ethnicity or income.")
    return dict(age=age, hosp=hosp, ci=ci, ra=ra, factor=f, hosp_m=hosp_m, ci_m=ci_m, total=hosp_m + ci_m, explanation=ex)


@engine.atomic
def create_quote(*, actor, channel, county_fips, first_name, last_name, dob, email, coverage_start, hosp_benefit, ci_amount, tobacco,
                 customer=None, agent=None, account=None):
    county = GeoCounty.objects.get(pk=county_fips)
    p = price(county_fips, dob, coverage_start, hosp_benefit, ci_amount, tobacco)
    q = Quote.objects.create(customer=customer, series_name=SERIES, plan_name=BASE_PLAN, county=county, quoted_at=datetime.now().replace(microsecond=0),
                             base_modal_premium=p["hosp"].monthly_premium + (p["ci"].monthly_premium if p["ci"] else 0), rate_adj=p["ra"],
                             quoted_modal_premium=p["total"], status="OFFERED")
    inst = engine.start("QUOTE_TO_POLICY", f"Q-{q.quote_id}", "QUOTED", actor, quote_id=q.quote_id, channel=channel)
    QuoteRequest.objects.create(
        quote=q, workflow=inst, channel=channel, account=account, agent=agent, first_name=first_name, last_name=last_name, dob=dob,
        issue_age=p["age"], email=email or "", state_code=county.state_code, coverage_start=coverage_start, hosp_benefit=hosp_benefit,
        ci_amount=ci_amount, tobacco=tobacco, hosp_base_premium=p["hosp"].monthly_premium,
        ci_base_premium=p["ci"].monthly_premium if p["ci"] else 0, county_factor=p["factor"], ci_modal_premium=p["ci_m"],
        total_modal_premium=p["total"], model=p["ra"].model if p["ra"] else None, explanation=p["explanation"],
        valid_until=date.today() + timedelta(days=int(BusinessRule.get("QUOTE_VALID_DAYS", 30))), created_by=actor)
    return q


def accept_quote(quote, actor):
    req = quote.request
    if quote.status != "OFFERED":
        raise QuoteError(f"Quote {quote.quote_id} is {quote.status}, not OFFERED.")
    if req.valid_until < date.today():
        with engine.atomic():          # the expiry is committed even though the acceptance fails
            quote.status = "EXPIRED"; quote.save(update_fields=["status"])
            engine.move(req.workflow, "EXPIRED", "system", reason="validity period ended")
            engine.cancel_open_tasks(req.workflow, "quote expired")
        raise QuoteError("This quote has expired; please request a new one (rates may have changed).")
    return _accept(quote, req, actor)


@engine.atomic
def _accept(quote, req, actor):
    quote.status = "ACCEPTED"
    quote.save(update_fields=["status"])
    engine.move(req.workflow, "ACCEPTED", actor)
    engine.add_task(req.workflow, "Complete application", "CUSTOMER" if req.channel == "WEB" else "AGENT", link=f"/quote/{quote.quote_id}/apply/")
    return quote


def expire_quotes(today=None):
    today = today or date.today()
    n = 0
    for req in QuoteRequest.objects.filter(quote__status="OFFERED", valid_until__lt=today).select_related("quote", "workflow"):
        req.quote.status = "EXPIRED"; req.quote.save(update_fields=["status"])
        engine.move(req.workflow, "EXPIRED", "scheduler", reason="validity period ended")
        engine.cancel_open_tasks(req.workflow, "quote expired")
        n += 1
    return n
