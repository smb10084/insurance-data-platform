"""Clinical NLP on unstructured evidence (attending physician statements, underwriting notes).

Same transparent method as Part II (src/lake.py): dictionary matching per chronic condition, a NegEx-style negation
window, and a ConText experiencer rule (family history is not the applicant's own condition). Every extracted tag
keeps its method and confidence, so an underwriter can see why the system flagged it.
"""
import re

METHOD = "KEYWORD"
LEX = {"CARDIOVASCULAR": r"coronary|heart disease|chest pain|cardiovascular|hypertension|myocardial|angina|stent",
       "DIABETES": r"diabetes|metformin|prediabet|insulin|a1c",
       "CANCER": r"cancer|malignan|carcinoma|tumou?r|chemotherapy",
       "HYPERLIPIDEMIA": r"hyperlipidemia|ldl|cholesterol|lipids|statin",
       "OBESITY": r"obesity|bmi 3\d|bmi of 3\d",
       "CHRONIC_RESP": r"copd|asthma|shortness of breath|spirometry|inhaler"}
NEG = r"\b(denies|no|negative for|ruled out|no history of|no evidence of|without)\b[^.\n]{0,40}$"
LEX = {c: rf"\b(?:{p})" for c, p in LEX.items()}     # word start: "stent" must not match inside "consistent"
EXPERIENCER = r"family history|father|mother|sibling|brother|sister"


def extract(text):
    """{condition: negated} for every condition mentioned; a positive mention wins over a negated one."""
    out = {}
    for sent in re.split(r"[.\n;]", text.lower()):
        if re.search(EXPERIENCER, sent):
            continue
        for cond, pat in LEX.items():
            for m in re.finditer(pat, sent):
                negated = bool(re.search(NEG, sent[:m.start()])) or bool(re.search(r"ruled out", sent[m.end():]))
                prev = out.get(cond)
                if prev is None or (prev and not negated):
                    out[cond] = negated
    return out


def confidence(negated):
    return 0.70 if negated else 0.85
