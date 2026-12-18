"""Part III section 2.2: business use cases and processes of the quote-and-policy workflow application.
Outputs (usecases/out/): UML use case diagram (Graphviz), BPMN 2.0 process with lanes (SVG -> PNG), UML sequence diagram of
'request a quote' against the physical schema (Mermaid), and usecases.json (the use case catalogue used in the report)."""
import os, json, subprocess, html

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
INK, INK2, LINE, LANE_A, LANE_B, TASK, ACC = "#0b0b0b", "#52514e", "#52514e", "#f6f5f1", "#fcfcfb", "#ffffff", "#2a78d6"

USECASES = [
 dict(id="UC1", name="Request a quote", actors="Customer or prospect (primary); Insurance agent", trigger="Customer opens the app or the agent starts a quote",
      flow="Enter ZIP, date of birth and plan; system resolves the rating county, reads the factor in force, computes the premium and explains its drivers; quote saved as OFFERED for 30 days.",
      data="ZipCounty, v_customer_county, mv_current_rate, mv_county_features, ProductPlan, Quote", rules="Factor bounded 0.90-1.10 and APPROVED; quote stores the price offered (legal offer)."),
 dict(id="UC2", name="Explain and compare plans", actors="Customer; Insurance agent", trigger="Extends UC1 when the customer asks why the price differs",
      flow="Show the base premium, the geographic factor and the county risk drivers behind it; compare plans of the same series.",
      data="mv_county_features, CountyRiskScore, ModelFeature", rules="Only area-level data is shown; no other person's data (fairness, privacy)."),
 dict(id="UC3", name="Apply for a policy", actors="Customer (primary); Insurance agent", trigger="Customer accepts an OFFERED quote",
      flow="Capture owner, insured, payer and beneficiaries; choose billing mode and method; record consents; quote becomes ACCEPTED.",
      data="Customer, ContractingPartyInRole, BenefitForBenefitingParty, CustomerConsent, Quote", rules="Exactly one OWNER; health data only with HEALTH_HISTORY consent."),
 dict(id="UC4", name="Provide health evidence", actors="Customer; Attending physician (external)", trigger="Included by UC5 when the plan or amount requires evidence",
      flow="Upload or request a physician statement; NLP tags the conditions (with negation); the document stays in the lake, the database stores the URI.",
      data="Document, CustomerDocument, DocumentCondition, CustomerCondition", rules="PHI classification; consent trigger; document hash recorded."),
 dict(id="UC5", name="Underwrite the application", actors="Underwriter (primary); Risk model (supporting)", trigger="Application submitted",
      flow="Apply underwriting rules, read the NLP tags and county risk, decide approve, rate-up or decline; the model informs, the underwriter decides.",
      data="Document, DocumentCondition, CountyRiskScore, CustomerCondition", rules="Human decision is recorded; protected attributes are never model inputs."),
 dict(id="UC6", name="Issue the policy", actors="Policy administration (system); Insurance agent", trigger="Application approved",
      flow="Create the contract, base benefit, premiums, commission terms and production credit; credit the selling district.",
      data="Contract, ContractBenefit, ContractPremium, BenefitCommission, BenefitProductionUnit, ProductionCredit, Premium_MgmtContract", rules="Contract line = series line (N1); base benefit plan = contract plan (O6)."),
 dict(id="UC7", name="Pay the first premium", actors="Customer; Payment gateway (external)", trigger="Included by UC6",
      flow="Tokenize the card or bank account with the gateway; store only the token; schedule billing in the contract's mode.",
      data="Contract (PaymentToken, BillingMode, BillingMethod)", rules="PCI-DSS: no card numbers in the database."),
 dict(id="UC8", name="Approve geographic rate factors", actors="Actuary (primary); Risk model (supporting)", trigger="Monthly, after the model scores the counties",
      flow="Review model v2 proposals and the fairness audit; approve or reject each factor; approved factors refresh mv_current_rate and price new quotes.",
      data="RateAdjustment, ModelVersion, ModelFairnessResult, mv_current_rate", rules="APPROVED needs a named approver; factors bounded; model must be APPROVED before its factors are used."),
]
json.dump(USECASES, open(os.path.join(OUT, "usecases.json"), "w"), indent=1)

# ---------------------------------------------------------------- 1. UML use case diagram (hand-placed SVG)
def uc_svg():
    W, H = 1500, 780
    P = []
    def t(x, y, s, size=12, color="#0b0b0b", anchor="middle", weight="normal"):
        lines = s.split("\n")
        return "".join(f'<text x="{x}" y="{y + i * (size + 3)}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{html.escape(l)}</text>' for i, l in enumerate(lines))
    UCP = {"UC1": (560, 130), "UC2": (560, 250), "UC3": (560, 380), "UC4": (560, 510), "UC7": (560, 650),
           "UC8": (950, 130), "UC5": (950, 430), "UC6": (950, 570)}
    RX, RY = 150, 36
    ACT = {"customer": (130, 330, "Customer /\nprospect"), "agent": (130, 130, "Insurance\nagent"), "physician": (130, 540, "Attending\nphysician"),
           "actuary": (1370, 70, "Actuary"), "model": (1370, 270, "Risk model\n(scheduled service)"), "underwriter": (1370, 440, "Underwriter"),
           "policyadmin": (1370, 590, "Policy\nadministration"), "gateway": (1370, 710, "Payment gateway\n(external)")}
    def edge_pt(uc, tx, ty):   # point on the ellipse toward (tx, ty)
        import math
        x, y = UCP[uc]; a = math.atan2(ty - y, tx - x)
        k = 1 / math.sqrt((math.cos(a) / RX) ** 2 + (math.sin(a) / RY) ** 2)
        return x + k * math.cos(a), y + k * math.sin(a)
    P.append(f'<rect x="340" y="60" width="800" height="680" rx="16" fill="#fbfcfe" stroke="#2a78d6" stroke-width="1.6"/>')
    P.append(t(740, 88, "Quote and Policy Application (system boundary)", 15, "#2a78d6", weight="bold"))
    for a, ucs in {"customer": ["UC1", "UC3", "UC4", "UC7"], "agent": ["UC1", "UC2", "UC3"], "physician": ["UC4"],
                   "actuary": ["UC8"], "model": ["UC8", "UC5"], "underwriter": ["UC5"], "policyadmin": ["UC6"], "gateway": ["UC7"]}.items():
        ax, ay, _ = ACT[a]; side = 40 if ax < 700 else -40
        for u in ucs:
            ex, ey = edge_pt(u, ax + side, ay)
            P.append(f'<line x1="{ax + side}" y1="{ay}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="#52514e" stroke-width="1.3"/>')
    def dashed(a, b, label, lx, ly):
        ax, ay = UCP[b]; bx, by = UCP[a]
        x1, y1 = edge_pt(a, ax, ay); x2, y2 = edge_pt(b, bx, by)
        P.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="#52514e" stroke-width="1.2" stroke-dasharray="6 4" marker-end="url(#o)"/>')
        P.append(t(lx, ly, label, 11, "#52514e"))
    dashed("UC2", "UC1", "\u00abextend\u00bb", 610, 195)
    dashed("UC5", "UC4", "\u00abinclude\u00bb", 780, 455)
    dashed("UC6", "UC7", "\u00abinclude\u00bb", 790, 640)
    dashed("UC8", "UC1", "feeds approved prices", 755, 112)
    dashed("UC3", "UC5", "precedes", 770, 392)
    for u in USECASES:
        x, y = UCP[u["id"]]
        P.append(f'<ellipse cx="{x}" cy="{y}" rx="{RX}" ry="{RY}" fill="#f3f7fd" stroke="#52514e" stroke-width="1.4"/>')
        P.append(t(x, y - 4, u["id"], 12, weight="bold")); P.append(t(x, y + 13, u["name"], 12))
    for k, (x, y, lbl) in ACT.items():
        P.append(f'<circle cx="{x}" cy="{y - 30}" r="10" fill="white" stroke="#0b0b0b" stroke-width="1.5"/>'
                 f'<line x1="{x}" y1="{y - 20}" x2="{x}" y2="{y + 8}" stroke="#0b0b0b" stroke-width="1.5"/>'
                 f'<line x1="{x - 16}" y1="{y - 10}" x2="{x + 16}" y2="{y - 10}" stroke="#0b0b0b" stroke-width="1.5"/>'
                 f'<line x1="{x}" y1="{y + 8}" x2="{x - 12}" y2="{y + 28}" stroke="#0b0b0b" stroke-width="1.5"/>'
                 f'<line x1="{x}" y1="{y + 8}" x2="{x + 12}" y2="{y + 28}" stroke="#0b0b0b" stroke-width="1.5"/>')
        P.append(t(x, y + 46, lbl, 12))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" font-family="Helvetica, Arial, sans-serif"><defs>'
           f'<marker id="o" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8" fill="none" stroke="#52514e"/></marker></defs>'
           f'<rect width="100%" height="100%" fill="white"/>' + "".join(P) + "</svg>")
    open(os.path.join(OUT, "usecase_diagram.svg"), "w").write(svg)
    subprocess.run(["rsvg-convert", "-z", "1.5", "-o", os.path.join(OUT, "usecase_diagram.png"), os.path.join(OUT, "usecase_diagram.svg")], check=True)
uc_svg()
for f in ("usecase_diagram.dot", "usecase_diagram.pdf"):
    if os.path.exists(os.path.join(OUT, f)): os.remove(os.path.join(OUT, f))

# ---------------------------------------------------------------- 2. BPMN 2.0 process (hand-placed SVG)
LANES = ["Customer", "Quote app", "Pricing service", "Underwriting", "Policy admin and billing", "Actuarial and analytics"]
LH, LX, W = 118, 120, 2100
cy = lambda i: 30 + LH * i + LH / 2
S = []
def text(x, y, s, size=11, anchor="middle", color=INK, weight="normal", lh=13):
    lines = s.split("\n")
    y0 = y - (len(lines) - 1) * lh / 2
    return "".join(f'<text x="{x}" y="{y0 + i * lh + size * 0.35}" font-size="{size}" text-anchor="{anchor}" fill="{color}" font-weight="{weight}">{html.escape(t)}</text>' for i, t in enumerate(lines))
NODES = {}
def task(k, x, lane, label, data=None):
    y = cy(lane); w, h = 150, 72
    NODES[k] = (x, y, w / 2, h / 2)
    S.append(f'<rect x="{x - w / 2}" y="{y - h / 2}" width="{w}" height="{h}" rx="10" fill="{TASK}" stroke="{LINE}" stroke-width="1.4"/>')
    S.append(text(x, y - (7 if data else 0), label, 11))
    if data: S.append(text(x, y + 24, data, 8.5, color=ACC))
def gateway(k, x, lane, label, dx=0):
    y = cy(lane); r = 24
    NODES[k] = (x, y, r, r)
    S.append(f'<polygon points="{x},{y - r} {x + r},{y} {x},{y + r} {x - r},{y}" fill="{TASK}" stroke="{LINE}" stroke-width="1.4"/>')
    S.append(f'<text x="{x}" y="{y + 6}" font-size="16" text-anchor="middle" fill="{INK}">×</text>')
    S.append(text(x + dx, y - r - 11, label, 10, color=INK2))
def event(k, x, lane, kind, label):
    y = cy(lane); r = 17
    NODES[k] = (x, y, r, r)
    sw = {"start": 1.5, "end": 4, "timer": 1.5}[kind]
    S.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{TASK}" stroke="{LINE}" stroke-width="{sw}"/>')
    if kind == "timer":
        S.append(f'<circle cx="{x}" cy="{y}" r="{r - 4}" fill="none" stroke="{LINE}" stroke-width="1"/><line x1="{x}" y1="{y}" x2="{x}" y2="{y - 8}" stroke="{LINE}"/><line x1="{x}" y1="{y}" x2="{x + 6}" y2="{y}" stroke="{LINE}"/>')
    S.append(text(x, y + r + 16, label, 9.5, color=INK2))
def port(k, side):
    x, y, hw, hh = NODES[k]
    return {"r": (x + hw, y), "l": (x - hw, y), "t": (x, y - hh), "b": (x, y + hh)}[side]
def flow(a, sa, b, sb, label=None, dashed=False, via=None, lx=None, ly=None):
    p1, p2 = port(a, sa), port(b, sb)
    pts = [p1] + (via or ([] if (p1[0] == p2[0] or p1[1] == p2[1]) else [(p1[0], p2[1])] if sa in "tb" else [(p2[0], p1[1])])) + [p2]
    d = " ".join(f"{x},{y}" for x, y in pts)
    S.append(f'<polyline points="{d}" fill="none" stroke="{LINE}" stroke-width="1.3" {"stroke-dasharray=\"6 4\"" if dashed else ""} marker-end="url(#{"open" if dashed else "arr"})"/>')
    if label:
        mx, my = (lx, ly) if lx else ((pts[0][0] + pts[1][0]) / 2, (pts[0][1] + pts[1][1]) / 2 - 7)
        S.append(text(mx, my, label, 9.5, color=INK2))

for i, ln in enumerate(LANES):
    S.append(f'<rect x="10" y="{30 + LH * i}" width="{W - 20}" height="{LH}" fill="{LANE_A if i % 2 == 0 else LANE_B}" stroke="#c3c2b7"/>')
    S.append(f'<rect x="10" y="{30 + LH * i}" width="{LX - 10}" height="{LH}" fill="#ecebe5" stroke="#c3c2b7"/>')
    S.append(text(65, cy(i), ln.replace(" and ", "\nand ").replace("Policy admin", "Policy\nadmin").replace("Pricing service", "Pricing\nservice").replace("Quote app", "Quote\napp"), 11, weight="bold"))
S.append(text(W / 2, 16, "Quote-to-policy process (BPMN 2.0) - Columbus Life & Accident, Part III", 13, weight="bold"))

event("s1", 175, 0, "start", "Needs coverage")
task("t1", 300, 0, "Enter ZIP, date of\nbirth and plan")
task("t2", 470, 1, "Resolve rating county\nfrom ZIP", "ZipCounty / v_customer_county")
task("t3", 640, 2, "Read factor in force\nfor plan and county", "mv_current_rate (PK lookup)")
task("t4", 810, 1, "Compute premium,\nexplain drivers", "mv_county_features")
task("t5", 980, 1, "Save quote\n(OFFERED, 30 days)", "INSERT Quote")
task("t6", 1150, 0, "Review quote")
gateway("g1", 1300, 0, "Accept?")
event("e1", 1300, 1, "end", "Quote expires\n(archived after 1 year)")
task("t7", 1450, 0, "Apply: parties,\nbeneficiaries, consents")
task("t8", 1620, 1, "Record application\nand consents", "CustomerConsent, Quote ACCEPTED")
gateway("g2", 1780, 1, "Evidence needed?")
task("t9", 1780, 3, "Request APS; NLP tags\nconditions", "Document, DocumentCondition")
task("t10", 1950, 3, "Underwrite: rules +\nrisk score; decide", "CountyRiskScore")
gateway("g3", 1950, 4, "Approved?", dx=48)
task("t11", 1780, 4, "Issue contract,\ncommission, credit", "Contract, BenefitCommission...")
task("t12", 1610, 4, "Collect first premium\n(payment token)", "Contract.PaymentToken")
event("e3", 1470, 4, "end", "Policy in force")
event("e2", 2060, 4, "end", "Declined,\nnotified")
event("s2", 175, 5, "timer", "Monthly")
task("t13", 330, 5, "Score counties with\nmodel v2", "CountyRiskScore, ModelFeature")
task("t14", 510, 5, "Review proposals and\nfairness audit", "ModelFairnessResult")
task("t15", 690, 5, "Approve factors\n(named actuary)", "RateAdjustment APPROVED")

flow("s1", "r", "t1", "l"); flow("t1", "r", "t2", "t", via=[(470, cy(0))])
flow("t2", "r", "t3", "t", via=[(640, cy(1))]); flow("t3", "r", "t4", "b", via=[(810, cy(2))])
flow("t4", "r", "t5", "l"); flow("t5", "r", "t6", "b", via=[(1150, cy(1))])
flow("t6", "r", "g1", "l"); flow("g1", "b", "e1", "t", "No", lx=1316, ly=cy(0) + 40)
flow("g1", "r", "t7", "l", "Yes"); flow("t7", "r", "t8", "t", via=[(1620, cy(0))])
flow("t8", "r", "g2", "l"); flow("g2", "b", "t9", "t", "Yes", lx=1796, ly=cy(2))
flow("g2", "r", "t10", "t", "No", via=[(1950, cy(1))], lx=1880, ly=cy(1) - 8)
flow("t9", "r", "t10", "l"); flow("t10", "b", "g3", "t")
flow("g3", "l", "t11", "r", "Yes"); flow("g3", "r", "e2", "l", "No")
flow("t11", "l", "t12", "r"); flow("t12", "l", "e3", "r")
flow("s2", "r", "t13", "l"); flow("t13", "r", "t14", "l"); flow("t14", "r", "t15", "l")
flow("t15", "t", "t3", "b", "refresh mv_current_rate", dashed=True, via=[(690, cy(3)), (640, cy(3))], lx=760, ly=cy(3) - 8)

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{30 + LH * len(LANES) + 20}" font-family="Helvetica, Arial, sans-serif">'
       f'<defs><marker id="arr" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8 z" fill="{LINE}"/></marker>'
       f'<marker id="open" markerWidth="10" markerHeight="8" refX="9" refY="4" orient="auto"><path d="M0,0 L10,4 L0,8" fill="none" stroke="{LINE}"/></marker></defs>'
       f'<rect width="100%" height="100%" fill="white"/>' + "".join(S) + "</svg>")
open(os.path.join(OUT, "bpmn_quote_to_policy.svg"), "w").write(svg)
subprocess.run(["rsvg-convert", "-z", "1.6", "-o", os.path.join(OUT, "bpmn_quote_to_policy.png"), os.path.join(OUT, "bpmn_quote_to_policy.svg")], check=True)

# ---------------------------------------------------------------- 3. UML sequence diagram (Mermaid)
mmd = """sequenceDiagram
    autonumber
    actor C as Customer
    participant A as Quote app (App Service)
    participant D as Azure Database for MySQL
    C->>A: Request quote (ZIP 31904, DOB, plan HEALTH / HOSP-BASE)
    A->>D: SELECT CountyFIPS FROM v_customer_county / ZipCounty (PK lookup)
    D-->>A: 13215 (Muscogee, GA)
    A->>D: SELECT RateAdjID, Factor FROM mv_current_rate WHERE plan and county (PK lookup)
    D-->>A: RateAdjID, Factor
    A->>D: SELECT drivers FROM mv_county_features WHERE CountyFIPS (PK lookup)
    D-->>A: smoking, inactivity, age 65+ ...
    A->>A: premium = base x factor
    A->>D: INSERT INTO Quote (OFFERED, QuotedModalPremium, RateAdjID)
    D-->>A: QuoteID
    A-->>C: Premium, factor and the county drivers behind it
    Note over D: Nightly: refresh mv_current_rate<br/>Monthly: move old quotes to QuoteArchive
"""
open(os.path.join(OUT, "sequence_request_quote.mmd"), "w").write(mmd)
cfg = os.path.join(OUT, "mmd_config.json")
json.dump({"theme": "neutral", "themeVariables": {"fontFamily": "Helvetica, Arial, sans-serif", "fontSize": "15px"}}, open(cfg, "w"))
pup = os.path.join(OUT, "puppeteer.json"); json.dump({"args": ["--no-sandbox"]}, open(pup, "w"))
subprocess.run(["mmdc", "-i", os.path.join(OUT, "sequence_request_quote.mmd"), "-o", os.path.join(OUT, "sequence_request_quote.png"), "-c", cfg, "-p", pup, "-s", "2", "-b", "white"],
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
os.remove(cfg); os.remove(pup)
print("use cases:", len(USECASES), "| diagrams:", sorted(f for f in os.listdir(OUT) if f.endswith(".png")))
