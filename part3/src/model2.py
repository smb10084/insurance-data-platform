"""Part II logical schema = Part I model (imported unchanged) + documented optimization steps + hybrid extensions.
Every change is recorded in OPT (optimization log) so the report, DDL and ERD are generated from one source."""
import copy
import model as p1

E = copy.deepcopy(p1.E)
REL = copy.deepcopy(p1.REL)
CHECKS = copy.deepcopy(p1.CHECKS)
COMPOSITE_AK = set(p1.COMPOSITE_AK)
AREAS = dict(p1.AREAS)
AREAS.update({
    "GEO": ("Geography (conformed dimension)", "#E3F1E3", "#2E7D32", "New - links internal data to public datasets"),
    "HLT": ("Health Knowledge & Measures", "#FFE8E0", "#C2410C", "New - chronic conditions, risk factors, county measures"),
    "LAK": ("Data Lake Metadata & Governance", "#E8EAF6", "#3949AB", "New - catalog, assets, lineage, data quality"),
    "DOC": ("Unstructured & Semi-structured Data", "#F3E5F5", "#7B1FA2", "New - documents, NLP extractions, consents, wearables"),
    "ANL": ("Analytics Feedback (Insight to Decision)", "#E0F7FA", "#00838F", "New - models, risk scores, rate adjustments, quotes"),
})
OPT = []   # optimization log: (id, step, normal form / rationale, change)
V = lambda n: f"VARCHAR({n})"
MONEY, PCT = "DECIMAL(12,2)", "DECIMAL(5,2)"

def ent(name, area, kind, desc, attrs, src="(new in Part II)"):
    attrs = [(a[0], a[1], True if a[3] == "D" else a[2], a[3], a[4]) for a in attrs]
    E[name] = dict(area=area, kind=kind, desc=desc, attrs=attrs, src=src)
def rel(child, ccols, parent, pcols, ident, card, verb):
    REL.append(dict(child=child, ccols=ccols, parent=parent, pcols=pcols, ident=ident, card=card, verb=verb))
def drop_attr(ent_name, col):
    E[ent_name]["attrs"] = [a for a in E[ent_name]["attrs"] if a[0] != col]

# =====================================================================================
# A. NORMALIZATION / OPTIMIZATION OF THE PART I SCHEMA
# =====================================================================================
# A1 - 3NF: License facts depend on (AssociateID, LicenseState), not on the writing number.
lic_cols = {a[0]: a for a in E["WritingNumber"]["attrs"]}
ent("License", "ASC", "Weak", "A state insurance license held by an associate (split out of WritingNumber to remove a transitive dependency).", [
    ("AssociateID", "INTEGER", False, "PFK", "Licensed associate."),
    ("LicenseState", "CHAR(2)", False, "PK", "State DOI that issued the license."),
    ("LicenseNumber", V(20), False, "AK", "State license number."),
    ("LicenseIssueDate", "DATE", False, "", "License issued."),
    ("ExpirationDate", "DATE", True, "", "License expires."),
], "License (blueprint) - restored by 3NF decomposition")
drop_attr("WritingNumber", "LicenseNumber")
drop_attr("WritingNumber", "ExpirationDate")
E["WritingNumber"]["attrs"] = [(a[0], a[1], a[2], "FK" if a[0] == "LicenseState" else a[3],
                                "State license under which the writing number was granted." if a[0] == "LicenseState" else a[4])
                               for a in E["WritingNumber"]["attrs"]]
rel("License", ["AssociateID"], "Associate", ["AssociateID"], True, "1 : 0..n", "is licensed by")
rel("WritingNumber", ["AssociateID", "LicenseState"], "License", ["AssociateID", "LicenseState"], False, "1 : 1..n", "authorizes")
OPT.append(("O3a", "Third normal form", "WritingNumber had (CompanyCode, WritingNumber) -> AssociateID, LicenseState and (AssociateID, LicenseState) -> LicenseNumber, ExpirationDate: a transitive dependency. The same license number was repeated on every writing number granted under it (update anomaly: renewing a license meant updating several rows). Rule R2, supported by Part I case S2.",
            "Decomposed into License(AssociateID, LicenseState, LicenseNumber, LicenseIssueDate, ExpirationDate) and WritingNumber(..., AssociateID, LicenseState) with a composite FK to License. Lossless join on (AssociateID, LicenseState); dependency preserving."))

# A2 - derived / aggregated attributes removed from base relations, re-exposed as views.
for t, c in [("Account", "AnnualizedPremium"), ("Account", "TotalPolicyCount"), ("Contract", "AnnualizedPremium"), ("Premium_MgmtContract", "CommissionAmount")]:
    drop_attr(t, c)
OPT.append(("O3b", "Remove derived data (3NF / redundancy)", "Account.AnnualizedPremium, Account.TotalPolicyCount, Contract.AnnualizedPremium and Premium_MgmtContract.CommissionAmount are functionally determined by other rows (ContractPremium, Premium_MgmtContract). Stored copies can disagree with their sources.",
            "Dropped from the base tables and re-exposed as views v_contract_premium, v_account_portfolio and v_commission. In the cloud ODS/DW they can be materialized nightly."))

# A3 - SalesHierarchy.StateCode is determined by the STATEOP ancestor.
drop_attr("SalesHierarchy", "StateCode")
E["SalesHierarchy"]["attrs"].insert(4, ("StateCode", "CHAR(2)", True, "", "Only on STATEOP rows; descendants inherit it through v_sales_hierarchy (recursive CTE)."))
CHECKS["SalesHierarchy"] = CHECKS.get("SalesHierarchy", []) + ["CHECK ((UnitLevel = 'STATEOP' AND StateCode IS NOT NULL) OR (UnitLevel <> 'STATEOP' AND StateCode IS NULL))"]
OPT.append(('O3c', 'Remove stored repetition (SalesHierarchy)', 'Below state level, StateCode repeated the value of the STATEOP ancestor. ParentUnitID -> StateCode is not a functional dependency of the whole table (a territory spans several states), so this is stored redundancy rather than a normal-form violation, but it still allows a district to disagree with its state operation.',
            'StateCode is stored only on STATEOP rows (CHECK) and inherited by descendants through the recursive view v_sales_hierarchy (MySQL 8 WITH RECURSIVE). The alternative of keeping it with a nightly check was rejected because the view removes the anomaly at no cost. UnitLevel (rule R8: ParentUnitID -> UnitLevel) is kept for now; dropping it is deferred until R8 is confirmed.'))

# A4 - Customer residence (needed to relate customers to public geographic data).
E["Customer"]["attrs"].append(("ResidenceZip", "CHAR(5)", True, "FK", "Residence ZIP (5-digit); county is derived through ZipCounty, not stored."))
OPT.append(("O4", "Avoid a transitive dependency when adding geography", "Relating a customer to county health data needs the residence county. Storing ResidenceCounty next to ResidenceZip would create ZIP -> county, and a ZIP can span counties, so it is not even a true function.",
            "Customer stores only ResidenceZip (FK to GeoZip). The M:N ZIP-county relationship is a separate relation ZipCounty(Zip, CountyFIPS, ResidentialRatio), from the HUD/USPS crosswalk."))

# A5 - Decisions documented but NOT changed (controlled redundancy / mapping options)
OPT.append(("O1", "First normal form", "Checked all 26 Part I relations: every attribute is atomic and there are no repeating groups. The blueprint's repeating PMR_*_Fields groups were already excluded in Part I.",
            "No change. The new JSON columns (Document.MetadataJSON, DataAsset.SchemaJSON, ModelVersion.MetricsJSON) hold semi-structured metadata that is read as a whole. Fields that are queried are promoted to generated columns, keeping relational access 1NF."))
OPT.append(('O2', 'Second normal form (full FD analysis)', 'Every one of the 26 Part I relations was analysed for keys, functional dependencies and highest normal form (Appendix D). Partial dependencies were found in ProductionCredit (HierUnitID depends on ContractNumber, BenefitSeq, AssociateID: the district is fixed when the benefit is sold, not per premium) and, if business rules R1-R9 are confirmed, in Account and BillingAccount (ZIP -> city, state), CommissionBeneficiary, WritingNumber, Account_Associate, ProductPlan, ContractPremium and Premium_MgmtContract.',
            'WritingNumber fixed (O3a). The other decompositions are designed and documented in Table 4-2 but deferred to Part III, because most rest on rules not yet confirmed and all change Part I case tables. Every one of these dependencies currently holds in the case data, and the post-load check script verifies it after each MySQL load.'))
OPT.append(('O5', 'Boyce-Codd normal form', 'Every determinant must be a candidate key. 13 of the 26 Part I relations are in BCNF without change. Account_BillingAccount is in BCNF but has a second candidate key (AccountID, LineOfBusiness, EmployeeClass, StartDate) that Part I does not declare, so two billing routings starting the same day would be accepted.',
            'Declaring that key as UNIQUE, plus a no-overlap check on routing periods, is scheduled for Part III. All new Part II tables are in BCNF.'))
OPT.append(('O6', 'Controlled redundancy: contract plan', 'Contract(SeriesName, PlanName) repeats the plan of its base benefit (BenefitSeq 1), and through SeriesName -> LineOfBusiness (rule R1) Contract is in 2NF, not 3NF. Two answers are defensible: drop the columns and read the plan from the BASE benefit, or keep them as a documented denormalization.',
            'Kept: the issued base plan never changes and is the main routing key for billing, ratebook and reporting queries. A trigger rejects a base benefit whose plan differs from the contract plan, so the copies cannot disagree. The R1 decomposition (ProductSeries table) is deferred with the other rule-based changes.'))
OPT.append(("O7", "EER-to-relational mapping choice", "Customer is a superclass with PERSON / TRUST / ORG subclasses; Contract is specialized by line of business. Options (Elmasri & Navathe, Ch. 9): separate superclass and subclass relations (8A), subclass-only relations (8B), or a single relation with a type attribute (8C/8D).",
            "Single relation with a type attribute (PartyType, LineOfBusiness), because subclass-specific attributes are few and most queries span all subclasses. This avoids joins at the cost of some nullable columns, which CHECK constraints guard."))
OPT.append(("O8", "Keys and data types for MySQL 8 / InnoDB", "Surrogate INTEGER keys (AUTO_INCREMENT in MySQL) keep clustered-index entries short. CHAR for fixed-length codes (FIPS, state, ZIP), DECIMAL for money and rates, utf8mb4 for names.",
            "Applied in the generated DDL; natural keys kept as UNIQUE alternate keys."))
OPT.append(("O9", "Indexes for the main access paths", "InnoDB automatically indexes PKs and FK columns. Added composite secondary indexes for the hybrid query paths: county measure by indicator and year, risk scores by condition and date, quotes by customer and time, documents by type and date, customer roles by customer.",
            "See INDEXES in the DDL. No index was added on low-selectivity flags."))
OPT.append(("O10", "Partitioning decision", "Range partitioning by year was considered for CountyMeasure and CountyRiskScore. InnoDB does not support foreign keys on partitioned tables, and the volume per year is small (about 3,000 counties x 40 measures).",
            "Not partitioned in MySQL. Long history stays in the data lake (Parquet in ADLS) and is queried through Synapse serverless SQL; MySQL keeps current and recent years."))

# =====================================================================================
# B. HYBRID EXTENSIONS
# =====================================================================================
# ---- Geography
ent("GeoCounty", "GEO", "Strong", "US county (FIPS) - the join key between internal data and public health datasets.", [
    ("CountyFIPS", "CHAR(5)", False, "PK", "5-digit state+county FIPS code."),
    ("StateCode", "CHAR(2)", False, "", "USPS state code."),
    ("CountyName", V(60), False, "", "County name."),
    ("Population", "INTEGER", True, "", "Total population (CDC PLACES)."),
])
ent("GeoZip", "GEO", "Strong", "5-digit ZIP code reference.", [
    ("Zip", "CHAR(5)", False, "PK", "ZIP code."),
    ("PrimaryCity", V(40), False, "", "USPS preferred city."),
    ("StateCode", "CHAR(2)", False, "", "State."),
])
ent("ZipCounty", "GEO", "Associative", "M:N ZIP-to-county crosswalk with the share of residential addresses (HUD USPS crosswalk).", [
    ("Zip", "CHAR(5)", False, "PFK", "ZIP."),
    ("CountyFIPS", "CHAR(5)", False, "PFK", "County."),
    ("ResidentialRatio", "DECIMAL(6,4)", False, "", "Share of the ZIP's residential addresses in the county (sums to 1 per ZIP)."),
])
rel("ZipCounty", ["Zip"], "GeoZip", ["Zip"], True, "1 : 1..n", "lies in")
rel("ZipCounty", ["CountyFIPS"], "GeoCounty", ["CountyFIPS"], True, "1 : 0..n", "contains")
rel("Customer", ["ResidenceZip"], "GeoZip", ["Zip"], False, "0..1 : 0..n", "is home of")

# ---- Health knowledge (from the spec's chronic-disease diagram)
ent("ChronicCondition", "HLT", "Strong", "Chronic disease the insurer forecasts (the spec diagram's 'typical chronic diseases').", [
    ("ConditionCode", V(14), False, "PK", "CARDIOVASCULAR, DIABETES, CANCER, HYPERLIPIDEMIA, OBESITY, CHRONIC_RESP."),
    ("ConditionName", V(60), False, "", "Display name."),
    ("ICD10Range", V(20), True, "", "Indicative ICD-10 range."),
])
ent("RiskFactor", "HLT", "Strong", "Factor that drives chronic disease, classified as in the spec diagram.", [
    ("FactorCode", V(16), False, "PK", "e.g. SMOKING, PHYS_INACTIVITY, SHORT_SLEEP, AGE65, RURAL, PM25."),
    ("FactorName", V(60), False, "", "Display name."),
    ("FactorClass", V(16), False, "", "CHANGEABLE, UNCHANGEABLE, HARD_TO_CHANGE, SOCIAL_ENVIRON."),
])
ent("ConditionRiskFactor", "HLT", "Associative", "Resolves ChronicCondition n..n RiskFactor: which factors drive which condition, and how strongly (used by the risk model).", [
    ("ConditionCode", V(14), False, "PFK", "Condition."),
    ("FactorCode", V(16), False, "PFK", "Factor."),
    ("Direction", "SMALLINT", False, "", "+1 raises risk, -1 lowers risk."),
    ("Weight", "DECIMAL(4,2)", False, "", "Relative weight in the baseline index (0-1)."),
])
ent("Measure", "HLT", "Strong", "Catalog of observable indicators in the lake (a prevalence of a condition, or the level of a factor).", [
    ("MeasureCode", V(24), False, "PK", "e.g. PLACES_DIABETES, CHR_PCT_AGE65."),
    ("MeasureName", V(80), False, "", "Display name."),
    ("Unit", V(16), False, "", "PERCENT, USD, UG_M3, YEARS, INDEX."),
    ("ConditionCode", V(14), True, "FK", "Set when the measure is a condition prevalence."),
    ("FactorCode", V(16), True, "FK", "Set when the measure quantifies a risk factor."),
    ("SourceCode", V(12), False, "FK", "Publishing data source."),
])
ent("CountyMeasure", "HLT", "Associative", "Value of a measure for a county and period, loaded from the gold zone of the lake.", [
    ("CountyFIPS", "CHAR(5)", False, "PFK", "County."),
    ("MeasureCode", V(24), False, "PFK", "Measure."),
    ("PeriodYear", "SMALLINT", False, "PK", "Data year (survey year)."),
    ("MeasureValue", "DECIMAL(12,4)", False, "", "Value in the measure's unit."),
    ("AssetID", "INTEGER", False, "FK", "Lake asset the value was loaded from (lineage)."),
])
rel("ConditionRiskFactor", ["ConditionCode"], "ChronicCondition", ["ConditionCode"], True, "1 : 1..n", "is driven by")
rel("ConditionRiskFactor", ["FactorCode"], "RiskFactor", ["FactorCode"], True, "1 : 0..n", "drives")
rel("Measure", ["ConditionCode"], "ChronicCondition", ["ConditionCode"], False, "0..1 : 0..n", "measured by")
rel("Measure", ["FactorCode"], "RiskFactor", ["FactorCode"], False, "0..1 : 0..n", "quantified by")
rel("CountyMeasure", ["CountyFIPS"], "GeoCounty", ["CountyFIPS"], True, "1 : 0..n", "observed in")
rel("CountyMeasure", ["MeasureCode"], "Measure", ["MeasureCode"], True, "1 : 0..n", "has value")
CHECKS["Measure"] = ["CHECK (ConditionCode IS NULL OR FactorCode IS NULL)"]
CHECKS["RiskFactor"] = ["CHECK (FactorClass IN ('CHANGEABLE','UNCHANGEABLE','HARD_TO_CHANGE','SOCIAL_ENVIRON'))"]

# ---- Lake metadata & governance
ent("DataSource", "LAK", "Strong", "External or internal producer of data in the lake (data catalog entry).", [
    ("SourceCode", V(12), False, "PK", "CDC_PLACES, CHR, PUBMED, INS_APS, INS_WELL."),
    ("SourceName", V(80), False, "", "Dataset name."),
    ("Publisher", V(80), False, "", "Publishing organization."),
    ("AccessURL", V(255), False, "", "Download / API endpoint."),
    ("License", V(60), False, "", "Usage terms."),
    ("RefreshCadence", V(10), False, "", "ANNUAL, MONTHLY, DAILY, STREAM."),
    ("Classification", V(12), False, "", "PUBLIC, CONFIDENTIAL, PHI."),
    ("DataSteward", V(60), False, "", "Accountable owner (governance)."),
])
ent("DataAsset", "LAK", "Strong", "A physical object in the data lake (file or folder) in a given zone.", [
    ("AssetID", "INTEGER", False, "PK", "Surrogate key."),
    ("SourceCode", V(12), False, "FK", "Producer."),
    ("Zone", V(6), False, "", "BRONZE (raw), SILVER (conformed), GOLD (curated)."),
    ("StorageURI", V(255), False, "AK", "abfss://<zone>@<account>.dfs.core.windows.net/... path."),
    ("FileFormat", V(8), False, "", "CSV, JSONL, TXT, JSON, PARQUET."),
    ("IngestedAt", "TIMESTAMP", False, "", "Load time."),
    ("RecordCount", "INTEGER", True, "", "Rows / documents."),
    ("ByteSize", "INTEGER", True, "", "Size."),
    ("ContentSHA256", "CHAR(64)", False, "", "Integrity hash."),
    ("SchemaJSON", "JSON", True, "", "Inferred schema (schema-on-read)."),
])
ent("AssetLineage", "LAK", "Associative", "Recursive DataAsset n..n DataAsset: which assets a transformation read and wrote.", [
    ("InputAssetID", "INTEGER", False, "PFK", "Asset read."),
    ("OutputAssetID", "INTEGER", False, "PFK", "Asset written."),
    ("TransformName", V(40), False, "", "Pipeline step (e.g. bronze_to_silver_places)."),
])
ent("DataQualityResult", "LAK", "Weak", "Outcome of a data-quality rule run against an asset.", [
    ("AssetID", "INTEGER", False, "PFK", "Asset checked."),
    ("RuleName", V(40), False, "PK", "e.g. completeness_fips, range_prevalence_0_100."),
    ("CheckedAt", "TIMESTAMP", False, "PK", "Run time."),
    ("Passed", "BOOLEAN", False, "", "Result."),
    ("FailedRecords", "INTEGER", False, "", "Records violating the rule."),
])
rel("DataAsset", ["SourceCode"], "DataSource", ["SourceCode"], False, "1 : 1..n", "produces")
rel("AssetLineage", ["InputAssetID"], "DataAsset", ["AssetID"], True, "1 : 0..n", "feeds")
rel("AssetLineage", ["OutputAssetID"], "DataAsset", ["AssetID"], True, "1 : 0..n", "derived from")
rel("DataQualityResult", ["AssetID"], "DataAsset", ["AssetID"], True, "1 : 0..n", "checked by")
rel("Measure", ["SourceCode"], "DataSource", ["SourceCode"], False, "1 : 0..n", "publishes")
rel("CountyMeasure", ["AssetID"], "DataAsset", ["AssetID"], False, "1 : 0..n", "loaded from")
CHECKS["DataAsset"] = ["CHECK (Zone IN ('BRONZE','SILVER','GOLD'))"]
CHECKS["DataSource"] = ["CHECK (Classification IN ('PUBLIC','CONFIDENTIAL','PHI'))"]

# ---- Unstructured & semi-structured
ent("Document", "DOC", "Strong", "Unstructured or semi-structured object stored in the lake (the bytes stay in ADLS; the database keeps metadata and the URI).", [
    ("DocumentID", "INTEGER", False, "PK", "Surrogate key."),
    ("DocType", V(12), False, "", "APS (physician statement), UW_NOTE, LITERATURE, WEARABLE."),
    ("AssetID", "INTEGER", False, "FK", "Lake asset that holds the document."),
    ("StorageURI", V(255), False, "AK", "Object path in the lake."),
    ("MimeType", V(40), False, "", "text/plain, application/json, application/pdf."),
    ("ContentSHA256", "CHAR(64)", False, "", "Integrity hash."),
    ("DocumentDate", "DATE", False, "", "Date written / collected."),
    ("Classification", V(12), False, "", "PUBLIC, CONFIDENTIAL, PHI."),
    ("MetadataJSON", "JSON", True, "", "Source-specific metadata (e.g. PMID, MeSH terms, device id)."),
])
ent("CustomerDocument", "DOC", "Associative", "Resolves Customer n..n Document (a document can concern several parties).", [
    ("CustomerID", "INTEGER", False, "PFK", "Customer."),
    ("DocumentID", "INTEGER", False, "PFK", "Document."),
    ("LinkRole", V(12), False, "", "UNDERWRITING, CLAIM, WELLNESS."),
])
ent("DocumentCondition", "DOC", "Associative", "Resolves Document n..n ChronicCondition: conditions mentioned in a document, as extracted by NLP or tagged manually.", [
    ("DocumentID", "INTEGER", False, "PFK", "Document."),
    ("ConditionCode", V(14), False, "PFK", "Condition mentioned."),
    ("Method", V(8), False, "PK", "KEYWORD, NLP, MESH, MANUAL."),
    ("Negated", "BOOLEAN", False, "", "TRUE for 'denies diabetes'."),
    ("Confidence", "DECIMAL(4,3)", False, "", "0-1."),
])
ent("CustomerConsent", "DOC", "Weak", "Consent a customer gave (or revoked) for using health or wellness data (HIPAA / state privacy law).", [
    ("CustomerID", "INTEGER", False, "PFK", "Customer."),
    ("ConsentType", V(14), False, "PK", "HEALTH_HISTORY, WELLNESS_DATA."),
    ("GrantedAt", "TIMESTAMP", False, "PK", "When granted."),
    ("RevokedAt", "TIMESTAMP", True, "", "When revoked."),
])
ent("CustomerCondition", "DOC", "Associative", "Customer n..n ChronicCondition: the customer's own health history (declared on the application or confirmed from an APS).", [
    ("CustomerID", "INTEGER", False, "PFK", "Customer."),
    ("ConditionCode", V(14), False, "PFK", "Condition."),
    ("Source", V(10), False, "PK", "DECLARED, APS."),
    ("FirstRecorded", "DATE", False, "", "Date first recorded."),
    ("EvidenceDocumentID", "INTEGER", True, "FK", "Supporting document."),
])
ent("CustomerFactorObservation", "DOC", "Weak", "Individual-level observation of a changeable risk factor (e.g. weekly average sleep or steps from a consented wellness feed).", [
    ("CustomerID", "INTEGER", False, "PFK", "Customer."),
    ("FactorCode", V(16), False, "PFK", "Factor."),
    ("ObservedWeek", "DATE", False, "PK", "Week start."),
    ("ObservedValue", "DECIMAL(10,2)", False, "", "Weekly average."),
    ("SourceDocumentID", "INTEGER", False, "FK", "Wearable feed document."),
])
rel("Document", ["AssetID"], "DataAsset", ["AssetID"], False, "1 : 0..n", "stores")
rel("CustomerDocument", ["CustomerID"], "Customer", ["CustomerID"], True, "1 : 0..n", "has")
rel("CustomerDocument", ["DocumentID"], "Document", ["DocumentID"], True, "1 : 0..n", "concerns")
rel("DocumentCondition", ["DocumentID"], "Document", ["DocumentID"], True, "1 : 0..n", "mentions")
rel("DocumentCondition", ["ConditionCode"], "ChronicCondition", ["ConditionCode"], True, "1 : 0..n", "mentioned in")
rel("CustomerConsent", ["CustomerID"], "Customer", ["CustomerID"], True, "1 : 0..n", "grants")
rel("CustomerCondition", ["CustomerID"], "Customer", ["CustomerID"], True, "1 : 0..n", "has history of")
rel("CustomerCondition", ["ConditionCode"], "ChronicCondition", ["ConditionCode"], True, "1 : 0..n", "recorded for")
rel("CustomerCondition", ["EvidenceDocumentID"], "Document", ["DocumentID"], False, "0..1 : 0..n", "evidences")
rel("CustomerFactorObservation", ["CustomerID"], "Customer", ["CustomerID"], True, "1 : 0..n", "observed for")
rel("CustomerFactorObservation", ["FactorCode"], "RiskFactor", ["FactorCode"], True, "1 : 0..n", "observed as")
rel("CustomerFactorObservation", ["SourceDocumentID"], "Document", ["DocumentID"], False, "1 : 0..n", "sourced from")
CHECKS["Document"] = ["CHECK (DocType IN ('APS','UW_NOTE','LITERATURE','WEARABLE'))", "CHECK (Classification IN ('PUBLIC','CONFIDENTIAL','PHI'))"]

# ---- Analytics feedback loop (insight -> ratebook -> quote)
ent("ModelVersion", "ANL", "Strong", "A registered version of a risk model (model registry; supports explainability and audit).", [
    ("ModelID", "INTEGER", False, "PK", "Surrogate key."),
    ("ModelName", V(40), False, "AK", "e.g. county_chronic_risk_index."),
    ("Version", V(10), False, "AK", "Semantic version."),
    ("Algorithm", V(80), False, "", "e.g. weighted z-score index (baseline), LightGBM."),
    ("TrainingAssetID", "INTEGER", False, "FK", "Gold asset used to build the model (lineage)."),
    ("TrainedAt", "TIMESTAMP", False, "", "Build time."),
    ("Status", V(10), False, "", "CANDIDATE, APPROVED, RETIRED."),
    ("MetricsJSON", "JSON", True, "", "Validation metrics, fairness checks."),
])
ent("CountyRiskScore", "ANL", "Associative", "Model output: chronic-condition risk index for a county (GeoCounty n..n ChronicCondition n..n ModelVersion).", [
    ("CountyFIPS", "CHAR(5)", False, "PFK", "County."),
    ("ConditionCode", V(14), False, "PFK", "Condition."),
    ("ModelID", "INTEGER", False, "PFK", "Model version."),
    ("AsOfDate", "DATE", False, "PK", "Scoring date."),
    ("RiskIndex", "DECIMAL(8,4)", False, "", "Standardized index (0 = average of counties in scope)."),
    ("PercentileRank", "DECIMAL(5,4)", False, "", "0-1 rank among counties."),
])
ent("RateAdjustment", "ANL", "Strong", "Proposed or approved geographic rating factor for a ratebook plan (the point where analytics updates the transactional system).", [
    ("RateAdjID", "INTEGER", False, "PK", "Surrogate key."),
    ("LineOfBusiness", V(4), False, "FK", "Ratebook plan."),
    ("SeriesName", V(20), False, "FK", "Ratebook plan."),
    ("PlanName", V(30), False, "FK", "Ratebook plan."),
    ("CountyFIPS", "CHAR(5)", False, "FK", "Rating area."),
    ("EffectiveDate", "DATE", False, "", "Effective from."),
    ("Factor", "DECIMAL(6,4)", False, "", "Multiplier on the base rate (e.g. 1.0300)."),
    ("ModelID", "INTEGER", False, "FK", "Model that proposed it."),
    ("Status", V(10), False, "", "PROPOSED, APPROVED, REJECTED."),
    ("ApprovedBy", V(40), True, "", "Actuary who approved (human-in-the-loop)."),
])
ent("Quote", "ANL", "Strong", "A premium quote produced for a prospect or customer (Part IV 'request a quote' use case).", [
    ("QuoteID", "INTEGER", False, "PK", "Surrogate key."),
    ("CustomerID", "INTEGER", True, "FK", "Customer (NULL for an anonymous prospect)."),
    ("LineOfBusiness", V(4), False, "FK", "Plan quoted."),
    ("SeriesName", V(20), False, "FK", "Plan quoted."),
    ("PlanName", V(30), False, "FK", "Plan quoted."),
    ("CountyFIPS", "CHAR(5)", False, "FK", "Rating area."),
    ("QuotedAt", "TIMESTAMP", False, "", "Quote time."),
    ("BaseModalPremium", MONEY, False, "", "Ratebook base premium."),
    ("RateAdjID", "INTEGER", True, "FK", "Geographic factor applied."),
    ("QuotedModalPremium", MONEY, False, "", "Base x factor (stored: the quote is a legal offer at that time)."),
    ("Status", V(10), False, "", "OFFERED, ACCEPTED, EXPIRED."),
])
rel("ModelVersion", ["TrainingAssetID"], "DataAsset", ["AssetID"], False, "1 : 0..n", "trains")
rel("CountyRiskScore", ["CountyFIPS"], "GeoCounty", ["CountyFIPS"], True, "1 : 0..n", "scored for")
rel("CountyRiskScore", ["ConditionCode"], "ChronicCondition", ["ConditionCode"], True, "1 : 0..n", "scored on")
rel("CountyRiskScore", ["ModelID"], "ModelVersion", ["ModelID"], True, "1 : 0..n", "produces")
rel("RateAdjustment", ["LineOfBusiness", "SeriesName", "PlanName"], "ProductPlan", ["LineOfBusiness", "SeriesName", "PlanName"], False, "1 : 0..n", "adjusts")
rel("RateAdjustment", ["CountyFIPS"], "GeoCounty", ["CountyFIPS"], False, "1 : 0..n", "rates")
rel("RateAdjustment", ["ModelID"], "ModelVersion", ["ModelID"], False, "1 : 0..n", "proposes")
rel("Quote", ["CustomerID"], "Customer", ["CustomerID"], False, "0..1 : 0..n", "requests")
rel("Quote", ["LineOfBusiness", "SeriesName", "PlanName"], "ProductPlan", ["LineOfBusiness", "SeriesName", "PlanName"], False, "1 : 0..n", "quoted as")
rel("Quote", ["CountyFIPS"], "GeoCounty", ["CountyFIPS"], False, "1 : 0..n", "located in")
rel("Quote", ["RateAdjID"], "RateAdjustment", ["RateAdjID"], False, "0..1 : 0..n", "applies")
CHECKS["RateAdjustment"] = ["CHECK (Factor BETWEEN 0.80 AND 1.25)", "CHECK (Status <> 'APPROVED' OR ApprovedBy IS NOT NULL)"]
CHECKS["Quote"] = ["CHECK (QuotedModalPremium > 0)"]
CHECKS["CustomerConsent"] = ["CHECK (ConsentType IN ('HEALTH_HISTORY','WELLNESS_DATA'))"]

# ---- secondary indexes (O9)
INDEXES = [
    ("CountyMeasure", ["MeasureCode", "PeriodYear"]),
    ("CountyRiskScore", ["ConditionCode", "AsOfDate"]),
    ("Quote", ["CustomerID", "QuotedAt"]),
    ("Document", ["DocType", "DocumentDate"]),
    ("ContractingPartyInRole", ["CustomerID", "ContractingRole"]),
    ("Account_Member", ["CustomerID", "StartDate"]),
    ("RateAdjustment", ["LineOfBusiness", "SeriesName", "PlanName", "CountyFIPS", "EffectiveDate"]),
]

# ---- views (identical SQL runs on MySQL 8 and SQLite)
VIEWS = {
 "v_contract_premium": """SELECT c.ContractNumber, c.AccountID, c.LineOfBusiness,
  SUM(CASE cp.BillingMode WHEN 'WEEKLY' THEN cp.ModalPremium*52 WHEN 'SEMIMONTH' THEN cp.ModalPremium*24 ELSE cp.ModalPremium*12 END) AS AnnualizedPremium
FROM Contract c JOIN ContractPremium cp ON cp.ContractNumber = c.ContractNumber
WHERE cp.EndDate IS NULL GROUP BY c.ContractNumber, c.AccountID, c.LineOfBusiness""",
 "v_account_portfolio": """SELECT a.AccountID, a.AccountName, COUNT(v.ContractNumber) AS TotalPolicyCount, COALESCE(SUM(v.AnnualizedPremium),0) AS AnnualizedPremium
FROM Account a LEFT JOIN v_contract_premium v ON v.AccountID = a.AccountID GROUP BY a.AccountID, a.AccountName""",
 "v_commission": """SELECT pm.ContractNumber, pm.BenefitSeq, pm.PremiumCode, pm.CompanyCode, pm.WritingNumber, pm.SitCode,
  ROUND(cp.ModalPremium * pm.CommissionRate/100 * pm.CommissionSplitPct/100, 2) AS CommissionAmount
FROM Premium_MgmtContract pm JOIN ContractPremium cp ON cp.ContractNumber = pm.ContractNumber AND cp.BenefitSeq = pm.BenefitSeq AND cp.PremiumCode = pm.PremiumCode""",
 "v_sales_hierarchy": """WITH RECURSIVE h (HierUnitID, UnitLevel, UnitName, ParentUnitID, StateCode) AS (
  SELECT HierUnitID, UnitLevel, UnitName, ParentUnitID, StateCode FROM SalesHierarchy WHERE UnitLevel IN ('TERRITORY','STATEOP')
  UNION ALL
  SELECT s.HierUnitID, s.UnitLevel, s.UnitName, s.ParentUnitID, h.StateCode FROM SalesHierarchy s JOIN h ON s.ParentUnitID = h.HierUnitID WHERE s.UnitLevel NOT IN ('TERRITORY','STATEOP'))
SELECT * FROM h""",
 "v_customer_county": """SELECT c.CustomerID, zc.CountyFIPS, zc.ResidentialRatio
FROM Customer c JOIN ZipCounty zc ON zc.Zip = c.ResidenceZip
WHERE zc.ResidentialRatio = (SELECT MAX(z2.ResidentialRatio) FROM ZipCounty z2 WHERE z2.Zip = c.ResidenceZip)""",
 "v_county_profile": """SELECT g.CountyFIPS, g.StateCode, g.CountyName, m.MeasureCode, m.MeasureName, cm.PeriodYear, cm.MeasureValue, m.Unit, ds.Publisher
FROM GeoCounty g JOIN CountyMeasure cm ON cm.CountyFIPS = g.CountyFIPS JOIN Measure m ON m.MeasureCode = cm.MeasureCode JOIN DataSource ds ON ds.SourceCode = m.SourceCode""",
}

def pk(name):
    return [a[0] for a in E[name]["attrs"] if a[3] in ("PK", "PFK")]

def validate():
    for r in REL:
        cn = [a[0] for a in E[r["child"]]["attrs"]]
        assert all(c in cn for c in r["ccols"]), r
        assert r["pcols"] == pk(r["parent"]) or (r["parent"] == "License" and r["pcols"] == pk("License")), (r, pk(r["parent"]))
        if r["ident"]:
            assert all(c in pk(r["child"]) for c in r["ccols"]), ("ident FK not in PK", r)
    for t, cols in INDEXES:
        assert all(c in [a[0] for a in E[t]["attrs"]] for c in cols), (t, cols)
validate()
P1_TABLES = list(p1.E)
NEW_TABLES = [n for n in E if n not in p1.E]
