"""Part III physical-design benchmark on MySQL 8.0 (same engine version as the team's Azure Database for MySQL).
Builds the physical schema, loads the verified case data, scales it up with SYNTHETIC rows to a full-US size
(3,143 counties, 200,000 customers, 1,000,000 quotes, ~600,000 history rows, 200,000 contracts) and times each
workload query under the design alternatives: no extra index, the Part II index, the Part III index / summary table /
partitioning. Every alternative returns the same answer; only the access path changes.
Usage: python3 bench3.py [--socket PATH | --host H --user U --password P]   (database 'bench' is recreated)"""
import os, sys, time, json, statistics, argparse, subprocess
import pymysql

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.dirname(HERE)
OUTD = os.path.join(SRC, "out") if os.path.exists(os.path.join(SRC, "out", "insurance_physical_mysql.sql")) else os.path.join(os.path.dirname(SRC), "schema")
ap = argparse.ArgumentParser()
ap.add_argument("--socket", default="/home/claude/p3/mysql8/mysqld.sock"); ap.add_argument("--host"); ap.add_argument("--user", default="root")
ap.add_argument("--password", default=""); ap.add_argument("--runs", type=int, default=15)
A = ap.parse_args()
conn_args = dict(host=A.host, user=A.user, password=A.password, ssl={"check_hostname": True}) if A.host else dict(unix_socket=A.socket, user=A.user)

def mysql_cli(db, path):
    tls = "--ssl" if b"MariaDB" in subprocess.run(["mysql", "--version"], capture_output=True).stdout else "--ssl-mode=REQUIRED"
    cmd = ["mysql", f"-u{A.user}"] + ([f"-h{A.host}", f"-p{A.password}", tls] if A.host else [f"--socket={A.socket}"]) + [db]
    subprocess.run(cmd, stdin=open(path), check=True)
c0 = pymysql.connect(**conn_args, autocommit=True); k0 = c0.cursor()
k0.execute("DROP DATABASE IF EXISTS bench"); k0.execute("CREATE DATABASE bench"); c0.close()
t0 = time.time()
mysql_cli("bench", os.path.join(OUTD, "insurance_physical_mysql.sql"))
mysql_cli("bench", os.path.join(OUTD, "seed_data_p3_mysql.sql"))
db = pymysql.connect(**conn_args, database="bench", autocommit=True); cur = db.cursor()
def q(sql, args=None):
    cur.execute(sql, args); return cur.fetchall()
q("SET SESSION cte_max_recursion_depth = 2000000"); q("SET time_zone = '+00:00'")
q("SET FOREIGN_KEY_CHECKS = 0")

# ---------------------------------------------------------------- synthetic scale-up (labelled SYNTHETIC in every name field)
q("CREATE TABLE seq (n INT PRIMARY KEY)")
q("CREATE TABLE d (x INT)"); q("INSERT INTO d VALUES (0),(1),(2),(3),(4),(5),(6),(7),(8),(9)")
q("INSERT INTO seq SELECT 1 + a.x + 10*b.x + 100*c.x + 1000*e.x + 10000*f.x + 100000*g.x FROM d a, d b, d c, d e, d f, d g")
real = [r[0] for r in q("SELECT CountyFIPS FROM GeoCounty ORDER BY CountyFIPS")]
q("CREATE TABLE realc (i INT PRIMARY KEY, fips CHAR(5))")
cur.executemany("INSERT INTO realc VALUES (%s,%s)", list(enumerate(real)))
NREAL, NSYN = len(real), 3143 - len(real)
q(f"""INSERT INTO GeoCounty (CountyFIPS, StateCode, CountyName, Population)
      SELECT CONCAT('9', LPAD(n, 4, '0')), ELT(1 + n % 5, 'AL','FL','GA','NJ','NY'), CONCAT('SYNTHETIC ', n), 20000 + (n * 7919) % 400000 FROM seq WHERE n <= {NSYN}""")
q(f"""INSERT INTO CountyMeasure (CountyFIPS, MeasureCode, PeriodYear, MeasureValue, AssetID)
      SELECT CONCAT('9', LPAD(s.n, 4, '0')), m.MeasureCode, m.PeriodYear, ROUND(m.MeasureValue * (0.9 + RAND(s.n) * 0.2), 4), m.AssetID
      FROM seq s JOIN realc r ON r.i = s.n % {NREAL} JOIN CountyMeasure m ON m.CountyFIPS = r.fips WHERE s.n <= {NSYN}""")
q("""INSERT INTO CountyMeasureHistory (CountyFIPS, MeasureCode, PeriodYear, MeasureValue, AssetID)
      SELECT m.CountyFIPS, m.MeasureCode, y.n + 2017, ROUND(m.MeasureValue * (1 + (y.n + 2017 - m.PeriodYear) * 0.01), 4), m.AssetID
      FROM CountyMeasure m JOIN seq y ON y.n BETWEEN 1 AND 8""")
q("""INSERT INTO Customer (CustomerID, PartyType, CustLastName, CustFirstName, CustDOB, SSNType)
      SELECT 1000 + n, 'PERSON', CONCAT('SYNTHETIC', n), 'Test', DATE_ADD('1950-01-01', INTERVAL n % 18000 DAY), 'SSN' FROM seq WHERE n <= 200000""")
q("""INSERT INTO Quote (CustomerID, SeriesName, PlanName, CountyFIPS, QuotedAt, BaseModalPremium, RateAdjID, QuotedModalPremium, Status)
      SELECT 1001 + (s.n * 7919) % 200000, p.SeriesName, p.PlanName, g.CountyFIPS,
             TIMESTAMPADD(MINUTE, (s.n * 104729) % 2050000, '2023-01-01 00:00:00'), 150.00, NULL, ROUND(150 * (0.9 + RAND(s.n) * 0.2), 2),
             ELT(1 + s.n % 3, 'OFFERED', 'ACCEPTED', 'EXPIRED')
      FROM seq s
      JOIN (SELECT SeriesName, PlanName, ROW_NUMBER() OVER (ORDER BY SeriesName, PlanName) - 1 AS i FROM ProductPlan) p ON p.i = s.n % 6
      JOIN (SELECT CountyFIPS, ROW_NUMBER() OVER (ORDER BY CountyFIPS) - 1 AS i FROM GeoCounty) g ON g.i = (s.n * 31) % 3143""")
q("""INSERT INTO RateAdjustment (SeriesName, PlanName, CountyFIPS, EffectiveDate, Factor, ModelID, Status, ApprovedBy)
      SELECT p.SeriesName, p.PlanName, g.CountyFIPS, DATE_ADD('2024-01-01', INTERVAL 6 * (e.n - 1) MONTH), ROUND(0.9 + RAND(e.n * 1000 + 7) * 0.2, 4), 1,
             IF(e.n < 6, 'APPROVED', 'PROPOSED'), IF(e.n < 6, 'SYNTHETIC approver', NULL)
      FROM ProductPlan p CROSS JOIN GeoCounty g JOIN seq e ON e.n BETWEEN 1 AND 6 WHERE g.CountyFIPS LIKE '9%'""")
q("""INSERT INTO CountyRiskScore (CountyFIPS, ConditionCode, ModelID, AsOfDate, RiskIndex, PercentileRank)
      SELECT g.CountyFIPS, c.ConditionCode, mv.ModelID, DATE_ADD('2025-01-01', INTERVAL 3 * (d.n - 1) MONTH), ROUND(RAND(d.n) * 4 - 2, 4), ROUND(RAND(d.n + 9), 4)
      FROM GeoCounty g CROSS JOIN ChronicCondition c CROSS JOIN ModelVersion mv JOIN seq d ON d.n BETWEEN 1 AND 4 WHERE g.CountyFIPS LIKE '9%'""")
q("""INSERT INTO Account (AccountID, CompanyCode, AccountName, LocationAddress1, LocationCity, LocationState, LocationZip, ActivityStatus)
      SELECT 1000 + n, 'COL', CONCAT('SYNTHETIC GROUP ', n), CONCAT(n, ' Main St'), 'Synthetic City', 'GA', '31904', 'ACTIVE' FROM seq WHERE n <= 20000""")
q("""INSERT INTO Contract (ContractNumber, LineOfBusiness, SeriesName, PlanName, AccountID, AppSignDate, IssueDate, ActivityStatus, BillingMethod, BillingMode)
      SELECT CONCAT('SYN-', n), 'AH', 'HEALTH', 'HOSP-BASE', 1001 + n % 20000, '2025-01-01', '2025-02-01', 'ACTIVE', 'PAYROLL', ELT(1 + n % 3, 'MONTHLY', 'WEEKLY', 'SEMIMONTH')
      FROM seq WHERE n <= 200000""")
wn = q("SELECT CompanyCode, WritingNumber, SitCode FROM ManagerContract LIMIT 1")[0]
q("""INSERT INTO ContractBenefit (ContractNumber, BenefitSeq, SeriesName, PlanName, WritingCompanyCode, WritingNumber, WritingSitCode, AddedDate, BenefitStatus)
      SELECT CONCAT('SYN-', n), 1, 'HEALTH', 'HOSP-BASE', %s, %s, %s, '2025-02-01', 'ACTIVE' FROM seq WHERE n <= 200000""", wn)
q("""INSERT INTO ContractPremium (ContractNumber, BenefitSeq, PremiumCode, ModalPremium, StartDate, EndDate)
      SELECT CONCAT('SYN-', s.n), 1, CONCAT('P0', k.n), ROUND(20 + RAND(s.n) * 80, 2), '2025-02-01', NULL FROM seq s JOIN seq k ON k.n <= 2 WHERE s.n <= 200000""")
q("SET FOREIGN_KEY_CHECKS = 1")
# twins for the partitioning comparison: same clustering without partitions, and a Part II-style layout
ARCH_COLS = "QuoteID, CustomerID, SeriesName, PlanName, CountyFIPS, QuotedAt, BaseModalPremium, RateAdjID, QuotedModalPremium, Status"
q("CREATE TABLE QuoteArchiveFlat LIKE Quote"); q("ALTER TABLE QuoteArchiveFlat MODIFY QuoteID INT NOT NULL")      # Part II-style: clustered by QuoteID
q("CREATE TABLE QuoteArchiveByDate (QuoteID INT NOT NULL, CustomerID INT, SeriesName VARCHAR(20) NOT NULL, PlanName VARCHAR(30) NOT NULL, CountyFIPS CHAR(5) NOT NULL, "
  "QuotedAt TIMESTAMP NOT NULL, BaseModalPremium DECIMAL(12,2) NOT NULL, RateAdjID INT, QuotedModalPremium DECIMAL(12,2) NOT NULL, Status VARCHAR(10) NOT NULL, "
  "PRIMARY KEY (QuotedAt, QuoteID)) ENGINE=InnoDB")
for t in ("QuoteArchive", "QuoteArchiveFlat", "QuoteArchiveByDate"):
    q(f"INSERT INTO {t} ({ARCH_COLS}) SELECT {ARCH_COLS} FROM Quote WHERE Status IN ('EXPIRED','ACCEPTED') AND QuotedAt < '2025-11-22'")
HCOLS = "CountyFIPS CHAR(5) NOT NULL, MeasureCode VARCHAR(24) NOT NULL, PeriodYear SMALLINT NOT NULL, MeasureValue DECIMAL(12,4) NOT NULL, AssetID INT NOT NULL, ArchivedAt TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP"
q(f"CREATE TABLE CountyMeasureHistoryFlat ({HCOLS}, PRIMARY KEY (CountyFIPS, MeasureCode, PeriodYear)) ENGINE=InnoDB")      # Part II-style: same layout as CountyMeasure
q(f"CREATE TABLE CountyMeasureHistoryByYear ({HCOLS}, PRIMARY KEY (MeasureCode, PeriodYear, CountyFIPS)) ENGINE=InnoDB")
for t in ("CountyMeasureHistoryFlat", "CountyMeasureHistoryByYear"):
    q(f"INSERT INTO {t} SELECT * FROM CountyMeasureHistory")
# alternative clustering of CountyMeasure: measure-first primary key
q("CREATE TABLE CountyMeasureByMeasure (CountyFIPS CHAR(5) NOT NULL, MeasureCode VARCHAR(24) NOT NULL, PeriodYear SMALLINT NOT NULL, MeasureValue DECIMAL(12,4) NOT NULL, "
  "AssetID INT NOT NULL, PRIMARY KEY (MeasureCode, PeriodYear, CountyFIPS), KEY ix_county (CountyFIPS)) ENGINE=InnoDB")
q("INSERT INTO CountyMeasureByMeasure SELECT CountyFIPS, MeasureCode, PeriodYear, MeasureValue, AssetID FROM CountyMeasure")
q("CALL sp_refresh_county_features()"); q("CALL sp_refresh_account_portfolio()"); q("CALL sp_refresh_current_rate()")
q("ANALYZE TABLE Quote, RateAdjustment, CountyMeasure, CountyRiskScore, QuoteArchive, QuoteArchiveFlat, QuoteArchiveByDate, CountyMeasureHistory, CountyMeasureHistoryFlat, CountyMeasureHistoryByYear, CountyMeasureByMeasure, Contract, ContractPremium, Account")
load_s = round(time.time() - t0, 1)
sizes = {t: q(f"SELECT COUNT(*) FROM {t}")[0][0] for t in ("GeoCounty", "CountyMeasure", "CountyMeasureHistory", "Customer", "Quote", "QuoteArchive", "RateAdjustment",
                                                         "CountyRiskScore", "Account", "Contract", "ContractPremium", "mv_county_features", "mv_current_rate", "mv_account_portfolio")}
print("loaded in", load_s, "s:", sizes)

# ---------------------------------------------------------------- workload and alternatives
def has_index(t, name):
    return bool(q("SELECT 1 FROM information_schema.statistics WHERE table_schema='bench' AND table_name=%s AND index_name=%s LIMIT 1", (t, name)))
FK_BACKING = {"RateAdjustment": "SeriesName, PlanName", "Quote": "CustomerID", "CountyMeasure": "MeasureCode", "CountyRiskScore": "ModelID"}
def drop_index(t, name):
    if not has_index(t, name): return
    try:
        q(f"DROP INDEX {name} ON {t}")
    except pymysql.err.OperationalError as e:
        if e.args[0] != 1553: raise
        # the index also backs a foreign key (MySQL reuses an index whose prefix matches the FK columns):
        # give the FK its own minimal index first, as a design without the covering index would have
        icols = [r[0] for r in q("SELECT column_name FROM information_schema.statistics WHERE table_schema='bench' AND table_name=%s AND index_name=%s ORDER BY seq_in_index", (t, name))]
        fks = {}
        for cname, col, pos in q("SELECT constraint_name, column_name, ordinal_position FROM information_schema.key_column_usage WHERE table_schema='bench' AND table_name=%s AND referenced_table_name IS NOT NULL", (t,)):
            fks.setdefault(cname, []).append((pos, col))
        for cname, cl in fks.items():
            cl = [c for _, c in sorted(cl)]
            if icols[:len(cl)] == cl:
                add_index(t, f"ix_fk_{cname[-14:]}", ", ".join(cl))
        q(f"DROP INDEX {name} ON {t}")
        FK_SHARED.add(f"{t}.{name}")
FK_SHARED = set()
def add_index(t, name, cols):
    if not has_index(t, name): q(f"CREATE INDEX {name} ON {t} ({cols})")
def timed(sql, args=None):
    q(sql, args)                                   # warm the buffer pool (steady state, like a running app)
    ts = []
    for _ in range(A.runs):
        a = time.perf_counter(); rows = q(sql, args); ts.append((time.perf_counter() - a) * 1000)
    return statistics.median(ts), rows
def plan(sql, args=None):
    cur.execute("EXPLAIN " + sql, args); cols = [d[0] for d in cur.description]; r = [dict(zip(cols, x)) for x in cur.fetchall()]
    cur.execute("EXPLAIN ANALYZE " + sql, args); an = cur.fetchall()[0][0]
    first = r[0]
    return dict(access=first.get("type"), key=first.get("key"), est_rows=first.get("rows"), partitions=first.get("partitions"), extra=first.get("Extra"),
                analyze=an.split("\n")[0][:220])
results = []
def run(wid, title, variants):
    ref = None
    for name, setup, sql, args in variants:
        if setup: setup()
        ms, rows = timed(sql, args); p = plan(sql, args)
        norm = sorted(map(str, rows))
        if ref is None: ref = norm
        same = norm == ref
        results.append(dict(workload=wid, title=title, variant=name, ms=round(ms, 3), rows=len(rows), same_answer=same, **p))
        print(f"{wid:4} {name:48} {ms:9.3f} ms  rows={len(rows):<6} key={p['key']} {('parts=' + str(p['partitions'])) if p['partitions'] else ''} {p['extra'] or ''}")
        assert same, (wid, name)

PLAN = ("HEALTH", "HOSP-BASE")
COUNTY = q("SELECT CountyFIPS FROM GeoCounty WHERE CountyFIPS LIKE '9%' ORDER BY CountyFIPS LIMIT 1 OFFSET 1234")[0][0]
CUST = 1001 + 4242
TODAY = q("SELECT CURRENT_DATE")[0][0]
P2_RATE = "SeriesName, PlanName, CountyFIPS, EffectiveDate"
w1 = "SELECT RateAdjID, Factor FROM RateAdjustment WHERE SeriesName=%s AND PlanName=%s AND CountyFIPS=%s AND Status='APPROVED' AND EffectiveDate<=%s ORDER BY EffectiveDate DESC LIMIT 1"
run("W1", "Quote pricing: factor in force for a plan and county", [
    ("FK indexes only", lambda: (drop_index("RateAdjustment", "ix_rate_lookup"), drop_index("RateAdjustment", "ix_p2_rate")), w1, PLAN + (COUNTY, TODAY)),
    ("Part II index (plan, county, date)", lambda: add_index("RateAdjustment", "ix_p2_rate", P2_RATE), w1, PLAN + (COUNTY, TODAY)),
    ("Part III covering index ix_rate_lookup", lambda: (drop_index("RateAdjustment", "ix_p2_rate"), add_index("RateAdjustment", "ix_rate_lookup", "SeriesName, PlanName, CountyFIPS, Status, EffectiveDate, Factor")), w1, PLAN + (COUNTY, TODAY)),
    ("Part III summary table mv_current_rate (PK lookup)", None, "SELECT RateAdjID, Factor FROM mv_current_rate WHERE SeriesName=%s AND PlanName=%s AND CountyFIPS=%s", PLAN + (COUNTY,)),
])
w2 = "SELECT QuoteID, QuotedAt, QuotedModalPremium, Status FROM Quote WHERE CustomerID=%s ORDER BY QuotedAt DESC LIMIT 10"
run("W2", "Customer quote history, newest first", [
    ("Part III: FK index (CustomerID) only", None, w2, (CUST,)),
    ("Index (CustomerID, QuotedAt) - rejected", lambda: add_index("Quote", "ix_quote_customer", "CustomerID, QuotedAt"), w2, (CUST,)),
])
w4 = "SELECT MeasureCode, PeriodYear, MeasureValue FROM {t} WHERE CountyFIPS=%s ORDER BY MeasureCode"
run("W4", "County profile: every measure of one county", [
    ("Clustered by county (Part III primary key)", None, w4.format(t="CountyMeasure"), (COUNTY,)),
    ("Clustered by measure (alternative primary key)", None, w4.format(t="CountyMeasureByMeasure"), (COUNTY,)),
])
w5 = "SELECT CountyFIPS, MeasureValue FROM {t} WHERE MeasureCode='PLACES_DIABETES' AND PeriodYear=2022 ORDER BY CountyFIPS"
run("W5", "BI: one measure across all counties", [
    ("FK index (MeasureCode) only", lambda: (drop_index("CountyMeasure", "ix_measure_year_cover"), drop_index("CountyMeasure", "ix_p2_measure")), w5.format(t="CountyMeasure"), None),
    ("Part II index (MeasureCode, PeriodYear)", lambda: add_index("CountyMeasure", "ix_p2_measure", "MeasureCode, PeriodYear"), w5.format(t="CountyMeasure"), None),
    ("Part III covering index ix_measure_year_cover", lambda: (drop_index("CountyMeasure", "ix_p2_measure"), add_index("CountyMeasure", "ix_measure_year_cover", "MeasureCode, PeriodYear, CountyFIPS, MeasureValue")), w5.format(t="CountyMeasure"), None),
    ("Clustered by measure (alternative primary key)", None, w5.format(t="CountyMeasureByMeasure"), None),
])
sys.path.insert(0, SRC); import physical3 as PH
piv = ", ".join(f"MAX(CASE WHEN MeasureCode='{m}' THEN MeasureValue END) AS {m}" for m in PH.FEATURE_MEASURES)
cols = ", ".join(PH.FEATURE_MEASURES)
run("W6", "Model scoring: feature vectors of all counties", [
    ("Pivot CountyMeasure on the fly", None, f"SELECT CountyFIPS, {piv} FROM CountyMeasure GROUP BY CountyFIPS ORDER BY CountyFIPS", None),
    ("Part III summary table mv_county_features", None, f"SELECT CountyFIPS, {cols} FROM mv_county_features ORDER BY CountyFIPS", None),
])
run("W6b", "Quote explanation: feature vector of one county", [
    ("Pivot CountyMeasure on the fly", None, f"SELECT CountyFIPS, {piv} FROM CountyMeasure WHERE CountyFIPS=%s GROUP BY CountyFIPS", (COUNTY,)),
    ("Part III summary table mv_county_features", None, f"SELECT CountyFIPS, {cols} FROM mv_county_features WHERE CountyFIPS=%s", (COUNTY,)),
])
run("W7", "Sales dashboard: top accounts by annualized premium", [
    ("View v_account_portfolio (computed per query)", None, "SELECT AccountID, AccountName, TotalPolicyCount, AnnualizedPremium FROM v_account_portfolio ORDER BY AnnualizedPremium DESC, AccountID LIMIT 20", None),
    ("Part III summary table mv_account_portfolio", None, "SELECT AccountID, AccountName, TotalPolicyCount, AnnualizedPremium FROM mv_account_portfolio ORDER BY AnnualizedPremium DESC, AccountID LIMIT 20", None),
])
w8 = """SELECT g.StateCode, h.PeriodYear, ROUND(AVG(h.MeasureValue), 3) FROM {t} h JOIN GeoCounty g ON g.CountyFIPS = h.CountyFIPS
WHERE h.MeasureCode = 'PLACES_DIABETES' AND h.PeriodYear BETWEEN 2023 AND 2024 GROUP BY g.StateCode, h.PeriodYear ORDER BY 1, 2"""
run("W8", "Trend: diabetes by state, 2023-2024 (history archive)", [
    ("Flat, clustered by county (Part II layout)", None, w8.format(t="CountyMeasureHistoryFlat"), None),
    ("Flat, clustered by (measure, year, county)", None, w8.format(t="CountyMeasureHistoryByYear"), None),
    ("Part III: partitioned by year + same clustering", None, w8.format(t="CountyMeasureHistory"), None),
])
w9 = """SELECT PlanName, COUNT(*), ROUND(AVG(QuotedModalPremium), 2) FROM {t}
WHERE QuotedAt >= '2024-01-01' AND QuotedAt < '2024-04-01' GROUP BY PlanName ORDER BY PlanName"""
run("W9", "Audit: archived quotes of Q1 2024 by plan", [
    ("Flat, clustered by QuoteID (Part II layout)", None, w9.format(t="QuoteArchiveFlat"), None),
    ("Flat, clustered by (QuotedAt, QuoteID)", None, w9.format(t="QuoteArchiveByDate"), None),
    ("Part III: partitioned by year + same clustering", None, w9.format(t="QuoteArchive"), None),
])
w10 = "SELECT CountyFIPS, RiskIndex, PercentileRank FROM CountyRiskScore WHERE ModelID=2 AND ConditionCode='DIABETES' AND AsOfDate=%s ORDER BY RiskIndex DESC LIMIT 25"
asof = q("SELECT MAX(AsOfDate) FROM CountyRiskScore WHERE ModelID=2")[0][0]
run("W10", "Risk ranking: top counties of one model and condition", [
    ("Part II index (ConditionCode, AsOfDate)", lambda: (drop_index("CountyRiskScore", "ix_score_rank"), add_index("CountyRiskScore", "ix_p2_score", "ConditionCode, AsOfDate")), w10, (asof,)),
    ("Index (ModelID, ConditionCode, AsOfDate)", lambda: (add_index("CountyRiskScore", "ix_try_score", "ModelID, ConditionCode, AsOfDate"), drop_index("CountyRiskScore", "ix_p2_score")), w10, (asof,)),
    ("Part III index ix_score_rank (+ RiskIndex)", lambda: (drop_index("CountyRiskScore", "ix_try_score"), drop_index("CountyRiskScore", "ix_p2_score"), add_index("CountyRiskScore", "ix_score_rank", "ModelID, ConditionCode, AsOfDate, RiskIndex")), w10, (asof,)),
])
# write cost of the extra indexes (insert 20,000 quotes with and without ix_quote_customer)
def insert_cost():
    a = time.perf_counter()
    q("""INSERT INTO Quote (CustomerID, SeriesName, PlanName, CountyFIPS, QuotedAt, BaseModalPremium, QuotedModalPremium, Status)
         SELECT 1001 + MOD(n * 13, 200000), 'HEALTH', 'HOSP-BASE', %s, NOW(), 150, 150, 'OFFERED' FROM seq WHERE n <= 20000""", (COUNTY,))
    ms = (time.perf_counter() - a) * 1000
    q("DELETE FROM Quote WHERE QuotedAt >= CURRENT_DATE AND Status='OFFERED' AND CountyFIPS=%s", (COUNTY,))
    return round(ms, 1)
drop_index("Quote", "ix_quote_customer"); ins_without = insert_cost()
add_index("Quote", "ix_quote_customer", "CustomerID, QuotedAt"); ins_with = insert_cost(); drop_index("Quote", "ix_quote_customer")
part_info = q("""SELECT table_name, partition_name, table_rows FROM information_schema.partitions
                 WHERE table_schema='bench' AND table_name IN ('CountyMeasureHistory','QuoteArchive') ORDER BY table_name, partition_ordinal_position""")
idx_size = q("""SELECT table_name, ROUND(SUM(index_length)/1048576, 1), ROUND(SUM(data_length)/1048576, 1) FROM information_schema.tables
                WHERE table_schema='bench' AND table_name IN ('Quote','RateAdjustment','CountyMeasure','CountyRiskScore') GROUP BY table_name""")
version = q("SELECT VERSION()")[0][0]
json.dump(dict(fk_shared=sorted(FK_SHARED), mysql_version=version, load_seconds=load_s, sizes=sizes, runs=A.runs, results=results, insert_20k_ms=dict(without_index=ins_without, with_index=ins_with),
               partitions=[list(r) for r in part_info], index_mb=[list(r) for r in idx_size]),
          open(os.path.join(HERE, "bench_results.json"), "w"), indent=1, default=str)
print("insert 20k quotes: without index", ins_without, "ms; with index", ins_with, "ms")
print("MySQL", version)
