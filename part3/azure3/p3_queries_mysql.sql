-- Project Part III - checks and decision queries on Azure Database for MySQL (database insurance_p3).
-- Run after seed_data_p3_mysql.sql:  mysql ... insurance_p3 -t < p3_queries_mysql.sql

-- 1. Physical design is in place
SELECT VERSION() AS mysql_version, @@time_zone AS session_time_zone, @@event_scheduler AS event_scheduler;
SELECT table_name, partition_name, partition_description FROM information_schema.partitions
WHERE table_schema = DATABASE() AND partition_name IS NOT NULL ORDER BY table_name, partition_ordinal_position;
SELECT event_name, interval_value, interval_field, status FROM information_schema.events WHERE event_schema = DATABASE();
SELECT table_name, index_name, GROUP_CONCAT(column_name ORDER BY seq_in_index) AS index_columns FROM information_schema.statistics
WHERE table_schema = DATABASE() AND index_name LIKE 'ix\_%' GROUP BY table_name, index_name ORDER BY table_name;

-- 2. Access paths the quote app uses (EXPLAIN shows the key and, for the archive, partition pruning)
EXPLAIN SELECT RateAdjID, Factor FROM RateAdjustment
 WHERE SeriesName='HEALTH' AND PlanName='HOSP-BASE' AND CountyFIPS='13215' AND Status='APPROVED' AND EffectiveDate <= '2027-06-30'
 ORDER BY EffectiveDate DESC LIMIT 1;
EXPLAIN SELECT COUNT(*) FROM QuoteArchive WHERE QuotedAt >= '2024-01-01' AND QuotedAt < '2024-04-01';
EXPLAIN SELECT CountyFIPS, PLACES_SMOKING, PLACES_LPA, CHR_AGE65 FROM mv_county_features WHERE CountyFIPS = '13215';

-- 3. Model v1.0 vs v2.0 factors for the case-study counties
SELECT CONCAT(g.CountyName, ', ', g.StateCode) AS county, r1.Factor AS factor_v1, r2.Factor AS factor_v2, ROUND(r2.Factor - r1.Factor, 4) AS change_
FROM GeoCounty g JOIN RateAdjustment r1 ON r1.CountyFIPS = g.CountyFIPS AND r1.ModelID = 1 JOIN RateAdjustment r2 ON r2.CountyFIPS = g.CountyFIPS AND r2.ModelID = 2
WHERE g.CountyFIPS IN ('13215','01073','12095','34017','34023','36093','36119') ORDER BY factor_v2 DESC;

-- 4. Care-management targets: diabetes far above what the risk factors predict
SELECT CONCAT(g.CountyName, ', ', g.StateCode) AS county, s.ObservedValue, s.PredictedValue, s.ResidualValue
FROM CountyRiskScore s JOIN GeoCounty g USING (CountyFIPS) WHERE s.ModelID = 2 AND s.ConditionCode = 'DIABETES' ORDER BY s.ResidualValue DESC LIMIT 8;

-- 5. Feature selection and fairness audit stored with the model (governance)
SELECT FeatureRole, COUNT(*) AS measures, ROUND(SUM(COALESCE(Importance, 0)), 3) AS total_importance FROM ModelFeature WHERE ModelID = 2 GROUP BY FeatureRole;
SELECT GroupValue, Counties, MeanResidual, MAE, MeanRateFactor FROM ModelFairnessResult
WHERE ModelID = 2 AND GroupAttribute = 'INCOME_QUARTILE' AND ConditionCode = 'DIABETES' ORDER BY GroupValue;

-- 6. The normalized tables rebuild the Part I relations exactly (lossless join): row counts must match
SELECT 'ProductionCredit' AS relation, (SELECT COUNT(*) FROM ProductionCredit) AS base_rows, (SELECT COUNT(*) FROM p1_ProductionCredit) AS rebuilt_rows
UNION ALL SELECT 'Premium_MgmtContract', (SELECT COUNT(*) FROM Premium_MgmtContract), (SELECT COUNT(*) FROM p1_Premium_MgmtContract)
UNION ALL SELECT 'CommissionBeneficiary', (SELECT COUNT(*) FROM CommissionBeneficiary), (SELECT COUNT(*) FROM p1_CommissionBeneficiary)
UNION ALL SELECT 'Account_Associate', (SELECT COUNT(*) FROM Account_Associate), (SELECT COUNT(*) FROM p1_Account_Associate);
