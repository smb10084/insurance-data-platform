"""Condition-from-text model: the ML model that is re-trained when the UNSTRUCTURED source changes.

Source: the coded APS feed (bronze/ins_aps_coded). Each delivery is a folder of physician statements plus codes.csv with
the ICD-10 codes sent for each statement. The codes are the labels; ChronicCondition.ICD10Range maps them to conditions.

Model: NegEx-style scoping (tokens after "denies", "no", "not" ... become neg_x; family-history sentences become fam_x;
lab values are binned, e.g. "bmi 43" -> bmi_ge30 bmi_ge40), then TF-IDF over 1-2 grams and one logistic regression per
condition. Predictions are stored as DocumentCondition rows with Method='NLP' beside the dictionary tags (Method='KEYWORD').

Re-training (check_and_retrain), all thresholds read from BusinessRule:
  trigger  new labelled statements since the champion was trained >= TEXT_RETRAIN_MIN_DOCS, or the champion's macro-F1
           on them fell more than TEXT_F1_DRIFT_MAX below its own test score
  gates    no regression on the frozen first-delivery test set (tolerance TEXT_F1_TOLERANCE), better than the champion
           on the new delivery's test set, every negation/experiencer check passes, recall >= TEXT_MIN_RECALL per condition
  approval CANDIDATE + TEXT_MODEL workflow task for the Chief Underwriter; the champion stays in force until approved
Test split: a statement is test data when the first byte of its SHA-256 mod 10 < 2, so the split never changes.
"""
import csv
import re
from datetime import date, datetime
from decimal import Decimal
from functools import lru_cache

import joblib
import numpy as np
from django.db import transaction
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import precision_recall_fscore_support

from core.models import ChronicCondition, Document, DocumentCondition, ModelVersion
from riskengine import lake, registry
from riskengine.nlp import extract

MODEL_NAME = "aps_condition_text"
ACTIVITY = "Review re-trained text model"
SOURCE, FOLDER = "INS_APS_CODE", "ins_aps_coded"
LABEL, PRED = "ICD10", "NLP"
CONDS = ["CANCER", "CARDIOVASCULAR", "CHRONIC_RESP", "DIABETES", "HYPERLIPIDEMIA", "OBESITY"]
PRE_NEG = r"\b(denies|deny|no|not|negative for|without|never|free of)\b"
POST_NEG = r"\b(ruled out|within normal limits|negative)\b"
FAMILY = r"\b(family history|father|mother|brother|sister|sibling|parent)\b"
BINS = [(r"\b(?:bmi|bmi of)\s+(\d+(?:\.\d+)?)", lambda v: ["bmi_ge30"] * (v >= 30) + ["bmi_ge40"] * (v >= 40) or ["bmi_normal"]),
        (r"\b(?:hba1c|a1c)\s+(\d+(?:\.\d+)?)", lambda v: ["a1c_high"] if v >= 6.5 else ["a1c_normal"]),
        (r"\bldl\s+(\d+)", lambda v: ["ldl_high"] if v >= 160 else ["ldl_normal"]),
        (r"\bfev1\s+(\d+)", lambda v: ["fev1_low"] if v < 80 else ["fev1_normal"]),
        (r"\bef\s+(\d+)", lambda v: ["ef_low"] if v <= 40 else ["ef_normal"])]
# hand-written checks a candidate must get right (negation, family history, look-alike words)
CHECKS = [("Denies chest pain.", set()), ("No history of diabetes.", set()), ("Mother had breast cancer at 60.", set()),
          ("Family history of type 2 diabetes.", set()), ("Not on statin therapy.", set()), ("COPD ruled out by spirometry.", set()),
          ("Results consistent with normal sinus rhythm.", set()), ("BMI 23, normal weight.", set()),
          ("Type 2 diabetes on metformin.", {"DIABETES"}), ("Prior myocardial infarction in 2019.", {"CARDIOVASCULAR"}),
          ("BMI 36 at today's visit.", {"OBESITY"}), ("Asthma, uses albuterol inhaler.", {"CHRONIC_RESP"}),
          ("Hyperlipidemia on atorvastatin.", {"HYPERLIPIDEMIA"}), ("Completed chemotherapy for lymphoma.", {"CANCER"}),
          ("Denies chest pain. Type 2 diabetes on metformin.", {"DIABETES"})]


# ---------------------------------------------------------------- features
def tokens(text):
    out = []
    for sent in re.split(r"[.;\n]", text.lower()):
        if not sent.strip() or sent.startswith("synthetic attending") or sent.startswith("plan:"):
            continue
        extra = [tag for pat, f in BINS for m in re.finditer(pat, sent) for tag in f(float(m.group(1)))]
        words = re.findall(r"[a-z][a-z0-9/]*|\d+", sent)
        if re.search(FAMILY, sent):
            out += ["fam_" + w for w in words + extra]
            continue
        post = re.search(POST_NEG, sent)
        m = re.search(PRE_NEG, sent)
        start = len(re.findall(r"[a-z][a-z0-9/]*|\d+", sent[:m.end()])) if m else None
        if post and not m:
            out += ["neg_" + w for w in words + extra]
            continue
        for i, w in enumerate(words):
            out.append("neg_" + w if start is not None and i >= start else w)
        out += ["neg_" + t for t in extra] if start is not None else extra
    return " ".join(out)


def fit(texts, labels):
    vec = TfidfVectorizer(tokenizer=str.split, token_pattern=None, lowercase=False, ngram_range=(1, 2), sublinear_tf=True)
    X = vec.fit_transform([tokens(t) for t in texts])
    clf = {}
    for c in CONDS:
        y = np.array([c in l for l in labels])
        clf[c] = LogisticRegression(C=10, class_weight="balanced", max_iter=3000).fit(X, y) if 0 < y.sum() < len(y) else bool(y[0])
    return {"vec": vec, "clf": clf}


def predict(model, texts):
    X = model["vec"].transform([tokens(t) for t in texts])
    cols = {c: (m.predict_proba(X)[:, 1] if hasattr(m, "predict_proba") else np.full(X.shape[0], float(m))) for c, m in model["clf"].items()}
    return [{c: float(cols[c][i]) for c in CONDS} for i in range(X.shape[0])]


def predicted_sets(model, texts):
    return [{c for c, p in row.items() if p >= 0.5} for row in predict(model, texts)]


def dictionary_sets(texts):
    return [{c for c, neg in extract(t).items() if not neg} for t in texts]


def scores(pred, labels):
    y = np.array([[c in l for c in CONDS] for l in labels]); p = np.array([[c in s for c in CONDS] for s in pred])
    pr, rc, f1, _ = precision_recall_fscore_support(y, p, average=None, zero_division=1.0)   # a condition absent from labels and predictions counts as correct
    return {"macro_f1": round(float(f1.mean()), 4), "n": len(labels),
            "per_condition": {c: {"precision": round(float(pr[i]), 3), "recall": round(float(rc[i]), 3), "f1": round(float(f1[i]), 3)}
                              for i, c in enumerate(CONDS)}}


CHECK_WRAP = "Applicant: check case, age 50. Reason for visit: insurance medical examination.\nBlood pressure 118/76. {}\nPlan: follow up in 12 months.\n"


def checks_passed(model):
    """Names of the hand-written checks the model gets wrong (each check sentence is placed in an ordinary statement)."""
    got = predicted_sets(model, [CHECK_WRAP.format(t) for t, _ in CHECKS])
    return [t for (t, want), g in zip(CHECKS, got) if g != want]


# ---------------------------------------------------------------- corpus in the catalog
def icd_map():
    out = []
    for c in ChronicCondition.objects.exclude(icd10_range=None):
        lo, _, hi = c.icd10_range.partition("-")
        out.append((c.condition_code, lo, hi or lo))
    return out


def conditions_for(codes, ranges):
    key = lambda s: (s[0], int(s[1:3]))           # "C34" -> ("C", 34); ranges such as C00-D49 span letters
    found = set()
    for code in codes:
        k = code.strip().upper().split(".")[0]
        if len(k) < 3 or not k[1:3].isdigit():
            continue
        for cond, lo, hi in ranges:
            if key(lo) <= key(k) <= key(hi):
                found.add(cond)
    return found


def is_test(sha):
    return int(sha[:2], 16) % 10 < 2


@transaction.atomic
def ingest_coded(ingest, paths, actor):
    """Catalog one coded delivery: Document rows, ICD-10 labels (Method ICD10) and dictionary tags (Method KEYWORD)."""
    folder = paths[0].parent
    codes = {r["file"]: r["icd10_codes"].split(";") if r["icd10_codes"] else [] for r in csv.DictReader(open(folder / "codes.csv"))}
    asset = registry.register_asset(SOURCE, "BRONZE", folder, "TXT", len(paths))
    ranges, docs, texts = icd_map(), [], []
    for p in paths:
        text, sha = p.read_text(errors="ignore"), lake.sha256(p)
        docs.append(Document(doc_type="APS", asset=asset, storage_uri=lake.uri_for(p), mime_type="text/plain", content_sha256=sha,
                             document_date=date.fromisoformat(ingest), classification="PHI",
                             metadata={"synthetic": True, "feed": FOLDER, "ingested_by": actor, "icd10": codes.get(p.name, []),
                                       "split": "test" if is_test(sha) else "train"}))
        texts.append(text)
    Document.objects.bulk_create(docs, batch_size=500)
    if docs and docs[0].pk is None:                           # MySQL 8 does not return keys from a multi-row INSERT (MariaDB does)
        ids = dict(Document.objects.filter(storage_uri__in=[d.storage_uri for d in docs]).values_list("storage_uri", "document_id"))
        for d in docs:
            d.pk = ids[d.storage_uri]
    rows = []
    for doc, p, text in zip(docs, paths, texts):
        rows += [DocumentCondition(document=doc, condition_id=c, method=LABEL, negated=False, confidence=Decimal("1.000"))
                 for c in sorted(conditions_for(codes.get(p.name, []), ranges))]
        rows += [DocumentCondition(document=doc, condition_id=c, method="KEYWORD", negated=neg, confidence=Decimal("0.850" if not neg else "0.700"))
                 for c, neg in sorted(extract(text).items())]
    n = len(docs)
    DocumentCondition.objects.bulk_create(rows, batch_size=1000)
    return n, f"{n} coded statements catalogued from {FOLDER}/ingest_date={ingest}; ICD-10 codes stored as labels"


def corpus(until=None, since=None):
    """[(document_date, split, text, label set)] of the coded feed, oldest first."""
    qs = Document.objects.filter(metadata__feed=FOLDER).order_by("document_date", "document_id")
    if until:
        qs = qs.filter(document_date__lte=until)
    if since:
        qs = qs.filter(document_date__gt=since)
    labels = {}
    for d, c in DocumentCondition.objects.filter(document__in=qs, method=LABEL).values_list("document_id", "condition_id"):
        labels.setdefault(d, set()).add(c)
    return [(d.document_date, d.metadata.get("split"), lake.path_for(d.storage_uri).read_text(errors="ignore"), labels.get(d.document_id, set()))
            for d in qs]


# ---------------------------------------------------------------- registry
def champion():
    qs = ModelVersion.objects.filter(model_name=MODEL_NAME)
    return qs.filter(status="APPROVED").order_by("-model_id").first()


def artifact(version):
    return lake.ensure("gold", "models") / f"{MODEL_NAME}_v{version.replace('.', '_')}.joblib"


@lru_cache(maxsize=4)
def _load(model_id, version):
    return joblib.load(artifact(version))


def load(mv):
    return _load(mv.model_id, mv.version)


def evaluate(model, docs):
    first = min(d for d, *_ in docs)
    frozen = [(t, l) for d, s, t, l in docs if s == "test" and d == first]
    latest = max(d for d, *_ in docs)
    new = [(t, l) for d, s, t, l in docs if s == "test" and d == latest and d != first]
    alltest = [(t, l) for d, s, t, l in docs if s == "test"]
    out = {"frozen_test": scores(predicted_sets(model, [t for t, _ in frozen]), [l for _, l in frozen])}
    if new:
        out["new_delivery_test"] = scores(predicted_sets(model, [t for t, _ in new]), [l for _, l in new])
    out["all_test"] = scores(predicted_sets(model, [t for t, _ in alltest]), [l for _, l in alltest])
    out["dictionary_all_test"] = scores(dictionary_sets([t for t, _ in alltest]), [l for _, l in alltest])
    out["dictionary_macro_f1"] = {k: scores(dictionary_sets([t for t, _ in v]), [l for _, l in v])["macro_f1"]
                                  for k, v in (("frozen_test", frozen), ("new_delivery_test", new), ("all_test", alltest)) if v}
    out["checks_failed"] = checks_passed(model)
    return out


@transaction.atomic
def register(model, version, metrics, status, training_asset):
    joblib.dump(model | {"version": version, "conditions": CONDS}, artifact(version))
    return ModelVersion.objects.create(model_name=MODEL_NAME, version=version, training_asset=training_asset, status=status, metrics=metrics,
                                       algorithm="TF-IDF 1-2 grams, NegEx scoping, logistic regression per condition",
                                       trained_at=datetime.now().replace(microsecond=0))


def train_version(through, version, status, base=None, note=""):
    docs = corpus(until=through)
    train = [(t, l) for d, s, t, l in docs if s == "train"]
    model = fit([t for t, _ in train], [l for _, l in train])
    ev = evaluate(model, docs)
    asset = Document.objects.filter(metadata__feed=FOLDER, document_date=through).select_related("asset").first().asset
    m = {"trained_through": str(through), "train_docs": len(train), "test_docs": ev["all_test"]["n"],
         "vocabulary": len(model["vec"].vocabulary_), "evaluation": ev, "champion": str(base) if base else None, "note": note}
    return model, m, asset


def rule(code, default):
    from workflow.models import BusinessRule
    r = BusinessRule.objects.filter(rule_code=code).first()
    return float(r.value) if r else default


def check_and_retrain(actor="scheduler"):
    """Run after a coded delivery is catalogued. Returns ((status, model or None, summary), step detail)."""
    champ = champion()
    latest = Document.objects.filter(metadata__feed=FOLDER).order_by("-document_date").values_list("document_date", flat=True).first()
    if champ is None:        # first delivery: train and approve the initial version (seed)
        model, m, asset = train_version(latest, "1.0", "APPROVED", note="Initial version trained on the first coded delivery.")
        mv = register(model, "1.0", m, "APPROVED", asset)
        return ("APPROVED", mv, f"{mv} trained on {m['train_docs']} statements"), f"{mv}: macro-F1 {m['evaluation']['all_test']['macro_f1']}"
    since = date.fromisoformat(champ.metrics["trained_through"])
    new = corpus(since=since)
    if not new:
        return ("NO_CHANGE", None, "no new coded statements"), "no new coded statements since the champion was trained"
    cm = load(champ)
    mon = scores(predicted_sets(cm, [t for *_, t, _ in new]), [l for *_, l in new])
    base = champ.metrics["evaluation"]["frozen_test"]["macro_f1"]
    min_docs, drift_max = rule("TEXT_RETRAIN_MIN_DOCS", 40), rule("TEXT_F1_DRIFT_MAX", 0.05)
    reasons = ([f"{len(new)} new labelled statements (rule: {min_docs:.0f})"] if len(new) >= min_docs else []) + \
              ([f"champion macro-F1 on them {mon['macro_f1']:.3f} vs {base:.3f} at training (rule: drop > {drift_max})"]
               if base - mon["macro_f1"] > drift_max else [])
    monitor = f"champion {champ} on {len(new)} new statements: macro-F1 {mon['macro_f1']:.3f} (at training {base:.3f})"
    if not reasons:
        return ("NO_CHANGE", None, monitor + "; no re-training rule met"), monitor
    version = f"{max(int(float(v)) for v in ModelVersion.objects.filter(model_name=MODEL_NAME).values_list('version', flat=True)) + 1}.0"
    latest_new = max(d for d, *_ in new)
    model, m, asset = train_version(latest_new, version, "CANDIDATE", base=champ, note="Re-trained because " + " and ".join(reasons) + ".")
    ce = evaluate(cm, corpus(until=latest_new))
    tol, min_rec = rule("TEXT_F1_TOLERANCE", 0.02), rule("TEXT_MIN_RECALL", 0.85)
    ev = m["evaluation"]
    gates = [
        {"gate": "no_regression_frozen_test", "passed": ev["frozen_test"]["macro_f1"] >= ce["frozen_test"]["macro_f1"] - tol,
         "detail": f"{ev['frozen_test']['macro_f1']:.3f} vs champion {ce['frozen_test']['macro_f1']:.3f} (tolerance {tol})"},
        {"gate": "better_on_new_delivery", "passed": ev["new_delivery_test"]["macro_f1"] >= ce["new_delivery_test"]["macro_f1"],
         "detail": f"{ev['new_delivery_test']['macro_f1']:.3f} vs champion {ce['new_delivery_test']['macro_f1']:.3f}"},
        {"gate": "negation_and_family_checks", "passed": not ev["checks_failed"],
         "detail": f"{len(CHECKS) - len(ev['checks_failed'])}/{len(CHECKS)} passed" + (f"; failed: {ev['checks_failed']}" if ev["checks_failed"] else "")},
        {"gate": "min_recall_per_condition", "passed": min(v["recall"] for v in ev["all_test"]["per_condition"].values()) >= min_rec,
         "detail": f"lowest recall {min(v['recall'] for v in ev['all_test']['per_condition'].values()):.3f} (rule {min_rec})"},
    ]
    ok = all(g["passed"] for g in gates)
    m |= {"gates": gates, "champion_evaluation": ce, "monitoring": mon, "trigger": reasons}
    mv = register(model, version, m, "CANDIDATE" if ok else "REJECTED", asset)
    if not ok:
        return ("REJECTED", mv, f"{mv} failed {[g['gate'] for g in gates if not g['passed']]}; {champ} stays in force"), monitor
    from workflow.services import engine
    inst = engine.start("TEXT_MODEL", f"MODEL-{mv.model_id}", "PROPOSED", actor, model_id=mv.model_id, version=version, champion=champ.version,
                        trigger=reasons)
    engine.add_task(inst, ACTIVITY, "UNDERWRITER", link=f"/underwriting/text-model/{mv.model_id}/",
                    due_days=10, note=f"v{version} re-trained on the new coded delivery; all gates passed.")
    return ("CANDIDATE", mv, f"{mv} re-trained ({'; '.join(reasons)}); all gates passed; waiting for Chief Underwriter approval"), monitor


@transaction.atomic
def approve(mv, user, note=""):
    from workflow.services import engine
    from workflow.models import WorkflowInstance
    old = list(ModelVersion.objects.filter(model_name=MODEL_NAME, status="APPROVED").exclude(pk=mv.pk))
    ModelVersion.objects.filter(pk__in=[o.pk for o in old]).update(status="RETIRED")
    ModelVersion.objects.filter(pk=mv.pk).update(status="APPROVED", metrics=mv.metrics | {"approved_by": user.username, "approved_at": str(date.today()),
                                                                                          "approval_note": note})
    inst = WorkflowInstance.objects.filter(process="TEXT_MODEL", business_key=f"MODEL-{mv.model_id}").first()
    if inst:
        engine.move(inst, "APPROVED", user.username, event="APPROVE", note=note, retired=[str(o) for o in old])
        engine.complete_tasks(inst, ACTIVITY, user, "APPROVED", note)
    return old


@transaction.atomic
def reject(mv, user, note=""):
    from workflow.services import engine
    from workflow.models import WorkflowInstance
    ModelVersion.objects.filter(pk=mv.pk).update(status="REJECTED", metrics=mv.metrics | {"rejected_by": user.username, "rejection_note": note})
    inst = WorkflowInstance.objects.filter(process="TEXT_MODEL", business_key=f"MODEL-{mv.model_id}").first()
    if inst:
        engine.move(inst, "REJECTED", user.username, event="REJECT", note=note)
        engine.complete_tasks(inst, ACTIVITY, user, "REJECTED", note)


def tag(doc, text):
    """Production use: the approved text model tags a newly ingested statement (Method NLP)."""
    champ = champion()
    if not champ:
        return []
    probs = predict(load(champ), [text])[0]
    rows = [DocumentCondition(document=doc, condition_id=c, method=PRED, negated=False, confidence=Decimal(str(round(p, 3))))
            for c, p in probs.items() if p >= 0.5]
    DocumentCondition.objects.bulk_create(rows)
    return [r.condition_id for r in rows]
