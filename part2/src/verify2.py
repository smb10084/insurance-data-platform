"""Project Part II verification.
1) Rebuild the Part I case database (17 slide cases) and MIGRATE it into the optimized Part II schema.
2) Load the data lake (catalog, measures, documents, NLP, wearables, model outputs) into the hybrid tables.
3) Regression: rerun every Part I case query unchanged on the optimized schema.
4) Hybrid queries joining structured and unstructured / external data, and constraint tests."""
import sqlite3, json, csv, os, runpy, sys, io, contextlib

HERE = os.path.dirname(os.path.abspath(__file__))
P1 = os.path.join(HERE, "part1")
OUT = os.path.join(HERE, "out")
LAKE = os.path.join(os.path.dirname(HERE), "lake")
sys.path.insert(0, HERE)
from model2 import P1_TABLES

# ---------- 1. Part I source database ----------
sys.argv = [os.path.join(P1, "verify.py"), os.path.join(P1, "insurance_edm_sqlite.sql"), os.devnull]
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(os.path.join(P1, "verify.py"))
src, P1_CASES = g["db"], g["CASES"]

db = sqlite3.connect(":memory:")
db.executescript(open(os.path.join(OUT, "insurance_hybrid_sqlite.sql")).read())
db.execute("PRAGMA foreign_keys = OFF")
cols = lambda con, t: [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
migrated = {}
for t in P1_TABLES:
    common = [c for c in cols(src, t) if c in cols(db, t) and c != "PMID"]
    rows = src.execute(f"SELECT {', '.join(common)} FROM {t}").fetchall()
    if t == "SalesHierarchy":   # O3c: StateCode only on STATEOP rows
        i, j = common.index("StateCode"), common.index("UnitLevel")
        rows = [tuple(None if (k == i and r[j] != "STATEOP") else v for k, v in enumerate(r)) for r in rows]
    db.executemany(f"INSERT INTO {t} ({', '.join(common)}) VALUES ({', '.join('?' * len(common))})", rows)
    migrated[t] = len(rows)
lic = src.execute("SELECT DISTINCT AssociateID, LicenseState, LicenseNumber, IssueDate, ExpirationDate FROM WritingNumber").fetchall()
db.executemany("INSERT INTO License VALUES (?,?,?,?,?)", lic)
migrated["License (new, O3a)"] = len(lic)

# ---------- 2. Load the data lake ----------
cat = json.load(open(os.path.join(LAKE, "_catalog", "catalog.json")))
ins = lambda t, rows: db.executemany(f"INSERT INTO {t} VALUES ({','.join('?' * len(rows[0]))})", rows) if rows else None
ins("DataSource", [tuple(s[k] for k in ("SourceCode", "SourceName", "Publisher", "AccessURL", "License", "RefreshCadence", "Classification", "DataSteward")) for s in cat["sources"]])
ins("DataAsset", [(a["AssetID"], a["SourceCode"], a["Zone"], a["StorageURI"], a["FileFormat"], a["IngestedAt"], a["RecordCount"], a["ByteSize"], a["ContentSHA256"],
                   json.dumps(a["SchemaJSON"]) if a["SchemaJSON"] else None) for a in cat["assets"]])
ins("AssetLineage", [(l["InputAssetID"], l["OutputAssetID"], l["TransformName"]) for l in cat["lineage"]])
ins("DataQualityResult", [(d["AssetID"], d["RuleName"], d["CheckedAt"], d["Passed"], d["FailedRecords"]) for d in cat["data_quality"]])
aid = {os.path.basename(a["LocalPath"]): a["AssetID"] for a in cat["assets"]}
aid["ins_aps"] = next(a["AssetID"] for a in cat["assets"] if a["SourceCode"] == "INS_APS" and a["Zone"] == "BRONZE")
aid["ins_well"] = next(a["AssetID"] for a in cat["assets"] if a["SourceCode"] == "INS_WELL" and a["Zone"] == "BRONZE")
ins("GeoCounty", [tuple(r.values()) for r in csv.DictReader(open(os.path.join(LAKE, "silver/county_measures/geo_county.csv")))])
ins("GeoZip", sorted({(z[0], z[1], z[2]) for z in cat["zips"]}))
ins("ZipCounty", [(z[0], z[3], z[4]) for z in cat["zips"]])
COND = [("CARDIOVASCULAR", "Cardiovascular disease", "I00-I99"), ("DIABETES", "Diabetes", "E08-E13"), ("CANCER", "Tumor / cancer", "C00-D49"),
        ("HYPERLIPIDEMIA", "Hyperlipidemia", "E78"), ("OBESITY", "Obesity", "E66"), ("CHRONIC_RESP", "Chronic respiratory disease", "J40-J47")]
ins("ChronicCondition", COND)
ins("RiskFactor", [(k, v["name"], v["cls"]) for k, v in cat["factors"].items()])
ins("ConditionRiskFactor", [(c, f, d, w) for c, fs in cat["condition_risk_factors"].items() for f, d, w in fs])
ins("Measure", [(m["MeasureCode"], m["MeasureName"], m["Unit"], m["ConditionCode"], m["FactorCode"], m["SourceCode"]) for m in cat["measures"]])
a_long = aid["county_measures_long.csv"]
ins("CountyMeasure", [(r["county_fips"], r["measure_code"], int(r["period_year"]), float(r["value"]), a_long)
                      for r in csv.DictReader(open(os.path.join(LAKE, "silver/county_measures/county_measures_long.csv")))])
docid = {}
for i, d in enumerate(cat["documents"], start=1):
    docid[d["key"]] = i
    a = aid["ins_aps"] if d["doc_type"] in ("APS", "UW_NOTE") else aid["ins_well"] if d["doc_type"] == "WEARABLE" else aid["literature.jsonl"]
    db.execute("INSERT INTO Document (DocumentID, DocType, AssetID, StorageURI, MimeType, ContentSHA256, DocumentDate, Classification, MetadataJSON) VALUES (?,?,?,?,?,?,?,?,?)",
               (i, d["doc_type"], a, d["uri"], d["mime"], d["sha"], d["date"], d["classification"], json.dumps(d.get("meta")) if d.get("meta") else None))
    if d["customer"]:
        db.execute("INSERT INTO CustomerDocument VALUES (?,?,?)", (d["customer"], i, "WELLNESS" if d["doc_type"] == "WEARABLE" else "UNDERWRITING"))
for d in cat["documents"]:   # literature: condition tags from MeSH (structured extraction)
    if d["doc_type"] == "LITERATURE":
        db.execute("INSERT INTO DocumentCondition VALUES (?,?,?,?,?)", (docid[d["key"]], d["meta"]["condition"], "MESH", 0, 1.0))
ins("DocumentCondition", [(docid[n["doc_key"]], n["condition_code"], "KEYWORD", n["negated"], n["confidence"]) for n in cat["nlp"]])
db.commit()                          # PRAGMA foreign_keys is a no-op inside an open transaction
db.execute("PRAGMA foreign_keys = ON")
assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1

# governance: consents, then health history and wearable observations (triggers enforce consent)
ins("CustomerConsent", [(2, "HEALTH_HISTORY", "2024-03-01", None), (2, "WELLNESS_DATA", "2026-09-01", None), (7, "HEALTH_HISTORY", "2023-01-05", None),
                        (1, "HEALTH_HISTORY", "2020-08-01", None), (1, "WELLNESS_DATA", "2026-09-01", "2026-09-20"), (13, "HEALTH_HISTORY", "2026-03-01", None)])
for n in cat["nlp"]:
    if not n["negated"] and n["confidence"] >= 0.85:
        d = next(x for x in cat["documents"] if x["key"] == n["doc_key"])
        db.execute("INSERT OR IGNORE INTO CustomerCondition VALUES (?,?,?,?,?)", (n["customer_id"], n["condition_code"], "APS", d["date"], docid[n["doc_key"]]))
blocked = []
for w in cat["weekly"]:
    try:
        db.execute("INSERT INTO CustomerFactorObservation VALUES (?,?,?,?,?)", (w["customer_id"], w["factor_code"], w["week_start"], w["value"], docid[f"wearable_c{w['customer_id']}"]))
    except sqlite3.IntegrityError as e:
        blocked.append((w["customer_id"], w["week_start"], w["factor_code"], str(e)))
db.executemany("UPDATE Customer SET ResidenceZip=? WHERE CustomerID=?", [("31904", 2), ("31909", 1), ("35203", 13), ("32803", 6), ("07302", 7), ("07302", 8), ("07302", 9)])

# analytics outputs
db.execute("INSERT INTO ModelVersion VALUES (1,'county_chronic_risk_index','1.0','weighted z-score index (0.6 outcome + 0.4 factors)',?,?,'APPROVED',?)",
           (aid["county_features_wide.csv"], "2026-11-18T21:30:00", json.dumps({"counties": 376, "conditions": 6, "protected_attributes_used": False, "reviewed_by": "Model Risk Committee"})))
ins("CountyRiskScore", [(r["county_fips"], r["condition_code"], 1, "2026-11-18", float(r["risk_index"]), float(r["percentile_rank"]))
                        for r in csv.DictReader(open(os.path.join(LAKE, "gold/risk/county_risk_index_v1_0.csv")))])
rate = list(csv.DictReader(open(os.path.join(LAKE, "gold/risk/rate_adjustment_proposals_v1_0.csv"))))
TOP = max(rate, key=lambda r: float(r["factor"]))["county_fips"]          # highest-risk county in scope
CASE_COUNTIES = {"13215", "01073", "12095", "34017", "34023", "36093", "36119", TOP}
for i, r in enumerate(rate, start=1):
    approved = r["county_fips"] in CASE_COUNTIES
    db.execute("INSERT INTO RateAdjustment VALUES (?,?,?,?,?,?,?,?,?,?)", (i, r["lob"], r["series"], r["plan"], r["county_fips"], "2027-01-01", float(r["factor"]), 1,
                                                                        "APPROVED" if approved else "PROPOSED", "J. Rivera, FSA" if approved else None))
base = 150.00   # the lecture's example: a $150 monthly quote that rises when the assessed risk is higher
for qid, (cid, fips) in enumerate([(2, "13215"), (7, "34017"), (6, "12095"), (13, "01073"), (None, "36119"), (None, TOP)], start=1):
    rid, fac = db.execute("SELECT RateAdjID, Factor FROM RateAdjustment WHERE CountyFIPS=? AND Status='APPROVED'", (fips,)).fetchone()
    db.execute("INSERT INTO Quote VALUES (?,?,?,?,?,?,?,?,?,?,?)", (qid, cid, "AH", "HEALTH", "HOSP-BASE", fips, "2027-01-04T10:00:00", base, rid, round(base * fac, 2), "OFFERED"))
db.commit()
fk_viol = db.execute("PRAGMA foreign_key_check").fetchall()

# ---------- 3. Regression: Part I cases on the optimized schema ----------
regression = []
for c in P1_CASES:
    before = [list(r) for r in src.execute(c["sql"]).fetchall()]
    after = [list(r) for r in db.execute(c["sql"]).fetchall()]
    regression.append(dict(id=c["id"], rel=c["rel"], rows=len(after), identical=before == after))

# ---------- 4. Hybrid queries ----------
H = [
 dict(id="H1", title="Customer 360: own health history (from documents) next to the residence county's prevalence",
      purpose="Relates a policyholder (structured, Part I) to unstructured physician statements (NLP output) and to external county data (CDC PLACES).",
      sql="""SELECT c.CustFirstName||' '||c.CustLastName AS customer, g.CountyName||', '||g.StateCode AS county, cc.ConditionCode AS condition_from_aps,
 (SELECT ROUND(AVG(cm.MeasureValue),1) FROM CountyMeasure cm JOIN Measure m USING (MeasureCode) WHERE cm.CountyFIPS=g.CountyFIPS AND m.ConditionCode=cc.ConditionCode) AS county_prev_pct,
 (SELECT ROUND(AVG(cm.MeasureValue),1) FROM CountyMeasure cm JOIN Measure m USING (MeasureCode) JOIN GeoCounty g2 USING (CountyFIPS) WHERE g2.StateCode=g.StateCode AND m.ConditionCode=cc.ConditionCode) AS state_avg_pct,
 d.StorageURI AS evidence_document
FROM Customer c JOIN v_customer_county vc USING (CustomerID) JOIN GeoCounty g ON g.CountyFIPS=vc.CountyFIPS
JOIN CustomerCondition cc USING (CustomerID) JOIN Document d ON d.DocumentID=cc.EvidenceDocumentID
ORDER BY c.CustomerID, cc.ConditionCode"""),
 dict(id="H2", title="Group exposure: employer accounts, their members, and the chronic-risk index where they are located",
      purpose="Joins Account / Account_Member (Part I) through ZIP-county to model output (CountyRiskScore) - the kind of insight that feeds group underwriting.",
      sql="""SELECT a.AccountName||' ['||a.CompanyCode||']' AS account, g.CountyName||', '||g.StateCode AS county, COUNT(DISTINCT m.CustomerID) AS current_members,
 MAX(CASE WHEN r.ConditionCode='DIABETES' THEN ROUND(r.PercentileRank*100) END) AS diabetes_pctile,
 MAX(CASE WHEN r.ConditionCode='CARDIOVASCULAR' THEN ROUND(r.PercentileRank*100) END) AS cardio_pctile
FROM Account a JOIN ZipCounty z ON z.Zip=substr(a.LocationZip,1,5) JOIN GeoCounty g ON g.CountyFIPS=z.CountyFIPS
LEFT JOIN Account_Member m ON m.AccountID=a.AccountID AND m.EndDate IS NULL
JOIN CountyRiskScore r ON r.CountyFIPS=g.CountyFIPS AND r.ModelID=1
GROUP BY a.AccountID ORDER BY diabetes_pctile DESC, account"""),
 dict(id="H3", title="Explain a quote end to end (DIKW lineage): quote -> rate factor -> model -> lake assets -> public source",
      purpose="Shows how an insight in the lake becomes a decision in the transactional system and can be traced back for audit and fairness review.",
      sql="""SELECT q.QuoteID, COALESCE(c.CustFirstName,'(prospect)') AS customer, g.CountyName||', '||g.StateCode AS county, q.BaseModalPremium, ra.Factor, q.QuotedModalPremium,
 mv.ModelName||' v'||mv.Version AS model, ra.ApprovedBy, ta.Zone||':'||substr(ta.StorageURI, instr(ta.StorageURI,'/risk')+1) AS training_asset,
 (SELECT GROUP_CONCAT(DISTINCT ds.SourceCode) FROM AssetLineage l JOIN DataAsset s ON s.AssetID=l.InputAssetID JOIN AssetLineage l2 ON l2.OutputAssetID=s.AssetID
   JOIN DataAsset b ON b.AssetID=l2.InputAssetID JOIN DataSource ds ON ds.SourceCode=b.SourceCode WHERE l.OutputAssetID=ta.AssetID) AS public_sources
FROM Quote q LEFT JOIN Customer c USING (CustomerID) JOIN GeoCounty g ON g.CountyFIPS=q.CountyFIPS JOIN RateAdjustment ra USING (RateAdjID)
JOIN ModelVersion mv ON mv.ModelID=ra.ModelID JOIN DataAsset ta ON ta.AssetID=mv.TrainingAssetID ORDER BY q.QuotedModalPremium DESC"""),
 dict(id="H4", title="Unstructured document retrieval with NLP tags (bytes stay in the lake; the database holds URI + metadata)",
      purpose="Underwriter workbench: list a customer's documents, where they are stored, their classification, and the conditions extracted from them.",
      sql="""SELECT c.CustFirstName AS customer, d.DocType, d.DocumentDate, d.Classification, substr(d.StorageURI,1,60)||'...' AS lake_uri,
 COALESCE((SELECT GROUP_CONCAT(dc.ConditionCode||CASE dc.Negated WHEN 1 THEN '(neg)' ELSE '' END, ', ') FROM DocumentCondition dc WHERE dc.DocumentID=d.DocumentID),'-') AS nlp_tags
FROM CustomerDocument cd JOIN Customer c USING (CustomerID) JOIN Document d USING (DocumentID) ORDER BY c.CustomerID, d.DocumentDate"""),
 dict(id="H5", title="Research evidence base per chronic condition (semi-structured literature metadata via the promoted JSON column)",
      purpose="Literature is stored as JSON metadata; PMID is promoted to an indexed generated column (O1) and MeSH tags drive the condition link.",
      sql="""SELECT dc.ConditionCode, COUNT(*) AS articles, MIN(substr(d.DocumentDate,1,4))||'-'||MAX(substr(d.DocumentDate,1,4)) AS years,
 (SELECT d2.PMID FROM Document d2 JOIN DocumentCondition x ON x.DocumentID=d2.DocumentID WHERE x.ConditionCode=dc.ConditionCode AND x.Method='MESH' ORDER BY d2.DocumentDate DESC LIMIT 1) AS latest_pmid
FROM DocumentCondition dc JOIN Document d USING (DocumentID) WHERE dc.Method='MESH' GROUP BY dc.ConditionCode ORDER BY dc.ConditionCode"""),
 dict(id="H6", title="Individual changeable factors from a consented wearable feed vs. the county baseline",
      purpose="Semi-structured JSON (daily) -> weekly structured observations; compares Keith's short sleep with the share of short sleepers in his county.",
      sql="""SELECT c.CustFirstName AS customer, o.ObservedWeek, o.FactorCode, o.ObservedValue,
 CASE o.FactorCode WHEN 'SHORT_SLEEP' THEN (SELECT cm.MeasureValue||'% adults <7h' FROM CountyMeasure cm WHERE cm.CountyFIPS=vc.CountyFIPS AND cm.MeasureCode='PLACES_SLEEP')
   ELSE (SELECT cm.MeasureValue||'% inactive' FROM CountyMeasure cm WHERE cm.CountyFIPS=vc.CountyFIPS AND cm.MeasureCode='PLACES_LPA') END AS county_baseline
FROM CustomerFactorObservation o JOIN Customer c USING (CustomerID) JOIN v_customer_county vc USING (CustomerID) ORDER BY c.CustomerID, o.FactorCode, o.ObservedWeek"""),
 dict(id="H7", title="Governance dashboard: assets by zone and classification, data-quality findings, consent coverage",
      purpose="Metadata management and data quality are first-class tables, so governance is queryable (spec: DIKW governance).",
      sql="""SELECT ds.Classification, a.Zone, COUNT(*) AS assets, SUM(a.RecordCount) AS records,
 SUM((SELECT COUNT(*) FROM DataQualityResult q WHERE q.AssetID=a.AssetID)) AS dq_checks,
 SUM((SELECT COUNT(*) FROM DataQualityResult q WHERE q.AssetID=a.AssetID AND q.Passed=0)) AS dq_findings
FROM DataAsset a JOIN DataSource ds USING (SourceCode) GROUP BY ds.Classification, a.Zone ORDER BY ds.Classification, a.Zone"""),
 dict(id="H8", title="Views that replaced derived attributes and redundant columns (O3b, O3c)",
      purpose="Derived premium and commission figures and the inherited StateCode are computed, not stored.",
      sql="""SELECT 'v_account_portfolio' AS view_name, AccountName AS item, TotalPolicyCount||' policies, $'||AnnualizedPremium||'/yr' AS value FROM v_account_portfolio WHERE TotalPolicyCount>0
UNION ALL SELECT 'v_commission', ContractNumber||'/'||BenefitSeq||'/'||PremiumCode, '$'||CommissionAmount FROM v_commission WHERE ContractNumber='K-1001'
UNION ALL SELECT 'v_sales_hierarchy', UnitName||' ('||UnitLevel||')', StateCode FROM v_sales_hierarchy WHERE UnitLevel='DISTRICT'"""),
]
hyb = []
for h in H:
    cur = db.execute(h["sql"]); hc = [d[0] for d in cur.description]; hr = [list(r) for r in cur.fetchall()]
    assert hr, h["id"]
    hyb.append(dict(h, cols=hc, rows=hr))

NEG = [
 ("N1", "Wellness data cannot be stored after consent is revoked (governance trigger)", "INSERT INTO CustomerFactorObservation VALUES (1,'SHORT_SLEEP','2026-10-05',6.2,"+str(docid['wearable_c1'])+")"),
 ("N2", "Health history needs HEALTH_HISTORY consent (Oliver Warbucks has none)", "INSERT INTO CustomerCondition VALUES (6,'DIABETES','DECLARED','2026-01-01',NULL)"),
 ("N3", "Base benefit plan must equal the contract plan (O6 controlled redundancy)", "INSERT INTO ContractBenefit VALUES ('S-4001',1,'LIFE','TERM','TERM20','COL','W-AL-2005','A','2026-03-10','ACTIVE')"),
 ("N4", "An APPROVED rate factor needs a named approver (human-in-the-loop)", "INSERT INTO RateAdjustment VALUES (9001,'AH','HEALTH','HOSP-BASE','13215','2027-06-01',1.02,1,'APPROVED',NULL)"),
 ("N5", "Rate factors are bounded (0.80-1.25) so a model error cannot reprice the book", "INSERT INTO RateAdjustment VALUES (9002,'AH','HEALTH','HOSP-BASE','13215','2027-06-01',1.50,1,'PROPOSED',NULL)"),
 ("N6", "A measure quantifies either a condition or a factor, not both", "INSERT INTO Measure VALUES ('BAD','x','PERCENT','DIABETES','SMOKING','CHR')"),
 ("N7", "County measures must reference a known county (conformed geography)", "INSERT INTO CountyMeasure VALUES ('99999','PLACES_DIABETES',2022,10.0,"+str(a_long)+")"),
 ("N8", "StateCode only on STATEOP rows (O3c)", "INSERT INTO SalesHierarchy VALUES (99,'DISTRICT','Test',8,'AL',NULL,'2026-01-01',NULL)"),
 ("N9", "A license number belongs to one license (O3a alternate key)", "INSERT INTO License VALUES (9,'AL','LIC-GA-0005','2020-01-01',NULL)"),
 ("N10", "Document metadata must be valid JSON", "INSERT INTO Document (DocumentID,DocType,AssetID,StorageURI,MimeType,ContentSHA256,DocumentDate,Classification,MetadataJSON) VALUES (999,'APS',1,'x://bad','text/plain','"+'0'*64+"','2026-01-01','PHI','{not json')"),
]
neg = []
for i, rule, sql in NEG:
    try:
        db.execute(sql); neg.append(dict(id=i, rule=rule, ok=False, outcome="ACCEPTED - gap"))
    except sqlite3.Error as e:
        neg.append(dict(id=i, rule=rule, ok=True, outcome=f"Rejected - {e}"))


# ---------- 4b. Type-fit check: SQLite does not enforce declared lengths/precision, MySQL strict mode does ----------
import re as _re
from model2 import E as _E0
type_fit = []
for t, e in _E0.items():
    for a in e["attrs"]:
        c, ty = a[0], a[1]
        m = _re.match(r"(?:VAR)?CHAR\((\d+)\)", ty)
        if m:
            n = int(m.group(1)); mx = db.execute(f"SELECT MAX(LENGTH({c})) FROM {t}").fetchone()[0] or 0
            if mx > n: type_fit.append(f"{t}.{c} {ty}: longest value {mx}")
        m = _re.match(r"DECIMAL\((\d+),(\d+)\)", ty)
        if m:
            p, sc = int(m.group(1)), int(m.group(2)); lim = 10 ** (p - sc)
            bad = db.execute(f"SELECT COUNT(*) FROM {t} WHERE ABS({c}) >= {lim}").fetchone()[0]
            if bad: type_fit.append(f"{t}.{c} {ty}: {bad} values out of range")
print("type-fit violations:", type_fit or "none")
assert not type_fit, type_fit

# ---------- 4c. Do the functional dependencies behind the normalization findings (Appendix D) hold in the case data? ----------
FDS = [("R7", "Account", ["LocationZip"], ["LocationCity", "LocationState"]),
       ("R7", "BillingAccount", ["BillingZip"], ["BillingCity", "BillingState"]),
       ("A1", "Account_BillingAccount", ["AccountID", "LineOfBusiness", "EmployeeClass", "StartDate"], ["BillingAccountID"]),
       ("R3", "Customer", ["PartyType"], ["SSNType"]),
       ("R4", "CommissionBeneficiary", ["AssociateID", "StartDate"], ["Reason"]),
       ("R8", "SalesHierarchy", ["ParentUnitID"], ["UnitLevel"]),
       ("R5", "Account_Associate", ["AccountID", "CompanyCode", "WritingNumber", "SitCode"], ["LastServiceDate"]),
       ("DD", "ProductionCredit", ["ContractNumber", "BenefitSeq", "AssociateID"], ["HierUnitID"]),
       ("R1", "ProductPlan", ["SeriesName"], ["LineOfBusiness"]),
       ("R1", "Contract", ["SeriesName"], ["LineOfBusiness"]),
       ("R1", "ContractBenefit", ["SeriesName"], ["LineOfBusiness"]),
       ("R6", "ContractPremium", ["ContractNumber"], ["BillingMode"]),
       ("R9", "Premium_MgmtContract", ["ContractNumber", "BenefitSeq", "CompanyCode", "WritingNumber", "SitCode"], ["CommissionRate", "CommissionSplitPct"])]
fd_checks = []
for rule, t, lhs, rhs in FDS:
    L = ", ".join(lhs)
    groups = db.execute(f"SELECT COUNT(*) FROM (SELECT {L} FROM {t} WHERE {' AND '.join(c + ' IS NOT NULL' for c in lhs)} GROUP BY {L})").fetchone()[0]
    R = " || '|' || ".join(f"COALESCE(CAST({c} AS TEXT), '~')" for c in rhs)
    bad = db.execute(f"SELECT COUNT(*) FROM (SELECT {L} FROM {t} WHERE {' AND '.join(c + ' IS NOT NULL' for c in lhs)} GROUP BY {L} HAVING COUNT(DISTINCT {R}) > 1)").fetchone()[0]
    fd_checks.append(dict(rule=rule, table=t, fd=f"{L} -> {', '.join(rhs)}", groups=groups, violations=bad))
    print("FD", rule, t, f"{L} -> {rhs}", "groups", groups, "violations", bad)

counts = {t: db.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for (t,) in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")}
res = dict(migrated=migrated, fk_violations=len(fk_viol), type_fit=type_fit, fd_checks=fd_checks, regression=regression, hybrid=hyb, neg=neg, blocked=blocked, counts=counts)
json.dump(res, open(os.path.join(OUT, "verification2_results.json"), "w"), indent=1, default=str)
print("migrated:", sum(migrated.values()), "rows;", "FK violations:", len(fk_viol))
print("regression:", sum(r["identical"] for r in regression), "/", len(regression), "identical")
for h in hyb:
    print(f"\n[{h['id']}] {h['title']}\n  " + " | ".join(h["cols"]))
    for r in h["rows"][:8]: print("  " + " | ".join(str(x) for x in r))
    if len(h["rows"]) > 8: print(f"  ... {len(h['rows'])} rows")
for n in neg: print(n["id"], "OK" if n["ok"] else "FAIL", n["outcome"][:110])
print("consent-blocked wearable rows:", [(b[0], b[1], b[2]) for b in blocked])
print("total rows:", sum(counts.values()), "tables:", len(counts))

# ---------- 5. Export the verified data as a MySQL seed file (load after insurance_hybrid_mysql.sql) ----------
from model2 import E as _E
def lit(v):
    if v is None: return "NULL"
    if isinstance(v, (int, float)): return repr(v)
    return "'" + str(v).replace("\\", "\\\\").replace("'", "''") + "'"
with open(os.path.join(OUT, "seed_data_mysql.sql"), "w") as f:
    f.write("-- Verified case + data-lake seed data for the Part II hybrid schema (MySQL 8 / MariaDB 10.6+)\n-- Load order follows the model so the consent and plan triggers are satisfied.\nSET FOREIGN_KEY_CHECKS = 0;\n")
    for t in _E:
        cl = [c for c in cols(db, t) if c != "PMID"]
        rows = db.execute(f"SELECT {', '.join(cl)} FROM {t}").fetchall()
        for i in range(0, len(rows), 200):
            f.write(f"INSERT INTO {t} ({', '.join(cl)}) VALUES\n" + ",\n".join("(" + ", ".join(lit(v) for v in r) + ")" for r in rows[i:i + 200]) + ";\n")
    f.write("SET FOREIGN_KEY_CHECKS = 1;\n")
print("seed file rows:", sum(counts.values()))

# ---------- 6. Post-load checks for MySQL: expected row counts + orphan foreign keys (the seed disables FK checks while loading) ----------
from model2 import REL as _REL
q = []
for t in _E:
    q.append(f"SELECT 'rows {t}' AS check_name, {counts[t]} AS expected, (SELECT COUNT(*) FROM {t}) AS actual")
for r in _REL:
    cond = " AND ".join(f"c.{a} = p.{b}" for a, b in zip(r["ccols"], r["pcols"]))
    notnull = " AND ".join(f"c.{a} IS NOT NULL" for a in r["ccols"])
    q.append(f"SELECT 'orphans {r['child']}({','.join(r['ccols'])}) -> {r['parent']}', 0, "
             f"(SELECT COUNT(*) FROM {r['child']} c WHERE {notnull} AND NOT EXISTS (SELECT 1 FROM {r['parent']} p WHERE {cond}))")
with open(os.path.join(OUT, "post_load_checks.sql"), "w") as f:
    f.write("-- Run after seed_data_mysql.sql. Every row must show status OK; the last line summarizes.\n")
    f.write("SELECT check_name, expected, actual, IF(expected = actual, 'OK', 'MISMATCH') AS status FROM (\n  " + "\n  UNION ALL ".join(q) + "\n) chk ORDER BY status DESC, check_name;\n")
    f.write("SELECT SUM(expected = actual) AS checks_ok, SUM(expected <> actual) AS checks_failed FROM (\n  " + "\n  UNION ALL ".join(q) + "\n) chk;\n")
print("post-load checks:", len(q))
