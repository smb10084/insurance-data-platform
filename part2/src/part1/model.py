"""Insurance Enterprise Data Model (v2, amended) derived from the EDA Project Support Material blueprint.
Single source of truth: generators build DDL, DBML, the UML conceptual diagram, the IE logical ERD and the dictionary."""

# subject area: (label, fill, border, blueprint color / rough equivalent to existing system)
AREAS = {
    "ACC": ("Group Master / Flex Accounts", "#D9F3F7", "#1C8DA3", "Blue - Group Master (850036) / Flex Accounts"),
    "CUS": ("Customer Information", "#FBE0EC", "#B03A72", "Red - Customer Information (850036)"),
    "ASC": ("Agent / Associate Information", "#FFF6BF", "#A88B00", "Yellow - Agent Information (900023 / 850036)"),
    "RTB": ("Ratebook", "#E5E1F7", "#5446A8", "Purple - Ratebook (NA)"),
    "CON": ("Contracts / Flex Agreements", "#FDE3C8", "#C0631A", "Orange - Flex Agreements (850012) / Contract"),
}

E, REL = {}, []
def ent(name, area, kind, desc, attrs, src):
    attrs = [(a[0], a[1], True if a[3] == "D" else a[2], a[3], a[4]) for a in attrs]
    E[name] = dict(area=area, kind=kind, desc=desc, attrs=attrs, src=src)
def rel(child, ccols, parent, pcols, ident, card, verb, uml=None):
    REL.append(dict(child=child, ccols=ccols, parent=parent, pcols=pcols, ident=ident, card=card, verb=verb))

V = lambda n: f"VARCHAR({n})"
MONEY = "DECIMAL(12,2)"
PCT = "DECIMAL(5,2)"

# ======================= ACCOUNTS (blue) =======================
ent("Company", "ACC", "Strong", "An underwriting company of the group (Columbus-based or New York-based). Part of the logical key of Account.", [
    ("CompanyCode", "CHAR(3)", False, "PK", "COL = Columbus company, NYC = New York company."),
    ("CompanyName", V(60), False, "", "Legal name."),
    ("LegacyCompanyNo", V(10), True, "", "Company number in legacy systems."),
], "Company")
ent("Account", "ACC", "Strong", "An employer group (payroll account) that offers the company's products to its employees. Consolidated from GroupMaster Columbus, GroupMaster New York and Flex.", [
    ("AccountID", "INTEGER", False, "PK", "Surrogate key (amendment A1); the blueprint's logical key is kept as the alternate key."),
    ("CompanyCode", "CHAR(3)", False, "FK", "Company the group belongs to - part of the logical key."),
    ("AccountName", V(60), False, "AK", "Account name (part of the logical key)."),
    ("AccountName2", V(60), True, "", "Second name line."),
    ("LocationAddress1", V(60), False, "AK", "Location street (part of the logical key)."),
    ("LocationAddress2", V(60), True, "", "Suite / unit."),
    ("LocationCity", V(40), False, "AK", "City (part of the logical key)."),
    ("LocationState", "CHAR(2)", False, "AK", "State (part of the logical key)."),
    ("LocationZip", V(10), False, "AK", "ZIP (part of the logical key)."),
    ("TaxIDNumber", V(12), True, "", "Employer FEIN."),
    ("GroupNumber", V(12), True, "", "Group number."),
    ("NumberOfEmployees", "INTEGER", True, "", "Head count."),
    ("ActivityStatus", V(10), False, "", "ACTIVE, INACTIVE, PROSPECT."),
    ("AccountEstablishedDate", "DATE", True, "", "Date the group was established."),
    ("PlanYearStartDate", "DATE", True, "", "Plan year start."),
    ("DataConfidenceLevel", V(6), True, "", "HIGH / MEDIUM / LOW - set by the ETL survivorship tree."),
    ("AnnualizedPremium", MONEY, True, "D", "Aggregated: sum of annualized premium of in-force contracts for the account."),
    ("TotalPolicyCount", "INTEGER", True, "D", "Aggregated: number of in-force contracts."),
], "Account-h")
ent("AccountRelation", "ACC", "Associative", "Recursive Account n..n Account relationship (member-of a GroupMaster master, Flex master, fellow participant).", [
    ("AccountID", "INTEGER", False, "PFK", "Member / child account."),
    ("RelatedAccountID", "INTEGER", False, "PFK", "Master / related account."),
    ("RelationshipType", V(12), False, "PK", "GM_MASTER, FLEX_MASTER, PARTICIPANT."),
    ("StartDate", "DATE", False, "PK", "Relationship start (RelationTypeDate)."),
    ("EndDate", "DATE", True, "", "Relationship end."),
], "AccountRelation")
ent("AccountAlias", "ACC", "Weak", "Original legacy account record, in its original state, kept after consolidation for manual review in the APB system.", [
    ("AliasSource", V(8), False, "PK", "GM_COL, GM_NY, FLEX."),
    ("AliasID", V(12), False, "PK", "Record key in the source system."),
    ("AccountID", "INTEGER", False, "FK", "Consolidated account."),
    ("AliasName", V(60), False, "", "Name as in source."),
    ("AliasAddress1", V(60), True, "", "Address as in source."),
    ("AliasCity", V(40), True, "", "City as in source."),
    ("AliasState", "CHAR(2)", True, "", "State as in source."),
    ("AliasZip", V(10), True, "", "ZIP as in source."),
    ("MatchRule", V(12), False, "", "Survival-tree rule applied: TAXID, NAME_ADDR, DUPLICATE."),
    ("ReviewStatus", V(10), False, "", "PENDING, CONFIRMED, REJECTED (APB review)."),
], "AccountLegacyAlias")
ent("BillingAccount", "ACC", "Strong", "A bill-to name and address (PO box, payroll office or third-party administrator) that receives invoices.", [
    ("BillingAccountID", "INTEGER", False, "PK", "Surrogate key (A1)."),
    ("BAcctName", V(60), False, "AK", "Bill-to name."),
    ("BillingAddress1", V(60), False, "AK", "Bill-to address / PO box."),
    ("BillingCity", V(40), False, "", "City."),
    ("BillingState", "CHAR(2)", False, "", "State."),
    ("BillingZip", V(10), False, "AK", "ZIP."),
    ("BillingFrequency", V(10), False, "", "MONTHLY, SEMIMONTHLY, WEEKLY."),
    ("OnlineBillingFlag", "BOOLEAN", False, "", "Invoices delivered online."),
], "BillingAccount-h")
ent("Account_BillingAccount", "ACC", "Associative", "Resolves Account n..n BillingAccount: which address is billed for which line of business and employee class.", [
    ("AccountID", "INTEGER", False, "PFK", "Account."),
    ("BillingAccountID", "INTEGER", False, "PFK", "Bill-to."),
    ("LineOfBusiness", V(4), False, "PK", "FSA, LIFE, AH (amendment A3)."),
    ("EmployeeClass", V(8), False, "PK", "ALL, SALARIED, HOURLY (amendment A3)."),
    ("StartDate", "DATE", False, "", "Effective from."),
    ("EndDate", "DATE", True, "", "Effective to."),
], "Account_BillingAccount")
ent("AccountAdmin", "ACC", "Strong", "A benefits administrator (employee of a group or third party) who services one or more accounts.", [
    ("AdminID", "INTEGER", False, "PK", "Surrogate key (A1)."),
    ("AdminLastName", V(40), False, "", "Last name."),
    ("AdminFirstName", V(40), False, "", "First name."),
    ("Phone", V(20), True, "", "Phone."),
    ("EMailAddress", V(80), True, "", "E-mail."),
    ("Specialty", V(10), True, "", "FSA, LIFE, AH, GENERAL."),
], "AcctAdmin")
ent("Acct_AcctAdmin", "ACC", "Associative", "Resolves Account n..n AccountAdmin with the administrator's role on that account.", [
    ("AccountID", "INTEGER", False, "PFK", "Account."),
    ("AdminID", "INTEGER", False, "PFK", "Administrator."),
    ("AdminRole", V(6), False, "PK", "FSA, LIFE, AH, ALL."),
    ("StartDate", "DATE", False, "", "Start."),
    ("EndDate", "DATE", True, "", "End."),
], "Acct_AcctAdmin / AdminRole")
ent("Account_Member", "ACC", "Associative", "Resolves Customer n..n Account: employment of a customer at a group, with history (13-month retention after EndDate).", [
    ("AccountID", "INTEGER", False, "PFK", "Employer account."),
    ("CustomerID", "INTEGER", False, "PFK", "Employee (customer)."),
    ("StartDate", "DATE", False, "PK", "Employment start."),
    ("EndDate", "DATE", True, "", "Employment end."),
    ("EmploymentType", V(10), False, "", "PRIMARY or SECONDARY (moonlighting)."),
    ("EmployeeClass", V(8), False, "", "SALARIED or HOURLY."),
], "Account_Member")

# ======================= CUSTOMER (red) =======================
ent("Customer", "CUS", "Strong", "Any party that owns, pays for, is covered by or benefits from a contract: a person, a trust or an organization.", [
    ("CustomerID", "INTEGER", False, "PK", "Surrogate key (A1); replaces Last/First/MI/Suffix/DOB."),
    ("PartyType", V(6), False, "", "PERSON, TRUST, ORG (amendment A2)."),
    ("CustLastName", V(40), True, "", "Persons."),
    ("CustFirstName", V(40), True, "", "Persons."),
    ("CustMiddleInitial", "CHAR(1)", True, "", "Persons."),
    ("CustSuffix", V(4), True, "", "Jr., Sr., III."),
    ("CustDOB", "DATE", True, "", "Persons; NULL for trusts/organizations."),
    ("PartyName", V(80), True, "", "Trusts / organizations."),
    ("Gender", "CHAR(1)", True, "", "Persons."),
    ("SSN_TIN_Token", V(40), True, "AK", "Tokenized SSN or TIN (never stored in clear)."),
    ("SSNType", V(3), True, "", "SSN or TIN."),
    ("CusteMailAddress", V(80), True, "", "E-mail."),
    ("PreferredLanguage", V(10), True, "", "EN, ES ..."),
    ("CustomerLegacyID", V(20), True, "", "Key in the legacy system."),
], "Customer")
ent("CustomerRelation", "CUS", "Associative", "Recursive Customer n..n Customer relationship.", [
    ("CustomerID", "INTEGER", False, "PFK", "From party."),
    ("RelatedCustomerID", "INTEGER", False, "PFK", "To party."),
    ("RelationToCustomer", V(10), False, "PK", "SPOUSE, PARENT_OF, GRANTOR_OF (trust)."),
    ("StartDate", "DATE", False, "", "Start."),
    ("EndDate", "DATE", True, "", "End."),
], "CustomerRelation")
ent("CommissionBeneficiary", "CUS", "Associative", "NEW (amendment A4). Resolves Customer n..n Associate: customers who inherit an associate's commissions.", [
    ("AssociateID", "INTEGER", False, "PFK", "Associate whose commissions are bequeathed."),
    ("CustomerID", "INTEGER", False, "PFK", "Heir (a customer)."),
    ("StartDate", "DATE", False, "PK", "Effective date (date of death / probate)."),
    ("SharePct", PCT, False, "", "Share of commissions; per associate and date totals 100."),
    ("Reason", V(10), False, "", "BEQUEST, ASSIGNMENT."),
], "(none - added)")

# ======================= ASSOCIATE (yellow) =======================
ent("Associate", "ASC", "Strong", "A sales associate (agent), coordinator or broker who sells and services business.", [
    ("AssociateID", "INTEGER", False, "PK", "Surrogate key (A1); replaces Last/First/MI/Suffix/DOB."),
    ("AssocLastName", V(40), False, "", "Last name."),
    ("AssocFirstName", V(40), False, "", "First name."),
    ("AssocDOB", "DATE", True, "", "Date of birth."),
    ("NationalInsuranceID", V(12), True, "AK", "National Producer Number."),
    ("AssocStatus", V(10), False, "", "ACTIVE, TERMINATED, DECEASED."),
    ("StatusDate", "DATE", True, "", "Date of last status change."),
    ("TenureDate", "DATE", True, "", "Start of tenure."),
], "Associate-h")
ent("AssocRelation", "ASC", "Associative", "Recursive Associate n..n Associate (broker, recruiter).", [
    ("AssociateID", "INTEGER", False, "PFK", "Associate."),
    ("RelatedAssociateID", "INTEGER", False, "PFK", "Related associate."),
    ("RelationType", V(12), False, "PK", "RECRUITED_BY, BROKER_FOR."),
    ("RelationTypeDate", "DATE", False, "", "Start."),
    ("RelationTypeStopDate", "DATE", True, "", "End."),
], "AssocRelation")
ent("WritingNumber", "ASC", "Strong", "Authority to write business for a company, granted through an insurance license from a US state DOI.", [
    ("CompanyCode", "CHAR(3)", False, "PFK", "Company."),
    ("WritingNumber", V(10), False, "PK", "Writing number."),
    ("AssociateID", "INTEGER", False, "FK", "Associate who holds it."),
    ("LicenseState", "CHAR(2)", False, "", "State that issued the license."),
    ("LicenseNumber", V(20), False, "", "State license number."),
    ("IssueDate", "DATE", False, "", "Issued."),
    ("ExpirationDate", "DATE", True, "", "Expires."),
], "WritingNumber / License")
ent("ManagerContract", "ASC", "Weak", "A SitCode: a contract under a writing number that places the associate in an upline chain. SitCode 0 is the formal reporting chain; other SitCodes are side deals.", [
    ("CompanyCode", "CHAR(3)", False, "PFK", "Company."),
    ("WritingNumber", V(10), False, "PFK", "Writing number."),
    ("SitCode", V(2), False, "PK", "0 = formal chain; A, B ... = side deals."),
    ("Level", V(3), False, "", "AS (associate), DSC, RSC, SSC, TD."),
    ("ParentCompanyCode", "CHAR(3)", True, "FK", "Upline SitCode (recursive)."),
    ("ParentWritingNumber", V(10), True, "FK", "Upline SitCode (recursive)."),
    ("ParentSitCode", V(2), True, "FK", "Upline SitCode (recursive)."),
    ("HierUnitID", "INTEGER", False, "FK", "Geographic unit the contract belongs to."),
    ("IssueDate", "DATE", False, "", "Issued."),
    ("CommissionCode", V(6), True, "", "Commission schedule."),
], "ManagerContract")
ent("SalesHierarchy", "ASC", "Strong", "Geographic sales hierarchy Territory > State Operation > Division > Region > District, as one recursive entity (amendment A7).", [
    ("HierUnitID", "INTEGER", False, "PK", "Surrogate key."),
    ("UnitLevel", V(10), False, "", "TERRITORY, STATEOP, DIVISION, REGION, DISTRICT."),
    ("UnitName", V(40), False, "", "e.g. Southeast, Georgia, North GA, Atlanta Metro."),
    ("ParentUnitID", "INTEGER", True, "FK", "Parent unit (NULL for territories)."),
    ("StateCode", "CHAR(2)", True, "", "State (state operations and below)."),
    ("CoordinatorID", "INTEGER", True, "FK", "Associate who coordinates the unit (DSC, RSC, SSC, TD)."),
    ("StartDate", "DATE", False, "", "Effective from."),
    ("EndDate", "DATE", True, "", "Effective to."),
], "Territory / StateOperation / StateOperationDivision / Region / District")
ent("Account_Associate", "ASC", "Associative", "Resolves Account n..n ManagerContract: which associate (via which SitCode) services an account, in which role.", [
    ("AccountID", "INTEGER", False, "PFK", "Account."),
    ("CompanyCode", "CHAR(3)", False, "PFK", "SitCode company."),
    ("WritingNumber", V(10), False, "PFK", "SitCode writing number."),
    ("SitCode", V(2), False, "PFK", "SitCode."),
    ("AssociateRole", V(10), False, "PK", "ORIG_SERV, SERVICING, ASSISTING, BROKER."),
    ("StartDate", "DATE", False, "", "Start."),
    ("EndDate", "DATE", True, "", "End."),
    ("LastServiceDate", "DATE", True, "", "Last service call."),
], "Account_Associate / AssociateRole")
ent("ProductionCredit", "ASC", "Associative", "Production credit for contests: premium credited to the writing associate's geographical hierarchy unit.", [
    ("ContractNumber", V(12), False, "PFK", "Premium's contract."),
    ("BenefitSeq", "INTEGER", False, "PFK", "Premium's benefit."),
    ("PremiumCode", V(4), False, "PFK", "Premium."),
    ("AssociateID", "INTEGER", False, "PFK", "Associate credited."),
    ("HierUnitID", "INTEGER", False, "FK", "District (home geography) credited at time of sale."),
    ("ProductionCreditSplitPercentage", PCT, False, "", "Split; per premium totals 100."),
], "CoordPosition_ProductionAsset")

# ======================= RATEBOOK (purple) =======================
ent("ProductPlan", "RTB", "Strong", "Ratebook entry: a plan (base policy or rider) within a series and line of business.", [
    ("LineOfBusiness", V(4), False, "PK", "LIFE, AH, FSA."),
    ("SeriesName", V(20), False, "PK", "Product series."),
    ("PlanName", V(30), False, "PK", "Plan or rider name."),
    ("PlanKind", V(5), False, "", "BASE or RIDER."),
    ("Description", V(80), True, "", "Description."),
    ("RatebookLocationCode", V(6), True, "", "Rate table."),
], "ProductPlan-h / ProductRider-h / Product-h")

# ======================= CONTRACT (orange) =======================
ent("Contract", "CON", "Strong", "An insurance policy or Flex agreement.", [
    ("ContractNumber", V(12), False, "PK", "Policy number."),
    ("LineOfBusiness", V(4), False, "FK", "Base plan."),
    ("SeriesName", V(20), False, "FK", "Base plan."),
    ("PlanName", V(30), False, "FK", "Base plan."),
    ("AccountID", "INTEGER", True, "FK", "Payroll account (NULL for direct-billed policies)."),
    ("AppSignDate", "DATE", False, "", "Application signed."),
    ("IssueDate", "DATE", False, "", "Issued."),
    ("ActivityStatus", V(10), False, "", "INFORCE, LAPSED, TERMINATED."),
    ("BillingMethod", V(10), False, "", "PAYROLL, DIRECT, BANKDRAFT."),
    ("PaymentToken", V(40), True, "", "Gateway token for card/bank draft (A6: replaces CreditCardNo, BankingAccountNumber)."),
    ("AnnualizedPremium", MONEY, True, "D", "Derived: sum of active ContractPremium."),
], "Contract-h / FLEXAgreement")
ent("ContractBenefit", "CON", "Weak", "A benefit on a contract (the base plan or a rider), each added at a point in time by the associate who sold it.", [
    ("ContractNumber", V(12), False, "PFK", "Contract."),
    ("BenefitSeq", "INTEGER", False, "PK", "Sequence within contract (A5)."),
    ("LineOfBusiness", V(4), False, "FK", "Plan or rider."),
    ("SeriesName", V(20), False, "FK", "Plan or rider."),
    ("PlanName", V(30), False, "FK", "Plan or rider."),
    ("WritingCompanyCode", "CHAR(3)", False, "FK", "SitCode that sold the benefit (A5)."),
    ("WritingNumber", V(10), False, "FK", "SitCode that sold the benefit (A5)."),
    ("WritingSitCode", V(2), False, "FK", "SitCode that sold the benefit (A5)."),
    ("AddedDate", "DATE", False, "", "Date the benefit was added."),
    ("BenefitStatus", V(10), False, "", "ACTIVE, TERMINATED."),
], "ContractBenefit / AHBenefit / LifeBenefit")
ent("ContractPremium", "CON", "Weak", "A premium charged for a benefit; one benefit can carry several premiums.", [
    ("ContractNumber", V(12), False, "PFK", "Contract."),
    ("BenefitSeq", "INTEGER", False, "PFK", "Benefit."),
    ("PremiumCode", V(4), False, "PK", "Premium code."),
    ("ModalPremium", MONEY, False, "", "Premium per billing mode."),
    ("BillingMode", V(8), False, "", "MONTHLY, WEEKLY."),
    ("StartDate", "DATE", False, "", "Effective."),
    ("EndDate", "DATE", True, "", "End."),
], "ContractPremium / AHPremium / LifePremium")
ent("ContractingPartyInRole", "CON", "Associative", "Resolves Customer n..n Contract with the party's role on the contract.", [
    ("ContractNumber", V(12), False, "PFK", "Contract."),
    ("CustomerID", "INTEGER", False, "PFK", "Party."),
    ("ContractingRole", V(8), False, "PK", "OWNER, PAYER, INSURED."),
    ("StartDate", "DATE", False, "", "Start."),
    ("EndDate", "DATE", True, "", "End."),
], "ContractingPartyInRole / ContractingPartyRole")
ent("BenefitForBenefitingParty", "CON", "Associative", "Resolves Customer n..n ContractBenefit: who is covered by (or is beneficiary of) each benefit.", [
    ("ContractNumber", V(12), False, "PFK", "Contract."),
    ("BenefitSeq", "INTEGER", False, "PFK", "Benefit."),
    ("CustomerID", "INTEGER", False, "PFK", "Party."),
    ("PartyRole", V(11), False, "PK", "COVERED or BENEFICIARY."),
    ("StartDate", "DATE", False, "", "Start."),
], "BenefitForBenefitingParty")
ent("Premium_MgmtContract", "CON", "Associative", "Commission accounting: links each premium to the writing SitCode. Upline overrides follow the SitCode chain.", [
    ("ContractNumber", V(12), False, "PFK", "Premium's contract."),
    ("BenefitSeq", "INTEGER", False, "PFK", "Premium's benefit."),
    ("PremiumCode", V(4), False, "PFK", "Premium."),
    ("CompanyCode", "CHAR(3)", False, "PFK", "Writing SitCode."),
    ("WritingNumber", V(10), False, "PFK", "Writing SitCode."),
    ("SitCode", V(2), False, "PFK", "Writing SitCode."),
    ("CommissionRate", PCT, False, "", "Rate for the writing associate."),
    ("CommissionSplitPct", PCT, False, "", "Split when premiums are shared; per premium totals 100."),
    ("CommissionAmount", MONEY, True, "D", "Derived: ModalPremium x rate x split."),
], "Premium_MgmtContract")

# ======================= RELATIONSHIPS =======================
I, N = True, False
MC = ["CompanyCode", "WritingNumber", "SitCode"]
CB = ["ContractNumber", "BenefitSeq"]
PP = ["LineOfBusiness", "SeriesName", "PlanName"]
rel("Account", ["CompanyCode"], "Company", ["CompanyCode"], N, "1 : 0..n", "groups")
rel("AccountRelation", ["AccountID"], "Account", ["AccountID"], I, "1 : 0..n", "is member")
rel("AccountRelation", ["RelatedAccountID"], "Account", ["AccountID"], I, "1 : 0..n", "is master")
rel("AccountAlias", ["AccountID"], "Account", ["AccountID"], N, "1 : 0..n", "consolidates")
rel("Account_BillingAccount", ["AccountID"], "Account", ["AccountID"], I, "1 : 1..n", "billed via")
rel("Account_BillingAccount", ["BillingAccountID"], "BillingAccount", ["BillingAccountID"], I, "1 : 1..n", "bills")
rel("Acct_AcctAdmin", ["AccountID"], "Account", ["AccountID"], I, "1 : 0..n", "administered by")
rel("Acct_AcctAdmin", ["AdminID"], "AccountAdmin", ["AdminID"], I, "1 : 1..n", "administers")
rel("Account_Member", ["AccountID"], "Account", ["AccountID"], I, "1 : 0..n", "employs")
rel("Account_Member", ["CustomerID"], "Customer", ["CustomerID"], I, "1 : 0..n", "works at")
rel("CustomerRelation", ["CustomerID"], "Customer", ["CustomerID"], I, "1 : 0..n", "relates")
rel("CustomerRelation", ["RelatedCustomerID"], "Customer", ["CustomerID"], I, "1 : 0..n", "related")
rel("CommissionBeneficiary", ["AssociateID"], "Associate", ["AssociateID"], I, "1 : 0..n", "bequeaths")
rel("CommissionBeneficiary", ["CustomerID"], "Customer", ["CustomerID"], I, "1 : 0..n", "inherits")
rel("AssocRelation", ["AssociateID"], "Associate", ["AssociateID"], I, "1 : 0..n", "relates")
rel("AssocRelation", ["RelatedAssociateID"], "Associate", ["AssociateID"], I, "1 : 0..n", "related")
rel("WritingNumber", ["CompanyCode"], "Company", ["CompanyCode"], I, "1 : 0..n", "authorizes")
rel("WritingNumber", ["AssociateID"], "Associate", ["AssociateID"], N, "1 : 1..n", "holds")
rel("ManagerContract", ["CompanyCode", "WritingNumber"], "WritingNumber", ["CompanyCode", "WritingNumber"], I, "1 : 1..n", "has SitCode")
rel("ManagerContract", ["ParentCompanyCode", "ParentWritingNumber", "ParentSitCode"], "ManagerContract", MC, N, "0..1 : 0..n", "upline of")
rel("ManagerContract", ["HierUnitID"], "SalesHierarchy", ["HierUnitID"], N, "1 : 0..n", "places")
rel("SalesHierarchy", ["ParentUnitID"], "SalesHierarchy", ["HierUnitID"], N, "0..1 : 0..n", "contains")
rel("SalesHierarchy", ["CoordinatorID"], "Associate", ["AssociateID"], N, "0..1 : 0..n", "coordinates")
rel("Account_Associate", ["AccountID"], "Account", ["AccountID"], I, "1 : 0..n", "serviced by")
rel("Account_Associate", MC, "ManagerContract", MC, I, "1 : 0..n", "services")
rel("ProductionCredit", ["ContractNumber", "BenefitSeq", "PremiumCode"], "ContractPremium", ["ContractNumber", "BenefitSeq", "PremiumCode"], I, "1 : 1..n", "scored as")
rel("ProductionCredit", ["AssociateID"], "Associate", ["AssociateID"], I, "1 : 0..n", "earns credit")
rel("ProductionCredit", ["HierUnitID"], "SalesHierarchy", ["HierUnitID"], N, "1 : 0..n", "credited to")
rel("Contract", PP, "ProductPlan", PP, N, "1 : 0..n", "issued as")
rel("Contract", ["AccountID"], "Account", ["AccountID"], N, "0..1 : 0..n", "payroll for")
rel("ContractBenefit", ["ContractNumber"], "Contract", ["ContractNumber"], I, "1 : 1..n", "provides")
rel("ContractBenefit", PP, "ProductPlan", PP, N, "1 : 0..n", "rated by")
rel("ContractBenefit", ["WritingCompanyCode", "WritingNumber", "WritingSitCode"], "ManagerContract", MC, N, "1 : 0..n", "sold")
rel("ContractPremium", CB, "ContractBenefit", CB, I, "1 : 1..n", "priced by")
rel("ContractingPartyInRole", ["ContractNumber"], "Contract", ["ContractNumber"], I, "1 : 1..n", "involves")
rel("ContractingPartyInRole", ["CustomerID"], "Customer", ["CustomerID"], I, "1 : 0..n", "party to")
rel("BenefitForBenefitingParty", CB, "ContractBenefit", CB, I, "1 : 1..n", "covers")
rel("BenefitForBenefitingParty", ["CustomerID"], "Customer", ["CustomerID"], I, "1 : 0..n", "covered by")
rel("Premium_MgmtContract", ["ContractNumber", "BenefitSeq", "PremiumCode"], "ContractPremium", ["ContractNumber", "BenefitSeq", "PremiumCode"], I, "1 : 1..n", "commissioned as")
rel("Premium_MgmtContract", MC, "ManagerContract", MC, I, "1 : 0..n", "earns")

CHECKS = {
    "Customer": ["CHECK (PartyType IN ('PERSON','TRUST','ORG'))",
                 "CHECK ((PartyType='PERSON' AND CustLastName IS NOT NULL AND CustDOB IS NOT NULL) OR (PartyType<>'PERSON' AND PartyName IS NOT NULL))"],
    "BillingAccount": ["CONSTRAINT ak_BillingAccount_logical UNIQUE (BAcctName, BillingAddress1, BillingZip)"],
    "Account": ["CONSTRAINT ak_Account_logical UNIQUE (CompanyCode, AccountName, LocationAddress1, LocationCity, LocationState, LocationZip)"],
    "ContractingPartyInRole": ["CHECK (ContractingRole IN ('OWNER','PAYER','INSURED'))"],
    "BenefitForBenefitingParty": ["CHECK (PartyRole IN ('COVERED','BENEFICIARY'))"],
    "Account_BillingAccount": ["CHECK (LineOfBusiness IN ('FSA','LIFE','AH'))", "CHECK (EmployeeClass IN ('ALL','SALARIED','HOURLY'))"],
    "ManagerContract": ["CHECK (Level IN ('AS','DSC','RSC','SSC','TD'))"],
    "SalesHierarchy": ["CHECK (UnitLevel IN ('TERRITORY','STATEOP','DIVISION','REGION','DISTRICT'))"],
    "CommissionBeneficiary": ["CHECK (SharePct > 0 AND SharePct <= 100)"],
    "Account_Member": ["CHECK (EndDate IS NULL OR EndDate >= StartDate)"],
}

# AK columns are composite (one logical key) for these entities
COMPOSITE_AK = {"Account", "BillingAccount"}

def pk(name):
    return [a[0] for a in E[name]["attrs"] if a[3] in ("PK", "PFK")]

def validate():
    for r in REL:
        cn = [a[0] for a in E[r["child"]]["attrs"]]
        assert all(c in cn for c in r["ccols"]), r
        assert r["pcols"] == pk(r["parent"]), (r, pk(r["parent"]))
        if r["ident"]:
            assert all(c in pk(r["child"]) for c in r["ccols"]), ("ident not in pk", r)
validate()
