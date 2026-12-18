"""Generates the Part II logical schema artifacts from model2.py: MySQL 8 DDL (target DBMS), SQLite DDL (test harness),
DBML, IE-notation ERDs and the data dictionary JSON."""
import os, subprocess, json, html
from model2 import E, REL, AREAS, CHECKS, COMPOSITE_AK, INDEXES, VIEWS, OPT, pk, P1_TABLES, NEW_TABLES

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)
AUTO = {n for n, e in E.items() if len(pk(n)) == 1 and pk(n)[0].endswith("ID") and
        next(a for a in e["attrs"] if a[0] == pk(n)[0])[1] == "INTEGER" and pk(n)[0] in
        ("AccountID", "BillingAccountID", "AdminID", "CustomerID", "AssociateID", "HierUnitID", "AssetID", "DocumentID", "ModelID", "RateAdjID", "QuoteID")}

GENERATED = {  # promoted JSON fields (O1): table -> (column, type, mysql expr, sqlite expr)
    "Document": ("PMID", "VARCHAR(12)", "JSON_UNQUOTE(JSON_EXTRACT(MetadataJSON, '$.pmid'))", "json_extract(MetadataJSON, '$.pmid')"),
}
TRIGGERS = {
 "mysql": [
  """CREATE TRIGGER trg_base_benefit_plan BEFORE INSERT ON ContractBenefit FOR EACH ROW
BEGIN
  IF NEW.BenefitSeq = 1 AND NOT EXISTS (SELECT 1 FROM Contract c WHERE c.ContractNumber = NEW.ContractNumber
       AND c.LineOfBusiness = NEW.LineOfBusiness AND c.SeriesName = NEW.SeriesName AND c.PlanName = NEW.PlanName) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Base benefit plan must equal the contract plan (O6)';
  END IF;
END""",
  """CREATE TRIGGER trg_wellness_consent BEFORE INSERT ON CustomerFactorObservation FOR EACH ROW
BEGIN
  IF NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'WELLNESS_DATA'
       AND k.GrantedAt <= NEW.ObservedWeek AND (k.RevokedAt IS NULL OR k.RevokedAt > NEW.ObservedWeek)) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No active WELLNESS_DATA consent for this customer';
  END IF;
END""",
  """CREATE TRIGGER trg_health_consent BEFORE INSERT ON CustomerCondition FOR EACH ROW
BEGIN
  IF NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'HEALTH_HISTORY' AND k.RevokedAt IS NULL) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No active HEALTH_HISTORY consent for this customer';
  END IF;
END"""],
 "sqlite": [
  """CREATE TRIGGER trg_base_benefit_plan BEFORE INSERT ON ContractBenefit FOR EACH ROW
WHEN NEW.BenefitSeq = 1 AND NOT EXISTS (SELECT 1 FROM Contract c WHERE c.ContractNumber = NEW.ContractNumber
   AND c.LineOfBusiness = NEW.LineOfBusiness AND c.SeriesName = NEW.SeriesName AND c.PlanName = NEW.PlanName)
BEGIN SELECT RAISE(ABORT, 'Base benefit plan must equal the contract plan (O6)'); END""",
  """CREATE TRIGGER trg_wellness_consent BEFORE INSERT ON CustomerFactorObservation FOR EACH ROW
WHEN NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'WELLNESS_DATA'
   AND k.GrantedAt <= NEW.ObservedWeek AND (k.RevokedAt IS NULL OR k.RevokedAt > NEW.ObservedWeek))
BEGIN SELECT RAISE(ABORT, 'No active WELLNESS_DATA consent for this customer'); END""",
  """CREATE TRIGGER trg_health_consent BEFORE INSERT ON CustomerCondition FOR EACH ROW
WHEN NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'HEALTH_HISTORY' AND k.RevokedAt IS NULL)
BEGIN SELECT RAISE(ABORT, 'No active HEALTH_HISTORY consent for this customer'); END"""],
}

def coltype(t, dialect):
    if dialect == "sqlite":
        return {"BOOLEAN": "INTEGER", "JSON": "TEXT", "SMALLINT": "INTEGER"}.get(t, t)
    return {"BOOLEAN": "TINYINT(1)"}.get(t, t)

def ddl(dialect):
    L = [f"-- Project Part II - Optimized logical schema (hybrid structured + unstructured)",
         f"-- Target: {'MySQL 8.0 / InnoDB (Azure Database for MySQL Flexible Server)' if dialect == 'mysql' else 'SQLite 3 (verification harness)'}",
         f"-- {len(E)} tables ({len(P1_TABLES)} from Part I as optimized, {len(NEW_TABLES)} new), {len(REL)} relationships, {len(VIEWS)} views, {len(TRIGGERS[dialect])} triggers. Generated from model2.py.", ""]
    if dialect == "mysql":
        L += ["SET NAMES utf8mb4;", "SET FOREIGN_KEY_CHECKS = 0;", ""]
    else:
        L += ["PRAGMA foreign_keys = ON;", ""]
    alters = []
    for name, e in E.items():
        rows = []
        for a in e["attrs"]:
            t = coltype(a[1], dialect)
            extra = " AUTO_INCREMENT" if (dialect == "mysql" and name in AUTO and a[0] == pk(name)[0]) else ""
            chk = f" CHECK (json_valid({a[0]}))" if (dialect == "sqlite" and a[1] == "JSON") else ""
            rows.append((f"    {a[0]:<32} {t:<14}{'' if a[2] else ' NOT NULL'}{extra}{chk}", a[4][:78]))
        if name in GENERATED:
            c, t, mx, sx = GENERATED[name]
            rows.append((f"    {c:<32} {t} GENERATED ALWAYS AS ({mx if dialect == 'mysql' else sx}) {'STORED' if dialect == 'mysql' else 'VIRTUAL'}", "Promoted JSON field (O1)"))
        rows.append((f"    CONSTRAINT pk_{name} PRIMARY KEY ({', '.join(pk(name))})", None))
        if name not in COMPOSITE_AK:
            aks = [a[0] for a in e["attrs"] if a[3] == "AK"]
            if name == "ModelVersion":
                rows.append(("    CONSTRAINT ak_ModelVersion UNIQUE (ModelName, Version)", None))
            else:
                rows += [(f"    CONSTRAINT ak_{name}_{c} UNIQUE ({c})", None) for c in aks]
        rows += [("    " + c, None) for c in CHECKS.get(name, [])]
        for i, r in enumerate([r for r in REL if r["child"] == name]):
            clause = f"FOREIGN KEY ({', '.join(r['ccols'])}) REFERENCES {r['parent']} ({', '.join(r['pcols'])})"
            if dialect == "sqlite":
                rows.append((f"    CONSTRAINT fk_{name}_{i} {clause}", None))
            else:
                alters.append(f"ALTER TABLE {name} ADD CONSTRAINT fk_{name}_{i} {clause};")
        tag = "Part I table (optimized)" if name in P1_TABLES else "NEW in Part II"
        L.append(f"-- [{AREAS[e['area']][0]}] {e['kind']} entity - {tag}")
        L.append(f"CREATE TABLE {name} (")
        for j, (code, com) in enumerate(rows):
            L.append(f"{code}{',' if j < len(rows) - 1 else ''}" + (f"  -- {com}" if com else ""))
        L.append(") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n" if dialect == "mysql" else ");\n")
    if alters:
        L += ["-- Foreign keys (after all tables, so recursive and forward references work)"] + alters + [""]
    L.append("-- Secondary indexes for the main access paths (O9)")
    for t, cols in INDEXES:
        L.append(f"CREATE INDEX ix_{t}_{'_'.join(cols)[:40]} ON {t} ({', '.join(cols)});")
    if "Document" in GENERATED:
        L.append("CREATE INDEX ix_Document_PMID ON Document (PMID);")
    L.append("\n-- Views replacing derived attributes (O3b, O3c) and exposing hybrid data")
    for v, sql in VIEWS.items():
        L.append(f"CREATE VIEW {v} AS\n{sql};\n")
    L.append("-- Triggers: controlled redundancy (O6) and consent enforcement (governance)")
    if dialect == "mysql":
        L.append("DELIMITER $$")
        L += [t + " $$\n" for t in TRIGGERS["mysql"]]
        L.append("DELIMITER ;")
        L.append("SET FOREIGN_KEY_CHECKS = 1;")
    else:
        L += [t + ";\n" for t in TRIGGERS["sqlite"]]
    return "\n".join(L) + "\n"

for d in ("mysql", "sqlite"):
    open(f"{OUT}/insurance_hybrid_{d}.sql", "w").write(ddl(d))

# ---------------- DBML ----------------
d = ["// Project Part II - hybrid logical schema. Paste into dbdiagram.io to view or edit.", ""]
for name, e in E.items():
    d.append(f"Table {name} [headercolor: {AREAS[e['area']][2]}] {{")
    for a in e["attrs"]:
        st = (["pk"] if len(pk(name)) == 1 and a[0] in pk(name) else []) + ([] if a[2] else ["not null"]) + [f"note: '{a[4].replace(chr(39), '')}'"]
        d.append(f"  {a[0]} {a[1].lower()} [{', '.join(st)}]")
    if len(pk(name)) > 1:
        d.append(f"  indexes {{ ({', '.join(pk(name))}) [pk] }}")
    d.append(f"  Note: '{e['desc'].replace(chr(39), '')}'\n}}\n")
for r in REL:
    if len(r["ccols"]) > 1:
        d.append(f"Ref: {r['child']}.({', '.join(r['ccols'])}) > {r['parent']}.({', '.join(r['pcols'])})")
    else:
        d.append(f"Ref: {r['child']}.{r['ccols'][0]} > {r['parent']}.{r['pcols'][0]}")
for k, a in AREAS.items():
    mem = [n for n, e in E.items() if e["area"] == k]
    if mem: d.append(f"\nTableGroup {k} {{\n  " + "\n  ".join(mem) + "\n}")
open(f"{OUT}/insurance_hybrid.dbml", "w").write("\n".join(d) + "\n")

# ---------------- ERDs ----------------
def ends(card):
    p, c = [s.strip() for s in card.split(":")]
    return ("teetee" if p == "1" else "teeodot"), {"1..n": "crowtee", "0..n": "crowodot", "0..1": "teeodot", "1": "teetee"}[c]

def label(name, mode):
    e = E[name]; _, fill, bord, _ = AREAS[e["area"]]
    if mode == "ghost": fill = "#FFFFFF"
    rounded = ' STYLE="ROUNDED"' if e["kind"] in ("Weak", "Associative") else ""
    def row(a):
        tag = {"PFK": " (FK)", "FK": " (FK)", "AK": " (AK)"}.get(a[3], "")
        t = html.escape(a[0] + tag + ("" if mode != "full" else f"  {a[1].lower()}"))
        return f'<TR><TD ALIGN="LEFT">{t}</TD></TR>'
    head = f'<TR><TD BGCOLOR="{bord}"><FONT COLOR="white"><B>{name}</B></FONT>{" <FONT COLOR=\"#FFE082\">NEW</FONT>" if name in NEW_TABLES and mode != "ghost" else ""}</TD></TR>'
    h = [f'<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="2" COLOR="{bord}" BGCOLOR="{fill}"{rounded}>', head]
    if mode == "names":
        return "".join(h) + "</TABLE>>"
    h += [row(a) for a in e["attrs"] if a[3] in ("PK", "PFK")]
    h.append("<HR/>")
    rest = [a for a in e["attrs"] if a[3] not in ("PK", "PFK")]
    if mode == "ghost": rest = []
    h += [row(a) for a in rest] or ['<TR><TD> </TD></TR>']
    return "".join(h) + "</TABLE>>"

def render(names, fname, title, mode="full", ghosts=(), rankdir="LR", extra=""):
    g = [f'digraph G {{ graph [rankdir={rankdir}, fontname="Helvetica", fontsize=20, labelloc=t, label="{title}", nodesep=0.3, ranksep=0.8, pad=0.3{extra}];',
         'node [shape=plaintext, fontname="Helvetica", fontsize=10]; edge [fontname="Helvetica", fontsize=8, color="#444444", arrowsize=0.8];']
    for k, (lbl, fill, bord, src) in AREAS.items():
        mem = [n for n in names if E[n]["area"] == k]
        if mem:
            g.append(f'subgraph cluster_{k} {{ label="{lbl}"; fontsize=13; fontcolor="{bord}"; style="rounded,dashed"; color="{bord}";')
            g += [f'"{n}" [label={label(n, mode)}];' for n in mem]
            g.append("}")
    g += [f'"{n}" [label={label(n, "ghost")}];' for n in ghosts]
    allv = set(names) | set(ghosts)
    for r in REL:
        if r["child"] in allv and r["parent"] in allv and (r["child"] in names or r["parent"] in names):
            hd, tl = ends(r["card"])
            xl = "" if mode == "names" else f', xlabel="{r["verb"]}"'
            g.append(f'"{r["parent"]}" -> "{r["child"]}" [dir=both, arrowtail={hd}, arrowhead={tl}, style={"solid" if r["ident"] else "dashed"}{xl}];')
    g.append("}")
    open(f"{OUT}/{fname}.dot", "w").write("\n".join(g))
    for fmt in ("png", "pdf", "svg"):
        args = ["dot", f"-T{fmt}", f"{OUT}/{fname}.dot", "-o", f"{OUT}/{fname}.{fmt}"] + (["-Gdpi=150"] if fmt == "png" else [])
        subprocess.run(args, check=True, stderr=subprocess.DEVNULL)

def neighbors(names):
    s = set()
    for r in REL:
        if r["child"] in names and r["parent"] not in names: s.add(r["parent"])
        if r["parent"] in names and r["child"] not in names: s.add(r["child"])
    return sorted(s)

render(list(E), "ERD_hybrid_overview", f"Part II Hybrid Logical Schema - Entity Overview ({len(E)} tables; NEW = added in Part II)", mode="names", extra=", ranksep=0.55, nodesep=0.12")
render(list(E), "ERD_hybrid_full", "Part II Hybrid Logical Schema - All Tables and Columns (MySQL 8)")
views = {
    "ERD_ext_geo_health": (["GeoCounty", "GeoZip", "ZipCounty", "ChronicCondition", "RiskFactor", "ConditionRiskFactor", "Measure", "CountyMeasure"], "Extension 1 - Geography, Health Knowledge & County Measures"),
    "ERD_ext_lake_docs": (["DataSource", "DataAsset", "AssetLineage", "DataQualityResult", "Document", "CustomerDocument", "DocumentCondition", "CustomerConsent", "CustomerCondition", "CustomerFactorObservation"], "Extension 2 - Data Lake Metadata, Governance & Unstructured Data"),
    "ERD_ext_analytics": (["ModelVersion", "CountyRiskScore", "RateAdjustment", "Quote"], "Extension 3 - Analytics Feedback: Model, Risk Score, Rate Adjustment, Quote"),
    "ERD_opt_license": (["Associate", "License", "WritingNumber", "ManagerContract"], "Optimization O3a - License split out of WritingNumber (3NF)"),
}
for f, (names, t) in views.items():
    render(names, f, t, ghosts=neighbors(names))

json.dump(dict(E=E, REL=REL, AREAS=AREAS, CHECKS=CHECKS, PK={n: pk(n) for n in E}, OPT=OPT, INDEXES=INDEXES, VIEWS=VIEWS,
               P1=P1_TABLES, NEW=NEW_TABLES, AUTO=sorted(AUTO)), open(f"{OUT}/dictionary2.json", "w"), indent=1)
print(f"{len(E)} tables ({len(NEW_TABLES)} new), {len(REL)} rels, {sum(len(e['attrs']) for e in E.values())} attrs, {len(VIEWS)} views, {len(INDEXES)} indexes")
