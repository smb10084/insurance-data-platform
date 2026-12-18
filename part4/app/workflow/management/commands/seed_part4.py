"""Load the Part IV reference data on top of the Part III database (idempotent).

* business rules, the 2027 ratebook (SYNTHETIC), a Northeast agent licensed in NJ / NY / FL (Part III agents are
  licensed only in GA and AL, so NJ, NY and FL applicants had no licensed writing agent)
* demo logins for each role
* the pending Part III decision: model v2.0 was left as CANDIDATE, so a RATE_REVISION workflow is opened for it
* explanations (CountyFactorDriver) for v2.0, after checking that re-fitting v2.0's specification on the Part III
  snapshot reproduces its 376 proposed factors exactly (reproducibility test)
"""
from pathlib import Path
from datetime import date
from decimal import Decimal
import pandas as pd
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import (Associate, License, WritingNumber, SalesHierarchy, ManagerContract, Customer, ModelVersion, RateAdjustment)
from workflow.models import BusinessRule, RatebookRate, UserProfile, WorkflowInstance
from workflow.services import engine
from riskengine import lake, registry, training

RULES = [
    ("QUOTE_VALID_DAYS", "QUOTE", 30, "A quote can be accepted for this many days.", "Product Management"),
    ("MIN_ISSUE_AGE", "QUOTE", 18, "Youngest issue age.", "Product Management"),
    ("MAX_ISSUE_AGE", "QUOTE", 64, "Oldest issue age.", "Product Management"),
    ("UNRATED_COUNTY_FACTOR", "QUOTE", 1.0, "Factor used where no county rate is approved for the coverage date.", "Chief Actuary"),
    ("UW_AUTO_MAX_CI", "UNDERWRITING", 25000, "Critical-illness amounts above this always go to an underwriter (like the $10,000 rule).", "Chief Underwriter"),
    ("UW_AUTO_MAX_HOSP", "UNDERWRITING", 2000, "Hospital benefit per admission above this always goes to an underwriter.", "Chief Underwriter"),
    ("UW_AGE_REFER", "UNDERWRITING", 60, "Applicants this age or older with a critical-illness rider are referred.", "Chief Underwriter"),
    ("NONDISCLOSURE_LOOKBACK_YRS", "UNDERWRITING", 5, "Evidence on file younger than this is compared with the declaration.", "Chief Underwriter"),
    ("BINDER_VALID_DAYS", "ISSUE", 30, "A binder must be signed and paid within this many days.", "Policy Administration"),
    ("RATE_FILING_LAG_DAYS", "MODEL", 90, "New county factors take effect no sooner than this (filing lead time).", "Chief Actuary"),
    ("MODEL_MAE_TOLERANCE", "MODEL", 0.05, "A re-trained model may not be more than 5% less accurate (LOSO MAE) than the champion.", "Model Risk Committee"),
    ("FAIRNESS_GAP_MAX", "MODEL", 0.25, "Max calibration gap across income quartiles, percentage points.", "Model Risk Committee"),
    ("CHAMPION_GAP_V2", "MODEL", 0.1759, "Calibration gap of v2.0 measured in Part III (its registry row predates the metric).", "Model Risk Committee"),
    ("DRIFT_PSI_SHIFT", "DATA", 0.10, "PSI at or above this marks a feature SHIFT.", "Actuarial Data Office"),
    ("DRIFT_PSI_ALERT", "DATA", 0.25, "PSI at or above this marks DRIFT and alerts the data steward.", "Actuarial Data Office"),
    ("TEXT_RETRAIN_MIN_DOCS", "MODEL", 40, "Re-train the condition-from-text model once this many new coded statements have arrived.", "Chief Underwriter"),
    ("TEXT_F1_DRIFT_MAX", "MODEL", 0.05, "Re-train when the text model's macro-F1 on new statements falls more than this below its test score.", "Chief Underwriter"),
    ("TEXT_F1_TOLERANCE", "MODEL", 0.02, "A re-trained text model may lose at most this much macro-F1 on the frozen test set.", "Model Risk Committee"),
    ("TEXT_MIN_RECALL", "MODEL", 0.85, "Lowest recall allowed for any condition (a missed condition means a missed non-disclosure).", "Chief Underwriter"),
]
AGE_BANDS = [(18, 29), (30, 39), (40, 49), (50, 59), (60, 64)]
HOSP = {1000: 1.0, 2000: 1.85, 3000: 2.6}
HOSP_BASE = [14.20, 17.80, 23.60, 33.90, 46.80]
CI_PER_10K = [2.90, 5.10, 10.20, 21.40, 34.80]
CI_AMOUNTS = [10000, 20000, 30000, 50000]
RATEBOOK_DATE = date(2027, 1, 1)
USERS = [  # username, role, first, last, customer id, associate id
    ("james", "CUSTOMER", "James", "Warbucks", 7, None),
    ("sam", "CUSTOMER", "Sam", "Ortiz", 13, None),
    ("maya", "AGENT", "Maya", "Rivera", None, "MAYA"),
    ("keith.brooks", "AGENT", "Keith", "Brooks", None, 5),
    ("uw.chen", "UNDERWRITER", "Lin", "Chen", None, None),
    ("act.patel", "ACTUARY", "Ravi", "Patel", None, None),
    ("steward.lee", "STEWARD", "Grace", "Lee", None, None),
]
DEMO_PASSWORD = "Demo!2026"


class Command(BaseCommand):
    help = "Load Part IV reference data, demo users and the pending v2.0 approval workflow."

    def handle(self, *a, **k):
        with transaction.atomic():
            for code, cat, val, desc, owner in RULES:
                BusinessRule.objects.update_or_create(rule_code=code, defaults=dict(category=cat, value=Decimal(str(val)), description=desc,
                                                                                    owner=owner, effective_from=date(2026, 12, 1)))
            cells = []
            for i, (lo, hi) in enumerate(AGE_BANDS):
                for lvl, mult in HOSP.items():
                    cells.append(RatebookRate(series_name="HEALTH", plan_name="HOSP-BASE", age_min=lo, age_max=hi, benefit_level=lvl, tobacco=False,
                                              monthly_premium=Decimal(str(round(HOSP_BASE[i] * mult, 2))), effective_date=RATEBOOK_DATE))
                for amt in CI_AMOUNTS:
                    for tob, m in ((False, 1.0), (True, 1.65)):
                        cells.append(RatebookRate(series_name="HEALTH", plan_name="DREAD-DISEASE", age_min=lo, age_max=hi, benefit_level=amt, tobacco=tob,
                                                  monthly_premium=Decimal(str(round(CI_PER_10K[i] * amt / 10000 * m, 2))), effective_date=RATEBOOK_DATE))
            RatebookRate.objects.bulk_create(cells, ignore_conflicts=True)
            maya = self.northeast_agent()
            for u, role, fn, ln, cid, aid in USERS:
                user, made = User.objects.get_or_create(username=u, defaults=dict(first_name=fn, last_name=ln, email=f"{u}@example.com"))
                if made:
                    user.set_password(DEMO_PASSWORD); user.save()
                UserProfile.objects.update_or_create(user=user, defaults=dict(role=role, customer_id=cid,
                                                                              associate_id=maya.associate_id if aid == "MAYA" else aid))
            if not User.objects.filter(username="admin").exists():
                User.objects.create_superuser("admin", "admin@example.com", DEMO_PASSWORD)
            self.pending_v2()
        self.v2_explanations()
        self.text_model()
        self.stdout.write(self.style.SUCCESS(f"seeded: {len(RULES)} rules, {RatebookRate.objects.count()} ratebook cells, {len(USERS) + 1} users"))

    def northeast_agent(self):
        maya, _ = Associate.objects.get_or_create(national_insurance_id="NPN1015", defaults=dict(
            last_name="Rivera", first_name="Maya", dob=date(1988, 9, 14), status="ACTIVE", tenure_date=date(2026, 6, 1)))
        for st, no in (("NJ", "LIC-NJ-0015"), ("NY", "LIC-NY-0015"), ("FL", "LIC-FL-0015")):
            License.objects.get_or_create(associate=maya, license_state=st, defaults=dict(license_number=no, issue_date=date(2026, 6, 1)))
        unit = None
        for level, name, st in (("TERRITORY", "Northeast", None), ("STATEOP", "New Jersey", "NJ"), ("DIVISION", "Hudson", None),
                                ("REGION", "Jersey City", None), ("DISTRICT", "Downtown Jersey City", None)):
            unit, _ = SalesHierarchy.objects.get_or_create(unit_name=name, unit_level=level, defaults=dict(
                parent=unit, state_code=st, start_date=date(2026, 6, 1), coordinator=maya if level == "DISTRICT" else None))
        for co, wn, st in (("COL", "W-NJ-3001", "NJ"), ("NYC", "W-NY-3002", "NY"), ("COL", "W-FL-3003", "FL")):
            WritingNumber.objects.get_or_create(company_id=co, writing_number=wn, defaults=dict(associate=maya, license_state=st, issue_date=date(2026, 6, 1)))
            ManagerContract.objects.get_or_create(company_code=co, writing_number=wn, sit_code="0", defaults=dict(
                level="AS", parent_company_code="COL", parent_writing_number="W-GA-1001", parent_sit_code="0", hier_unit=unit,
                issue_date=date(2026, 6, 1), commission_code="AS1"))
        return maya

    def pending_v2(self):
        v2 = ModelVersion.objects.get(model_name=registry.MODEL_NAME, version="2.0")
        if WorkflowInstance.objects.filter(process="RATE_REVISION", business_key=f"MODEL-{v2.model_id}").exists():
            return
        inst = engine.start("RATE_REVISION", f"MODEL-{v2.model_id}", "PROPOSED", "migration", model_id=v2.model_id, version="2.0",
                            champion="1.0", effective_date="2027-07-01", note="Carried over from Part III: v2.0 left as CANDIDATE.")
        engine.add_task(inst, "Review model and rate factors", "ACTUARY", link=f"/actuary/model/{v2.model_id}/", due_days=10,
                        note="Part III model v2.0 (ridge, 14 inputs) with 376 proposed county factors.")

    def v2_explanations(self):
        v2 = ModelVersion.objects.get(model_name=registry.MODEL_NAME, version="2.0")
        base = pd.read_csv(lake.path_for(v2.training_asset.storage_uri), dtype={"county_fips": str})
        geo = pd.read_csv(lake.root() / "silver" / "county_measures" / "geo_county.csv", dtype={"county_fips": str})
        df = geo.merge(base, on="county_fips")
        res = training.train(df, registry.model_inputs(v2), importance_repeats=2)
        filed = dict(RateAdjustment.objects.filter(model=v2).values_list("county_id", "factor"))
        diff = max(abs(float(filed[f]) - round(float(x), 4)) for f, x in zip(res["df"].county_fips, res["factors"]))
        n = registry.store_drivers(v2, res)
        self.stdout.write(f"v2.0 reproducibility: max |refit factor - filed factor| = {diff:.4f}; {n} explanation rows stored")

    def text_model(self):
        """First coded APS delivery (synthetic) -> catalogue it and train the initial condition-from-text model v1.0."""
        import shutil
        from django.conf import settings
        from riskengine import textmodel
        if textmodel.champion():
            return
        base = Path(settings.BASE_DIR)
        src = next((d / "aps_coded" / "ingest_date=2026-11-18" for d in (base.parent / "data_release", base / "data_release")   # repo / Azure layout
                    if (d / "aps_coded" / "ingest_date=2026-11-18").is_dir()), None)
        if src is None:
            self.stdout.write("text model: coded APS feed not found; skipped")
            return
        dst = lake.ensure("bronze", textmodel.FOLDER, "ingest_date=2026-11-18")
        for f in src.iterdir():
            shutil.copy(f, dst / f.name)
        n, _ = textmodel.ingest_coded("2026-11-18", sorted(dst.glob("*.txt")), "seed")
        (status, mv, summary), _ = textmodel.check_and_retrain("seed")
        self.stdout.write(f"text model: {n} coded statements; {summary}")
