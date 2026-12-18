-- Project Part III - Physical database design (final normalized schema + physical access paths)
-- Target: SQLite 3 (verification harness; physical-only objects omitted)
-- 56 tables (7 new in Part III), 94 relationships, 14 views, 7 triggers.
-- Generated from model3.py and physical3.py.

PRAGMA foreign_keys = ON;

-- [Group Master / Flex Accounts] Strong entity - Part I table
CREATE TABLE Company (
    CompanyCode                      CHAR(3)        NOT NULL,  -- COL = Columbus company, NYC = New York company.
    CompanyName                      VARCHAR(60)    NOT NULL,  -- Legal name.
    LegacyCompanyNo                  VARCHAR(10)   ,  -- Company number in legacy systems.
    CONSTRAINT pk_Company PRIMARY KEY (CompanyCode)
);

-- [Group Master / Flex Accounts] Strong entity - Part I table
CREATE TABLE Account (
    AccountID                        INTEGER        NOT NULL,  -- Surrogate key (amendment A1); the blueprint's logical key is kept as the alter
    CompanyCode                      CHAR(3)        NOT NULL,  -- Company the group belongs to - part of the logical key.
    AccountName                      VARCHAR(60)    NOT NULL,  -- Account name (part of the logical key).
    AccountName2                     VARCHAR(60)   ,  -- Second name line.
    LocationAddress1                 VARCHAR(60)    NOT NULL,  -- Location street (part of the logical key).
    LocationAddress2                 VARCHAR(60)   ,  -- Suite / unit.
    LocationCity                     VARCHAR(40)    NOT NULL,  -- City (part of the logical key).
    LocationState                    CHAR(2)        NOT NULL,  -- State (part of the logical key).
    LocationZip                      VARCHAR(10)    NOT NULL,  -- ZIP (part of the logical key).
    TaxIDNumber                      VARCHAR(12)   ,  -- Employer FEIN.
    GroupNumber                      VARCHAR(12)   ,  -- Group number.
    NumberOfEmployees                INTEGER       ,  -- Head count.
    ActivityStatus                   VARCHAR(10)    NOT NULL,  -- ACTIVE, INACTIVE, PROSPECT.
    AccountEstablishedDate           DATE          ,  -- Date the group was established.
    PlanYearStartDate                DATE          ,  -- Plan year start.
    DataConfidenceLevel              VARCHAR(6)    ,  -- HIGH / MEDIUM / LOW - set by the ETL survivorship tree.
    LocationZip5                     CHAR(5) GENERATED ALWAYS AS (substr(LocationZip, 1, 5)) VIRTUAL,  -- Generated column (physical design P5)
    CONSTRAINT pk_Account PRIMARY KEY (AccountID),
    CONSTRAINT ak_Account_logical UNIQUE (CompanyCode, AccountName, LocationAddress1, LocationCity, LocationState, LocationZip),
    CONSTRAINT fk_Account_0 FOREIGN KEY (CompanyCode) REFERENCES Company (CompanyCode)
);

-- [Group Master / Flex Accounts] Associative entity - Part I table
CREATE TABLE AccountRelation (
    AccountID                        INTEGER        NOT NULL,  -- Member / child account.
    RelatedAccountID                 INTEGER        NOT NULL,  -- Master / related account.
    RelationshipType                 VARCHAR(12)    NOT NULL,  -- GM_MASTER, FLEX_MASTER, PARTICIPANT.
    StartDate                        DATE           NOT NULL,  -- Relationship start (RelationTypeDate).
    EndDate                          DATE          ,  -- Relationship end.
    CONSTRAINT pk_AccountRelation PRIMARY KEY (AccountID, RelatedAccountID, RelationshipType, StartDate),
    CONSTRAINT fk_AccountRelation_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID),
    CONSTRAINT fk_AccountRelation_1 FOREIGN KEY (RelatedAccountID) REFERENCES Account (AccountID)
);

-- [Group Master / Flex Accounts] Weak entity - Part I table
CREATE TABLE AccountAlias (
    AliasSource                      VARCHAR(8)     NOT NULL,  -- GM_COL, GM_NY, FLEX.
    AliasID                          VARCHAR(12)    NOT NULL,  -- Record key in the source system.
    AccountID                        INTEGER        NOT NULL,  -- Consolidated account.
    AliasName                        VARCHAR(60)    NOT NULL,  -- Name as in source.
    AliasAddress1                    VARCHAR(60)   ,  -- Address as in source.
    AliasCity                        VARCHAR(40)   ,  -- City as in source.
    AliasState                       CHAR(2)       ,  -- State as in source.
    AliasZip                         VARCHAR(10)   ,  -- ZIP as in source.
    MatchRule                        VARCHAR(12)    NOT NULL,  -- Survival-tree rule applied: TAXID, NAME_ADDR, DUPLICATE.
    ReviewStatus                     VARCHAR(10)    NOT NULL,  -- PENDING, CONFIRMED, REJECTED (APB review).
    CONSTRAINT pk_AccountAlias PRIMARY KEY (AliasSource, AliasID),
    CONSTRAINT fk_AccountAlias_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID)
);

-- [Group Master / Flex Accounts] Strong entity - Part I table
CREATE TABLE BillingAccount (
    BillingAccountID                 INTEGER        NOT NULL,  -- Surrogate key (A1).
    BAcctName                        VARCHAR(60)    NOT NULL,  -- Bill-to name.
    BillingAddress1                  VARCHAR(60)    NOT NULL,  -- Bill-to address / PO box.
    BillingCity                      VARCHAR(40)    NOT NULL,  -- City.
    BillingState                     CHAR(2)        NOT NULL,  -- State.
    BillingZip                       VARCHAR(10)    NOT NULL,  -- ZIP.
    BillingFrequency                 VARCHAR(10)    NOT NULL,  -- MONTHLY, SEMIMONTHLY, WEEKLY.
    OnlineBillingFlag                INTEGER        NOT NULL,  -- Invoices delivered online.
    CONSTRAINT pk_BillingAccount PRIMARY KEY (BillingAccountID),
    CONSTRAINT ak_BillingAccount_logical UNIQUE (BAcctName, BillingAddress1, BillingZip)
);

-- [Group Master / Flex Accounts] Associative entity - Part I table
CREATE TABLE Account_BillingAccount (
    AccountID                        INTEGER        NOT NULL,  -- Account.
    BillingAccountID                 INTEGER        NOT NULL,  -- Bill-to.
    LineOfBusiness                   VARCHAR(4)     NOT NULL,  -- FSA, LIFE, AH (amendment A3).
    EmployeeClass                    VARCHAR(8)     NOT NULL,  -- ALL, SALARIED, HOURLY (amendment A3).
    StartDate                        DATE           NOT NULL,  -- Effective from.
    EndDate                          DATE          ,  -- Effective to.
    CONSTRAINT pk_Account_BillingAccount PRIMARY KEY (AccountID, BillingAccountID, LineOfBusiness, EmployeeClass),
    CHECK (LineOfBusiness IN ('FSA','LIFE','AH')),
    CHECK (EmployeeClass IN ('ALL','SALARIED','HOURLY')),
    CONSTRAINT ak_AcctBill_route UNIQUE (AccountID, LineOfBusiness, EmployeeClass, StartDate),
    CHECK (EndDate IS NULL OR EndDate > StartDate),
    CONSTRAINT fk_Account_BillingAccount_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID),
    CONSTRAINT fk_Account_BillingAccount_1 FOREIGN KEY (BillingAccountID) REFERENCES BillingAccount (BillingAccountID)
);

-- [Group Master / Flex Accounts] Strong entity - Part I table
CREATE TABLE AccountAdmin (
    AdminID                          INTEGER        NOT NULL,  -- Surrogate key (A1).
    AdminLastName                    VARCHAR(40)    NOT NULL,  -- Last name.
    AdminFirstName                   VARCHAR(40)    NOT NULL,  -- First name.
    Phone                            VARCHAR(20)   ,  -- Phone.
    EMailAddress                     VARCHAR(80)   ,  -- E-mail.
    Specialty                        VARCHAR(10)   ,  -- FSA, LIFE, AH, GENERAL.
    CONSTRAINT pk_AccountAdmin PRIMARY KEY (AdminID)
);

-- [Group Master / Flex Accounts] Associative entity - Part I table
CREATE TABLE Acct_AcctAdmin (
    AccountID                        INTEGER        NOT NULL,  -- Account.
    AdminID                          INTEGER        NOT NULL,  -- Administrator.
    AdminRole                        VARCHAR(6)     NOT NULL,  -- FSA, LIFE, AH, ALL.
    StartDate                        DATE           NOT NULL,  -- Start.
    EndDate                          DATE          ,  -- End.
    CONSTRAINT pk_Acct_AcctAdmin PRIMARY KEY (AccountID, AdminID, AdminRole),
    CONSTRAINT fk_Acct_AcctAdmin_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID),
    CONSTRAINT fk_Acct_AcctAdmin_1 FOREIGN KEY (AdminID) REFERENCES AccountAdmin (AdminID)
);

-- [Group Master / Flex Accounts] Associative entity - Part I table
CREATE TABLE Account_Member (
    AccountID                        INTEGER        NOT NULL,  -- Employer account.
    CustomerID                       INTEGER        NOT NULL,  -- Employee (customer).
    StartDate                        DATE           NOT NULL,  -- Employment start.
    EndDate                          DATE          ,  -- Employment end.
    EmploymentType                   VARCHAR(10)    NOT NULL,  -- PRIMARY or SECONDARY (moonlighting).
    EmployeeClass                    VARCHAR(8)     NOT NULL,  -- SALARIED or HOURLY.
    CONSTRAINT pk_Account_Member PRIMARY KEY (AccountID, CustomerID, StartDate),
    CHECK (EndDate IS NULL OR EndDate >= StartDate),
    CONSTRAINT fk_Account_Member_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID),
    CONSTRAINT fk_Account_Member_1 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID)
);

-- [Customer Information] Strong entity - Part I table
CREATE TABLE Customer (
    CustomerID                       INTEGER        NOT NULL,  -- Surrogate key (A1); replaces Last/First/MI/Suffix/DOB.
    PartyType                        VARCHAR(6)     NOT NULL,  -- PERSON, TRUST, ORG (amendment A2).
    CustLastName                     VARCHAR(40)   ,  -- Persons.
    CustFirstName                    VARCHAR(40)   ,  -- Persons.
    CustMiddleInitial                CHAR(1)       ,  -- Persons.
    CustSuffix                       VARCHAR(4)    ,  -- Jr., Sr., III.
    CustDOB                          DATE          ,  -- Persons; NULL for trusts/organizations.
    PartyName                        VARCHAR(80)   ,  -- Trusts / organizations.
    Gender                           CHAR(1)       ,  -- Persons.
    SSN_TIN_Token                    VARCHAR(40)   ,  -- Tokenized SSN or TIN (never stored in clear).
    SSNType                          VARCHAR(3)    ,  -- SSN or TIN.
    CusteMailAddress                 VARCHAR(80)   ,  -- E-mail.
    PreferredLanguage                VARCHAR(10)   ,  -- EN, ES ...
    CustomerLegacyID                 VARCHAR(20)   ,  -- Key in the legacy system.
    ResidenceZip                     CHAR(5)       ,  -- Residence ZIP (5-digit); county is derived through ZipCounty, not stored.
    CONSTRAINT pk_Customer PRIMARY KEY (CustomerID),
    CONSTRAINT ak_Customer_SSN_TIN_Token UNIQUE (SSN_TIN_Token),
    CHECK (PartyType IN ('PERSON','TRUST','ORG')),
    CHECK ((PartyType='PERSON' AND CustLastName IS NOT NULL AND CustDOB IS NOT NULL) OR (PartyType<>'PERSON' AND PartyName IS NOT NULL)),
    CHECK (SSNType IS NULL OR SSNType IN ('SSN','TIN')),
    CONSTRAINT fk_Customer_0 FOREIGN KEY (ResidenceZip) REFERENCES GeoZip (Zip)
);

-- [Customer Information] Associative entity - Part I table
CREATE TABLE CustomerRelation (
    CustomerID                       INTEGER        NOT NULL,  -- From party.
    RelatedCustomerID                INTEGER        NOT NULL,  -- To party.
    RelationToCustomer               VARCHAR(10)    NOT NULL,  -- SPOUSE, PARENT_OF, GRANTOR_OF (trust).
    StartDate                        DATE           NOT NULL,  -- Start.
    EndDate                          DATE          ,  -- End.
    CONSTRAINT pk_CustomerRelation PRIMARY KEY (CustomerID, RelatedCustomerID, RelationToCustomer),
    CONSTRAINT fk_CustomerRelation_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID),
    CONSTRAINT fk_CustomerRelation_1 FOREIGN KEY (RelatedCustomerID) REFERENCES Customer (CustomerID)
);

-- [Customer Information] Associative entity - Part I table
CREATE TABLE CommissionBeneficiary (
    AssociateID                      INTEGER        NOT NULL,  -- Associate whose commissions are bequeathed.
    CustomerID                       INTEGER        NOT NULL,  -- Heir (a customer).
    StartDate                        DATE           NOT NULL,  -- Effective date (date of death / probate).
    SharePct                         DECIMAL(5,2)   NOT NULL,  -- Share of commissions; per associate and date totals 100.
    CONSTRAINT pk_CommissionBeneficiary PRIMARY KEY (AssociateID, CustomerID, StartDate),
    CHECK (SharePct > 0 AND SharePct <= 100),
    CONSTRAINT fk_CommissionBeneficiary_0 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID),
    CONSTRAINT fk_CommissionBeneficiary_1 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID),
    CONSTRAINT fk_CommissionBeneficiary_2 FOREIGN KEY (AssociateID, StartDate) REFERENCES CommissionTransfer (AssociateID, StartDate)
);

-- [Agent / Associate Information] Strong entity - Part I table
CREATE TABLE Associate (
    AssociateID                      INTEGER        NOT NULL,  -- Surrogate key (A1); replaces Last/First/MI/Suffix/DOB.
    AssocLastName                    VARCHAR(40)    NOT NULL,  -- Last name.
    AssocFirstName                   VARCHAR(40)    NOT NULL,  -- First name.
    AssocDOB                         DATE          ,  -- Date of birth.
    NationalInsuranceID              VARCHAR(12)   ,  -- National Producer Number.
    AssocStatus                      VARCHAR(10)    NOT NULL,  -- ACTIVE, TERMINATED, DECEASED.
    StatusDate                       DATE          ,  -- Date of last status change.
    TenureDate                       DATE          ,  -- Start of tenure.
    CONSTRAINT pk_Associate PRIMARY KEY (AssociateID),
    CONSTRAINT ak_Associate_NationalInsuranceID UNIQUE (NationalInsuranceID)
);

-- [Agent / Associate Information] Associative entity - Part I table
CREATE TABLE AssocRelation (
    AssociateID                      INTEGER        NOT NULL,  -- Associate.
    RelatedAssociateID               INTEGER        NOT NULL,  -- Related associate.
    RelationType                     VARCHAR(12)    NOT NULL,  -- RECRUITED_BY, BROKER_FOR.
    RelationTypeDate                 DATE           NOT NULL,  -- Start.
    RelationTypeStopDate             DATE          ,  -- End.
    CONSTRAINT pk_AssocRelation PRIMARY KEY (AssociateID, RelatedAssociateID, RelationType),
    CONSTRAINT fk_AssocRelation_0 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID),
    CONSTRAINT fk_AssocRelation_1 FOREIGN KEY (RelatedAssociateID) REFERENCES Associate (AssociateID)
);

-- [Agent / Associate Information] Strong entity - Part I table
CREATE TABLE WritingNumber (
    CompanyCode                      CHAR(3)        NOT NULL,  -- Company.
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- Writing number.
    AssociateID                      INTEGER        NOT NULL,  -- Associate who holds it.
    LicenseState                     CHAR(2)        NOT NULL,  -- State license under which the writing number was granted.
    IssueDate                        DATE           NOT NULL,  -- Issued.
    CONSTRAINT pk_WritingNumber PRIMARY KEY (CompanyCode, WritingNumber),
    CONSTRAINT fk_WritingNumber_0 FOREIGN KEY (CompanyCode) REFERENCES Company (CompanyCode),
    CONSTRAINT fk_WritingNumber_1 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID),
    CONSTRAINT fk_WritingNumber_2 FOREIGN KEY (AssociateID, LicenseState) REFERENCES License (AssociateID, LicenseState)
);

-- [Agent / Associate Information] Weak entity - Part I table
CREATE TABLE ManagerContract (
    CompanyCode                      CHAR(3)        NOT NULL,  -- Company.
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- Writing number.
    SitCode                          VARCHAR(2)     NOT NULL,  -- 0 = formal chain; A, B ... = side deals.
    Level                            VARCHAR(3)     NOT NULL,  -- AS (associate), DSC, RSC, SSC, TD.
    ParentCompanyCode                CHAR(3)       ,  -- Upline SitCode (recursive).
    ParentWritingNumber              VARCHAR(10)   ,  -- Upline SitCode (recursive).
    ParentSitCode                    VARCHAR(2)    ,  -- Upline SitCode (recursive).
    HierUnitID                       INTEGER        NOT NULL,  -- Geographic unit the contract belongs to.
    IssueDate                        DATE           NOT NULL,  -- Issued.
    CommissionCode                   VARCHAR(6)    ,  -- Commission schedule.
    CONSTRAINT pk_ManagerContract PRIMARY KEY (CompanyCode, WritingNumber, SitCode),
    CHECK (Level IN ('AS','DSC','RSC','SSC','TD')),
    CONSTRAINT fk_ManagerContract_0 FOREIGN KEY (CompanyCode, WritingNumber) REFERENCES WritingNumber (CompanyCode, WritingNumber),
    CONSTRAINT fk_ManagerContract_1 FOREIGN KEY (ParentCompanyCode, ParentWritingNumber, ParentSitCode) REFERENCES ManagerContract (CompanyCode, WritingNumber, SitCode),
    CONSTRAINT fk_ManagerContract_2 FOREIGN KEY (HierUnitID) REFERENCES SalesHierarchy (HierUnitID)
);

-- [Agent / Associate Information] Strong entity - Part I table
CREATE TABLE SalesHierarchy (
    HierUnitID                       INTEGER        NOT NULL,  -- Surrogate key.
    UnitLevel                        VARCHAR(10)    NOT NULL,  -- TERRITORY, STATEOP, DIVISION, REGION, DISTRICT.
    UnitName                         VARCHAR(40)    NOT NULL,  -- e.g. Southeast, Georgia, North GA, Atlanta Metro.
    ParentUnitID                     INTEGER       ,  -- Parent unit (NULL for territories).
    StateCode                        CHAR(2)       ,  -- Only on STATEOP rows; descendants inherit it through v_sales_hierarchy (recurs
    CoordinatorID                    INTEGER       ,  -- Associate who coordinates the unit (DSC, RSC, SSC, TD).
    StartDate                        DATE           NOT NULL,  -- Effective from.
    EndDate                          DATE          ,  -- Effective to.
    CONSTRAINT pk_SalesHierarchy PRIMARY KEY (HierUnitID),
    CHECK (UnitLevel IN ('TERRITORY','STATEOP','DIVISION','REGION','DISTRICT')),
    CHECK ((UnitLevel = 'STATEOP' AND StateCode IS NOT NULL) OR (UnitLevel <> 'STATEOP' AND StateCode IS NULL)),
    CONSTRAINT fk_SalesHierarchy_0 FOREIGN KEY (ParentUnitID) REFERENCES SalesHierarchy (HierUnitID),
    CONSTRAINT fk_SalesHierarchy_1 FOREIGN KEY (CoordinatorID) REFERENCES Associate (AssociateID)
);

-- [Agent / Associate Information] Associative entity - Part I table
CREATE TABLE Account_Associate (
    AccountID                        INTEGER        NOT NULL,  -- Account.
    CompanyCode                      CHAR(3)        NOT NULL,  -- SitCode company.
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- SitCode writing number.
    SitCode                          VARCHAR(2)     NOT NULL,  -- SitCode.
    AssociateRole                    VARCHAR(10)    NOT NULL,  -- ORIG_SERV, SERVICING, ASSISTING, BROKER.
    StartDate                        DATE           NOT NULL,  -- Start.
    EndDate                          DATE          ,  -- End.
    CONSTRAINT pk_Account_Associate PRIMARY KEY (AccountID, CompanyCode, WritingNumber, SitCode, AssociateRole),
    CONSTRAINT fk_Account_Associate_0 FOREIGN KEY (AccountID, CompanyCode, WritingNumber, SitCode) REFERENCES AccountService (AccountID, CompanyCode, WritingNumber, SitCode)
);

-- [Agent / Associate Information] Associative entity - Part I table
CREATE TABLE ProductionCredit (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Premium's contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Premium's benefit.
    PremiumCode                      VARCHAR(4)     NOT NULL,  -- Premium.
    AssociateID                      INTEGER        NOT NULL,  -- Associate credited.
    ProductionCreditSplitPercentage  DECIMAL(5,2)   NOT NULL,  -- Split; per premium totals 100.
    CONSTRAINT pk_ProductionCredit PRIMARY KEY (ContractNumber, BenefitSeq, PremiumCode, AssociateID),
    CONSTRAINT fk_ProductionCredit_0 FOREIGN KEY (ContractNumber, BenefitSeq, PremiumCode) REFERENCES ContractPremium (ContractNumber, BenefitSeq, PremiumCode),
    CONSTRAINT fk_ProductionCredit_1 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID),
    CONSTRAINT fk_ProductionCredit_2 FOREIGN KEY (ContractNumber, BenefitSeq, AssociateID) REFERENCES BenefitProductionUnit (ContractNumber, BenefitSeq, AssociateID)
);

-- [Ratebook] Strong entity - Part I table
CREATE TABLE ProductPlan (
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Product series.
    PlanName                         VARCHAR(30)    NOT NULL,  -- Plan or rider name.
    PlanKind                         VARCHAR(5)     NOT NULL,  -- BASE or RIDER.
    Description                      VARCHAR(80)   ,  -- Description.
    RatebookLocationCode             VARCHAR(6)    ,  -- Rate table.
    CONSTRAINT pk_ProductPlan PRIMARY KEY (SeriesName, PlanName),
    CONSTRAINT fk_ProductPlan_0 FOREIGN KEY (SeriesName) REFERENCES ProductSeries (SeriesName)
);

-- [Contracts / Flex Agreements] Strong entity - Part I table
CREATE TABLE Contract (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Policy number.
    LineOfBusiness                   VARCHAR(4)     NOT NULL,  -- Discriminator of the Life / A&H / Flex specialization; must equal the series' 
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Base plan.
    PlanName                         VARCHAR(30)    NOT NULL,  -- Base plan.
    AccountID                        INTEGER       ,  -- Payroll account (NULL for direct-billed policies).
    AppSignDate                      DATE           NOT NULL,  -- Application signed.
    IssueDate                        DATE           NOT NULL,  -- Issued.
    ActivityStatus                   VARCHAR(10)    NOT NULL,  -- INFORCE, LAPSED, TERMINATED.
    BillingMethod                    VARCHAR(10)    NOT NULL,  -- PAYROLL, DIRECT, BANKDRAFT.
    PaymentToken                     VARCHAR(40)   ,  -- Gateway token for card/bank draft (A6: replaces CreditCardNo, BankingAccountNu
    BillingMode                      VARCHAR(10)    NOT NULL,  -- MONTHLY, SEMIMONTH, WEEKLY: one premium mode per contract (rule R6, N2).
    CONSTRAINT pk_Contract PRIMARY KEY (ContractNumber),
    CHECK (BillingMode IN ('MONTHLY','SEMIMONTH','WEEKLY')),
    CONSTRAINT fk_Contract_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID),
    CONSTRAINT fk_Contract_1 FOREIGN KEY (SeriesName, PlanName) REFERENCES ProductPlan (SeriesName, PlanName)
);

-- [Contracts / Flex Agreements] Weak entity - Part I table
CREATE TABLE ContractBenefit (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Sequence within contract (A5).
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Plan or rider.
    PlanName                         VARCHAR(30)    NOT NULL,  -- Plan or rider.
    WritingCompanyCode               CHAR(3)        NOT NULL,  -- SitCode that sold the benefit (A5).
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- SitCode that sold the benefit (A5).
    WritingSitCode                   VARCHAR(2)     NOT NULL,  -- SitCode that sold the benefit (A5).
    AddedDate                        DATE           NOT NULL,  -- Date the benefit was added.
    BenefitStatus                    VARCHAR(10)    NOT NULL,  -- ACTIVE, TERMINATED.
    CONSTRAINT pk_ContractBenefit PRIMARY KEY (ContractNumber, BenefitSeq),
    CONSTRAINT fk_ContractBenefit_0 FOREIGN KEY (ContractNumber) REFERENCES Contract (ContractNumber),
    CONSTRAINT fk_ContractBenefit_1 FOREIGN KEY (WritingCompanyCode, WritingNumber, WritingSitCode) REFERENCES ManagerContract (CompanyCode, WritingNumber, SitCode),
    CONSTRAINT fk_ContractBenefit_2 FOREIGN KEY (SeriesName, PlanName) REFERENCES ProductPlan (SeriesName, PlanName)
);

-- [Contracts / Flex Agreements] Weak entity - Part I table
CREATE TABLE ContractPremium (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Benefit.
    PremiumCode                      VARCHAR(4)     NOT NULL,  -- Premium code.
    ModalPremium                     DECIMAL(12,2)  NOT NULL,  -- Premium per billing mode.
    StartDate                        DATE           NOT NULL,  -- Effective.
    EndDate                          DATE          ,  -- End.
    CONSTRAINT pk_ContractPremium PRIMARY KEY (ContractNumber, BenefitSeq, PremiumCode),
    CONSTRAINT fk_ContractPremium_0 FOREIGN KEY (ContractNumber, BenefitSeq) REFERENCES ContractBenefit (ContractNumber, BenefitSeq)
);

-- [Contracts / Flex Agreements] Associative entity - Part I table
CREATE TABLE ContractingPartyInRole (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    CustomerID                       INTEGER        NOT NULL,  -- Party.
    ContractingRole                  VARCHAR(8)     NOT NULL,  -- OWNER, PAYER, INSURED.
    StartDate                        DATE           NOT NULL,  -- Start.
    EndDate                          DATE          ,  -- End.
    CONSTRAINT pk_ContractingPartyInRole PRIMARY KEY (ContractNumber, CustomerID, ContractingRole),
    CHECK (ContractingRole IN ('OWNER','PAYER','INSURED')),
    CONSTRAINT fk_ContractingPartyInRole_0 FOREIGN KEY (ContractNumber) REFERENCES Contract (ContractNumber),
    CONSTRAINT fk_ContractingPartyInRole_1 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID)
);

-- [Contracts / Flex Agreements] Associative entity - Part I table
CREATE TABLE BenefitForBenefitingParty (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Benefit.
    CustomerID                       INTEGER        NOT NULL,  -- Party.
    PartyRole                        VARCHAR(11)    NOT NULL,  -- COVERED or BENEFICIARY.
    StartDate                        DATE           NOT NULL,  -- Start.
    CONSTRAINT pk_BenefitForBenefitingParty PRIMARY KEY (ContractNumber, BenefitSeq, CustomerID, PartyRole),
    CHECK (PartyRole IN ('COVERED','BENEFICIARY')),
    CONSTRAINT fk_BenefitForBenefitingParty_0 FOREIGN KEY (ContractNumber, BenefitSeq) REFERENCES ContractBenefit (ContractNumber, BenefitSeq),
    CONSTRAINT fk_BenefitForBenefitingParty_1 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID)
);

-- [Contracts / Flex Agreements] Associative entity - Part I table
CREATE TABLE Premium_MgmtContract (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Premium's contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Premium's benefit.
    PremiumCode                      VARCHAR(4)     NOT NULL,  -- Premium.
    CompanyCode                      CHAR(3)        NOT NULL,  -- Writing SitCode.
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- Writing SitCode.
    SitCode                          VARCHAR(2)     NOT NULL,  -- Writing SitCode.
    CONSTRAINT pk_Premium_MgmtContract PRIMARY KEY (ContractNumber, BenefitSeq, PremiumCode, CompanyCode, WritingNumber, SitCode),
    CONSTRAINT fk_Premium_MgmtContract_0 FOREIGN KEY (ContractNumber, BenefitSeq, PremiumCode) REFERENCES ContractPremium (ContractNumber, BenefitSeq, PremiumCode),
    CONSTRAINT fk_Premium_MgmtContract_1 FOREIGN KEY (CompanyCode, WritingNumber, SitCode) REFERENCES ManagerContract (CompanyCode, WritingNumber, SitCode),
    CONSTRAINT fk_Premium_MgmtContract_2 FOREIGN KEY (ContractNumber, BenefitSeq, CompanyCode, WritingNumber, SitCode) REFERENCES BenefitCommission (ContractNumber, BenefitSeq, CompanyCode, WritingNumber, SitCode)
);

-- [Agent / Associate Information] Weak entity - added in Part II
CREATE TABLE License (
    AssociateID                      INTEGER        NOT NULL,  -- Licensed associate.
    LicenseState                     CHAR(2)        NOT NULL,  -- State DOI that issued the license.
    LicenseNumber                    VARCHAR(20)    NOT NULL,  -- State license number.
    LicenseIssueDate                 DATE           NOT NULL,  -- License issued.
    ExpirationDate                   DATE          ,  -- License expires.
    CONSTRAINT pk_License PRIMARY KEY (AssociateID, LicenseState),
    CONSTRAINT ak_License_LicenseNumber UNIQUE (LicenseNumber),
    CONSTRAINT fk_License_0 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID)
);

-- [Geography (conformed dimension)] Strong entity - added in Part II
CREATE TABLE GeoCounty (
    CountyFIPS                       CHAR(5)        NOT NULL,  -- 5-digit state+county FIPS code.
    StateCode                        CHAR(2)        NOT NULL,  -- USPS state code.
    CountyName                       VARCHAR(60)    NOT NULL,  -- County name.
    Population                       INTEGER       ,  -- Total population (CDC PLACES).
    CONSTRAINT pk_GeoCounty PRIMARY KEY (CountyFIPS)
);

-- [Geography (conformed dimension)] Strong entity - added in Part II
CREATE TABLE GeoZip (
    Zip                              CHAR(5)        NOT NULL,  -- ZIP code.
    PrimaryCity                      VARCHAR(40)    NOT NULL,  -- USPS preferred city.
    StateCode                        CHAR(2)        NOT NULL,  -- State.
    CONSTRAINT pk_GeoZip PRIMARY KEY (Zip)
);

-- [Geography (conformed dimension)] Associative entity - added in Part II
CREATE TABLE ZipCounty (
    Zip                              CHAR(5)        NOT NULL,  -- ZIP.
    CountyFIPS                       CHAR(5)        NOT NULL,  -- County.
    ResidentialRatio                 DECIMAL(6,4)   NOT NULL,  -- Share of the ZIP's residential addresses in the county (sums to 1 per ZIP).
    CONSTRAINT pk_ZipCounty PRIMARY KEY (Zip, CountyFIPS),
    CONSTRAINT fk_ZipCounty_0 FOREIGN KEY (Zip) REFERENCES GeoZip (Zip),
    CONSTRAINT fk_ZipCounty_1 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS)
);

-- [Health Knowledge & Measures] Strong entity - added in Part II
CREATE TABLE ChronicCondition (
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- CARDIOVASCULAR, DIABETES, CANCER, HYPERLIPIDEMIA, OBESITY, CHRONIC_RESP.
    ConditionName                    VARCHAR(60)    NOT NULL,  -- Display name.
    ICD10Range                       VARCHAR(20)   ,  -- Indicative ICD-10 range.
    CONSTRAINT pk_ChronicCondition PRIMARY KEY (ConditionCode)
);

-- [Health Knowledge & Measures] Strong entity - added in Part II
CREATE TABLE RiskFactor (
    FactorCode                       VARCHAR(16)    NOT NULL,  -- e.g. SMOKING, PHYS_INACTIVITY, SHORT_SLEEP, AGE65, RURAL, PM25.
    FactorName                       VARCHAR(60)    NOT NULL,  -- Display name.
    FactorClass                      VARCHAR(16)    NOT NULL,  -- CHANGEABLE, UNCHANGEABLE, HARD_TO_CHANGE, SOCIAL_ENVIRON.
    CONSTRAINT pk_RiskFactor PRIMARY KEY (FactorCode),
    CHECK (FactorClass IN ('CHANGEABLE','UNCHANGEABLE','HARD_TO_CHANGE','SOCIAL_ENVIRON'))
);

-- [Health Knowledge & Measures] Associative entity - added in Part II
CREATE TABLE ConditionRiskFactor (
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- Condition.
    FactorCode                       VARCHAR(16)    NOT NULL,  -- Factor.
    Direction                        INTEGER        NOT NULL,  -- +1 raises risk, -1 lowers risk.
    Weight                           DECIMAL(4,2)   NOT NULL,  -- Relative weight in the baseline index (0-1).
    CONSTRAINT pk_ConditionRiskFactor PRIMARY KEY (ConditionCode, FactorCode),
    CONSTRAINT fk_ConditionRiskFactor_0 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode),
    CONSTRAINT fk_ConditionRiskFactor_1 FOREIGN KEY (FactorCode) REFERENCES RiskFactor (FactorCode)
);

-- [Health Knowledge & Measures] Strong entity - added in Part II
CREATE TABLE Measure (
    MeasureCode                      VARCHAR(24)    NOT NULL,  -- e.g. PLACES_DIABETES, CHR_PCT_AGE65.
    MeasureName                      VARCHAR(80)    NOT NULL,  -- Display name.
    Unit                             VARCHAR(16)    NOT NULL,  -- PERCENT, USD, UG_M3, YEARS, INDEX.
    ConditionCode                    VARCHAR(14)   ,  -- Set when the measure is a condition prevalence.
    FactorCode                       VARCHAR(16)   ,  -- Set when the measure quantifies a risk factor.
    SourceCode                       VARCHAR(12)    NOT NULL,  -- Publishing data source.
    CONSTRAINT pk_Measure PRIMARY KEY (MeasureCode),
    CHECK (ConditionCode IS NULL OR FactorCode IS NULL),
    CONSTRAINT fk_Measure_0 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode),
    CONSTRAINT fk_Measure_1 FOREIGN KEY (FactorCode) REFERENCES RiskFactor (FactorCode),
    CONSTRAINT fk_Measure_2 FOREIGN KEY (SourceCode) REFERENCES DataSource (SourceCode)
);

-- [Health Knowledge & Measures] Associative entity - added in Part II
CREATE TABLE CountyMeasure (
    CountyFIPS                       CHAR(5)        NOT NULL,  -- County.
    MeasureCode                      VARCHAR(24)    NOT NULL,  -- Measure.
    PeriodYear                       INTEGER        NOT NULL,  -- Data year (survey year).
    MeasureValue                     DECIMAL(12,4)  NOT NULL,  -- Value in the measure's unit.
    AssetID                          INTEGER        NOT NULL,  -- Lake asset the value was loaded from (lineage).
    CONSTRAINT pk_CountyMeasure PRIMARY KEY (CountyFIPS, MeasureCode, PeriodYear),
    CONSTRAINT fk_CountyMeasure_0 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS),
    CONSTRAINT fk_CountyMeasure_1 FOREIGN KEY (MeasureCode) REFERENCES Measure (MeasureCode),
    CONSTRAINT fk_CountyMeasure_2 FOREIGN KEY (AssetID) REFERENCES DataAsset (AssetID)
);

-- [Data Lake Metadata & Governance] Strong entity - added in Part II
CREATE TABLE DataSource (
    SourceCode                       VARCHAR(12)    NOT NULL,  -- CDC_PLACES, CHR, PUBMED, INS_APS, INS_WELL.
    SourceName                       VARCHAR(80)    NOT NULL,  -- Dataset name.
    Publisher                        VARCHAR(80)    NOT NULL,  -- Publishing organization.
    AccessURL                        VARCHAR(255)   NOT NULL,  -- Download / API endpoint.
    License                          VARCHAR(60)    NOT NULL,  -- Usage terms.
    RefreshCadence                   VARCHAR(10)    NOT NULL,  -- ANNUAL, MONTHLY, DAILY, STREAM.
    Classification                   VARCHAR(12)    NOT NULL,  -- PUBLIC, CONFIDENTIAL, PHI.
    DataSteward                      VARCHAR(60)    NOT NULL,  -- Accountable owner (governance).
    CONSTRAINT pk_DataSource PRIMARY KEY (SourceCode),
    CHECK (Classification IN ('PUBLIC','CONFIDENTIAL','PHI'))
);

-- [Data Lake Metadata & Governance] Strong entity - added in Part II
CREATE TABLE DataAsset (
    AssetID                          INTEGER        NOT NULL,  -- Surrogate key.
    SourceCode                       VARCHAR(12)    NOT NULL,  -- Producer.
    Zone                             VARCHAR(6)     NOT NULL,  -- BRONZE (raw), SILVER (conformed), GOLD (curated).
    StorageURI                       VARCHAR(255)   NOT NULL,  -- abfss://<zone>@<account>.dfs.core.windows.net/... path.
    FileFormat                       VARCHAR(8)     NOT NULL,  -- CSV, JSONL, TXT, JSON, PARQUET.
    IngestedAt                       TIMESTAMP      NOT NULL,  -- Load time.
    RecordCount                      INTEGER       ,  -- Rows / documents.
    ByteSize                         INTEGER       ,  -- Size.
    ContentSHA256                    CHAR(64)       NOT NULL,  -- Integrity hash.
    SchemaJSON                       TEXT           CHECK (json_valid(SchemaJSON)),  -- Inferred schema (schema-on-read).
    CONSTRAINT pk_DataAsset PRIMARY KEY (AssetID),
    CONSTRAINT ak_DataAsset_StorageURI UNIQUE (StorageURI),
    CHECK (Zone IN ('BRONZE','SILVER','GOLD')),
    CONSTRAINT fk_DataAsset_0 FOREIGN KEY (SourceCode) REFERENCES DataSource (SourceCode)
);

-- [Data Lake Metadata & Governance] Associative entity - added in Part II
CREATE TABLE AssetLineage (
    InputAssetID                     INTEGER        NOT NULL,  -- Asset read.
    OutputAssetID                    INTEGER        NOT NULL,  -- Asset written.
    TransformName                    VARCHAR(40)    NOT NULL,  -- Pipeline step (e.g. bronze_to_silver_places).
    CONSTRAINT pk_AssetLineage PRIMARY KEY (InputAssetID, OutputAssetID),
    CONSTRAINT fk_AssetLineage_0 FOREIGN KEY (InputAssetID) REFERENCES DataAsset (AssetID),
    CONSTRAINT fk_AssetLineage_1 FOREIGN KEY (OutputAssetID) REFERENCES DataAsset (AssetID)
);

-- [Data Lake Metadata & Governance] Weak entity - added in Part II
CREATE TABLE DataQualityResult (
    AssetID                          INTEGER        NOT NULL,  -- Asset checked.
    RuleName                         VARCHAR(40)    NOT NULL,  -- e.g. completeness_fips, range_prevalence_0_100.
    CheckedAt                        TIMESTAMP      NOT NULL,  -- Run time.
    Passed                           INTEGER        NOT NULL,  -- Result.
    FailedRecords                    INTEGER        NOT NULL,  -- Records violating the rule.
    CONSTRAINT pk_DataQualityResult PRIMARY KEY (AssetID, RuleName, CheckedAt),
    CONSTRAINT fk_DataQualityResult_0 FOREIGN KEY (AssetID) REFERENCES DataAsset (AssetID)
);

-- [Unstructured & Semi-structured Data] Strong entity - added in Part II
CREATE TABLE Document (
    DocumentID                       INTEGER        NOT NULL,  -- Surrogate key.
    DocType                          VARCHAR(12)    NOT NULL,  -- APS (physician statement), UW_NOTE, LITERATURE, WEARABLE.
    AssetID                          INTEGER        NOT NULL,  -- Lake asset that holds the document.
    StorageURI                       VARCHAR(255)   NOT NULL,  -- Object path in the lake.
    MimeType                         VARCHAR(40)    NOT NULL,  -- text/plain, application/json, application/pdf.
    ContentSHA256                    CHAR(64)       NOT NULL,  -- Integrity hash.
    DocumentDate                     DATE           NOT NULL,  -- Date written / collected.
    Classification                   VARCHAR(12)    NOT NULL,  -- PUBLIC, CONFIDENTIAL, PHI.
    MetadataJSON                     TEXT           CHECK (json_valid(MetadataJSON)),  -- Source-specific metadata (e.g. PMID, MeSH terms, device id).
    PMID                             VARCHAR(12) GENERATED ALWAYS AS (json_extract(MetadataJSON, '$.pmid')) VIRTUAL,  -- Generated column (physical design P5)
    CONSTRAINT pk_Document PRIMARY KEY (DocumentID),
    CONSTRAINT ak_Document_StorageURI UNIQUE (StorageURI),
    CHECK (DocType IN ('APS','UW_NOTE','LITERATURE','WEARABLE')),
    CHECK (Classification IN ('PUBLIC','CONFIDENTIAL','PHI')),
    CONSTRAINT fk_Document_0 FOREIGN KEY (AssetID) REFERENCES DataAsset (AssetID)
);

-- [Unstructured & Semi-structured Data] Associative entity - added in Part II
CREATE TABLE CustomerDocument (
    CustomerID                       INTEGER        NOT NULL,  -- Customer.
    DocumentID                       INTEGER        NOT NULL,  -- Document.
    LinkRole                         VARCHAR(12)    NOT NULL,  -- UNDERWRITING, CLAIM, WELLNESS.
    CONSTRAINT pk_CustomerDocument PRIMARY KEY (CustomerID, DocumentID),
    CONSTRAINT fk_CustomerDocument_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID),
    CONSTRAINT fk_CustomerDocument_1 FOREIGN KEY (DocumentID) REFERENCES Document (DocumentID)
);

-- [Unstructured & Semi-structured Data] Associative entity - added in Part II
CREATE TABLE DocumentCondition (
    DocumentID                       INTEGER        NOT NULL,  -- Document.
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- Condition mentioned.
    Method                           VARCHAR(8)     NOT NULL,  -- KEYWORD, NLP, MESH, MANUAL.
    Negated                          INTEGER        NOT NULL,  -- TRUE for 'denies diabetes'.
    Confidence                       DECIMAL(4,3)   NOT NULL,  -- 0-1.
    CONSTRAINT pk_DocumentCondition PRIMARY KEY (DocumentID, ConditionCode, Method),
    CONSTRAINT fk_DocumentCondition_0 FOREIGN KEY (DocumentID) REFERENCES Document (DocumentID),
    CONSTRAINT fk_DocumentCondition_1 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode)
);

-- [Unstructured & Semi-structured Data] Weak entity - added in Part II
CREATE TABLE CustomerConsent (
    CustomerID                       INTEGER        NOT NULL,  -- Customer.
    ConsentType                      VARCHAR(14)    NOT NULL,  -- HEALTH_HISTORY, WELLNESS_DATA.
    GrantedAt                        TIMESTAMP      NOT NULL,  -- When granted.
    RevokedAt                        TIMESTAMP     ,  -- When revoked.
    CONSTRAINT pk_CustomerConsent PRIMARY KEY (CustomerID, ConsentType, GrantedAt),
    CHECK (ConsentType IN ('HEALTH_HISTORY','WELLNESS_DATA')),
    CONSTRAINT fk_CustomerConsent_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID)
);

-- [Unstructured & Semi-structured Data] Associative entity - added in Part II
CREATE TABLE CustomerCondition (
    CustomerID                       INTEGER        NOT NULL,  -- Customer.
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- Condition.
    Source                           VARCHAR(10)    NOT NULL,  -- DECLARED, APS.
    FirstRecorded                    DATE           NOT NULL,  -- Date first recorded.
    EvidenceDocumentID               INTEGER       ,  -- Supporting document.
    CONSTRAINT pk_CustomerCondition PRIMARY KEY (CustomerID, ConditionCode, Source),
    CONSTRAINT fk_CustomerCondition_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID),
    CONSTRAINT fk_CustomerCondition_1 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode),
    CONSTRAINT fk_CustomerCondition_2 FOREIGN KEY (EvidenceDocumentID) REFERENCES Document (DocumentID)
);

-- [Unstructured & Semi-structured Data] Weak entity - added in Part II
CREATE TABLE CustomerFactorObservation (
    CustomerID                       INTEGER        NOT NULL,  -- Customer.
    FactorCode                       VARCHAR(16)    NOT NULL,  -- Factor.
    ObservedWeek                     DATE           NOT NULL,  -- Week start.
    ObservedValue                    DECIMAL(10,2)  NOT NULL,  -- Weekly average.
    SourceDocumentID                 INTEGER        NOT NULL,  -- Wearable feed document.
    CONSTRAINT pk_CustomerFactorObservation PRIMARY KEY (CustomerID, FactorCode, ObservedWeek),
    CONSTRAINT fk_CustomerFactorObservation_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID),
    CONSTRAINT fk_CustomerFactorObservation_1 FOREIGN KEY (FactorCode) REFERENCES RiskFactor (FactorCode),
    CONSTRAINT fk_CustomerFactorObservation_2 FOREIGN KEY (SourceDocumentID) REFERENCES Document (DocumentID)
);

-- [Analytics Feedback (Insight to Decision)] Strong entity - added in Part II
CREATE TABLE ModelVersion (
    ModelID                          INTEGER        NOT NULL,  -- Surrogate key.
    ModelName                        VARCHAR(40)    NOT NULL,  -- e.g. county_chronic_risk_index.
    Version                          VARCHAR(10)    NOT NULL,  -- Semantic version.
    Algorithm                        VARCHAR(80)    NOT NULL,  -- e.g. weighted z-score index (baseline), LightGBM.
    TrainingAssetID                  INTEGER        NOT NULL,  -- Gold asset used to build the model (lineage).
    TrainedAt                        TIMESTAMP      NOT NULL,  -- Build time.
    Status                           VARCHAR(10)    NOT NULL,  -- CANDIDATE, APPROVED, RETIRED.
    MetricsJSON                      TEXT           CHECK (json_valid(MetricsJSON)),  -- Validation metrics, fairness checks.
    CONSTRAINT pk_ModelVersion PRIMARY KEY (ModelID),
    CONSTRAINT ak_ModelVersion UNIQUE (ModelName, Version),
    CONSTRAINT fk_ModelVersion_0 FOREIGN KEY (TrainingAssetID) REFERENCES DataAsset (AssetID)
);

-- [Analytics Feedback (Insight to Decision)] Associative entity - added in Part II
CREATE TABLE CountyRiskScore (
    CountyFIPS                       CHAR(5)        NOT NULL,  -- County.
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- Condition.
    ModelID                          INTEGER        NOT NULL,  -- Model version.
    AsOfDate                         DATE           NOT NULL,  -- Scoring date.
    RiskIndex                        DECIMAL(8,4)   NOT NULL,  -- Standardized index (0 = average of counties in scope).
    PercentileRank                   DECIMAL(5,4)   NOT NULL,  -- 0-1 rank among counties.
    ObservedValue                    DECIMAL(8,4)  ,  -- Observed prevalence (%) the model was compared with (NULL for index-only model
    PredictedValue                   DECIMAL(8,4)  ,  -- Model-predicted prevalence (%) from the county's risk factors (Part III model)
    ResidualValue                    DECIMAL(8,4)  ,  -- Observed minus predicted: burden not explained by the risk factors (care-manag
    CONSTRAINT pk_CountyRiskScore PRIMARY KEY (CountyFIPS, ConditionCode, ModelID, AsOfDate),
    CONSTRAINT fk_CountyRiskScore_0 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS),
    CONSTRAINT fk_CountyRiskScore_1 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode),
    CONSTRAINT fk_CountyRiskScore_2 FOREIGN KEY (ModelID) REFERENCES ModelVersion (ModelID)
);

-- [Analytics Feedback (Insight to Decision)] Strong entity - added in Part II
CREATE TABLE RateAdjustment (
    RateAdjID                        INTEGER        NOT NULL,  -- Surrogate key.
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Ratebook plan.
    PlanName                         VARCHAR(30)    NOT NULL,  -- Ratebook plan.
    CountyFIPS                       CHAR(5)        NOT NULL,  -- Rating area.
    EffectiveDate                    DATE           NOT NULL,  -- Effective from.
    Factor                           DECIMAL(6,4)   NOT NULL,  -- Multiplier on the base rate (e.g. 1.0300).
    ModelID                          INTEGER        NOT NULL,  -- Model that proposed it.
    Status                           VARCHAR(10)    NOT NULL,  -- PROPOSED, APPROVED, REJECTED.
    ApprovedBy                       VARCHAR(40)   ,  -- Actuary who approved (human-in-the-loop).
    CONSTRAINT pk_RateAdjustment PRIMARY KEY (RateAdjID),
    CHECK (Factor BETWEEN 0.80 AND 1.25),
    CHECK (Status <> 'APPROVED' OR ApprovedBy IS NOT NULL),
    CONSTRAINT fk_RateAdjustment_0 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS),
    CONSTRAINT fk_RateAdjustment_1 FOREIGN KEY (ModelID) REFERENCES ModelVersion (ModelID),
    CONSTRAINT fk_RateAdjustment_2 FOREIGN KEY (SeriesName, PlanName) REFERENCES ProductPlan (SeriesName, PlanName)
);

-- [Analytics Feedback (Insight to Decision)] Strong entity - added in Part II
CREATE TABLE Quote (
    QuoteID                          INTEGER        NOT NULL,  -- Surrogate key.
    CustomerID                       INTEGER       ,  -- Customer (NULL for an anonymous prospect).
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Plan quoted.
    PlanName                         VARCHAR(30)    NOT NULL,  -- Plan quoted.
    CountyFIPS                       CHAR(5)        NOT NULL,  -- Rating area.
    QuotedAt                         TIMESTAMP      NOT NULL,  -- Quote time.
    BaseModalPremium                 DECIMAL(12,2)  NOT NULL,  -- Ratebook base premium.
    RateAdjID                        INTEGER       ,  -- Geographic factor applied.
    QuotedModalPremium               DECIMAL(12,2)  NOT NULL,  -- Base x factor (stored: the quote is a legal offer at that time).
    Status                           VARCHAR(10)    NOT NULL,  -- OFFERED, ACCEPTED, EXPIRED.
    CONSTRAINT pk_Quote PRIMARY KEY (QuoteID),
    CHECK (QuotedModalPremium > 0),
    CONSTRAINT fk_Quote_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID),
    CONSTRAINT fk_Quote_1 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS),
    CONSTRAINT fk_Quote_2 FOREIGN KEY (RateAdjID) REFERENCES RateAdjustment (RateAdjID),
    CONSTRAINT fk_Quote_3 FOREIGN KEY (SeriesName, PlanName) REFERENCES ProductPlan (SeriesName, PlanName)
);

-- [Ratebook] Strong entity - NEW in Part III
CREATE TABLE ProductSeries (
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Series name.
    LineOfBusiness                   VARCHAR(4)     NOT NULL,  -- FSA, LIFE or AH. Rule R1: a series belongs to exactly one line of business.
    SeriesDescription                VARCHAR(80)   ,  -- Description.
    CONSTRAINT pk_ProductSeries PRIMARY KEY (SeriesName),
    CHECK (LineOfBusiness IN ('FSA','LIFE','AH'))
);

-- [Contracts / Flex Agreements] Weak entity - NEW in Part III
CREATE TABLE BenefitProductionUnit (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Benefit.
    AssociateID                      INTEGER        NOT NULL,  -- Selling associate.
    HierUnitID                       INTEGER        NOT NULL,  -- District the associate belonged to when the benefit was sold.
    CONSTRAINT pk_BenefitProductionUnit PRIMARY KEY (ContractNumber, BenefitSeq, AssociateID),
    CONSTRAINT fk_BenefitProductionUnit_0 FOREIGN KEY (ContractNumber, BenefitSeq) REFERENCES ContractBenefit (ContractNumber, BenefitSeq),
    CONSTRAINT fk_BenefitProductionUnit_1 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID),
    CONSTRAINT fk_BenefitProductionUnit_2 FOREIGN KEY (HierUnitID) REFERENCES SalesHierarchy (HierUnitID)
);

-- [Contracts / Flex Agreements] Weak entity - NEW in Part III
CREATE TABLE BenefitCommission (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Benefit.
    CompanyCode                      CHAR(3)        NOT NULL,  -- Writing company.
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- Writing number.
    SitCode                          VARCHAR(2)     NOT NULL,  -- SitCode paid.
    CommissionRate                   DECIMAL(5,2)   NOT NULL,  -- Rate paid at the time of sale (point-in-time snapshot of the schedule).
    CommissionSplitPct               DECIMAL(5,2)   NOT NULL,  -- Share of the commission for this SitCode.
    CONSTRAINT pk_BenefitCommission PRIMARY KEY (ContractNumber, BenefitSeq, CompanyCode, WritingNumber, SitCode),
    CHECK (CommissionRate >= 0 AND CommissionRate <= 100),
    CHECK (CommissionSplitPct > 0 AND CommissionSplitPct <= 100),
    CONSTRAINT fk_BenefitCommission_0 FOREIGN KEY (ContractNumber, BenefitSeq) REFERENCES ContractBenefit (ContractNumber, BenefitSeq),
    CONSTRAINT fk_BenefitCommission_1 FOREIGN KEY (CompanyCode, WritingNumber, SitCode) REFERENCES ManagerContract (CompanyCode, WritingNumber, SitCode)
);

-- [Agent / Associate Information] Weak entity - NEW in Part III
CREATE TABLE CommissionTransfer (
    AssociateID                      INTEGER        NOT NULL,  -- Associate whose commissions are transferred.
    StartDate                        DATE           NOT NULL,  -- Effective date of the transfer.
    Reason                           VARCHAR(10)    NOT NULL,  -- BEQUEST or ASSIGNMENT.
    CONSTRAINT pk_CommissionTransfer PRIMARY KEY (AssociateID, StartDate),
    CONSTRAINT fk_CommissionTransfer_0 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID)
);

-- [Agent / Associate Information] Associative entity - NEW in Part III
CREATE TABLE AccountService (
    AccountID                        INTEGER        NOT NULL,  -- Account.
    CompanyCode                      CHAR(3)        NOT NULL,  -- Company.
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- Writing number.
    SitCode                          VARCHAR(2)     NOT NULL,  -- SitCode.
    LastServiceDate                  DATE          ,  -- Last service call by this SitCode on the account, whatever roles it holds.
    CONSTRAINT pk_AccountService PRIMARY KEY (AccountID, CompanyCode, WritingNumber, SitCode),
    CONSTRAINT fk_AccountService_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID),
    CONSTRAINT fk_AccountService_1 FOREIGN KEY (CompanyCode, WritingNumber, SitCode) REFERENCES ManagerContract (CompanyCode, WritingNumber, SitCode)
);

-- [Machine Learning & Model Governance] Associative entity - NEW in Part III
CREATE TABLE ModelFeature (
    ModelID                          INTEGER        NOT NULL,  -- Model version.
    MeasureCode                      VARCHAR(24)    NOT NULL,  -- Lake measure.
    FeatureRole                      VARCHAR(8)     NOT NULL,  -- TARGET, FEATURE, DROPPED, EXCLUDED.
    SelectionReason                  VARCHAR(120)   NOT NULL,  -- Why it was kept, dropped or excluded (collinearity, PCA loading, fairness, lea
    Importance                       DECIMAL(8,5)  ,  -- Mean permutation importance (drop in R2) across targets; NULL when not used.
    CONSTRAINT pk_ModelFeature PRIMARY KEY (ModelID, MeasureCode),
    CHECK (FeatureRole IN ('TARGET','FEATURE','DROPPED','EXCLUDED')),
    CONSTRAINT fk_ModelFeature_0 FOREIGN KEY (ModelID) REFERENCES ModelVersion (ModelID),
    CONSTRAINT fk_ModelFeature_1 FOREIGN KEY (MeasureCode) REFERENCES Measure (MeasureCode)
);

-- [Machine Learning & Model Governance] Weak entity - NEW in Part III
CREATE TABLE ModelFairnessResult (
    ModelID                          INTEGER        NOT NULL,  -- Model version.
    GroupAttribute                   VARCHAR(20)    NOT NULL,  -- INCOME_QUARTILE or RURALITY.
    GroupValue                       VARCHAR(12)    NOT NULL,  -- e.g. Q1 (lowest income), RURAL, URBAN.
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- Condition.
    Counties                         INTEGER        NOT NULL,  -- Counties in the group.
    MeanResidual                     DECIMAL(8,4)   NOT NULL,  -- Mean observed - predicted (bias: positive = model under-predicts).
    MAE                              DECIMAL(8,4)   NOT NULL,  -- Mean absolute error in percentage points.
    MeanRateFactor                   DECIMAL(6,4)  ,  -- Average proposed rate factor in the group.
    CONSTRAINT pk_ModelFairnessResult PRIMARY KEY (ModelID, GroupAttribute, GroupValue, ConditionCode),
    CHECK (GroupAttribute IN ('INCOME_QUARTILE','RURALITY')),
    CONSTRAINT fk_ModelFairnessResult_0 FOREIGN KEY (ModelID) REFERENCES ModelVersion (ModelID),
    CONSTRAINT fk_ModelFairnessResult_1 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode)
);

-- P1. Secondary indexes (access paths for workload W1-W10)
CREATE INDEX ix_rate_lookup ON RateAdjustment (SeriesName, PlanName, CountyFIPS, Status, EffectiveDate, Factor);  -- W1 quote pricing: latest APPROVED factor for a plan and county at a date. Covering, so the lookup ne
CREATE INDEX ix_measure_year_cover ON CountyMeasure (MeasureCode, PeriodYear, CountyFIPS, MeasureValue);  -- W5 BI: one measure across all counties. Covering; replaces the Part II index (MeasureCode, PeriodYea
CREATE INDEX ix_score_rank ON CountyRiskScore (ModelID, ConditionCode, AsOfDate, RiskIndex);  -- W10 top-N counties of one model version and condition: the index is already in RiskIndex order, so O
CREATE INDEX ix_doc_type_date ON Document (DocType, DocumentDate);  -- Underwriter workbench: documents by type and date (kept from Part II).
CREATE INDEX ix_party_customer ON ContractingPartyInRole (CustomerID, ContractingRole);  -- Customer 360: contracts of a customer (kept from Part II).
CREATE INDEX ix_member_customer ON Account_Member (CustomerID, StartDate);  -- Customer 360: employer accounts of a customer (kept from Part II).
CREATE INDEX ix_account_zip5 ON Account (LocationZip5);  -- P5: join accounts to GeoZip / ZipCounty for group risk profiles (query H2).
CREATE INDEX ix_Document_PMID ON Document (PMID);  -- promoted JSON field (Part II, O1)

-- Views: derived attributes (Part II O3b, O3c), hybrid data, and the Part I relations rebuilt over the normalized tables (p1_*)
CREATE VIEW v_contract_premium AS
SELECT c.ContractNumber, c.AccountID, c.LineOfBusiness,
  SUM(CASE c.BillingMode WHEN 'WEEKLY' THEN cp.ModalPremium*52 WHEN 'SEMIMONTH' THEN cp.ModalPremium*24 ELSE cp.ModalPremium*12 END) AS AnnualizedPremium
FROM Contract c JOIN ContractPremium cp ON cp.ContractNumber = c.ContractNumber
WHERE cp.EndDate IS NULL GROUP BY c.ContractNumber, c.AccountID, c.LineOfBusiness;

CREATE VIEW v_account_portfolio AS
SELECT a.AccountID, a.AccountName, COUNT(v.ContractNumber) AS TotalPolicyCount, COALESCE(SUM(v.AnnualizedPremium),0) AS AnnualizedPremium
FROM Account a LEFT JOIN v_contract_premium v ON v.AccountID = a.AccountID GROUP BY a.AccountID, a.AccountName;

CREATE VIEW v_commission AS
SELECT pm.ContractNumber, pm.BenefitSeq, pm.PremiumCode, pm.CompanyCode, pm.WritingNumber, pm.SitCode,
  ROUND(cp.ModalPremium * bc.CommissionRate/100 * bc.CommissionSplitPct/100, 2) AS CommissionAmount
FROM Premium_MgmtContract pm
JOIN ContractPremium cp ON cp.ContractNumber = pm.ContractNumber AND cp.BenefitSeq = pm.BenefitSeq AND cp.PremiumCode = pm.PremiumCode
JOIN BenefitCommission bc ON bc.ContractNumber = pm.ContractNumber AND bc.BenefitSeq = pm.BenefitSeq
  AND bc.CompanyCode = pm.CompanyCode AND bc.WritingNumber = pm.WritingNumber AND bc.SitCode = pm.SitCode;

CREATE VIEW v_sales_hierarchy AS
WITH RECURSIVE h (HierUnitID, UnitLevel, UnitName, ParentUnitID, StateCode) AS (
  SELECT HierUnitID, UnitLevel, UnitName, ParentUnitID, StateCode FROM SalesHierarchy WHERE UnitLevel IN ('TERRITORY','STATEOP')
  UNION ALL
  SELECT s.HierUnitID, s.UnitLevel, s.UnitName, s.ParentUnitID, h.StateCode FROM SalesHierarchy s JOIN h ON s.ParentUnitID = h.HierUnitID WHERE s.UnitLevel NOT IN ('TERRITORY','STATEOP'))
SELECT * FROM h;

CREATE VIEW v_customer_county AS
SELECT c.CustomerID, zc.CountyFIPS, zc.ResidentialRatio
FROM Customer c JOIN ZipCounty zc ON zc.Zip = c.ResidenceZip
WHERE zc.ResidentialRatio = (SELECT MAX(z2.ResidentialRatio) FROM ZipCounty z2 WHERE z2.Zip = c.ResidenceZip);

CREATE VIEW v_county_profile AS
SELECT g.CountyFIPS, g.StateCode, g.CountyName, m.MeasureCode, m.MeasureName, cm.PeriodYear, cm.MeasureValue, m.Unit, ds.Publisher
FROM GeoCounty g JOIN CountyMeasure cm ON cm.CountyFIPS = g.CountyFIPS JOIN Measure m ON m.MeasureCode = cm.MeasureCode JOIN DataSource ds ON ds.SourceCode = m.SourceCode;

CREATE VIEW p1_ProductPlan AS
SELECT s.LineOfBusiness, p.SeriesName, p.PlanName, p.PlanKind, p.Description, p.RatebookLocationCode
FROM ProductPlan p JOIN ProductSeries s ON s.SeriesName = p.SeriesName;

CREATE VIEW p1_Contract AS
SELECT ContractNumber, LineOfBusiness, SeriesName, PlanName, AccountID, AppSignDate, IssueDate, ActivityStatus, BillingMethod, PaymentToken FROM Contract;

CREATE VIEW p1_ContractBenefit AS
SELECT b.ContractNumber, b.BenefitSeq, s.LineOfBusiness, b.SeriesName, b.PlanName, b.WritingCompanyCode, b.WritingNumber, b.WritingSitCode, b.AddedDate, b.BenefitStatus
FROM ContractBenefit b JOIN ProductSeries s ON s.SeriesName = b.SeriesName;

CREATE VIEW p1_ContractPremium AS
SELECT cp.ContractNumber, cp.BenefitSeq, cp.PremiumCode, cp.ModalPremium, c.BillingMode, cp.StartDate, cp.EndDate
FROM ContractPremium cp JOIN Contract c ON c.ContractNumber = cp.ContractNumber;

CREATE VIEW p1_ProductionCredit AS
SELECT pc.ContractNumber, pc.BenefitSeq, pc.PremiumCode, pc.AssociateID, u.HierUnitID, pc.ProductionCreditSplitPercentage
FROM ProductionCredit pc JOIN BenefitProductionUnit u ON u.ContractNumber = pc.ContractNumber AND u.BenefitSeq = pc.BenefitSeq AND u.AssociateID = pc.AssociateID;

CREATE VIEW p1_Premium_MgmtContract AS
SELECT pm.ContractNumber, pm.BenefitSeq, pm.PremiumCode, pm.CompanyCode, pm.WritingNumber, pm.SitCode, bc.CommissionRate, bc.CommissionSplitPct
FROM Premium_MgmtContract pm JOIN BenefitCommission bc ON bc.ContractNumber = pm.ContractNumber AND bc.BenefitSeq = pm.BenefitSeq
  AND bc.CompanyCode = pm.CompanyCode AND bc.WritingNumber = pm.WritingNumber AND bc.SitCode = pm.SitCode;

CREATE VIEW p1_CommissionBeneficiary AS
SELECT b.AssociateID, b.CustomerID, b.StartDate, b.SharePct, t.Reason
FROM CommissionBeneficiary b JOIN CommissionTransfer t ON t.AssociateID = b.AssociateID AND t.StartDate = b.StartDate;

CREATE VIEW p1_Account_Associate AS
SELECT aa.AccountID, aa.CompanyCode, aa.WritingNumber, aa.SitCode, aa.AssociateRole, aa.StartDate, aa.EndDate, s.LastServiceDate
FROM Account_Associate aa JOIN AccountService s ON s.AccountID = aa.AccountID AND s.CompanyCode = aa.CompanyCode AND s.WritingNumber = aa.WritingNumber AND s.SitCode = aa.SitCode;

-- P4. Selective materialization: summary tables refreshed by procedures and events
CREATE TABLE mv_county_features (
    CountyFIPS CHAR(5) NOT NULL, AsOfYear SMALLINT NOT NULL,
    PLACES_CHD DECIMAL(12,4), PLACES_DIABETES DECIMAL(12,4), PLACES_CANCER DECIMAL(12,4), PLACES_HIGHCHOL DECIMAL(12,4),
    PLACES_OBESITY DECIMAL(12,4), PLACES_COPD DECIMAL(12,4), PLACES_BPHIGH DECIMAL(12,4), PLACES_SMOKING DECIMAL(12,4),
    PLACES_BINGE DECIMAL(12,4), PLACES_LPA DECIMAL(12,4), PLACES_SLEEP DECIMAL(12,4), PLACES_DEPRESSION DECIMAL(12,4),
    CHR_AGE65 DECIMAL(12,4), CHR_RURAL DECIMAL(12,4), CHR_INCOME DECIMAL(12,4), CHR_CHILD_POVERTY DECIMAL(12,4),
    CHR_UNINSURED DECIMAL(12,4), CHR_PM25 DECIMAL(12,4), CHR_FOOD_ENV DECIMAL(12,4), CHR_FOOD_INSECURE DECIMAL(12,4),
    CHR_EXERCISE_ACCESS DECIMAL(12,4),
    RefreshedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_mv_county_features PRIMARY KEY (CountyFIPS)
);

CREATE TABLE mv_account_portfolio (
    AccountID INTEGER NOT NULL, AccountName VARCHAR(60) NOT NULL, TotalPolicyCount INTEGER NOT NULL, AnnualizedPremium DECIMAL(14,2) NOT NULL,
    RefreshedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_mv_account_portfolio PRIMARY KEY (AccountID)
);

CREATE TABLE mv_current_rate (
    SeriesName VARCHAR(20) NOT NULL, PlanName VARCHAR(30) NOT NULL, CountyFIPS CHAR(5) NOT NULL,
    RateAdjID INTEGER NOT NULL, Factor DECIMAL(6,4) NOT NULL, EffectiveDate DATE NOT NULL,
    RefreshedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_mv_current_rate PRIMARY KEY (SeriesName, PlanName, CountyFIPS)
);

-- Triggers: controlled redundancy (O6, N1, N10), routing periods (N7), consent (governance)
CREATE TRIGGER trg_base_benefit_plan BEFORE INSERT ON ContractBenefit FOR EACH ROW
WHEN NEW.BenefitSeq = 1 AND NOT EXISTS (SELECT 1 FROM Contract c WHERE c.ContractNumber = NEW.ContractNumber AND c.SeriesName = NEW.SeriesName AND c.PlanName = NEW.PlanName)
BEGIN SELECT RAISE(ABORT, 'Base benefit plan must equal the contract plan (O6)'); END;

CREATE TRIGGER trg_contract_lob BEFORE INSERT ON Contract FOR EACH ROW
WHEN NOT EXISTS (SELECT 1 FROM ProductSeries s WHERE s.SeriesName = NEW.SeriesName AND s.LineOfBusiness = NEW.LineOfBusiness)
BEGIN SELECT RAISE(ABORT, 'Contract line of business must equal the line of its product series (N1)'); END;

CREATE TRIGGER trg_contract_lob_upd BEFORE UPDATE ON Contract FOR EACH ROW
WHEN NOT EXISTS (SELECT 1 FROM ProductSeries s WHERE s.SeriesName = NEW.SeriesName AND s.LineOfBusiness = NEW.LineOfBusiness)
BEGIN SELECT RAISE(ABORT, 'Contract line of business must equal the line of its product series (N1)'); END;

CREATE TRIGGER trg_acctbill_no_overlap BEFORE INSERT ON Account_BillingAccount FOR EACH ROW
WHEN EXISTS (SELECT 1 FROM Account_BillingAccount x WHERE x.AccountID = NEW.AccountID AND x.LineOfBusiness = NEW.LineOfBusiness AND x.EmployeeClass = NEW.EmployeeClass AND x.StartDate < COALESCE(NEW.EndDate, '9999-12-31') AND COALESCE(x.EndDate, '9999-12-31') > NEW.StartDate)
BEGIN SELECT RAISE(ABORT, 'Billing routing period overlaps an existing routing for this account, line and class (N7)'); END;

CREATE TRIGGER trg_unit_level BEFORE INSERT ON SalesHierarchy FOR EACH ROW
WHEN (NEW.ParentUnitID IS NULL AND NEW.UnitLevel <> 'TERRITORY') OR (NEW.ParentUnitID IS NOT NULL AND CASE NEW.UnitLevel WHEN 'TERRITORY' THEN 1 WHEN 'STATEOP' THEN 2 WHEN 'DIVISION' THEN 3 WHEN 'REGION' THEN 4 WHEN 'DISTRICT' THEN 5 END <> (SELECT CASE p.UnitLevel WHEN 'TERRITORY' THEN 1 WHEN 'STATEOP' THEN 2 WHEN 'DIVISION' THEN 3 WHEN 'REGION' THEN 4 WHEN 'DISTRICT' THEN 5 END + 1 FROM SalesHierarchy p WHERE p.HierUnitID = NEW.ParentUnitID))
BEGIN SELECT RAISE(ABORT, 'A sales unit must sit exactly one level below its parent (N10)'); END;

CREATE TRIGGER trg_wellness_consent BEFORE INSERT ON CustomerFactorObservation FOR EACH ROW
WHEN NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'WELLNESS_DATA' AND k.GrantedAt <= NEW.ObservedWeek AND (k.RevokedAt IS NULL OR k.RevokedAt > NEW.ObservedWeek))
BEGIN SELECT RAISE(ABORT, 'No active WELLNESS_DATA consent for this customer'); END;

CREATE TRIGGER trg_health_consent BEFORE INSERT ON CustomerCondition FOR EACH ROW
WHEN NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'HEALTH_HISTORY' AND k.RevokedAt IS NULL)
BEGIN SELECT RAISE(ABORT, 'No active HEALTH_HISTORY consent for this customer'); END;

