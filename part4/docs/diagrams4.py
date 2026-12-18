"""Part IV diagrams: use cases (UML), two BPMN 2.0 processes, workflow state machine, sequence diagrams (Mermaid),
conceptual business architecture, data architecture, final reference architecture, Azure deployment, Part IV ERD.
usage: python3 part4/docs/diagrams4.py   (needs graphviz `dot`, `rsvg-convert`, Mermaid CLI `mmdc`)"""
import html, json, os, subprocess

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "diagrams")
os.makedirs(OUT, exist_ok=True)
INK, INK2, LINE, LANE_A, LANE_B, TASK, ACC = "#0b0b0b", "#52514e", "#52514e", "#f6f5f1", "#fcfcfb", "#ffffff", "#57068c"
NEWC = "#B26A00"


def png(svgname, zoom=1.6):
    subprocess.run(["rsvg-convert", "-z", str(zoom), "-o", f"{OUT}/{svgname}.png", f"{OUT}/{svgname}.svg"], check=True)


def dot(name, src, dpi=170):
    open(f"{OUT}/{name}.dot", "w").write(src)
    for f in ("png", "svg"):
        subprocess.run(["dot", f"-T{f}", f"-Gdpi={dpi}" if f == "png" else "-Gdpi=72", f"{OUT}/{name}.dot", "-o", f"{OUT}/{name}.{f}"], check=True,
                       stderr=subprocess.DEVNULL)
    os.remove(f"{OUT}/{name}.dot")


def T(x, y, s, size=11, anchor="middle", color=INK, weight="normal", lh=None):
    lines = s.split("\n"); lh = lh or size + 2
    y0 = y - (len(lines) - 1) * lh / 2
    return "".join(f'<text x="{x}" y="{y0 + i * lh + size * 0.35:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}" '
                   f'font-weight="{weight}">{html.escape(t)}</text>' for i, t in enumerate(lines))


# ======================================================================= 1. use case diagram
USECASES = [
    ("UC-Q1", "Request a quote", "Customer, agent", "ratebook x approved county factor; explanation stored", "Quote, QuoteRequest, RatebookRate, RateAdjustment, CountyFactorDriver"),
    ("UC-Q2", "Explain the price", "Customer, agent", "extends UC-Q1: top county drivers vs the 376-county average", "CountyFactorDriver, Measure"),
    ("UC-Q3", "Accept the quote", "Customer, agent", "within QUOTE_VALID_DAYS, else EXPIRED", "Quote.Status, WorkflowEvent"),
    ("UC-A1", "Apply and declare health", "Customer, agent", "identity match, consent, declared conditions, licensed agent assigned", "Customer, CustomerConsent, CustomerCondition, PolicyApplication"),
    ("UC-A2", "Provide medical evidence", "Customer, physician", "included by UC-A1 when uploaded; NLP tags conditions", "Document, DocumentCondition, CustomerDocument (lake bronze)"),
    ("UC-U1", "Underwrite the application", "Rules engine, underwriter", "STP or referral; non-disclosure check; decision with note", "PolicyApplication, WorkflowTask, WorkflowEvent"),
    ("UC-B1", "Receive and sign the binder", "Customer, agent", "typed-name e-signature within BINDER_VALID_DAYS", "Binder"),
    ("UC-P1", "Pay the first premium", "Customer, payment gateway", "tokenized card / ACH; decline handled", "PaymentTransaction, Contract.PaymentToken"),
    ("UC-I1", "Issue the policy", "Policy administration", "Part III tables written in one transaction; triggers check", "Contract, ContractBenefit, ContractPremium, ContractingPartyInRole, ProductionCredit"),
    ("UC-D1", "Ingest data and re-train", "Scheduler (timer), pipeline", "detect, DQ, conform, drift, re-train, gates, register", "DataAsset, DataQualityResult, CountyMeasure, DriftResult, ModelVersion, RateAdjustment"),
    ("UC-D2", "Resolve a data-quality block", "Data steward", "blocking rule failed: correct and re-land the file", "DataQualityResult, WorkflowTask"),
    ("UC-R1", "Approve model and county rates", "Actuary", "accuracy, fairness, bounds; effective date; supersede", "ModelVersion, RateAdjustment, mv_current_rate"),
    ("UC-R2", "Approve re-trained text model", "Chief underwriter", "triggered by new coded statements; no regression, better on new data, negation checks, recall floor", "ModelVersion, Document, DocumentCondition, WorkflowTask"),
]
json.dump([dict(id=a, name=b, actors=c, rules=d, data=e) for a, b, c, d, e in USECASES], open(f"{OUT}/usecases4.json", "w"), indent=1)


def usecase_diagram():
    W, H = 1560, 900
    P = []
    pos = {"UC-Q1": (560, 130), "UC-Q2": (560, 225), "UC-Q3": (560, 320), "UC-A1": (560, 420), "UC-A2": (560, 520), "UC-B1": (560, 620), "UC-P1": (560, 720),
           "UC-U1": (980, 530), "UC-I1": (980, 680), "UC-D1": (900, 150), "UC-D2": (1050, 262), "UC-R1": (900, 380), "UC-R2": (1010, 805)}
    RX, RY = 150, 34
    act = {"cust": (130, 380, "Customer /\napplicant"), "agent": (130, 160, "Agent\n(licensed)"), "phys": (130, 600, "Attending\nphysician"),
           "sched": (1420, 110, "Scheduler\n(timer)"), "stew": (1420, 260, "Data steward"), "uw": (1420, 530, "Underwriter"),
           "act": (1420, 390, "Actuary"), "gw": (130, 790, "Payment gateway\n(external)"), "rules": (1420, 660, "Rules engine\n(system)")}
    links = {"cust": ["UC-Q1", "UC-Q3", "UC-A1", "UC-B1", "UC-P1"], "agent": ["UC-Q1", "UC-Q3", "UC-A1", "UC-B1"], "phys": ["UC-A2"],
             "sched": ["UC-D1"], "stew": ["UC-D2", "UC-D1"], "uw": ["UC-U1", "UC-R2"], "act": ["UC-R1"], "gw": ["UC-P1"], "rules": ["UC-U1", "UC-I1"]}
    import math
    def ep(u, tx, ty):
        x, y = pos[u]; a = math.atan2(ty - y, tx - x)
        k = 1 / math.sqrt((math.cos(a) / RX) ** 2 + (math.sin(a) / RY) ** 2)
        return x + k * math.cos(a), y + k * math.sin(a)
    P.append(f'<rect x="330" y="60" width="880" height="800" rx="16" fill="#fbf9fd" stroke="{ACC}" stroke-width="1.6"/>')
    P.append(T(770, 86, "Supplemental Health Workflow Application (system boundary)", 15, color=ACC, weight="bold"))
    for a, us in links.items():
        ax, ay, _ = act[a]; side = 40 if ax < 700 else -40
        for u in us:
            ex, ey = ep(u, ax + side, ay)
            P.append(f'<line x1="{ax + side}" y1="{ay}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{LINE}" stroke-width="1.2"/>')
    def dash(a, b, label, lx, ly):
        (bx, by), (ax, ay) = pos[b], pos[a]
        x1, y1 = ep(a, bx, by); x2, y2 = ep(b, ax, ay)
        P.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{LINE}" stroke-dasharray="6 4" marker-end="url(#o)"/>')
        P.append(T(lx, ly, label, 10.5, color=INK2))
    dash("UC-Q2", "UC-Q1", "«extend»", 610, 180)
    dash("UC-A1", "UC-A2", "«include»", 610, 470)
    dash("UC-B1", "UC-P1", "«include»", 610, 670)
    dash("UC-A1", "UC-U1", "triggers", 790, 470)
    dash("UC-P1", "UC-I1", "triggers", 790, 715)
    dash("UC-D1", "UC-R1", "candidate model", 840, 265)
    dash("UC-D1", "UC-D2", "blocked", 1050, 200)
    for u, (x, y) in pos.items():
        name = dict((a, b) for a, b, *_ in USECASES)[u]
        P.append(f'<ellipse cx="{x}" cy="{y}" rx="{RX}" ry="{RY}" fill="#f4eefa" stroke="{LINE}" stroke-width="1.3"/>')
        P.append(T(x, y - 8, u, 11.5, weight="bold")); P.append(T(x, y + 10, name, 11.5))
    for k, (x, y, lbl) in act.items():
        P.append(f'<circle cx="{x}" cy="{y - 30}" r="10" fill="white" stroke="{INK}" stroke-width="1.5"/><line x1="{x}" y1="{y - 20}" x2="{x}" y2="{y + 8}" stroke="{INK}" stroke-width="1.5"/>'
                 f'<line x1="{x - 16}" y1="{y - 10}" x2="{x + 16}" y2="{y - 10}" stroke="{INK}" stroke-width="1.5"/><line x1="{x}" y1="{y + 8}" x2="{x - 12}" y2="{y + 28}" stroke="{INK}" stroke-width="1.5"/>'
                 f'<line x1="{x}" y1="{y + 8}" x2="{x + 12}" y2="{y + 28}" stroke="{INK}" stroke-width="1.5"/>')
        P.append(T(x, y + 50, lbl, 11.5))
    open(f"{OUT}/usecase_diagram_p4.svg", "w").write(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H + 20}" font-family="Helvetica, Arial, sans-serif"><defs>'
        f'<marker id="o" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8" fill="none" stroke="{LINE}"/></marker></defs>'
        f'<rect width="100%" height="100%" fill="white"/>' + "".join(P) + "</svg>")
    png("usecase_diagram_p4", 1.4)


# ======================================================================= BPMN helper
class BPMN:
    def __init__(self, lanes, width, title, lh=112, lx=130):
        self.L, self.W, self.LH, self.LX, self.S, self.N, self.title = lanes, width, lh, lx, [], {}, title

    def cy(self, i):
        return 40 + self.LH * i + self.LH / 2

    def task(self, k, x, lane, label, data=None, kind=None, w=150):
        y, h = self.cy(lane), 70
        self.N[k] = (x, y, w / 2, h / 2)
        self.S.append(f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="10" fill="{TASK}" stroke="{LINE}" stroke-width="1.4"/>')
        if kind == "user":
            self.S.append(f'<circle cx="{x - w / 2 + 12}" cy="{y - h / 2 + 11}" r="4" fill="none" stroke="{INK2}"/><path d="M{x - w / 2 + 5},{y - h / 2 + 22} q7,-9 14,0" fill="none" stroke="{INK2}"/>')
        if kind == "service":
            self.S.append(f'<circle cx="{x - w / 2 + 12}" cy="{y - h / 2 + 13}" r="6" fill="none" stroke="{INK2}" stroke-dasharray="2 2"/>')
        if kind == "rule":
            self.S.append(f'<rect x="{x - w / 2 + 5}" y="{y - h / 2 + 5}" width="14" height="11" fill="none" stroke="{INK2}"/><line x1="{x - w / 2 + 5}" y1="{y - h / 2 + 9}" x2="{x - w / 2 + 19}" y2="{y - h / 2 + 9}" stroke="{INK2}"/>')
        self.S.append(T(x, y - (8 if data else 0), label, 10.5))
        if data:
            self.S.append(T(x, y + 22, data, 8.5, color=ACC))

    def gw(self, k, x, lane, label, dx=0, sym="×"):
        y, r = self.cy(lane), 22
        self.N[k] = (x, y, r, r)
        self.S.append(f'<polygon points="{x},{y - r} {x + r},{y} {x},{y + r} {x - r},{y}" fill="{TASK}" stroke="{LINE}" stroke-width="1.4"/>')
        self.S.append(f'<text x="{x}" y="{y + 6}" font-size="16" text-anchor="middle" fill="{INK}">{sym}</text>')
        self.S.append(T(x + dx, y - r - 11, label, 9.5, color=INK2))

    def ev(self, k, x, lane, kind, label, dy=0):
        y, r = self.cy(lane), 16
        self.N[k] = (x, y, r, r)
        sw = {"start": 1.5, "end": 4, "timer": 1.5, "message": 1.5, "boundary": 1.5}[kind]
        dash = ' stroke-dasharray="3 2"' if kind == "boundary" else ""
        self.S.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{TASK}" stroke="{LINE}" stroke-width="{sw}"{dash}/>')
        if kind in ("timer", "boundary"):
            self.S.append(f'<circle cx="{x}" cy="{y}" r="{r - 4}" fill="none" stroke="{LINE}"/><line x1="{x}" y1="{y}" x2="{x}" y2="{y - 8}" stroke="{LINE}"/><line x1="{x}" y1="{y}" x2="{x + 6}" y2="{y}" stroke="{LINE}"/>')
        if kind == "message":
            self.S.append(f'<rect x="{x - 8}" y="{y - 5}" width="16" height="11" fill="none" stroke="{LINE}"/><path d="M{x - 8},{y - 5} l8,6 l8,-6" fill="none" stroke="{LINE}"/>')
        self.S.append(T(x, y + r + 15 + dy, label, 9, color=INK2))

    def port(self, k, s):
        x, y, hw, hh = self.N[k]
        return {"r": (x + hw, y), "l": (x - hw, y), "t": (x, y - hh), "b": (x, y + hh)}[s]

    def fl(self, a, sa, b, sb, label=None, dashed=False, via=None, lx=None, ly=None):
        p1, p2 = self.port(a, sa), self.port(b, sb)
        pts = [p1] + (via or ([] if (p1[0] == p2[0] or p1[1] == p2[1]) else [(p1[0], p2[1])] if sa in "tb" else [(p2[0], p1[1])])) + [p2]
        d = " ".join(f"{x},{y}" for x, y in pts)
        da = 'stroke-dasharray="6 4"' if dashed else ""
        self.S.append(f'<polyline points="{d}" fill="none" stroke="{LINE}" stroke-width="1.25" {da} marker-end="url(#{"open" if dashed else "arr"})"/>')
        if label:
            mx, my = (lx, ly) if lx else ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2 - 7)
            self.S.append(T(mx, my, label, 9, color=INK2))

    def save(self, name, notes=""):
        H = 40 + self.LH * len(self.L) + (60 if notes else 20)
        lanes = []
        for i, ln in enumerate(self.L):
            lanes.append(f'<rect x="10" y="{40 + self.LH * i}" width="{self.W - 20}" height="{self.LH}" fill="{LANE_A if i % 2 == 0 else LANE_B}" stroke="#c3c2b7"/>'
                         f'<rect x="10" y="{40 + self.LH * i}" width="{self.LX - 10}" height="{self.LH}" fill="#ecebe5" stroke="#c3c2b7"/>')
            lanes.append(T(self.LX / 2 + 5, self.cy(i), ln, 10.5, weight="bold"))
        foot = T(20, H - 25, notes, 9.5, anchor="start", color=INK2) if notes else ""
        svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{self.W}" height="{H}" font-family="Helvetica, Arial, sans-serif"><defs>'
               f'<marker id="arr" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="{LINE}"/></marker>'
               f'<marker id="open" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8" fill="none" stroke="{LINE}"/></marker></defs>'
               f'<rect width="100%" height="100%" fill="white"/>' + T(self.W / 2, 20, self.title, 13.5, weight="bold") + "".join(lanes) + "".join(self.S) + foot + "</svg>")
        open(f"{OUT}/{name}.svg", "w").write(svg)
        png(name, 1.5)


# ======================================================================= 2. BPMN quote to policy
def bpmn_quote():
    b = BPMN(["Customer /\nagent", "Web app\n(Django)", "Rules engine", "Underwriter", "Policy admin\n& billing", "Payment\ngateway"], 2330,
             "Quote-to-policy process (BPMN 2.0), executed by the Part IV workflow engine - Columbus Life & Accident, supplemental health")
    b.ev("s", 175, 0, "start", "Needs coverage")
    b.task("t1", 300, 0, "Request quote\n(age, county, benefits)", kind="user")
    b.task("t2", 470, 1, "Price: ratebook x\napproved county factor", "RatebookRate, RateAdjustment", kind="service")
    b.task("t3", 640, 1, "Store quote + explanation\n(OFFERED, 30 days)", "Quote, QuoteRequest", kind="service")
    b.task("t4", 810, 0, "Review price\nand drivers", kind="user")
    b.gw("g1", 960, 0, "Accept?")
    b.ev("x1", 960, 1, "boundary", "30 days:\nEXPIRED", dy=0)
    b.task("t5", 1110, 0, "Apply: ZIP, health\nquestions, consent,\nevidence, signature", kind="user")
    b.task("t6", 1280, 1, "Match identity, store\ndeclared conditions,\nNLP on evidence", "Customer, CustomerCondition,\nDocumentCondition", kind="service")
    b.task("t7", 1280, 2, "Route: limits, declared\nconditions, records\nvs declaration", "BusinessRule", kind="rule")
    b.gw("g2", 1450, 2, "Refer?", dx=-30)
    b.task("t8", 1450, 3, "Review evidence;\napprove / exclude /\ndecline (with note)", "WorkflowTask, WorkflowEvent", kind="user")
    b.gw("g3", 1620, 3, "Approved?", dx=-52)
    b.ev("e2", 1620, 4, "end", "Declined,\nnotified")
    b.task("t9", 1620, 2, "Issue binder\n(30 days)", "Binder", kind="service")
    b.task("t10", 1790, 0, "Sign binder\n(typed name)", kind="user")
    b.task("t11", 1960, 5, "Tokenize card / ACH,\ncapture premium", "token only", kind="service")
    b.gw("g4", 1960, 4, "Paid?", dx=34)
    b.task("t12", 2140, 4, "Issue policy: contract,\nbenefits, premiums,\nparties, credit", "Contract ... ProductionCredit", kind="service")
    b.ev("e3", 2140, 2, "end", "Policy in force")
    b.fl("s", "r", "t1", "l"); b.fl("t1", "r", "t2", "t", via=[(470, b.cy(0))]); b.fl("t2", "r", "t3", "l"); b.fl("t3", "r", "t4", "b", via=[(810, b.cy(1))])
    b.fl("t4", "r", "g1", "l"); b.fl("g1", "b", "x1", "t", "no / timer", lx=1010, ly=b.cy(0) + 38); b.fl("g1", "r", "t5", "l", "yes")
    b.fl("t5", "r", "t6", "t", via=[(1280, b.cy(0))]); b.fl("t6", "b", "t7", "t"); b.fl("t7", "r", "g2", "l")
    b.fl("g2", "b", "t8", "t", "yes", lx=1466, ly=b.cy(2) + 40); b.fl("g2", "r", "t9", "l", "no (STP)", lx=1530, ly=b.cy(2) - 8)
    b.fl("t8", "r", "g3", "l"); b.fl("g3", "t", "t9", "b", "yes", lx=1636, ly=b.cy(3) - 38); b.fl("g3", "b", "e2", "t", "no", lx=1636, ly=b.cy(3) + 38)
    b.fl("t9", "r", "t10", "b", via=[(1790, b.cy(2))]); b.fl("t10", "r", "t11", "t", via=[(1960, b.cy(0))])
    b.fl("t11", "t", "g4", "b"); b.fl("g4", "l", "t11", "l", "declined: retry", dashed=True, via=[(1860, b.cy(4)), (1860, b.cy(5))], lx=1830, ly=b.cy(4) - 8)
    b.fl("g4", "r", "t12", "l", "yes"); b.fl("t12", "t", "e3", "b")
    b.save("bpmn_quote_to_policy_p4", "Task markers: person = user task (work queue by role), dotted circle = service task, table = business-rule task. "
                                      "Timer events (quote and binder validity, 30 days) are run by `manage.py expire_quotes`. Every transition is checked by the engine and logged in WorkflowEvent.")


# ======================================================================= 3. BPMN rate revision / data pipeline
def bpmn_rates():
    b = BPMN(["Public data\npublisher", "Pipeline\n(scheduler)", "Data steward", "Actuary", "Quoting"], 2150,
             "Data refresh and rate revision process (BPMN 2.0): new public data -> validated warehouse -> re-trained model -> approved county factors")
    b.ev("s", 175, 0, "message", "New release\n(CHR, PLACES)")
    b.task("t0", 300, 0, "Land file in bronze\n(immutable)", "ADLS bronze/<source>/ingest_date", kind="service")
    b.ev("tm", 300, 1, "timer", "Nightly / file event")
    b.task("t1", 470, 1, "Detect new files\n(SHA-256, catalog)", "DataAsset", kind="service")
    b.task("t2", 640, 1, "Validate: 7 data-\nquality rules", "DataQualityResult", kind="rule")
    b.gw("g1", 800, 1, "Blocking\nfailure?", dx=-40)
    b.task("t3", 800, 2, "Investigate; correct\nand re-land file", "WorkflowTask (STEWARD)", kind="user")
    b.task("t4", 960, 1, "Conform to silver +\nload warehouse\n(new period)", "CountyMeasure, Parquet", kind="service")
    b.task("t5", 1120, 1, "Build gold features\n(latest period),\nrefresh summary", "mv_county_features", kind="service")
    b.task("t6", 1280, 1, "Drift check\n(PSI per input)", "DriftResult", kind="service")
    b.gw("g2", 1430, 1, "Inputs\nchanged?")
    b.ev("e0", 1430, 2, "end", "No change")
    b.task("t7", 1580, 1, "Re-train approved\nspecification\n(ridge x 6)", "joblib models", kind="service")
    b.task("t8", 1740, 1, "Gates: accuracy,\nfairness, bounds,\nno protected attr.", "BusinessRule", kind="rule")
    b.gw("g3", 1890, 1, "Pass?", dx=-40)
    b.ev("e1", 2060, 0, "end", "REJECTED,\nchampion stays")
    b.task("t9", 1890, 3, "Review model, drift,\nfairness, factor moves;\nset effective date", "ModelVersion CANDIDATE,\nRateAdjustment PROPOSED", kind="user")
    b.gw("g4", 1720, 3, "Approve?")
    b.ev("e2", 1560, 3, "end", "Rejected")
    b.task("t10", 1720, 4, "Approve: factors\nAPPROVED, old ones\nsuperseded", "RateAdjustment, mv_current_rate", kind="service")
    b.task("t11", 1450, 4, "New quotes on/after\nthe effective date use\nthe new factors", "UC-Q1", kind="service")
    b.ev("e3", 1250, 4, "end", "Rates in force")
    b.fl("s", "r", "t0", "l"); b.fl("t0", "b", "tm", "t", dashed=True); b.fl("tm", "r", "t1", "l"); b.fl("t1", "r", "t2", "l"); b.fl("t2", "r", "g1", "l")
    b.fl("g1", "b", "t3", "t", "yes", lx=816, ly=b.cy(1) + 38); b.fl("t3", "l", "t1", "b", "corrected file re-landed, next run", dashed=True, via=[(470, b.cy(2))], lx=600, ly=b.cy(2) - 8)
    b.fl("g1", "r", "t4", "l", "no"); b.fl("t4", "r", "t5", "l"); b.fl("t5", "r", "t6", "l"); b.fl("t6", "r", "g2", "l")
    b.fl("g2", "b", "e0", "t", "no", lx=1446, ly=b.cy(1) + 38); b.fl("g2", "r", "t7", "l", "yes"); b.fl("t7", "r", "t8", "l"); b.fl("t8", "r", "g3", "l")
    b.fl("g3", "t", "e1", "l", "no", via=[(1890, b.cy(0))], lx=1906, ly=b.cy(1) - 38); b.fl("g3", "b", "t9", "t", "yes", lx=1906, ly=b.cy(2))
    b.fl("t9", "l", "g4", "r"); b.fl("g4", "l", "e2", "r", "no"); b.fl("g4", "b", "t10", "t", "yes", lx=1736, ly=b.cy(3) + 38)
    b.fl("t10", "l", "t11", "r"); b.fl("t11", "l", "e3", "r")
    b.save("bpmn_rate_revision_p4", "Only one human step is required when the data are clean: the actuary's approval (governance control). "
                                    "Nightly: a Data Factory trigger calls POST /ops/run-pipeline/ (trigger SCHEDULE); by hand: manage.py run_pipeline.")


# ======================================================================= 4. state machine
def states():
    src = r'''digraph S { graph [rankdir=LR, fontname="Helvetica", fontsize=15, labelloc=t, label="QUOTE_TO_POLICY workflow states (engine.TRANSITIONS); every arrow is one audited WorkflowEvent", pad=0.2, nodesep=0.35];
node [shape=box, style="rounded,filled", fillcolor="#F4EEFA", color="#57068C", fontname="Helvetica", fontsize=11];
edge [fontname="Helvetica", fontsize=9, color="#555555"];
QUOTED -> ACCEPTED [label="customer / agent"]; QUOTED -> EXPIRED [label="timer 30 d"]; ACCEPTED -> APPLIED [label="application"];
ACCEPTED -> EXPIRED; ACCEPTED -> WITHDRAWN; APPLIED -> APPROVED [label="rules: STP"]; APPLIED -> UW_REVIEW [label="rules: refer"];
UW_REVIEW -> APPROVED [label="underwriter"]; UW_REVIEW -> DECLINED [label="underwriter"]; APPROVED -> BINDER_ISSUED [label="system"];
BINDER_ISSUED -> BINDER_SIGNED [label="e-signature"]; BINDER_ISSUED -> EXPIRED [label="timer 30 d"]; BINDER_SIGNED -> PAID [label="gateway"];
PAID -> ISSUED [label="policy admin"];
ISSUED [fillcolor="#E3F3EC", color="#1F7A5A"]; EXPIRED [fillcolor="#FDE8E6", color="#B42318"]; DECLINED [fillcolor="#FDE8E6", color="#B42318"]; WITHDRAWN [fillcolor="#FDE8E6", color="#B42318"];
}'''
    dot("workflow_states_p4", src)


# ======================================================================= 5. sequence diagrams (Mermaid)
def sequences():
    seq = {"sequence_submit_application": """sequenceDiagram
    autonumber
    actor C as Customer / agent
    participant V as Django view (apply)
    participant S as policy service (transaction.atomic)
    participant N as NLP (riskengine)
    participant D as MySQL
    C->>V: POST application (ZIP, declared conditions, consent, APS file, signature)
    V->>S: submit_application(quote, ...)
    S->>D: SELECT ZipCounty (ZIP in quoted county?)
    S->>D: SELECT / INSERT Customer (identity match: name + DOB + ZIP)
    S->>D: INSERT CustomerConsent (HEALTH_HISTORY)
    S->>D: INSERT CustomerCondition (DECLARED) [trigger trg_health_consent checks consent]
    S->>N: save file to lake bronze/ins_aps, extract conditions
    N->>D: INSERT Document, DocumentCondition, CustomerDocument
    S->>D: SELECT WritingNumber, License (licensed agent, NY business by NYC company)
    S->>D: INSERT PolicyApplication
    S->>D: SELECT evidence on file (DocumentCondition, CustomerCondition, 5-year look-back)
    alt referred (limits, declared or undisclosed conditions)
        S->>D: UPDATE state UW_REVIEW, INSERT WorkflowTask (UNDERWRITER), WorkflowEvent
    else straight-through
        S->>D: INSERT Binder, WorkflowEvent (APPROVED, BINDER_ISSUED), WorkflowTask (sign)
    end
    S-->>V: application
    V-->>C: "Sent to underwriter" or "Binder ready"
""", "sequence_pipeline_retrain": """sequenceDiagram
    autonumber
    participant T as Scheduler (Data Factory, nightly)
    participant P as riskengine.pipeline
    participant L as Data lake (ADLS)
    participant D as MySQL
    participant A as Actuary
    T->>P: POST /ops/run-pipeline/ (trigger SCHEDULE)
    P->>L: list bronze files, SHA-256
    P->>D: SELECT DataAsset URIs (catalog)
    P->>D: INSERT DataAsset (bronze), DataQualityResult x 7
    P->>L: write silver CSV + Parquet
    P->>D: bulk INSERT CountyMeasure (1,123 rows, 3 statements), AssetLineage
    P->>D: SELECT CountyMeasure (values_list) to gold snapshot, CALL sp_refresh_county_features
    P->>D: bulk INSERT DriftResult (PSI per input)
    P->>P: re-train ridge x 6, LOSO, fairness, gates
    P->>L: save joblib models, predictions, proposals
    P->>D: INSERT ModelVersion (CANDIDATE), bulk INSERT ModelFeature, ModelFairnessResult, CountyRiskScore, RateAdjustment (PROPOSED), CountyFactorDriver
    P->>D: INSERT WorkflowInstance (RATE_REVISION), WorkflowTask (ACTUARY)
    A->>D: approve: UPDATE RateAdjustment (set-based), ModelVersion, CALL sp_refresh_current_rate
"""}
    cfg = f"{OUT}/mmd.json"; pup = f"{OUT}/pup.json"
    json.dump({"theme": "neutral", "themeVariables": {"fontFamily": "Helvetica, Arial, sans-serif", "fontSize": "15px"}}, open(cfg, "w"))
    json.dump({"args": ["--no-sandbox"]}, open(pup, "w"))
    for name, m in seq.items():
        open(f"{OUT}/{name}.mmd", "w").write(m)
        subprocess.run(["mmdc", "-i", f"{OUT}/{name}.mmd", "-o", f"{OUT}/{name}.png", "-c", cfg, "-p", pup, "-s", "2", "-w", "1500", "-b", "white"], check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.remove(cfg); os.remove(pup)


N = 'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#666666", fillcolor="#FFFFFF", margin="0.12,0.06"];'
E = 'edge [color="#555555", arrowsize=0.7, fontname="Helvetica", fontsize=9];'


# ======================================================================= 6. conceptual business architecture (matrix SVG)
def business():
    W = 1800
    cols = [("Products", "Hospital indemnity + critical-illness\nrider; filed ratebook; business rules",
             "Product management, actuaries", "Ratebook by age band, benefit,\ntobacco; RatebookRate, BusinessRule", "Head office; state filings"),
            ("Sales", "Request, explain and accept a quote\n(UC-Q1, Q2, Q3)",
             "Customers, employers (worksite),\nlicensed agents", "Quote, QuoteRequest, explanation;\nRateAdjustment (approved)", "Web self-service, agent desktop,\nworksite enrolment"),
            ("New business", "Apply, underwrite, binder, pay,\nissue (UC-A1, A2, U1, B1, P1, I1)",
             "Applicants, agents, underwriters,\nphysicians, payment gateway", "PolicyApplication, Document, Binder,\nPaymentTransaction, Contract", "GA, AL, FL, NJ: Columbus Life (COL)\nNY: Columbus Life of New York (NYC)"),
            ("Service & billing", "Policy administration, premiums,\ncommission, production credit",
             "Policy administration, agents,\nsales hierarchy, billing", "Contract, ContractBenefit,\nContractPremium, ProductionCredit", "Monthly direct bill or bank draft;\npayroll for worksite accounts"),
            ("Risk management", "Data refresh, re-training,\nrate approval (UC-D1, D2, R1)",
             "Data stewards, actuaries, Model\nRisk Committee, public publishers", "CountyMeasure, ModelVersion,\nDriftResult, RateAdjustment", "376 counties; Azure (Sweden Central)\nlake + MySQL")]
    rows = [("WHAT (process)", 1), ("WHO (parties)", 2), ("DATA (main tables)", 3), ("WHERE (channel, location)", 4)]
    fills = {1: "#E3F2FD", 2: "#FFF6BF", 3: "#F3E5F5", 4: "#E8F5E9"}
    P, x0, cw, top = [], 190, (W - 210) / 5, 60
    # value-chain chevrons
    for i, c in enumerate(cols):
        x = x0 + i * cw
        pts = f"{x},{top} {x + cw - 22},{top} {x + cw},{top + 28} {x + cw - 22},{top + 56} {x},{top + 56} {x + 22},{top + 28}"
        col = "#57068C" if i != 4 else "#B26A00"
        P.append(f'<polygon points="{pts}" fill="{col}"/>')
        P.append(T(x + cw / 2 + 6, top + 28, c[0], 14, color="white", weight="bold"))
    P.append(T(100, top + 28, "VALUE CHAIN", 12, weight="bold", color=INK2))
    y = top + 70
    for label, k in rows:
        h = 78
        P.append(f'<rect x="20" y="{y}" width="{W - 40}" height="{h}" rx="8" fill="{fills[k]}" stroke="#bbb"/>')
        P.append(T(100, y + h / 2, label.replace(" (", "\n("), 11.5, weight="bold"))
        for i, c in enumerate(cols):
            x = x0 + i * cw
            P.append(f'<rect x="{x + 6}" y="{y + 8}" width="{cw - 12}" height="{h - 16}" rx="6" fill="white" stroke="#999"/>')
            P.append(T(x + cw / 2, y + h / 2, c[k], 10.5))
        y += h + 10
    P.append(T(W / 2, y + 14, "Risk management (orange) closes the loop: approved county factors flow back into Products and Sales; filed factors go to state regulators.", 11, color=INK2))
    P.append(T(W / 2, 28, "Conceptual business architecture: what the business does, who takes part, which data it uses and where", 17, weight="bold"))
    open(f"{OUT}/business_architecture_p4.svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{y + 34}" font-family="Helvetica, Arial, sans-serif"><rect width="100%" height="100%" fill="white"/>' + "".join(P) + "</svg>")
    png("business_architecture_p4", 1.3)


# ======================================================================= 7. data architecture
def data_arch():
    """Hand-placed SVG, portrait-friendly (three columns), so it prints upright and readable on a letter page."""
    W, H = 1000, 880
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" font-family="Helvetica, Arial, sans-serif">',
         '<defs><marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#444"/></marker>'
         '<marker id="o" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="#B26A00"/></marker></defs>',
         f'<rect width="{W}" height="{H}" fill="white"/>']
    def text(x, y, lines, size=15, anchor="middle", color="#111", weight="normal"):
        for i, l in enumerate(lines):
            o.append(f'<text x="{x}" y="{y + i * (size + 3)}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{html.escape(l)}</text>')
    def cluster(x, y, w, h, title, fill, stroke, tx=None, anchor="middle"):
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="12" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
        text(tx if tx is not None else x + w / 2, y + 22, [title], 15, anchor, stroke, "bold")
    def node(x, y, w, h, lines, fill="white"):
        o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="{fill}" stroke="#333" stroke-width="1.4"/>')
        text(x + w / 2, y + h / 2 - (len(lines) - 1) * 9 + 5, lines, 15)
    def arrow(pts, dashed=False, color="#444", width=1.6, marker="a"):
        d = " ".join(f"{'M' if i == 0 else 'L'}{x},{y}" for i, (x, y) in enumerate(pts))
        o.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{" stroke-dasharray=\"7,5\"" if dashed else ""} marker-end="url(#{marker})"/>')
    text(W / 2, 30, ["Data architecture: external risk data and internal business data kept apart, joined only through approved factors"], 17, weight="bold")
    C1, C2, C3, NW = 30, 340, 650, 260
    # sources
    cluster(20, 48, 470, 182, "EXTERNAL RISK DATA (public, county level)", "#E8F5E9", "#2E7D32")
    node(35, 84, 215, 56, ["CDC PLACES", "(BRFSS prevalence)"]); node(260, 84, 215, 56, ["County Health Rankings", "(+ March 2026 supplement)"])
    node(35, 156, 215, 56, ["HUD ZIP-county", "crosswalk"]); node(260, 156, 215, 56, ["PubMed metadata"])
    cluster(510, 48, 470, 182, "INTERNAL BUSINESS DATA (PHI / PII, consent)", "#FFEBEE", "#C62828")
    node(525, 84, 215, 56, ["Applications, declared", "conditions, consents"]); node(750, 84, 215, 56, ["Contracts, premiums,", "parties, commissions"])
    node(525, 156, 215, 56, ["Physician statements (text);", "coded feed with ICD-10"]); node(750, 156, 215, 56, ["Payments", "(tokens only)"])
    # lake
    cluster(20, 290, 900, 132, "DATA LAKE (ADLS Gen2)", "#F5F5F5", "#3949AB", tx=908, anchor="end")
    node(C1, 330, NW, 74, ["BRONZE", "raw, immutable,", "SHA-256 catalogued"], "#EFE6D8"); node(C2, 330, NW, 74, ["SILVER", "conformed long format,", "CSV + Parquet"], "#E0E0E0")
    node(C3, 330, NW, 74, ["GOLD", "feature snapshot, models", "(rate + text), proposals"], "#FFF3C4")
    arrow([(C1 + NW, 367), (C2, 367)]); text(315, 322, ["validate, conform"], 13)
    arrow([(C2 + NW, 367), (C3, 367)]); text(625, 322, ["latest period"], 13)
    arrow([(110, 230), (110, 330)]); text(118, 262, ["public releases"], 13, "start")
    arrow([(632, 212), (632, 270), (230, 270), (230, 330)], dashed=True); text(430, 264, ["ins_aps, ins_aps_coded (PHI)"], 13)
    # warehouse
    o.append('<rect x="20" y="470" width="900" height="392" rx="12" fill="#FFF8E1" stroke="#B26A00" stroke-width="2"/>')
    text(470, 854, ["OPERATIONAL WAREHOUSE (MySQL: Part III normalized + Part IV workflow)"], 15, color="#B26A00", weight="bold")
    node(C2, 512, NW, 70, ["CountyMeasure", "(+ History, partitioned)"]); node(C3, 512, NW, 70, ["ModelVersion: rate and", "text models; Feature,", "Fairness, DriftResult"])
    node(C1, 632, NW, 74, ["Document,", "DocumentCondition", "(ICD-10 labels, NLP tags)"]); node(C3, 632, NW, 70, ["RateAdjustment", "PROPOSED -> APPROVED"])
    node(C2, 762, NW, 70, ["Quote, QuoteRequest,", "PolicyApplication, Binder"]); node(C3, 762, NW, 70, ["Contract ...", "ProductionCredit"])
    arrow([(470, 404), (470, 512)]); text(478, 452, ["bulk load"], 13, "start")
    arrow([(780, 404), (780, 512)]); text(788, 452, ["re-train, gates"], 13, "start")
    arrow([(160, 404), (160, 632)], dashed=True); text(168, 440, ["NLP: dictionary +", "approved text model"], 13, "start")
    arrow([(C1 + NW, 650), (315, 650), (315, 607), (715, 607), (715, 582)], dashed=True); text(515, 600, ["ICD-10 labels re-train the text model"], 13)
    arrow([(780, 582), (780, 632)])
    arrow([(700, 702), (575, 762)], color="#B26A00", width=3, marker="o"); text(600, 718, ["county factor: the only link", "between external and internal"], 13, "end", "#B26A00", "bold")
    arrow([(200, 706), (C2, 790)], dashed=True); text(150, 772, ["non-disclosure", "check"], 13)
    arrow([(C2 + NW, 797), (C3, 797)]); text(625, 788, ["issue"], 13)
    arrow([(950, 230), (950, 797), (C3 + NW, 797)]); o.append('<text x="964" y="520" font-size="13" text-anchor="middle" fill="#111" transform="rotate(90 964 520)">applications, policies and payments written by the workflow app</text>')
    o.append("</svg>")
    open(f"{OUT}/data_architecture_p4.svg", "w").write("\n".join(o))
    png("data_architecture_p4", zoom=2.4)


# ======================================================================= 8. final reference architecture (layered SVG)
def reference():
    W = 1900
    bands = [
        ("VISION > PRINCIPLES > POLICIES > PROCESSES", "#FAFAFA", "#999999", [
            ("Vision", "Price chronic-disease risk fairly\nand explain every price", 0), ("Principles", "Data as an asset; one source of truth;\nprivacy by design; humans approve", 0),
            ("Policies", "Business rules as data; consent;\nPCI tokenization; model-risk gates", 1), ("Processes", "BPMN quote-to-policy and\nrate revision, run by the engine", 1)]),
        ("1. BUSINESS ARCHITECTURE (TOGAF) - value chain", "#FFF6BF", "#A88B00", [
            ("Products", "Hospital indemnity + critical-\nillness rider; ratebook", 1), ("Sales", "Quote, explain, accept\n(web, agent, worksite)", 1),
            ("New business", "Apply, underwrite, binder,\npay, issue", 1), ("Service & billing", "Contracts, premiums,\ncommission, production credit", 0),
            ("Risk management", "Data refresh, re-training,\nrate approval", 1)]),
        ("2. APPLICATION ARCHITECTURE", "#E3F2FD", "#1565C0", [
            ("Presentation", "Django templates, role\ndashboards, SVG charts", 1), ("Web framework", "Django views, auth, CSRF,\nsessions, admin", 1),
            ("Services", "quoting, policy, actuarial\n(one transaction each)", 1), ("Workflow engine", "Instances, role task queues,\ntransitions, audit trail", 1),
            ("Data-driven module", "riskengine: pipeline, DQ, drift,\nre-training (rate + text model), NLP", 1), ("ORM", "39 Part III tables mapped\n+ 13 new migrated tables", 1)]),
        ("3. INFORMATION ARCHITECTURE - pyramid of knowledge (DIKW)", "#F3E5F5", "#7B1FA2", [
            ("Data", "Bronze files: public releases,\nphysician statements", 0), ("Information", "Silver + warehouse: measures,\napplications, contracts", 0),
            ("Knowledge", "Predictions, factor drivers,\nNLP tags, drift, fairness", 1), ("Wisdom", "Approved factors, underwriting\ndecisions, explained prices", 1)]),
        ("4. TECHNOLOGY ARCHITECTURE - Microsoft Azure", "#E8F5E9", "#2E7D32", [
            ("App Service", "Linux, gunicorn,\nwhitenoise", 1), ("Data Factory schedule", "Nightly 02:15: pipeline\nand quote expiry", 1),
            ("Azure Database for MySQL", "Flexible Server 8.0,\nSweden Central", 0), ("ADLS Gen2", "bronze / silver / gold,\nParquet", 0),
            ("Synapse + Power BI", "Serverless SQL\non Parquet", 0), ("Key Vault + Entra ID", "Secrets, managed\nidentity", 0)]),
        ("5. MANAGEMENT, MONITORING AND BUILD", "#ECEFF1", "#455A64", [
            ("Monitoring", "PipelineRun, DriftResult,\nX-SQL-Queries header", 1), ("Testing", "39 automated tests +\nPlaywright end to end", 1),
            ("Build & release", "GitHub, Django migrations,\nreset_demo.sh", 1), ("Operations", "Azure Monitor /\nApplication Insights", 0)]),
        ("6. GOVERNANCE - cross-cutting", "#FFEBEE", "#C62828", [
            ("Data quality", "7 rules per release;\nblocking vs warning", 1), ("Lineage & lifecycle", "DataAsset, AssetLineage,\nhistory, archiving", 0),
            ("Loss / leakage prevention", "Consent trigger, tokens,\nroles, PHI in private lake", 1), ("Bias & fairness", "Calibration-gap gate;\nno protected attributes", 1),
            ("Accountability & transparency", "Named approvals, audit trail,\nprice explanations", 1)]),
    ]
    W = 1100                                   # narrow canvas: the figure prints at 6.5 in with about 6 pt text
    P, y = [], 56
    for title, fill, col, boxes in bands:
        n = len(boxes); cols = n if n <= 4 else 3; rows = -(-n // cols)
        BH = 34 + rows * 64 + (rows - 1) * 8
        P.append(f'<rect x="12" y="{y}" width="{W - 24}" height="{BH}" rx="12" fill="{fill}" stroke="{col}" stroke-width="1.6"/>')
        P.append(T(26, y + 17, title, 15, anchor="start", color=col, weight="bold"))
        bw = (W - 56 - (cols - 1) * 12) / cols
        for i, (h, body, new) in enumerate(boxes):
            r, c = divmod(i, cols)
            x, by = 28 + c * (bw + 12), y + 30 + r * 72
            P.append(f'<rect x="{x:.1f}" y="{by}" width="{bw:.1f}" height="64" rx="8" fill="white" stroke="{NEWC if new else "#777"}" stroke-width="{2.6 if new else 1}"/>')
            P.append(T(x + bw / 2, by + 16, h, 15, weight="bold"))
            P.append(T(x + bw / 2, by + 43, body, 14, color=INK2))
        y += BH + 10
    P.append(T(W / 2, 26, "End-to-end reference architecture, final version (orange border = delivered in Part IV)", 18, weight="bold"))
    open(f"{OUT}/Reference_Architecture_Final.svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{y + 6}" font-family="Helvetica, Arial, sans-serif"><rect width="100%" height="100%" fill="white"/>' + "".join(P) + "</svg>")
    png("Reference_Architecture_Final", 2.2)


# ======================================================================= 9. Azure deployment
def azure():
    src = r'''digraph Z { graph [rankdir=LR, fontname="Helvetica", fontsize=16, labelloc=t, label="Deployment on Azure (resource group rg-insedm-p2-swe, Sweden Central) - Part IV additions in orange", nodesep=0.3, ranksep=0.6, pad=0.25];
''' + N + E + r'''
u [label="Users (browser)\ncustomers, agents,\nunderwriters, actuaries,\nstewards", shape=box];
subgraph cluster_rg { label="rg-insedm-p2-swe"; style="rounded,filled"; fillcolor="#F5F9FF"; color="#1565C0"; fontsize=12;
  app [label="App Service plan B1 (Linux)\nWeb app: Django 5.2 + gunicorn\nmanage.py migrate / seed_part4", color="#B26A00", penwidth=2.2];
  job [label="Data Factory trigger nightly_0215\n(02:15 New York time)\nPOST /ops/run-pipeline/\n(token from Key Vault)", color="#B26A00", penwidth=2.2];
  db [label="Azure Database for MySQL\nFlexible Server 8.0\ninsurance_p3 (+ Part IV tables)", shape=cylinder, fillcolor="#FFF7E0"];
  kv [label="Key Vault\nmysql-admin-password\ndjango-secret-key\npipeline-token"]; lake [label="ADLS Gen2\ninsedmlakeveh5gs\nbronze / silver / gold"];
  adf [label="Data Factory\n(scheduled copy of\npublic releases)"]; syn [label="Synapse serverless\n(Parquet queries)"]; }
u -> app [label="HTTPS"]; app -> db [label="TLS 3306\nORM (PyMySQL)"]; job -> app [label="runs pipeline +\nquote expiry"]; job -> kv [style=dashed, label="managed identity"]; app -> lake [label="evidence uploads (PHI)"]; app -> kv [style=dashed, label="managed identity"];
adf -> lake; lake -> syn;
}'''
    dot("Azure_Deployment_P4", src)


# ======================================================================= 10. ERD of Part IV tables
def erd():
    def tbl(name, cols, new=True):
        rows = "".join(f'<tr><td align="left" port="{c.split()[0]}">{html.escape(c)}</td></tr>' for c in cols)
        col = "#B26A00" if new else "#555555"
        bg = "#FFF3E0" if new else "#EEEEEE"
        return f'{name} [shape=plain, label=<<table border="1" cellborder="0" cellspacing="0" cellpadding="3" color="{col}"><tr><td bgcolor="{bg}"><b>{name}</b></td></tr>{rows}</table>>];'
    nodes = [
        tbl("Quote", ["QuoteID PK", "CustomerID FK", "CountyFIPS FK", "RateAdjID FK", "QuotedModalPremium", "Status"], False),
        tbl("QuoteRequest", ["QuoteID PK FK", "workflow_id FK (1:1)", "AssociateID FK", "AccountID FK", "issue_age, coverage_start", "hosp_benefit, ci_amount, tobacco", "county_factor, total_modal_premium", "ModelID FK", "explanation JSON", "valid_until"]),
        tbl("PolicyApplication", ["id PK", "QuoteID FK (1:1)", "CustomerID FK", "AssociateID FK (writing agent)", "writing company / number / sit", "declared_conditions JSON", "uw_route, uw_reasons", "disclosure_findings JSON", "decision, decision_by, note", "exclusions, contract_number"]),
        tbl("Binder", ["binder_number PK", "application_id FK (1:1)", "valid_until, status", "signed_at, signed_name", "terms JSON"]),
        tbl("PaymentTransaction", ["id PK", "application_id FK", "amount, method", "payment_token, last4", "status, gateway_ref"]),
        tbl("WorkflowInstance", ["id PK", "process, business_key", "state", "started_at, ended_at", "context JSON"]),
        tbl("WorkflowTask", ["id PK", "instance_id FK", "activity, role, status", "assignee_id FK", "due_at, outcome, note"]),
        tbl("WorkflowEvent", ["id PK", "instance_id FK", "at, actor, event", "from_state, to_state", "detail JSON"]),
        tbl("BusinessRule", ["rule_code PK", "category, value", "owner, effective_from"]),
        tbl("RatebookRate", ["id PK", "SeriesName, PlanName", "age_min, age_max", "benefit_level, tobacco", "monthly_premium", "effective_date"]),
        tbl("PipelineRun", ["id PK", "trigger, status", "steps JSON, new_assets", "CandidateModelID FK"]),
        tbl("DriftResult", ["id PK", "run_id FK", "MeasureCode FK", "baseline / current mean", "changed_counties, psi, status"]),
        tbl("CountyFactorDriver", ["id PK", "ModelID FK", "CountyFIPS FK", "MeasureCode FK", "contribution, rank"]),
        tbl("AppUserProfile", ["id PK", "user_id FK (auth_user)", "role", "CustomerID / AssociateID"]),
        tbl("Customer", ["CustomerID PK"], False), tbl("Associate", ["AssociateID PK"], False), tbl("ModelVersion", ["ModelID PK"], False),
        tbl("Measure", ["MeasureCode PK"], False), tbl("GeoCounty", ["CountyFIPS PK"], False), tbl("Account", ["AccountID PK"], False),
        tbl("Contract", ["ContractNumber PK"], False), tbl("CustomerCondition", ["CustomerID, ConditionCode, Source PK", "(DECLARED rows from Part IV)"], False),
    ]
    edges = ["QuoteRequest -> Quote", "QuoteRequest -> WorkflowInstance", "QuoteRequest -> Associate", "QuoteRequest -> Account", "QuoteRequest -> ModelVersion",
             "PolicyApplication -> Quote", "PolicyApplication -> Customer", "PolicyApplication -> Associate", "Binder -> PolicyApplication",
             "PaymentTransaction -> PolicyApplication", "WorkflowTask -> WorkflowInstance", "WorkflowEvent -> WorkflowInstance", "PipelineRun -> ModelVersion",
             "DriftResult -> PipelineRun", "DriftResult -> Measure", "CountyFactorDriver -> ModelVersion", "CountyFactorDriver -> GeoCounty",
             "CountyFactorDriver -> Measure", "AppUserProfile -> Customer", "AppUserProfile -> Associate", "Quote -> Customer", "Quote -> GeoCounty",
             "CustomerCondition -> Customer"]
    src = ('digraph E { graph [rankdir=LR, fontname="Helvetica", fontsize=16, labelloc=t, label="Part IV tables (orange, Django migrations) and the Part III tables they reference (grey, managed=False)", nodesep=0.25, ranksep=0.8, pad=0.2];\n'
           'node [fontname="Helvetica", fontsize=10]; edge [color="#777777", arrowhead=crow, arrowtail=none, dir=back, arrowsize=0.8];\n'
           + "\n".join(nodes) + "\n" + "\n".join(f"{b.split(' -> ')[1]} -> {b.split(' -> ')[0]};" for b in edges) + "\n}")
    dot("ERD_part4_workflow", src, dpi=150)


if __name__ == "__main__":
    usecase_diagram(); bpmn_quote(); bpmn_rates(); states(); sequences(); business(); data_arch(); reference(); azure(); erd()
    print(sorted(f for f in os.listdir(OUT) if f.endswith(".png")))
