"""ORM mapping of the Part III physical schema (insurance_p3).

Every model here is `managed = False`: the tables, keys, CHECK constraints, triggers, partitions, procedures and
events were created by schema/insurance_physical_mysql.sql in Part III, and that DDL stays the single source of
truth. Django maps them so the application never hand-writes SQL for ordinary work (extra-credit ORM requirement).

Mapping conventions
* Python attribute names are snake_case; db_column keeps the exact Part III column name.
* Composite primary keys use Django 5.2 CompositePrimaryKey (e.g. CountyMeasure, ContractBenefit).
* Single-column foreign keys become ForeignKey (joins with select_related). Composite foreign keys such as
  (SeriesName, PlanName) -> ProductPlan stay plain columns because Django does not support composite FKs yet;
  the database still enforces them, and helper properties give the related row when needed.
"""
from django.db import models

DO = models.DO_NOTHING      # the database enforces referential actions; the ORM must not emulate cascades


# ---------------------------------------------------------------- geography and products
class GeoCounty(models.Model):
    county_fips = models.CharField(db_column="CountyFIPS", primary_key=True, max_length=5)
    state_code = models.CharField(db_column="StateCode", max_length=2)
    county_name = models.CharField(db_column="CountyName", max_length=60)
    population = models.IntegerField(db_column="Population", null=True)

    class Meta:
        managed = False
        db_table = "GeoCounty"
        ordering = ["state_code", "county_name"]

    def __str__(self):
        return f"{self.county_name}, {self.state_code}"


class GeoZip(models.Model):
    zip = models.CharField(db_column="Zip", primary_key=True, max_length=5)
    primary_city = models.CharField(db_column="PrimaryCity", max_length=40)
    state_code = models.CharField(db_column="StateCode", max_length=2)

    class Meta:
        managed = False
        db_table = "GeoZip"


class ZipCounty(models.Model):
    pk = models.CompositePrimaryKey("zip", "county")
    zip = models.ForeignKey(GeoZip, DO, db_column="Zip")
    county = models.ForeignKey(GeoCounty, DO, db_column="CountyFIPS")
    residential_ratio = models.DecimalField(db_column="ResidentialRatio", max_digits=6, decimal_places=4)

    class Meta:
        managed = False
        db_table = "ZipCounty"


class ProductSeries(models.Model):
    series_name = models.CharField(db_column="SeriesName", primary_key=True, max_length=20)
    line_of_business = models.CharField(db_column="LineOfBusiness", max_length=4)
    series_description = models.CharField(db_column="SeriesDescription", max_length=80, null=True)

    class Meta:
        managed = False
        db_table = "ProductSeries"


class ProductPlan(models.Model):
    pk = models.CompositePrimaryKey("series", "plan_name")
    series = models.ForeignKey(ProductSeries, DO, db_column="SeriesName")
    plan_name = models.CharField(db_column="PlanName", max_length=30)
    plan_kind = models.CharField(db_column="PlanKind", max_length=5)
    description = models.CharField(db_column="Description", max_length=80, null=True)
    ratebook_location_code = models.CharField(db_column="RatebookLocationCode", max_length=6, null=True)

    class Meta:
        managed = False
        db_table = "ProductPlan"


class ChronicCondition(models.Model):
    condition_code = models.CharField(db_column="ConditionCode", primary_key=True, max_length=14)
    condition_name = models.CharField(db_column="ConditionName", max_length=60)
    icd10_range = models.CharField(db_column="ICD10Range", max_length=20, null=True)

    class Meta:
        managed = False
        db_table = "ChronicCondition"
        ordering = ["condition_code"]

    def __str__(self):
        return self.condition_name


# ---------------------------------------------------------------- parties and sales force
class Customer(models.Model):
    customer_id = models.AutoField(db_column="CustomerID", primary_key=True)
    party_type = models.CharField(db_column="PartyType", max_length=6, default="PERSON")
    last_name = models.CharField(db_column="CustLastName", max_length=40, null=True)
    first_name = models.CharField(db_column="CustFirstName", max_length=40, null=True)
    middle_initial = models.CharField(db_column="CustMiddleInitial", max_length=1, null=True)
    suffix = models.CharField(db_column="CustSuffix", max_length=4, null=True)
    dob = models.DateField(db_column="CustDOB", null=True)
    party_name = models.CharField(db_column="PartyName", max_length=80, null=True)
    gender = models.CharField(db_column="Gender", max_length=1, null=True)
    ssn_tin_token = models.CharField(db_column="SSN_TIN_Token", unique=True, max_length=40, null=True)
    ssn_type = models.CharField(db_column="SSNType", max_length=3, null=True)
    email = models.CharField(db_column="CusteMailAddress", max_length=80, null=True)
    preferred_language = models.CharField(db_column="PreferredLanguage", max_length=10, null=True)
    legacy_id = models.CharField(db_column="CustomerLegacyID", max_length=20, null=True)
    residence_zip = models.ForeignKey(GeoZip, DO, db_column="ResidenceZip", null=True)

    class Meta:
        managed = False
        db_table = "Customer"

    def __str__(self):
        return self.party_name or f"{self.first_name} {self.last_name}"


class Company(models.Model):
    company_code = models.CharField(db_column="CompanyCode", primary_key=True, max_length=3)
    company_name = models.CharField(db_column="CompanyName", max_length=60)
    legacy_company_no = models.CharField(db_column="LegacyCompanyNo", max_length=10, null=True)

    class Meta:
        managed = False
        db_table = "Company"


class Account(models.Model):
    account_id = models.AutoField(db_column="AccountID", primary_key=True)
    company = models.ForeignKey(Company, DO, db_column="CompanyCode")
    account_name = models.CharField(db_column="AccountName", max_length=60)
    location_city = models.CharField(db_column="LocationCity", max_length=40)
    location_state = models.CharField(db_column="LocationState", max_length=2)
    location_zip = models.CharField(db_column="LocationZip", max_length=10)
    group_number = models.CharField(db_column="GroupNumber", max_length=12, null=True)
    number_of_employees = models.IntegerField(db_column="NumberOfEmployees", null=True)
    activity_status = models.CharField(db_column="ActivityStatus", max_length=10)

    class Meta:
        managed = False
        db_table = "Account"

    def __str__(self):
        return self.account_name


class AccountMember(models.Model):
    pk = models.CompositePrimaryKey("account", "customer", "start_date")
    account = models.ForeignKey(Account, DO, db_column="AccountID")
    customer = models.ForeignKey(Customer, DO, db_column="CustomerID")
    start_date = models.DateField(db_column="StartDate")
    end_date = models.DateField(db_column="EndDate", null=True)
    employment_type = models.CharField(db_column="EmploymentType", max_length=10)
    employee_class = models.CharField(db_column="EmployeeClass", max_length=8)

    class Meta:
        managed = False
        db_table = "Account_Member"


class Associate(models.Model):
    associate_id = models.AutoField(db_column="AssociateID", primary_key=True)
    last_name = models.CharField(db_column="AssocLastName", max_length=40)
    first_name = models.CharField(db_column="AssocFirstName", max_length=40)
    dob = models.DateField(db_column="AssocDOB", null=True)
    national_insurance_id = models.CharField(db_column="NationalInsuranceID", max_length=12, null=True, unique=True)
    status = models.CharField(db_column="AssocStatus", max_length=10)
    status_date = models.DateField(db_column="StatusDate", null=True)
    tenure_date = models.DateField(db_column="TenureDate", null=True)

    class Meta:
        managed = False
        db_table = "Associate"

    def __str__(self):
        return f"{self.first_name} {self.last_name}"


class License(models.Model):
    pk = models.CompositePrimaryKey("associate", "license_state")
    associate = models.ForeignKey(Associate, DO, db_column="AssociateID", related_name="licenses")
    license_state = models.CharField(db_column="LicenseState", max_length=2)
    license_number = models.CharField(db_column="LicenseNumber", max_length=20, unique=True)
    issue_date = models.DateField(db_column="LicenseIssueDate")
    expiration_date = models.DateField(db_column="ExpirationDate", null=True)

    class Meta:
        managed = False
        db_table = "License"


class WritingNumber(models.Model):
    pk = models.CompositePrimaryKey("company", "writing_number")
    company = models.ForeignKey(Company, DO, db_column="CompanyCode")
    writing_number = models.CharField(db_column="WritingNumber", max_length=10)
    associate = models.ForeignKey(Associate, DO, db_column="AssociateID", related_name="writing_numbers")
    license_state = models.CharField(db_column="LicenseState", max_length=2)
    issue_date = models.DateField(db_column="IssueDate")

    class Meta:
        managed = False
        db_table = "WritingNumber"


class SalesHierarchy(models.Model):
    hier_unit_id = models.AutoField(db_column="HierUnitID", primary_key=True)
    unit_level = models.CharField(db_column="UnitLevel", max_length=10)
    unit_name = models.CharField(db_column="UnitName", max_length=40)
    parent = models.ForeignKey("self", DO, db_column="ParentUnitID", null=True)
    state_code = models.CharField(db_column="StateCode", max_length=2, null=True)
    coordinator = models.ForeignKey(Associate, DO, db_column="CoordinatorID", null=True)
    start_date = models.DateField(db_column="StartDate")
    end_date = models.DateField(db_column="EndDate", null=True)

    class Meta:
        managed = False
        db_table = "SalesHierarchy"


class ManagerContract(models.Model):
    pk = models.CompositePrimaryKey("company_code", "writing_number", "sit_code")
    company_code = models.CharField(db_column="CompanyCode", max_length=3)
    writing_number = models.CharField(db_column="WritingNumber", max_length=10)
    sit_code = models.CharField(db_column="SitCode", max_length=2)
    level = models.CharField(db_column="Level", max_length=3)
    parent_company_code = models.CharField(db_column="ParentCompanyCode", max_length=3, null=True)
    parent_writing_number = models.CharField(db_column="ParentWritingNumber", max_length=10, null=True)
    parent_sit_code = models.CharField(db_column="ParentSitCode", max_length=2, null=True)
    hier_unit = models.ForeignKey(SalesHierarchy, DO, db_column="HierUnitID")
    issue_date = models.DateField(db_column="IssueDate")
    commission_code = models.CharField(db_column="CommissionCode", max_length=6, null=True)

    class Meta:
        managed = False
        db_table = "ManagerContract"


# ---------------------------------------------------------------- data lake catalog, measures and models
class DataSource(models.Model):
    source_code = models.CharField(db_column="SourceCode", primary_key=True, max_length=12)
    source_name = models.CharField(db_column="SourceName", max_length=80)
    publisher = models.CharField(db_column="Publisher", max_length=80)
    access_url = models.CharField(db_column="AccessURL", max_length=255)
    license = models.CharField(db_column="License", max_length=60)
    refresh_cadence = models.CharField(db_column="RefreshCadence", max_length=10)
    classification = models.CharField(db_column="Classification", max_length=12)
    data_steward = models.CharField(db_column="DataSteward", max_length=60)

    class Meta:
        managed = False
        db_table = "DataSource"


class DataAsset(models.Model):
    asset_id = models.AutoField(db_column="AssetID", primary_key=True)
    source = models.ForeignKey(DataSource, DO, db_column="SourceCode")
    zone = models.CharField(db_column="Zone", max_length=6)
    storage_uri = models.CharField(db_column="StorageURI", max_length=255, unique=True)
    file_format = models.CharField(db_column="FileFormat", max_length=8)
    ingested_at = models.DateTimeField(db_column="IngestedAt")
    record_count = models.IntegerField(db_column="RecordCount", null=True)
    byte_size = models.IntegerField(db_column="ByteSize", null=True)
    content_sha256 = models.CharField(db_column="ContentSHA256", max_length=64)
    schema_json = models.JSONField(db_column="SchemaJSON", null=True)

    class Meta:
        managed = False
        db_table = "DataAsset"


class AssetLineage(models.Model):
    pk = models.CompositePrimaryKey("input_asset", "output_asset")
    input_asset = models.ForeignKey(DataAsset, DO, db_column="InputAssetID", related_name="downstream")
    output_asset = models.ForeignKey(DataAsset, DO, db_column="OutputAssetID", related_name="upstream")
    transform_name = models.CharField(db_column="TransformName", max_length=40)

    class Meta:
        managed = False
        db_table = "AssetLineage"


class DataQualityResult(models.Model):
    pk = models.CompositePrimaryKey("asset", "rule_name", "checked_at")
    asset = models.ForeignKey(DataAsset, DO, db_column="AssetID", related_name="dq_results")
    rule_name = models.CharField(db_column="RuleName", max_length=40)
    checked_at = models.DateTimeField(db_column="CheckedAt")
    passed = models.BooleanField(db_column="Passed")
    failed_records = models.IntegerField(db_column="FailedRecords")

    class Meta:
        managed = False
        db_table = "DataQualityResult"


class Measure(models.Model):
    measure_code = models.CharField(db_column="MeasureCode", primary_key=True, max_length=24)
    measure_name = models.CharField(db_column="MeasureName", max_length=80)
    unit = models.CharField(db_column="Unit", max_length=16)
    condition = models.ForeignKey(ChronicCondition, DO, db_column="ConditionCode", null=True)
    factor_code = models.CharField(db_column="FactorCode", max_length=16, null=True)
    source = models.ForeignKey(DataSource, DO, db_column="SourceCode")

    class Meta:
        managed = False
        db_table = "Measure"


class CountyMeasure(models.Model):
    pk = models.CompositePrimaryKey("county", "measure", "period_year")
    county = models.ForeignKey(GeoCounty, DO, db_column="CountyFIPS")
    measure = models.ForeignKey(Measure, DO, db_column="MeasureCode")
    period_year = models.SmallIntegerField(db_column="PeriodYear")
    value = models.DecimalField(db_column="MeasureValue", max_digits=12, decimal_places=4)
    asset = models.ForeignKey(DataAsset, DO, db_column="AssetID")

    class Meta:
        managed = False
        db_table = "CountyMeasure"


class ModelVersion(models.Model):
    model_id = models.AutoField(db_column="ModelID", primary_key=True)
    model_name = models.CharField(db_column="ModelName", max_length=40)
    version = models.CharField(db_column="Version", max_length=10)
    algorithm = models.CharField(db_column="Algorithm", max_length=80)
    training_asset = models.ForeignKey(DataAsset, DO, db_column="TrainingAssetID")
    trained_at = models.DateTimeField(db_column="TrainedAt")
    status = models.CharField(db_column="Status", max_length=10)          # CANDIDATE / APPROVED / RETIRED / REJECTED
    metrics = models.JSONField(db_column="MetricsJSON", null=True)

    class Meta:
        managed = False
        db_table = "ModelVersion"
        ordering = ["-model_id"]

    def __str__(self):
        return f"{self.model_name} v{self.version}"


class ModelFeature(models.Model):
    pk = models.CompositePrimaryKey("model", "measure")
    model = models.ForeignKey(ModelVersion, DO, db_column="ModelID", related_name="features")
    measure = models.ForeignKey(Measure, DO, db_column="MeasureCode")
    role = models.CharField(db_column="FeatureRole", max_length=8)
    selection_reason = models.CharField(db_column="SelectionReason", max_length=120)
    importance = models.DecimalField(db_column="Importance", max_digits=8, decimal_places=5, null=True)

    class Meta:
        managed = False
        db_table = "ModelFeature"


class ModelFairnessResult(models.Model):
    pk = models.CompositePrimaryKey("model", "group_attribute", "group_value", "condition")
    model = models.ForeignKey(ModelVersion, DO, db_column="ModelID", related_name="fairness")
    group_attribute = models.CharField(db_column="GroupAttribute", max_length=20)
    group_value = models.CharField(db_column="GroupValue", max_length=12)
    condition = models.ForeignKey(ChronicCondition, DO, db_column="ConditionCode")
    counties = models.IntegerField(db_column="Counties")
    mean_residual = models.DecimalField(db_column="MeanResidual", max_digits=8, decimal_places=4)
    mae = models.DecimalField(db_column="MAE", max_digits=8, decimal_places=4)
    mean_rate_factor = models.DecimalField(db_column="MeanRateFactor", max_digits=6, decimal_places=4, null=True)

    class Meta:
        managed = False
        db_table = "ModelFairnessResult"


class CountyRiskScore(models.Model):
    pk = models.CompositePrimaryKey("county", "condition", "model", "as_of_date")
    county = models.ForeignKey(GeoCounty, DO, db_column="CountyFIPS")
    condition = models.ForeignKey(ChronicCondition, DO, db_column="ConditionCode")
    model = models.ForeignKey(ModelVersion, DO, db_column="ModelID", related_name="risk_scores")
    as_of_date = models.DateField(db_column="AsOfDate")
    risk_index = models.DecimalField(db_column="RiskIndex", max_digits=8, decimal_places=4)
    percentile_rank = models.DecimalField(db_column="PercentileRank", max_digits=5, decimal_places=4)
    observed = models.DecimalField(db_column="ObservedValue", max_digits=8, decimal_places=4, null=True)
    predicted = models.DecimalField(db_column="PredictedValue", max_digits=8, decimal_places=4, null=True)
    residual = models.DecimalField(db_column="ResidualValue", max_digits=8, decimal_places=4, null=True)

    class Meta:
        managed = False
        db_table = "CountyRiskScore"


class RateAdjustment(models.Model):
    rate_adj_id = models.AutoField(db_column="RateAdjID", primary_key=True)
    series_name = models.CharField(db_column="SeriesName", max_length=20)      # composite FK -> ProductPlan (DB enforced)
    plan_name = models.CharField(db_column="PlanName", max_length=30)
    county = models.ForeignKey(GeoCounty, DO, db_column="CountyFIPS")
    effective_date = models.DateField(db_column="EffectiveDate")
    factor = models.DecimalField(db_column="Factor", max_digits=6, decimal_places=4)   # CHECK 0.80-1.25
    model = models.ForeignKey(ModelVersion, DO, db_column="ModelID", related_name="rate_adjustments")
    status = models.CharField(db_column="Status", max_length=10)       # PROPOSED / APPROVED / REJECTED / SUPERSEDED
    approved_by = models.CharField(db_column="ApprovedBy", max_length=40, null=True)

    class Meta:
        managed = False
        db_table = "RateAdjustment"


class CurrentRate(models.Model):
    """Summary table mv_current_rate (Part III denormalization), refreshed by sp_refresh_current_rate."""
    pk = models.CompositePrimaryKey("series_name", "plan_name", "county")
    series_name = models.CharField(db_column="SeriesName", max_length=20)
    plan_name = models.CharField(db_column="PlanName", max_length=30)
    county = models.ForeignKey(GeoCounty, DO, db_column="CountyFIPS")
    rate_adj = models.ForeignKey(RateAdjustment, DO, db_column="RateAdjID")
    factor = models.DecimalField(db_column="Factor", max_digits=6, decimal_places=4)
    effective_date = models.DateField(db_column="EffectiveDate")
    refreshed_at = models.DateTimeField(db_column="RefreshedAt")

    class Meta:
        managed = False
        db_table = "mv_current_rate"


class Quote(models.Model):
    quote_id = models.AutoField(db_column="QuoteID", primary_key=True)
    customer = models.ForeignKey(Customer, DO, db_column="CustomerID", null=True, related_name="quotes")
    series_name = models.CharField(db_column="SeriesName", max_length=20)
    plan_name = models.CharField(db_column="PlanName", max_length=30)
    county = models.ForeignKey(GeoCounty, DO, db_column="CountyFIPS")
    quoted_at = models.DateTimeField(db_column="QuotedAt")
    base_modal_premium = models.DecimalField(db_column="BaseModalPremium", max_digits=12, decimal_places=2)
    rate_adj = models.ForeignKey(RateAdjustment, DO, db_column="RateAdjID", null=True)
    quoted_modal_premium = models.DecimalField(db_column="QuotedModalPremium", max_digits=12, decimal_places=2)
    status = models.CharField(db_column="Status", max_length=10)       # OFFERED / ACCEPTED / EXPIRED / DECLINED

    class Meta:
        managed = False
        db_table = "Quote"
        ordering = ["-quote_id"]


# ---------------------------------------------------------------- unstructured documents and health data (PHI)
class Document(models.Model):
    document_id = models.AutoField(db_column="DocumentID", primary_key=True)
    doc_type = models.CharField(db_column="DocType", max_length=12)          # APS / UW_NOTE / LITERATURE / WEARABLE
    asset = models.ForeignKey(DataAsset, DO, db_column="AssetID")
    storage_uri = models.CharField(db_column="StorageURI", max_length=255, unique=True)
    mime_type = models.CharField(db_column="MimeType", max_length=40)
    content_sha256 = models.CharField(db_column="ContentSHA256", max_length=64)
    document_date = models.DateField(db_column="DocumentDate")
    classification = models.CharField(db_column="Classification", max_length=12)
    metadata = models.JSONField(db_column="MetadataJSON", null=True)

    class Meta:
        managed = False
        db_table = "Document"


class DocumentCondition(models.Model):
    pk = models.CompositePrimaryKey("document", "condition", "method")
    document = models.ForeignKey(Document, DO, db_column="DocumentID", related_name="conditions")
    condition = models.ForeignKey(ChronicCondition, DO, db_column="ConditionCode")
    method = models.CharField(db_column="Method", max_length=8)
    negated = models.BooleanField(db_column="Negated")
    confidence = models.DecimalField(db_column="Confidence", max_digits=4, decimal_places=3)

    class Meta:
        managed = False
        db_table = "DocumentCondition"


class CustomerDocument(models.Model):
    pk = models.CompositePrimaryKey("customer", "document")
    customer = models.ForeignKey(Customer, DO, db_column="CustomerID", related_name="documents")
    document = models.ForeignKey(Document, DO, db_column="DocumentID")
    link_role = models.CharField(db_column="LinkRole", max_length=12)

    class Meta:
        managed = False
        db_table = "CustomerDocument"


class CustomerConsent(models.Model):
    pk = models.CompositePrimaryKey("customer", "consent_type", "granted_at")
    customer = models.ForeignKey(Customer, DO, db_column="CustomerID", related_name="consents")
    consent_type = models.CharField(db_column="ConsentType", max_length=14)
    granted_at = models.DateTimeField(db_column="GrantedAt")
    revoked_at = models.DateTimeField(db_column="RevokedAt", null=True)

    class Meta:
        managed = False
        db_table = "CustomerConsent"


class CustomerCondition(models.Model):
    """Insert is guarded by trigger trg_health_consent (no active HEALTH_HISTORY consent -> SQLSTATE 45000)."""
    pk = models.CompositePrimaryKey("customer", "condition", "source")
    customer = models.ForeignKey(Customer, DO, db_column="CustomerID", related_name="conditions")
    condition = models.ForeignKey(ChronicCondition, DO, db_column="ConditionCode")
    source = models.CharField(db_column="Source", max_length=10)            # APS / DECLARED / NLP
    first_recorded = models.DateField(db_column="FirstRecorded")
    evidence_document = models.ForeignKey(Document, DO, db_column="EvidenceDocumentID", null=True)

    class Meta:
        managed = False
        db_table = "CustomerCondition"


# ---------------------------------------------------------------- policy administration
class Contract(models.Model):
    """Insert/update guarded by triggers trg_contract_lob / trg_contract_lob_upd (N1)."""
    contract_number = models.CharField(db_column="ContractNumber", primary_key=True, max_length=12)
    line_of_business = models.CharField(db_column="LineOfBusiness", max_length=4)
    series_name = models.CharField(db_column="SeriesName", max_length=20)
    plan_name = models.CharField(db_column="PlanName", max_length=30)
    account = models.ForeignKey(Account, DO, db_column="AccountID", null=True)
    app_sign_date = models.DateField(db_column="AppSignDate")
    issue_date = models.DateField(db_column="IssueDate")
    activity_status = models.CharField(db_column="ActivityStatus", max_length=10)
    billing_method = models.CharField(db_column="BillingMethod", max_length=10)
    payment_token = models.CharField(db_column="PaymentToken", max_length=40, null=True)
    billing_mode = models.CharField(db_column="BillingMode", max_length=10)

    class Meta:
        managed = False
        db_table = "Contract"


class ContractBenefit(models.Model):
    """Insert guarded by trigger trg_base_benefit_plan (O6: BenefitSeq 1 must be the contract plan)."""
    pk = models.CompositePrimaryKey("contract", "benefit_seq")
    contract = models.ForeignKey(Contract, DO, db_column="ContractNumber", related_name="benefits")
    benefit_seq = models.IntegerField(db_column="BenefitSeq")
    series_name = models.CharField(db_column="SeriesName", max_length=20)
    plan_name = models.CharField(db_column="PlanName", max_length=30)
    writing_company_code = models.CharField(db_column="WritingCompanyCode", max_length=3)
    writing_number = models.CharField(db_column="WritingNumber", max_length=10)
    writing_sit_code = models.CharField(db_column="WritingSitCode", max_length=2)
    added_date = models.DateField(db_column="AddedDate")
    benefit_status = models.CharField(db_column="BenefitStatus", max_length=10)

    class Meta:
        managed = False
        db_table = "ContractBenefit"


class ContractPremium(models.Model):
    pk = models.CompositePrimaryKey("contract_number", "benefit_seq", "premium_code")
    contract_number = models.CharField(db_column="ContractNumber", max_length=12)
    benefit_seq = models.IntegerField(db_column="BenefitSeq")
    premium_code = models.CharField(db_column="PremiumCode", max_length=4)
    modal_premium = models.DecimalField(db_column="ModalPremium", max_digits=12, decimal_places=2)
    start_date = models.DateField(db_column="StartDate")
    end_date = models.DateField(db_column="EndDate", null=True)

    class Meta:
        managed = False
        db_table = "ContractPremium"


class ContractingPartyInRole(models.Model):
    pk = models.CompositePrimaryKey("contract", "customer", "role")
    contract = models.ForeignKey(Contract, DO, db_column="ContractNumber", related_name="parties")
    customer = models.ForeignKey(Customer, DO, db_column="CustomerID", related_name="contract_roles")
    role = models.CharField(db_column="ContractingRole", max_length=8)       # OWNER / PAYER / INSURED
    start_date = models.DateField(db_column="StartDate")
    end_date = models.DateField(db_column="EndDate", null=True)

    class Meta:
        managed = False
        db_table = "ContractingPartyInRole"


class BenefitProductionUnit(models.Model):
    pk = models.CompositePrimaryKey("contract_number", "benefit_seq", "associate")
    contract_number = models.CharField(db_column="ContractNumber", max_length=12)
    benefit_seq = models.IntegerField(db_column="BenefitSeq")
    associate = models.ForeignKey(Associate, DO, db_column="AssociateID")
    hier_unit = models.ForeignKey(SalesHierarchy, DO, db_column="HierUnitID")

    class Meta:
        managed = False
        db_table = "BenefitProductionUnit"


class ProductionCredit(models.Model):
    pk = models.CompositePrimaryKey("contract_number", "benefit_seq", "premium_code", "associate")
    contract_number = models.CharField(db_column="ContractNumber", max_length=12)
    benefit_seq = models.IntegerField(db_column="BenefitSeq")
    premium_code = models.CharField(db_column="PremiumCode", max_length=4)
    associate = models.ForeignKey(Associate, DO, db_column="AssociateID")
    split_percentage = models.DecimalField(db_column="ProductionCreditSplitPercentage", max_digits=5, decimal_places=2)

    class Meta:
        managed = False
        db_table = "ProductionCredit"
