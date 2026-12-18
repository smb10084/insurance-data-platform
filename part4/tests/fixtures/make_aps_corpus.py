"""Generate the SYNTHETIC coded attending-physician-statement (APS) feed used to train and re-train the text model.

Every file is synthetic and says so in its first line: no real person, no real medical record. Each statement comes with
the ICD-10 diagnosis codes a claims/EHR vendor would send with it (codes.csv), which are the training labels.

Two batches are written to part4/data_release/aps_coded/:
  ingest_date=2026-11-18  1,000 statements, the initial corpus (vocabulary in use in 2026)
  ingest_date=2026-12-13  300 statements, a later monthly delivery. Half of its positive mentions use newer wording
                           (GLP-1 / SGLT2 drugs, HFrEF, HbA1c, BMI 40+, newer inhalers and oncology drugs) that the
                           first model never saw. This is the change in the unstructured source that triggers re-training.
Run:  python3 part4/tests/fixtures/make_aps_corpus.py
"""
import csv
import random
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data_release" / "aps_coded"
CONDS = ["CARDIOVASCULAR", "DIABETES", "CANCER", "HYPERLIPIDEMIA", "OBESITY", "CHRONIC_RESP"]
ICD = {"CARDIOVASCULAR": ["I25.10", "I10", "I48.91", "I21.9", "I50.22"], "DIABETES": ["E11.9", "E11.65", "E10.9"],
       "CANCER": ["C50.911", "C61", "C43.59", "C85.90", "C25.0", "C34.90"], "HYPERLIPIDEMIA": ["E78.5", "E78.00", "E78.01"],
       "OBESITY": ["E66.01", "E66.9"], "CHRONIC_RESP": ["J44.9", "J45.909", "J43.9"]}
ICD_OTHER = ["Z00.00", "M54.50", "K21.9", "G47.33", "F41.1"]          # unrelated codes: back pain, reflux, sleep apnea, anxiety

POS_2026 = {
    "CARDIOVASCULAR": ["History of coronary artery disease, stable on aspirin", "Hypertension controlled on lisinopril 10 mg",
                       "Prior myocardial infarction in {y}", "Status post stent placement to the LAD in {y}",
                       "Angina on exertion, managed with nitroglycerin", "Atrial fibrillation on apixaban", "Underwent CABG in {y}"],
    "DIABETES": ["Type 2 diabetes mellitus on metformin 1000 mg twice daily", "A1c {a1c}% at last visit", "Insulin dependent since {y}",
                 "Diabetes managed with glipizide", "Diabetic peripheral neuropathy noted on exam"],
    "CANCER": ["Breast carcinoma treated with lumpectomy in {y}", "Completed chemotherapy for lymphoma in {y}",
               "Prostate cancer under active surveillance", "Melanoma excised from the back in {y}", "Remains on tamoxifen after breast surgery"],
    "HYPERLIPIDEMIA": ["Hyperlipidemia on atorvastatin 40 mg", "LDL {ldl} mg/dL on last panel", "Elevated cholesterol, started rosuvastatin",
                       "Mixed dyslipidemia managed with diet and statin"],
    "OBESITY": ["BMI {bmi3} at today's visit", "Class II obesity, counselled on weight loss", "Obesity with BMI of {bmi3}"],
    "CHRONIC_RESP": ["COPD on tiotropium inhaler", "Asthma, uses albuterol inhaler as needed", "Spirometry shows FEV1 {fev}% predicted",
                     "Emphysema seen on chest CT", "Chronic obstructive pulmonary disease, former smoker"],
}
POS_NEW = {   # wording that appears only from the December delivery on
    "CARDIOVASCULAR": ["Heart failure with reduced ejection fraction, on sacubitril/valsartan", "TAVR performed in {y}", "HFrEF with EF {ef}%"],
    "DIABETES": ["Started tirzepatide (Mounjaro) for glycemic control", "HbA1c {a1c}% on empagliflozin", "Jardiance added for blood sugar control",
                 "Continuous glucose monitor in use, on Mounjaro"],
    "CANCER": ["Receiving pembrolizumab (Keytruda) for lung adenocarcinoma", "Status post Whipple procedure for pancreatic adenocarcinoma"],
    "HYPERLIPIDEMIA": ["On evolocumab (Repatha) for familial hypercholesterolemia", "Inclisiran injections twice yearly"],
    "OBESITY": ["BMI {bmi4}, referred for bariatric surgery", "On Wegovy (semaglutide) for weight management", "Severe obesity, BMI {bmi4}"],
    "CHRONIC_RESP": ["Maintained on Trelegy Ellipta", "FEV1/FVC ratio 0.{r} confirming fixed airflow obstruction"],
}
NEG = {
    "CARDIOVASCULAR": ["Denies chest pain or palpitations", "No history of coronary disease", "Stent not indicated at this time"],
    "DIABETES": ["No history of diabetes", "Fasting glucose normal, not diabetic", "Denies diabetes or insulin use"],
    "CANCER": ["Biopsy negative for malignancy", "No personal history of cancer"],
    "HYPERLIPIDEMIA": ["Not on statin therapy", "Cholesterol within normal limits"],
    "OBESITY": ["BMI {bmi2}, normal weight", "No obesity"],
    "CHRONIC_RESP": ["COPD ruled out by spirometry", "Denies asthma or inhaler use", "Lungs clear, no shortness of breath"],
}
FAM = {"CARDIOVASCULAR": "Father had a myocardial infarction at {age}", "DIABETES": "Family history of type 2 diabetes",
       "CANCER": "Mother had breast cancer at {age}", "HYPERLIPIDEMIA": "Family history of high cholesterol",
       "OBESITY": "Sister has obesity", "CHRONIC_RESP": "Brother has asthma"}
NEUTRAL = ["Lungs clear to auscultation", "ECG consistent with normal sinus rhythm", "Blood pressure 118/76", "Non-smoker",
           "Exercises three times weekly", "Takes a daily multivitamin", "Mild seasonal allergies", "Reports occasional low back pain"]


def fill(s, r):
    return s.format(y=r.randint(2012, 2025), a1c=round(r.uniform(6.8, 9.6), 1), ldl=r.randint(165, 230), bmi3=r.randint(30, 39),
                    bmi4=r.randint(40, 48), bmi2=r.randint(20, 26), fev=r.randint(45, 72), ef=r.randint(25, 38), r=r.randint(55, 68),
                    age=r.randint(48, 72))


def statement(i, r, new_share):
    k = r.choices([0, 1, 2, 3], weights=[25, 40, 25, 10])[0]
    pos = r.sample(CONDS, k)
    others = [c for c in CONDS if c not in pos]
    lines = []
    for c in pos:
        bank = POS_NEW[c] if r.random() < new_share else POS_2026[c]
        lines.append(fill(r.choice(bank), r))
    for c in r.sample(others, min(len(others), r.choice([0, 1, 1, 2]))):
        lines.append(fill(r.choice(NEG[c]), r))
    if r.random() < 0.35:
        lines.append(fill(FAM[r.choice(CONDS)], r))
    lines += r.sample(NEUTRAL, r.choice([1, 2, 3]))
    r.shuffle(lines)
    codes = [r.choice(ICD[c]) for c in pos] + ([r.choice(ICD_OTHER)] if r.random() < 0.5 else [])
    text = (f"SYNTHETIC ATTENDING PHYSICIAN STATEMENT - generated for NYU CSCI-GA.2433 coursework, not a real person.\n"
            f"Applicant: synthetic S-{i:05d}, age {r.randint(24, 64)}. Reason for visit: insurance medical examination.\n"
            + ". ".join(lines) + ".\nPlan: follow up in 12 months.\n")
    return text, codes


def write(ingest, n, start, seed, new_share):
    d = OUT / f"ingest_date={ingest}"
    d.mkdir(parents=True, exist_ok=True)
    r = random.Random(seed)
    with open(d / "codes.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "icd10_codes", "code_source"])
        for i in range(start, start + n):
            text, codes = statement(i, r, new_share)
            name = f"aps_syn_{i:05d}.txt"
            (d / name).write_text(text)
            w.writerow([name, ";".join(codes), "claims"])


if __name__ == "__main__":
    write("2026-11-18", 1000, 1, 2026, 0.0)
    write("2026-12-13", 300, 1001, 1213, 0.5)
    print("written to", OUT)
