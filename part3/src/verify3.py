"""Project Part III verification (run after gen2.py, gen3.py and, for section 5, ml/train3.py).
1) Rebuild the verified Part II database (verify2.py) and MIGRATE it into the final normalized Part III schema.
2) Lossless-join proof: every decomposed Part II relation is rebuilt by joining its parts (p1_* views) and compared row by row.
3) Regression: the 17 Part I case queries and the 8 Part II hybrid queries rerun on the Part III schema.
4) Constraint tests for the Part III rules (N1-N10) plus the Part II governance tests.
5) Load the machine-learning outputs (model v2.0) and run the decision queries that use them.
6) Export the MySQL seed file and post-load checks."""
import sqlite3, json, csv, os, runpy, sys, io, contextlib, re

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
LAKE = os.path.join(os.path.dirname(HERE), "lake")
sys.path.insert(0, HERE)
import model3 as M3

# ---------- 1. Part II database (built and verified by verify2.py) ----------
with contextlib.redirect_stdout(io.StringIO()):
    g2 = runpy.run_path(os.path.join(HERE, "verify2.py"))
p2, src, P1_CASES, H2Q = g2["db"], g2["src"], g2["P1_CASES"], g2["H"]
p2_hybrid = {h["id"]: h["rows"] for h in g2["hyb"]}

db = sqlite3.connect(":memory:")
db.executescript(open(os.path.join(OUT, "insurance_physical_sqlite.sql")).read())
db.execute("PRAGMA foreign_keys = OFF")
cols = lambda con, t: [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
GENCOLS = {"PMID", "LocationZip5"}
migrated = {}
def copy(t, order=""):
    common = [c for c in cols(p2, t) if c in cols(db, t) and c not in GENCOLS]
    rows = p2.execute(f"SELECT {', '.join(common)} FROM {t} {order}").fetchall()
    db.executemany(f"INSERT INTO {t} ({', '.join(common)}) VALUES ({', '.join('?' * len(common))})", rows)
    migrated[t] = len(rows)
def derive(t, sql, key_cols):
    rows = p2.execute(sql).fetchall()
    keys = [r[:key_cols] for r in rows]
    assert len(keys) == len(set(keys)), f"{t}: the dependency behind the decomposition does not hold"
    db.executemany(f"INSERT INTO {t} VALUES ({', '.join('?' * len(rows[0]))})", rows)
    migrated[f"{t} (new, derived)"] = len(rows)

# new tables derived from the Part II rows (each assert re-proves the FD the split relies on)
derive("ProductSeries", "SELECT DISTINCT SeriesName, LineOfBusiness, NULL FROM ProductPlan", 1)
derive("CommissionTransfer", "SELECT DISTINCT AssociateID, StartDate, Reason FROM CommissionBeneficiary", 2)
derive("AccountService", "SELECT DISTINCT AccountID, CompanyCode, WritingNumber, SitCode, LastServiceDate FROM Account_Associate", 4)
derive("BenefitProductionUnit", "SELECT DISTINCT ContractNumber, BenefitSeq, AssociateID, HierUnitID FROM ProductionCredit", 3)
derive("BenefitCommission", "SELECT DISTINCT ContractNumber, BenefitSeq, CompanyCode, WritingNumber, SitCode, CommissionRate, CommissionSplitPct FROM Premium_MgmtContract", 5)
level = "CASE UnitLevel WHEN 'TERRITORY' THEN 1 WHEN 'STATEOP' THEN 2 WHEN 'DIVISION' THEN 3 WHEN 'REGION' THEN 4 ELSE 5 END"
for t in M3.E:
    if t in migrated or f"{t} (new, derived)" in migrated or t in ("ModelFeature", "ModelFairnessResult"):
        continue
    if t == "Contract":   # N2: BillingMode comes from the contract's premiums (one mode per contract, asserted)
        modes = dict(p2.execute("SELECT ContractNumber, MAX(BillingMode) FROM ContractPremium GROUP BY ContractNumber HAVING COUNT(DISTINCT BillingMode) = 1").fetchall())
        assert len(modes) == p2.execute("SELECT COUNT(DISTINCT ContractNumber) FROM ContractPremium").fetchone()[0], "R6 violated"
        common = [c for c in cols(p2, t) if c in cols(db, t)]
        rows = [r + (modes[r[0]],) for r in p2.execute(f"SELECT {', '.join(common)} FROM Contract").fetchall()]
        db.executemany(f"INSERT INTO Contract ({', '.join(common)}, BillingMode) VALUES ({', '.join('?' * (len(common) + 1))})", rows)
        migrated[t] = len(rows)
    elif t == "SalesHierarchy":
        copy(t, f"ORDER BY {level}, HierUnitID")      # parents first: trg_unit_level checks the parent's level
    else:
        copy(t)
db.commit()
db.execute("PRAGMA foreign_keys = ON")
fk_viol = db.execute("PRAGMA foreign_key_check").fetchall()
assert not fk_viol, fk_viol[:5]

# ---------- 2. Lossless-join proof ----------
lossless = []
for t in M3.P1_COMPAT:
    c2 = cols(p2, t)
    a = sorted(map(tuple, p2.execute(f"SELECT {', '.join(c2)} FROM {t}").fetchall()), key=str)
    b = sorted(map(tuple, db.execute(f"SELECT {', '.join(c2)} FROM p1_{t}").fetchall()), key=str)
    lossless.append(dict(relation=t, rows_part2=len(a), rows_rebuilt=len(b), identical=a == b))
    assert a == b, t

# ---------- 3. Regression ----------
def to_p3(sql):   # read the Part I shape of a decomposed relation from its rebuilt view
    for t in M3.P1_COMPAT:
        sql = re.sub(rf"\b{t}\b(?!\s*\()", f"p1_{t}", sql)
    return sql
regression = []
for c in P1_CASES:
    before = [list(r) for r in src.execute(c["sql"]).fetchall()]
    after = [list(r) for r in db.execute(to_p3(c["sql"])).fetchall()]
    regression.append(dict(id=c["id"], rel=c["rel"], rows=len(after), identical=before == after))
hyb_reg = []
for h in H2Q:
    rows = [list(r) for r in db.execute(h["sql"]).fetchall()]
    hyb_reg.append(dict(id=h["id"], rows=len(rows), identical=rows == p2_hybrid[h["id"]]))
print("lossless:", sum(x["identical"] for x in lossless), "/", len(lossless), "| Part I regression:", sum(r["identical"] for r in regression), "/", len(regression),
      "| Part II hybrid regression:", sum(h["identical"] for h in hyb_reg), "/", len(hyb_reg))

# ---------- 4. Constraint tests ----------
docid_c1 = db.execute("SELECT DocumentID FROM Document WHERE StorageURI LIKE '%wearable_c1%'").fetchone()[0]
a_long = db.execute("SELECT AssetID FROM DataAsset WHERE StorageURI LIKE '%county_measures_long%'").fetchone()[0]
NEG = [
 ("T1", "N1: a contract's line of business must match its product series", "INSERT INTO Contract (ContractNumber, LineOfBusiness, SeriesName, PlanName, AccountID, AppSignDate, IssueDate, ActivityStatus, BillingMethod, BillingMode) SELECT 'X-1', 'LIFE', SeriesName, PlanName, NULL, '2026-01-01', '2026-01-02', 'ACTIVE', 'DIRECT', 'MONTHLY' FROM ProductPlan WHERE SeriesName = (SELECT SeriesName FROM ProductSeries WHERE LineOfBusiness = 'AH' LIMIT 1) LIMIT 1"),
 ("T2", "N1: a plan must belong to a known series", "INSERT INTO ProductPlan (SeriesName, PlanName, PlanKind) VALUES ('NOSUCH', 'P', 'BASE')"),
 ("T3", "N2: billing mode is one of the allowed contract modes", "UPDATE Contract SET BillingMode = 'DAILY' WHERE ContractNumber = (SELECT MIN(ContractNumber) FROM Contract)"),
 ("T4", "N3: production credit needs the benefit's production unit", "INSERT INTO ProductionCredit VALUES ('K-1001', 1, 'P01', 999, 100.0)"),
 ("T5", "N4: commission rate is a percentage", "UPDATE BenefitCommission SET CommissionRate = 150 WHERE rowid = 1"),
 ("T6", "N5: an heir's share needs a recorded transfer", "INSERT INTO CommissionBeneficiary VALUES (1, 2, '1999-01-01', 50.0)"),
 ("T7", "N6: a role on an account needs the SitCode's service relationship", "INSERT INTO Account_Associate VALUES (999, 'COL', 'W-GA-1005', 'B', 'SERVICING', '2026-01-01', NULL)"),
 ("T8", "N7: two routings for one account, line and class cannot overlap", "INSERT INTO Account_BillingAccount SELECT AccountID, BillingAccountID, LineOfBusiness, 'ALL', StartDate, NULL FROM Account_BillingAccount WHERE EmployeeClass = 'ALL' AND EndDate IS NULL LIMIT 1"),
 ("T9", "N7: the second candidate key (same account, line, class and start date)", "INSERT INTO Account_BillingAccount SELECT AccountID, (SELECT MAX(BillingAccountID) FROM BillingAccount), LineOfBusiness, EmployeeClass, StartDate, EndDate FROM Account_BillingAccount LIMIT 1"),
 ("T10", "N8: SSNType is SSN or TIN", "UPDATE Customer SET SSNType = 'XYZ' WHERE CustomerID = 1"),
 ("T11", "N10: a unit sits one level below its parent (no skipped level)", "INSERT INTO SalesHierarchy (HierUnitID, UnitLevel, UnitName, ParentUnitID, StateCode, CoordinatorID, StartDate) SELECT 990, 'DISTRICT', 'Skip test', HierUnitID, NULL, NULL, '2026-01-01' FROM SalesHierarchy WHERE UnitLevel = 'STATEOP' LIMIT 1"),
 ("T12", "Part II: wellness data needs an active consent", f"INSERT INTO CustomerFactorObservation VALUES (1,'SHORT_SLEEP','2026-10-05',6.2,{docid_c1})"),
 ("T13", "Part II: health history needs HEALTH_HISTORY consent", "INSERT INTO CustomerCondition VALUES (6,'DIABETES','DECLARED','2026-01-01',NULL)"),
 ("T14", "Part II: an APPROVED rate factor needs a named approver", "INSERT INTO RateAdjustment (RateAdjID, SeriesName, PlanName, CountyFIPS, EffectiveDate, Factor, ModelID, Status) VALUES (9001,'HEALTH','HOSP-BASE','13215','2027-06-01',1.02,1,'APPROVED')"),
 ("T15", "Part II: rate factors are bounded 0.80-1.25", "INSERT INTO RateAdjustment (RateAdjID, SeriesName, PlanName, CountyFIPS, EffectiveDate, Factor, ModelID, Status) VALUES (9002,'HEALTH','HOSP-BASE','13215','2027-06-01',1.50,1,'PROPOSED')"),
 ("T16", "Part II: county measures reference a known county", f"INSERT INTO CountyMeasure VALUES ('99999','PLACES_DIABETES',2022,10.0,{a_long})"),
]
neg = []
for i, rule, sql in NEG:
    try:
        n = db.execute(sql).rowcount
        neg.append(dict(id=i, rule=rule, ok=False, outcome=f"ACCEPTED ({n} rows) - gap"))
        db.rollback()
    except sqlite3.Error as e:
        neg.append(dict(id=i, rule=rule, ok=True, outcome=f"Rejected - {e}"))
db.rollback()
for n in neg: print(n["id"], "OK" if n["ok"] else "FAIL", n["outcome"][:100])
assert all(n["ok"] for n in neg)

# ---------- 5. Machine-learning outputs (model v2.0, produced by ml/train3.py from the gold zone) ----------
ML = os.path.join(LAKE, "gold", "ml")
ml_loaded = os.path.exists(os.path.join(ML, "model_registry_v2_0.json"))
decision = []
if ml_loaded:
    reg = json.load(open(os.path.join(ML, "model_registry_v2_0.json")))
    addp = os.path.join(LAKE, "_catalog", "catalog_p3_additions.json")
    if os.path.exists(addp):   # Part III lake growth (lake3.py): Parquet zone, model artifacts, lineage, data quality
        add = json.load(open(addp))
        db.executemany("INSERT INTO DataAsset VALUES (?,?,?,?,?,?,?,?,?,?)", [(a["AssetID"], a["SourceCode"], a["Zone"], a["StorageURI"], a["FileFormat"], a["IngestedAt"],
                        a["RecordCount"], a["ByteSize"], a["ContentSHA256"], json.dumps(a["SchemaJSON"]) if a["SchemaJSON"] else None) for a in add["assets"]])
        db.executemany("INSERT INTO AssetLineage VALUES (?,?,?)", [(l["InputAssetID"], l["OutputAssetID"], l["TransformName"]) for l in add["lineage"]])
        db.executemany("INSERT INTO DataQualityResult VALUES (?,?,?,?,?)", [(d["AssetID"], d["RuleName"], d["CheckedAt"], d["Passed"], d["FailedRecords"]) for d in add["data_quality"]])
    feat_asset = db.execute("SELECT AssetID FROM DataAsset WHERE StorageURI LIKE '%county_features_wide%'").fetchone()[0]
    db.execute("INSERT INTO ModelVersion VALUES (2, ?, ?, ?, ?, ?, 'CANDIDATE', ?)",
               (reg["ModelName"], reg["Version"], reg["Algorithm"], feat_asset, reg["TrainedAt"], json.dumps(reg["Metrics"])))
    db.executemany("INSERT INTO ModelFeature VALUES (2,?,?,?,?)", [(f["MeasureCode"], f["FeatureRole"], f["SelectionReason"], f["Importance"]) for f in reg["Features"]])
    for r in csv.DictReader(open(os.path.join(ML, "county_predictions_v2_0.csv"))):
        db.execute("INSERT INTO CountyRiskScore VALUES (?,?,2,?,?,?,?,?,?)", (r["county_fips"], r["condition_code"], reg["AsOfDate"], float(r["risk_index"]),
                   float(r["percentile_rank"]), float(r["observed"]), float(r["predicted"]), float(r["residual"])))
    nxt = db.execute("SELECT MAX(RateAdjID) FROM RateAdjustment").fetchone()[0]
    for i, r in enumerate(csv.DictReader(open(os.path.join(ML, "rate_adjustment_proposals_v2_0.csv"))), start=nxt + 1):
        db.execute("INSERT INTO RateAdjustment (RateAdjID, SeriesName, PlanName, CountyFIPS, EffectiveDate, Factor, ModelID, Status) VALUES (?,?,?,?,?,?,2,'PROPOSED')",
                   (i, r["series"], r["plan"], r["county_fips"], reg["EffectiveDate"], float(r["factor"])))
    db.executemany("INSERT INTO ModelFairnessResult VALUES (2,?,?,?,?,?,?,?)",
                   [(f["GroupAttribute"], f["GroupValue"], f["ConditionCode"], f["Counties"], f["MeanResidual"], f["MAE"], f["MeanRateFactor"]) for f in reg["Fairness"]])
    db.commit()
    assert not db.execute("PRAGMA foreign_key_check").fetchall()
    DQ = [
     dict(id="D1", title="Model v1.0 (Part II index) vs v2.0 (Part III machine learning): proposed rate factor for the case-study counties",
          sql="""SELECT g.CountyName||', '||g.StateCode AS county, r1.Factor AS factor_v1, r2.Factor AS factor_v2, ROUND(r2.Factor - r1.Factor, 4) AS change
FROM GeoCounty g JOIN RateAdjustment r1 ON r1.CountyFIPS = g.CountyFIPS AND r1.ModelID = 1 JOIN RateAdjustment r2 ON r2.CountyFIPS = g.CountyFIPS AND r2.ModelID = 2
WHERE g.CountyFIPS IN ('13215','01073','12095','34017','34023','36093','36119') ORDER BY factor_v2 DESC"""),
     dict(id="D2", title="Care-management targets: counties whose diabetes prevalence is far above what their risk factors predict",
          sql="""SELECT g.CountyName||', '||g.StateCode AS county, s.ObservedValue AS observed_pct, s.PredictedValue AS predicted_pct, s.ResidualValue AS excess_pts
FROM CountyRiskScore s JOIN GeoCounty g USING (CountyFIPS) WHERE s.ModelID = 2 AND s.ConditionCode = 'DIABETES' ORDER BY s.ResidualValue DESC LIMIT 8"""),
     dict(id="D3", title="Which lake measures drive the model (feature selection recorded in the database)",
          sql="""SELECT f.MeasureCode, m.MeasureName, f.FeatureRole, f.Importance, f.SelectionReason FROM ModelFeature f JOIN Measure m USING (MeasureCode)
WHERE f.ModelID = 2 ORDER BY CASE f.FeatureRole WHEN 'TARGET' THEN 0 WHEN 'FEATURE' THEN 1 WHEN 'DROPPED' THEN 2 ELSE 3 END, f.Importance DESC"""),
     dict(id="D5", title="Lineage of a v2.0 rate factor: proposal -> predictions -> model -> features -> public sources (DIKW traceability)",
          sql="""WITH RECURSIVE up(AssetID, depth) AS (
  SELECT AssetID, 0 FROM DataAsset WHERE StorageURI LIKE '%rate_adjustment_proposals_v2_0%'
  UNION ALL SELECT l.InputAssetID, up.depth + 1 FROM AssetLineage l JOIN up ON l.OutputAssetID = up.AssetID)
SELECT DISTINCT up.depth, a.Zone, a.FileFormat, substr(a.StorageURI, instr(a.StorageURI, '.net/') + 5) AS path, a.SourceCode
FROM up JOIN DataAsset a USING (AssetID) ORDER BY up.depth, path"""),
     dict(id="D4", title="Fairness audit: model error and proposed rate factor by county income quartile (diabetes)",
          sql="""SELECT GroupValue, Counties, MeanResidual, MAE, MeanRateFactor FROM ModelFairnessResult
WHERE ModelID = 2 AND GroupAttribute = 'INCOME_QUARTILE' AND ConditionCode = 'DIABETES' ORDER BY GroupValue"""),
    ]
    for d in DQ:
        cur = db.execute(d["sql"]); dc = [x[0] for x in cur.description]; dr = [list(r) for r in cur.fetchall()]
        assert dr, d["id"]
        decision.append(dict(d, cols=dc, rows=dr))
        print(f"\n[{d['id']}] {d['title']}\n  " + " | ".join(dc))
        for r in dr[:8]: print("  " + " | ".join(str(x) for x in r))

# ---------- 6. Results, MySQL seed file and post-load checks ----------
counts = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in M3.E}
res = dict(migrated=migrated, fk_violations=0, lossless=lossless, regression=regression, hybrid_regression=hyb_reg, neg=neg, ml_loaded=ml_loaded,
           decision=decision, counts=counts)
json.dump(res, open(os.path.join(OUT, "verification3_results.json"), "w"), indent=1, default=str)
def lit(v):
    if v is None: return "NULL"
    if isinstance(v, (int, float)): return repr(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"
level_order = {"SalesHierarchy": f"ORDER BY {level}, HierUnitID"}
with open(os.path.join(OUT, "seed_data_p3_mysql.sql"), "w") as f:
    f.write("-- Verified seed data for the Part III physical schema (load after insurance_physical_mysql.sql).\n"
            "-- Tables in dependency order; triggers stay active, FK checks are switched off only for the bulk load.\nSET FOREIGN_KEY_CHECKS = 0;\n")
    first = ["ProductSeries", "ProductPlan", "SalesHierarchy"]
    for t in first + [t for t in M3.E if t not in first]:
        cl = [c for c in cols(db, t) if c not in GENCOLS]
        rows = db.execute(f"SELECT {', '.join(cl)} FROM {t} {level_order.get(t, '')}").fetchall()
        for i in range(0, len(rows), 200):
            f.write(f"INSERT INTO {t} ({', '.join(cl)}) VALUES\n" + ",\n".join("(" + ", ".join(lit(v) for v in r) + ")" for r in rows[i:i + 200]) + ";\n")
    f.write("SET FOREIGN_KEY_CHECKS = 1;\nCALL sp_refresh_county_features();\nCALL sp_refresh_account_portfolio();\nCALL sp_refresh_current_rate();\n")
q = [f"SELECT 'rows {t}' AS check_name, {counts[t]} AS expected, (SELECT COUNT(*) FROM {t}) AS actual" for t in M3.E]
for r in M3.REL:
    cond = " AND ".join(f"c.{a} = p.{b}" for a, b in zip(r["ccols"], r["pcols"]))
    notnull = " AND ".join(f"c.{a} IS NOT NULL" for a in r["ccols"])
    q.append(f"SELECT 'orphans {r['child']}({','.join(r['ccols'])}) -> {r['parent']}', 0, "
             f"(SELECT COUNT(*) FROM {r['child']} c WHERE {notnull} AND NOT EXISTS (SELECT 1 FROM {r['parent']} p WHERE {cond}))")
for t in M3.P1_COMPAT:
    q.append(f"SELECT 'lossless p1_{t}', {counts[t] if t not in ('ProductPlan',) else counts['ProductPlan']}, (SELECT COUNT(*) FROM p1_{t})")
q.append(f"SELECT 'summary mv_county_features', {db.execute('SELECT COUNT(DISTINCT CountyFIPS) FROM CountyMeasure').fetchone()[0]}, (SELECT COUNT(*) FROM mv_county_features)")
q.append(f"SELECT 'summary mv_account_portfolio', {counts['Account']}, (SELECT COUNT(*) FROM mv_account_portfolio)")
with open(os.path.join(OUT, "post_load_checks_p3.sql"), "w") as f:
    f.write("-- Run after seed_data_p3_mysql.sql. Every row must show OK; the last line summarizes.\n")
    f.write("SELECT check_name, expected, actual, IF(expected = actual, 'OK', 'MISMATCH') AS status FROM (\n  " + "\n  UNION ALL ".join(q) + "\n) chk ORDER BY status DESC, check_name;\n")
    f.write("SELECT SUM(expected = actual) AS checks_ok, SUM(expected <> actual) AS checks_failed FROM (\n  " + "\n  UNION ALL ".join(q) + "\n) chk;\n")
print(f"\nmigrated {sum(migrated.values())} rows into {len([t for t in counts if counts[t]])} tables; total rows {sum(counts.values())}; post-load checks {len(q)}")
