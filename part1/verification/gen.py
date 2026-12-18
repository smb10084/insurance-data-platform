import os, subprocess, json, html
from model import E, REL, AREAS, CHECKS, COMPOSITE_AK, pk

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
os.makedirs(OUT, exist_ok=True)

# ---------------- DDL ----------------
def ddl(dialect):
    L = [f"-- Insurance Enterprise Data Model (v2, amended) - generated from model.py",
         f"-- Dialect: {dialect}. {len(E)} tables, {len(REL)} relationships.", ""]
    alters = []
    for name, e in E.items():
        rows = []
        for a in e["attrs"]:
            t = "INTEGER" if (dialect == "sqlite" and a[1] == "BOOLEAN") else a[1]
            rows.append((f"    {a[0]:<32} {t:<14}{'' if a[2] else ' NOT NULL'}", a[4][:80]))
        rows.append((f"    CONSTRAINT pk_{name} PRIMARY KEY ({', '.join(pk(name))})", None))
        if name not in COMPOSITE_AK:
            for a in e["attrs"]:
                if a[3] == "AK":
                    rows.append((f"    CONSTRAINT ak_{name}_{a[0]} UNIQUE ({a[0]})", None))
        for c in CHECKS.get(name, []):
            rows.append(("    " + c, None))
        for i, r in enumerate([r for r in REL if r["child"] == name]):
            clause = f"FOREIGN KEY ({', '.join(r['ccols'])}) REFERENCES {r['parent']} ({', '.join(r['pcols'])})"
            if dialect == "sqlite":
                rows.append((f"    CONSTRAINT fk_{name}_{i} {clause}", None))
            else:
                alters.append(f"ALTER TABLE {name} ADD CONSTRAINT fk_{name}_{i} {clause};")
        L.append(f"-- [{AREAS[e['area']][0]}] {e['kind']} entity. Blueprint source: {e['src']}")
        L.append(f"CREATE TABLE {name} (")
        for j, (code, com) in enumerate(rows):
            sep = "," if j < len(rows) - 1 else ""
            L.append(f"{code}{sep}" + (f"  -- {com}" if com else ""))
        L.append(") ENGINE=InnoDB;\n" if dialect == "mysql" else ");\n")
    if alters:
        L.append("-- Foreign keys (added after all tables; supports recursive references)")
        L += alters
    return "\n".join(L) + "\n"

open(f"{OUT}/insurance_edm_postgresql.sql", "w").write(ddl("postgresql"))
open(f"{OUT}/insurance_edm_sqlite.sql", "w").write(ddl("sqlite"))
open(f"{OUT}/insurance_edm_mysql.sql", "w").write(ddl("mysql"))

# ---------------- DBML ----------------
d = ["// Insurance EDM (v2) - paste into dbdiagram.io to view or edit the ERD", ""]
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
    d.append(f"\nTableGroup {k} {{\n  " + "\n  ".join(n for n, e in E.items() if e["area"] == k) + "\n}")
open(f"{OUT}/insurance_edm.dbml", "w").write("\n".join(d) + "\n")

# ---------------- render helper ----------------
def render(src, fname, dpi=150):
    open(f"{OUT}/{fname}.dot", "w").write(src)
    for fmt in ("png", "pdf", "svg"):
        args = ["dot", f"-T{fmt}", f"{OUT}/{fname}.dot", "-o", f"{OUT}/{fname}.{fmt}"]
        if fmt == "png": args.insert(1, f"-Gdpi={dpi}")
        subprocess.run(args, check=True, stderr=subprocess.DEVNULL)

# ---------------- Logical ERD (IE / Erwin style) ----------------
def ends(card):
    p, c = [s.strip() for s in card.split(":")]
    return ("teetee" if p == "1" else "teeodot"), {"1..n": "crowtee", "0..n": "crowodot", "0..1": "teeodot", "1": "teetee"}[c]

def ie_label(name, detail=True):
    e = E[name]; _, fill, bord, _ = AREAS[e["area"]]
    rounded = ' STYLE="ROUNDED"' if e["kind"] in ("Weak", "Associative") else ""
    def row(a):
        tag = {"PFK": " (FK)", "FK": " (FK)", "AK": " (AK)"}.get(a[3], "")
        t = html.escape(a[0] + tag)
        return f'<TR><TD ALIGN="LEFT">{"<I>" + t + "</I>" if a[3] == "D" else t}</TD></TR>'
    h = [f'<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="2" COLOR="{bord}" BGCOLOR="{fill}"{rounded}>',
         f'<TR><TD BGCOLOR="{bord}"><FONT COLOR="white"><B>{name}</B></FONT></TD></TR>']
    h += [row(a) for a in e["attrs"] if a[3] in ("PK", "PFK")]
    h.append("<HR/>")
    rest = [a for a in e["attrs"] if a[3] not in ("PK", "PFK")]
    if not detail: rest = [a for a in rest if a[3] in ("FK", "AK")]
    h += [row(a) for a in rest] or ['<TR><TD> </TD></TR>']
    return "".join(h) + "</TABLE>>"

def ie(names, fname, title, detail=True, rankdir="LR", extra=""):
    g = [f'digraph G {{ graph [rankdir={rankdir}, fontname="Helvetica", fontsize=20, labelloc=t, label="{title}", nodesep=0.3, ranksep=0.8, pad=0.3{extra}];',
         'node [shape=plaintext, fontname="Helvetica", fontsize=10]; edge [fontname="Helvetica", fontsize=8, color="#444444", arrowsize=0.8];']
    for k, (lbl, fill, bord, src) in AREAS.items():
        mem = [n for n in names if E[n]["area"] == k]
        if mem:
            g.append(f'subgraph cluster_{k} {{ label="{lbl}"; fontsize=13; fontcolor="{bord}"; style="rounded,dashed"; color="{bord}";')
            g += [f'"{n}" [label={ie_label(n, detail)}];' for n in mem]
            g.append("}")
    for r in REL:
        if r["child"] in names and r["parent"] in names:
            hd, tl = ends(r["card"])
            g.append(f'"{r["parent"]}" -> "{r["child"]}" [dir=both, arrowtail={hd}, arrowhead={tl}, style={"solid" if r["ident"] else "dashed"}, xlabel="{r["verb"]}"];')
    g.append("}")
    render("\n".join(g), fname)

ie(list(E), "ERD_logical_full", "Insurance Enterprise Data Model - Logical ERD (v2, IE notation, all attributes)")
ie(list(E), "ERD_logical_keys", "Insurance Enterprise Data Model - Logical ERD (keys only)", detail=False)

# ---------------- Conceptual UML class diagram ----------------
ASSOC = [n for n, e in E.items() if e["kind"] == "Associative"]
CLASSES = [n for n in E if n not in ASSOC]
mult = {"1": "1", "0..1": "0..1", "0..n": "0..*", "1..n": "1..*"}

def uml_label(name):
    e = E[name]; _, fill, bord, _ = AREAS[e["area"]]
    attrs = [a for a in e["attrs"] if a[3] not in ("FK", "PFK") and not (a[3] == "PK" and a[0].endswith("ID") and len(pk(name)) == 1)]
    def fmt(a):
        t = a[1].split("(")[0].replace("VARCHAR", "String").replace("CHAR", "String").replace("INTEGER", "Integer").replace("DECIMAL", "Decimal").replace("DATE", "Date").replace("BOOLEAN", "Boolean")
        s = html.escape(f"{'/' if a[3] == 'D' else ''}{a[0]} : {t}{' {id}' if a[3] == 'PK' else ''}")
        return f'<TR><TD ALIGN="LEFT">{"<U>" + s + "</U>" if a[3] == "PK" else s}</TD></TR>'
    shown = attrs[:8]
    rows = [fmt(a) for a in shown] + ([f'<TR><TD ALIGN="LEFT"><I>... {len(attrs) - 8} more</I></TD></TR>'] if len(attrs) > 8 else [])
    return (f'<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="2" COLOR="{bord}" BGCOLOR="{fill}">'
            f'<TR><TD BGCOLOR="{bord}"><FONT COLOR="white"><B>{name}</B></FONT></TD></TR><HR/>' + "".join(rows) + "<HR/><TR><TD> </TD></TR></TABLE>>")

g = ['digraph U { graph [rankdir=LR, fontname="Helvetica", fontsize=20, labelloc=t, label="Insurance EDM - Conceptual Model (UML class diagram, 14 classes)", nodesep=0.4, ranksep=1.1, pad=0.3];',
     'node [shape=plaintext, fontname="Helvetica", fontsize=10]; edge [fontname="Helvetica", fontsize=8.5, color="#333333", dir=none, labelfontsize=9, labelfontcolor="#B00020"];']
for k, (lbl, fill, bord, src) in AREAS.items():
    mem = [n for n in CLASSES if E[n]["area"] == k]
    if mem:
        g.append(f'subgraph cluster_{k} {{ label="{lbl}"; fontsize=13; fontcolor="{bord}"; style="rounded,dashed"; color="{bord}";')
        g += [f'"{n}" [label={uml_label(n)}];' for n in mem]
        g.append("}")
ASSOC_EDGES = []
for r in REL:   # plain 1:N associations between classes
    if r["child"] in CLASSES and r["parent"] in CLASSES:
        p, c = [s.strip() for s in r["card"].split(":")]
        g.append(f'"{r["parent"]}" -> "{r["child"]}" [taillabel="{mult[p]}", headlabel="{mult[c]}", label="{r["verb"]}"{", arrowtail=diamond, dir=back" if r["ident"] else ""}];')
for a in ASSOC:  # M:N associations (associative entities become association edges)
    ps = [r for r in REL if r["child"] == a and r["ident"]]
    if len(ps) < 2: continue
    r1, r2 = ps[0], ps[1]
    m1 = mult[r2["card"].split(":")[1].strip()]  # multiplicity at r1.parent end
    m2 = mult[r1["card"].split(":")[1].strip()]
    attrs = [x[0] for x in E[a]["attrs"] if x[3] not in ("FK", "PFK")]
    lab = f"{a}\\n{{{', '.join(attrs[:3])}{', ...' if len(attrs) > 3 else ''}}}"
    g.append(f'"{r1["parent"]}" -> "{r2["parent"]}" [taillabel="{m1}", headlabel="{m2}", label="{lab}", style=dashed, color="#6A6A6A", fontcolor="#333333"];')
    ASSOC_EDGES.append(dict(name=a, a=r1["parent"], b=r2["parent"], ma=m1, mb=m2, attrs=attrs))
g.append("}")
render("\n".join(g), "UML_conceptual_model")

# ---------------- subject-area views ----------------
def neighbors(names):
    s = set()
    for r in REL:
        if r["child"] in names and r["parent"] not in names: s.add(r["parent"])
        if r["parent"] in names and r["child"] not in names: s.add(r["child"])
    return s
views = {
    "ACC_CUS": ["Company", "Account", "AccountRelation", "AccountAlias", "BillingAccount", "Account_BillingAccount", "AccountAdmin", "Acct_AcctAdmin", "Account_Member", "Customer", "CustomerRelation"],
    "ASC": ["Associate", "AssocRelation", "WritingNumber", "ManagerContract", "SalesHierarchy", "Account_Associate", "ProductionCredit", "CommissionBeneficiary"],
    "CON": ["ProductPlan", "Contract", "ContractBenefit", "ContractPremium", "ContractingPartyInRole", "BenefitForBenefitingParty", "Premium_MgmtContract"],
}
titles = {"ACC_CUS": "View 1 - Accounts & Customers", "ASC": "View 2 - Associates, SitCodes, Commissions & Production Credit", "CON": "View 3 - Ratebook & Contracts"}
for k, names in views.items():
    allv = names + sorted(neighbors(names))
    ie(allv, f"ERD_view_{k}", titles[k])

json.dump(dict(E=E, REL=REL, AREAS=AREAS, CHECKS=CHECKS, PK={n: pk(n) for n in E}, CLASSES=CLASSES, ASSOC_EDGES=ASSOC_EDGES),
          open(f"{OUT}/dictionary.json", "w"), indent=1)
print(len(E), "tables;", len(CLASSES), "UML classes;", len(REL), "relationships;", sum(len(e["attrs"]) for e in E.values()), "attributes")
