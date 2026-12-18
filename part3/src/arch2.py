import subprocess, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")

def render(name, src, dpi=160):
    open(f"{OUT}/{name}.dot", "w").write(src)
    for f in ("png", "pdf", "svg"):
        subprocess.run(["dot", f"-T{f}", f"-Gdpi={dpi}" if f == "png" else "-Gdpi=72", f"{OUT}/{name}.dot", "-o", f"{OUT}/{name}.{f}"], check=True, stderr=subprocess.DEVNULL)

N = 'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#666666", fillcolor="#FFFFFF", margin="0.12,0.06"];'
ref = r"""digraph R { graph [rankdir=TB, fontname="Helvetica", fontsize=19, labelloc=t, label="End-to-End Reference Architecture - Insurance Hybrid Data Platform", nodesep=0.25, ranksep=0.35, pad=0.25, newrank=true];
""" + N + r"""
edge [color="#555555", arrowsize=0.7, fontname="Helvetica", fontsize=9];
subgraph cluster_b { label="1. BUSINESS - why: IHI Triple Aim (better care, healthier population, lower per-capita cost)"; style="rounded,filled"; fillcolor="#FFF6BF"; color="#A88B00"; fontsize=13;
  {rank=same; b1 [label="Quote &\nunderwrite"]; b2 [label="Rate & product design\n(Ratebook)"]; b3 [label="Claims &\ncare management"]; b4 [label="Wellness &\nprevention"]; b5 [label="Sales, commissions\n& contests"];} }
subgraph cluster_a { label="2. APPLICATION - how it is used"; style="rounded,filled"; fillcolor="#E3F2FD"; color="#1565C0"; fontsize=13;
  {rank=same; a1 [label="Agent / customer portal\nrequest-a-quote app (Part IV)"]; a2 [label="Pricing & quote API"]; a3 [label="Policy admin / billing\n(ODS-backed)"]; a4 [label="Underwriter workbench\n(documents + NLP tags)"]; a5 [label="Risk analytics & ML\n(model registry)"]; a6 [label="BI dashboards\n(data marts)"];} }
subgraph cluster_k { label="3. PYRAMID OF KNOWLEDGE (DIKW) - what we know"; style="rounded,filled"; fillcolor="#F3E5F5"; color="#7B1FA2"; fontsize=13;
  {rank=same; k1 [label="DATA\nbronze: raw CDC, CHR, PubMed,\nphysician statements, wearable JSON", fillcolor="#F8F0FB"];
  k2 [label="INFORMATION\nsilver + relational ODS: conformed\nmeasures, customers, contracts", fillcolor="#F1E4F8"];
  k3 [label="KNOWLEDGE\ngold: county features,\nrisk index, NLP conditions", fillcolor="#E9D5F3"];
  k4 [label="WISDOM\napproved rate factors, underwriting\ndecisions, product changes", fillcolor="#DDBFEE"];} }
subgraph cluster_i { label="4. INFRASTRUCTURE - Microsoft Azure"; style="rounded,filled"; fillcolor="#E8F5E9"; color="#2E7D32"; fontsize=13;
  {rank=same; i3 [label="Data Factory\n(ingest, orchestrate)"]; i1 [label="Data Lake Storage Gen2\n(bronze/silver/gold)"]; i4 [label="Synapse serverless SQL\n/ Databricks"]; i5 [label="Azure ML +\nAI Language (Health)"]; i2 [label="Azure Database for MySQL\nFlexible Server (TDS/ODS)"]; i6 [label="App Service +\nAPI Management"];} }
subgraph cluster_g { label="5. GOVERNANCE - cross-cutting (applies to every layer)"; style="rounded,filled"; fillcolor="#FFEBEE"; color="#C62828"; fontsize=13;
  {rank=same; g1 [label="Microsoft Purview\ncatalog, classification, lineage"]; g2 [label="Data quality rules\n& data stewards"]; g3 [label="Security & privacy\nEntra ID, Key Vault, private\nendpoints, HIPAA, consent"]; g4 [label="Model risk & fairness\nhuman approval, bounded factors,\nno protected attributes"]; g5 [label="Retention standards\n(Part I) & lifecycle"];} }
b1 -> a1; b2 -> a5 [dir=back, color="#7B1FA2", label="rate factors"]; a1 -> a2; a2 -> a3; a4 -> a3; a5 -> a2;
k1 -> k2 -> k3 -> k4 [weight=20]; a5 -> k3 [dir=both, style=dashed, constraint=false];
k1 -> i1 [style=dashed]; k2 -> i2 [style=dashed, constraint=false]; i3 -> i1 -> i4 -> i5 -> i2 -> i6;
i2 -> g3 [style=invis]; b3 -> a4 [style=invis]; a1 -> k1 [style=invis]; k4 -> i6 [style=invis];
}"""
render("Reference_Architecture", ref)

flow = r'''digraph F { graph [rankdir=LR, fontname="Helvetica", fontsize=18, labelloc=t, label="Data Flow - How Data Lake Insights Feed the Enterprise Data Architecture (Azure)", nodesep=0.25, ranksep=0.55, pad=0.25];
''' + N + r'''
edge [color="#555555", arrowsize=0.7, fontname="Helvetica", fontsize=9];
subgraph cluster_src { label="Sources"; style="rounded,dashed"; color="#888888"; fontsize=12;
  s1 [label="CDC PLACES\n(API, annual)", fillcolor="#E8F5E9"]; s2 [label="County Health Rankings\n(CSV, annual)", fillcolor="#E8F5E9"]; s3 [label="PubMed E-utilities\n(API, monthly)", fillcolor="#E8F5E9"];
  s4 [label="HUD ZIP-County\n(API, annual)", fillcolor="#E8F5E9"]; s5 [label="Physician statements\n(PDF/text, daily) - PHI", fillcolor="#FFEBEE"]; s6 [label="Wearables (JSON)\nconsented - PHI", fillcolor="#FFEBEE"];
  s7 [label="Part I legacy systems\n(GroupMaster, Flex, agent)", fillcolor="#FFF6BF"]; }
adf [label="Azure Data Factory\npipelines + triggers", fillcolor="#E3F2FD"];
subgraph cluster_lake { label="ADLS Gen2 data lake  (abfss://<zone>@insdatalake)"; style="rounded,filled"; fillcolor="#F5F5F5"; color="#3949AB"; fontsize=12;
  br [label="bronze/\nraw, immutable,\npartitioned by ingest_date", fillcolor="#EFE6D8"]; sv [label="silver/\nconformed long measures,\nliterature, NLP tags,\nweekly wearable factors", fillcolor="#E0E0E0"]; gd [label="gold/\ncounty features,\nrisk index v1.0,\nrate-factor proposals", fillcolor="#FFF3C4"]; }
nlp [label="AI Language - Text Analytics\nfor Health (NLP, negation)", fillcolor="#E3F2FD"]; ml [label="Azure ML\nrisk model + registry", fillcolor="#E3F2FD"];
mysql [label="Azure Database for MySQL\nhybrid logical schema (49 tables)\nDataAsset / Document = URIs into lake\nCountyMeasure, CountyRiskScore,\nRateAdjustment, Quote", shape=cylinder, fillcolor="#FFF7E0", color="#A88B00", penwidth=2];
act [label="Actuary approval\n(human in the loop)", shape=box, style="rounded,filled,dashed", fillcolor="#FFFFFF"];
api [label="Pricing / quote API", fillcolor="#E3F2FD"]; app [label="Request-a-quote app\n(Part IV)", fillcolor="#E3F2FD"]; bi [label="Power BI / data marts", fillcolor="#E3F2FD"];
pv [label="Microsoft Purview\ncatalog + lineage + classification", shape=box, style="rounded,filled", fillcolor="#FFEBEE", color="#C62828"];
{s1 s2 s3 s4 s5 s6} -> adf; adf -> br; s7 -> mysql [label="ETL (Part I)"];
br -> sv [label="clean, conform"]; sv -> gd [label="features, index"]; br -> nlp [style=dashed]; nlp -> sv [style=dashed];
gd -> ml; ml -> mysql [label="scores, proposals"]; mysql -> act [dir=both, label="APPROVED"]; mysql -> api -> app; mysql -> bi; gd -> bi [style=dashed, label="Synapse serverless"];
pv -> br [style=dotted, arrowhead=none, color="#C62828"]; pv -> mysql [style=dotted, arrowhead=none, color="#C62828"];
}'''
render("Data_Flow_Azure", flow)
print("ok")
