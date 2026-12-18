"""Part III physical database design for MySQL 8.0 / InnoDB (Azure Database for MySQL Flexible Server).
Everything here is a storage or access-path decision layered on the logical model in model3.py:
P1 indexing, P2 clustering (InnoDB primary-key order), P3 partitioning, P4 selective materialization,
P5 generated columns, P6 storage engine and server settings. Each decision is benchmarked by bench3.py."""

# ---------- P1. Secondary indexes for the workload (W1-W10 in bench3.py) ----------
# (table, columns, name, purpose). Covering indexes list the extra columns the query reads.
INDEXES = [
    ("RateAdjustment", ["SeriesName", "PlanName", "CountyFIPS", "Status", "EffectiveDate", "Factor"], "ix_rate_lookup",
     "W1 quote pricing: latest APPROVED factor for a plan and county at a date. Covering, so the lookup never reads the table rows."),
    ("CountyMeasure", ["MeasureCode", "PeriodYear", "CountyFIPS", "MeasureValue"], "ix_measure_year_cover",
     "W5 BI: one measure across all counties. Covering; replaces the Part II index (MeasureCode, PeriodYear)."),
    ("CountyRiskScore", ["ModelID", "ConditionCode", "AsOfDate", "RiskIndex"], "ix_score_rank",
     "W10 top-N counties of one model version and condition: the index is already in RiskIndex order, so ORDER BY ... LIMIT reads only N entries."),
    ("Document", ["DocType", "DocumentDate"], "ix_doc_type_date", "Underwriter workbench: documents by type and date (kept from Part II)."),
    ("ContractingPartyInRole", ["CustomerID", "ContractingRole"], "ix_party_customer", "Customer 360: contracts of a customer (kept from Part II)."),
    ("Account_Member", ["CustomerID", "StartDate"], "ix_member_customer", "Customer 360: employer accounts of a customer (kept from Part II)."),
    ("Account", ["LocationZip5"], "ix_account_zip5", "P5: join accounts to GeoZip / ZipCounty for group risk profiles (query H2)."),
]
DROPPED_INDEXES = [
    ("CountyMeasure", ["MeasureCode", "PeriodYear"], "Superseded by the covering ix_measure_year_cover."),
    ("CountyRiskScore", ["ConditionCode", "AsOfDate"], "Superseded by ix_score_rank (filters on the model version and returns rows already ranked)."),
    ("Quote", ["CustomerID", "QuotedAt"], "Removed after benchmark W2: a customer has about five quotes, so the index saves nothing on reads, and it made quote inserts 36% slower. The foreign-key index on CustomerID remains."),
    ("RateAdjustment", ["SeriesName", "PlanName", "CountyFIPS", "EffectiveDate"], "Superseded by the covering ix_rate_lookup (adds Status and Factor)."),
]

# ---------- P2. Clustering (InnoDB stores each table in primary-key order) ----------
CLUSTERING = [
    ("CountyMeasure", "(CountyFIPS, MeasureCode, PeriodYear)", "Kept county-first: the quote path, Customer 360 and the ML scoring read all measures of one county, which are then on adjacent pages. The measure-first access path (BI) is served by the covering secondary index."),
    ("Quote", "(QuoteID) AUTO_INCREMENT", "Monotonic surrogate key: new quotes append at the right edge of the B+ tree (no page splits under the insert-heavy quote workload)."),
    ("CountyRiskScore", "(CountyFIPS, ConditionCode, ModelID, AsOfDate)", "County-first, like CountyMeasure: pricing reads all conditions of one county."),
    ("ContractPremium", "(ContractNumber, BenefitSeq, PremiumCode)", "Premiums of one contract are stored together; billing and v_contract_premium read them as a range."),
]

# ---------- P3. Partitioning (hot / cold split) ----------
# InnoDB does not allow foreign keys on partitioned tables, so the transactional tables keep their FKs
# and only the append-only archives are partitioned. Rows move by the archiving events below.
PARTITIONED = {
 "CountyMeasureHistory": """CREATE TABLE CountyMeasureHistory (
    CountyFIPS     CHAR(5)       NOT NULL,
    MeasureCode    VARCHAR(24)   NOT NULL,
    PeriodYear     SMALLINT      NOT NULL,
    MeasureValue   DECIMAL(12,4) NOT NULL,
    AssetID        INTEGER       NOT NULL,
    ArchivedAt     TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_CountyMeasureHistory PRIMARY KEY (MeasureCode, PeriodYear, CountyFIPS)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
PARTITION BY RANGE (PeriodYear) (
    PARTITION p2018 VALUES LESS THAN (2019), PARTITION p2019 VALUES LESS THAN (2020), PARTITION p2020 VALUES LESS THAN (2021),
    PARTITION p2021 VALUES LESS THAN (2022), PARTITION p2022 VALUES LESS THAN (2023), PARTITION p2023 VALUES LESS THAN (2024),
    PARTITION p2024 VALUES LESS THAN (2025), PARTITION p2025 VALUES LESS THAN (2026), PARTITION pmax VALUES LESS THAN MAXVALUE)""",
 "QuoteArchive": """CREATE TABLE QuoteArchive (
    QuoteID             INTEGER       NOT NULL,
    CustomerID          INTEGER,
    SeriesName          VARCHAR(20)   NOT NULL,
    PlanName            VARCHAR(30)   NOT NULL,
    CountyFIPS          CHAR(5)       NOT NULL,
    QuotedAt            TIMESTAMP     NOT NULL,
    BaseModalPremium    DECIMAL(12,2) NOT NULL,
    RateAdjID           INTEGER,
    QuotedModalPremium  DECIMAL(12,2) NOT NULL,
    Status              VARCHAR(10)   NOT NULL,
    CONSTRAINT pk_QuoteArchive PRIMARY KEY (QuotedAt, QuoteID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
PARTITION BY RANGE (UNIX_TIMESTAMP(QuotedAt)) (
    PARTITION p2023 VALUES LESS THAN (UNIX_TIMESTAMP('2024-01-01 00:00:00')),
    PARTITION p2024 VALUES LESS THAN (UNIX_TIMESTAMP('2025-01-01 00:00:00')),
    PARTITION p2025 VALUES LESS THAN (UNIX_TIMESTAMP('2026-01-01 00:00:00')),
    PARTITION p2026 VALUES LESS THAN (UNIX_TIMESTAMP('2027-01-01 00:00:00')),
    PARTITION pmax  VALUES LESS THAN MAXVALUE)""",
}
PARTITION_NOTES = {
    "CountyMeasureHistory": "Superseded survey years of CountyMeasure. Partitioned by RANGE(PeriodYear): a trend query over a year range reads only those partitions (pruning), and a year leaves in one ALTER TABLE ... DROP PARTITION instead of a large DELETE. Clustered on (MeasureCode, PeriodYear, CountyFIPS): MySQL requires the partitioning column in every unique key, and trend queries filter on one measure (equality) and a year range, so with the equality column first the rows they need are contiguous.",
    "QuoteArchive": "Quotes that EXPIRED or were ACCEPTED more than 365 days ago. Partitioned by quote year on UNIX_TIMESTAMP(QuotedAt), the function MySQL allows for TIMESTAMP columns (boundaries are UTC, as on Azure). Clustered on (QuotedAt, QuoteID) because audits read date ranges. Keeps the hot Quote table small for the quote app.",
}

# ---------- P4. Selective materialization (MySQL has no materialized views: summary tables + scheduled refresh) ----------
MATERIALIZED = {
 "mv_county_features": ("""CREATE TABLE mv_county_features (
    CountyFIPS CHAR(5) NOT NULL, AsOfYear SMALLINT NOT NULL,
    PLACES_CHD DECIMAL(12,4), PLACES_DIABETES DECIMAL(12,4), PLACES_CANCER DECIMAL(12,4), PLACES_HIGHCHOL DECIMAL(12,4),
    PLACES_OBESITY DECIMAL(12,4), PLACES_COPD DECIMAL(12,4), PLACES_BPHIGH DECIMAL(12,4), PLACES_SMOKING DECIMAL(12,4),
    PLACES_BINGE DECIMAL(12,4), PLACES_LPA DECIMAL(12,4), PLACES_SLEEP DECIMAL(12,4), PLACES_DEPRESSION DECIMAL(12,4),
    CHR_AGE65 DECIMAL(12,4), CHR_RURAL DECIMAL(12,4), CHR_INCOME DECIMAL(12,4), CHR_CHILD_POVERTY DECIMAL(12,4),
    CHR_UNINSURED DECIMAL(12,4), CHR_PM25 DECIMAL(12,4), CHR_FOOD_ENV DECIMAL(12,4), CHR_FOOD_INSECURE DECIMAL(12,4),
    CHR_EXERCISE_ACCESS DECIMAL(12,4),
    RefreshedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_mv_county_features PRIMARY KEY (CountyFIPS)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
  "One row per county with the current value of each model input (CountyMeasure keeps only the current survey year of each measure; older years are in CountyMeasureHistory). It is a pivot of about 20 CountyMeasure rows; AsOfYear is the newest survey year used. Read by model scoring and by the quote explanation screen; refreshed after each lake load, not per query."),
 "mv_account_portfolio": ("""CREATE TABLE mv_account_portfolio (
    AccountID INTEGER NOT NULL, AccountName VARCHAR(60) NOT NULL, TotalPolicyCount INTEGER NOT NULL, AnnualizedPremium DECIMAL(14,2) NOT NULL,
    RefreshedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_mv_account_portfolio PRIMARY KEY (AccountID)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
  "The Part II view v_account_portfolio (O3b) materialized nightly for sales dashboards. The view stays the source of truth; the dashboard accepts data that is up to a day old."),
 "mv_current_rate": ("""CREATE TABLE mv_current_rate (
    SeriesName VARCHAR(20) NOT NULL, PlanName VARCHAR(30) NOT NULL, CountyFIPS CHAR(5) NOT NULL,
    RateAdjID INTEGER NOT NULL, Factor DECIMAL(6,4) NOT NULL, EffectiveDate DATE NOT NULL,
    RefreshedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT pk_mv_current_rate PRIMARY KEY (SeriesName, PlanName, CountyFIPS)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4""",
  "The factor in force today for each plan and county. The quote app reads one row by primary key; refreshed daily and whenever an actuary approves a factor."),
}
NOT_MATERIALIZED = [
    ("v_commission", "Read row by row during the monthly commission run, always needs current premiums, and costs one indexed join per row."),
    ("v_contract_premium", "Feeds mv_account_portfolio; policy servicing screens need the current value."),
    ("v_sales_hierarchy", "Small (one row per sales unit) and changes rarely; the recursive CTE runs in well under a millisecond."),
    ("v_customer_county", "One indexed ZIP lookup per customer."),
    ("v_county_profile", "Replaced for heavy use by mv_county_features; the view remains for ad hoc BI."),
]
FEATURE_MEASURES = ["PLACES_CHD", "PLACES_DIABETES", "PLACES_CANCER", "PLACES_HIGHCHOL", "PLACES_OBESITY", "PLACES_COPD", "PLACES_BPHIGH", "PLACES_SMOKING",
                    "PLACES_BINGE", "PLACES_LPA", "PLACES_SLEEP", "PLACES_DEPRESSION", "CHR_AGE65", "CHR_RURAL", "CHR_INCOME", "CHR_CHILD_POVERTY",
                    "CHR_UNINSURED", "CHR_PM25", "CHR_FOOD_ENV", "CHR_FOOD_INSECURE", "CHR_EXERCISE_ACCESS"]
_pivot = ",\n           ".join(f"MAX(CASE WHEN MeasureCode='{m}' THEN MeasureValue END)" for m in FEATURE_MEASURES)
ROUTINES = [
 f"""CREATE PROCEDURE sp_refresh_county_features()
BEGIN
  DELETE FROM mv_county_features;
  INSERT INTO mv_county_features (CountyFIPS, AsOfYear, {', '.join(FEATURE_MEASURES)})
    SELECT CountyFIPS, MAX(PeriodYear),
           {_pivot}
    FROM CountyMeasure GROUP BY CountyFIPS;
END""",
 """CREATE PROCEDURE sp_refresh_account_portfolio()
BEGIN
  DELETE FROM mv_account_portfolio;
  INSERT INTO mv_account_portfolio (AccountID, AccountName, TotalPolicyCount, AnnualizedPremium)
    SELECT AccountID, AccountName, TotalPolicyCount, AnnualizedPremium FROM v_account_portfolio;
END""",
 """CREATE PROCEDURE sp_refresh_current_rate()
BEGIN
  DELETE FROM mv_current_rate;
  INSERT INTO mv_current_rate (SeriesName, PlanName, CountyFIPS, RateAdjID, Factor, EffectiveDate)
    SELECT r.SeriesName, r.PlanName, r.CountyFIPS, r.RateAdjID, r.Factor, r.EffectiveDate
    FROM RateAdjustment r
    WHERE r.Status = 'APPROVED' AND r.EffectiveDate <= CURRENT_DATE
      AND r.EffectiveDate = (SELECT MAX(r2.EffectiveDate) FROM RateAdjustment r2
                             WHERE r2.SeriesName = r.SeriesName AND r2.PlanName = r.PlanName AND r2.CountyFIPS = r.CountyFIPS
                               AND r2.Status = 'APPROVED' AND r2.EffectiveDate <= CURRENT_DATE);
END""",
 """CREATE PROCEDURE sp_archive_quotes()
BEGIN
  INSERT INTO QuoteArchive (QuoteID, CustomerID, SeriesName, PlanName, CountyFIPS, QuotedAt, BaseModalPremium, RateAdjID, QuotedModalPremium, Status)
    SELECT QuoteID, CustomerID, SeriesName, PlanName, CountyFIPS, QuotedAt, BaseModalPremium, RateAdjID, QuotedModalPremium, Status
    FROM Quote WHERE Status IN ('EXPIRED','ACCEPTED') AND QuotedAt < NOW() - INTERVAL 365 DAY;
  DELETE FROM Quote WHERE Status IN ('EXPIRED','ACCEPTED') AND QuotedAt < NOW() - INTERVAL 365 DAY;
END""",
]
EVENTS = [
 """CREATE EVENT ev_nightly_refresh ON SCHEDULE EVERY 1 DAY STARTS (CURRENT_DATE + INTERVAL 1 DAY + INTERVAL 2 HOUR)
DO BEGIN CALL sp_refresh_current_rate(); CALL sp_refresh_account_portfolio(); END""",
 """CREATE EVENT ev_monthly_archive ON SCHEDULE EVERY 1 MONTH STARTS (CURRENT_DATE + INTERVAL 1 DAY + INTERVAL 3 HOUR)
DO CALL sp_archive_quotes()""",
]

# ---------- P5. Generated columns ----------
GENERATED = {  # table -> list of (column, type, mysql expr, sqlite expr, stored?)
    "Document": [("PMID", "VARCHAR(12)", "JSON_UNQUOTE(JSON_EXTRACT(MetadataJSON, '$.pmid'))", "json_extract(MetadataJSON, '$.pmid')", True)],
    "Account": [("LocationZip5", "CHAR(5)", "LEFT(LocationZip, 5)", "substr(LocationZip, 1, 5)", True)],
}

# ---------- P6. Storage engine and server settings (Azure Database for MySQL Flexible Server) ----------
SERVER = [
    ("Engine / row format", "InnoDB, ROW_FORMAT=DYNAMIC (default)", "Transactions, row locking, FKs; long VARCHAR and JSON values are stored off-page, keeping B+ tree pages dense."),
    ("Character set", "utf8mb4", "Customer names in any language; 4-byte keys are taken into account in index length."),
    ("Compute tier", "Burstable B1ms (dev/test) -> General Purpose D2ds_v4 (production)", "Credits-based tier is enough for a course load; production needs steady CPU for the quote API."),
    ("innodb_buffer_pool_size", "about 70% of RAM (Azure default for the tier)", "Whole working set (hot tables + indexes, about 200 MB at full-US scale) stays in memory."),
    ("Storage", "Premium SSD, 20 GiB, storage autogrow ON, IOPS autoscale", "Avoids an outage when the archive grows; the B+ tree page reads hit SSD, not spinning disk."),
    ("Backups / availability", "7-day automated backups, geo-redundant backup in production, zone-redundant HA in production", "Durability (the D of ACID) beyond the server; restore to any point in time."),
    ("Read replica", "One read replica for BI and model training (production)", "Analytical scans do not compete with the quote app for the primary's buffer pool."),
    ("Event scheduler", "event_scheduler = ON (server parameter)", "Runs the refresh and archive events (P4)."),
]
