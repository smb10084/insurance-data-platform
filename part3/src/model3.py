"""Part III model = Part II hybrid logical schema (model2.py, imported unchanged) + the final normalization decisions (N1-N10)
+ the tables that record the machine-learning work (feature selection, predictions, fairness audit).
Every change is logged in NORM so the report, DDL and ERDs are generated from one source, as in Parts I and II.
Physical-design objects (indexes, partitioned archives, summary tables, events) live in physical3.py."""
import copy
import model2 as p2

E = copy.deepcopy(p2.E)
REL = copy.deepcopy(p2.REL)
CHECKS = copy.deepcopy(p2.CHECKS)
COMPOSITE_AK = set(p2.COMPOSITE_AK)
AREAS = dict(p2.AREAS)
AREAS["MLA"] = ("Machine Learning & Model Governance", "#FFF8E1", "#B26A00", "New in Part III - feature selection, predictions, fairness audit")
VIEWS = dict(p2.VIEWS)
INDEXES = list(p2.INDEXES)
V = p2.V
MONEY, PCT = p2.MONEY, p2.PCT
NORM = []      # (id, rule, decision, analysis, change)

def ent(name, area, kind, desc, attrs, src="(new in Part III)"):
    attrs = [(a[0], a[1], True if a[3] == "D" else a[2], a[3], a[4]) for a in attrs]
    E[name] = dict(area=area, kind=kind, desc=desc, attrs=attrs, src=src)
def rel(child, ccols, parent, pcols, ident, card, verb):
    REL.append(dict(child=child, ccols=ccols, parent=parent, pcols=pcols, ident=ident, card=card, verb=verb))
def drop_attr(t, col):
    n = len(E[t]["attrs"]); E[t]["attrs"] = [a for a in E[t]["attrs"] if a[0] != col]; assert len(E[t]["attrs"]) == n - 1, (t, col)
def drop_rel(child, parent):
    n = len(REL); REL[:] = [r for r in REL if not (r["child"] == child and r["parent"] == parent)]; assert len(REL) < n, (child, parent)
def set_key(t, col, key):
    E[t]["attrs"] = [(a[0], a[1], a[2], key if a[0] == col else a[3], a[4]) for a in E[t]["attrs"]]

PLAN3 = ["SeriesName", "PlanName"]

# =====================================================================================
# A. FINAL NORMALIZATION (closes the deferred findings of Part II, Table 4-2 / rules R1-R9)
# =====================================================================================
# N1 (R1 confirmed) - SeriesName -> LineOfBusiness: product series level restored (blueprint Product-h).
ent("ProductSeries", "RTB", "Strong", "A product series (e.g. HEALTH, TERM20) and the single line of business it belongs to (blueprint Product-h level, restored by N1).", [
    ("SeriesName", V(20), False, "PK", "Series name."),
    ("LineOfBusiness", V(4), False, "", "FSA, LIFE or AH. Rule R1: a series belongs to exactly one line of business."),
    ("SeriesDescription", V(80), True, "", "Description."),
], "Product-h (blueprint) - restored by N1")
CHECKS["ProductSeries"] = ["CHECK (LineOfBusiness IN ('FSA','LIFE','AH'))"]
drop_attr("ProductPlan", "LineOfBusiness")
set_key("ProductPlan", "SeriesName", "PFK")
rel("ProductPlan", ["SeriesName"], "ProductSeries", ["SeriesName"], True, "1 : 1..n", "offers")
for t in ("Contract", "ContractBenefit", "RateAdjustment", "Quote"):
    drop_rel(t, "ProductPlan")
    if t != "Contract":
        drop_attr(t, "LineOfBusiness")
    rel(t, PLAN3, "ProductPlan", PLAN3, False, "1 : 0..n", {"Contract": "issued as", "ContractBenefit": "sold as", "RateAdjustment": "adjusts", "Quote": "quoted as"}[t])
E["Contract"]["attrs"] = [(a[0], a[1], a[2], "" if a[0] == "LineOfBusiness" else a[3],
                           "Discriminator of the Life / A&H / Flex specialization; must equal the series' line of business (trigger, N1)." if a[0] == "LineOfBusiness" else a[4])
                          for a in E["Contract"]["attrs"]]
NORM.append(("N1", "R1: SeriesName -> LineOfBusiness", "Applied",
    "ProductPlan was keyed on (LineOfBusiness, SeriesName, PlanName), but a series belongs to one line of business, so (SeriesName, PlanName) is the real key and LineOfBusiness depended on part of it (2NF violation). The same FD made Contract and ContractBenefit 2NF only. The rule holds in every Part I case and matches how ratebooks are organized (a series is filed under one line).",
    "New ProductSeries(SeriesName, LineOfBusiness). ProductPlan re-keyed on (SeriesName, PlanName). LineOfBusiness dropped from ProductPlan, ContractBenefit, RateAdjustment and Quote; their foreign keys now use (SeriesName, PlanName). Contract keeps LineOfBusiness as the specialization discriminator (Part II, O7), guarded by trigger trg_contract_lob."))

# N2 (R6 confirmed) - ContractNumber -> BillingMode: billing mode belongs to the contract.
drop_attr("ContractPremium", "BillingMode")
E["Contract"]["attrs"].append(("BillingMode", V(10), False, "", "MONTHLY, SEMIMONTH, WEEKLY: one premium mode per contract (rule R6, N2)."))
CHECKS["Contract"] = CHECKS.get("Contract", []) + ["CHECK (BillingMode IN ('MONTHLY','SEMIMONTH','WEEKLY'))"]
NORM.append(("N2", "R6: ContractNumber -> BillingMode", "Applied",
    "ContractPremium(ContractNumber, BenefitSeq, PremiumCode) stored BillingMode on every premium, but a policy is billed in one mode, so BillingMode depended on ContractNumber alone (2NF violation; changing the mode meant updating every premium row).",
    "BillingMode moved to Contract. v_contract_premium reads the mode from Contract."))

# N3 (certain, from the Part I data dictionary) - production unit is fixed when the benefit is sold.
ent("BenefitProductionUnit", "CON", "Weak", "Sales district credited for a benefit, fixed when the benefit is sold (split out of ProductionCredit by N3).", [
    ("ContractNumber", V(12), False, "PFK", "Contract."),
    ("BenefitSeq", "INTEGER", False, "PFK", "Benefit."),
    ("AssociateID", "INTEGER", False, "PFK", "Selling associate."),
    ("HierUnitID", "INTEGER", False, "FK", "District the associate belonged to when the benefit was sold."),
], "ProductionCredit (blueprint) - split by N3")
drop_attr("ProductionCredit", "HierUnitID")
drop_rel("ProductionCredit", "SalesHierarchy")
rel("BenefitProductionUnit", ["ContractNumber", "BenefitSeq"], "ContractBenefit", ["ContractNumber", "BenefitSeq"], True, "1 : 0..n", "credited to")
rel("BenefitProductionUnit", ["AssociateID"], "Associate", ["AssociateID"], True, "1 : 0..n", "sells")
rel("BenefitProductionUnit", ["HierUnitID"], "SalesHierarchy", ["HierUnitID"], False, "1 : 0..n", "receives credit for")
rel("ProductionCredit", ["ContractNumber", "BenefitSeq", "AssociateID"], "BenefitProductionUnit", ["ContractNumber", "BenefitSeq", "AssociateID"], True, "1 : 1..n", "splits")
NORM.append(("N3", "(ContractNumber, BenefitSeq, AssociateID) -> HierUnitID", "Applied",
    "The Part I dictionary defines HierUnitID as the associate's district when the benefit was sold, so it is the same for every premium of that benefit (case K1: premium P02 starts later but is credited to the same district). It depended on part of the key (2NF violation). This finding needs no business rule.",
    "New BenefitProductionUnit(ContractNumber, BenefitSeq, AssociateID, HierUnitID). ProductionCredit keeps the split percentage per premium and references BenefitProductionUnit."))

# N4 (R9 confirmed) - commission rate and split are fixed at sale.
ent("BenefitCommission", "CON", "Weak", "Commission rate and split agreed for a writing SitCode when a benefit is sold (split out of Premium_MgmtContract by N4).", [
    ("ContractNumber", V(12), False, "PFK", "Contract."),
    ("BenefitSeq", "INTEGER", False, "PFK", "Benefit."),
    ("CompanyCode", "CHAR(3)", False, "PFK", "Writing company."),
    ("WritingNumber", V(10), False, "PFK", "Writing number."),
    ("SitCode", V(2), False, "PFK", "SitCode paid."),
    ("CommissionRate", PCT, False, "", "Rate paid at the time of sale (point-in-time snapshot of the schedule)."),
    ("CommissionSplitPct", PCT, False, "", "Share of the commission for this SitCode."),
], "Premium_MgmtContract (blueprint) - split by N4")
drop_attr("Premium_MgmtContract", "CommissionRate")
drop_attr("Premium_MgmtContract", "CommissionSplitPct")
rel("BenefitCommission", ["ContractNumber", "BenefitSeq"], "ContractBenefit", ["ContractNumber", "BenefitSeq"], True, "1 : 0..n", "commissioned as")
rel("BenefitCommission", ["CompanyCode", "WritingNumber", "SitCode"], "ManagerContract", ["CompanyCode", "WritingNumber", "SitCode"], True, "1 : 0..n", "earns")
rel("Premium_MgmtContract", ["ContractNumber", "BenefitSeq", "CompanyCode", "WritingNumber", "SitCode"], "BenefitCommission",
    ["ContractNumber", "BenefitSeq", "CompanyCode", "WritingNumber", "SitCode"], False, "1 : 1..n", "applies to")
CHECKS["BenefitCommission"] = ["CHECK (CommissionRate >= 0 AND CommissionRate <= 100)", "CHECK (CommissionSplitPct > 0 AND CommissionSplitPct <= 100)"]
NORM.append(("N4", "R9: rate and split fixed at sale", "Applied",
    "Premium_MgmtContract repeated CommissionRate and CommissionSplitPct on every premium of a benefit, although they are agreed once when the benefit is sold (2NF violation: they depend on the benefit and SitCode, not on the premium).",
    "New BenefitCommission keyed on (ContractNumber, BenefitSeq, CompanyCode, WritingNumber, SitCode). Premium_MgmtContract keeps one row per premium and SitCode and references it; v_commission computes the amount from both."))

# N5 (R4 confirmed) - one transfer reason per associate and date.
ent("CommissionTransfer", "ASC", "Weak", "A transfer of an associate's future commissions on a date: one bequest or assignment covering all heirs (split out of CommissionBeneficiary by N5).", [
    ("AssociateID", "INTEGER", False, "PFK", "Associate whose commissions are transferred."),
    ("StartDate", "DATE", False, "PK", "Effective date of the transfer."),
    ("Reason", V(10), False, "", "BEQUEST or ASSIGNMENT."),
], "CommissionBeneficiary (blueprint) - split by N5")
drop_attr("CommissionBeneficiary", "Reason")
rel("CommissionTransfer", ["AssociateID"], "Associate", ["AssociateID"], True, "1 : 0..n", "transfers")
rel("CommissionBeneficiary", ["AssociateID", "StartDate"], "CommissionTransfer", ["AssociateID", "StartDate"], True, "1 : 1..n", "shared by")
NORM.append(("N5", "R4: (AssociateID, StartDate) -> Reason", "Applied",
    "A transfer on one date is a single bequest or assignment for all heirs, so Reason depended on part of the key of CommissionBeneficiary (2NF violation; the reason was repeated for every heir).",
    "New CommissionTransfer(AssociateID, StartDate, Reason). CommissionBeneficiary keeps the heirs and shares; the 100% share rule now applies per transfer."))

# N6 (R5 confirmed) - last service date is per SitCode and account, not per role.
ent("AccountService", "ASC", "Associative", "Service relationship between an account and a SitCode, with the last service visit (split out of Account_Associate by N6).", [
    ("AccountID", "INTEGER", False, "PFK", "Account."),
    ("CompanyCode", "CHAR(3)", False, "PFK", "Company."),
    ("WritingNumber", V(10), False, "PFK", "Writing number."),
    ("SitCode", V(2), False, "PFK", "SitCode."),
    ("LastServiceDate", "DATE", True, "", "Last service call by this SitCode on the account, whatever roles it holds."),
], "Account_Associate (blueprint) - split by N6")
drop_attr("Account_Associate", "LastServiceDate")
drop_rel("Account_Associate", "Account")
drop_rel("Account_Associate", "ManagerContract")
rel("AccountService", ["AccountID"], "Account", ["AccountID"], True, "1 : 0..n", "is served by")
rel("AccountService", ["CompanyCode", "WritingNumber", "SitCode"], "ManagerContract", ["CompanyCode", "WritingNumber", "SitCode"], True, "1 : 0..n", "serves")
rel("Account_Associate", ["AccountID", "CompanyCode", "WritingNumber", "SitCode"], "AccountService", ["AccountID", "CompanyCode", "WritingNumber", "SitCode"], True, "1 : 1..n", "plays role in")
NORM.append(("N6", "R5: SitCode-level LastServiceDate", "Applied",
    "One SitCode can hold several roles on an account (servicing agent and writing agent), but the last service visit belongs to the SitCode on the account, so LastServiceDate depended on part of the key of Account_Associate (2NF violation).",
    "New AccountService(AccountID, CompanyCode, WritingNumber, SitCode, LastServiceDate); Account_Associate keeps the roles and their dates and references it."))

# N7 - declare the undeclared candidate key of Account_BillingAccount and stop overlapping routings.
CHECKS["Account_BillingAccount"] = CHECKS.get("Account_BillingAccount", []) + ["CONSTRAINT ak_AcctBill_route UNIQUE (AccountID, LineOfBusiness, EmployeeClass, StartDate)",
                                                                              "CHECK (EndDate IS NULL OR EndDate > StartDate)"]
NORM.append(("N7", "Second candidate key (Part II, O5)", "Applied",
    "(AccountID, LineOfBusiness, EmployeeClass, StartDate) is a candidate key that Part I and II did not declare, so two billing routings for the same account, line and class starting on the same day were accepted. A key alone cannot stop overlapping periods.",
    "UNIQUE constraint ak_AcctBill_route, CHECK EndDate > StartDate, and trigger trg_acctbill_no_overlap that rejects a routing period overlapping an existing one (rule A1 of Part I)."))

# N8 (R3 rejected), N9 (R7 rejected), N10 (R8 kept as controlled redundancy) - decisions without a decomposition.
NORM.append(("N8", "R3: PartyType -> SSNType", "Rejected (no change)",
    "The FD holds only if every person is identified by an SSN. A person can file with an ITIN (non-resident aliens, many new hires), and an ITIN is stored with SSNType = 'TIN'. The rule is therefore false and Customer is already in BCNF.",
    "None. SSNType stays an attribute of Customer; a CHECK limits it to SSN or TIN."))
CHECKS["Customer"] = CHECKS.get("Customer", []) + ["CHECK (SSNType IS NULL OR SSNType IN ('SSN','TIN'))"]
NORM.append(("N9", "R7: ZIP -> city, state", "Rejected (no change to the address)",
    "USPS allows several acceptable city names for one ZIP and some ZIPs cross state lines, so ZIP -> city, state is not a true FD. The account and billing addresses are legal mailing addresses and must be stored as written.",
    "Addresses kept. For the geographic join to GeoZip / ZipCounty, a stored generated column LocationZip5 = LEFT(LocationZip, 5) is added and indexed (physical design P5)."))
NORM.append(("N10", "R8: ParentUnitID -> UnitLevel", "Kept as controlled redundancy",
    "The FD holds (the hierarchy never skips a level), so UnitLevel could be derived from the unit's depth. It is kept because the O3c CHECK (StateCode only on STATEOP rows) and every sales report filter on it, and deriving it needs a recursive query per row.",
    "Trigger trg_unit_level rejects a unit whose level is not exactly one below its parent's, so the stored level cannot disagree with the hierarchy."))

# Views: Part II views adjusted to the new structure
VIEWS["v_contract_premium"] = """SELECT c.ContractNumber, c.AccountID, c.LineOfBusiness,
  SUM(CASE c.BillingMode WHEN 'WEEKLY' THEN cp.ModalPremium*52 WHEN 'SEMIMONTH' THEN cp.ModalPremium*24 ELSE cp.ModalPremium*12 END) AS AnnualizedPremium
FROM Contract c JOIN ContractPremium cp ON cp.ContractNumber = c.ContractNumber
WHERE cp.EndDate IS NULL GROUP BY c.ContractNumber, c.AccountID, c.LineOfBusiness"""
VIEWS["v_commission"] = """SELECT pm.ContractNumber, pm.BenefitSeq, pm.PremiumCode, pm.CompanyCode, pm.WritingNumber, pm.SitCode,
  ROUND(cp.ModalPremium * bc.CommissionRate/100 * bc.CommissionSplitPct/100, 2) AS CommissionAmount
FROM Premium_MgmtContract pm
JOIN ContractPremium cp ON cp.ContractNumber = pm.ContractNumber AND cp.BenefitSeq = pm.BenefitSeq AND cp.PremiumCode = pm.PremiumCode
JOIN BenefitCommission bc ON bc.ContractNumber = pm.ContractNumber AND bc.BenefitSeq = pm.BenefitSeq
  AND bc.CompanyCode = pm.CompanyCode AND bc.WritingNumber = pm.WritingNumber AND bc.SitCode = pm.SitCode"""
# The Part I relations, rebuilt as views over the normalized tables (lossless-join check, and the Part I case queries run on them unchanged)
P1_COMPAT = {
 "ProductPlan": """SELECT s.LineOfBusiness, p.SeriesName, p.PlanName, p.PlanKind, p.Description, p.RatebookLocationCode
FROM ProductPlan p JOIN ProductSeries s ON s.SeriesName = p.SeriesName""",
 "Contract": """SELECT ContractNumber, LineOfBusiness, SeriesName, PlanName, AccountID, AppSignDate, IssueDate, ActivityStatus, BillingMethod, PaymentToken FROM Contract""",
 "ContractBenefit": """SELECT b.ContractNumber, b.BenefitSeq, s.LineOfBusiness, b.SeriesName, b.PlanName, b.WritingCompanyCode, b.WritingNumber, b.WritingSitCode, b.AddedDate, b.BenefitStatus
FROM ContractBenefit b JOIN ProductSeries s ON s.SeriesName = b.SeriesName""",
 "ContractPremium": """SELECT cp.ContractNumber, cp.BenefitSeq, cp.PremiumCode, cp.ModalPremium, c.BillingMode, cp.StartDate, cp.EndDate
FROM ContractPremium cp JOIN Contract c ON c.ContractNumber = cp.ContractNumber""",
 "ProductionCredit": """SELECT pc.ContractNumber, pc.BenefitSeq, pc.PremiumCode, pc.AssociateID, u.HierUnitID, pc.ProductionCreditSplitPercentage
FROM ProductionCredit pc JOIN BenefitProductionUnit u ON u.ContractNumber = pc.ContractNumber AND u.BenefitSeq = pc.BenefitSeq AND u.AssociateID = pc.AssociateID""",
 "Premium_MgmtContract": """SELECT pm.ContractNumber, pm.BenefitSeq, pm.PremiumCode, pm.CompanyCode, pm.WritingNumber, pm.SitCode, bc.CommissionRate, bc.CommissionSplitPct
FROM Premium_MgmtContract pm JOIN BenefitCommission bc ON bc.ContractNumber = pm.ContractNumber AND bc.BenefitSeq = pm.BenefitSeq
  AND bc.CompanyCode = pm.CompanyCode AND bc.WritingNumber = pm.WritingNumber AND bc.SitCode = pm.SitCode""",
 "CommissionBeneficiary": """SELECT b.AssociateID, b.CustomerID, b.StartDate, b.SharePct, t.Reason
FROM CommissionBeneficiary b JOIN CommissionTransfer t ON t.AssociateID = b.AssociateID AND t.StartDate = b.StartDate""",
 "Account_Associate": """SELECT aa.AccountID, aa.CompanyCode, aa.WritingNumber, aa.SitCode, aa.AssociateRole, aa.StartDate, aa.EndDate, s.LastServiceDate
FROM Account_Associate aa JOIN AccountService s ON s.AccountID = aa.AccountID AND s.CompanyCode = aa.CompanyCode AND s.WritingNumber = aa.WritingNumber AND s.SitCode = aa.SitCode""",
}
for t, sql in P1_COMPAT.items():
    VIEWS[f"p1_{t}"] = sql

# =====================================================================================
# B. MACHINE LEARNING & MODEL GOVERNANCE (Part III, section 3)
# =====================================================================================
for col, typ, desc in [("ObservedValue", "DECIMAL(8,4)", "Observed prevalence (%) the model was compared with (NULL for index-only models)."),
                       ("PredictedValue", "DECIMAL(8,4)", "Model-predicted prevalence (%) from the county's risk factors (Part III model)."),
                       ("ResidualValue", "DECIMAL(8,4)", "Observed minus predicted: burden not explained by the risk factors (care-management signal).")]:
    E["CountyRiskScore"]["attrs"].append((col, typ, True, "", desc))
ent("ModelFeature", "MLA", "Associative", "Which lake measures a model version uses, how they were selected and how much each matters (feature selection, explainability).", [
    ("ModelID", "INTEGER", False, "PFK", "Model version."),
    ("MeasureCode", V(24), False, "PFK", "Lake measure."),
    ("FeatureRole", V(8), False, "", "TARGET, FEATURE, DROPPED, EXCLUDED."),
    ("SelectionReason", V(120), False, "", "Why it was kept, dropped or excluded (collinearity, PCA loading, fairness, leakage)."),
    ("Importance", "DECIMAL(8,5)", True, "", "Mean permutation importance (drop in R2) across targets; NULL when not used."),
])
ent("ModelFairnessResult", "MLA", "Weak", "Fairness audit of a model version: error and rate impact by county group (governance: fairness, accountability, transparency).", [
    ("ModelID", "INTEGER", False, "PFK", "Model version."),
    ("GroupAttribute", V(20), False, "PK", "INCOME_QUARTILE or RURALITY."),
    ("GroupValue", V(12), False, "PK", "e.g. Q1 (lowest income), RURAL, URBAN."),
    ("ConditionCode", V(14), False, "PFK", "Condition."),
    ("Counties", "INTEGER", False, "", "Counties in the group."),
    ("MeanResidual", "DECIMAL(8,4)", False, "", "Mean observed - predicted (bias: positive = model under-predicts)."),
    ("MAE", "DECIMAL(8,4)", False, "", "Mean absolute error in percentage points."),
    ("MeanRateFactor", "DECIMAL(6,4)", True, "", "Average proposed rate factor in the group."),
])
rel("ModelFeature", ["ModelID"], "ModelVersion", ["ModelID"], True, "1 : 0..n", "uses")
rel("ModelFeature", ["MeasureCode"], "Measure", ["MeasureCode"], True, "1 : 0..n", "feeds")
rel("ModelFairnessResult", ["ModelID"], "ModelVersion", ["ModelID"], True, "1 : 0..n", "is audited by")
rel("ModelFairnessResult", ["ConditionCode"], "ChronicCondition", ["ConditionCode"], True, "1 : 0..n", "audited for")
CHECKS["ModelFeature"] = ["CHECK (FeatureRole IN ('TARGET','FEATURE','DROPPED','EXCLUDED'))"]
CHECKS["ModelFairnessResult"] = ["CHECK (GroupAttribute IN ('INCOME_QUARTILE','RURALITY'))"]

# indexes: replace the Part II RateAdjustment path (LineOfBusiness was removed by N1)
INDEXES = [(t, c) for t, c in INDEXES if t != "RateAdjustment"] + [("RateAdjustment", ["SeriesName", "PlanName", "CountyFIPS", "EffectiveDate"])]

def pk(name):
    return [a[0] for a in E[name]["attrs"] if a[3] in ("PK", "PFK")]

def validate():
    names = set(E)
    for r in REL:
        assert r["child"] in names and r["parent"] in names, r
        cn = [a[0] for a in E[r["child"]]["attrs"]]
        assert all(c in cn for c in r["ccols"]), ("missing FK col", r)
        assert r["pcols"] == pk(r["parent"]) or set(r["pcols"]) == set(pk(r["parent"])), ("FK must reference PK", r, pk(r["parent"]))
        if r["ident"]:
            assert all(c in pk(r["child"]) for c in r["ccols"]), ("ident FK not in PK", r)
    for t, cols in INDEXES:
        assert all(c in [a[0] for a in E[t]["attrs"]] for c in cols), (t, cols)
validate()
P1_TABLES = list(p2.P1_TABLES)
P2_NEW = list(p2.NEW_TABLES)
NEW_TABLES = [n for n in E if n not in p2.E]
