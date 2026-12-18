-- Run after seed_data_p3_mysql.sql. Every row must show OK; the last line summarizes.
SELECT check_name, expected, actual, IF(expected = actual, 'OK', 'MISMATCH') AS status FROM (
  SELECT 'rows Company' AS check_name, 2 AS expected, (SELECT COUNT(*) FROM Company) AS actual
  UNION ALL SELECT 'rows Account' AS check_name, 14 AS expected, (SELECT COUNT(*) FROM Account) AS actual
  UNION ALL SELECT 'rows AccountRelation' AS check_name, 4 AS expected, (SELECT COUNT(*) FROM AccountRelation) AS actual
  UNION ALL SELECT 'rows AccountAlias' AS check_name, 4 AS expected, (SELECT COUNT(*) FROM AccountAlias) AS actual
  UNION ALL SELECT 'rows BillingAccount' AS check_name, 4 AS expected, (SELECT COUNT(*) FROM BillingAccount) AS actual
  UNION ALL SELECT 'rows Account_BillingAccount' AS check_name, 12 AS expected, (SELECT COUNT(*) FROM Account_BillingAccount) AS actual
  UNION ALL SELECT 'rows AccountAdmin' AS check_name, 3 AS expected, (SELECT COUNT(*) FROM AccountAdmin) AS actual
  UNION ALL SELECT 'rows Acct_AcctAdmin' AS check_name, 5 AS expected, (SELECT COUNT(*) FROM Acct_AcctAdmin) AS actual
  UNION ALL SELECT 'rows Account_Member' AS check_name, 7 AS expected, (SELECT COUNT(*) FROM Account_Member) AS actual
  UNION ALL SELECT 'rows Customer' AS check_name, 13 AS expected, (SELECT COUNT(*) FROM Customer) AS actual
  UNION ALL SELECT 'rows CustomerRelation' AS check_name, 8 AS expected, (SELECT COUNT(*) FROM CustomerRelation) AS actual
  UNION ALL SELECT 'rows CommissionBeneficiary' AS check_name, 3 AS expected, (SELECT COUNT(*) FROM CommissionBeneficiary) AS actual
  UNION ALL SELECT 'rows Associate' AS check_name, 14 AS expected, (SELECT COUNT(*) FROM Associate) AS actual
  UNION ALL SELECT 'rows AssocRelation' AS check_name, 2 AS expected, (SELECT COUNT(*) FROM AssocRelation) AS actual
  UNION ALL SELECT 'rows WritingNumber' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM WritingNumber) AS actual
  UNION ALL SELECT 'rows ManagerContract' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM ManagerContract) AS actual
  UNION ALL SELECT 'rows SalesHierarchy' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM SalesHierarchy) AS actual
  UNION ALL SELECT 'rows Account_Associate' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM Account_Associate) AS actual
  UNION ALL SELECT 'rows ProductionCredit' AS check_name, 11 AS expected, (SELECT COUNT(*) FROM ProductionCredit) AS actual
  UNION ALL SELECT 'rows ProductPlan' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM ProductPlan) AS actual
  UNION ALL SELECT 'rows Contract' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM Contract) AS actual
  UNION ALL SELECT 'rows ContractBenefit' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM ContractBenefit) AS actual
  UNION ALL SELECT 'rows ContractPremium' AS check_name, 11 AS expected, (SELECT COUNT(*) FROM ContractPremium) AS actual
  UNION ALL SELECT 'rows ContractingPartyInRole' AS check_name, 17 AS expected, (SELECT COUNT(*) FROM ContractingPartyInRole) AS actual
  UNION ALL SELECT 'rows BenefitForBenefitingParty' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM BenefitForBenefitingParty) AS actual
  UNION ALL SELECT 'rows Premium_MgmtContract' AS check_name, 11 AS expected, (SELECT COUNT(*) FROM Premium_MgmtContract) AS actual
  UNION ALL SELECT 'rows License' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM License) AS actual
  UNION ALL SELECT 'rows GeoCounty' AS check_name, 376 AS expected, (SELECT COUNT(*) FROM GeoCounty) AS actual
  UNION ALL SELECT 'rows GeoZip' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM GeoZip) AS actual
  UNION ALL SELECT 'rows ZipCounty' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM ZipCounty) AS actual
  UNION ALL SELECT 'rows ChronicCondition' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM ChronicCondition) AS actual
  UNION ALL SELECT 'rows RiskFactor' AS check_name, 16 AS expected, (SELECT COUNT(*) FROM RiskFactor) AS actual
  UNION ALL SELECT 'rows ConditionRiskFactor' AS check_name, 24 AS expected, (SELECT COUNT(*) FROM ConditionRiskFactor) AS actual
  UNION ALL SELECT 'rows Measure' AS check_name, 24 AS expected, (SELECT COUNT(*) FROM Measure) AS actual
  UNION ALL SELECT 'rows CountyMeasure' AS check_name, 9004 AS expected, (SELECT COUNT(*) FROM CountyMeasure) AS actual
  UNION ALL SELECT 'rows DataSource' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM DataSource) AS actual
  UNION ALL SELECT 'rows DataAsset' AS check_name, 20 AS expected, (SELECT COUNT(*) FROM DataAsset) AS actual
  UNION ALL SELECT 'rows AssetLineage' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM AssetLineage) AS actual
  UNION ALL SELECT 'rows DataQualityResult' AS check_name, 17 AS expected, (SELECT COUNT(*) FROM DataQualityResult) AS actual
  UNION ALL SELECT 'rows Document' AS check_name, 36 AS expected, (SELECT COUNT(*) FROM Document) AS actual
  UNION ALL SELECT 'rows CustomerDocument' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM CustomerDocument) AS actual
  UNION ALL SELECT 'rows DocumentCondition' AS check_name, 45 AS expected, (SELECT COUNT(*) FROM DocumentCondition) AS actual
  UNION ALL SELECT 'rows CustomerConsent' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM CustomerConsent) AS actual
  UNION ALL SELECT 'rows CustomerCondition' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM CustomerCondition) AS actual
  UNION ALL SELECT 'rows CustomerFactorObservation' AS check_name, 12 AS expected, (SELECT COUNT(*) FROM CustomerFactorObservation) AS actual
  UNION ALL SELECT 'rows ModelVersion' AS check_name, 2 AS expected, (SELECT COUNT(*) FROM ModelVersion) AS actual
  UNION ALL SELECT 'rows CountyRiskScore' AS check_name, 4512 AS expected, (SELECT COUNT(*) FROM CountyRiskScore) AS actual
  UNION ALL SELECT 'rows RateAdjustment' AS check_name, 752 AS expected, (SELECT COUNT(*) FROM RateAdjustment) AS actual
  UNION ALL SELECT 'rows Quote' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM Quote) AS actual
  UNION ALL SELECT 'rows ProductSeries' AS check_name, 3 AS expected, (SELECT COUNT(*) FROM ProductSeries) AS actual
  UNION ALL SELECT 'rows BenefitProductionUnit' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM BenefitProductionUnit) AS actual
  UNION ALL SELECT 'rows BenefitCommission' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM BenefitCommission) AS actual
  UNION ALL SELECT 'rows CommissionTransfer' AS check_name, 2 AS expected, (SELECT COUNT(*) FROM CommissionTransfer) AS actual
  UNION ALL SELECT 'rows AccountService' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM AccountService) AS actual
  UNION ALL SELECT 'rows ModelFeature' AS check_name, 24 AS expected, (SELECT COUNT(*) FROM ModelFeature) AS actual
  UNION ALL SELECT 'rows ModelFairnessResult' AS check_name, 36 AS expected, (SELECT COUNT(*) FROM ModelFairnessResult) AS actual
  UNION ALL SELECT 'orphans Account(CompanyCode) -> Company', 0, (SELECT COUNT(*) FROM Account c WHERE c.CompanyCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Company p WHERE c.CompanyCode = p.CompanyCode))
  UNION ALL SELECT 'orphans AccountRelation(AccountID) -> Account', 0, (SELECT COUNT(*) FROM AccountRelation c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans AccountRelation(RelatedAccountID) -> Account', 0, (SELECT COUNT(*) FROM AccountRelation c WHERE c.RelatedAccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.RelatedAccountID = p.AccountID))
  UNION ALL SELECT 'orphans AccountAlias(AccountID) -> Account', 0, (SELECT COUNT(*) FROM AccountAlias c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans Account_BillingAccount(AccountID) -> Account', 0, (SELECT COUNT(*) FROM Account_BillingAccount c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans Account_BillingAccount(BillingAccountID) -> BillingAccount', 0, (SELECT COUNT(*) FROM Account_BillingAccount c WHERE c.BillingAccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM BillingAccount p WHERE c.BillingAccountID = p.BillingAccountID))
  UNION ALL SELECT 'orphans Acct_AcctAdmin(AccountID) -> Account', 0, (SELECT COUNT(*) FROM Acct_AcctAdmin c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans Acct_AcctAdmin(AdminID) -> AccountAdmin', 0, (SELECT COUNT(*) FROM Acct_AcctAdmin c WHERE c.AdminID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM AccountAdmin p WHERE c.AdminID = p.AdminID))
  UNION ALL SELECT 'orphans Account_Member(AccountID) -> Account', 0, (SELECT COUNT(*) FROM Account_Member c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans Account_Member(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM Account_Member c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerRelation(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerRelation c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerRelation(RelatedCustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerRelation c WHERE c.RelatedCustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.RelatedCustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CommissionBeneficiary(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM CommissionBeneficiary c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans CommissionBeneficiary(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CommissionBeneficiary c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans AssocRelation(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM AssocRelation c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans AssocRelation(RelatedAssociateID) -> Associate', 0, (SELECT COUNT(*) FROM AssocRelation c WHERE c.RelatedAssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.RelatedAssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans WritingNumber(CompanyCode) -> Company', 0, (SELECT COUNT(*) FROM WritingNumber c WHERE c.CompanyCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Company p WHERE c.CompanyCode = p.CompanyCode))
  UNION ALL SELECT 'orphans WritingNumber(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM WritingNumber c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans ManagerContract(CompanyCode,WritingNumber) -> WritingNumber', 0, (SELECT COUNT(*) FROM ManagerContract c WHERE c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND NOT EXISTS (SELECT 1 FROM WritingNumber p WHERE c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber))
  UNION ALL SELECT 'orphans ManagerContract(ParentCompanyCode,ParentWritingNumber,ParentSitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM ManagerContract c WHERE c.ParentCompanyCode IS NOT NULL AND c.ParentWritingNumber IS NOT NULL AND c.ParentSitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.ParentCompanyCode = p.CompanyCode AND c.ParentWritingNumber = p.WritingNumber AND c.ParentSitCode = p.SitCode))
  UNION ALL SELECT 'orphans ManagerContract(HierUnitID) -> SalesHierarchy', 0, (SELECT COUNT(*) FROM ManagerContract c WHERE c.HierUnitID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM SalesHierarchy p WHERE c.HierUnitID = p.HierUnitID))
  UNION ALL SELECT 'orphans SalesHierarchy(ParentUnitID) -> SalesHierarchy', 0, (SELECT COUNT(*) FROM SalesHierarchy c WHERE c.ParentUnitID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM SalesHierarchy p WHERE c.ParentUnitID = p.HierUnitID))
  UNION ALL SELECT 'orphans SalesHierarchy(CoordinatorID) -> Associate', 0, (SELECT COUNT(*) FROM SalesHierarchy c WHERE c.CoordinatorID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.CoordinatorID = p.AssociateID))
  UNION ALL SELECT 'orphans ProductionCredit(ContractNumber,BenefitSeq,PremiumCode) -> ContractPremium', 0, (SELECT COUNT(*) FROM ProductionCredit c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND c.PremiumCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractPremium p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq AND c.PremiumCode = p.PremiumCode))
  UNION ALL SELECT 'orphans ProductionCredit(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM ProductionCredit c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans Contract(AccountID) -> Account', 0, (SELECT COUNT(*) FROM Contract c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans ContractBenefit(ContractNumber) -> Contract', 0, (SELECT COUNT(*) FROM ContractBenefit c WHERE c.ContractNumber IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Contract p WHERE c.ContractNumber = p.ContractNumber))
  UNION ALL SELECT 'orphans ContractBenefit(WritingCompanyCode,WritingNumber,WritingSitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM ContractBenefit c WHERE c.WritingCompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.WritingSitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.WritingCompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.WritingSitCode = p.SitCode))
  UNION ALL SELECT 'orphans ContractPremium(ContractNumber,BenefitSeq) -> ContractBenefit', 0, (SELECT COUNT(*) FROM ContractPremium c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractBenefit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq))
  UNION ALL SELECT 'orphans ContractingPartyInRole(ContractNumber) -> Contract', 0, (SELECT COUNT(*) FROM ContractingPartyInRole c WHERE c.ContractNumber IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Contract p WHERE c.ContractNumber = p.ContractNumber))
  UNION ALL SELECT 'orphans ContractingPartyInRole(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM ContractingPartyInRole c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans BenefitForBenefitingParty(ContractNumber,BenefitSeq) -> ContractBenefit', 0, (SELECT COUNT(*) FROM BenefitForBenefitingParty c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractBenefit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq))
  UNION ALL SELECT 'orphans BenefitForBenefitingParty(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM BenefitForBenefitingParty c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans Premium_MgmtContract(ContractNumber,BenefitSeq,PremiumCode) -> ContractPremium', 0, (SELECT COUNT(*) FROM Premium_MgmtContract c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND c.PremiumCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractPremium p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq AND c.PremiumCode = p.PremiumCode))
  UNION ALL SELECT 'orphans Premium_MgmtContract(CompanyCode,WritingNumber,SitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM Premium_MgmtContract c WHERE c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans License(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM License c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans WritingNumber(AssociateID,LicenseState) -> License', 0, (SELECT COUNT(*) FROM WritingNumber c WHERE c.AssociateID IS NOT NULL AND c.LicenseState IS NOT NULL AND NOT EXISTS (SELECT 1 FROM License p WHERE c.AssociateID = p.AssociateID AND c.LicenseState = p.LicenseState))
  UNION ALL SELECT 'orphans ZipCounty(Zip) -> GeoZip', 0, (SELECT COUNT(*) FROM ZipCounty c WHERE c.Zip IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoZip p WHERE c.Zip = p.Zip))
  UNION ALL SELECT 'orphans ZipCounty(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM ZipCounty c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans Customer(ResidenceZip) -> GeoZip', 0, (SELECT COUNT(*) FROM Customer c WHERE c.ResidenceZip IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoZip p WHERE c.ResidenceZip = p.Zip))
  UNION ALL SELECT 'orphans ConditionRiskFactor(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM ConditionRiskFactor c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans ConditionRiskFactor(FactorCode) -> RiskFactor', 0, (SELECT COUNT(*) FROM ConditionRiskFactor c WHERE c.FactorCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM RiskFactor p WHERE c.FactorCode = p.FactorCode))
  UNION ALL SELECT 'orphans Measure(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM Measure c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans Measure(FactorCode) -> RiskFactor', 0, (SELECT COUNT(*) FROM Measure c WHERE c.FactorCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM RiskFactor p WHERE c.FactorCode = p.FactorCode))
  UNION ALL SELECT 'orphans CountyMeasure(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM CountyMeasure c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans CountyMeasure(MeasureCode) -> Measure', 0, (SELECT COUNT(*) FROM CountyMeasure c WHERE c.MeasureCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Measure p WHERE c.MeasureCode = p.MeasureCode))
  UNION ALL SELECT 'orphans DataAsset(SourceCode) -> DataSource', 0, (SELECT COUNT(*) FROM DataAsset c WHERE c.SourceCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataSource p WHERE c.SourceCode = p.SourceCode))
  UNION ALL SELECT 'orphans AssetLineage(InputAssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM AssetLineage c WHERE c.InputAssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.InputAssetID = p.AssetID))
  UNION ALL SELECT 'orphans AssetLineage(OutputAssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM AssetLineage c WHERE c.OutputAssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.OutputAssetID = p.AssetID))
  UNION ALL SELECT 'orphans DataQualityResult(AssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM DataQualityResult c WHERE c.AssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.AssetID = p.AssetID))
  UNION ALL SELECT 'orphans Measure(SourceCode) -> DataSource', 0, (SELECT COUNT(*) FROM Measure c WHERE c.SourceCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataSource p WHERE c.SourceCode = p.SourceCode))
  UNION ALL SELECT 'orphans CountyMeasure(AssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM CountyMeasure c WHERE c.AssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.AssetID = p.AssetID))
  UNION ALL SELECT 'orphans Document(AssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM Document c WHERE c.AssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.AssetID = p.AssetID))
  UNION ALL SELECT 'orphans CustomerDocument(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerDocument c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerDocument(DocumentID) -> Document', 0, (SELECT COUNT(*) FROM CustomerDocument c WHERE c.DocumentID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Document p WHERE c.DocumentID = p.DocumentID))
  UNION ALL SELECT 'orphans DocumentCondition(DocumentID) -> Document', 0, (SELECT COUNT(*) FROM DocumentCondition c WHERE c.DocumentID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Document p WHERE c.DocumentID = p.DocumentID))
  UNION ALL SELECT 'orphans DocumentCondition(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM DocumentCondition c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans CustomerConsent(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerConsent c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerCondition(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerCondition c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerCondition(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM CustomerCondition c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans CustomerCondition(EvidenceDocumentID) -> Document', 0, (SELECT COUNT(*) FROM CustomerCondition c WHERE c.EvidenceDocumentID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Document p WHERE c.EvidenceDocumentID = p.DocumentID))
  UNION ALL SELECT 'orphans CustomerFactorObservation(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerFactorObservation c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerFactorObservation(FactorCode) -> RiskFactor', 0, (SELECT COUNT(*) FROM CustomerFactorObservation c WHERE c.FactorCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM RiskFactor p WHERE c.FactorCode = p.FactorCode))
  UNION ALL SELECT 'orphans CustomerFactorObservation(SourceDocumentID) -> Document', 0, (SELECT COUNT(*) FROM CustomerFactorObservation c WHERE c.SourceDocumentID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Document p WHERE c.SourceDocumentID = p.DocumentID))
  UNION ALL SELECT 'orphans ModelVersion(TrainingAssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM ModelVersion c WHERE c.TrainingAssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.TrainingAssetID = p.AssetID))
  UNION ALL SELECT 'orphans CountyRiskScore(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM CountyRiskScore c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans CountyRiskScore(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM CountyRiskScore c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans CountyRiskScore(ModelID) -> ModelVersion', 0, (SELECT COUNT(*) FROM CountyRiskScore c WHERE c.ModelID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ModelVersion p WHERE c.ModelID = p.ModelID))
  UNION ALL SELECT 'orphans RateAdjustment(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM RateAdjustment c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans RateAdjustment(ModelID) -> ModelVersion', 0, (SELECT COUNT(*) FROM RateAdjustment c WHERE c.ModelID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ModelVersion p WHERE c.ModelID = p.ModelID))
  UNION ALL SELECT 'orphans Quote(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM Quote c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans Quote(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM Quote c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans Quote(RateAdjID) -> RateAdjustment', 0, (SELECT COUNT(*) FROM Quote c WHERE c.RateAdjID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM RateAdjustment p WHERE c.RateAdjID = p.RateAdjID))
  UNION ALL SELECT 'orphans ProductPlan(SeriesName) -> ProductSeries', 0, (SELECT COUNT(*) FROM ProductPlan c WHERE c.SeriesName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductSeries p WHERE c.SeriesName = p.SeriesName))
  UNION ALL SELECT 'orphans Contract(SeriesName,PlanName) -> ProductPlan', 0, (SELECT COUNT(*) FROM Contract c WHERE c.SeriesName IS NOT NULL AND c.PlanName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductPlan p WHERE c.SeriesName = p.SeriesName AND c.PlanName = p.PlanName))
  UNION ALL SELECT 'orphans ContractBenefit(SeriesName,PlanName) -> ProductPlan', 0, (SELECT COUNT(*) FROM ContractBenefit c WHERE c.SeriesName IS NOT NULL AND c.PlanName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductPlan p WHERE c.SeriesName = p.SeriesName AND c.PlanName = p.PlanName))
  UNION ALL SELECT 'orphans RateAdjustment(SeriesName,PlanName) -> ProductPlan', 0, (SELECT COUNT(*) FROM RateAdjustment c WHERE c.SeriesName IS NOT NULL AND c.PlanName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductPlan p WHERE c.SeriesName = p.SeriesName AND c.PlanName = p.PlanName))
  UNION ALL SELECT 'orphans Quote(SeriesName,PlanName) -> ProductPlan', 0, (SELECT COUNT(*) FROM Quote c WHERE c.SeriesName IS NOT NULL AND c.PlanName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductPlan p WHERE c.SeriesName = p.SeriesName AND c.PlanName = p.PlanName))
  UNION ALL SELECT 'orphans BenefitProductionUnit(ContractNumber,BenefitSeq) -> ContractBenefit', 0, (SELECT COUNT(*) FROM BenefitProductionUnit c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractBenefit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq))
  UNION ALL SELECT 'orphans BenefitProductionUnit(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM BenefitProductionUnit c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans BenefitProductionUnit(HierUnitID) -> SalesHierarchy', 0, (SELECT COUNT(*) FROM BenefitProductionUnit c WHERE c.HierUnitID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM SalesHierarchy p WHERE c.HierUnitID = p.HierUnitID))
  UNION ALL SELECT 'orphans ProductionCredit(ContractNumber,BenefitSeq,AssociateID) -> BenefitProductionUnit', 0, (SELECT COUNT(*) FROM ProductionCredit c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM BenefitProductionUnit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq AND c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans BenefitCommission(ContractNumber,BenefitSeq) -> ContractBenefit', 0, (SELECT COUNT(*) FROM BenefitCommission c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractBenefit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq))
  UNION ALL SELECT 'orphans BenefitCommission(CompanyCode,WritingNumber,SitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM BenefitCommission c WHERE c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans Premium_MgmtContract(ContractNumber,BenefitSeq,CompanyCode,WritingNumber,SitCode) -> BenefitCommission', 0, (SELECT COUNT(*) FROM Premium_MgmtContract c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM BenefitCommission p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq AND c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans CommissionTransfer(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM CommissionTransfer c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans CommissionBeneficiary(AssociateID,StartDate) -> CommissionTransfer', 0, (SELECT COUNT(*) FROM CommissionBeneficiary c WHERE c.AssociateID IS NOT NULL AND c.StartDate IS NOT NULL AND NOT EXISTS (SELECT 1 FROM CommissionTransfer p WHERE c.AssociateID = p.AssociateID AND c.StartDate = p.StartDate))
  UNION ALL SELECT 'orphans AccountService(AccountID) -> Account', 0, (SELECT COUNT(*) FROM AccountService c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans AccountService(CompanyCode,WritingNumber,SitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM AccountService c WHERE c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans Account_Associate(AccountID,CompanyCode,WritingNumber,SitCode) -> AccountService', 0, (SELECT COUNT(*) FROM Account_Associate c WHERE c.AccountID IS NOT NULL AND c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM AccountService p WHERE c.AccountID = p.AccountID AND c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans ModelFeature(ModelID) -> ModelVersion', 0, (SELECT COUNT(*) FROM ModelFeature c WHERE c.ModelID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ModelVersion p WHERE c.ModelID = p.ModelID))
  UNION ALL SELECT 'orphans ModelFeature(MeasureCode) -> Measure', 0, (SELECT COUNT(*) FROM ModelFeature c WHERE c.MeasureCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Measure p WHERE c.MeasureCode = p.MeasureCode))
  UNION ALL SELECT 'orphans ModelFairnessResult(ModelID) -> ModelVersion', 0, (SELECT COUNT(*) FROM ModelFairnessResult c WHERE c.ModelID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ModelVersion p WHERE c.ModelID = p.ModelID))
  UNION ALL SELECT 'orphans ModelFairnessResult(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM ModelFairnessResult c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'lossless p1_ProductPlan', 6, (SELECT COUNT(*) FROM p1_ProductPlan)
  UNION ALL SELECT 'lossless p1_Contract', 6, (SELECT COUNT(*) FROM p1_Contract)
  UNION ALL SELECT 'lossless p1_ContractBenefit', 9, (SELECT COUNT(*) FROM p1_ContractBenefit)
  UNION ALL SELECT 'lossless p1_ContractPremium', 11, (SELECT COUNT(*) FROM p1_ContractPremium)
  UNION ALL SELECT 'lossless p1_ProductionCredit', 11, (SELECT COUNT(*) FROM p1_ProductionCredit)
  UNION ALL SELECT 'lossless p1_Premium_MgmtContract', 11, (SELECT COUNT(*) FROM p1_Premium_MgmtContract)
  UNION ALL SELECT 'lossless p1_CommissionBeneficiary', 3, (SELECT COUNT(*) FROM p1_CommissionBeneficiary)
  UNION ALL SELECT 'lossless p1_Account_Associate', 6, (SELECT COUNT(*) FROM p1_Account_Associate)
  UNION ALL SELECT 'summary mv_county_features', 376, (SELECT COUNT(*) FROM mv_county_features)
  UNION ALL SELECT 'summary mv_account_portfolio', 14, (SELECT COUNT(*) FROM mv_account_portfolio)
) chk ORDER BY status DESC, check_name;
SELECT SUM(expected = actual) AS checks_ok, SUM(expected <> actual) AS checks_failed FROM (
  SELECT 'rows Company' AS check_name, 2 AS expected, (SELECT COUNT(*) FROM Company) AS actual
  UNION ALL SELECT 'rows Account' AS check_name, 14 AS expected, (SELECT COUNT(*) FROM Account) AS actual
  UNION ALL SELECT 'rows AccountRelation' AS check_name, 4 AS expected, (SELECT COUNT(*) FROM AccountRelation) AS actual
  UNION ALL SELECT 'rows AccountAlias' AS check_name, 4 AS expected, (SELECT COUNT(*) FROM AccountAlias) AS actual
  UNION ALL SELECT 'rows BillingAccount' AS check_name, 4 AS expected, (SELECT COUNT(*) FROM BillingAccount) AS actual
  UNION ALL SELECT 'rows Account_BillingAccount' AS check_name, 12 AS expected, (SELECT COUNT(*) FROM Account_BillingAccount) AS actual
  UNION ALL SELECT 'rows AccountAdmin' AS check_name, 3 AS expected, (SELECT COUNT(*) FROM AccountAdmin) AS actual
  UNION ALL SELECT 'rows Acct_AcctAdmin' AS check_name, 5 AS expected, (SELECT COUNT(*) FROM Acct_AcctAdmin) AS actual
  UNION ALL SELECT 'rows Account_Member' AS check_name, 7 AS expected, (SELECT COUNT(*) FROM Account_Member) AS actual
  UNION ALL SELECT 'rows Customer' AS check_name, 13 AS expected, (SELECT COUNT(*) FROM Customer) AS actual
  UNION ALL SELECT 'rows CustomerRelation' AS check_name, 8 AS expected, (SELECT COUNT(*) FROM CustomerRelation) AS actual
  UNION ALL SELECT 'rows CommissionBeneficiary' AS check_name, 3 AS expected, (SELECT COUNT(*) FROM CommissionBeneficiary) AS actual
  UNION ALL SELECT 'rows Associate' AS check_name, 14 AS expected, (SELECT COUNT(*) FROM Associate) AS actual
  UNION ALL SELECT 'rows AssocRelation' AS check_name, 2 AS expected, (SELECT COUNT(*) FROM AssocRelation) AS actual
  UNION ALL SELECT 'rows WritingNumber' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM WritingNumber) AS actual
  UNION ALL SELECT 'rows ManagerContract' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM ManagerContract) AS actual
  UNION ALL SELECT 'rows SalesHierarchy' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM SalesHierarchy) AS actual
  UNION ALL SELECT 'rows Account_Associate' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM Account_Associate) AS actual
  UNION ALL SELECT 'rows ProductionCredit' AS check_name, 11 AS expected, (SELECT COUNT(*) FROM ProductionCredit) AS actual
  UNION ALL SELECT 'rows ProductPlan' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM ProductPlan) AS actual
  UNION ALL SELECT 'rows Contract' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM Contract) AS actual
  UNION ALL SELECT 'rows ContractBenefit' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM ContractBenefit) AS actual
  UNION ALL SELECT 'rows ContractPremium' AS check_name, 11 AS expected, (SELECT COUNT(*) FROM ContractPremium) AS actual
  UNION ALL SELECT 'rows ContractingPartyInRole' AS check_name, 17 AS expected, (SELECT COUNT(*) FROM ContractingPartyInRole) AS actual
  UNION ALL SELECT 'rows BenefitForBenefitingParty' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM BenefitForBenefitingParty) AS actual
  UNION ALL SELECT 'rows Premium_MgmtContract' AS check_name, 11 AS expected, (SELECT COUNT(*) FROM Premium_MgmtContract) AS actual
  UNION ALL SELECT 'rows License' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM License) AS actual
  UNION ALL SELECT 'rows GeoCounty' AS check_name, 376 AS expected, (SELECT COUNT(*) FROM GeoCounty) AS actual
  UNION ALL SELECT 'rows GeoZip' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM GeoZip) AS actual
  UNION ALL SELECT 'rows ZipCounty' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM ZipCounty) AS actual
  UNION ALL SELECT 'rows ChronicCondition' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM ChronicCondition) AS actual
  UNION ALL SELECT 'rows RiskFactor' AS check_name, 16 AS expected, (SELECT COUNT(*) FROM RiskFactor) AS actual
  UNION ALL SELECT 'rows ConditionRiskFactor' AS check_name, 24 AS expected, (SELECT COUNT(*) FROM ConditionRiskFactor) AS actual
  UNION ALL SELECT 'rows Measure' AS check_name, 24 AS expected, (SELECT COUNT(*) FROM Measure) AS actual
  UNION ALL SELECT 'rows CountyMeasure' AS check_name, 9004 AS expected, (SELECT COUNT(*) FROM CountyMeasure) AS actual
  UNION ALL SELECT 'rows DataSource' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM DataSource) AS actual
  UNION ALL SELECT 'rows DataAsset' AS check_name, 20 AS expected, (SELECT COUNT(*) FROM DataAsset) AS actual
  UNION ALL SELECT 'rows AssetLineage' AS check_name, 15 AS expected, (SELECT COUNT(*) FROM AssetLineage) AS actual
  UNION ALL SELECT 'rows DataQualityResult' AS check_name, 17 AS expected, (SELECT COUNT(*) FROM DataQualityResult) AS actual
  UNION ALL SELECT 'rows Document' AS check_name, 36 AS expected, (SELECT COUNT(*) FROM Document) AS actual
  UNION ALL SELECT 'rows CustomerDocument' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM CustomerDocument) AS actual
  UNION ALL SELECT 'rows DocumentCondition' AS check_name, 45 AS expected, (SELECT COUNT(*) FROM DocumentCondition) AS actual
  UNION ALL SELECT 'rows CustomerConsent' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM CustomerConsent) AS actual
  UNION ALL SELECT 'rows CustomerCondition' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM CustomerCondition) AS actual
  UNION ALL SELECT 'rows CustomerFactorObservation' AS check_name, 12 AS expected, (SELECT COUNT(*) FROM CustomerFactorObservation) AS actual
  UNION ALL SELECT 'rows ModelVersion' AS check_name, 2 AS expected, (SELECT COUNT(*) FROM ModelVersion) AS actual
  UNION ALL SELECT 'rows CountyRiskScore' AS check_name, 4512 AS expected, (SELECT COUNT(*) FROM CountyRiskScore) AS actual
  UNION ALL SELECT 'rows RateAdjustment' AS check_name, 752 AS expected, (SELECT COUNT(*) FROM RateAdjustment) AS actual
  UNION ALL SELECT 'rows Quote' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM Quote) AS actual
  UNION ALL SELECT 'rows ProductSeries' AS check_name, 3 AS expected, (SELECT COUNT(*) FROM ProductSeries) AS actual
  UNION ALL SELECT 'rows BenefitProductionUnit' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM BenefitProductionUnit) AS actual
  UNION ALL SELECT 'rows BenefitCommission' AS check_name, 9 AS expected, (SELECT COUNT(*) FROM BenefitCommission) AS actual
  UNION ALL SELECT 'rows CommissionTransfer' AS check_name, 2 AS expected, (SELECT COUNT(*) FROM CommissionTransfer) AS actual
  UNION ALL SELECT 'rows AccountService' AS check_name, 6 AS expected, (SELECT COUNT(*) FROM AccountService) AS actual
  UNION ALL SELECT 'rows ModelFeature' AS check_name, 24 AS expected, (SELECT COUNT(*) FROM ModelFeature) AS actual
  UNION ALL SELECT 'rows ModelFairnessResult' AS check_name, 36 AS expected, (SELECT COUNT(*) FROM ModelFairnessResult) AS actual
  UNION ALL SELECT 'orphans Account(CompanyCode) -> Company', 0, (SELECT COUNT(*) FROM Account c WHERE c.CompanyCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Company p WHERE c.CompanyCode = p.CompanyCode))
  UNION ALL SELECT 'orphans AccountRelation(AccountID) -> Account', 0, (SELECT COUNT(*) FROM AccountRelation c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans AccountRelation(RelatedAccountID) -> Account', 0, (SELECT COUNT(*) FROM AccountRelation c WHERE c.RelatedAccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.RelatedAccountID = p.AccountID))
  UNION ALL SELECT 'orphans AccountAlias(AccountID) -> Account', 0, (SELECT COUNT(*) FROM AccountAlias c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans Account_BillingAccount(AccountID) -> Account', 0, (SELECT COUNT(*) FROM Account_BillingAccount c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans Account_BillingAccount(BillingAccountID) -> BillingAccount', 0, (SELECT COUNT(*) FROM Account_BillingAccount c WHERE c.BillingAccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM BillingAccount p WHERE c.BillingAccountID = p.BillingAccountID))
  UNION ALL SELECT 'orphans Acct_AcctAdmin(AccountID) -> Account', 0, (SELECT COUNT(*) FROM Acct_AcctAdmin c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans Acct_AcctAdmin(AdminID) -> AccountAdmin', 0, (SELECT COUNT(*) FROM Acct_AcctAdmin c WHERE c.AdminID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM AccountAdmin p WHERE c.AdminID = p.AdminID))
  UNION ALL SELECT 'orphans Account_Member(AccountID) -> Account', 0, (SELECT COUNT(*) FROM Account_Member c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans Account_Member(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM Account_Member c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerRelation(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerRelation c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerRelation(RelatedCustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerRelation c WHERE c.RelatedCustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.RelatedCustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CommissionBeneficiary(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM CommissionBeneficiary c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans CommissionBeneficiary(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CommissionBeneficiary c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans AssocRelation(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM AssocRelation c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans AssocRelation(RelatedAssociateID) -> Associate', 0, (SELECT COUNT(*) FROM AssocRelation c WHERE c.RelatedAssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.RelatedAssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans WritingNumber(CompanyCode) -> Company', 0, (SELECT COUNT(*) FROM WritingNumber c WHERE c.CompanyCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Company p WHERE c.CompanyCode = p.CompanyCode))
  UNION ALL SELECT 'orphans WritingNumber(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM WritingNumber c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans ManagerContract(CompanyCode,WritingNumber) -> WritingNumber', 0, (SELECT COUNT(*) FROM ManagerContract c WHERE c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND NOT EXISTS (SELECT 1 FROM WritingNumber p WHERE c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber))
  UNION ALL SELECT 'orphans ManagerContract(ParentCompanyCode,ParentWritingNumber,ParentSitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM ManagerContract c WHERE c.ParentCompanyCode IS NOT NULL AND c.ParentWritingNumber IS NOT NULL AND c.ParentSitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.ParentCompanyCode = p.CompanyCode AND c.ParentWritingNumber = p.WritingNumber AND c.ParentSitCode = p.SitCode))
  UNION ALL SELECT 'orphans ManagerContract(HierUnitID) -> SalesHierarchy', 0, (SELECT COUNT(*) FROM ManagerContract c WHERE c.HierUnitID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM SalesHierarchy p WHERE c.HierUnitID = p.HierUnitID))
  UNION ALL SELECT 'orphans SalesHierarchy(ParentUnitID) -> SalesHierarchy', 0, (SELECT COUNT(*) FROM SalesHierarchy c WHERE c.ParentUnitID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM SalesHierarchy p WHERE c.ParentUnitID = p.HierUnitID))
  UNION ALL SELECT 'orphans SalesHierarchy(CoordinatorID) -> Associate', 0, (SELECT COUNT(*) FROM SalesHierarchy c WHERE c.CoordinatorID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.CoordinatorID = p.AssociateID))
  UNION ALL SELECT 'orphans ProductionCredit(ContractNumber,BenefitSeq,PremiumCode) -> ContractPremium', 0, (SELECT COUNT(*) FROM ProductionCredit c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND c.PremiumCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractPremium p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq AND c.PremiumCode = p.PremiumCode))
  UNION ALL SELECT 'orphans ProductionCredit(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM ProductionCredit c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans Contract(AccountID) -> Account', 0, (SELECT COUNT(*) FROM Contract c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans ContractBenefit(ContractNumber) -> Contract', 0, (SELECT COUNT(*) FROM ContractBenefit c WHERE c.ContractNumber IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Contract p WHERE c.ContractNumber = p.ContractNumber))
  UNION ALL SELECT 'orphans ContractBenefit(WritingCompanyCode,WritingNumber,WritingSitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM ContractBenefit c WHERE c.WritingCompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.WritingSitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.WritingCompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.WritingSitCode = p.SitCode))
  UNION ALL SELECT 'orphans ContractPremium(ContractNumber,BenefitSeq) -> ContractBenefit', 0, (SELECT COUNT(*) FROM ContractPremium c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractBenefit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq))
  UNION ALL SELECT 'orphans ContractingPartyInRole(ContractNumber) -> Contract', 0, (SELECT COUNT(*) FROM ContractingPartyInRole c WHERE c.ContractNumber IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Contract p WHERE c.ContractNumber = p.ContractNumber))
  UNION ALL SELECT 'orphans ContractingPartyInRole(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM ContractingPartyInRole c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans BenefitForBenefitingParty(ContractNumber,BenefitSeq) -> ContractBenefit', 0, (SELECT COUNT(*) FROM BenefitForBenefitingParty c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractBenefit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq))
  UNION ALL SELECT 'orphans BenefitForBenefitingParty(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM BenefitForBenefitingParty c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans Premium_MgmtContract(ContractNumber,BenefitSeq,PremiumCode) -> ContractPremium', 0, (SELECT COUNT(*) FROM Premium_MgmtContract c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND c.PremiumCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractPremium p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq AND c.PremiumCode = p.PremiumCode))
  UNION ALL SELECT 'orphans Premium_MgmtContract(CompanyCode,WritingNumber,SitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM Premium_MgmtContract c WHERE c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans License(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM License c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans WritingNumber(AssociateID,LicenseState) -> License', 0, (SELECT COUNT(*) FROM WritingNumber c WHERE c.AssociateID IS NOT NULL AND c.LicenseState IS NOT NULL AND NOT EXISTS (SELECT 1 FROM License p WHERE c.AssociateID = p.AssociateID AND c.LicenseState = p.LicenseState))
  UNION ALL SELECT 'orphans ZipCounty(Zip) -> GeoZip', 0, (SELECT COUNT(*) FROM ZipCounty c WHERE c.Zip IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoZip p WHERE c.Zip = p.Zip))
  UNION ALL SELECT 'orphans ZipCounty(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM ZipCounty c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans Customer(ResidenceZip) -> GeoZip', 0, (SELECT COUNT(*) FROM Customer c WHERE c.ResidenceZip IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoZip p WHERE c.ResidenceZip = p.Zip))
  UNION ALL SELECT 'orphans ConditionRiskFactor(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM ConditionRiskFactor c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans ConditionRiskFactor(FactorCode) -> RiskFactor', 0, (SELECT COUNT(*) FROM ConditionRiskFactor c WHERE c.FactorCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM RiskFactor p WHERE c.FactorCode = p.FactorCode))
  UNION ALL SELECT 'orphans Measure(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM Measure c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans Measure(FactorCode) -> RiskFactor', 0, (SELECT COUNT(*) FROM Measure c WHERE c.FactorCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM RiskFactor p WHERE c.FactorCode = p.FactorCode))
  UNION ALL SELECT 'orphans CountyMeasure(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM CountyMeasure c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans CountyMeasure(MeasureCode) -> Measure', 0, (SELECT COUNT(*) FROM CountyMeasure c WHERE c.MeasureCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Measure p WHERE c.MeasureCode = p.MeasureCode))
  UNION ALL SELECT 'orphans DataAsset(SourceCode) -> DataSource', 0, (SELECT COUNT(*) FROM DataAsset c WHERE c.SourceCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataSource p WHERE c.SourceCode = p.SourceCode))
  UNION ALL SELECT 'orphans AssetLineage(InputAssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM AssetLineage c WHERE c.InputAssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.InputAssetID = p.AssetID))
  UNION ALL SELECT 'orphans AssetLineage(OutputAssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM AssetLineage c WHERE c.OutputAssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.OutputAssetID = p.AssetID))
  UNION ALL SELECT 'orphans DataQualityResult(AssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM DataQualityResult c WHERE c.AssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.AssetID = p.AssetID))
  UNION ALL SELECT 'orphans Measure(SourceCode) -> DataSource', 0, (SELECT COUNT(*) FROM Measure c WHERE c.SourceCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataSource p WHERE c.SourceCode = p.SourceCode))
  UNION ALL SELECT 'orphans CountyMeasure(AssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM CountyMeasure c WHERE c.AssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.AssetID = p.AssetID))
  UNION ALL SELECT 'orphans Document(AssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM Document c WHERE c.AssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.AssetID = p.AssetID))
  UNION ALL SELECT 'orphans CustomerDocument(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerDocument c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerDocument(DocumentID) -> Document', 0, (SELECT COUNT(*) FROM CustomerDocument c WHERE c.DocumentID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Document p WHERE c.DocumentID = p.DocumentID))
  UNION ALL SELECT 'orphans DocumentCondition(DocumentID) -> Document', 0, (SELECT COUNT(*) FROM DocumentCondition c WHERE c.DocumentID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Document p WHERE c.DocumentID = p.DocumentID))
  UNION ALL SELECT 'orphans DocumentCondition(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM DocumentCondition c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans CustomerConsent(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerConsent c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerCondition(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerCondition c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerCondition(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM CustomerCondition c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans CustomerCondition(EvidenceDocumentID) -> Document', 0, (SELECT COUNT(*) FROM CustomerCondition c WHERE c.EvidenceDocumentID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Document p WHERE c.EvidenceDocumentID = p.DocumentID))
  UNION ALL SELECT 'orphans CustomerFactorObservation(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM CustomerFactorObservation c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans CustomerFactorObservation(FactorCode) -> RiskFactor', 0, (SELECT COUNT(*) FROM CustomerFactorObservation c WHERE c.FactorCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM RiskFactor p WHERE c.FactorCode = p.FactorCode))
  UNION ALL SELECT 'orphans CustomerFactorObservation(SourceDocumentID) -> Document', 0, (SELECT COUNT(*) FROM CustomerFactorObservation c WHERE c.SourceDocumentID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Document p WHERE c.SourceDocumentID = p.DocumentID))
  UNION ALL SELECT 'orphans ModelVersion(TrainingAssetID) -> DataAsset', 0, (SELECT COUNT(*) FROM ModelVersion c WHERE c.TrainingAssetID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM DataAsset p WHERE c.TrainingAssetID = p.AssetID))
  UNION ALL SELECT 'orphans CountyRiskScore(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM CountyRiskScore c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans CountyRiskScore(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM CountyRiskScore c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'orphans CountyRiskScore(ModelID) -> ModelVersion', 0, (SELECT COUNT(*) FROM CountyRiskScore c WHERE c.ModelID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ModelVersion p WHERE c.ModelID = p.ModelID))
  UNION ALL SELECT 'orphans RateAdjustment(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM RateAdjustment c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans RateAdjustment(ModelID) -> ModelVersion', 0, (SELECT COUNT(*) FROM RateAdjustment c WHERE c.ModelID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ModelVersion p WHERE c.ModelID = p.ModelID))
  UNION ALL SELECT 'orphans Quote(CustomerID) -> Customer', 0, (SELECT COUNT(*) FROM Quote c WHERE c.CustomerID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Customer p WHERE c.CustomerID = p.CustomerID))
  UNION ALL SELECT 'orphans Quote(CountyFIPS) -> GeoCounty', 0, (SELECT COUNT(*) FROM Quote c WHERE c.CountyFIPS IS NOT NULL AND NOT EXISTS (SELECT 1 FROM GeoCounty p WHERE c.CountyFIPS = p.CountyFIPS))
  UNION ALL SELECT 'orphans Quote(RateAdjID) -> RateAdjustment', 0, (SELECT COUNT(*) FROM Quote c WHERE c.RateAdjID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM RateAdjustment p WHERE c.RateAdjID = p.RateAdjID))
  UNION ALL SELECT 'orphans ProductPlan(SeriesName) -> ProductSeries', 0, (SELECT COUNT(*) FROM ProductPlan c WHERE c.SeriesName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductSeries p WHERE c.SeriesName = p.SeriesName))
  UNION ALL SELECT 'orphans Contract(SeriesName,PlanName) -> ProductPlan', 0, (SELECT COUNT(*) FROM Contract c WHERE c.SeriesName IS NOT NULL AND c.PlanName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductPlan p WHERE c.SeriesName = p.SeriesName AND c.PlanName = p.PlanName))
  UNION ALL SELECT 'orphans ContractBenefit(SeriesName,PlanName) -> ProductPlan', 0, (SELECT COUNT(*) FROM ContractBenefit c WHERE c.SeriesName IS NOT NULL AND c.PlanName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductPlan p WHERE c.SeriesName = p.SeriesName AND c.PlanName = p.PlanName))
  UNION ALL SELECT 'orphans RateAdjustment(SeriesName,PlanName) -> ProductPlan', 0, (SELECT COUNT(*) FROM RateAdjustment c WHERE c.SeriesName IS NOT NULL AND c.PlanName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductPlan p WHERE c.SeriesName = p.SeriesName AND c.PlanName = p.PlanName))
  UNION ALL SELECT 'orphans Quote(SeriesName,PlanName) -> ProductPlan', 0, (SELECT COUNT(*) FROM Quote c WHERE c.SeriesName IS NOT NULL AND c.PlanName IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ProductPlan p WHERE c.SeriesName = p.SeriesName AND c.PlanName = p.PlanName))
  UNION ALL SELECT 'orphans BenefitProductionUnit(ContractNumber,BenefitSeq) -> ContractBenefit', 0, (SELECT COUNT(*) FROM BenefitProductionUnit c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractBenefit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq))
  UNION ALL SELECT 'orphans BenefitProductionUnit(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM BenefitProductionUnit c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans BenefitProductionUnit(HierUnitID) -> SalesHierarchy', 0, (SELECT COUNT(*) FROM BenefitProductionUnit c WHERE c.HierUnitID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM SalesHierarchy p WHERE c.HierUnitID = p.HierUnitID))
  UNION ALL SELECT 'orphans ProductionCredit(ContractNumber,BenefitSeq,AssociateID) -> BenefitProductionUnit', 0, (SELECT COUNT(*) FROM ProductionCredit c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM BenefitProductionUnit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq AND c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans BenefitCommission(ContractNumber,BenefitSeq) -> ContractBenefit', 0, (SELECT COUNT(*) FROM BenefitCommission c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ContractBenefit p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq))
  UNION ALL SELECT 'orphans BenefitCommission(CompanyCode,WritingNumber,SitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM BenefitCommission c WHERE c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans Premium_MgmtContract(ContractNumber,BenefitSeq,CompanyCode,WritingNumber,SitCode) -> BenefitCommission', 0, (SELECT COUNT(*) FROM Premium_MgmtContract c WHERE c.ContractNumber IS NOT NULL AND c.BenefitSeq IS NOT NULL AND c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM BenefitCommission p WHERE c.ContractNumber = p.ContractNumber AND c.BenefitSeq = p.BenefitSeq AND c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans CommissionTransfer(AssociateID) -> Associate', 0, (SELECT COUNT(*) FROM CommissionTransfer c WHERE c.AssociateID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Associate p WHERE c.AssociateID = p.AssociateID))
  UNION ALL SELECT 'orphans CommissionBeneficiary(AssociateID,StartDate) -> CommissionTransfer', 0, (SELECT COUNT(*) FROM CommissionBeneficiary c WHERE c.AssociateID IS NOT NULL AND c.StartDate IS NOT NULL AND NOT EXISTS (SELECT 1 FROM CommissionTransfer p WHERE c.AssociateID = p.AssociateID AND c.StartDate = p.StartDate))
  UNION ALL SELECT 'orphans AccountService(AccountID) -> Account', 0, (SELECT COUNT(*) FROM AccountService c WHERE c.AccountID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Account p WHERE c.AccountID = p.AccountID))
  UNION ALL SELECT 'orphans AccountService(CompanyCode,WritingNumber,SitCode) -> ManagerContract', 0, (SELECT COUNT(*) FROM AccountService c WHERE c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ManagerContract p WHERE c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans Account_Associate(AccountID,CompanyCode,WritingNumber,SitCode) -> AccountService', 0, (SELECT COUNT(*) FROM Account_Associate c WHERE c.AccountID IS NOT NULL AND c.CompanyCode IS NOT NULL AND c.WritingNumber IS NOT NULL AND c.SitCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM AccountService p WHERE c.AccountID = p.AccountID AND c.CompanyCode = p.CompanyCode AND c.WritingNumber = p.WritingNumber AND c.SitCode = p.SitCode))
  UNION ALL SELECT 'orphans ModelFeature(ModelID) -> ModelVersion', 0, (SELECT COUNT(*) FROM ModelFeature c WHERE c.ModelID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ModelVersion p WHERE c.ModelID = p.ModelID))
  UNION ALL SELECT 'orphans ModelFeature(MeasureCode) -> Measure', 0, (SELECT COUNT(*) FROM ModelFeature c WHERE c.MeasureCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM Measure p WHERE c.MeasureCode = p.MeasureCode))
  UNION ALL SELECT 'orphans ModelFairnessResult(ModelID) -> ModelVersion', 0, (SELECT COUNT(*) FROM ModelFairnessResult c WHERE c.ModelID IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ModelVersion p WHERE c.ModelID = p.ModelID))
  UNION ALL SELECT 'orphans ModelFairnessResult(ConditionCode) -> ChronicCondition', 0, (SELECT COUNT(*) FROM ModelFairnessResult c WHERE c.ConditionCode IS NOT NULL AND NOT EXISTS (SELECT 1 FROM ChronicCondition p WHERE c.ConditionCode = p.ConditionCode))
  UNION ALL SELECT 'lossless p1_ProductPlan', 6, (SELECT COUNT(*) FROM p1_ProductPlan)
  UNION ALL SELECT 'lossless p1_Contract', 6, (SELECT COUNT(*) FROM p1_Contract)
  UNION ALL SELECT 'lossless p1_ContractBenefit', 9, (SELECT COUNT(*) FROM p1_ContractBenefit)
  UNION ALL SELECT 'lossless p1_ContractPremium', 11, (SELECT COUNT(*) FROM p1_ContractPremium)
  UNION ALL SELECT 'lossless p1_ProductionCredit', 11, (SELECT COUNT(*) FROM p1_ProductionCredit)
  UNION ALL SELECT 'lossless p1_Premium_MgmtContract', 11, (SELECT COUNT(*) FROM p1_Premium_MgmtContract)
  UNION ALL SELECT 'lossless p1_CommissionBeneficiary', 3, (SELECT COUNT(*) FROM p1_CommissionBeneficiary)
  UNION ALL SELECT 'lossless p1_Account_Associate', 6, (SELECT COUNT(*) FROM p1_Account_Associate)
  UNION ALL SELECT 'summary mv_county_features', 376, (SELECT COUNT(*) FROM mv_county_features)
  UNION ALL SELECT 'summary mv_account_portfolio', 14, (SELECT COUNT(*) FROM mv_account_portfolio)
) chk;
