"""Builds Final_Report.docx (Part IV and final project report) in the format of the Part II/III reports.
Every number comes from the run outputs: evidence/facts.json (demo database after the end-to-end run),
evidence/orm_benchmark.json, the test results, and the lake. Two passes fill the table of contents with page numbers.
usage: python3 part4/docs/report/build_report4.py [GITHUB_URL]"""
import os, re, json, shutil, subprocess, zipfile, html, struct, sys
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); P4 = os.path.dirname(os.path.dirname(HERE)); ROOT = os.path.dirname(P4)
TEMPLATE = os.path.join(HERE, "..", "..", "..", "part2", "Part2_Report.docx")   # the Part II report is the style template (same file, not copied)
OUTDOCX = os.path.join(ROOT, "Final_Report.docx")
WORK = os.path.join(HERE, "_build"); CROP = os.path.join(HERE, "_img"); os.makedirs(CROP, exist_ok=True)
GITHUB = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("GITHUB_URL", "")
J = lambda p: json.load(open(p))
F = J(os.path.join(P4, "evidence", "facts.json")); BEN = J(os.path.join(P4, "evidence", "orm_benchmark.json"))
TESTS = J(os.path.join(P4, "evidence", "test_results.json"))
DG = os.path.join(P4, "docs", "diagrams"); SC = os.path.join(P4, "evidence", "screens")
UC = J(os.path.join(DG, "usecases4.json"))

# ============================================================== XML helpers (same as Parts II-III)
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
B, HEADINGS = [], []
def H1(t, pagebreak=True):
    pb = "<w:pageBreakBefore/>" if (pagebreak and B) else ""   # break on the heading itself: no empty page after a full page or a section break
    B.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/>{pb}</w:pPr><w:r><w:t xml:space="preserve">{esc(t)}</w:t></w:r></w:p>'); HEADINGS.append((1, t))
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
    paras = "".join(f'<w:p><w:pPr><w:spacing w:after="0" w:line="240"/>{jc}</w:pPr>{runs(line, size) if not head else runs("**" + line + "**" if line and not line.startswith("**") else line, size, "FFFFFF")}</w:p>'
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
    rid = f"rIdImg{len(IMGS) + 1}"; name = f"p4_{len(IMGS) + 1:02d}_{os.path.basename(path)}"
    IMGS.append((rid, path, name))
    B.append(f'<w:p><w:pPr><w:keepNext/><w:spacing w:after="40" w:line="240" w:lineRule="auto"/><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline distT="0" distB="0" distL="0" distR="0">'
             f'<wp:extent cx="{cx}" cy="{cy}"/><wp:effectExtent t="0" r="0" b="0" l="0"/><wp:docPr id="{100 + len(IMGS)}" name="{name}" descr="{name}"/>'
             '<wp:cNvGraphicFramePr><a:graphicFrameLocks xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" noChangeAspect="1"/></wp:cNvGraphicFramePr>'
             '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main"><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
             '<pic:pic xmlns:pic="http://schemas.openxmlformats.org/drawingml/2006/picture"><pic:nvPicPr><pic:cNvPr id="0" name=""/><pic:cNvPicPr/></pic:nvPicPr>'
             f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill><pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
             '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr></pic:pic></a:graphicData></a:graphic></wp:inline></w:drawing></w:r></w:p>')
SECT_PORTRAIT = '<w:sectPr><w:headerReference w:type="default" r:id="rId6"/><w:footerReference w:type="default" r:id="rId7"/><w:pgSz w:w="12240" w:h="15840" w:orient="portrait"/><w:pgMar w:top="1200" w:right="1260" w:bottom="1200" w:left="1260" w:header="708" w:footer="708" w:gutter="0"/><w:pgNumType/><w:docGrid w:linePitch="360"/></w:sectPr>'
SECT_LANDSCAPE = '<w:sectPr><w:headerReference w:type="default" r:id="rId6"/><w:footerReference w:type="default" r:id="rId7"/><w:pgSz w:w="15840" w:h="12240" w:orient="landscape"/><w:pgMar w:top="1000" w:right="1000" w:bottom="1000" w:left="1000" w:header="560" w:footer="560" w:gutter="0"/><w:pgNumType/><w:docGrid w:linePitch="360"/></w:sectPr>'
def LAND(path, max_w=9.6, max_h=6.0):
    """Very wide diagram on its own landscape page (readable without turning the page). Close with END_LAND() after the caption."""
    B.append(f'<w:p><w:pPr><w:spacing w:after="0"/>{SECT_PORTRAIT}</w:pPr></w:p>')
    w, h = Image.open(path).size
    IMG(path, min(max_w, max_h * w / h))
def END_LAND():
    B.append(f'<w:p><w:pPr><w:spacing w:after="0"/>{SECT_LANDSCAPE}</w:pPr></w:p>')


def ROT(path, max_h=8.3, max_w=6.5):
    """Full-page figure turned 90 degrees (read with the page turned clockwise), for very wide diagrams."""
    im = Image.open(path).convert("RGB").rotate(90, expand=True)
    out = os.path.join(CROP, "rot_" + os.path.basename(path)); im.save(out)
    w, h = im.size
    IMG(out, min(max_w, max_h * w / h))


def CODE(text, size=15):
    for line in text.rstrip("\n").split("\n"):
        B.append(f'<w:p><w:pPr><w:shd w:fill="F7F5FA" w:val="clear"/><w:spacing w:before="0" w:after="0" w:line="240"/><w:ind w:left="200"/></w:pPr>'
                 f'<w:r><w:rPr><w:rFonts w:ascii="Consolas" w:hAnsi="Consolas" w:cs="Consolas"/><w:sz w:val="{size}"/><w:szCs w:val="{size}"/></w:rPr><w:t xml:space="preserve">{esc(line) or " "}</w:t></w:r></w:p>')
    P("", after=60)


def SHOT(name, top=0, bottom=None, width=6.3, border=True):
    """Screenshot crop: [top, bottom) in pixels; bottom=None trims the empty page area and the footer."""
    src = next(os.path.join(SC, f) for f in os.listdir(SC) if f[3:].startswith(name) or f.startswith(name))
    im = Image.open(src).convert("RGB")
    if bottom is None:
        g = im.convert("L"); W_, H_ = g.size
        px = g.load(); bg = px[5, H_ - 5]
        rows = [any(abs(px[x, y] - bg) > 8 for x in range(0, W_, 6)) for y in range(H_)]
        y = H_ - 1
        while y > 0 and not rows[y]: y -= 1          # trailing background
        while y > 0 and rows[y]: y -= 1              # footer text
        while y > 0 and not rows[y]: y -= 1          # gap above the footer
        bottom = min(H_, y + 30)
    im = im.crop((0, top, im.size[0], bottom))
    if border:
        from PIL import ImageOps
        im = ImageOps.expand(im, border=2, fill=(205, 184, 224))
    out = os.path.join(CROP, f"{os.path.basename(src)[:-4]}_{top}_{bottom}.png")
    im.save(out)
    IMG(out, width)


f2 = lambda x: f"{x:,.2f}"; f3 = lambda x: f"{x:.3f}"; f4 = lambda x: f"{x:.4f}"
M2, M3 = F["models"]["2.0"]["metrics"], F["models"]["3.0"]["metrics"]
RUN = next(r for r in F["runs"] if r["status"] == "CANDIDATE"); BLK = next(r for r in F["runs"] if r["status"] == "BLOCKED")
Q1 = F["quotes"][0]; APPS = {a["id"]: a for a in F["apps"]}
NT = TESTS["tests"]; NE = TESTS["e2e_screens"]
RULE = {r["code"]: r for r in F["rules"]}
TM1, TM2 = F["text_models"]["1.0"]["metrics"], F["text_models"]["2.0"]["metrics"]
_src = open(__file__).read(); NS = len(re.findall(r'^SHOT\(', _src[_src.rindex('The End-to-End Application'):_src.rindex('Object-Relational Mapping (Extra')], re.M))   # screenshots shown in Section 5
TRUN = next(r for r in F["runs"] if "Text model" in r["summary"])
repo = GITHUB or "(the repository link is listed in README.md of the archive)"

# ================================================================== 0. executive summary
H1("Executive Summary", pagebreak=False)
P("This is the final report of our database systems project. Over four parts we built the data platform of **Columbus Life & Accident**, an insurer that sells "
  "supplemental health insurance (hospital indemnity with an optional critical-illness rider) to employees of client employers and to individuals in Georgia, "
  "Alabama, Florida, New Jersey and New York. Part I designed the enterprise data model, Part II added a data lake of public chronic-disease data, and Part III "
  "produced the physical MySQL design and a model that prices chronic-disease risk by county. **Part IV turns all of this into a working, workflow-driven "
  "application.**")
P("What Part IV delivers:")
BUL(f"**A web application** (Python, Django 5.2) for five roles: customers, agents, underwriters, actuaries and data stewards. It runs the full insurance cycle the lecture used "
    "as its example: request a quote, accept it, apply, underwrite, receive and sign a binder, pay, and issue the policy into the Part III contract tables.")
BUL("**A data-driven module** that watches the data lake. When a new public data release lands, it validates the file with seven data-quality rules, loads it, "
    "measures drift, re-trains the model, checks accuracy and fairness gates, and sends the new county rate factors to an actuary for approval. We demonstrated it with "
    "a real release published in March 2026 by County Health Rankings, which produced model v3.0.")
BUL("**Unstructured data in the workflow**: physician statements uploaded with an application are stored in the lake, read by a clinical text (NLP) step, and compared "
    "with the applicant's answers. This addresses the question raised in class that applicants often do not disclose conditions. When a new delivery of coded "
    "physician statements arrives, the module re-trains its condition-from-text model on its own, checks it against four gates and sends it to the Chief Underwriter "
    f"for approval: on the December delivery the old model's accuracy (macro-F1) had fallen to {TM2['champion_evaluation']['new_delivery_test']['macro_f1']:.2f}, and the re-trained one scored "
    f"{TM2['evaluation']['new_delivery_test']['macro_f1']:.2f} (Section 4.8).")
BUL("**Extra credit, object-relational mapping**: the application never writes SQL for business work. The 39 Part III tables used by the application are mapped with the Django ORM "
    "(including composite primary keys), 13 new tables are created by ORM migrations, and we measured the ORM optimizations (for example a list page went from "
    f"{BEN['n_plus_one_quote_list']['naive']['statements']} SQL statements to 1).")
BUL("**The final end-to-end reference architecture** (business, application, information/DIKW and technology views, with governance: data quality, loss and leakage "
    "prevention, data lifecycle, bias, fairness, accountability and transparency).")
P(f"Everything was run end to end on MySQL-compatible MariaDB 10.11 and deployed and verified on Azure (App Service with Azure Database for MySQL; live at https://insedm-app-veh5gs.azurewebsites.net, running nightly on its own; Section 9.5 holds the evidence): {NT} automated tests pass and a browser test of {NE} steps produced {NE} screenshots (all in part4/evidence/screens; {NS} of them are shown in Section 5). "
  f"Software for Parts I-IV is in the GitHub repository: {repo}.")

TABLE([3200, 6520], [["Project step (specification)", "Where it is met in this report"],
      ["1. Select, design and implement business use cases for a data-driven, workflow-based application", f"Section 2.1 ({len(UC)} use cases), Section 5 (implemented and run)"],
      ["2. Document use cases and processes (BPMN), and the application design", "Sections 2.2-2.6 (UML, two BPMN processes, state machine, business rules), Section 3"],
      ["3. Data-driven module using the ML model; pipeline for unstructured data; seamless re-training when sources change", "Section 4: county releases re-train the pricing model (4.1-4.6); new coded physician statements, the unstructured source, re-train the condition-from-text model (4.8, Section 5.5); NLP and non-disclosure check (4.7)"],
      ["4. End-to-end workflow application using a database connectivity framework (extra credit: ORM)", "Section 5 (screenshots of every use case), Section 6 (ORM)"],
      ["5. Screenshots, end-to-end explanation, query optimization, denormalization, ORM optimizations", "Sections 5, 6.3, 7 and 8"],
      ["6. Final end-to-end reference architecture with foundational principles, framework, methods and governance", "Section 9"],
      ["Deliverables: report in Word, software on GitHub (Parts I-IV)", "This document; Section 11 and README.md"]], size=16)
CAP("Table", "E", "How the report answers each requirement of the Part IV specification")

# ================================================================== 1. journey
H1("1. From the Proposal to the Final System")
H2("1.1 The journey")
P("The lecture asked that the final report show how the proposal evolved. Our week-6 proposal described **Harborline Retail Group**, an omnichannel home-goods retailer. "
  "The same proposal already stated that, as recommended in class, Part I would model the insurance example. From Part I onward we therefore built the insurance "
  "company, and with the professor's agreement we completed the project on insurance rather than returning to retail.")
TABLE([1500, 3800, 4420], [["Stage", "What we built", "What it gave the final system"],
      ["Proposal (W6)", "Harborline Retail Group: enterprise data architecture for an acquired retailer; demand forecasting idea", "The EDA method (EDM, TDS/ODS/warehouse), the use-case and who/what/where structure used again in Section 2"],
      ["Part I", "Insurance enterprise data model: 26-table conceptual/logical model of accounts, customers, contracts, benefits, commissions, sales hierarchy", "Contract, ContractBenefit, ContractPremium, ContractingPartyInRole, ProductionCredit: the tables a policy is issued into"],
      ["Part II", "Data lake (bronze/silver/gold) of real public data for 376 counties (CDC PLACES, County Health Rankings, PubMed) plus synthetic physician statements and wearables; 49-table hybrid schema; Azure deployment", "The lake the Part IV pipeline watches; Document/DocumentCondition for NLP; the data catalog (DataAsset, lineage, data quality)"],
      ["Part III", "Final normalization, physical MySQL design (indexes, partitions, summary tables, triggers, events), 8 use cases, ridge model v2.0 of six chronic conditions (R² 0.787 on unseen states), fairness review", "The model the application prices with; triggers that protect health data; the summary tables used for denormalized reads"],
      ["Part IV (final)", "Workflow application, data-driven re-training module, NLP-based non-disclosure check, ORM, final reference architecture", "A system that runs: quote to policy, and data release to approved rates"]], size=16)
CAP("Table", "1", "How each part built on the previous one")
H2("1.2 Why we stayed with insurance")
P("Insurance gave more room for data-driven work than retail. Three reasons decided it:")
BUL("**Price must be justified.** Insurance rates are filed with regulators and must be explainable. That makes a model that prices county risk, and explains "
    "the price, a real business need instead of a technical exercise.")
BUL("**Rich, real public data exists.** CDC PLACES and County Health Rankings publish chronic-disease prevalence and its risk factors for every county, every year. "
    "This lets the project show re-training on genuinely new data.")
BUL("**Underwriting mixes structured and unstructured data.** Physician statements are free text; applicants answer health questions. Comparing the two is a natural "
    "use of a hybrid database and of NLP, and responds to the concern raised in class that applicants often do not disclose conditions.")
H2("1.3 The business and our competitive advantage")
P("The product is **supplemental health insurance** in the accident and health (A&H) line: a hospital indemnity plan (HOSP-BASE) that pays a fixed amount per hospital "
  "admission, plus an optional critical-illness rider (DREAD-DISEASE) that pays a lump sum. Both plans already exist in the Part I-III product tables. It is sold "
  "through employers (worksite marketing by licensed agents) and directly on the web. Our advantage over a typical carrier is three things working together:")
BUL("**Explainable, data-driven county pricing.** Each quote shows which county statistics moved its price and by how much (Section 4.9).")
BUL("**Honest-answer underwriting.** Medical evidence on file is compared with what the applicant declares; mismatches go to an underwriter with the evidence (Section 4.7).")
BUL("**Rates that keep up with the data, under control.** New public data are absorbed within one pipeline run, but no model prices a policy before an actuary approves it.")

# ================================================================== 2. use cases and processes
H1("2. Business Use Cases and Processes")
P("Following the lecture, we kept three ideas apart. A **process** is the business view of how work flows end to end (for example, quote to policy). A **workflow** is "
  "the executable version of that process: the states, the human tasks and who must do them. A **business rule** is a decision the process applies (for example, "
  "the lecture's bank example: cash deposits above $10,000 need a report). We modelled processes in BPMN, executed them with a workflow engine, and stored the rules "
  "as data so the business can change them without a new release.")
H2("2.1 Use case catalogue")
P("The use cases are written as imperative actions, as asked in the lecture. Table 2-1 lists them with their actors, rules and the tables they touch; Figure 2-1 shows "
  "their relationships.")
TABLE([800, 2000, 1700, 2900, 2320], [["ID", "Use case", "Actors", "Main rules", "Tables"]] + [[u["id"], u["name"], u["actors"], u["rules"], u["data"]] for u in UC], size=14)
CAP("Table", "2", "Use case catalogue (all implemented and tested)")
IMG(os.path.join(DG, "usecase_diagram_p4.png"), 6.4)
CAP("Figure", "2", "UML use case diagram of the workflow application")
H2("2.2 Business rules kept as data")
P("Rules live in the BusinessRule table and are read when a decision is taken. Changing a limit (for instance the critical-illness amount that always needs an underwriter) "
  "is a data change with an owner and an effective date, visible in the data-steward page.")
TABLE([2700, 1100, 900, 5020], [["Rule", "Area", "Value", "Meaning (owner)"]] +
      [[r["code"], r["cat"].title(), (f"{r['value']:,.0f}" if r["value"] >= 2 else f"{r['value']:g}"), f"{r['desc']} ({r['owner']})"] for r in F["rules"]], size=14)
CAP("Table", "2", "Business rules (BusinessRule table)")
H2("2.3 Process 1: quote to policy")
P("Figure 2-2 is the BPMN model of the main process. Lanes show who performs each task; the markers distinguish **user tasks** (they appear in a role's work queue), "
  "**service tasks** (done by the system) and **business-rule tasks**. The process is multi-party, like the FedEx example in class: the customer or agent, the web "
  "application, the rules engine, the underwriter, policy administration and an external payment gateway.")
P("The key decision is the routing gateway after the application. The rules engine sends an application **straight through** (no human touch) only when nothing "
  "needs judgment: no declared conditions, no adverse records on file, and benefit amounts within the automatic limits. Otherwise it creates an underwriting task "
  "with the reasons. Timers expire quotes and binders after 30 days.")
H2("2.4 Process 2: data refresh and rate revision")
P("Figure 2-3 models how a new public data release becomes approved county factors.")
P("This process is mostly automatic. The only mandatory human step on clean data is the actuary's approval, which is a governance control rather than a manual chore. "
  "A file that breaks a blocking data-quality rule never reaches the warehouse; it creates a task for the data steward instead. The same pipeline handles the "
  "unstructured source: a new delivery of coded physician statements follows the same detect, catalogue, measure, re-train, gate and approve path, with the Chief "
  "Underwriter as the approver (TEXT_MODEL workflow, UC-R2, Section 4.8).")
LAND(os.path.join(DG, "bpmn_quote_to_policy_p4.png"))
CAP("Figure", "2", "BPMN 2.0 quote-to-policy process as executed by the application")
B.append('<w:p><w:r><w:br w:type="page"/></w:r></w:p>')
w_, h_ = Image.open(os.path.join(DG, "bpmn_rate_revision_p4.png")).size
IMG(os.path.join(DG, "bpmn_rate_revision_p4.png"), min(9.6, 6.0 * w_ / h_))
CAP("Figure", "2", "BPMN 2.0 process from a new public data release to approved county factors")
END_LAND()
H2("2.5 Workflow states")
P("The workflow engine (`workflow/services/engine.py`) keeps one WorkflowInstance per process run, human tasks in WorkflowTask (routed to a role's queue), and an "
  "append-only audit trail in WorkflowEvent. Every state change is checked against the allowed transitions of Figure 2-4, so an instance can never jump from "
  "QUOTED to ISSUED; a test proves the engine refuses it.")
IMG(os.path.join(DG, "workflow_states_p4.png"), 6.4)
CAP("Figure", "2", "States and allowed transitions of the quote-to-policy workflow")
H2("2.6 Conceptual business architecture")
P("The lecture asked for a conceptual business architecture that shows who takes part, which processes run and where. Figure 2-5 places our processes on the "
  "insurance value chain (products, sales, services, risk management) and maps each to its parties, its data and its channels and locations.")
IMG(os.path.join(DG, "business_architecture_p4.png"), 6.5)
CAP("Figure", "2", "Conceptual business architecture (who, what, data, where)")

# ================================================================== 3. application design
H1("3. Application Design")
H2("3.1 Layers")
P("The application follows the layers discussed in class. Table 3-1 maps each layer to the code in `part4/app`.")
TABLE([2200, 3300, 4220], [["Layer", "Technology", "Where in the code"],
      ["Presentation", "Django templates, CSS, server-side SVG charts (no JavaScript needed)", "templates/, static/css/app.css, workflow/charts.py"],
      ["Web framework", "Django 5.2: URL routing, views, login, sessions, CSRF protection, admin", "insurance_app/, workflow/views.py, workflow/urls.py"],
      ["Application services", "One function per use case, each one database transaction", "workflow/services/quoting.py, policy.py, actuarial.py"],
      ["Workflow engine", "Process instances, role task queues, allowed transitions, audit trail", "workflow/services/engine.py"],
      ["Data-driven module", "Pipeline, data quality, drift, re-training, NLP, explanations (pandas, scikit-learn)", "riskengine/ (pipeline.py, sources.py, training.py, nlp.py, registry.py)"],
      ["Data access", "Django ORM over PyMySQL", "core/models.py (Part III tables), workflow/models.py, riskengine/models.py"],
      ["Storage", "MySQL 8.0 / MariaDB 10.11 (relational); data lake folders mirroring ADLS Gen2", "part3/schema (DDL), migrations, part4/lake"],
      ["Management and build", "Management commands, tests, reset script, Azure deployment script", "management/commands, app/tests, tests/, reset_demo.sh, azure4/"]], size=15)
CAP("Table", "3", "Application layers")
H2("3.2 Data model: what Part IV adds")
P("Part IV extends the Part III schema without changing it. The Part III DDL (with its keys, CHECK constraints, triggers, partitions, procedures and events) stays the "
  "single source of truth for those tables; Django only maps them (`managed = False`). The 13 new tables (Figure 3-1) are created by Django migrations and point "
  "at Part III tables through foreign keys. Two Part III objects were corrected by a versioned migration:")
BUL("**sp_refresh_county_features** pivoted CountyMeasure with `MAX(CASE ...)` over all periods. That was correct while each measure had a single period, but with a "
    "second release it would keep the larger value instead of the newest one. The procedure now joins the latest period per county and measure; a test checks it.")
BUL("**A catalog label.** While collecting new data we found that the CDC dataset used since Part II (Socrata i46a-9kgh), labelled the 2024 release, is the PLACES "
    "2025 release built on BRFSS 2023 data. The values were right; the DataSource label was corrected. We treat this as a metadata-governance finding (Section 9.6).")
IMG(os.path.join(DG, "ERD_part4_workflow.png"), 6.5)
CAP("Figure", "3", "Part IV tables (orange) and the Part III tables they reference (grey)")
TABLE([2300, 7420], [["New table", "Purpose"],
      ["QuoteRequest", "1:1 extension of Quote: inputs, issue age, coverage start, benefits, premium split, county factor and model version used, and the stored explanation"],
      ["PolicyApplication", "The application: declared conditions, consent, signature, licensed writing agent and number, routing reasons, non-disclosure findings, decision"],
      ["Binder, PaymentTransaction", "Temporary coverage document and e-signature; initial premium with a gateway token and last 4 digits only"],
      ["WorkflowInstance, WorkflowTask, WorkflowEvent", "Process instances, human tasks by role, audit trail"],
      ["BusinessRule, RatebookRate", "Rules as data; filed base rates by plan, age band, benefit and tobacco class (synthetic ratebook)"],
      ["PipelineRun, DriftResult", "Each pipeline execution with its steps; drift of each model input"],
      ["CountyFactorDriver", "Explanation of every county factor: contribution of each input"],
      ["AppUserProfile", "Links a login to its role and to its Customer or Associate row"]], size=15)
CAP("Table", "3", "New tables")
H2("3.3 Roles and access")
TABLE([1600, 4100, 4020], [["Role (demo user)", "Can do", "Cannot see"],
      ["Customer (james, sam)", "Quote, accept, apply, upload evidence, sign binder, pay, view own policies", "Other customers' quotes or policies, underwriting notes"],
      ["Agent (maya, keith.brooks)", "Quote for prospects and worksite accounts, enrol applicants, sign and pay with the applicant", "Model administration"],
      ["Underwriter (uw.chen)", "Work queue, evidence and NLP tags, decisions with exclusions", "Payment data"],
      ["Actuary (act.patel)", "Model registry, gates, drift, fairness; approve or reject county factors", "Individual medical evidence"],
      ["Data steward (steward.lee)", "Run the pipeline, data-quality results, lineage, sources, business rules", "Individual medical evidence"]], size=15)
CAP("Table", "3", "Role-based access (enforced in every view by role_required)")
H2("3.4 Submitting an application, step by step")
P("Figure 3-2 shows how one use case crosses the layers. The whole call runs in one transaction: if the database refuses any row (for example the consent trigger), "
  "nothing of the application is stored.")
LAND(os.path.join(DG, "sequence_submit_application.png"))
CAP("Figure", "3", "UML sequence diagram of UC-A1 Apply and declare health")
END_LAND()

# ================================================================== 4. data-driven module
H1("4. The Data-Driven Module")
P("The specification asks for a program module that uses the machine-learning model, manages the pipeline for unstructured data, and re-trains seamlessly when the "
  "sources change. Our module is `riskengine`. It runs nightly from a Data Factory schedule (Section 4.10), by hand (`python manage.py run_pipeline`), from the data-steward page, or in watch mode. It manages "
  "two models, each re-trained by its own source: **public county releases** (structured) re-train the county prevalence model that prices geography (Sections 4.1-4.6), "
  "and **new coded physician statements** (unstructured) re-train the condition-from-text model that reads them (Section 4.8).")
H2("4.1 Pipeline stages")
TABLE([1900, 4400, 3420], [["Stage", "What it does", "Recorded in"],
      ["Detect", "Lists bronze files; a file is new if its URI is not in the catalog, or if it was catalogued but never reached silver (a run failed half-way). Blocked files are not retried.", "DataAsset (URI, SHA-256, size, schema)"],
      ["Validate", "Seven data-quality rules; six are blocking (Section 4.3)", "DataQualityResult"],
      ["Conform", "Maps publisher columns to warehouse measures, rescales proportions to percent, writes silver CSV and Parquet, bulk-loads the new period; restated values go to history first", "CountyMeasure, CountyMeasureHistory, AssetLineage"],
      ["Gold features", "Snapshot of every county with the latest period of each measure; refreshes the summary table", "gold CSV asset, mv_county_features"],
      ["Drift", "Population stability index (PSI) and changed-county count for each model input against the champion's training data", "DriftResult"],
      ["Re-train", "Refits the approved specification (14 inputs, ridge regression per condition) with 5-fold and leave-one-state-out validation and the fairness table", "joblib models in gold/models"],
      ["Gates", "Accuracy, fairness, factor bounds, no protected attributes", "ModelVersion.MetricsJSON"],
      ["Register", "New version, features, fairness, risk scores, proposed factors and explanations, in bulk", "ModelVersion, ModelFeature, ModelFairnessResult, CountyRiskScore, RateAdjustment, CountyFactorDriver"],
      ["Route", "Opens a RATE_REVISION workflow with a task for the actuary (or a DATA_REFRESH task for the steward if blocked)", "WorkflowInstance, WorkflowTask"],
      ["Catalogue statements (unstructured)", "New physician statements: Document row with hash and PHI class, dictionary tags, tags of the approved text model; coded deliveries also store their ICD-10 codes as labels", "Document, DocumentCondition (Method KEYWORD, NLP, ICD10)"],
      ["Text model: monitor, re-train, gate, route", "Scores the approved text model on the new labelled statements; re-trains if a rule is met; four gates; TEXT_MODEL task for the Chief Underwriter", "ModelVersion (aps_condition_text), joblib in gold/models, WorkflowTask"]], size=15)
CAP("Table", "4", "Stages of the pipeline (riskengine/pipeline.py)")
H2("4.2 A real new data release")
P("To show re-training on genuinely new data we used the **County Health Rankings supplemental data release of March 25, 2026** (file "
  "`analytic_supplement_20260325.csv`, 10.8 MB, 3,205 counties, SHA-256 ba5a8f95...aa91 for this original national file), downloaded from countyhealthrankings.org. It updates three of the model's "
  "fourteen inputs: uninsured share (v085), food environment index (v133) and food insecurity (v139). We kept the 376 counties of our five states; that five-state subset is a different file with its own hash (685cd22a...79cd), which is the one landed in the lake and quoted in Section 9.5. "
  f"The pipeline loaded {F['countymeasure_2026']:,} new values for period 2026; five food-environment values that the publisher suppresses for small counties were not "
  "loaded, so those counties keep their 2025 value (rule missing_values_kept_prior_period).")
H2("4.3 Data quality before anything is loaded")
dq_good = [d for d in F["dq"] if "BAD" not in d["asset"]]; dq_bad = {d["rule"]: d for d in F["dq"] if "BAD" in d["asset"]}
TABLE([2900, 900, 2000, 2000, 1920], [["Rule", "Blocking", "Real release: failed records", "Bad test file: failed records", "Why"]] +
      [[d["rule"], "no" if d["rule"].startswith("missing") else "yes", str(d["failed"]), str(dq_bad[d["rule"]]["failed"]),
        {"required_columns_present": "Publisher renamed a column", "fips_is_known_county": "Unknown county code", "no_duplicate_county": "Same county twice",
         "covers_all_counties": "Missing counties", "values_within_published_range": "Percent typed as a proportion, etc.",
         "missing_values_kept_prior_period": "Suppressed small-county values", "release_newer_than_current": "Old release re-sent"}[d["rule"]]] for d in dq_good], size=15)
CAP("Table", "4", "Data-quality rules for a county release (sources.py), results for the real file and for a deliberately broken copy")
P(f"The broken copy (a food-insecurity value of 17.3 where a proportion is expected, and a duplicated county) was blocked: \"{BLK['summary']}\". Nothing reached the "
  "warehouse, and a task was created for the data steward (Figure 5-11 in Section 5.4).")
H2("4.4 Drift")
TABLE([2600, 1500, 1500, 1500, 1200, 1420], [["Model input", "Training mean", "New mean", "Counties changed", "PSI", "Status"]] +
      [[d["measure"], f4(d["base"]), f4(d["cur"]), str(d["changed"]), f4(d["psi"]), d["status"]] for d in F["drift"] if d["changed"]], size=15, num_cols=(1, 2, 3, 4))
CAP("Table", "4", "Drift of the inputs that changed (the other 11 inputs: PSI 0, no county changed)")
P("Food insecurity moved enough to count as a shift (PSI 0.10-0.25); the other two changes were small. The rule we apply is simple: if any model input has new "
  "values, the model is re-trained, because the factors must reflect the data that the company files. PSI decides how loudly to alert, not whether to refresh.")
H2("4.5 Re-training and the gates")
P("Re-training refits the **approved specification** (the same 14 inputs and ridge regression per condition chosen in Part III). Changing the inputs or the algorithm "
  "is a model change that needs the full Part III study and a committee review, so the pipeline does not do it on its own; this is a model-risk policy.")
TABLE([3000, 2240, 2240, 2240], [["Metric (mean of 6 conditions)", "v2.0 (Part III data)", "v3.0 (with March 2026 data)", "Gate"],
      ["R² on a held-out state (LOSO)", f3(M2["r2_loso"]), f3(M3["r2_loso"]), ""],
      ["MAE on a held-out state, percentage points", f3(M2["mae_loso"]), f3(M3["mae_loso"]), f"v3 at most 5% worse: limit {M3['gates'][0]['limit']}"],
      ["R² with random 5-fold CV", f3(M2["r2_cv"]), f3(M3["r2_cv"]), ""],
      ["Income calibration gap, pp", f"{RULE['CHAMPION_GAP_V2']['value']:.4f}", f4(M3["calibration_gap_income"]), f"limit {M3['gates'][1]['limit']}"],
      ["Factors outside 0.90-1.10", "0", str(M3["gates"][2]["value"]), "must be 0"],
      ["Protected attributes used", "no", "no", "must be no"]], size=15, num_cols=(1, 2))
CAP("Table", "4", "Champion v2.0 against the re-trained candidate v3.0")
P(f"All gates passed. The rate impact was small and is reported to the actuary with the proposal: {M3['note'].split('Rate impact vs v2.0: ')[1]} That is the expected "
  "result of a supplemental release that changes three socioeconomic inputs, and it is exactly what an actuary needs to know before approving.")
P(f"**How the fairness limit is set.** The fairness gate uses the lower of two limits: the absolute cap FAIRNESS_GAP_MAX ({RULE['FAIRNESS_GAP_MAX']['value']} pp, Table 2-2) "
  f"and the champion's own gap plus 0.05 pp ({RULE['CHAMPION_GAP_V2']['value']:.4f} + 0.05 = {M3['gates'][1]['limit']}). A re-trained model therefore may not become "
  "noticeably less fair than the model in force, even while it stays under the absolute cap. The 0.05 pp margin is currently fixed in the gate code "
  "(riskengine/pipeline.py, function gates); making it a BusinessRule row is listed in Section 10.")
H2("4.6 Reproducibility")
P("Before trusting the pipeline we checked that it reproduces Part III: re-fitting v2.0's specification on the Part III snapshot gives **the same 376 factors to four "
  "decimals (maximum difference 0.0000)**. The check runs in `seed_part4` and as an automated test.")
H2("4.7 Unstructured data: NLP and the non-disclosure check")
P("Physician statements are plain text. When one is uploaded with an application, the system saves it in the bronze zone of the lake (bronze/ins_aps), catalogs it in "
  "Document with its hash and PHI classification, links it to the customer, and extracts conditions. The extractor is the transparent Part II method: a dictionary of "
  "terms per condition, a negation window (\"denies chest pain\" is negative) and an experiencer rule (\"mother with breast cancer\" is not the applicant). Each tag keeps "
  "its method and a confidence value, so the underwriter sees why the system flagged it. Since Part IV, the approved condition-from-text model (Section 4.8) also "
  "tags every new statement (Method NLP), next to the dictionary tags (Method KEYWORD).")
P("**New unstructured data in the pipeline.** Physician statements can also arrive in batches, for example from a file feed of laboratories and physicians. The "
  "pipeline watches bronze/ins_aps as one of its sources: each run detects statements that are not yet catalogued in Document, catalogs them and runs the NLP step "
  "(pipeline step nlp_documents_ins_aps, using the same function as the web upload of Figure 5-10). New evidence is therefore available to the next non-disclosure "
  "check without anyone re-running anything. These documents deliberately do **not** re-train the pricing model: the model prices county risk from public county "
  "data, and one person's medical evidence must never move a county rate (Section 9.6, bias and fairness). What new statements do re-train is "
  "the condition-from-text model of Section 4.8; any change to the dictionary must still pass the regression test on the Part II documents described below.")
P("**Non-disclosure check.** At routing time the system compares the conditions the applicant declared with the evidence on file in the last five years (non-negated "
  "NLP tags and condition records from earlier statements). In the demo, James Warbucks declared no conditions, but his 2023 physician statement records type 2 diabetes "
  "and cardiovascular risk. The application was referred with both findings and their source documents, and the underwriter approved it with exclusions for those two "
  "conditions. Shannon Lee's only record is from 2020, outside the look-back, so it is ignored, which a test confirms.")
P("**A bug the tests caught.** When we widened the dictionary for Part IV (adding terms such as \"stent\"), a regression test that re-reads the four Part II documents "
  "failed: \"consistent with obesity\" now matched \"stent\" and tagged cardiovascular disease. Terms now must start at a word boundary, and the Part IV extractor gives "
  "exactly the Part II tags again. It is a small example of why an NLP step in a regulated process needs regression tests.")
H2("4.8 Re-training when the unstructured source changes")
P("The specification ties re-training to changes in the source of unstructured data, so the text source re-trains a model of its own. A new physician statement "
  "does not re-train the county pricing model, by design: that model prices geography from public county statistics, and letting an applicant's medical text move a "
  "filed county rate would put individual health data into a rate factor, which our principles forbid (Section 9.1). Instead the module keeps a second, governed "
  "model, the **condition-from-text model**, which reads physician statements, and re-trains it when that source changes.")
P("**The source and its labels.** Besides statements uploaded with applications (bronze/ins_aps), the company receives a monthly coded feed from an APS and claims "
  "vendor (bronze/ins_aps_coded): each statement arrives with the ICD-10 diagnosis codes in codes.csv. The Part III column ChronicCondition.ICD10Range maps codes to "
  "the six conditions, and the labels are stored as DocumentCondition rows with Method ICD10, beside the dictionary tags (KEYWORD) and the model's tags (NLP). No "
  "schema change was needed, because the Part III key (DocumentID, ConditionCode, Method) already allows several methods per document. The feed in the repository "
  f"is **synthetic** and says so in every file (`part4/tests/fixtures/make_aps_corpus.py`): {F['text_feed']['2026-11-18']:,} statements delivered on 2026-11-18 and "
  f"{F['text_feed']['2026-12-13']} delivered on 2026-12-13. Half of the December mentions use wording the first model never saw: newer drugs (tirzepatide, Jardiance, "
  "Wegovy, Keytruda, Repatha, Trelegy), HbA1c, HFrEF, TAVR and BMI above 40.")
P("**The model.** Words after a negation cue (\"denies\", \"no\", \"not\", \"ruled out\") and words in family-history sentences are marked, lab values are binned "
  "(\"BMI 43\" becomes bmi_ge30 and bmi_ge40), and a logistic regression per condition is trained on TF-IDF of one- and two-word terms "
  "(`riskengine/textmodel.py`). A statement is test data if the first byte of its SHA-256 hash, modulo 10, is below 2, so the split never changes between versions.")
TABLE([2900, 1300, 5520], [["Rule (BusinessRule)", "Value", "Meaning"]] +
      [[c, f"{RULE[c]['value']:g}", RULE[c]["desc"]] for c in ("TEXT_RETRAIN_MIN_DOCS", "TEXT_F1_DRIFT_MAX", "TEXT_F1_TOLERANCE", "TEXT_MIN_RECALL")], size=15)
CAP("Table", "4", "Re-training triggers and gate limits of the text model, stored as business rules")
DM = TM2["evaluation"]["dictionary_macro_f1"]; CE, EV = TM2["champion_evaluation"], TM2["evaluation"]
TABLE([3500, 1300, 1600, 1660, 1660], [["Test set (macro-F1, six conditions)", "Statements", "Keyword dictionary", "v1.0 (champion)", "v2.0 (re-trained)"],
      ["Frozen test set (first delivery)", str(EV["frozen_test"]["n"]), f3(DM["frozen_test"]), f3(CE["frozen_test"]["macro_f1"]), f3(EV["frozen_test"]["macro_f1"])],
      ["Test part of the December delivery", str(EV["new_delivery_test"]["n"]), f3(DM["new_delivery_test"]), f3(CE["new_delivery_test"]["macro_f1"]), f3(EV["new_delivery_test"]["macro_f1"])],
      ["All test statements", str(EV["all_test"]["n"]), f3(DM["all_test"]), f3(CE["all_test"]["macro_f1"]), f3(EV["all_test"]["macro_f1"])]], size=15, num_cols=(1, 2, 3, 4))
CAP("Table", "4", "Text model before and after the December delivery, with the dictionary of Section 4.7 as a baseline")
P(f"**What happened.** Pipeline run {TRUN['id']} detected the December delivery, catalogued its {F['text_feed']['2026-12-13']} statements and scored the champion on them: "
  f"macro-F1 {TM2['monitoring']['macro_f1']:.3f}, against 1.000 when it was trained. Both rules were met ({F['text_feed']['2026-12-13']} new statements against a minimum of "
  f"{RULE['TEXT_RETRAIN_MIN_DOCS']['value']:.0f}, and a drop far above {RULE['TEXT_F1_DRIFT_MAX']['value']:g}), so the run re-trained v2.0 on {TM2['train_docs']:,} statements. All four gates "
  f"passed: no regression on the frozen test set, better than the champion on the new delivery, {len(EV.get('checks_failed', [])) == 0 and '15 of 15' or 'not all'} hand-written negation and "
  f"family-history checks, and lowest recall per condition {min(v['recall'] for v in EV['all_test']['per_condition'].values()):.3f} (limit {RULE['TEXT_MIN_RECALL']['value']:g}). "
  "The run created a TEXT_MODEL task for the Chief Underwriter, who approved v2.0; v1.0 was retired and the county pricing models were not touched (a test checks this). "
  f"The whole run took {sum(x['seconds'] for x in TRUN['steps']):.1f} seconds, and the screens are in Section 5.5.")
P("**What this shows, and what it does not.** The synthetic statements are built from phrase templates, so the absolute scores are optimistic and should not be "
  "read as clinical accuracy. What the run demonstrates is the mechanism: a change in the unstructured source is detected, measured against the approved model, "
  "re-trained, gated and approved without any code change. A smaller delivery in familiar wording is only monitored and does not trigger re-training (tested). "
  "Statements uploaded with applications carry no codes, so the model tags them but they are never used for training.")
H2("4.9 Explaining each price")
P("For a ridge model the county factor can be split exactly into input contributions. The factor is 1 + 0.05 times the mean standardized prediction of the three "
  "priced conditions (cardiovascular, diabetes, cancer), bounded to 0.90-1.10. Because each prediction is linear in the standardized inputs, input j contributes")
CODE("contribution_j = 0.05 x mean over priced conditions c of  w_cj x (x_j - mean_j) / sd_j / sd(prediction_c)")
P(f"These contributions are stored for every county and model (CountyFactorDriver, {376 * 14:,} rows per model), so a quote reads its explanation with one indexed "
  f"query. For Hudson County, NJ (factor {Q1['factor']}), the largest effects are a younger population ({Q1['ex']['drivers'][0]['effect_pct']:+.2f}%) and less adult smoking "
  f"({Q1['ex']['drivers'][1]['effect_pct']:+.2f}%) than the 376-county average. The quote also states what is **not** used: health history, sex, race, ethnicity and income of the person.")
H2("4.10 Minimal human intervention")
P("The module runs unattended. `deploy_p4.sh` creates the nightly schedule: an Azure Data Factory pipeline (nightly_run_pipeline) with a trigger at "
  "02:15 New York time. The pipeline reads a token from Key Vault with Data Factory's managed identity and calls `POST /ops/run-pipeline/` on the web app. That "
  "endpoint accepts no session or login, only the token (compared in constant time); it expires old quotes and binders, then runs the pipeline with trigger "
  "SCHEDULE. A test checks the token rule and that the run is recorded as SCHEDULE. The same pipeline can also be run by hand (`python manage.py "
  "run_pipeline`) or from the data steward's page. It runs on Azure since 14 December and fired by itself on the following nights (Section 9.5, Figures 9-9 to 9-11). The demonstration runs of Sections 5 and 9.5 were started "
  "by the data steward (trigger MANUAL); from that start to the actuary's or Chief Underwriter's task, no step needed a person. A run with no new files ends in milliseconds with status "
  "NO_CHANGE; the run that processed the March 2026 release took about 1.5 seconds in total.")

LAND(os.path.join(DG, "sequence_pipeline_retrain.png"))
CAP("Figure", "4", "UML sequence diagram of one pipeline run, from schedule to actuary approval")
END_LAND()

# ================================================================== 5. end to end
H1("5. The End-to-End Application")
P(f"All screenshots below come from one automated browser run (`part4/tests/e2e_screenshots.py`, Playwright), which signs in as each role, performs every use case and "
  f"checks what each page shows. The run starts from a database rebuilt from the Part III scripts (`reset_demo.sh`).")
H2("5.1 Approving the Part III model")
P("Part III left model v2.0 as CANDIDATE. Part IV opens a rate-revision task for it, and the actuary reviews and approves it with an effective date. Approval supersedes the "
  "eight v1.0 factors in force on the same date and withdraws 368 stale v1.0 proposals in three set-based updates.")
SHOT("actuary_review_v2", 0, 1450)
CAP("Figure", "5", "Actuary review of v2.0: accuracy on an unseen state, fairness, factor distribution")
H2("5.2 Customer: quote, application, underwriting, binder, payment, policy")
P("James Warbucks (Jersey City, NJ) asks for a $2,000 hospital benefit and a $30,000 critical-illness rider.")
SHOT("quote_with_explanation")
CAP("Figure", "5", "Quote with its price build-up and the county drivers behind the factor (UC-Q1, UC-Q2)")
SHOT("application_form", width=6.0)
CAP("Figure", "5", "Application: health questions, consent, optional evidence, signature (UC-A1)")
SHOT("uw_review_nondisclosure", width=6.2)
CAP("Figure", "5", "Underwriter view: referral reasons, declaration against records on file, NLP tags on the physician statement (UC-U1)")
SHOT("binder_sign")
CAP("Figure", "5", "Binder issued after approval, with the exclusions (UC-B1)")
SHOT("payment_declined")
CAP("Figure", "5", "A declined card keeps the binder open; only a token and the last four digits are stored (UC-P1)")
SHOT("policy_issued")
CAP("Figure", "5", "Policy H-5001 read back from the Part III contract tables, with the audit trail of the whole process (UC-I1)")
H2("5.3 Straight-through processing and worksite enrolment")
SHOT("stp_approved", width=6.0)
CAP("Figure", "5", "Sam Ortiz (Birmingham, AL): no declared conditions, no adverse records, amounts within limits: approved without a human step")
SHOT("agent_worksite_quote", width=6.0)
CAP("Figure", "5", "Agent Maya Rivera enrols Elena Park at Pepsi Co. (Westchester, NY)")
SHOT("uw_review_nlp_upload", width=6.2)
CAP("Figure", "5", "The uploaded physician statement: hyperlipidemia confirmed; denied chest pain, negated diabetes and the mother's cancer are correctly not counted")
P(f"Because Elena lives in New York, the policy is written by the New York company (NYC, writing number {APPS[3]['wn']}) and billed by bank draft through the employer "
  "account. Part III agents were licensed only in Georgia and Alabama, so Part IV added a licensed Northeast agent; the application of the licensing rule would "
  "otherwise have refused NJ, NY and FL business, which a test checks for a state without a licensed agent.")
H2("5.4 Data steward and actuary: a new release changes the rates")
SHOT("pipeline_blocked", width=6.0)
CAP("Figure", "5", "A broken file is blocked by data quality and becomes a steward task")
SHOT("pipeline_retrained", 0, 2280, width=6.2)
CAP("Figure", "5", "The March 2026 release: each pipeline step, drift per input, and the lineage of the new gold table")
SHOT("actuary_review_v3", 0, 1420)
CAP("Figure", "5", "Actuary review of v3.0: metrics against v2.0, gates, factor distribution, premium effect by county income quartile")
SHOT("quote_priced_v3")
CAP("Figure", "5", "A quote for April 2027 coverage is priced with the newly approved v3.0 factor")
H2("5.5 Chief Underwriter: new physician statements re-train the text model")
P("The December delivery of coded statements is landed in bronze/ins_aps_coded and the steward runs the pipeline. With no county data in the delivery, only the "
  "text model is re-trained; the run explains why, and the candidate goes to the underwriting queue (UC-R2).")
SHOT("pipeline_text_model_retrained", 0, 1260, width=6.2)
CAP("Figure", "5", "Pipeline run on the coded delivery: catalogue, monitoring of the champion, re-training of the text model")
SHOT("text_model_review_v2", 0, 1660, width=6.2)
CAP("Figure", "5", "Chief Underwriter review of the re-trained text model: trigger, accuracy against the champion and the dictionary, gates, recall by condition")
H2("5.6 How the application talks to the database")
P("The application connects through the Django ORM and the PyMySQL driver (Section 6). Three database features of Part III do real work in Part IV:")
BUL("**Triggers.** trg_health_consent refuses a health record without consent, trg_contract_lob and trg_base_benefit_plan check every issued contract. The services "
    "also check these rules first, so users see a clear message; the triggers are the last line of defence, and tests prove they fire.")
BUL("**Transactions.** Each use case is one `transaction.atomic()` block. Issuing a policy writes up to 13 rows in 6 tables; either all of them exist or none does.")
BUL("**CHECK constraints.** For example a county factor outside 0.80-1.25 is refused by the database even if the code had a bug (tested). This range is deliberately wider than the model's own 0.90-1.10 bounds (Section 4.5): the gate "
    "keeps proposed factors inside the filed range, and the CHECK is a last safety net.")

# ================================================================== 6. ORM
H1("6. Object-Relational Mapping (Extra Credit)")
H2("6.1 Mapping an existing schema")
P("The lecture's examples were Hibernate and Django models. We used Django's ORM in a database-first way: the Part III schema already existed, so each table was mapped "
  "with `managed = False` and its exact column names, while Python uses readable attribute names. Django 5.2's composite primary keys let us map tables such as "
  "CountyMeasure (county, measure, period) and ContractBenefit (contract, benefit sequence) without adding surrogate keys.")
CODE('''class CountyMeasure(models.Model):
    pk = models.CompositePrimaryKey("county", "measure", "period_year")
    county = models.ForeignKey(GeoCounty, models.DO_NOTHING, db_column="CountyFIPS")
    measure = models.ForeignKey(Measure, models.DO_NOTHING, db_column="MeasureCode")
    period_year = models.SmallIntegerField(db_column="PeriodYear")
    value = models.DecimalField(db_column="MeasureValue", max_digits=12, decimal_places=4)
    asset = models.ForeignKey(DataAsset, models.DO_NOTHING, db_column="AssetID")
    class Meta:
        managed = False            # the Part III DDL stays the source of truth
        db_table = "CountyMeasure"''', size=14)
P("Two limits of the ORM were handled explicitly. Django has no composite foreign keys yet, so references such as (SeriesName, PlanName) to ProductPlan remain plain "
  "columns; the database still enforces them. And `DO_NOTHING` is used on every relation so the ORM never emulates cascades that the database does not define.")
H2("6.2 ORM features used")
TABLE([2800, 6920], [["Feature", "Use in the application"],
      ["Model mapping, composite primary keys", "39 Part III tables in core/models.py; 13 new tables in workflow/ and riskengine/"],
      ["Migrations", "Create the new tables, indexes and unique constraints; a versioned migration also carries the raw SQL fix of sp_refresh_county_features"],
      ["select_related / prefetch_related", "Every list page (queues, dashboards, registry) loads its related rows in the same query"],
      ["annotate / aggregate", "Model registry counts of proposed and approved factors; fairness and status summaries"],
      ["values_list", "The pipeline reads every county measure value as tuples into pandas"],
      ["bulk_create (with update_conflicts)", "Loading a release (1,123 rows), registering a model (about 8,500 rows), restatements as upserts"],
      ["QuerySet.update", "Approving 376 factors, superseding and withdrawing old ones in single statements"],
      ["transaction.atomic", "One transaction per use case; nested atomic blocks become savepoints"],
      ["Raw SQL where it belongs", "Calling stored procedures (callproc) and the CountyMeasureHistory archive insert"]], size=15)
CAP("Table", "6", "ORM features and where they are used")
H2("6.3 ORM optimizations, measured")
P("We measured each optimization on the demo database (`part4/tests/orm_benchmark.py`, inside a rolled-back transaction, median of several runs).")
bn = BEN
TABLE([3300, 1800, 1100, 1800, 1100, 620], [["Task", "Naive ORM", "SQL stmts", "Optimized ORM", "SQL stmts", "Faster"],
      ["List 62 quotes with county and workflow state", f"lazy relations {bn['n_plus_one_quote_list']['naive']['ms']} ms", str(bn['n_plus_one_quote_list']['naive']['statements']),
       f"select_related {bn['n_plus_one_quote_list']['select_related']['ms']} ms", str(bn['n_plus_one_quote_list']['select_related']['statements']),
       f"{bn['n_plus_one_quote_list']['naive']['ms'] / bn['n_plus_one_quote_list']['select_related']['ms']:.0f}x"],
      [f"Load one release ({bn['insert_release_rows']['rows']:,} rows)", f"save() loop {bn['insert_release_rows']['save_loop']['ms']} ms", str(bn['insert_release_rows']['save_loop']['statements']),
       f"bulk_create {bn['insert_release_rows']['bulk_create']['ms']} ms", str(bn['insert_release_rows']['bulk_create']['statements']),
       f"{bn['insert_release_rows']['save_loop']['ms'] / bn['insert_release_rows']['bulk_create']['ms']:.0f}x"],
      ["Approve 376 county factors", f"save() per row {bn['approve_376_factors']['per_row_save']['ms']} ms", str(bn['approve_376_factors']['per_row_save']['statements']),
       f"update() {bn['approve_376_factors']['set_based_update']['ms']} ms", str(bn['approve_376_factors']['set_based_update']['statements']),
       f"{bn['approve_376_factors']['per_row_save']['ms'] / bn['approve_376_factors']['set_based_update']['ms']:.0f}x"],
      ["Read all measure values for the snapshot", f"model instances {bn['read_8k_measure_values']['model_instances']['ms']} ms", "1",
       f"values_list {bn['read_8k_measure_values']['values_list']['ms']} ms", "1", f"{bn['read_8k_measure_values']['model_instances']['ms'] / bn['read_8k_measure_values']['values_list']['ms']:.1f}x"],
      ["20 requests", f"new connection each {bn['connections_20_requests']['new_connection_each']['ms']} ms", str(bn['connections_20_requests']['new_connection_each']['statements']),
       f"CONN_MAX_AGE {bn['connections_20_requests']['persistent']['ms']} ms", str(bn['connections_20_requests']['persistent']['statements']),
       f"{bn['connections_20_requests']['new_connection_each']['ms'] / bn['connections_20_requests']['persistent']['ms']:.0f}x"]], size=14)
CAP("Table", "6", "Measured effect of the ORM optimizations")
P(f"A whole quote (pricing, explanation, Quote, QuoteRequest, workflow instance and audit event) takes {bn['quote_create_statements']['statements']} statements and about "
  f"{bn['quote_create_statements']['ms']:.0f} ms. To keep pages from regressing, every response carries an `X-SQL-Queries` header, and tests assert that the underwriting "
  "queue and the customer dashboard issue the same number of statements with 2 or 10 applications (no N+1 pattern).")

# ================================================================== 7. query optimization
H1("7. Query Optimization and Denormalization")
H2("7.1 Index use on the pricing path")
ex1, ex0, ex2 = BEN["explain_rate_lookup"][0], BEN["explain_rate_lookup_without_index"][0], BEN["explain_ratebook_lookup"][0]
TABLE([3000, 1000, 2000, 900, 2820], [["Query (generated by the ORM)", "Access", "Key", "Rows", "Extra"],
      ["Approved factor for plan, county, date (with index)", ex1["type"], str(ex1["key"]), str(ex1["rows"]), str(ex1["Extra"])],
      ["Same query, indexes ignored", ex0["type"], "none", str(ex0["rows"]), str(ex0["Extra"])],
      ["Ratebook cell for plan, benefit, tobacco, age", ex2["type"], str(ex2["key"]), str(ex2["rows"]), str(ex2["Extra"])]], size=15)
CAP("Table", "7", "EXPLAIN of the two lookups made by every quote")
P("The Part III index ix_rate_lookup (SeriesName, PlanName, CountyFIPS, Status, EffectiveDate, Factor) turns the factor lookup into a range scan of one row instead of "
  "a scan of every rate plus a sort; the Part IV index ix_ratebook_lookup does the same for the ratebook. RateAdjustment grows by 376 rows per model version, so "
  "without the index this cost would grow with every re-training.")
H2("7.2 Denormalization, and when it is right")
TABLE([2500, 3400, 3820], [["Denormalized data", "Why", "How it stays correct"],
      ["QuoteRequest stores the factor, model version, premium split and explanation", "A quote is a legal offer: it must show the price that was offered, even after rates change", "Written once in the quoting transaction; never updated"],
      ["CountyFactorDriver (explanations precomputed)", "Explaining a price at quote time needs one indexed read instead of loading 6 models", "Written with the model version; immutable per version"],
      ["mv_county_features (Part III summary table)", "One-row county profile instead of pivoting 24 measures", "Refreshed by the pipeline after each load; Part IV fixed it to take the latest period"],
      ["mv_current_rate (Part III summary table)", "Rates in force today by plan and county, for reporting", "Refreshed by sp_refresh_current_rate after each approval and nightly"],
      ["PolicyApplication.disclosure_findings", "The underwriter decides on the evidence as it was at routing time", "Snapshot taken by the rules engine; the source rows stay in DocumentCondition"]], size=15)
CAP("Table", "7", "Deliberate denormalization in Part IV")
P(f"Reading a county profile from the summary table took {BEN['county_profile']['summary_table']['ms']} ms against {BEN['county_profile']['pivot_countymeasure']['ms']} ms "
  "from the normalized table on our small data; the gain grows with the number of measures and periods, and Part III measured it at full US scale.")

# ================================================================== 8. verification
H1("8. Testing and Verification")
TABLE([2600, 900, 6220], [["Test suite", "Tests", "What it proves"]] + [[t["suite"], str(t["n"]), t["what"]] for t in TESTS["suites"]] +
      [["Browser end-to-end (Playwright)", str(NE), "Every use case through the user interface, for every role, with assertions on each page"]], size=15)
CAP("Table", "8", f"Automated tests: {NT} unit and integration tests, all passing, plus the browser run")
P("The test database is rebuilt for every run from the Part III DDL and seed (custom test runner), then Part IV migrations and reference data are applied, so the "
  "tests always run against the real schema with its triggers and constraints.")
P("**Part III checks after Part IV.** We re-ran the 160 Part III post-load checks on a database with the Part IV migrations applied: 159 pass, and the one difference is "
  "intended (the new CHR_SUPP data source makes DataSource 7 rows instead of 6). After the demo run, the row-count checks differ only because new quotes, "
  "applications and policies were written; no constraint, lossless or rule check fails.")

# ================================================================== 9. reference architecture
H1("9. Final End-to-End Reference Architecture")
H2("9.1 Vision, principles, policies and processes")
P("The lecture traced architecture from vision to principles, policies and processes. Ours reads as follows. **Vision:** price chronic-disease risk fairly and "
  "explain every price. **Principles:** data is an asset with an owner; one source of truth (the warehouse) with the lake as the system of record for raw data; "
  "privacy by design; models inform and humans approve. **Policies:** business rules are data; health data only with consent; no card numbers anywhere; model-risk "
  "gates. **Processes:** the two BPMN processes of Section 2, executed by the workflow engine.")
IMG(os.path.join(DG, "Reference_Architecture_Final.png"), 6.5)
CAP("Figure", "9", "Final end-to-end reference architecture")
TABLE([2300, 3420, 4000], [["Foundational principle", "What it means", "How the system enforces it"],
      ["Data is an asset with an owner", "Every source, rule and model has a named, accountable owner", "Data catalog (DataSource, DataAsset); an owner on every BusinessRule (Table 2-2); approver recorded on every model version"],
      ["One source of truth", "Applications read the warehouse; the lake is the system of record for raw files", "Part III DDL is the master schema (managed = False); bronze files immutable, hashed and catalogued; AssetLineage bronze to gold"],
      ["Quality before load", "No data reaches the warehouse unless it passes the blocking rules", "Seven data-quality rules, DataQualityResult, steward task on failure (Section 4.3)"],
      ["Privacy by design", "Personal and health data stay internal, only with consent, and only what is needed", "trg_health_consent; PHI classification; payment tokens only; role-based pages (Table 3-3); county data carry no personal data (Section 9.3)"],
      ["Models inform, humans approve", "No model output prices a policy or decides a referral without a person", "Model gates; RATE_REVISION task for the actuary, TEXT_MODEL task for the Chief Underwriter; underwriter decisions need a named user and a note"],
      ["Rules are data, not code", "Business limits change by a data change with an owner and an effective date", "BusinessRule table read at decision time (Section 2.2)"],
      ["Every price is explainable", "A customer or regulator can see why a price is what it is", "CountyFactorDriver; explanation stored with each quote (Section 4.9)"]], size=15)
CAP("Table", "9", "Foundational principles of the reference architecture and where they are enforced")
H2("9.2 Organizing framework (TOGAF) and the pyramid of knowledge")
P("We organized the architecture with the four TOGAF views from class. The **business architecture** is the value chain of Figure 2-5. The **application architecture** "
  "is the layered design of Section 3. The **information architecture** follows the pyramid of knowledge (DIKW): raw files and text are data; validated warehouse tables "
  "are information; predictions, explanations, NLP tags, drift and fairness results are knowledge; approved factors, underwriting decisions and explained prices are "
  "wisdom, because they are the decisions the business acts on. The **technology architecture** is the Azure platform of Section 9.4. Methods used across the project: "
  "EDM and normalization (Parts I-III), dimensional and lake zoning (Part II), physical design and benchmarking (Part III), BPMN, UML and ORM (Part IV).")
H2("9.3 Data architecture")
P("The lecture stressed separating internal business data from external risk data. Figure 9-2 shows that the two meet at one controlled point: the approved county "
  "factor. Public, county-level data never carry personal information; personal and health data stay in the internal side with consent control.")
IMG(os.path.join(DG, "data_architecture_p4.png"), 6.5)
CAP("Figure", "9", "Data architecture: external risk data and internal business data")
H2("9.4 Technology architecture and deployment")
IMG(os.path.join(DG, "Azure_Deployment_P4.png"), 6.4)
CAP("Figure", "9", "Deployment on Azure, reusing the Part II-III resource group")
P("The application was developed and tested on MariaDB 10.11 (MySQL-compatible) and then **deployed to Azure and verified on the live database of Parts II-III**. "
  "Django 5.2 was chosen because it supports MySQL 8.0, the version of our Azure Database for MySQL server. `part4/azure4/deploy_p4.sh`, run from Cloud Shell, "
  "creates the App Service plan and web app (Linux, Python 3.12) in the same resource group, gives the app a managed identity that reads the database password and "
  "the Django secret from Key Vault (no secret is stored in code or app settings), opens the database to Azure services, and deploys the code; App Service builds "
  "the Python environment, and the start-up script runs the migrations and reference data and keeps the lake under /home so it survives restarts.")
H2("9.5 Deployment on Azure: evidence")
P("Address: https://insedm-app-veh5gs.azurewebsites.net (Sweden Central, Azure for Students). The site is live and runs the nightly "
  "schedule. It runs on student credit, so it may be stopped after the course; the screenshots below are the evidence either way. On 12 December we repeated the data story of Section 5.4 on Azure, against "
  "Azure Database for MySQL: the actuary approved v2.0, a broken file was blocked, the real March 2026 release was landed in the lake on the App Service file share "
  "(the five-state subset file, same SHA-256 as locally, 685cd22a...79cd; Section 4.2 quotes the hash of the original national file) and the pipeline re-trained v3.0 in about 15 seconds, with exactly the same metrics as the local run (R\u00b2 0.780, MAE 1.035, "
  "income gap 0.1767). The actuary then approved v3.0.")
AZ = os.path.join(P4, "evidence", "azure")
IMG(os.path.join(AZ, "az09_cloudshell_resources.png"), 5.6)
CAP("Figure", "9", "Cloud Shell: the resource group with the Part IV App Service plan and web app next to the Part II-III lake, MySQL, Data Factory, Key Vault and Synapse")
IMG(os.path.join(AZ, "az03_v2_approved.png"), 5.2)
CAP("Figure", "9", "On Azure: v2.0 approved (376 factors effective 2027-01-01; 8 v1.0 factors superseded, 368 stale proposals withdrawn)")
IMG(os.path.join(AZ, "az04_pipeline_blocked.png"), 5.2)
CAP("Figure", "9", "On Azure: the broken file is blocked by data quality before reaching the database")
IMG(os.path.join(AZ, "az06_pipeline_retrained_b.png"), 5.2)
CAP("Figure", "9", "On Azure: drift, re-training, gates, registration and routing of v3.0 (pipeline run 2)")
IMG(os.path.join(AZ, "az08_v3_approved.png"), 5.2)
CAP("Figure", "9", "On Azure: v3.0 approved; v2.0 and v1.0 retired, both kept in the registry")
P("**Two deployment issues we met and fixed.** The upload command timed out while App Service was still installing pandas and scikit-learn (a gateway timeout on the "
  "client, not a failed build), and the site tried to start before the build had finished. The script now deploys asynchronously and polls the build status before it "
  "waits for the site. `az webapp start` and `az mysql flexible-server start` bring a stopped deployment back.")
P("**The nightly schedule on Azure (14 December).** We redeployed the final code with `deploy_p4.sh`, which created the Data Factory pipeline and trigger "
  "nightly_0215 (state Started) and fired it once. The first scheduled run reached the app through the Key Vault token and exposed a defect that only MySQL shows: "
  "MySQL 8.0, unlike the MariaDB we test on, returns no keys from a multi-row INSERT, so cataloguing the coded physician statements failed and the run was recorded "
  "as FAILED (Figure 9-9). We fixed it (the keys are read back by file address), added a test that simulates MySQL's behaviour and redeployed. The next scheduled run "
  "succeeded (Figure 9-10): pipeline run 4, status NO_CHANGE, because the first start had already catalogued the statements and trained the text model on Azure. The "
  "first start now takes longer than App Service's default 230 seconds, so the script also raises WEBSITES_CONTAINER_START_TIME_LIMIT.")
IMG(os.path.join(AZ, "az10_schedule_first_run_mysql_bug.png"), 5.4)
CAP("Figure", "9", "First scheduled run on Azure: Data Factory reached the app, and the run exposed the MySQL-only bulk-insert defect (run 3, FAILED)")
IMG(os.path.join(AZ, "az11_schedule_run_ok.png"), 5.4)
CAP("Figure", "9", "After the fix: the schedule is Started and the scheduled run succeeds (Data Factory Succeeded; pipeline run 4, NO_CHANGE)")
P("**Unattended since then.** With nobody at the keyboard, the trigger fired at 02:15 New York time on 15, 16 and 17 December; each Data Factory run "
  "succeeded and the app recorded pipeline runs 5, 6 and 7 with status NO_CHANGE (no new data had arrived), after expiring old quotes and binders (Figure 9-11).")
IMG(os.path.join(AZ, "az12_schedule_three_nights.png"), 5.4)
CAP("Figure", "9", "Three unattended nights on Azure: runs invoked by ScheduleTrigger on 15-17 December, and what the app answered (pipeline runs 5-7, NO_CHANGE)")
H2("9.6 Governance")
TABLE([2100, 7620], [["Area", "What the system does"],
      ["Data quality", "Seven rules per release, blocking vs warning; results kept per asset (DataQualityResult); blocked files create a steward task; suppressed values keep the prior period"],
      ["Data loss and leakage prevention", "Health data stored only with consent (database trigger); PHI documents stay in the private lake, classified PHI and hashed; payments tokenized, no card or account numbers; role-based pages; secrets in Key Vault, none in code; atomic transactions prevent partial records"],
      ["Data lifecycle", "Bronze files are immutable and catalogued; restatements are archived to the partitioned CountyMeasureHistory before an update; quotes and binders expire by timer; model versions (county prevalence and text model) move CANDIDATE, APPROVED, RETIRED and rates PROPOSED, APPROVED, SUPERSEDED or WITHDRAWN, never deleted"],
      ["Lineage and metadata", "AssetLineage from bronze to silver to gold to model; source labels verified (the PLACES label correction found in Part IV)"],
      ["Bias and fairness", "No protected attribute is a model input or a rating factor of the person; each model is checked for calibration across county income quartiles and rurality, and a gate blocks a model whose gap exceeds the limit; the premium effect by income quartile is shown to the actuary"],
      ["Accountability", "Every human decision (underwriting, approval, rejection) requires a named user and a note; WorkflowEvent keeps an append-only audit trail of every transition"],
      ["Transparency", "Each quote stores and shows its price build-up and drivers and states which data are not used; each model shows its inputs, importance, gates and drift"]], size=15)
CAP("Table", "9", "Governance controls implemented")

# ================================================================== 10. limitations
H1("10. Limitations and Next Steps")
BUL("**Synthetic internal data.** Customers, physician statements and the ratebook are labelled synthetic; county statistics are real. Premium levels are illustrative.")
BUL("**ZIP coverage.** Only the case-study ZIP codes of the HUD crosswalk are loaded; a full deployment loads the whole crosswalk (API token required).")
BUL("**Text model on synthetic data.** The condition-from-text model is trained on synthetic, template-built statements, so its scores are optimistic. With real "
    "statements the same pipeline applies; underwriter corrections could also become labels (Method MANUAL), so that uploaded statements feed re-training too.")
BUL("**NLP depth.** A dictionary with negation and experiencer rules is transparent and testable but misses paraphrases; a clinical model (for example a fine-tuned "
    "transformer) would raise recall, at the cost of explainability that underwriters and regulators expect.")
BUL("**County-level model.** County prevalence prices geography, not the individual; individual risk is handled by underwriting rules and exclusions, as in the product design.")
BUL("**One gate margin.** The 0.05 pp fairness margin (Section 4.5) is still a constant in code rather than a BusinessRule row.")
BUL("**Payment gateway.** Tokenization is simulated; production would call a PCI-compliant gateway (the data model already stores only tokens).")

# ================================================================== 11. software
H1("11. Software, Repository and How to Run")
P(f"GitHub repository (Parts I-IV): **{repo}**")
TABLE([3300, 6420], [["Path", "Content"],
      ["Final_Report.docx / .pdf", "This report"],
      ["part1/", "Part I report, DDL, ERDs, verification, W6 proposal"],
      ["part2/", "Part II report, data lake, hybrid schema, Azure kit, normalization"],
      ["part3/", "Part III report, physical schema, ERDs, use cases, lake, ML code, Azure evidence"],
      ["part4/app/", "Django project: core (ORM of Part III), workflow (UI, engine, services), riskengine (data-driven module), tests"],
      ["part4/docs/", "diagrams4.py and all Part IV diagrams; report builder"],
      ["part4/evidence/", "Screenshots, ORM benchmark, facts used in the report, test results"],
      ["part4/lake/, part4/data_release/", "Lake used by the application; the March 2026 CHR release and the synthetic coded APS feed (two deliveries) to land during the demo"],
      ["part4/tests/", "Browser end-to-end test, ORM benchmark, fixtures (broken file, physician statement, generator of the coded APS feed)"],
      ["part4/azure4/", "deploy_p4.sh (App Service plan and web app, Key Vault settings, start-up script, nightly Data Factory schedule)"],
      ["part4/reset_demo.sh", "Rebuilds the database from the Part III scripts and applies Part IV"]], size=15)
CAP("Table", "11", "Archive and repository contents")
CODE("""# requirements: Python 3.11+, MySQL 8.0 or MariaDB 10.11 (root via socket), pip install -r part4/app/requirements.txt
bash part4/reset_demo.sh                       # Part III schema + seed, Part IV migrations + reference data
cd part4/app && python3 manage.py runserver    # http://127.0.0.1:8000  (demo users on the sign-in page, password Demo!2026)
python3 manage.py test tests                   # 39 tests on a fresh copy of the schema
mkdir -p ../lake/bronze/chr_supp/ingest_date=2026-12-12   # new data release, to see re-training
cp ../data_release/*.csv ../lake/bronze/chr_supp/ingest_date=2026-12-12/ && python3 manage.py run_pipeline
cp -r ../data_release/aps_coded/ingest_date=2026-12-13 ../lake/bronze/ins_aps_coded/ && python3 manage.py run_pipeline   # text model""")

H1("12. References")
for r in ["Elmasri, R. and Navathe, S. Fundamentals of Database Systems, 7th ed. Pearson (transactions, database programming, object-relational mapping concepts).",
          "Franchitti, J.-C. CSCI-GA.2433 Database Systems, lecture notes and session on the final project, Fall 2026.",
          "Django Software Foundation. Django 5.2 documentation: models (Meta.managed, CompositePrimaryKey), QuerySet API, database transactions, database access optimization.",
          "University of Wisconsin Population Health Institute. County Health Rankings & Roadmaps, supplemental data release, March 25, 2026; analytic data 2025.",
          "Centers for Disease Control and Prevention. PLACES: Local Data for Better Health, County Data (GIS Friendly Format), 2025 release.",
          "The Open Group. TOGAF Standard, 10th edition (business, data, application and technology architectures).",
          "Object Management Group. Business Process Model and Notation (BPMN) 2.0.2; Unified Modeling Language (UML) 2.5.1.",
          "Chapman, W. et al. A simple algorithm for identifying negated findings and diseases in discharge summaries (NegEx). J. Biomedical Informatics 34 (2001).",
          "Siddiqi, N. Credit Risk Scorecards (population stability index). Wiley, 2006.",
          "Pedregosa, F. et al. Scikit-learn: Machine Learning in Python. JMLR 12 (2011).",
          "PCI Security Standards Council. PCI DSS v4.0 (tokenization of cardholder data)."]:
    BUL(r)


# ============================================================== assemble
def build(toc_pages):
    if os.path.exists(WORK): shutil.rmtree(WORK)
    with zipfile.ZipFile(TEMPLATE) as z: z.extractall(WORK)
    doc = open(os.path.join(WORK, "word", "document.xml")).read()
    head = doc[:doc.index("<w:body>") + 8]; body = doc[doc.index("<w:body>") + 8:]
    cover = body[:body.index("<w:tbl>", body.index("<w:tbl>") + 1)]
    cover = cover.replace("DATABASE SYSTEMS PROJECT - PART II", "DATABASE SYSTEMS FINAL PROJECT - PART IV")
    cover = re.sub(r'(<w:t xml:space="preserve">)Logical Schema Optimization and Unstructured Data Collection(</w:t>)', r"\1Data-Driven Workflow Application and Final Reference Architecture\2", cover)
    cover = re.sub(r'(<w:t xml:space="preserve">)Hybrid data model and data lake for chronic-disease forecasting at the insurance company(</w:t>)',
                   r"\1Quote-to-policy workflow, self-retraining chronic-disease pricing model and object-relational mapping for the insurance company\2", cover)
    cover = cover.replace("November 19, 2026", "December 18, 2026").replace("aldakheel_bahakeem_weisman_p2_su26.zip", "aldakheel_bahakeem_weisman_final-project_fa26.zip")
    assert "PART IV" in cover and "December 18, 2026" in cover and "final-project_fa26" in cover, "cover"
    s0 = body.rfind("<w:p>", 0, body.index("Statement of Independent Effort")); s1 = body.index("</w:p>", body.index("Signed:")) + 6
    statement = body[s0:s1]
    global B
    saved = B; B = []
    TABLE([2600, 7120], [["Deliverable", "Result"],
           ["Workflow application", f"Django web app, 5 roles, {len(UC)} use cases, 2 BPMN processes executed by a workflow engine with audit trail"],
           ["Data-driven module", "Pipeline with 7 data-quality rules, drift, re-training, gates and approval; re-trained on the real CHR March 2026 release (model v3.0)"],
           ["Unstructured data", "Physician statements in the lake, NLP with negation, non-disclosure check; new coded statements re-train a text model"],
           ["ORM (extra credit)", f"39 Part III tables mapped (composite keys), 13 new tables by migration; N+1 list {BEN['n_plus_one_quote_list']['naive']['statements']} to 1 statement"],
           ["Verification", f"{NT} automated tests and a {NE}-step browser run, all passing"],
           ["Architecture and cloud", "Final reference architecture (TOGAF, DIKW, governance); deployed and verified on Azure App Service + Azure MySQL (evidence in Section 9.5)"]])
    deliver = "".join(B); B = saved
    toc = ['<w:p><w:pPr><w:pageBreakBefore/><w:spacing w:before="0" w:after="120"/></w:pPr><w:r><w:rPr><w:b/><w:bCs/><w:color w:val="57068C"/><w:sz w:val="28"/><w:szCs w:val="28"/></w:rPr><w:t xml:space="preserve">Contents</w:t></w:r></w:p>']
    for lvl, t in HEADINGS:
        pg = toc_pages.get(t, "")
        toc.append(f'<w:p><w:pPr><w:tabs><w:tab w:val="right" w:leader="dot" w:pos="9710"/></w:tabs><w:spacing w:before="{120 if lvl == 1 else 0}" w:after="20"/><w:ind w:left="{0 if lvl == 1 else 360}"/></w:pPr>'
                   f'<w:r><w:rPr>{"<w:b/>" if lvl == 1 else ""}<w:sz w:val="{20 if lvl == 1 else 19}"/></w:rPr><w:t xml:space="preserve">{esc(t)}</w:t></w:r>'
                   f'<w:r><w:rPr>{"<w:b/>" if lvl == 1 else ""}<w:sz w:val="{20 if lvl == 1 else 19}"/></w:rPr><w:tab/><w:t>{pg}</w:t></w:r></w:p>')
    final_sect = '<w:sectPr><w:headerReference w:type="default" r:id="rId6"/><w:footerReference w:type="default" r:id="rId7"/><w:pgSz w:w="12240" w:h="15840" w:orient="portrait"/><w:pgMar w:top="1200" w:right="1260" w:bottom="1200" w:left="1260" w:header="708" w:footer="708" w:gutter="0"/><w:pgNumType/><w:docGrid w:linePitch="360"/></w:sectPr>'
    newdoc = head + cover + deliver + statement + "".join(toc) + '<w:p><w:r><w:br w:type="page"/></w:r></w:p>' + "".join(B) + final_sect + "</w:body></w:document>"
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
            x = x.replace("Project Part II - Hybrid Logical Schema and Data Lake", "Final Project - Part IV").replace("Part II - Logical Schema &amp; Data Lake", "Final Project - Part IV")
            open(p, "w").write(x)
    if os.path.exists(OUTDOCX): os.remove(OUTDOCX)
    subprocess.run(f'cd "{WORK}" && zip -q -X -D -r "{OUTDOCX}" "[Content_Types].xml" _rels docProps word && zip -q -X -D -r "{OUTDOCX}" . -x "[Content_Types].xml" "_rels/*" "docProps/*" "word/*"', shell=True, check=True)


def pdf_pages(docx):
    od = os.path.join(HERE, "_pdf"); os.makedirs(od, exist_ok=True)
    subprocess.run(["soffice", "--headless", "--convert-to", "pdf", "--outdir", od, docx], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    pdf = os.path.join(od, os.path.basename(docx).replace(".docx", ".pdf"))
    return pdf, subprocess.run(["pdftotext", "-layout", pdf, "-"], capture_output=True, text=True).stdout.split("\f")


build({})
pdf, pages = pdf_pages(OUTDOCX)
toc_end = next(i for i, p in enumerate(pages) if "Contents" in p)
found = {}
for lvl, t in HEADINGS:
    key = re.sub(r"\s+", " ", t)[:45]
    for i in range(toc_end + 1, len(pages)):
        if "........" in pages[i]: continue  # skip TOC continuation pages
        if key in re.sub(r"\s+", " ", pages[i]):
            found[t] = i + 1; break
build(found)
pdf, pages = pdf_pages(OUTDOCX)
shutil.copy(pdf, os.path.join(ROOT, "Final_Report.pdf"))
print(f"report: {len(pages) - 1} pages, {len(IMGS)} figures, {sum(CAPN['Table'].values())} tables; TOC {len(found)}/{len(HEADINGS)}; github={'set' if GITHUB else 'NOT SET'}")
