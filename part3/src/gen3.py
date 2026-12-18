"""Generates the Part III artifacts from model3.py (logical, final normalization) and physical3.py (physical design):
MySQL 8 physical DDL (target), SQLite DDL (test harness), DBML, IE-notation ERDs and the data dictionary JSON."""
import os, subprocess, json, html
from model3 import E, REL, AREAS, CHECKS, COMPOSITE_AK, VIEWS, NORM, pk, P1_TABLES, P2_NEW, NEW_TABLES
import physical3 as PH

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)
AUTO = {n for n in E if len(pk(n)) == 1 and pk(n)[0] in
        ("AccountID", "BillingAccountID", "AdminID", "CustomerID", "AssociateID", "HierUnitID", "AssetID", "DocumentID", "ModelID", "RateAdjID", "QuoteID")}
LEVELS = ["TERRITORY", "STATEOP", "DIVISION", "REGION", "DISTRICT"]

TRIG = {"mysql": [], "sqlite": []}
def trig(name, table, when_mysql, when_sqlite, msg, event="INSERT"):
    TRIG["mysql"].append(f"""CREATE TRIGGER {name} BEFORE {event} ON {table} FOR EACH ROW
BEGIN
  IF {when_mysql} THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = '{msg}';
  END IF;
END""")
    TRIG["sqlite"].append(f"""CREATE TRIGGER {name} BEFORE {event} ON {table} FOR EACH ROW
WHEN {when_sqlite}
BEGIN SELECT RAISE(ABORT, '{msg}'); END""")

c = "NEW.BenefitSeq = 1 AND NOT EXISTS (SELECT 1 FROM Contract c WHERE c.ContractNumber = NEW.ContractNumber AND c.SeriesName = NEW.SeriesName AND c.PlanName = NEW.PlanName)"
trig("trg_base_benefit_plan", "ContractBenefit", c, c, "Base benefit plan must equal the contract plan (O6)")
c = "NOT EXISTS (SELECT 1 FROM ProductSeries s WHERE s.SeriesName = NEW.SeriesName AND s.LineOfBusiness = NEW.LineOfBusiness)"
trig("trg_contract_lob", "Contract", c, c, "Contract line of business must equal the line of its product series (N1)")
trig("trg_contract_lob_upd", "Contract", c, c, "Contract line of business must equal the line of its product series (N1)", "UPDATE")
c = ("EXISTS (SELECT 1 FROM Account_BillingAccount x WHERE x.AccountID = NEW.AccountID AND x.LineOfBusiness = NEW.LineOfBusiness "
     "AND x.EmployeeClass = NEW.EmployeeClass AND x.StartDate < COALESCE(NEW.EndDate, '9999-12-31') AND COALESCE(x.EndDate, '9999-12-31') > NEW.StartDate)")
trig("trg_acctbill_no_overlap", "Account_BillingAccount", c, c, "Billing routing period overlaps an existing routing for this account, line and class (N7)")
lv_my = lambda col: f"FIELD({col}, {', '.join(repr(l) for l in LEVELS)})"
lv_sq = lambda col: "CASE " + col + " " + " ".join(f"WHEN '{l}' THEN {i + 1}" for i, l in enumerate(LEVELS)) + " END"
cm = (f"(NEW.ParentUnitID IS NULL AND NEW.UnitLevel <> 'TERRITORY') OR (NEW.ParentUnitID IS NOT NULL AND {lv_my('NEW.UnitLevel')} <> "
      f"(SELECT {lv_my('p.UnitLevel')} + 1 FROM SalesHierarchy p WHERE p.HierUnitID = NEW.ParentUnitID))")
cs = (f"(NEW.ParentUnitID IS NULL AND NEW.UnitLevel <> 'TERRITORY') OR (NEW.ParentUnitID IS NOT NULL AND {lv_sq('NEW.UnitLevel')} <> "
      f"(SELECT {lv_sq('p.UnitLevel')} + 1 FROM SalesHierarchy p WHERE p.HierUnitID = NEW.ParentUnitID))")
trig("trg_unit_level", "SalesHierarchy", cm, cs, "A sales unit must sit exactly one level below its parent (N10)")
c = ("NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'WELLNESS_DATA' "
     "AND k.GrantedAt <= NEW.ObservedWeek AND (k.RevokedAt IS NULL OR k.RevokedAt > NEW.ObservedWeek))")
trig("trg_wellness_consent", "CustomerFactorObservation", c, c, "No active WELLNESS_DATA consent for this customer")
c = "NOT EXISTS (SELECT 1 FROM CustomerConsent k WHERE k.CustomerID = NEW.CustomerID AND k.ConsentType = 'HEALTH_HISTORY' AND k.RevokedAt IS NULL)"
trig("trg_health_consent", "CustomerCondition", c, c, "No active HEALTH_HISTORY consent for this customer")

def coltype(t, dialect):
    if dialect == "sqlite":
        return {"BOOLEAN": "INTEGER", "JSON": "TEXT", "SMALLINT": "INTEGER"}.get(t, t)
    return {"BOOLEAN": "TINYINT(1)"}.get(t, t)

def view_order():
    done, order = set(), []
    def visit(v):
        if v in done: return
        for w in VIEWS:
            if w != v and w in VIEWS[v]: visit(w)
        done.add(v); order.append(v)
    for v in VIEWS: visit(v)
    return order

def ddl(dialect):
    my = dialect == "mysql"
    L = ["-- Project Part III - Physical database design (final normalized schema + physical access paths)",
         f"-- Target: {'MySQL 8.0 / InnoDB, Azure Database for MySQL Flexible Server' if my else 'SQLite 3 (verification harness; physical-only objects omitted)'}",
         f"-- {len(E)} tables ({len(NEW_TABLES)} new in Part III), {len(REL)} relationships, {len(VIEWS)} views, {len(TRIG[dialect])} triggers"
         + (f", {len(PH.PARTITIONED)} partitioned archives, {len(PH.MATERIALIZED)} summary tables, {len(PH.ROUTINES)} procedures, {len(PH.EVENTS)} events." if my else "."),
         "-- Generated from model3.py and physical3.py.", ""]
    L += ["SET NAMES utf8mb4;", "SET time_zone = '+00:00';   -- UTC, as on Azure: partition boundaries and TIMESTAMP values are UTC", "SET FOREIGN_KEY_CHECKS = 0;", ""] if my else ["PRAGMA foreign_keys = ON;", ""]
    alters = []
    for name, e in E.items():
        rows = []
        for a in e["attrs"]:
            t = coltype(a[1], dialect)
            extra = " AUTO_INCREMENT" if (my and name in AUTO and a[0] == pk(name)[0]) else ""
            chk = f" CHECK (json_valid({a[0]}))" if (not my and a[1] == "JSON") else ""
            rows.append((f"    {a[0]:<32} {t:<14}{'' if a[2] else ' NOT NULL'}{extra}{chk}", a[4][:78]))
        for col, t, mx, sx, stored in PH.GENERATED.get(name, []):
            rows.append((f"    {col:<32} {t} GENERATED ALWAYS AS ({mx if my else sx}) {'STORED' if my else 'VIRTUAL'}", "Generated column (physical design P5)"))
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
            if my: alters.append(f"ALTER TABLE {name} ADD CONSTRAINT fk_{name}_{i} {clause};")
            else: rows.append((f"    CONSTRAINT fk_{name}_{i} {clause}", None))
        tag = "Part I table" if name in P1_TABLES else "added in Part II" if name in P2_NEW else "NEW in Part III"
        L.append(f"-- [{AREAS[e['area']][0]}] {e['kind']} entity - {tag}")
        L.append(f"CREATE TABLE {name} (")
        for j, (code, com) in enumerate(rows):
            L.append(f"{code}{',' if j < len(rows) - 1 else ''}" + (f"  -- {com}" if com else ""))
        L.append(") ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n" if my else ");\n")
    if alters:
        L += ["-- Foreign keys (after all tables, so recursive and forward references work)"] + alters + [""]
    L.append("-- P1. Secondary indexes (access paths for workload W1-W10)")
    for t, cols, nm, why in PH.INDEXES:
        L.append(f"CREATE INDEX {nm} ON {t} ({', '.join(cols)});  -- {why[:100]}")
    L.append("CREATE INDEX ix_Document_PMID ON Document (PMID);  -- promoted JSON field (Part II, O1)")
    L.append("\n-- Views: derived attributes (Part II O3b, O3c), hybrid data, and the Part I relations rebuilt over the normalized tables (p1_*)")
    for v in view_order():
        L.append(f"CREATE VIEW {v} AS\n{VIEWS[v]};\n")
    if my:
        L.append("-- P3. Partitioned archives (hot / cold split; no foreign keys allowed on partitioned InnoDB tables)")
        L += [sql + ";\n" for sql in PH.PARTITIONED.values()]
        L.append("CREATE INDEX ix_qarch_customer ON QuoteArchive (CustomerID, QuotedAt);\n")
    L.append("-- P4. Selective materialization: summary tables refreshed by procedures and events")
    for sql, _ in PH.MATERIALIZED.values():
        L.append((sql if my else sql.replace(" ENGINE=InnoDB DEFAULT CHARSET=utf8mb4", "")) + ";\n")
    L.append("-- Triggers: controlled redundancy (O6, N1, N10), routing periods (N7), consent (governance)")
    if my:
        L.append("DELIMITER $$")
        L += [t + " $$\n" for t in TRIG["mysql"]]
        L += [r + " $$\n" for r in PH.ROUTINES]
        L += [ev + " $$\n" for ev in PH.EVENTS]
        L.append("DELIMITER ;")
        L.append("SET FOREIGN_KEY_CHECKS = 1;")
    else:
        L += [t + ";\n" for t in TRIG["sqlite"]]
    return "\n".join(L) + "\n"

for d in ("mysql", "sqlite"):
    open(f"{OUT}/insurance_physical_{d}.sql", "w").write(ddl(d))

# ---------------- DBML ----------------
d = ["// Project Part III - final normalized schema. Paste into dbdiagram.io to view or edit.", ""]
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
open(f"{OUT}/insurance_physical.dbml", "w").write("\n".join(d) + "\n")

# ---------------- ERDs (IE / crow's foot) ----------------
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
    new = name in NEW_TABLES and mode != "ghost"
    head = f'<TR><TD BGCOLOR="{bord}"><FONT COLOR="white"><B>{name}</B></FONT>{" <FONT COLOR=\"#FFE082\">NEW</FONT>" if new else ""}</TD></TR>'
    h = [f'<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="2" COLOR="{bord}" BGCOLOR="{fill}"{rounded}>', head]
    if mode == "names":
        return "".join(h) + "</TABLE>>"
    h += [row(a) for a in e["attrs"] if a[3] in ("PK", "PFK")]
    h.append("<HR/>")
    rest = [] if mode == "ghost" else [a for a in e["attrs"] if a[3] not in ("PK", "PFK")]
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

render(list(E), "ERD_p3_overview", f"Part III Final Schema - Entity Overview ({len(E)} tables; NEW = added in Part III)", mode="names", extra=", ranksep=0.55, nodesep=0.12")
render(list(E), "ERD_p3_full", "Part III Final Schema - All Tables and Columns (MySQL 8 physical model)")
FOCUS = {
    "ERD_norm_product": (["ProductSeries", "ProductPlan", "Contract", "ContractBenefit", "ContractPremium"], "N1 and N2 - Product series restored; billing mode moved to Contract"),
    "ERD_norm_commission": (["ContractBenefit", "BenefitProductionUnit", "ProductionCredit", "BenefitCommission", "Premium_MgmtContract"], "N3 and N4 - Sale-time facts split out of the per-premium tables"),
    "ERD_norm_associate": (["CommissionTransfer", "CommissionBeneficiary", "AccountService", "Account_Associate"], "N5 and N6 - Commission transfers and account service"),
    "ERD_ml_governance": (["ModelVersion", "ModelFeature", "ModelFairnessResult", "CountyRiskScore", "RateAdjustment", "Quote"], "Machine learning and model governance tables"),
}
for f, (names, t) in FOCUS.items():
    render(names, f, t, ghosts=neighbors(names))

json.dump(dict(E=E, REL=REL, AREAS=AREAS, CHECKS=CHECKS, PK={n: pk(n) for n in E}, NORM=NORM, VIEWS=VIEWS, P1=P1_TABLES, P2=P2_NEW, NEW=NEW_TABLES,
               AUTO=sorted(AUTO), INDEXES=PH.INDEXES, DROPPED=PH.DROPPED_INDEXES, CLUSTERING=PH.CLUSTERING, PARTITION_NOTES=PH.PARTITION_NOTES,
               MATERIALIZED={k: v[1] for k, v in PH.MATERIALIZED.items()}, NOT_MATERIALIZED=PH.NOT_MATERIALIZED, SERVER=PH.SERVER,
               TRIGGERS=[t.split()[2] for t in TRIG["mysql"]]), open(f"{OUT}/dictionary3.json", "w"), indent=1)
print(f"{len(E)} tables ({len(NEW_TABLES)} new), {len(REL)} rels, {sum(len(e['attrs']) for e in E.values())} attrs, {len(VIEWS)} views, "
      f"{len(PH.INDEXES)} indexes, {len(TRIG['mysql'])} triggers")
