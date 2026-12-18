-- Project Part III - Big Data analytics on the data lake with Azure Synapse serverless SQL (no cluster; pay per data scanned).
-- Open Synapse Studio > Develop > SQL script, connect to "Built-in", replace LAKE with the storage account name, run each block.
-- Your Azure AD sign-in is passed through to the lake (Storage Blob Data Contributor from Part II).

-- A. Extract + filter with partition pruning: only the state=GA and state=AL folders are read (filepath() = folder values)
SELECT r.filepath(1) AS state, r.filepath(2) AS period_year, COUNT(*) AS county_values, ROUND(AVG(r.value), 2) AS avg_diabetes_pct
FROM OPENROWSET(BULK 'https://LAKE.dfs.core.windows.net/silver/parquet/county_measures/state=*/period_year=*/*.parquet', FORMAT = 'PARQUET') AS r
WHERE r.filepath(1) IN ('GA', 'AL') AND r.measure_code = 'PLACES_DIABETES'
GROUP BY r.filepath(1), r.filepath(2) ORDER BY state;

-- B. Analyze model output in place: counties whose observed prevalence most exceeds the model (care-management targets)
SELECT TOP 10 p.county_fips, p.filepath(2) AS condition_code, p.observed, ROUND(p.predicted, 2) AS predicted, ROUND(p.residual, 2) AS excess_pts
FROM OPENROWSET(BULK 'https://LAKE.dfs.core.windows.net/gold/parquet/county_predictions/model_version=*/condition_code=*/*.parquet', FORMAT = 'PARQUET') AS p
WHERE p.filepath(1) = '2.0' AND p.filepath(2) = 'DIABETES'
ORDER BY p.residual DESC;

-- C. Join two lake datasets (measures x predictions): does smoking explain the excess? Present as a chart in Synapse Studio (Chart tab).
WITH m AS (
  SELECT county_fips, value AS smoking_pct
  FROM OPENROWSET(BULK 'https://LAKE.dfs.core.windows.net/silver/parquet/county_measures/state=*/period_year=*/*.parquet', FORMAT = 'PARQUET') AS r
  WHERE r.measure_code = 'PLACES_SMOKING'),
p AS (
  SELECT county_fips, residual
  FROM OPENROWSET(BULK 'https://LAKE.dfs.core.windows.net/gold/parquet/county_predictions/model_version=*/condition_code=*/*.parquet', FORMAT = 'PARQUET') AS q
  WHERE q.filepath(1) = '2.0' AND q.filepath(2) = 'CARDIOVASCULAR')
SELECT CASE WHEN m.smoking_pct >= 20 THEN 'smoking >= 20%' WHEN m.smoking_pct >= 15 THEN 'smoking 15-20%' ELSE 'smoking < 15%' END AS smoking_band,
       COUNT(*) AS counties, ROUND(AVG(p.residual), 3) AS avg_cardio_residual_pts
FROM m JOIN p ON p.county_fips = m.county_fips
GROUP BY CASE WHEN m.smoking_pct >= 20 THEN 'smoking >= 20%' WHEN m.smoking_pct >= 15 THEN 'smoking 15-20%' ELSE 'smoking < 15%' END
ORDER BY smoking_band;

-- D. Store a curated result back to the lake for BI (Power BI connects to this view): a serverless database + view
-- CREATE DATABASE insurance_lake;  -- run once, then switch the "Use database" box to insurance_lake
-- CREATE VIEW dbo.v_county_predictions AS
-- SELECT p.county_fips, p.filepath(2) AS condition_code, p.observed, p.predicted, p.residual, p.risk_index, p.percentile_rank
-- FROM OPENROWSET(BULK 'https://LAKE.dfs.core.windows.net/gold/parquet/county_predictions/model_version=*/condition_code=*/*.parquet', FORMAT = 'PARQUET') AS p
-- WHERE p.filepath(1) = '2.0';
