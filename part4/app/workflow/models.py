"""New Part IV tables for the quote-to-policy and rate-revision workflows (managed by Django migrations).

They extend the Part III schema instead of changing it: each new table points at existing tables
(Quote, Customer, Associate, GeoCounty, ModelVersion, Contract) through foreign keys, so the Part III DDL,
triggers and 160 post-load checks keep working unchanged.
"""
from django.conf import settings
from django.db import models
from core import models as core

DO = models.DO_NOTHING
PROTECT = models.PROTECT


class UserProfile(models.Model):
    """Links a login to its business identity (role-based access)."""
    ROLES = [("CUSTOMER", "Customer"), ("AGENT", "Agent"), ("UNDERWRITER", "Underwriter"),
             ("ACTUARY", "Actuary"), ("STEWARD", "Data steward")]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, models.CASCADE, related_name="profile")
    role = models.CharField(max_length=12, choices=ROLES)
    customer = models.ForeignKey(core.Customer, DO, db_column="CustomerID", null=True, blank=True, db_constraint=False)
    associate = models.ForeignKey(core.Associate, DO, db_column="AssociateID", null=True, blank=True, db_constraint=False)

    class Meta:
        db_table = "AppUserProfile"

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class BusinessRule(models.Model):
    """Business rules kept as data, not code, so the business can change a limit without a release
    (lecture: process vs workflow vs business rule; the $10,000 cash-reporting example)."""
    rule_code = models.CharField(max_length=30, primary_key=True)
    category = models.CharField(max_length=12)          # QUOTE / UNDERWRITING / ISSUE / MODEL / DATA
    value = models.DecimalField(max_digits=12, decimal_places=4)
    description = models.CharField(max_length=200)
    owner = models.CharField(max_length=40)
    effective_from = models.DateField()

    class Meta:
        db_table = "BusinessRule"
        ordering = ["category", "rule_code"]

    @classmethod
    def get(cls, code, default=None):
        row = cls.objects.filter(rule_code=code).values_list("value", flat=True).first()
        return row if row is not None else default


class RatebookRate(models.Model):
    """Filed base rates by plan, issue-age band, benefit level and tobacco class (SYNTHETIC ratebook)."""
    series_name = models.CharField(max_length=20, db_column="SeriesName")
    plan_name = models.CharField(max_length=30, db_column="PlanName")
    age_min = models.PositiveSmallIntegerField()
    age_max = models.PositiveSmallIntegerField()
    benefit_level = models.PositiveIntegerField()        # hospital: $ per admission; critical illness: lump sum $
    tobacco = models.BooleanField(default=False)
    monthly_premium = models.DecimalField(max_digits=10, decimal_places=2)
    effective_date = models.DateField()

    class Meta:
        db_table = "RatebookRate"
        constraints = [models.UniqueConstraint(fields=["series_name", "plan_name", "age_min", "benefit_level", "tobacco", "effective_date"],
                                               name="ak_ratebook_cell")]
        indexes = [models.Index(fields=["series_name", "plan_name", "benefit_level", "tobacco", "age_min", "age_max"], name="ix_ratebook_lookup")]


class WorkflowInstance(models.Model):
    """One running business process (BPMN pool instance)."""
    PROCESSES = [("QUOTE_TO_POLICY", "Quote to policy"), ("RATE_REVISION", "Rate revision"), ("DATA_REFRESH", "Data refresh"),
                 ("TEXT_MODEL", "Text model update")]
    process = models.CharField(max_length=16, choices=PROCESSES)
    business_key = models.CharField(max_length=30)       # e.g. Q-12, MODEL-3, RUN-5
    state = models.CharField(max_length=20)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    started_by = models.CharField(max_length=40)
    context = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "WorkflowInstance"
        indexes = [models.Index(fields=["process", "state"], name="ix_wf_process_state"),
                   models.Index(fields=["business_key"], name="ix_wf_business_key")]

    def __str__(self):
        return f"{self.process} {self.business_key} [{self.state}]"


class WorkflowTask(models.Model):
    """A human task in a workflow (BPMN user task), routed to a role's work queue."""
    instance = models.ForeignKey(WorkflowInstance, models.CASCADE, related_name="tasks")
    activity = models.CharField(max_length=40)
    role = models.CharField(max_length=12)
    status = models.CharField(max_length=10, default="OPEN")        # OPEN / DONE / CANCELLED
    assignee = models.ForeignKey(settings.AUTH_USER_MODEL, models.SET_NULL, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    due_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=20, blank=True)
    note = models.TextField(blank=True)
    link = models.CharField(max_length=120, blank=True)

    class Meta:
        db_table = "WorkflowTask"
        indexes = [models.Index(fields=["role", "status", "created_at"], name="ix_task_queue")]


class WorkflowEvent(models.Model):
    """Append-only audit trail of every state change (accountability and transparency)."""
    instance = models.ForeignKey(WorkflowInstance, models.CASCADE, related_name="events")
    at = models.DateTimeField(auto_now_add=True)
    actor = models.CharField(max_length=40)
    event = models.CharField(max_length=40)
    from_state = models.CharField(max_length=20, blank=True)
    to_state = models.CharField(max_length=20, blank=True)
    detail = models.JSONField(default=dict, blank=True)

    class Meta:
        db_table = "WorkflowEvent"
        ordering = ["at", "id"]

    @property
    def label(self):
        return self.event.replace("_", " ").capitalize().replace("Uw ", "Underwriting ").replace("Stp", "STP")


class QuoteRequest(models.Model):
    """1:1 extension of the Part III Quote row with what the quote was built from and why it costs what it costs."""
    quote = models.OneToOneField(core.Quote, DO, primary_key=True, db_column="QuoteID", related_name="request")
    workflow = models.OneToOneField(WorkflowInstance, PROTECT, related_name="quote_request")
    channel = models.CharField(max_length=8)                      # WEB / AGENT / WORKSITE
    account = models.ForeignKey(core.Account, DO, db_column="AccountID", null=True, blank=True)
    agent = models.ForeignKey(core.Associate, DO, db_column="AssociateID", null=True, blank=True)
    first_name = models.CharField(max_length=40)
    last_name = models.CharField(max_length=40)
    dob = models.DateField()
    issue_age = models.PositiveSmallIntegerField()
    email = models.EmailField(blank=True)
    state_code = models.CharField(max_length=2)
    coverage_start = models.DateField()
    hosp_benefit = models.PositiveIntegerField()                  # $ per admission
    ci_amount = models.PositiveIntegerField(default=0)            # critical-illness rider lump sum, 0 = no rider
    tobacco = models.BooleanField(default=False)
    hosp_base_premium = models.DecimalField(max_digits=10, decimal_places=2)
    ci_base_premium = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    county_factor = models.DecimalField(max_digits=6, decimal_places=4)
    ci_modal_premium = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    total_modal_premium = models.DecimalField(max_digits=10, decimal_places=2)
    model = models.ForeignKey(core.ModelVersion, DO, db_column="ModelID", null=True, blank=True)
    explanation = models.JSONField(default=dict)
    valid_until = models.DateField()
    created_by = models.CharField(max_length=40)

    class Meta:
        db_table = "QuoteRequest"


class PolicyApplication(models.Model):
    STATUS = ["SUBMITTED", "UW_REVIEW", "APPROVED", "DECLINED", "BINDER", "ISSUED", "WITHDRAWN"]
    quote = models.OneToOneField(core.Quote, DO, db_column="QuoteID", related_name="application")
    customer = models.ForeignKey(core.Customer, DO, db_column="CustomerID")
    status = models.CharField(max_length=10, default="SUBMITTED")
    submitted_at = models.DateTimeField(auto_now_add=True)
    residence_zip = models.CharField(max_length=5)
    tobacco = models.BooleanField(default=False)
    declared_conditions = models.JSONField(default=list)          # also written to CustomerCondition (Source DECLARED)
    declared_none = models.BooleanField(default=False)
    consent_health = models.BooleanField(default=False)
    signed_name = models.CharField(max_length=80)
    servicing_agent = models.ForeignKey(core.Associate, DO, db_column="AssociateID")
    writing_company_code = models.CharField(max_length=3)
    writing_number = models.CharField(max_length=10)
    writing_sit_code = models.CharField(max_length=2)
    uw_route = models.CharField(max_length=6, blank=True)          # STP (straight-through) / REFER
    uw_reasons = models.JSONField(default=list)
    disclosure_findings = models.JSONField(default=list)          # evidence vs declaration (non-disclosure check)
    decision = models.CharField(max_length=14, blank=True)         # APPROVE / APPROVE_EXCL / DECLINE
    decision_by = models.CharField(max_length=40, blank=True)
    decision_at = models.DateTimeField(null=True, blank=True)
    decision_note = models.TextField(blank=True)
    exclusions = models.JSONField(default=list)
    contract_number = models.CharField(max_length=12, blank=True)

    class Meta:
        db_table = "PolicyApplication"
        indexes = [models.Index(fields=["status", "submitted_at"], name="ix_app_status")]


class Binder(models.Model):
    """Temporary evidence of coverage between approval and policy issue (lecture: receive / sign binder)."""
    binder_number = models.CharField(max_length=14, primary_key=True)
    application = models.OneToOneField(PolicyApplication, PROTECT, related_name="binder")
    issued_at = models.DateTimeField(auto_now_add=True)
    valid_until = models.DateField()
    status = models.CharField(max_length=8, default="ISSUED")       # ISSUED / SIGNED / EXPIRED / VOID
    signed_at = models.DateTimeField(null=True, blank=True)
    signed_name = models.CharField(max_length=80, blank=True)
    terms = models.JSONField(default=dict)

    class Meta:
        db_table = "Binder"


class PaymentTransaction(models.Model):
    """Initial premium. Only a gateway token and the last 4 digits are kept (PCI-DSS: no card numbers)."""
    application = models.ForeignKey(PolicyApplication, PROTECT, related_name="payments")
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    method = models.CharField(max_length=6)                         # CARD / ACH
    payment_token = models.CharField(max_length=40)
    last4 = models.CharField(max_length=4)
    status = models.CharField(max_length=10)                        # CAPTURED / DECLINED
    gateway_ref = models.CharField(max_length=30)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "PaymentTransaction"
