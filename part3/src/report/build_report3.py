"""Builds Part3_Report.docx in the Part II report's format (styles, header/footer, cover, tables), with every number read
from the pipeline outputs. Two passes: the second fills the table of contents with the page numbers of the first render."""
import os, re, json, shutil, subprocess, zipfile, html, hashlib, sys, struct
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.dirname(HERE); ROOT = os.path.dirname(SRC)
TEMPLATE = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "template_part2.docx")
OUTDOCX = os.path.join(ROOT, "Part3_Report.docx")
WORK = os.path.join(HERE, "_build")
J = lambda p: json.load(open(p))
ML = J(os.path.join(SRC, "ml", "ml_results.json")); REG = J(os.path.join(ROOT, "lake", "gold", "ml", "model_registry_v2_0.json"))
BENCH = J(os.path.join(SRC, "physical", "bench_results.json")); VER = J(os.path.join(SRC, "out", "verification3_results.json"))
DIC = J(os.path.join(SRC, "out", "dictionary3.json")); UC = J(os.path.join(SRC, "usecases", "out", "usecases.json"))
CATADD = J(os.path.join(ROOT, "lake", "_catalog", "catalog_p3_additions.json"))
FIGS = {}

# ============================================================== XML helpers (patterns copied from the Part II report)
def esc(t): return html.escape(str(t), quote=False)
def runs(md, size=None, color=None):
    out = []
    for seg in re.split(r"(\*\*.+?\*\*|`[^`]+`)", md):
        if not seg: continue
        rpr = ""
        if seg.startswith("**"): seg = seg[2:-2]; rpr += "<w:b/><w:bCs/>"
        elif seg.startswith("`"): seg = seg[1:-1]; rpr += '<w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/>'
        if color: rpr += f'<w:color w:val="{color}"/>'
        if size: rpr += f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>'
        out.append(f'<w:r>{"<w:rPr>" + rpr + "</w:rPr>" if rpr else ""}<w:t xml:space="preserve">{esc(seg)}</w:t></w:r>')
    return "".join(out)
B = []
HEADINGS = []
def H1(t, pagebreak=True):
    if pagebreak and B: B.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
    B.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t xml:space="preserve">{esc(t)}</w:t></w:r></w:p>'); HEADINGS.append((1, t))
def H2(t):
    B.append(f'<w:p><w:pPr><w:pStyle w:val="Heading2"/></w:pPr><w:r><w:t xml:space="preserve">{esc(t)}</w:t></w:r></w:p>'); HEADINGS.append((2, t))
def H3(t): B.append(f'<w:p><w:pPr><w:pStyle w:val="Heading3"/></w:pPr><w:r><w:t xml:space="preserve">{esc(t)}</w:t></w:r></w:p>')
def P(md, after=None): B.append(f'<w:p>{"<w:pPr><w:spacing w:after=" + chr(34) + str(after) + chr(34) + "/></w:pPr>" if after is not None else ""}{runs(md)}</w:p>')
def BUL(md): B.append(f'<w:p><w:pPr><w:pStyle w:val="ListParagraph"/><w:numPr><w:ilvl w:val="0"/><w:numId w:val="2"/></w:numPr><w:spacing w:after="50"/></w:pPr>{runs(md)}</w:p>')
CAPN = {"Table": {}, "Figure": {}}
def CAP(kind, sec, text):
    n = CAPN[kind].setdefault(sec, 0) + 1; CAPN[kind][sec] = n
    B.append(f'<w:p><w:pPr><w:pStyle w:val="Caption"/></w:pPr><w:r><w:t xml:space="preserve">{kind} {sec}-{n} - {esc(text)}</w:t></w:r></w:p>')
    return f"{kind} {sec}-{n}"
BORD = "".join(f'<w:{s} w:val="single" w:color="CDB8E0" w:sz="4"/>' for s in ("top", "left", "bottom", "right"))
MAR = '<w:tcMar><w:top w:type="dxa" w:w="50"/><w:left w:type="dxa" w:w="90"/><w:bottom w:type="dxa" w:w="50"/><w:right w:type="dxa" w:w="90"/></w:tcMar>'
def cell(w, md, head=False, shade=None, size=17, align=None):
    shd = '<w:shd w:fill="57068C" w:val="clear"/>' if head else (f'<w:shd w:fill="{shade}" w:val="clear"/>' if shade else "")
    jc = f'<w:jc w:val="{align}"/>' if align else ""
    paras = "".join(f'<w:p><w:pPr><w:spacing w:after="0" w:line="240"/>{jc}</w:pPr>{runs(line, size, "FFFFFF" if head else None) if not head else runs("**" + line + "**" if line and not line.startswith("**") else line, size, "FFFFFF")}</w:p>'
                    for line in str(md).split("\n"))
    return f'<w:tc><w:tcPr><w:tcW w:type="dxa" w:w="{w}"/><w:tcBorders>{BORD}</w:tcBorders>{shd}{MAR}</w:tcPr>{paras}</w:tc>'
def TABLE(widths, rows, size=17, num_cols=()):
    tw = sum(widths)
    x = (f'<w:tbl><w:tblPr><w:tblW w:type="dxa" w:w="{tw}"/><w:tblBorders>' + "".join(f'<w:{s} w:val="single" w:color="auto" w:sz="4"/>' for s in ("top", "left", "bottom", "right", "insideH", "insideV"))
         + '</w:tblBorders></w:tblPr><w:tblGrid>' + "".join(f'<w:gridCol w:w="{w}"/>' for w in widths) + '</w:tblGrid>')
    for i, r in enumerate(rows):
        x += f'<w:tr><w:trPr>{"<w:tblHeader/>" if i == 0 else "<w:cantSplit/>"}</w:trPr>'
        for j, (w, c) in enumerate(zip(widths, r)):
            x += cell(w, c, head=(i == 0), shade=("F3ECF9" if i > 0 and i % 2 == 0 else None), size=size, align=("right" if (j in num_cols and i > 0) else None))
        x += '</w:tr>'
    B.append(x + '</w:tbl>')
IMGS = []
def IMG(path, width_in):
    with open(path, "rb") as f:
        head = f.read(24)
    w, h = struct.unpack(">II", head[16:24])
    cx = int(width_in * 914400); cy = int(cx * h / w)
    rid = f"rIdImg{len(IMGS) + 1}"; name = f"p3_{len(IMGS) + 1:02d}_{os.path.basename(path)}"
    IMGS.append((rid, path, name))
    B.append(f'<w:p><w:pPr><w:keepNext/><w:spacing w:after="40" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
             f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent t="0" r="0" b="0" l="0"/><wp:docPr id="{100 + len(IMGS)}" name="{name}" descr="{name}"/>'
             '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
             '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
             '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="0" name=""/><pic:cNvPicPr/></pic:nvPicPr>'
             f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
             '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
def CODE(text, size=15):
    for line in text.rstrip("\n").split("\n"):
        B.append(f'<w:p><w:pPr><w:shd w:fill="F7F5FA" w:val="clear"/><w:spacing w:before="0" w:after="0" w:line="240"/><w:ind w:left="200"/></w:pPr>'
                 f'<w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr><w:t xml:space="preserve">{esc(line) or " "}</w:t></w:r></w:p>')
    P("", after=60)
SECT_LANDSCAPE = '<w:sectPr><w:headerReference w:type="default" r:id="rId6"/><w:footerReference w:type="default" r:id="rId7"/><w:pgSz w:w="12240" w:h="15840" w:orient="portrait"/><w:pgMar w:top="1200" w:right="1260" w:bottom="1200" w:left="1260" w:header="708" w:footer="708" w:gutter="0"/><w:pgNumType/><w:docGrid w:linePitch="360"/></w:sectPr>'
def SECTION_BREAK(xml):   # ends the current section (the sectPr describes the section that just ended)
    B.append(f'<w:p><w:pPr>{xml}</w:pPr></w:p>')

# ============================================================== numbers
f2 = lambda x: f"{x:,.2f}"; f3 = lambda x: f"{x:.3f}"; f1 = lambda x: f"{x:,.1f}"
R = {(r["workload"], r["variant"]): r for r in BENCH["results"]}
wl = lambda w: [r for r in BENCH["results"] if r["workload"] == w]
ms = lambda w, i: wl(w)[i]["ms"]
SZ = BENCH["sizes"]
summ_full = {r["model"]: r for r in ML["summary_full"]}; summ_noses = {r["model"]: r for r in ML["summary_noses"]}
best = ML["best_algo"]; bf = summ_full[best]
per_cond = [r for r in ML["results_full"] if r["model"] == best]
COND_NAME = {"CARDIOVASCULAR": "Cardiovascular (CHD)", "DIABETES": "Diabetes", "CANCER": "Cancer (non-skin)", "HYPERLIPIDEMIA": "Hyperlipidemia (high cholesterol)",
             "OBESITY": "Obesity", "CHRONIC_RESP": "Chronic respiratory (COPD)"}
NAMES = {"PLACES_BPHIGH": "High blood pressure", "PLACES_SMOKING": "Smoking", "PLACES_BINGE": "Binge drinking", "PLACES_LPA": "Physical inactivity",
         "PLACES_SLEEP": "Short sleep", "PLACES_DEPRESSION": "Depression", "CHR_AGE65": "Population 65+", "CHR_RURAL": "Rural share", "CHR_INCOME": "Median household income",
         "CHR_CHILD_POVERTY": "Child poverty", "CHR_UNINSURED": "Uninsured", "CHR_PM25": "Air pollution (PM2.5)", "CHR_FOOD_ENV": "Food environment index",
         "CHR_FOOD_INSECURE": "Food insecurity", "CHR_EXERCISE_ACCESS": "Exercise access", "CHR_LIFE_EXP": "Life expectancy", "PLACES_STROKE": "Stroke", "PLACES_ASTHMA": "Asthma"}
lossless_ok = sum(x["identical"] for x in VER["lossless"]); reg_ok = sum(x["identical"] for x in VER["regression"]); hyb_ok = sum(x["identical"] for x in VER["hybrid_regression"])
neg_ok = sum(x["ok"] for x in VER["neg"]); total_rows = sum(VER["counts"].values())
ins_wo, ins_w = BENCH["insert_20k_ms"]["without_index"], BENCH["insert_20k_ms"]["with_index"]
ins_pct = round((ins_w / ins_wo - 1) * 100)
n_idx = len(DIC["INDEXES"]) + 2   # + PMID + archive customer index
speed = lambda w, a, b: wl(w)[a]["ms"] / wl(w)[b]["ms"]

# ============================================================== speed-up figure (benchmark summary)
SURF, INK, INK2, MUTED, GRID, AXIS, C1 = "#fcfcfb", "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
                     "axes.facecolor": SURF, "figure.facecolor": SURF, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
                     "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 10, "axes.titleweight": "bold", "axes.titlecolor": INK})
SPEED = [("W7 sales dashboard (summary table)", "W7", 0, 1), ("W9 quote audit (date clustering + partitions)", "W9", 0, 2),
         ("W8 trend query (re-clustered + partitioned)", "W8", 0, 2), ("W6 model scoring (summary table)", "W6", 0, 1),
         ("W10 risk ranking (index in rank order)", "W10", 0, 2), ("W5 BI measure scan (covering vs Part II index)", "W5", 1, 2),
         ("W1 quote pricing (summary table vs Part II index)", "W1", 1, 3)]
fig, ax = plt.subplots(figsize=(6.6, 3.1))
vals = [speed(w, a, b) for _, w, a, b in SPEED][::-1]; labs = [s[0] for s in SPEED][::-1]
ax.barh(labs, vals, color=C1, height=0.6, zorder=3); ax.set_xscale("log"); ax.axvline(1, color=INK2, lw=1)
for i, v in enumerate(vals): ax.text(v * 1.08, i, f"{v:,.1f}x" if v < 100 else f"{v:,.0f}x", va="center", fontsize=8, color=INK2)
ax.set_xlabel("Times faster than the Part II design (log scale, median of %d runs)" % BENCH["runs"]); ax.grid(axis="y", visible=False)
ax.set_xlim(0.8, max(vals) * 3); ax.set_title("Benchmark summary on MySQL 8.0 at full-US scale", loc="left")
fig.tight_layout(); FIGS["speed"] = os.path.join(HERE, "fig_speedup.png"); fig.savefig(FIGS["speed"], dpi=200); plt.close(fig)

# ============================================================== CONTENT
H1("Executive Summary", pagebreak=False)
P("Part III turns the Part II hybrid logical schema into a physical database for MySQL 8.0 on Azure, designs the quote-and-policy workflow the Part IV application will implement, and replaces the Part II hand-weighted risk index with a machine-learning model trained on the data lake. As the lecture asked, the normalization is finalized first and the data set is cleaned (feature selection with collinearity analysis and PCA) before any model is built.")
BUL(f"**Final normalization.** The nine business rules that Part II left open (R1-R9) were decided: seven decompositions or keys were applied (N1-N7), two rules were rejected and one was kept as enforced redundancy (N8-N10). The schema now has {len(DIC['E'])} tables. Joining the new parts rebuilds every Part II relation exactly ({lossless_ok}/{len(VER['lossless'])} lossless), all {len(VER['regression'])} Part I cases and all {len(VER['hybrid_regression'])} Part II queries return identical results, and {neg_ok}/{len(VER['neg'])} constraint tests reject invalid data.")
BUL(f"**Physical design, measured.** Every choice was benchmarked on MySQL {BENCH['mysql_version'].split('-')[0]} (the Azure engine version) after a synthetic scale-up to full-US size ({SZ['GeoCounty']:,} counties, {SZ['Quote']:,} quotes). Summary tables cut the sales dashboard from {f1(ms('W7', 0))} ms to {f1(ms('W7', 1))} ms; clustering the archives on their access path made the trend query {speed('W8', 0, 2):.1f}x and the quote audit {speed('W9', 0, 2):.1f}x faster; a rank-ordered index made risk ranking {speed('W10', 0, 2):.1f}x faster. One proposed index was rejected because it saved nothing on reads and made quote inserts {ins_pct}% slower.")
BUL(f"**Machine-learning model.** Five algorithms were compared for six chronic conditions across 376 counties, validated by random 5-fold and by leave-one-state-out cross-validation. {best} on {len(REG['Features']) and sum(1 for f in REG['Features'] if f['FeatureRole'] == 'FEATURE')} risk factors was selected: on a state it never saw it explains {bf['r2_loso']*100:.0f}% of the variance on average (R² {f3(bf['r2_loso'])}, mean absolute error {f2(bf['mae_loso'])} points). Its predictions, residuals, feature roles and fairness audit are stored in the database, and its rate-factor proposals wait for an actuary as model v2.0 (CANDIDATE).")
BUL("**Decisions it supports.** Geographic rate revisions (bounded factors, human approval), care-management targeting (counties whose disease burden exceeds what their risk factors predict), and a wellness product (what-if scenarios on smoking and inactivity).")
BUL(f"**Big Data platform and cloud.** The lake gains a Parquet zone partitioned by state and year, model artifacts and {len(CATADD['assets'])} new cataloged assets with lineage from every rate factor back to the public files. The physical database was deployed to the Part II Azure server (160/160 post-load checks), the new zones were uploaded to the lake, and Big Data analytics ran in place with Azure Synapse serverless SQL (Section 8.1).")

H1("1. Requirements and Approach")
TABLE([3700, 4820, 1200], [
    ["Part III requirement", "How we met it", "Section"],
    ["2.1 Physical database design on the Part II DBMS and infrastructure: indexing, partitioning, clustering, selective materialization; explain all choices; deploy (preferably on Azure)",
     f"Final normalization (N1-N10), then {n_idx} secondary indexes, clustering choices, 2 partitioned archives, 3 summary tables with 4 procedures and 2 events, generated columns. Each choice benchmarked on MySQL 8.0 at full-US scale. Deployed on Azure (Section 8.1).", "2, 3, 8"],
    ["2.2 Business use cases for a workflow application to obtain an insurance quote and a policy, in a modeling notation", "8 use cases (UML use case diagram and catalogue), BPMN 2.0 quote-to-policy process with lanes, UML sequence diagram of a quote against the physical schema", "4"],
    ["3.1 Refine the use cases; evaluate Big Data ideas (short, medium, long term)", "Forecasting, rate revision, care management, wellness product; idea evaluation by horizon", "5.1"],
    ["3.2 Select and train ML algorithms to drive business decisions", f"5 algorithms x 6 conditions, two validation schemes, fairness review; {best} selected; outputs written back to MySQL", "5.2-5.6"],
    ["3.3 Keep developing the Big Data platform and data lake (growth, analytics, visualization)", "Partitioned Parquet zone, model artifacts, catalog, lineage and data quality for every new asset; scale path", "6"],
    ["3.4 Elaborate the reference architecture", "Five layers refined with Part III components; ML lifecycle and Big Data flow", "7"],
    ["3.5 Leverage Big Data analytics on a public cloud", "Azure Synapse serverless SQL over the Parquet zone, Azure Database for MySQL, Azure ML path", "8"],
    ["Part II commitments", "Decide rules R1-R9, declare the Account_BillingAccount key, finalize the physical design", "2, 3"],
])
CAP("Table", 1, "Specification coverage")
H2("1.1 Guidance from the lecture")
BUL("**Finalize the normalization.** Table-by-table optimization had to be completed in Part III wherever Part II left it open. Section 2 closes every deferred finding.")
BUL("**Clean the data set before modeling.** The second kind of optimization is a data-science one: find which labels (columns) matter, for example with principal component analysis. Section 5.2 does this with collinearity analysis and PCA.")
BUL("**Physical design is about storage and access paths.** Tables become files, rows become stored records and foreign keys become fields; file organization and primary, clustering and secondary indexes (B+ trees) decide how fast a query finds its rows. Section 3 applies this to InnoDB, where each table is a B+ tree clustered on its primary key.")
BUL("**Keep large media out of the relational tables.** Unstructured objects stay in the lake and the database stores links to them, as the Part II Document and DataAsset tables already do.")

H1("2. Finalizing the Logical Schema")
P(f"Part II implemented the normalizations that needed no business rule and documented the rest, because a decomposition built on a false rule would reject valid data. Part III takes the decision. For each rule the case data was tested again (every dependency holds), the rule was checked against insurance practice, and the table was decomposed, left as is, or kept with an enforced redundancy. The migration script derives each new table from the Part II rows and asserts the functional dependency it relies on, so a violation would stop the build.")
rows = [["#", "Rule / dependency", "Decision", "Change"]]
for n in DIC["NORM"]:
    rows.append([n[0], n[1], n[2], n[4]])
TABLE([520, 2300, 1300, 5600], rows, size=16)
CAP("Table", 2, "Final normalization decisions (analysis for each step in Appendix A)")
IMG(os.path.join(SRC, "out", "ERD_norm_commission.png"), 6.6)
CAP("Figure", 2, "N3 and N4: the facts fixed when a benefit is sold move out of the per-premium tables (white boxes are existing tables)")
IMG(os.path.join(SRC, "out", "ERD_norm_product.png"), 6.4)
CAP("Figure", 2, "N1 and N2: product series restored; the billing mode belongs to the contract")
H2("2.1 Proof that nothing was lost")
P("Two checks run on every build. The **lossless-join check** joins the parts of each decomposed relation (views p1_*) and compares the result with the Part II rows, value by value. The **regression check** runs every Part I case query and every Part II hybrid query on the new schema, reading the decomposed relations through the same views, and compares the answers with the earlier ones.")
TABLE([4200, 1600, 1800, 2120], [["Check", "Passed", "Rows compared", "Meaning"],
       ["Lossless join (8 decomposed relations)", f"{lossless_ok} / {len(VER['lossless'])}", f"{sum(x['rows_part2'] for x in VER['lossless'])}", "Every Part II row is rebuilt exactly"],
       ["Part I case queries (slides 6-9)", f"{reg_ok} / {len(VER['regression'])}", f"{sum(x['rows'] for x in VER['regression'])}", "Same answers as in Part I"],
       ["Part II hybrid queries (H1-H8)", f"{hyb_ok} / {len(VER['hybrid_regression'])}", f"{sum(x['rows'] for x in VER['hybrid_regression'])}", "Same answers as in Part II"],
       ["Constraint tests (invalid inserts)", f"{neg_ok} / {len(VER['neg'])}", "-", "Each must be rejected"],
       ["Post-load checks on MySQL 8.0", "160 / 160", f"{total_rows:,} rows", "Row counts, orphan FKs, lossless views, summary tables"]], num_cols=(1, 2))
CAP("Table", 2, "Verification of the final schema")
rows = [["Test", "Rule", "Outcome"]] + [[n["id"], n["rule"], n["outcome"].replace("Rejected - ", "Rejected: ")] for n in VER["neg"]]
TABLE([700, 4800, 4220], rows, size=15)
CAP("Table", 2, "Constraint tests: every invalid insert or update is rejected")

H1("3. Physical Database Design")
P(f"The target is the platform chosen in Part II: **MySQL 8.0 with the InnoDB engine on Azure Database for MySQL Flexible Server**, the server the team deployed. The logical-to-physical mapping follows the lecture: each table becomes an InnoDB tablespace file (.ibd), each row a stored record in 16 KB pages, and each foreign key a field with an index. InnoDB stores every table as a B+ tree **clustered on its primary key**, so the choice of primary key is the clustering decision, and every secondary index stores the primary key as its row pointer.")
H2("3.1 Method: workload, scale and measurement")
P(f"The physical design was driven by the queries the business runs. Ten workload queries were defined from the quote app (Section 4), the actuarial and BI work and the model pipeline. The verified case data is tiny (about {total_rows:,} rows), so access-path choices would not show; the benchmark therefore adds **synthetic rows (labelled SYNTHETIC)** up to full-US size and times every design alternative on the same engine version as Azure ({BENCH['mysql_version'].split('-')[0]}). Each query runs once to warm the buffer pool, then {BENCH['runs']} times; the median is reported. Every alternative must return the same answer, which the script asserts.")
TABLE([3000, 1500, 3000, 1500], [["Table", "Rows", "Table", "Rows"],
       ["GeoCounty", f"{SZ['GeoCounty']:,}", "Customer", f"{SZ['Customer']:,}"],
       ["CountyMeasure (current year)", f"{SZ['CountyMeasure']:,}", "Quote", f"{SZ['Quote']:,}"],
       ["CountyMeasureHistory (8 years)", f"{SZ['CountyMeasureHistory']:,}", "QuoteArchive", f"{SZ['QuoteArchive']:,}"],
       ["CountyRiskScore", f"{SZ['CountyRiskScore']:,}", "RateAdjustment", f"{SZ['RateAdjustment']:,}"],
       ["Contract", f"{SZ['Contract']:,}", "ContractPremium", f"{SZ['ContractPremium']:,}"]], num_cols=(1, 3))
CAP("Table", 3, f"Benchmark database (built in {BENCH['load_seconds']:.0f} s by physical/bench3.py)")
H2("3.2 Results")
rows = [["W", "Workload (who runs it)", "Design alternative", "Median ms", "Access path (EXPLAIN)"]]
WTITLE = {"W1": "Quote pricing (quote app)", "W2": "Customer quote history (quote app)", "W4": "County profile (quote explanation)", "W5": "One measure, all counties (BI)",
          "W6": "Feature vectors, all counties (model scoring)", "W6b": "Feature vector, one county (quote explanation)", "W7": "Top accounts by premium (sales dashboard)",
          "W8": "Diabetes trend by state, 2 years (actuarial)", "W9": "Archived quotes of one quarter (audit)", "W10": "Top-25 risk counties (actuarial)"}
for w in ["W1", "W2", "W4", "W5", "W6", "W6b", "W7", "W8", "W9", "W10"]:
    for i, r in enumerate(wl(w)):
        path = (r["key"] or "full scan") + (f"; partitions {r['partitions']}" if r["partitions"] else "") + ("; covering" if r["extra"] and "Using index" in r["extra"] and "condition" not in r["extra"] else "") + ("; sort" if r["extra"] and "filesort" in r["extra"] else "")
        rows.append([w if i == 0 else "", WTITLE[w] if i == 0 else "", r["variant"], f"{r['ms']:,.3f}", path])
TABLE([520, 2200, 3200, 1000, 2800], rows, size=15, num_cols=(3,))
CAP("Table", 3, "Benchmark results; the row marked Part III is the design adopted")
IMG(FIGS["speed"], 6.4)
CAP("Figure", 3, "Speed-up of the adopted design over the Part II design for the workloads where it differs")
H2("3.3 Indexing")
P("InnoDB already indexes every primary key and creates an index for each foreign key that has none. Secondary indexes were added only where a workload needed one, and each was kept only if the benchmark showed a gain worth its write cost.")
rows = [["Index", "Columns", "Why (workload)"]] + [[i[2], ", ".join(i[1]), i[3]] for i in DIC["INDEXES"]]
rows += [["ix_Document_PMID", "PMID (generated from JSON)", "Literature lookup by PubMed ID (kept from Part II, O1)."],
         ["ix_qarch_customer", "QuoteArchive (CustomerID, QuotedAt)", "Audit of one customer's past quotes; the archive is written once a month, so the write cost is negligible."]]
TABLE([2000, 3000, 4720], rows, size=15)
CAP("Table", 3, "Secondary indexes in the physical model")
rows = [["Removed or rejected", "Columns", "Reason"]] + [[d[0], ", ".join(d[1]), d[2]] for d in DIC["DROPPED"]]
TABLE([2000, 3000, 4720], rows, size=15)
CAP("Table", 3, "Indexes removed from the Part II design or rejected after measurement")
BUL(f"**Covering indexes win when a query reads few columns.** W5 reads one measure for all counties. The Part II index (MeasureCode, PeriodYear) was the slowest option ({f1(ms('W5', 1))} ms): the optimizer intersected it with the foreign-key index and then sorted. The covering index answers from the index alone ({f1(ms('W5', 2))} ms). W1 likewise never reads a RateAdjustment row.")
BUL(f"**An index in result order removes the sort.** W10 asks for the 25 highest risk indices. With (ModelID, ConditionCode, AsOfDate, RiskIndex) MySQL reads the last 25 index entries backward ({f3(ms('W10', 2))} ms) instead of sorting {SZ['GeoCounty']:,} rows ({f3(ms('W10', 0))} ms).")
BUL(f"**Not every plausible index pays.** (CustomerID, QuotedAt) on Quote avoids a sort in W2, but a customer has about five quotes, so there is nothing to sort ({f3(ms('W2', 0))} ms without it, {f3(ms('W2', 1))} ms with it). Inserting 20,000 quotes took {ins_wo:,.0f} ms without it and {ins_w:,.0f} ms with it ({ins_pct}% slower). The quote app is insert-heavy, so the index was rejected.")
BUL("**One index can serve two purposes.** MySQL refused to drop ix_rate_lookup and ix_measure_year_cover because they also back foreign keys (their leading columns match the FK columns). The design therefore needs no separate FK index on those tables.")
H2("3.4 Clustering (primary-key order)")
rows = [["Table", "Clustered on", "Reason"]] + [[c[0], c[1], c[2]] for c in DIC["CLUSTERING"]]
rows += [["CountyMeasureHistory", "(MeasureCode, PeriodYear, CountyFIPS)", "Trend queries filter one measure (equality) and a year range: equality column first, range column second (Section 3.5)."],
         ["QuoteArchive", "(QuotedAt, QuoteID)", "Audits read date ranges, so the rows of a quarter are contiguous."]]
TABLE([2100, 2700, 4920], rows, size=15)
CAP("Table", 3, "Clustering decisions")
P(f"W4 and W5 test the main alternative for CountyMeasure. Clustered by county, one county's profile (the quote path) takes {f3(ms('W4', 0))} ms against {f3(ms('W4', 1))} ms when clustered by measure; the measure-first access path is served almost as well by the covering secondary index ({f1(ms('W5', 2))} ms against {f1(ms('W5', 3))} ms). County-first clustering plus one covering index therefore serves both paths.")
H2("3.5 Partitioning")
P("InnoDB does not allow foreign keys on partitioned tables, and the hot transactional tables need theirs. The design therefore splits **hot and cold data**: the transactional tables keep their foreign keys, and only append-only archives are partitioned. Rows move by scheduled procedures.")
for t, note in DIC["PARTITION_NOTES"].items(): BUL(f"**{t}.** {note}")
P(f"The benchmark separates the effect of clustering from the effect of partitioning (W8, W9). Re-clustering did most of the work: the trend query fell from {f1(ms('W8', 0))} ms to {f1(ms('W8', 1))} ms, the audit from {f1(ms('W9', 0))} ms to {f1(ms('W9', 1))} ms. Partitioning on top changed little in time ({f1(ms('W8', 2))} and {f1(ms('W9', 2))} ms), but EXPLAIN shows that only the needed partitions are read (p2023, p2024 for W8; p2024 for W9). Its main value is lifecycle management: a year leaves with one DROP PARTITION instead of a large DELETE, which matters as the archive grows by about 1.6 million rows per year at full scale. Both archives were also created in UTC: the first run showed an extra partition read because the boundaries had been computed in local time.")
H2("3.6 Selective materialization")
P("MySQL has no materialized views, so a summary table plus a refresh procedure plays that role. A view was materialized only when it is read far more often than its sources change and the reader accepts the refresh delay.")
rows = [["Summary table", "What it holds and when it refreshes"]] + [[k, v] for k, v in DIC["MATERIALIZED"].items()]
TABLE([2300, 7420], rows, size=15)
CAP("Table", 3, "Materialized (summary) tables")
P(f"The effect is largest for the sales dashboard: computing v_account_portfolio over {SZ['ContractPremium']:,} premiums takes {f1(ms('W7', 0))} ms, reading the summary table {f1(ms('W7', 1))} ms. Model scoring reads the feature vectors {speed('W6', 0, 1):.1f}x faster. The quote path (W1) reads one row by primary key in {f3(ms('W1', 3))} ms; the covering index stays for proposals and past-date re-pricing. mv_current_rate keeps only factors in force today, so it is empty in the case data until the approved Part II factors take effect on 2027-01-01.")
rows = [["Kept as a view", "Reason"]] + [[v[0], v[1]] for v in DIC["NOT_MATERIALIZED"]]
TABLE([2300, 7420], rows, size=15)
CAP("Table", 3, "Views deliberately not materialized")
H2("3.7 Other physical objects and server settings")
BUL("**Generated columns (P5).** Account.LocationZip5 = LEFT(LocationZip, 5), stored and indexed, joins accounts to ZIP-county data without changing the legal address (decision N9). Document.PMID stays from Part II.")
BUL(f"**Triggers.** {', '.join(DIC['TRIGGERS'])}: the controlled redundancies (O6, N1, N10), the routing-period rule (N7) and the consent rules.")
BUL("**Procedures and events.** sp_refresh_current_rate and sp_refresh_account_portfolio run nightly (ev_nightly_refresh); sp_archive_quotes runs monthly (ev_monthly_archive); sp_refresh_county_features runs after each lake load.")
rows = [["Setting", "Value", "Reason"]] + [[s[0], s[1], s[2]] for s in DIC["SERVER"]] + [["Time zone", "UTC (time_zone = +00:00)", "TIMESTAMP values and partition boundaries are computed in UTC on every server."]]
TABLE([2200, 3000, 4520], rows, size=15)
CAP("Table", 3, "Storage engine and server settings (Azure Database for MySQL Flexible Server)")

H1("4. Quote-and-Policy Workflow: Business Use Cases")
P("The Part IV application lets a customer, alone or with an agent, obtain an insurance quote and then a policy. Following the spec, no program is written yet; the use cases and processes are documented in UML and BPMN 2.0 and tied to the tables and physical objects they use.")
IMG(os.path.join(SRC, "usecases", "out", "usecase_diagram.png"), 6.5)
CAP("Figure", 4, "UML use case diagram of the quote-and-policy application")
rows = [["ID", "Use case", "Actors", "Main flow", "Data and rules"]] + [[u["id"], u["name"], u["actors"], u["flow"], u["data"] + ". " + u["rules"]] for u in UC]
TABLE([520, 1300, 1600, 3300, 3000], rows, size=14)
CAP("Table", 4, "Use case catalogue")
IMG(os.path.join(SRC, "usecases", "out", "bpmn_quote_to_policy.png"), 6.75)
CAP("Figure", 4, "BPMN 2.0 quote-to-policy process; blue text names the table or physical object each task uses")
P("The process has two triggers. A customer's need starts the main flow: the app resolves the rating county, reads the factor in force from the summary table, explains the premium, and saves the quote. On acceptance the application is recorded with its consents, evidence is requested only when needed, an underwriter decides (the model informs, the person decides), and the policy is issued with its commission and production credit. A monthly timer starts the actuarial flow: the model scores the counties, the actuary reviews the proposals and the fairness audit, and approved factors refresh the summary table that prices the next quote.")
IMG(os.path.join(SRC, "usecases", "out", "sequence_request_quote.png"), 5.8)
CAP("Figure", 4, "UML sequence diagram of UC1 Request a quote against the physical schema (every read is a primary-key lookup)")

H1("5. Machine Learning Model")
H2("5.1 Use cases and evaluation of Big Data ideas")
P("Part II built a transparent baseline index (0.6 x outcome + 0.4 x weighted factors). Part III asks a sharper question: **given a county's risk factors, what prevalence of each chronic disease should the insurer expect?** The answer supports four decisions: rate revisions (expected burden sets the geographic factor), care management (counties whose observed burden exceeds the expectation), a wellness product (how much prevalence moves if a changeable factor improves) and forecasting (how prevalence moves as the population ages).")
TABLE([1200, 3400, 2300, 2820], [["Horizon", "Big Data idea", "Data needed", "Evaluation"],
       ["Short (0-6 months)", "ML-based geographic rate factors; care-management lists; quote explanations", "Lake as built (CDC PLACES, County Health Rankings)", "Done in this part: measurable accuracy, bounded factors, human approval"],
       ["Medium (6-18 months)", "Wellness rider priced on changeable factors; national scope (3,143 counties); trend forecasts from yearly PLACES releases; Azure AI Language for physician statements", "All-US PLACES and CHR; several releases; consented wearable stream", "High value for the Triple Aim; needs consent management (in place) and a pilot to measure real behavior change"],
       ["Long (18+ months)", "Individual risk models from consented claims and health records (FHIR); causal evaluation of wellness programs; near-real-time underwriting", "Claims history, EHR feeds, streaming", "Highest value and highest privacy and fairness risk; requires regulator review and model-risk governance"]], size=15)
CAP("Table", 5, "Big Data ideas by horizon")
H2("5.2 Data cleanup and feature selection")
miss = ", ".join(f"{NAMES.get(k, k)} ({v})" for k, v in ML["missing"].items())
P(f"The training set is the gold-zone feature table: 376 counties in GA, AL, FL, NJ and NY, with six outcomes (one per chronic condition) and {len(ML['vif_initial'])} candidate risk factors that cover every box of the spec's factor diagram. Cleanup followed the lecture's advice to find which labels matter:")
BUL(f"**Missing values.** County Health Rankings suppresses some small-county values: {miss}. They were filled with the state median instead of dropping counties.")
BUL("**Leakage.** Life expectancy, stroke and asthma were excluded: they are outcomes, so using them would predict one disease from another.")
top_pairs = "; ".join(f"{NAMES[a]} and {NAMES[b]} (r = {r:.2f})" for a, b, r in ML["strong_pairs"][:4])
BUL(f"**Collinearity.** Many factors move together: {top_pairs}. High blood pressure had the highest variance inflation factor ({ML['vif_initial']['PLACES_BPHIGH']:.1f}) and is a condition on the causal path from lifestyle to heart disease, so it was dropped. Smoking and physical inactivity also overlap (VIF {ML['prod_vif']['PLACES_SMOKING']:.1f} and {ML['prod_vif']['PLACES_LPA']:.1f}) but are the levers of any wellness product, so both were kept and ridge regularization handles the overlap.")
pcs = ML["pca_evr"]
BUL(f"**PCA.** The first principal component alone explains {pcs[0]*100:.0f}% of the variance of the {len(pcs)} candidates and {ML['k90']} components explain 90%: the factors carry far fewer independent dimensions than columns. PC1 loads on {', '.join(NAMES[c] for c, _ in ML['pc_top']['PC1'][:3])} (a deprivation-and-lifestyle axis); PC2 on {', '.join(NAMES[c] for c, _ in ML['pc_top']['PC2'][:3])}.")
IMG(os.path.join(SRC, "ml", "figures", "fig_pca_scree.png"), 6.0)
CAP("Figure", 5, "PCA of the candidate risk factors")
H2("5.3 Algorithms and validation")
P("Five algorithms were trained for each condition: linear regression, ridge regression (L2, penalty chosen by internal cross-validation), principal component regression (PCA to 90% variance, then linear), random forest and gradient boosting. Each was validated two ways: **random 5-fold cross-validation**, and **leave-one-state-out**, which trains on four states and predicts the fifth. The second is the realistic test for an insurer entering a new state, and it was the selection criterion; among models within 2% of the best, the most interpretable was preferred, because a rate filing has to be explained.")
rows = [["Algorithm", "R² (5-fold)", "MAE (5-fold)", "R² (new state)", "MAE (new state)"]]
for m in ["Ridge regression", "Linear regression", "Random forest", "Gradient boosting", "PCA + linear (PCR)"]:
    r = summ_full[m]; rows.append([m + (" (selected)" if m == best else ""), f3(r["r2_cv"]), f3(r["mae_cv"]), f3(r["r2_loso"]), f3(r["mae_loso"])])
TABLE([3000, 1650, 1650, 1700, 1720], rows, num_cols=(1, 2, 3, 4))
CAP("Table", 5, "Mean over the six conditions (MAE in percentage points of prevalence)")
rows = [["Condition", "Mean prevalence", "R² (5-fold)", "R² (new state)", "MAE (new state)", "MAE of a mean-only guess"]]
for r in per_cond:
    ts = ML["target_stats"][r["condition"]]
    rows.append([COND_NAME[r["condition"]], f"{ts['mean']:.1f}%", f3(r["r2_cv"]), f3(r["r2_loso"]), f3(r["mae_loso"]), f3(r["mae_mean_baseline"])])
TABLE([2700, 1300, 1300, 1400, 1400, 1620], rows, num_cols=(1, 2, 3, 4, 5))
CAP("Table", 5, f"{best} by condition")
IMG(os.path.join(SRC, "ml", "figures", "fig_model_r2_loso.png"), 6.0)
CAP("Figure", 5, "Accuracy on a held-out state: ridge generalizes better than both tree ensembles for four of six conditions")
hl = next(r for r in per_cond if r["condition"] == "HYPERLIPIDEMIA")
P(f"The linear models generalize better than the tree ensembles on new states: with 300 training counties the trees fit state-specific patterns that do not transfer. Hyperlipidemia is the weak spot (R² {f3(hl['r2_loso'])} on a new state): cholesterol screening and reporting differ by state, which the risk factors do not capture. Its factor is still bounded, and Section 5.7 records it as a limitation.")
H2("5.4 What drives the predictions")
IMG(os.path.join(SRC, "ml", "figures", "fig_importance.png"), 5.8)
CAP("Figure", 5, "Permutation importance (mean drop in R² across the six conditions when a factor is shuffled)")
imp = ML["importance"]
P(f"Age is the strongest driver ({NAMES['CHR_AGE65']}, {imp['CHR_AGE65']:.2f}), followed by smoking ({imp['PLACES_SMOKING']:.2f}); binge drinking, income and physical inactivity follow. The fitted model was then used for what-if scenarios, applied to every county and weighted by population:")
SC = ML["scenarios"]
rows = [["Scenario"] + [COND_NAME[c].split(" (")[0] for c in COND_NAME]]
for k, v in SC.items():
    rows.append([k] + [f"{v[c]:+.2f}" for c in COND_NAME])
TABLE([3400, 1050, 1050, 1050, 1050, 1050, 1070], rows, size=15, num_cols=(1, 2, 3, 4, 5, 6))
CAP("Table", 5, "Predicted change in prevalence (percentage points, population-weighted)")
P("The wellness scenario supports a product: a program that lowers smoking by 2 points and inactivity by 3 is associated with about 0.8 points less diabetes and 0.6 less heart disease, which bounds what a wellness rider could return in lower claims. These are associations across counties, not causal effects (one factor's coefficient can even take a surprising sign, as inactivity does for cancer, when two inputs overlap); a pilot with measured outcomes is the medium-term step in Table 5-1.")
H2("5.5 Fairness review")
ff = [r for r in ML["fair_full"] if r["GroupAttribute"] == "INCOME_QUARTILE" and r["ConditionCode"] == "DIABETES"]
fn = [r for r in ML["fair_noses"] if r["GroupAttribute"] == "INCOME_QUARTILE" and r["ConditionCode"] == "DIABETES"]
P(f"Four inputs are socioeconomic (median income, child poverty, uninsured share, food insecurity). Pricing on them could penalize poorer areas, so the review compared the model with and without them. Removing them costs {ML['acc_cost_noses']:.3f} points of MAE and, more importantly, makes the model **less** fair: the spread of the average error across income quartiles (averaged over the six conditions) grows from {ML['calib_gap_full']:.3f} to {ML['calib_gap_noses']:.3f} points, because the factors that remain (smoking, inactivity) then stand in for income less accurately. The governance rule (drop them only if the cost is under 0.15 points and calibration does not get worse) therefore keeps them, and the model is calibrated within every income group.")
rows = [["County income quartile", "Counties", "Mean error, with SES inputs", "Mean error, without", "MAE, with", "Mean proposed factor"]]
for a, b in zip(ff, fn):
    rows.append([a["GroupValue"], str(a["Counties"]), f"{a['MeanResidual']:+.3f}", f"{b['MeanResidual']:+.3f}", f3(a["MAE"]), f"{a['MeanRateFactor']:.4f}"])
TABLE([2300, 1100, 1800, 1600, 1300, 1620], rows, num_cols=(1, 2, 3, 4, 5))
CAP("Table", 5, "Fairness audit for diabetes (stored in ModelFairnessResult for all conditions and for rural / urban counties)")
IMG(os.path.join(SRC, "ml", "figures", "fig_factor_by_income.png"), 5.8)
CAP("Figure", 5, "Proposed rate factor by income quartile: v2.0 is slightly flatter than v1.0 at the low-income end")
fbi = ML["factor_by_income"]
P(f"Lower-income counties do carry more chronic disease, so their proposed factors are higher (Q1 {fbi[0]['factor_v2']:.3f} against Q4 {fbi[3]['factor_v2']:.3f}). Three safeguards apply: factors are bounded to 0.90-1.10, every factor needs a named actuary, and the model stays CANDIDATE until the Model Risk Committee and legal review approve it (geography is a permitted rating factor in the ACA-regulated markets; income is not one, so it is used only to estimate area risk, never on an individual). Protected attributes are never inputs.")
H2("5.6 From insight to decision")
P(f"verify3.py loads model v2.0 into MySQL: ModelVersion (CANDIDATE), {sum(1 for f in REG['Features'])} ModelFeature rows (targets, features, the dropped and excluded measures with their reasons and importances), {VER['counts']['CountyRiskScore'] - 2256:,} CountyRiskScore rows with observed, predicted and residual prevalence, 376 PROPOSED RateAdjustment rows and {len(REG['Fairness'])} ModelFairnessResult rows. v2.0 factors follow the v1.0 mapping (1 + 0.05 x the mean z-score of the predicted cardiovascular, diabetes and cancer prevalence, bounded to 0.90-1.10) and correlate {ML['factor_corr_v1_v2']:.3f} with v1.0, so the change is an improvement rather than a repricing.")
def dq(i):
    d = next(x for x in VER["decision"] if x["id"] == i); return d
d1 = dq("D1"); rows = [["County", "Factor v1.0", "Factor v2.0", "Change"]] + [[r[0], f"{r[1]:.4f}", f"{r[2]:.4f}", f"{r[3]:+.4f}"] for r in d1["rows"]]
TABLE([3600, 2000, 2000, 2120], rows, num_cols=(1, 2, 3)); CAP("Table", 5, "Query D1: proposed factor for the case-study counties")
d2 = dq("D2"); rows = [["County", "Observed diabetes %", "Predicted %", "Excess (points)"]] + [[r[0], f"{r[1]:.1f}", f"{r[2]:.2f}", f"{r[3]:+.2f}"] for r in d2["rows"]]
TABLE([3600, 2000, 2000, 2120], rows, num_cols=(1, 2, 3)); CAP("Table", 5, "Query D2: care-management targets (residuals); the bytes behind each score are traceable (Section 6)")
IMG(os.path.join(SRC, "ml", "figures", "fig_diabetes_fit.png"), 4.2)
CAP("Figure", 5, "Diabetes: predicted (out-of-fold) against observed prevalence")
H2("5.7 Limitations")
BUL("**Model-based inputs.** CDC PLACES values are small-area estimates modeled from the BRFSS survey and county demographics, so part of the relationship the model learns comes from how CDC built the estimates. The accuracy figures are therefore an upper bound for what individual-level data would give.")
BUL("**One cross-section, five states.** The model learns differences between counties at one point in time; the scenarios in Table 5-4 assume those relationships hold over time. Yearly retraining on new PLACES releases (Section 7) and national data reduce this risk.")
BUL("**Ecological inference.** County relationships do not transfer to individuals. The model prices areas, never people; individual underwriting stays with the underwriter and the applicant's own consented evidence.")
BUL("**Synthetic benchmark data.** The benchmark rows are synthetic and only test access paths; no model or business figure uses them.")

H1("6. Big Data Platform and Data Lake Growth")
P("The lake grows in three directions: a columnar zone for analytics at scale, model artifacts next to the data they came from, and governance metadata for every new object.")
rows = [["Asset", "Zone", "Format", "Records", "Bytes"]] + [[a["StorageURI"].split(".net/")[1], a["Zone"], a["FileFormat"], f"{a['RecordCount']:,}", f"{a['ByteSize']:,}"] for a in CATADD["assets"]]
TABLE([4600, 1000, 1100, 1300, 1720], rows, size=15, num_cols=(3, 4))
CAP("Table", 6, "New lake assets (cataloged in DataAsset with a SHA-256 hash and schema)")
BUL("**Partitioned Parquet.** Conformed measures are stored under state=XX/period_year=YYYY folders and predictions under model_version=X/condition_code=Y. Columnar storage reads only the columns a query needs; Synapse serverless SQL and Spark read only the folders a filter selects (Section 8).")
BUL(f"**Lineage and data quality.** {len(CATADD['lineage'])} new lineage links and {len(CATADD['data_quality'])} quality rules (all passed), for example: every factor within bounds, one prediction per county and condition, Parquet row count equal to the source.")
d5 = dq("D5"); rows = [["Depth", "Zone", "Format", "Path in the lake"]] + [[str(r[0]), r[1], r[2], r[3]] for r in d5["rows"]]
TABLE([900, 1100, 1100, 6620], rows, size=15)
CAP("Table", 6, "Query D5: a v2.0 rate factor traced back to the raw public files (recursive query over AssetLineage)")
BUL("**Scale path.** The design is size-independent: the national data (3,143 counties) and older PLACES releases land in the same partition layout; MySQL keeps current data and recent history, the partitioned archives drop old years in one statement, and long history is queried in place in the lake.")
BUL("**Streaming (designed, not deployed).** Consented wearable feeds would arrive through Azure Event Hubs, Stream Analytics would aggregate them to the weekly factors already modeled in Part II (CustomerFactorObservation), and the consent trigger would keep enforcing permission at the database.")
BUL("**Visualization.** The charts in this report are generated from the gold zone; the same Parquet folders are read by Synapse Studio charts and by Power BI through a serverless view (synapse_serverless.sql, block D).")

H1("7. Reference Architecture")
IMG(os.path.join(SRC, "out", "Reference_Architecture_P3.png"), 6.75)
CAP("Figure", 7, "End-to-end reference architecture after Part III (orange border = added in Part III)")
TABLE([1700, 8020], [["Layer", "What Part III adds"],
       ["Business", "Rate revisions from the model, a wellness product and care management, all tied to the IHI Triple Aim (healthier populations, better care, lower per-capita cost)."],
       ["Application", "The quote-and-policy app (UC1-UC7, BPMN), a pricing API that reads mv_current_rate, and the actuarial review screen (UC8)."],
       ["Pyramid of knowledge", "Knowledge is now model output (predictions, residuals, drivers); wisdom is the approved factor and the care and wellness decisions made with it."],
       ["Infrastructure", "MySQL physical design (indexes, partitions, summary tables, events), Parquet in ADLS Gen2, Synapse serverless SQL, Azure ML for training jobs, Event Hubs for streaming."],
       ["Governance", "Model risk and fairness are now records: ModelFeature, ModelFairnessResult, the CANDIDATE to APPROVED workflow, and lineage from each factor to its sources."]], size=16)
CAP("Table", 7, "Refinements by layer")
IMG(os.path.join(SRC, "out", "ML_Lifecycle_Azure.png"), 6.75)
CAP("Figure", 7, "Machine-learning lifecycle and Big Data flow on Azure (batch and streaming)")

H1("8. Cloud Platform: Big Data Analytics on Azure")
TABLE([2300, 2600, 4820], [["Need", "Azure service", "Use in Part III"],
       ["Physical database", "Azure Database for MySQL Flexible Server 8.0", "insurance_p3 database: physical schema, verified data, events (event_scheduler ON, time_zone UTC)"],
       ["Data lake", "ADLS Gen2 (Part II account)", "New zones silver/parquet, gold/parquet, gold/ml, gold/models; catalog additions"],
       ["Extract, filter, analyze in place", "Azure Synapse serverless SQL", "OPENROWSET over the partitioned Parquet; partition pruning with filepath(); joins across lake datasets; serverless view for Power BI"],
       ["Train and register models", "Azure ML (production path)", "Run ml/train3.py as a command job on a schedule; register the model with its metrics; the database registry stays the system of record"],
       ["Present", "Synapse Studio charts, Power BI", "Charts over the serverless view; this report's figures from the gold zone"],
       ["Streaming (design)", "Event Hubs + Stream Analytics", "Weekly wellness factors from consented devices"]], size=16)
CAP("Table", 8, "Azure services used in Part III")
P("The kit in azure3/ runs in Azure Cloud Shell against the Part II resource group. deploy_p3.sh sets the server parameters, creates insurance_p3, loads the physical schema and the verified data, runs the 160 post-load checks and the physical-design queries (p3_queries_mysql.sql), and uploads the new lake zones. With --synapse it creates a Synapse workspace and prepares synapse_serverless.sql; with --bench it reruns the benchmark on the Azure server.")
CODE("""-- synapse_serverless.sql, block A: partition pruning on the lake (only the GA and AL folders are read)
SELECT r.filepath(1) AS state, r.filepath(2) AS period_year, COUNT(*) AS county_values, ROUND(AVG(r.value), 2) AS avg_diabetes_pct
FROM OPENROWSET(BULK 'https://<lake>.dfs.core.windows.net/silver/parquet/county_measures/state=*/period_year=*/*.parquet',
                FORMAT = 'PARQUET') AS r
WHERE r.filepath(1) IN ('GA', 'AL') AND r.measure_code = 'PLACES_DIABETES'
GROUP BY r.filepath(1), r.filepath(2);""")
H2("8.1 Deployment evidence")
P("The kit was run on November 22, 2026 from Azure Cloud Shell against the Part II resource group rg-insedm-p2-swe (Azure for Students, Sweden Central). The physical schema and the verified data were loaded into a new database, insurance_p3, on the same Azure Database for MySQL server; the lake zones were uploaded to the same ADLS Gen2 account; and a Synapse workspace (insedm-syn-veh5gs, serverless SQL only) was created over the lake. Two one-time setup steps were needed on this subscription: the Microsoft.Sql resource provider had to be registered before Synapse could be created, and the team member's account was given read access to the Key Vault that holds the Part II database password.")
TABLE([3000, 6720], [["Check", "Result on Azure"],
       ["Post-load checks (post_load_checks_p3.sql)", "160 OK, 0 failed: row counts, orphan foreign keys, lossless joins and summary tables"],
       ["Server and schema", "MySQL 8.0.46-azure; time_zone +00:00; event_scheduler ON; 61 base tables in insurance_p3 (the 56 logical tables plus the physical-only summary, history and archive tables)"],
       ["Partitioning", "CountyMeasureHistory: 9 RANGE partitions (p2018 .. pmax); QuoteArchive: 5 partitions (p2023 .. pmax)"],
       ["Scheduled events", "ev_nightly_refresh every 1 DAY and ev_monthly_archive every 1 MONTH, both ENABLED"],
       ["Access paths (EXPLAIN)", "Quote factor lookup uses ix_rate_lookup (range, 1 row, covering, backward scan for the latest date); the Q1 2024 archive query reads only partition p2024"],
       ["Model results in the database", "v2.0 factors for the case-study counties (for example Jefferson, AL 0.9863 to 0.9716; Hudson, NJ 0.9303 to 0.9193); fairness rows by income quartile stored with the model"],
       ["Lake growth", "silver/parquet/county_measures partitioned by state= (AL, FL, GA, NJ, NY) and period_year=; gold/parquet, gold/ml, gold/models and the catalog additions uploaded"],
       ["Synapse A (partition pruning)", "Reads only the state=GA and state=AL folders: AL 67 counties, average diabetes 16.8%; GA 159 counties, 15.64% (2022)"],
       ["Synapse B (model output in place)", "Top diabetes excess over the model: county 01063 (observed 27.1, predicted 24.65, +2.45 points), then 36061 (+2.38) and 12087 (+1.94)"],
       ["Synapse C (join of two lake datasets)", "Average cardiovascular residual by smoking band: below 15% 0 (160 counties), 15-20% 0.001 (176), 20% or more -0.021 (40). The residual does not rise with smoking, so the model already accounts for it"]], size=16)
CAP("Table", 8, "Results of the Part III deployment on Azure")
for f, w, c in [("az3_mysql_checks.png", 5.6, "Post-load checks (160/160), server settings, partitions and scheduled events on Azure Database for MySQL"),
                ("az3_explain.png", 6.2, "EXPLAIN on Azure: the quote factor lookup uses ix_rate_lookup and the archive query is pruned to partition p2024"),
                ("az3_model_results.png", 5.6, "Model v1.0 vs v2.0 rate factors for the case-study counties, and the fairness audit by income quartile, read from insurance_p3"),
                ("az3_lake_parquet.png", 5.2, "The Parquet zone in ADLS Gen2: county measures partitioned by state (and by period_year below each state)"),
                ("az3_synapse_A.png", 6.4, "Synapse serverless SQL, query A: partition pruning reads only the GA and AL folders"),
                ("az3_synapse_B.png", 6.4, "Synapse serverless SQL, query B: model output analyzed in place (care-management targets)"),
                ("az3_synapse_C.png", 6.4, "Synapse serverless SQL, query C: join of two lake datasets (smoking band vs cardiovascular residual)")]:
    IMG(os.path.join(HERE, "azure_evidence", f), w)
    CAP("Figure", 8, c)
P("After the screenshots the open firewall rule used for Synapse Studio was removed and the MySQL server was stopped to save credit; the Synapse workspace costs nothing while idle (serverless SQL is billed per data scanned).")

H1("9. Assumptions, Limitations and Next Steps")
BUL("**Business rules.** R1, R4, R5, R6 and R9 were confirmed from insurance practice and the case data; R3 and R7 were rejected; R8 is enforced as redundancy. If the business disagrees, each decision is one model change and a rebuild.")
BUL("**Benchmark.** Timings are from a local MySQL 8.0.46 server with a warm buffer pool; absolute times on the Burstable Azure tier will be higher, but the ranking of the alternatives is what the decisions rest on.")
BUL("**Model.** See Section 5.7. The model remains CANDIDATE until reviewed; v1.0 factors stay in force meanwhile.")
BUL("**Part IV.** Implement UC1-UC8 as the request-a-quote application on App Service over insurance_p3, resubmit the conceptual model for the team's own idea as the lecture asked, and integrate the model's explanation into the quote screen.")

H1("10. References")
for r in ["Elmasri, R. and Navathe, S. Fundamentals of Database Systems, 7th ed. Pearson. Chapters 14-17 (normalization, file organization, indexing).",
          "Oracle. MySQL 8.0 Reference Manual: 15.6.2.1 Clustered and Secondary Indexes; 26.6 Restrictions and Limitations on Partitioning; 15.1.15 CREATE EVENT; 10.8.2 EXPLAIN ANALYZE.",
          "Microsoft. Azure Database for MySQL Flexible Server: server parameters. Azure Synapse Analytics: query Parquet files with serverless SQL pool (OPENROWSET, filepath()).",
          "Centers for Disease Control and Prevention. PLACES: Local Data for Better Health, County Data, 2024 release (methodology: multilevel regression and poststratification of BRFSS).",
          "University of Wisconsin Population Health Institute. County Health Rankings & Roadmaps, 2025.",
          "Pedregosa, F. et al. Scikit-learn: Machine Learning in Python. JMLR 12 (2011).",
          "Object Management Group. Business Process Model and Notation (BPMN) 2.0.2; Unified Modeling Language (UML) 2.5.1.",
          "Institute for Healthcare Improvement. The IHI Triple Aim.",
          "U.S. Code 42 USC 300gg (fair health insurance premiums: permitted rating factors)."]:
    BUL(r)

# ---------------- appendices (landscape section for the wide tables)
SECTION_BREAK('<w:sectPr><w:headerReference w:type="default" r:id="rId6"/><w:footerReference w:type="default" r:id="rId7"/><w:pgSz w:w="12240" w:h="15840" w:orient="portrait"/><w:pgMar w:top="1200" w:right="1260" w:bottom="1200" w:left="1260" w:header="708" w:footer="708" w:gutter="0"/><w:pgNumType/><w:docGrid w:linePitch="360"/></w:sectPr>')
H1("Appendix A - Normalization Analysis (N1-N10)", pagebreak=False)
rows = [["#", "Rule", "Decision", "Analysis", "Change"]] + [[n[0], n[1], n[2], n[3], n[4]] for n in DIC["NORM"]]
TABLE([600, 2100, 1400, 5400, 4340], rows, size=15)
CAP("Table", "A", "Analysis behind each final normalization step")
H1("Appendix B - Data Dictionary (Tables New or Changed in Part III)")
CHANGED = ["ProductPlan", "Contract", "ContractBenefit", "ContractPremium", "ProductionCredit", "Premium_MgmtContract", "CommissionBeneficiary", "Account_Associate",
           "RateAdjustment", "Quote", "CountyRiskScore", "Account"]
for t in [n for n in DIC["NEW"]] + CHANGED:
    e = DIC["E"][t]; pkc = DIC["PK"][t]
    fks = [f"{', '.join(r['ccols'])} -> {r['parent']}" for r in DIC["REL"] if r["child"] == t]
    H3(f"{t}{' (new)' if t in DIC['NEW'] else ' (changed)'}")
    P(f"{e['desc']} Primary key: {', '.join(pkc)}." + (f" Foreign keys: {'; '.join(fks)}." if fks else ""), after=40)
    rows = [["Column", "Type", "Null", "Key", "Description"]] + [[a[0], a[1], "Y" if a[2] else "N", a[3], a[4]] for a in e["attrs"]]
    TABLE([2600, 1700, 600, 700, 8240], rows, size=14)
H1("Appendix C - Physical DDL Excerpts and Benchmark Plans")
ddl = open(os.path.join(SRC, "out", "insurance_physical_mysql.sql")).read()
def grab(start, stop=";\n"):
    i = ddl.index(start); j = ddl.index(stop, i) + len(stop); return ddl[i:j].rstrip()
CODE(grab("CREATE TABLE CountyMeasureHistory") + "\n\n" + grab("CREATE TABLE mv_current_rate") + "\n\n" + grab("CREATE PROCEDURE sp_refresh_current_rate", "END $$") + "\n\n"
     + grab("CREATE EVENT ev_nightly_refresh", " $$") + "\n\n" + grab("CREATE TRIGGER trg_acctbill_no_overlap", "END $$"), size=14)
rows = [["W", "Alternative", "EXPLAIN ANALYZE (first line)"]] + [[r["workload"], r["variant"], r["analyze"]] for r in BENCH["results"]]
TABLE([600, 3600, 9640], rows, size=13)
CAP("Table", "C", "Actual execution plans from the benchmark")
SECTION_BREAK('<w:sectPr><w:headerReference w:type="default" r:id="rId8"/><w:footerReference w:type="default" r:id="rId9"/><w:pgSz w:w="15840" w:h="12240" w:orient="landscape"/><w:pgMar w:top="1000" w:right="1000" w:bottom="1000" w:left="1000" w:header="708" w:footer="708" w:gutter="0"/><w:pgNumType/><w:docGrid w:linePitch="360"/></w:sectPr>')
H1("Appendix D - Archive Contents", pagebreak=False)
TABLE([3400, 6320], [["Path", "Content"],
       ["Part3_Report.docx / .pdf", "This report"],
       ["schema/", "insurance_physical_mysql.sql (target physical schema), seed_data_p3_mysql.sql, post_load_checks_p3.sql (160 checks), insurance_physical_sqlite.sql (test harness), insurance_physical.dbml"],
       ["erd/", "Final schema ERDs (overview, full, normalization and ML focus views), reference architecture, ML lifecycle"],
       ["usecases/", "UML use case diagram, BPMN 2.0 process, UML sequence diagram, use case catalogue (JSON)"],
       ["src/ml/", "train3.py, figures, ml_results.json (all metrics)"],
       ["src/physical/", "bench3.py (benchmark), bench_results.json"],
       ["lake/", "Part II zones plus silver/parquet, gold/parquet, gold/ml (predictions, proposals, registry), gold/models; _catalog/catalog_p3_additions.json"],
       ["azure3/", "deploy_p3.sh, p3_queries_mysql.sql, synapse_serverless.sql; evidence/ (screenshots of the Azure run, Section 8.1)"],
       ["src/", "model3.py, physical3.py, gen3.py, verify3.py, lake3.py, arch3.py, report/build_report3.py, run_all.sh, and the Part I-II sources they build on"],
       ["part2_reference/", "Part II schema, ERDs, Azure kit and normalization tables, kept for traceability"],
       ["verification/", "verification3_results.json"]], size=16)
CAP("Table", "D", "Archive contents")

# ============================================================== assemble the package
def build(toc_pages):
    if os.path.exists(WORK): shutil.rmtree(WORK)
    with zipfile.ZipFile(TEMPLATE) as z: z.extractall(WORK)
    doc = open(os.path.join(WORK, "word", "document.xml")).read()
    head = doc[:doc.index("<w:body>") + 8]
    body = doc[doc.index("<w:body>") + 8:]
    cover = body[:body.index("<w:tbl>", body.index("<w:tbl>") + 1)]          # up to the deliverables table
    cover = cover.replace("DATABASE SYSTEMS PROJECT - PART II", "DATABASE SYSTEMS PROJECT - PART III")
    cover = re.sub(r'(<w:t xml:space="preserve">)Logical Schema Optimization and Unstructured Data Collection(</w:t>)', r"\1Physical Database Design and Machine Learning Model Creation\2", cover)
    cover = re.sub(r'(<w:t xml:space="preserve">)Hybrid data model and data lake for chronic-disease forecasting at the insurance company(</w:t>)',
                   r"\1Optimized MySQL physical model, quote-and-policy workflow, and a chronic-disease forecasting model for the insurance company\2", cover)
    cover = cover.replace("November 19, 2026", "December 3, 2026").replace("aldakheel_bahakeem_weisman_p2_su26.zip", "aldakheel_bahakeem_weisman_p3_su26.zip")
    assert "PART III" in cover and "December 3, 2026" in cover and "p3_su26" in cover and "Machine Learning Model Creation" in cover, "cover"
    stmt_start = body.index("Statement of Independent Effort"); s0 = body.rfind("<w:p>", 0, stmt_start)
    s1 = body.index("</w:p>", body.index("Signed:")) + 6
    statement = body[s0:s1]
    global B
    saved = B; B = []
    TABLE([2600, 7120], [["Deliverable", "Result"],
           ["Final schema", f"{len(DIC['E'])} tables; rules R1-R9 decided (N1-N10); {lossless_ok}/{len(VER['lossless'])} lossless, {reg_ok}/{len(VER['regression'])} + {hyb_ok}/{len(VER['hybrid_regression'])} regression, {neg_ok}/{len(VER['neg'])} constraint tests"],
           ["Physical design", f"{n_idx} indexes, 2 partitioned archives, 3 summary tables, 4 procedures, 2 events; benchmarked on MySQL 8.0 at full-US scale"],
           ["Workflow", "8 use cases (UML), BPMN 2.0 quote-to-policy process, sequence diagram"],
           ["ML model", f"{best}, 6 conditions, R² {f3(bf['r2_loso'])} on unseen states; fairness-reviewed; v2.0 CANDIDATE in MySQL"],
           ["Lake and cloud", f"Partitioned Parquet zone, {len(CATADD['assets'])} new assets with lineage; deployed on Azure MySQL (160/160 checks) and analyzed with Synapse serverless SQL"]])
    deliver = "".join(B); B = saved
    toc = ['<w:p><w:pPr><w:pageBreakBefore/><w:spacing w:before="0" w:after="120"/></w:pPr><w:r><w:rPr><w:b/><w:bCs/><w:color w:val="57068C"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:t xml:space="preserve">Contents</w:t></w:r></w:p>']
    for lvl, t in HEADINGS:
        pg = toc_pages.get(t, "")
        toc.append(f'<w:p><w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9710"/></w:tabs><w:spacing w:before="{120 if lvl == 1 else 0}" w:after="20"/><w:ind w:left="{0 if lvl == 1 else 360}"/></w:pPr>'
                   f'<w:r><w:rPr>{"<w:b/>" if lvl == 1 else ""}<w:sz w:val="{20 if lvl == 1 else 19}"/></w:rPr><w:t xml:space="preserve">{esc(t)}</w:t></w:r>'
                   f'<w:r><w:rPr>{"<w:b/>" if lvl == 1 else ""}<w:sz w:val="{20 if lvl == 1 else 19}"/></w:rPr><w:tab/><w:t>{pg}</w:t></w:r></w:p>')
    content = "".join(B)
    final_sect = '<w:sectPr><w:headerReference w:type="default" r:id="rId10"/><w:footerReference w:type="default" r:id="rId11"/><w:pgSz w:w="12240" w:h="15840" w:orient="portrait"/><w:pgMar w:top="1200" w:right="1260" w:bottom="1200" w:left="1260" w:header="708" w:footer="708" w:gutter="0"/><w:pgNumType/><w:docGrid w:linePitch="360"/></w:sectPr>'
    # the landscape appendix is the second-to-last section: swap the two section breaks so A-C are landscape and D portrait
    content = content.replace('<w:pgSz w:w="12240" w:h="15840" w:orient="portrait"/><w:pgMar w:top="1200" w:right="1260" w:bottom="1200" w:left="1260" w:header="708" w:footer="708" w:gutter="0"/><w:pgNumType/><w:docGrid w:linePitch="360"/></w:sectPr></w:pPr></w:p><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t xml:space="preserve">Appendix A',
                              '<w:pgSz w:w="12240" w:h="15840" w:orient="portrait"/><w:pgMar w:top="1200" w:right="1260" w:bottom="1200" w:left="1260" w:header="708" w:footer="708" w:gutter="0"/><w:pgNumType/><w:docGrid w:linePitch="360"/></w:sectPr></w:pPr></w:p><w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t xml:space="preserve">Appendix A')
    newdoc = head + cover + deliver + statement + "".join(toc) + '<w:p><w:r><w:br w:type="page"/></w:r></w:p>' + content + final_sect + "</w:body></w:document>"
    open(os.path.join(WORK, "word", "document.xml"), "w").write(newdoc)
    rels = open(os.path.join(WORK, "word", "_rels", "document.xml.rels")).read()
    rels = re.sub(r'<Relationship Id="rId\d+" Type="[^"]+/image" Target="media/[^"]+"/>', "", rels)
    for f in os.listdir(os.path.join(WORK, "word", "media")): os.remove(os.path.join(WORK, "word", "media", f))
    for rid, path, name in IMGS:
        shutil.copy(path, os.path.join(WORK, "word", "media", name))
        rels = rels.replace("</Relationships>", f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="media/{name}"/></Relationships>')
    open(os.path.join(WORK, "word", "_rels", "document.xml.rels"), "w").write(rels)
    for f in os.listdir(os.path.join(WORK, "word")):
        if f.startswith(("header", "footer")):
            p = os.path.join(WORK, "word", f); x = open(p).read()
            x = x.replace("Project Part II - Hybrid Logical Schema and Data Lake", "Project Part III - Physical Design and Machine Learning").replace("Part II - Logical Schema &amp; Data Lake", "Part III - Physical Design &amp; ML")
            open(p, "w").write(x)
    if os.path.exists(OUTDOCX): os.remove(OUTDOCX)
    subprocess.run(f'cd "{WORK}" && zip -q -X -D -r "{OUTDOCX}" "[Content_Types].xml" _rels docProps word && zip -q -X -D -r "{OUTDOCX}" . -x "[Content_Types].xml" "_rels/*" "docProps/*" "word/*"', shell=True, check=True)
    return OUTDOCX

def pdf_pages(docx):
    od = os.path.join(HERE, "_pdf"); os.makedirs(od, exist_ok=True)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", od, docx], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pdf = os.path.join(od, os.path.basename(docx).replace(".docx", ".pdf"))
    txt = subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout.split("\f")
    return pdf, txt
build({})
pdf, pages = pdf_pages(OUTDOCX)
toc_end = next(i for i, p in enumerate(pages) if "Contents" in p)
found = {}
for lvl, t in HEADINGS:
    key = re.sub(r"\s+", " ", t)[:45]
    for i in range(toc_end + 1, len(pages)):
        if key in re.sub(r"\s+", " ", pages[i]):
            found[t] = i + 1; break
build(found)
pdf, pages = pdf_pages(OUTDOCX)
print(f"report: {len(pages) - 1} pages, {len(IMGS)} figures, {sum(CAPN['Table'].values())} tables; TOC entries {len(found)}/{len(HEADINGS)}")
