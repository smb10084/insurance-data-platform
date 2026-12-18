-- Project Part II - Optimized logical schema (hybrid structured + unstructured)
-- Target: MySQL 8.0 / InnoDB (Azure Database for MySQL Flexible Server)
-- 49 tables (26 from Part I as optimized, 23 new), 80 relationships, 6 views, 3 triggers. Generated from model2.py.

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- [Group Master / Flex Accounts] Strong entity - Part I table (optimized)
CREATE TABLE Company (
    CompanyCode                      CHAR(3)        NOT NULL,  -- COL = Columbus company, NYC = New York company.
    CompanyName                      VARCHAR(60)    NOT NULL,  -- Legal name.
    LegacyCompanyNo                  VARCHAR(10)   ,  -- Company number in legacy systems.
    CONSTRAINT pk_Company PRIMARY KEY (CompanyCode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Group Master / Flex Accounts] Strong entity - Part I table (optimized)
CREATE TABLE Account (
    AccountID                        INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key (amendment A1); the blueprint's logical key is kept as the alter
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
    CONSTRAINT pk_Account PRIMARY KEY (AccountID),
    CONSTRAINT ak_Account_logical UNIQUE (CompanyCode, AccountName, LocationAddress1, LocationCity, LocationState, LocationZip)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Group Master / Flex Accounts] Associative entity - Part I table (optimized)
CREATE TABLE AccountRelation (
    AccountID                        INTEGER        NOT NULL,  -- Member / child account.
    RelatedAccountID                 INTEGER        NOT NULL,  -- Master / related account.
    RelationshipType                 VARCHAR(12)    NOT NULL,  -- GM_MASTER, FLEX_MASTER, PARTICIPANT.
    StartDate                        DATE           NOT NULL,  -- Relationship start (RelationTypeDate).
    EndDate                          DATE          ,  -- Relationship end.
    CONSTRAINT pk_AccountRelation PRIMARY KEY (AccountID, RelatedAccountID, RelationshipType, StartDate)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Group Master / Flex Accounts] Weak entity - Part I table (optimized)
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
    CONSTRAINT pk_AccountAlias PRIMARY KEY (AliasSource, AliasID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Group Master / Flex Accounts] Strong entity - Part I table (optimized)
CREATE TABLE BillingAccount (
    BillingAccountID                 INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key (A1).
    BAcctName                        VARCHAR(60)    NOT NULL,  -- Bill-to name.
    BillingAddress1                  VARCHAR(60)    NOT NULL,  -- Bill-to address / PO box.
    BillingCity                      VARCHAR(40)    NOT NULL,  -- City.
    BillingState                     CHAR(2)        NOT NULL,  -- State.
    BillingZip                       VARCHAR(10)    NOT NULL,  -- ZIP.
    BillingFrequency                 VARCHAR(10)    NOT NULL,  -- MONTHLY, SEMIMONTHLY, WEEKLY.
    OnlineBillingFlag                TINYINT(1)     NOT NULL,  -- Invoices delivered online.
    CONSTRAINT pk_BillingAccount PRIMARY KEY (BillingAccountID),
    CONSTRAINT ak_BillingAccount_logical UNIQUE (BAcctName, BillingAddress1, BillingZip)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Group Master / Flex Accounts] Associative entity - Part I table (optimized)
CREATE TABLE Account_BillingAccount (
    AccountID                        INTEGER        NOT NULL,  -- Account.
    BillingAccountID                 INTEGER        NOT NULL,  -- Bill-to.
    LineOfBusiness                   VARCHAR(4)     NOT NULL,  -- FSA, LIFE, AH (amendment A3).
    EmployeeClass                    VARCHAR(8)     NOT NULL,  -- ALL, SALARIED, HOURLY (amendment A3).
    StartDate                        DATE           NOT NULL,  -- Effective from.
    EndDate                          DATE          ,  -- Effective to.
    CONSTRAINT pk_Account_BillingAccount PRIMARY KEY (AccountID, BillingAccountID, LineOfBusiness, EmployeeClass),
    CHECK (LineOfBusiness IN ('FSA','LIFE','AH')),
    CHECK (EmployeeClass IN ('ALL','SALARIED','HOURLY'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Group Master / Flex Accounts] Strong entity - Part I table (optimized)
CREATE TABLE AccountAdmin (
    AdminID                          INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key (A1).
    AdminLastName                    VARCHAR(40)    NOT NULL,  -- Last name.
    AdminFirstName                   VARCHAR(40)    NOT NULL,  -- First name.
    Phone                            VARCHAR(20)   ,  -- Phone.
    EMailAddress                     VARCHAR(80)   ,  -- E-mail.
    Specialty                        VARCHAR(10)   ,  -- FSA, LIFE, AH, GENERAL.
    CONSTRAINT pk_AccountAdmin PRIMARY KEY (AdminID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Group Master / Flex Accounts] Associative entity - Part I table (optimized)
CREATE TABLE Acct_AcctAdmin (
    AccountID                        INTEGER        NOT NULL,  -- Account.
    AdminID                          INTEGER        NOT NULL,  -- Administrator.
    AdminRole                        VARCHAR(6)     NOT NULL,  -- FSA, LIFE, AH, ALL.
    StartDate                        DATE           NOT NULL,  -- Start.
    EndDate                          DATE          ,  -- End.
    CONSTRAINT pk_Acct_AcctAdmin PRIMARY KEY (AccountID, AdminID, AdminRole)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Group Master / Flex Accounts] Associative entity - Part I table (optimized)
CREATE TABLE Account_Member (
    AccountID                        INTEGER        NOT NULL,  -- Employer account.
    CustomerID                       INTEGER        NOT NULL,  -- Employee (customer).
    StartDate                        DATE           NOT NULL,  -- Employment start.
    EndDate                          DATE          ,  -- Employment end.
    EmploymentType                   VARCHAR(10)    NOT NULL,  -- PRIMARY or SECONDARY (moonlighting).
    EmployeeClass                    VARCHAR(8)     NOT NULL,  -- SALARIED or HOURLY.
    CONSTRAINT pk_Account_Member PRIMARY KEY (AccountID, CustomerID, StartDate),
    CHECK (EndDate IS NULL OR EndDate >= StartDate)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Customer Information] Strong entity - Part I table (optimized)
CREATE TABLE Customer (
    CustomerID                       INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key (A1); replaces Last/First/MI/Suffix/DOB.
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
    CHECK ((PartyType='PERSON' AND CustLastName IS NOT NULL AND CustDOB IS NOT NULL) OR (PartyType<>'PERSON' AND PartyName IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Customer Information] Associative entity - Part I table (optimized)
CREATE TABLE CustomerRelation (
    CustomerID                       INTEGER        NOT NULL,  -- From party.
    RelatedCustomerID                INTEGER        NOT NULL,  -- To party.
    RelationToCustomer               VARCHAR(10)    NOT NULL,  -- SPOUSE, PARENT_OF, GRANTOR_OF (trust).
    StartDate                        DATE           NOT NULL,  -- Start.
    EndDate                          DATE          ,  -- End.
    CONSTRAINT pk_CustomerRelation PRIMARY KEY (CustomerID, RelatedCustomerID, RelationToCustomer)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Customer Information] Associative entity - Part I table (optimized)
CREATE TABLE CommissionBeneficiary (
    AssociateID                      INTEGER        NOT NULL,  -- Associate whose commissions are bequeathed.
    CustomerID                       INTEGER        NOT NULL,  -- Heir (a customer).
    StartDate                        DATE           NOT NULL,  -- Effective date (date of death / probate).
    SharePct                         DECIMAL(5,2)   NOT NULL,  -- Share of commissions; per associate and date totals 100.
    Reason                           VARCHAR(10)    NOT NULL,  -- BEQUEST, ASSIGNMENT.
    CONSTRAINT pk_CommissionBeneficiary PRIMARY KEY (AssociateID, CustomerID, StartDate),
    CHECK (SharePct > 0 AND SharePct <= 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Agent / Associate Information] Strong entity - Part I table (optimized)
CREATE TABLE Associate (
    AssociateID                      INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key (A1); replaces Last/First/MI/Suffix/DOB.
    AssocLastName                    VARCHAR(40)    NOT NULL,  -- Last name.
    AssocFirstName                   VARCHAR(40)    NOT NULL,  -- First name.
    AssocDOB                         DATE          ,  -- Date of birth.
    NationalInsuranceID              VARCHAR(12)   ,  -- National Producer Number.
    AssocStatus                      VARCHAR(10)    NOT NULL,  -- ACTIVE, TERMINATED, DECEASED.
    StatusDate                       DATE          ,  -- Date of last status change.
    TenureDate                       DATE          ,  -- Start of tenure.
    CONSTRAINT pk_Associate PRIMARY KEY (AssociateID),
    CONSTRAINT ak_Associate_NationalInsuranceID UNIQUE (NationalInsuranceID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Agent / Associate Information] Associative entity - Part I table (optimized)
CREATE TABLE AssocRelation (
    AssociateID                      INTEGER        NOT NULL,  -- Associate.
    RelatedAssociateID               INTEGER        NOT NULL,  -- Related associate.
    RelationType                     VARCHAR(12)    NOT NULL,  -- RECRUITED_BY, BROKER_FOR.
    RelationTypeDate                 DATE           NOT NULL,  -- Start.
    RelationTypeStopDate             DATE          ,  -- End.
    CONSTRAINT pk_AssocRelation PRIMARY KEY (AssociateID, RelatedAssociateID, RelationType)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Agent / Associate Information] Strong entity - Part I table (optimized)
CREATE TABLE WritingNumber (
    CompanyCode                      CHAR(3)        NOT NULL,  -- Company.
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- Writing number.
    AssociateID                      INTEGER        NOT NULL,  -- Associate who holds it.
    LicenseState                     CHAR(2)        NOT NULL,  -- State license under which the writing number was granted.
    IssueDate                        DATE           NOT NULL,  -- Issued.
    CONSTRAINT pk_WritingNumber PRIMARY KEY (CompanyCode, WritingNumber)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Agent / Associate Information] Weak entity - Part I table (optimized)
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
    CHECK (Level IN ('AS','DSC','RSC','SSC','TD'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Agent / Associate Information] Strong entity - Part I table (optimized)
CREATE TABLE SalesHierarchy (
    HierUnitID                       INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key.
    UnitLevel                        VARCHAR(10)    NOT NULL,  -- TERRITORY, STATEOP, DIVISION, REGION, DISTRICT.
    UnitName                         VARCHAR(40)    NOT NULL,  -- e.g. Southeast, Georgia, North GA, Atlanta Metro.
    ParentUnitID                     INTEGER       ,  -- Parent unit (NULL for territories).
    StateCode                        CHAR(2)       ,  -- Only on STATEOP rows; descendants inherit it through v_sales_hierarchy (recurs
    CoordinatorID                    INTEGER       ,  -- Associate who coordinates the unit (DSC, RSC, SSC, TD).
    StartDate                        DATE           NOT NULL,  -- Effective from.
    EndDate                          DATE          ,  -- Effective to.
    CONSTRAINT pk_SalesHierarchy PRIMARY KEY (HierUnitID),
    CHECK (UnitLevel IN ('TERRITORY','STATEOP','DIVISION','REGION','DISTRICT')),
    CHECK ((UnitLevel = 'STATEOP' AND StateCode IS NOT NULL) OR (UnitLevel <> 'STATEOP' AND StateCode IS NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Agent / Associate Information] Associative entity - Part I table (optimized)
CREATE TABLE Account_Associate (
    AccountID                        INTEGER        NOT NULL,  -- Account.
    CompanyCode                      CHAR(3)        NOT NULL,  -- SitCode company.
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- SitCode writing number.
    SitCode                          VARCHAR(2)     NOT NULL,  -- SitCode.
    AssociateRole                    VARCHAR(10)    NOT NULL,  -- ORIG_SERV, SERVICING, ASSISTING, BROKER.
    StartDate                        DATE           NOT NULL,  -- Start.
    EndDate                          DATE          ,  -- End.
    LastServiceDate                  DATE          ,  -- Last service call.
    CONSTRAINT pk_Account_Associate PRIMARY KEY (AccountID, CompanyCode, WritingNumber, SitCode, AssociateRole)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Agent / Associate Information] Associative entity - Part I table (optimized)
CREATE TABLE ProductionCredit (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Premium's contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Premium's benefit.
    PremiumCode                      VARCHAR(4)     NOT NULL,  -- Premium.
    AssociateID                      INTEGER        NOT NULL,  -- Associate credited.
    HierUnitID                       INTEGER        NOT NULL,  -- District (home geography) credited at time of sale.
    ProductionCreditSplitPercentage  DECIMAL(5,2)   NOT NULL,  -- Split; per premium totals 100.
    CONSTRAINT pk_ProductionCredit PRIMARY KEY (ContractNumber, BenefitSeq, PremiumCode, AssociateID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Ratebook] Strong entity - Part I table (optimized)
CREATE TABLE ProductPlan (
    LineOfBusiness                   VARCHAR(4)     NOT NULL,  -- LIFE, AH, FSA.
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Product series.
    PlanName                         VARCHAR(30)    NOT NULL,  -- Plan or rider name.
    PlanKind                         VARCHAR(5)     NOT NULL,  -- BASE or RIDER.
    Description                      VARCHAR(80)   ,  -- Description.
    RatebookLocationCode             VARCHAR(6)    ,  -- Rate table.
    CONSTRAINT pk_ProductPlan PRIMARY KEY (LineOfBusiness, SeriesName, PlanName)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Contracts / Flex Agreements] Strong entity - Part I table (optimized)
CREATE TABLE Contract (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Policy number.
    LineOfBusiness                   VARCHAR(4)     NOT NULL,  -- Base plan.
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Base plan.
    PlanName                         VARCHAR(30)    NOT NULL,  -- Base plan.
    AccountID                        INTEGER       ,  -- Payroll account (NULL for direct-billed policies).
    AppSignDate                      DATE           NOT NULL,  -- Application signed.
    IssueDate                        DATE           NOT NULL,  -- Issued.
    ActivityStatus                   VARCHAR(10)    NOT NULL,  -- INFORCE, LAPSED, TERMINATED.
    BillingMethod                    VARCHAR(10)    NOT NULL,  -- PAYROLL, DIRECT, BANKDRAFT.
    PaymentToken                     VARCHAR(40)   ,  -- Gateway token for card/bank draft (A6: replaces CreditCardNo, BankingAccountNu
    CONSTRAINT pk_Contract PRIMARY KEY (ContractNumber)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Contracts / Flex Agreements] Weak entity - Part I table (optimized)
CREATE TABLE ContractBenefit (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Sequence within contract (A5).
    LineOfBusiness                   VARCHAR(4)     NOT NULL,  -- Plan or rider.
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Plan or rider.
    PlanName                         VARCHAR(30)    NOT NULL,  -- Plan or rider.
    WritingCompanyCode               CHAR(3)        NOT NULL,  -- SitCode that sold the benefit (A5).
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- SitCode that sold the benefit (A5).
    WritingSitCode                   VARCHAR(2)     NOT NULL,  -- SitCode that sold the benefit (A5).
    AddedDate                        DATE           NOT NULL,  -- Date the benefit was added.
    BenefitStatus                    VARCHAR(10)    NOT NULL,  -- ACTIVE, TERMINATED.
    CONSTRAINT pk_ContractBenefit PRIMARY KEY (ContractNumber, BenefitSeq)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Contracts / Flex Agreements] Weak entity - Part I table (optimized)
CREATE TABLE ContractPremium (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Benefit.
    PremiumCode                      VARCHAR(4)     NOT NULL,  -- Premium code.
    ModalPremium                     DECIMAL(12,2)  NOT NULL,  -- Premium per billing mode.
    BillingMode                      VARCHAR(8)     NOT NULL,  -- MONTHLY, WEEKLY.
    StartDate                        DATE           NOT NULL,  -- Effective.
    EndDate                          DATE          ,  -- End.
    CONSTRAINT pk_ContractPremium PRIMARY KEY (ContractNumber, BenefitSeq, PremiumCode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Contracts / Flex Agreements] Associative entity - Part I table (optimized)
CREATE TABLE ContractingPartyInRole (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    CustomerID                       INTEGER        NOT NULL,  -- Party.
    ContractingRole                  VARCHAR(8)     NOT NULL,  -- OWNER, PAYER, INSURED.
    StartDate                        DATE           NOT NULL,  -- Start.
    EndDate                          DATE          ,  -- End.
    CONSTRAINT pk_ContractingPartyInRole PRIMARY KEY (ContractNumber, CustomerID, ContractingRole),
    CHECK (ContractingRole IN ('OWNER','PAYER','INSURED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Contracts / Flex Agreements] Associative entity - Part I table (optimized)
CREATE TABLE BenefitForBenefitingParty (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Benefit.
    CustomerID                       INTEGER        NOT NULL,  -- Party.
    PartyRole                        VARCHAR(11)    NOT NULL,  -- COVERED or BENEFICIARY.
    StartDate                        DATE           NOT NULL,  -- Start.
    CONSTRAINT pk_BenefitForBenefitingParty PRIMARY KEY (ContractNumber, BenefitSeq, CustomerID, PartyRole),
    CHECK (PartyRole IN ('COVERED','BENEFICIARY'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Contracts / Flex Agreements] Associative entity - Part I table (optimized)
CREATE TABLE Premium_MgmtContract (
    ContractNumber                   VARCHAR(12)    NOT NULL,  -- Premium's contract.
    BenefitSeq                       INTEGER        NOT NULL,  -- Premium's benefit.
    PremiumCode                      VARCHAR(4)     NOT NULL,  -- Premium.
    CompanyCode                      CHAR(3)        NOT NULL,  -- Writing SitCode.
    WritingNumber                    VARCHAR(10)    NOT NULL,  -- Writing SitCode.
    SitCode                          VARCHAR(2)     NOT NULL,  -- Writing SitCode.
    CommissionRate                   DECIMAL(5,2)   NOT NULL,  -- Rate for the writing associate.
    CommissionSplitPct               DECIMAL(5,2)   NOT NULL,  -- Split when premiums are shared; per premium totals 100.
    CONSTRAINT pk_Premium_MgmtContract PRIMARY KEY (ContractNumber, BenefitSeq, PremiumCode, CompanyCode, WritingNumber, SitCode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Agent / Associate Information] Weak entity - NEW in Part II
CREATE TABLE License (
    AssociateID                      INTEGER        NOT NULL,  -- Licensed associate.
    LicenseState                     CHAR(2)        NOT NULL,  -- State DOI that issued the license.
    LicenseNumber                    VARCHAR(20)    NOT NULL,  -- State license number.
    LicenseIssueDate                 DATE           NOT NULL,  -- License issued.
    ExpirationDate                   DATE          ,  -- License expires.
    CONSTRAINT pk_License PRIMARY KEY (AssociateID, LicenseState),
    CONSTRAINT ak_License_LicenseNumber UNIQUE (LicenseNumber)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Geography (conformed dimension)] Strong entity - NEW in Part II
CREATE TABLE GeoCounty (
    CountyFIPS                       CHAR(5)        NOT NULL,  -- 5-digit state+county FIPS code.
    StateCode                        CHAR(2)        NOT NULL,  -- USPS state code.
    CountyName                       VARCHAR(60)    NOT NULL,  -- County name.
    Population                       INTEGER       ,  -- Total population (CDC PLACES).
    CONSTRAINT pk_GeoCounty PRIMARY KEY (CountyFIPS)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Geography (conformed dimension)] Strong entity - NEW in Part II
CREATE TABLE GeoZip (
    Zip                              CHAR(5)        NOT NULL,  -- ZIP code.
    PrimaryCity                      VARCHAR(40)    NOT NULL,  -- USPS preferred city.
    StateCode                        CHAR(2)        NOT NULL,  -- State.
    CONSTRAINT pk_GeoZip PRIMARY KEY (Zip)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Geography (conformed dimension)] Associative entity - NEW in Part II
CREATE TABLE ZipCounty (
    Zip                              CHAR(5)        NOT NULL,  -- ZIP.
    CountyFIPS                       CHAR(5)        NOT NULL,  -- County.
    ResidentialRatio                 DECIMAL(6,4)   NOT NULL,  -- Share of the ZIP's residential addresses in the county (sums to 1 per ZIP).
    CONSTRAINT pk_ZipCounty PRIMARY KEY (Zip, CountyFIPS)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Health Knowledge & Measures] Strong entity - NEW in Part II
CREATE TABLE ChronicCondition (
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- CARDIOVASCULAR, DIABETES, CANCER, HYPERLIPIDEMIA, OBESITY, CHRONIC_RESP.
    ConditionName                    VARCHAR(60)    NOT NULL,  -- Display name.
    ICD10Range                       VARCHAR(20)   ,  -- Indicative ICD-10 range.
    CONSTRAINT pk_ChronicCondition PRIMARY KEY (ConditionCode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Health Knowledge & Measures] Strong entity - NEW in Part II
CREATE TABLE RiskFactor (
    FactorCode                       VARCHAR(16)    NOT NULL,  -- e.g. SMOKING, PHYS_INACTIVITY, SHORT_SLEEP, AGE65, RURAL, PM25.
    FactorName                       VARCHAR(60)    NOT NULL,  -- Display name.
    FactorClass                      VARCHAR(16)    NOT NULL,  -- CHANGEABLE, UNCHANGEABLE, HARD_TO_CHANGE, SOCIAL_ENVIRON.
    CONSTRAINT pk_RiskFactor PRIMARY KEY (FactorCode),
    CHECK (FactorClass IN ('CHANGEABLE','UNCHANGEABLE','HARD_TO_CHANGE','SOCIAL_ENVIRON'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Health Knowledge & Measures] Associative entity - NEW in Part II
CREATE TABLE ConditionRiskFactor (
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- Condition.
    FactorCode                       VARCHAR(16)    NOT NULL,  -- Factor.
    Direction                        SMALLINT       NOT NULL,  -- +1 raises risk, -1 lowers risk.
    Weight                           DECIMAL(4,2)   NOT NULL,  -- Relative weight in the baseline index (0-1).
    CONSTRAINT pk_ConditionRiskFactor PRIMARY KEY (ConditionCode, FactorCode)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Health Knowledge & Measures] Strong entity - NEW in Part II
CREATE TABLE Measure (
    MeasureCode                      VARCHAR(24)    NOT NULL,  -- e.g. PLACES_DIABETES, CHR_PCT_AGE65.
    MeasureName                      VARCHAR(80)    NOT NULL,  -- Display name.
    Unit                             VARCHAR(16)    NOT NULL,  -- PERCENT, USD, UG_M3, YEARS, INDEX.
    ConditionCode                    VARCHAR(14)   ,  -- Set when the measure is a condition prevalence.
    FactorCode                       VARCHAR(16)   ,  -- Set when the measure quantifies a risk factor.
    SourceCode                       VARCHAR(12)    NOT NULL,  -- Publishing data source.
    CONSTRAINT pk_Measure PRIMARY KEY (MeasureCode),
    CHECK (ConditionCode IS NULL OR FactorCode IS NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Health Knowledge & Measures] Associative entity - NEW in Part II
CREATE TABLE CountyMeasure (
    CountyFIPS                       CHAR(5)        NOT NULL,  -- County.
    MeasureCode                      VARCHAR(24)    NOT NULL,  -- Measure.
    PeriodYear                       SMALLINT       NOT NULL,  -- Data year (survey year).
    MeasureValue                     DECIMAL(12,4)  NOT NULL,  -- Value in the measure's unit.
    AssetID                          INTEGER        NOT NULL,  -- Lake asset the value was loaded from (lineage).
    CONSTRAINT pk_CountyMeasure PRIMARY KEY (CountyFIPS, MeasureCode, PeriodYear)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Data Lake Metadata & Governance] Strong entity - NEW in Part II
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Data Lake Metadata & Governance] Strong entity - NEW in Part II
CREATE TABLE DataAsset (
    AssetID                          INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key.
    SourceCode                       VARCHAR(12)    NOT NULL,  -- Producer.
    Zone                             VARCHAR(6)     NOT NULL,  -- BRONZE (raw), SILVER (conformed), GOLD (curated).
    StorageURI                       VARCHAR(255)   NOT NULL,  -- abfss://<zone>@<account>.dfs.core.windows.net/... path.
    FileFormat                       VARCHAR(8)     NOT NULL,  -- CSV, JSONL, TXT, JSON, PARQUET.
    IngestedAt                       TIMESTAMP      NOT NULL,  -- Load time.
    RecordCount                      INTEGER       ,  -- Rows / documents.
    ByteSize                         INTEGER       ,  -- Size.
    ContentSHA256                    CHAR(64)       NOT NULL,  -- Integrity hash.
    SchemaJSON                       JSON          ,  -- Inferred schema (schema-on-read).
    CONSTRAINT pk_DataAsset PRIMARY KEY (AssetID),
    CONSTRAINT ak_DataAsset_StorageURI UNIQUE (StorageURI),
    CHECK (Zone IN ('BRONZE','SILVER','GOLD'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Data Lake Metadata & Governance] Associative entity - NEW in Part II
CREATE TABLE AssetLineage (
    InputAssetID                     INTEGER        NOT NULL,  -- Asset read.
    OutputAssetID                    INTEGER        NOT NULL,  -- Asset written.
    TransformName                    VARCHAR(40)    NOT NULL,  -- Pipeline step (e.g. bronze_to_silver_places).
    CONSTRAINT pk_AssetLineage PRIMARY KEY (InputAssetID, OutputAssetID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Data Lake Metadata & Governance] Weak entity - NEW in Part II
CREATE TABLE DataQualityResult (
    AssetID                          INTEGER        NOT NULL,  -- Asset checked.
    RuleName                         VARCHAR(40)    NOT NULL,  -- e.g. completeness_fips, range_prevalence_0_100.
    CheckedAt                        TIMESTAMP      NOT NULL,  -- Run time.
    Passed                           TINYINT(1)     NOT NULL,  -- Result.
    FailedRecords                    INTEGER        NOT NULL,  -- Records violating the rule.
    CONSTRAINT pk_DataQualityResult PRIMARY KEY (AssetID, RuleName, CheckedAt)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Unstructured & Semi-structured Data] Strong entity - NEW in Part II
CREATE TABLE Document (
    DocumentID                       INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key.
    DocType                          VARCHAR(12)    NOT NULL,  -- APS (physician statement), UW_NOTE, LITERATURE, WEARABLE.
    AssetID                          INTEGER        NOT NULL,  -- Lake asset that holds the document.
    StorageURI                       VARCHAR(255)   NOT NULL,  -- Object path in the lake.
    MimeType                         VARCHAR(40)    NOT NULL,  -- text/plain, application/json, application/pdf.
    ContentSHA256                    CHAR(64)       NOT NULL,  -- Integrity hash.
    DocumentDate                     DATE           NOT NULL,  -- Date written / collected.
    Classification                   VARCHAR(12)    NOT NULL,  -- PUBLIC, CONFIDENTIAL, PHI.
    MetadataJSON                     JSON          ,  -- Source-specific metadata (e.g. PMID, MeSH terms, device id).
    PMID                             VARCHAR(12) GENERATED ALWAYS AS (JSON_UNQUOTE(JSON_EXTRACT(MetadataJSON, '$.pmid'))) STORED,  -- Promoted JSON field (O1)
    CONSTRAINT pk_Document PRIMARY KEY (DocumentID),
    CONSTRAINT ak_Document_StorageURI UNIQUE (StorageURI),
    CHECK (DocType IN ('APS','UW_NOTE','LITERATURE','WEARABLE')),
    CHECK (Classification IN ('PUBLIC','CONFIDENTIAL','PHI'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Unstructured & Semi-structured Data] Associative entity - NEW in Part II
CREATE TABLE CustomerDocument (
    CustomerID                       INTEGER        NOT NULL,  -- Customer.
    DocumentID                       INTEGER        NOT NULL,  -- Document.
    LinkRole                         VARCHAR(12)    NOT NULL,  -- UNDERWRITING, CLAIM, WELLNESS.
    CONSTRAINT pk_CustomerDocument PRIMARY KEY (CustomerID, DocumentID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Unstructured & Semi-structured Data] Associative entity - NEW in Part II
CREATE TABLE DocumentCondition (
    DocumentID                       INTEGER        NOT NULL,  -- Document.
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- Condition mentioned.
    Method                           VARCHAR(8)     NOT NULL,  -- KEYWORD, NLP, MESH, MANUAL.
    Negated                          TINYINT(1)     NOT NULL,  -- TRUE for 'denies diabetes'.
    Confidence                       DECIMAL(4,3)   NOT NULL,  -- 0-1.
    CONSTRAINT pk_DocumentCondition PRIMARY KEY (DocumentID, ConditionCode, Method)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Unstructured & Semi-structured Data] Weak entity - NEW in Part II
CREATE TABLE CustomerConsent (
    CustomerID                       INTEGER        NOT NULL,  -- Customer.
    ConsentType                      VARCHAR(14)    NOT NULL,  -- HEALTH_HISTORY, WELLNESS_DATA.
    GrantedAt                        TIMESTAMP      NOT NULL,  -- When granted.
    RevokedAt                        TIMESTAMP     ,  -- When revoked.
    CONSTRAINT pk_CustomerConsent PRIMARY KEY (CustomerID, ConsentType, GrantedAt),
    CHECK (ConsentType IN ('HEALTH_HISTORY','WELLNESS_DATA'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Unstructured & Semi-structured Data] Associative entity - NEW in Part II
CREATE TABLE CustomerCondition (
    CustomerID                       INTEGER        NOT NULL,  -- Customer.
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- Condition.
    Source                           VARCHAR(10)    NOT NULL,  -- DECLARED, APS.
    FirstRecorded                    DATE           NOT NULL,  -- Date first recorded.
    EvidenceDocumentID               INTEGER       ,  -- Supporting document.
    CONSTRAINT pk_CustomerCondition PRIMARY KEY (CustomerID, ConditionCode, Source)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Unstructured & Semi-structured Data] Weak entity - NEW in Part II
CREATE TABLE CustomerFactorObservation (
    CustomerID                       INTEGER        NOT NULL,  -- Customer.
    FactorCode                       VARCHAR(16)    NOT NULL,  -- Factor.
    ObservedWeek                     DATE           NOT NULL,  -- Week start.
    ObservedValue                    DECIMAL(10,2)  NOT NULL,  -- Weekly average.
    SourceDocumentID                 INTEGER        NOT NULL,  -- Wearable feed document.
    CONSTRAINT pk_CustomerFactorObservation PRIMARY KEY (CustomerID, FactorCode, ObservedWeek)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Analytics Feedback (Insight to Decision)] Strong entity - NEW in Part II
CREATE TABLE ModelVersion (
    ModelID                          INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key.
    ModelName                        VARCHAR(40)    NOT NULL,  -- e.g. county_chronic_risk_index.
    Version                          VARCHAR(10)    NOT NULL,  -- Semantic version.
    Algorithm                        VARCHAR(80)    NOT NULL,  -- e.g. weighted z-score index (baseline), LightGBM.
    TrainingAssetID                  INTEGER        NOT NULL,  -- Gold asset used to build the model (lineage).
    TrainedAt                        TIMESTAMP      NOT NULL,  -- Build time.
    Status                           VARCHAR(10)    NOT NULL,  -- CANDIDATE, APPROVED, RETIRED.
    MetricsJSON                      JSON          ,  -- Validation metrics, fairness checks.
    CONSTRAINT pk_ModelVersion PRIMARY KEY (ModelID),
    CONSTRAINT ak_ModelVersion UNIQUE (ModelName, Version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Analytics Feedback (Insight to Decision)] Associative entity - NEW in Part II
CREATE TABLE CountyRiskScore (
    CountyFIPS                       CHAR(5)        NOT NULL,  -- County.
    ConditionCode                    VARCHAR(14)    NOT NULL,  -- Condition.
    ModelID                          INTEGER        NOT NULL,  -- Model version.
    AsOfDate                         DATE           NOT NULL,  -- Scoring date.
    RiskIndex                        DECIMAL(8,4)   NOT NULL,  -- Standardized index (0 = average of counties in scope).
    PercentileRank                   DECIMAL(5,4)   NOT NULL,  -- 0-1 rank among counties.
    CONSTRAINT pk_CountyRiskScore PRIMARY KEY (CountyFIPS, ConditionCode, ModelID, AsOfDate)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Analytics Feedback (Insight to Decision)] Strong entity - NEW in Part II
CREATE TABLE RateAdjustment (
    RateAdjID                        INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key.
    LineOfBusiness                   VARCHAR(4)     NOT NULL,  -- Ratebook plan.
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
    CHECK (Status <> 'APPROVED' OR ApprovedBy IS NOT NULL)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- [Analytics Feedback (Insight to Decision)] Strong entity - NEW in Part II
CREATE TABLE Quote (
    QuoteID                          INTEGER        NOT NULL AUTO_INCREMENT,  -- Surrogate key.
    CustomerID                       INTEGER       ,  -- Customer (NULL for an anonymous prospect).
    LineOfBusiness                   VARCHAR(4)     NOT NULL,  -- Plan quoted.
    SeriesName                       VARCHAR(20)    NOT NULL,  -- Plan quoted.
    PlanName                         VARCHAR(30)    NOT NULL,  -- Plan quoted.
    CountyFIPS                       CHAR(5)        NOT NULL,  -- Rating area.
    QuotedAt                         TIMESTAMP      NOT NULL,  -- Quote time.
    BaseModalPremium                 DECIMAL(12,2)  NOT NULL,  -- Ratebook base premium.
    RateAdjID                        INTEGER       ,  -- Geographic factor applied.
    QuotedModalPremium               DECIMAL(12,2)  NOT NULL,  -- Base x factor (stored: the quote is a legal offer at that time).
    Status                           VARCHAR(10)    NOT NULL,  -- OFFERED, ACCEPTED, EXPIRED.
    CONSTRAINT pk_Quote PRIMARY KEY (QuoteID),
    CHECK (QuotedModalPremium > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Foreign keys (after all tables, so recursive and forward references work)
ALTER TABLE Account ADD CONSTRAINT fk_Account_0 FOREIGN KEY (CompanyCode) REFERENCES Company (CompanyCode);
ALTER TABLE AccountRelation ADD CONSTRAINT fk_AccountRelation_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID);
ALTER TABLE AccountRelation ADD CONSTRAINT fk_AccountRelation_1 FOREIGN KEY (RelatedAccountID) REFERENCES Account (AccountID);
ALTER TABLE AccountAlias ADD CONSTRAINT fk_AccountAlias_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID);
ALTER TABLE Account_BillingAccount ADD CONSTRAINT fk_Account_BillingAccount_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID);
ALTER TABLE Account_BillingAccount ADD CONSTRAINT fk_Account_BillingAccount_1 FOREIGN KEY (BillingAccountID) REFERENCES BillingAccount (BillingAccountID);
ALTER TABLE Acct_AcctAdmin ADD CONSTRAINT fk_Acct_AcctAdmin_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID);
ALTER TABLE Acct_AcctAdmin ADD CONSTRAINT fk_Acct_AcctAdmin_1 FOREIGN KEY (AdminID) REFERENCES AccountAdmin (AdminID);
ALTER TABLE Account_Member ADD CONSTRAINT fk_Account_Member_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID);
ALTER TABLE Account_Member ADD CONSTRAINT fk_Account_Member_1 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE Customer ADD CONSTRAINT fk_Customer_0 FOREIGN KEY (ResidenceZip) REFERENCES GeoZip (Zip);
ALTER TABLE CustomerRelation ADD CONSTRAINT fk_CustomerRelation_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE CustomerRelation ADD CONSTRAINT fk_CustomerRelation_1 FOREIGN KEY (RelatedCustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE CommissionBeneficiary ADD CONSTRAINT fk_CommissionBeneficiary_0 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID);
ALTER TABLE CommissionBeneficiary ADD CONSTRAINT fk_CommissionBeneficiary_1 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE AssocRelation ADD CONSTRAINT fk_AssocRelation_0 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID);
ALTER TABLE AssocRelation ADD CONSTRAINT fk_AssocRelation_1 FOREIGN KEY (RelatedAssociateID) REFERENCES Associate (AssociateID);
ALTER TABLE WritingNumber ADD CONSTRAINT fk_WritingNumber_0 FOREIGN KEY (CompanyCode) REFERENCES Company (CompanyCode);
ALTER TABLE WritingNumber ADD CONSTRAINT fk_WritingNumber_1 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID);
ALTER TABLE WritingNumber ADD CONSTRAINT fk_WritingNumber_2 FOREIGN KEY (AssociateID, LicenseState) REFERENCES License (AssociateID, LicenseState);
ALTER TABLE ManagerContract ADD CONSTRAINT fk_ManagerContract_0 FOREIGN KEY (CompanyCode, WritingNumber) REFERENCES WritingNumber (CompanyCode, WritingNumber);
ALTER TABLE ManagerContract ADD CONSTRAINT fk_ManagerContract_1 FOREIGN KEY (ParentCompanyCode, ParentWritingNumber, ParentSitCode) REFERENCES ManagerContract (CompanyCode, WritingNumber, SitCode);
ALTER TABLE ManagerContract ADD CONSTRAINT fk_ManagerContract_2 FOREIGN KEY (HierUnitID) REFERENCES SalesHierarchy (HierUnitID);
ALTER TABLE SalesHierarchy ADD CONSTRAINT fk_SalesHierarchy_0 FOREIGN KEY (ParentUnitID) REFERENCES SalesHierarchy (HierUnitID);
ALTER TABLE SalesHierarchy ADD CONSTRAINT fk_SalesHierarchy_1 FOREIGN KEY (CoordinatorID) REFERENCES Associate (AssociateID);
ALTER TABLE Account_Associate ADD CONSTRAINT fk_Account_Associate_0 FOREIGN KEY (AccountID) REFERENCES Account (AccountID);
ALTER TABLE Account_Associate ADD CONSTRAINT fk_Account_Associate_1 FOREIGN KEY (CompanyCode, WritingNumber, SitCode) REFERENCES ManagerContract (CompanyCode, WritingNumber, SitCode);
ALTER TABLE ProductionCredit ADD CONSTRAINT fk_ProductionCredit_0 FOREIGN KEY (ContractNumber, BenefitSeq, PremiumCode) REFERENCES ContractPremium (ContractNumber, BenefitSeq, PremiumCode);
ALTER TABLE ProductionCredit ADD CONSTRAINT fk_ProductionCredit_1 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID);
ALTER TABLE ProductionCredit ADD CONSTRAINT fk_ProductionCredit_2 FOREIGN KEY (HierUnitID) REFERENCES SalesHierarchy (HierUnitID);
ALTER TABLE Contract ADD CONSTRAINT fk_Contract_0 FOREIGN KEY (LineOfBusiness, SeriesName, PlanName) REFERENCES ProductPlan (LineOfBusiness, SeriesName, PlanName);
ALTER TABLE Contract ADD CONSTRAINT fk_Contract_1 FOREIGN KEY (AccountID) REFERENCES Account (AccountID);
ALTER TABLE ContractBenefit ADD CONSTRAINT fk_ContractBenefit_0 FOREIGN KEY (ContractNumber) REFERENCES Contract (ContractNumber);
ALTER TABLE ContractBenefit ADD CONSTRAINT fk_ContractBenefit_1 FOREIGN KEY (LineOfBusiness, SeriesName, PlanName) REFERENCES ProductPlan (LineOfBusiness, SeriesName, PlanName);
ALTER TABLE ContractBenefit ADD CONSTRAINT fk_ContractBenefit_2 FOREIGN KEY (WritingCompanyCode, WritingNumber, WritingSitCode) REFERENCES ManagerContract (CompanyCode, WritingNumber, SitCode);
ALTER TABLE ContractPremium ADD CONSTRAINT fk_ContractPremium_0 FOREIGN KEY (ContractNumber, BenefitSeq) REFERENCES ContractBenefit (ContractNumber, BenefitSeq);
ALTER TABLE ContractingPartyInRole ADD CONSTRAINT fk_ContractingPartyInRole_0 FOREIGN KEY (ContractNumber) REFERENCES Contract (ContractNumber);
ALTER TABLE ContractingPartyInRole ADD CONSTRAINT fk_ContractingPartyInRole_1 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE BenefitForBenefitingParty ADD CONSTRAINT fk_BenefitForBenefitingParty_0 FOREIGN KEY (ContractNumber, BenefitSeq) REFERENCES ContractBenefit (ContractNumber, BenefitSeq);
ALTER TABLE BenefitForBenefitingParty ADD CONSTRAINT fk_BenefitForBenefitingParty_1 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE Premium_MgmtContract ADD CONSTRAINT fk_Premium_MgmtContract_0 FOREIGN KEY (ContractNumber, BenefitSeq, PremiumCode) REFERENCES ContractPremium (ContractNumber, BenefitSeq, PremiumCode);
ALTER TABLE Premium_MgmtContract ADD CONSTRAINT fk_Premium_MgmtContract_1 FOREIGN KEY (CompanyCode, WritingNumber, SitCode) REFERENCES ManagerContract (CompanyCode, WritingNumber, SitCode);
ALTER TABLE License ADD CONSTRAINT fk_License_0 FOREIGN KEY (AssociateID) REFERENCES Associate (AssociateID);
ALTER TABLE ZipCounty ADD CONSTRAINT fk_ZipCounty_0 FOREIGN KEY (Zip) REFERENCES GeoZip (Zip);
ALTER TABLE ZipCounty ADD CONSTRAINT fk_ZipCounty_1 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS);
ALTER TABLE ConditionRiskFactor ADD CONSTRAINT fk_ConditionRiskFactor_0 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode);
ALTER TABLE ConditionRiskFactor ADD CONSTRAINT fk_ConditionRiskFactor_1 FOREIGN KEY (FactorCode) REFERENCES RiskFactor (FactorCode);
ALTER TABLE Measure ADD CONSTRAINT fk_Measure_0 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode);
ALTER TABLE Measure ADD CONSTRAINT fk_Measure_1 FOREIGN KEY (FactorCode) REFERENCES RiskFactor (FactorCode);
ALTER TABLE Measure ADD CONSTRAINT fk_Measure_2 FOREIGN KEY (SourceCode) REFERENCES DataSource (SourceCode);
ALTER TABLE CountyMeasure ADD CONSTRAINT fk_CountyMeasure_0 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS);
ALTER TABLE CountyMeasure ADD CONSTRAINT fk_CountyMeasure_1 FOREIGN KEY (MeasureCode) REFERENCES Measure (MeasureCode);
ALTER TABLE CountyMeasure ADD CONSTRAINT fk_CountyMeasure_2 FOREIGN KEY (AssetID) REFERENCES DataAsset (AssetID);
ALTER TABLE DataAsset ADD CONSTRAINT fk_DataAsset_0 FOREIGN KEY (SourceCode) REFERENCES DataSource (SourceCode);
ALTER TABLE AssetLineage ADD CONSTRAINT fk_AssetLineage_0 FOREIGN KEY (InputAssetID) REFERENCES DataAsset (AssetID);
ALTER TABLE AssetLineage ADD CONSTRAINT fk_AssetLineage_1 FOREIGN KEY (OutputAssetID) REFERENCES DataAsset (AssetID);
ALTER TABLE DataQualityResult ADD CONSTRAINT fk_DataQualityResult_0 FOREIGN KEY (AssetID) REFERENCES DataAsset (AssetID);
ALTER TABLE Document ADD CONSTRAINT fk_Document_0 FOREIGN KEY (AssetID) REFERENCES DataAsset (AssetID);
ALTER TABLE CustomerDocument ADD CONSTRAINT fk_CustomerDocument_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE CustomerDocument ADD CONSTRAINT fk_CustomerDocument_1 FOREIGN KEY (DocumentID) REFERENCES Document (DocumentID);
ALTER TABLE DocumentCondition ADD CONSTRAINT fk_DocumentCondition_0 FOREIGN KEY (DocumentID) REFERENCES Document (DocumentID);
ALTER TABLE DocumentCondition ADD CONSTRAINT fk_DocumentCondition_1 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode);
ALTER TABLE CustomerConsent ADD CONSTRAINT fk_CustomerConsent_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE CustomerCondition ADD CONSTRAINT fk_CustomerCondition_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE CustomerCondition ADD CONSTRAINT fk_CustomerCondition_1 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode);
ALTER TABLE CustomerCondition ADD CONSTRAINT fk_CustomerCondition_2 FOREIGN KEY (EvidenceDocumentID) REFERENCES Document (DocumentID);
ALTER TABLE CustomerFactorObservation ADD CONSTRAINT fk_CustomerFactorObservation_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE CustomerFactorObservation ADD CONSTRAINT fk_CustomerFactorObservation_1 FOREIGN KEY (FactorCode) REFERENCES RiskFactor (FactorCode);
ALTER TABLE CustomerFactorObservation ADD CONSTRAINT fk_CustomerFactorObservation_2 FOREIGN KEY (SourceDocumentID) REFERENCES Document (DocumentID);
ALTER TABLE ModelVersion ADD CONSTRAINT fk_ModelVersion_0 FOREIGN KEY (TrainingAssetID) REFERENCES DataAsset (AssetID);
ALTER TABLE CountyRiskScore ADD CONSTRAINT fk_CountyRiskScore_0 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS);
ALTER TABLE CountyRiskScore ADD CONSTRAINT fk_CountyRiskScore_1 FOREIGN KEY (ConditionCode) REFERENCES ChronicCondition (ConditionCode);
ALTER TABLE CountyRiskScore ADD CONSTRAINT fk_CountyRiskScore_2 FOREIGN KEY (ModelID) REFERENCES ModelVersion (ModelID);
ALTER TABLE RateAdjustment ADD CONSTRAINT fk_RateAdjustment_0 FOREIGN KEY (LineOfBusiness, SeriesName, PlanName) REFERENCES ProductPlan (LineOfBusiness, SeriesName, PlanName);
ALTER TABLE RateAdjustment ADD CONSTRAINT fk_RateAdjustment_1 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS);
ALTER TABLE RateAdjustment ADD CONSTRAINT fk_RateAdjustment_2 FOREIGN KEY (ModelID) REFERENCES ModelVersion (ModelID);
ALTER TABLE Quote ADD CONSTRAINT fk_Quote_0 FOREIGN KEY (CustomerID) REFERENCES Customer (CustomerID);
ALTER TABLE Quote ADD CONSTRAINT fk_Quote_1 FOREIGN KEY (LineOfBusiness, SeriesName, PlanName) REFERENCES ProductPlan (LineOfBusiness, SeriesName, PlanName);
ALTER TABLE Quote ADD CONSTRAINT fk_Quote_2 FOREIGN KEY (CountyFIPS) REFERENCES GeoCounty (CountyFIPS);
ALTER TABLE Quote ADD CONSTRAINT fk_Quote_3 FOREIGN KEY (RateAdjID) REFERENCES RateAdjustment (RateAdjID);

-- Secondary indexes for the main access paths (O9)
CREATE INDEX ix_CountyMeasure_MeasureCode_PeriodYear ON CountyMeasure (MeasureCode, PeriodYear);
CREATE INDEX ix_CountyRiskScore_ConditionCode_AsOfDate ON CountyRiskScore (ConditionCode, AsOfDate);
CREATE INDEX ix_Quote_CustomerID_QuotedAt ON Quote (CustomerID, QuotedAt);
CREATE INDEX ix_Document_DocType_DocumentDate ON Document (DocType, DocumentDate);
CREATE INDEX ix_ContractingPartyInRole_CustomerID_ContractingRole ON ContractingPartyInRole (CustomerID, ContractingRole);
CREATE INDEX ix_Account_Member_CustomerID_StartDate ON Account_Member (CustomerID, StartDate);
CREATE INDEX ix_RateAdjustment_LineOfBusiness_SeriesName_PlanName_Count ON RateAdjustment (LineOfBusiness, SeriesName, PlanName, CountyFIPS, EffectiveDate);
CREATE INDEX ix_Document_PMID ON Document (PMID);

-- Views replacing derived attributes (O3b, O3c) and exposing hybrid data
CREATE VIEW v_contract_premium AS
SELECT c.ContractNumber, c.AccountID, c.LineOfBusiness,
  SUM(CASE cp.BillingMode WHEN 'WEEKLY' THEN cp.ModalPremium*52 WHEN 'SEMIMONTH' THEN cp.ModalPremium*24 ELSE cp.ModalPremium*12 END) AS AnnualizedPremium
FROM Contract c JOIN ContractPremium cp ON cp.ContractNumber = c.ContractNumber
WHERE cp.EndDate IS NULL GROUP BY c.ContractNumber, c.AccountID, c.LineOfBusiness;

CREATE VIEW v_account_portfolio AS
SELECT a.AccountID, a.AccountName, COUNT(v.ContractNumber) AS TotalPolicyCount, COALESCE(SUM(v.AnnualizedPremium),0) AS AnnualizedPremium
FROM Account a LEFT JOIN v_contract_premium v ON v.AccountID = a.AccountID GROUP BY a.AccountID, a.AccountName;

CREATE VIEW v_commission AS
SELECT pm.ContractNumber, pm.BenefitSeq, pm.PremiumCode, pm.CompanyCode, pm.WritingNumber, pm.SitCode,
  ROUND(cp.ModalPremium * pm.CommissionRate/100 * pm.CommissionSplitPct/100, 2) AS CommissionAmount
FROM Premium_MgmtContract pm JOIN ContractPremium cp ON cp.ContractNumber = pm.ContractNumber AND cp.BenefitSeq = pm.BenefitSeq AND cp.PremiumCode = pm.PremiumCode;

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

-- Triggers: controlled redundancy (O6) and consent enforcement (governance)
DELIMITER $$
CREATE TRIGGER trg_base_benefit_plan BEFORE INSERT ON ContractBenefit FOR EACH ROW
BEGIN
  IF NEW.BenefitSeq = 1 AND NOT EXISTS (SELECT 1 FROM Contract c WHERE c.ContractNumber = NEW.ContractNumber
       AND c.LineOfBusiness = NEW.LineOfBusiness AND c.SeriesName = NEW.SeriesName AND c.PlanName = NEW.PlanName) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Base benefit plan must equal the contract plan (O6)';
  END IF;
END $$

CREATE TRIGGER trg_wellness_consent BEFORE INSERT ON CustomerFactorObservation FOR EACH ROW
BEGIN
  IF NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'WELLNESS_DATA'
       AND k.GrantedAt <= NEW.ObservedWeek AND (k.RevokedAt IS NULL OR k.RevokedAt > NEW.ObservedWeek)) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No active WELLNESS_DATA consent for this customer';
  END IF;
END $$

CREATE TRIGGER trg_health_consent BEFORE INSERT ON CustomerCondition FOR EACH ROW
BEGIN
  IF NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'HEALTH_HISTORY' AND k.RevokedAt IS NULL) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No active HEALTH_HISTORY consent for this customer';
  END IF;
END $$

DELIMITER ;
SET FOREIGN_KEY_CHECKS = 1;
