"""Editable ERD for diagrams.net (draw.io): one swimlane per table, crow's-foot edges, layout taken from Graphviz."""
import json, subprocess, os, html
from model import E, REL, AREAS, pk

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
lay = json.loads(subprocess.run(["dot", "-Tjson", f"{OUT}/ERD_logical_full.dot"], capture_output=True, text=True, check=True).stdout)
bb = [float(x) for x in lay["bb"].split(",")]
pos = {}
for o in lay["objects"]:
    if "pos" in o and o.get("name") in E:
        x, y = [float(v) for v in o["pos"].split(",")]
        pos[o["name"]] = (x, bb[3] - y)

S, ROW, HEAD, WID = 1.45, 18, 26, 250
cells, nid = [], [10]
def new_id():
    nid[0] += 1; return f"c{nid[0]}"
ids = {}
for name, e in E.items():
    _, fill, bord, _ = AREAS[e["area"]]
    h = HEAD + ROW * len(e["attrs"]) + 6
    x, y = pos[name]; x, y = x * S - WID / 2, y * S - h / 2
    rid = new_id(); ids[name] = rid
    rounded = "rounded=1;arcSize=8;" if e["kind"] in ("Weak", "Associative") else ""
    cells.append(f'<mxCell id="{rid}" value="{name}" style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize={HEAD};horizontalStack=0;resizeParent=1;collapsible=0;{rounded}fillColor={bord};fontColor=#FFFFFF;swimlaneFillColor={fill};strokeColor={bord};" vertex="1" parent="1"><mxGeometry x="{x:.0f}" y="{y:.0f}" width="{WID}" height="{h}" as="geometry"/></mxCell>')
    yy = HEAD
    keys = [a for a in e["attrs"] if a[3] in ("PK", "PFK")]
    for i, a in enumerate(e["attrs"]):
        tag = {"PK": " (PK)", "PFK": " (PK, FK)", "FK": " (FK)", "AK": " (AK)"}.get(a[3], "")
        style = "text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=6;fontSize=11;"
        if a[3] in ("PK", "PFK"): style += "fontStyle=4;"
        if a[3] == "D": style += "fontStyle=2;"
        if i == len(keys) - 1: style += "strokeColor=" + bord + ";"  # separator under the key
        cells.append(f'<mxCell id="{new_id()}" value="{html.escape(a[0] + tag + "  : " + a[1])}" style="{style}" vertex="1" parent="{rid}"><mxGeometry y="{yy}" width="{WID}" height="{ROW}" as="geometry"/></mxCell>')
        yy += ROW
arr = {"1": "ERmandOne", "0..1": "ERzeroToOne", "1..n": "ERoneToMany", "0..n": "ERzeroToMany"}
for r in REL:
    p, c = [s.strip() for s in r["card"].split(":")]
    st = f"edgeStyle=entityRelationEdgeStyle;rounded=0;html=1;startArrow={arr[p]};endArrow={arr[c]};startFill=0;endFill=0;fontSize=9;" + ("" if r["ident"] else "dashed=1;")
    cells.append(f'<mxCell id="{new_id()}" value="{r["verb"]}" style="{st}" edge="1" parent="1" source="{ids[r["parent"]]}" target="{ids[r["child"]]}"><mxGeometry relative="1" as="geometry"/></mxCell>')

xml = ('<mxfile host="app.diagrams.net"><diagram name="Insurance EDM - Logical ERD"><mxGraphModel grid="1" gridSize="10" page="0"><root>'
       '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells) + "</root></mxGraphModel></diagram></mxfile>")
open(f"{OUT}/insurance_edm_ERD.drawio", "w").write(xml)
print("drawio:", len(E), "tables,", len(REL), "edges")
