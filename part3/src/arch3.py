"""Part III architecture diagrams (Graphviz): the refined end-to-end reference architecture (Part II layers + what Part III adds)
and the machine-learning lifecycle / Big Data flow on Azure (batch and streaming). NEW marks Part III additions."""
import subprocess, os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)

def render(name, src, dpi=160):
    open(f"{OUT}/{name}.dot", "w").write(src)
    for f in ("png", "pdf", "svg"):
        subprocess.run(["dot", f"-T{f}", f"-Gdpi={dpi}" if f == "png" else "-Gdpi=72", f"{OUT}/{name}.dot", "-o", f"{OUT}/{name}.{f}"], check=True, stderr=subprocess.DEVNULL)

N = 'node [shape=box, style="rounded,filled", fontname="Helvetica", fontsize=11, color="#666666", fillcolor="#FFFFFF", margin="0.12,0.06"];'
NEW = 'color="#B26A00", penwidth=2.2'
ref = r"""digraph R { graph [rankdir=TB, fontname="Helvetica", fontsize=19, labelloc=t, label="End-to-End Reference Architecture - Part III (orange border = added in Part III)", nodesep=0.25, ranksep=0.35, pad=0.25, newrank=true];
""" + N + r"""
edge [color="#555555", arrowsize=0.7, fontname="Helvetica", fontsize=9];
subgraph cluster_b { label="1. BUSINESS - IHI Triple Aim: better care, healthier population, lower per-capita cost"; style="rounded,filled"; fillcolor="#FFF6BF"; color="#A88B00"; fontsize=13;
  {rank=same; b1 [label="Quote, apply,\nunderwrite, issue"]; b2 [label="Rate revisions\n(geographic factors)", """ + NEW + r"""]; b3 [label="New product:\nwellness rider", """ + NEW + r"""]; b4 [label="Care management\n(excess-risk counties)", """ + NEW + r"""]; b5 [label="Sales, commissions\n& production credit"];} }
subgraph cluster_a { label="2. APPLICATION"; style="rounded,filled"; fillcolor="#E3F2FD"; color="#1565C0"; fontsize=13;
  {rank=same; a1 [label="Quote & policy app\n(UC1-UC7, BPMN)", """ + NEW + r"""]; a2 [label="Pricing API\nreads mv_current_rate", """ + NEW + r"""]; a3 [label="Policy admin / billing\nnormalized contract tables"]; a4 [label="Underwriter workbench\n(documents + NLP tags)"]; a5 [label="Actuarial review\n(UC8, fairness audit)", """ + NEW + r"""];} }
subgraph cluster_k { label="3. PYRAMID OF KNOWLEDGE (DIKW)"; style="rounded,filled"; fillcolor="#F3E5F5"; color="#7B1FA2"; fontsize=13;
  {rank=same; k1 [label="DATA\nbronze: raw files", fillcolor="#F8F0FB"];
  k2 [label="INFORMATION\nsilver + Parquet zone,\nnormalized ODS", fillcolor="#F1E4F8"];
  k3 [label="KNOWLEDGE\nmodel v2.0 predictions,\nresiduals, drivers", fillcolor="#E9D5F3", """ + NEW + r"""];
  k4 [label="WISDOM\napproved factors, wellness\nand care decisions", fillcolor="#DDBFEE"];} }
subgraph cluster_i { label="4. INFRASTRUCTURE - Microsoft Azure"; style="rounded,filled"; fillcolor="#E8F5E9"; color="#2E7D32"; fontsize=13;
  {rank=same; i3 [label="Data Factory\n+ Event Hubs (stream)", """ + NEW + r"""]; i1 [label="ADLS Gen2\nCSV + partitioned Parquet", """ + NEW + r"""]; i4 [label="Synapse serverless SQL\n(query lake in place)", """ + NEW + r"""]; i5 [label="Azure ML\n(train, registry, jobs)", """ + NEW + r"""]; i2 [label="Azure Database for MySQL\nphysical design: indexes,\npartitions, summary tables, events", """ + NEW + r"""]; i6 [label="App Service +\nPower BI"];} }
subgraph cluster_g { label="5. GOVERNANCE - cross-cutting"; style="rounded,filled"; fillcolor="#FFEBEE"; color="#C62828"; fontsize=13;
  {rank=same; g1 [label="Catalog & lineage\nDataAsset, AssetLineage, Purview"]; g2 [label="Data quality rules\n(per zone, per model output)"]; g3 [label="Security & privacy\nEntra ID, Key Vault, consent triggers"]; g4 [label="Model risk & fairness\nModelFeature, ModelFairnessResult,\nCANDIDATE -> APPROVED", """ + NEW + r"""];} }
b1 -> a1; b2 -> a5 [dir=back, color="#7B1FA2", label="approved factors"]; b4 -> k3 [dir=back, style=dashed, color="#7B1FA2", label="residuals"]; a1 -> a2; a2 -> a3; a4 -> a3; a5 -> a2;
k1 -> k2 -> k3 -> k4 [weight=20];
i3 -> i1 -> i4 -> i5 -> i2 -> i6;
i2 -> g3 [style=invis]; b3 -> a4 [style=invis]; a1 -> k1 [style=invis]; k4 -> i6 [style=invis];
}"""
render("Reference_Architecture_P3", ref)

flow = r'''digraph F { graph [rankdir=LR, fontname="Helvetica", fontsize=18, labelloc=t, label="Machine-Learning Lifecycle and Big Data Flow on Azure (Part III)", nodesep=0.28, ranksep=0.5, pad=0.25];
''' + N + r'''
edge [color="#555555", arrowsize=0.7, fontname="Helvetica", fontsize=9];
subgraph cluster_in { label="Ingest"; style="rounded,dashed"; color="#888888"; fontsize=12;
  s1 [label="CDC PLACES, CHR\n(batch, annual)", fillcolor="#E8F5E9"]; s2 [label="Wearables (JSON)\nconsented - PHI", fillcolor="#FFEBEE"];
  adf [label="Data Factory\nscheduled pipelines", fillcolor="#E3F2FD"]; eh [label="Event Hubs ->\nStream Analytics\n(weekly factors, design)", fillcolor="#E3F2FD", ''' + NEW + r''']; }
subgraph cluster_lake { label="ADLS Gen2 lake"; style="rounded,filled"; fillcolor="#F5F5F5"; color="#3949AB"; fontsize=12;
  br [label="bronze\nraw, immutable", fillcolor="#EFE6D8"]; sv [label="silver\nconformed CSV +\nParquet (state, year)", fillcolor="#E0E0E0", ''' + NEW + r''']; gd [label="gold\nfeatures, predictions\n(Parquet), models", fillcolor="#FFF3C4", ''' + NEW + r''']; }
subgraph cluster_ml { label="Model lifecycle (ml/train3.py; Azure ML job in production)"; style="rounded,filled"; fillcolor="#FFF8E1"; color="#B26A00"; fontsize=12;
  f1 [label="1 Clean & select\nmissing values, VIF,\nPCA (6 of 15 comps)"]; f2 [label="2 Train 5 algorithms\nx 6 conditions"]; f3 [label="3 Validate\n5-fold + leave-one-\nstate-out; fairness"]; f4 [label="4 Register v2.0\nCANDIDATE\n(ModelVersion,\nModelFeature)"]; }
syn [label="Synapse serverless SQL\nextract, filter, analyze\nParquet in place", fillcolor="#E3F2FD", ''' + NEW + r'''];
mysql [label="Azure Database for MySQL\nCountyRiskScore, RateAdjustment,\nModelFairnessResult\n-> events refresh mv_current_rate", shape=cylinder, fillcolor="#FFF7E0", color="#A88B00", penwidth=2];
act [label="Actuary approves\n(named, bounded 0.90-1.10)", style="rounded,filled,dashed"];
app [label="Quote app\n(PK lookup, explain drivers)", fillcolor="#E3F2FD"]; bi [label="Power BI / Synapse charts", fillcolor="#E3F2FD"];
mon [label="Monitor: residual drift,\nyearly retrain with new\nPLACES release", style="rounded,filled,dashed", fillcolor="#FFFFFF", ''' + NEW + r'''];
s1 -> adf -> br; s2 -> eh -> br; br -> sv -> gd; gd -> f1 -> f2 -> f3 -> f4; f4 -> mysql [label="scores, proposals"];
mysql -> act [dir=both, label="APPROVED"]; mysql -> app; sv -> syn; gd -> syn; syn -> bi; mysql -> mon [style=dashed]; mon -> f1 [style=dashed, constraint=false, label="retrain"];
}'''
render("ML_Lifecycle_Azure", flow)
print("ok")
