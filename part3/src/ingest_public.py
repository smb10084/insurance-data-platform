"""Refresh the public datasets in the bronze zone (run on a machine with internet access, or schedule it in Azure).
Usage:  python3 ingest_public.py [--states GA,AL,FL,NJ,NY]
Pulls exactly what the Part II lake contains: CDC PLACES county measures (Socrata API), County Health Rankings
analytic file (CSV), and PubMed metadata (E-utilities). Then rerun lake.py to rebuild silver and gold."""
import argparse, csv, io, json, os, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "raw")
UA = {"User-Agent": "nyu-csci-ga-2433-course-project"}
get = lambda url: urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120).read()

ap = argparse.ArgumentParser(); ap.add_argument("--states", default="GA,AL,FL,NJ,NY"); args = ap.parse_args()
states = args.states.split(","); os.makedirs(RAW, exist_ok=True)
tag = "_".join(states)

# 1. CDC PLACES 2024 (county, GIS-friendly format)
m = ["diabetes", "obesity", "chd", "stroke", "copd", "cancer", "highchol", "bphigh", "casthma", "depression", "csmoking", "binge", "lpa", "sleep"]
sel = ",".join(["stateabbr", "countyname", "countyfips", "totalpopulation", "totalpop18plus"] + [x + "_crudeprev" for x in m])
where = "stateabbr in(" + ",".join(f"'{s}'" for s in states) + ")"
q = urllib.parse.urlencode({"$select": sel, "$where": where, "$order": "countyfips", "$limit": 50000})
data = get(f"https://data.cdc.gov/resource/i46a-9kgh.csv?{q}").decode().replace('"', "")
open(os.path.join(RAW, f"PLACES_County_2024_{tag}.csv"), "w").write(data)
print("PLACES rows:", data.count("\n") - 1)

# 2. County Health Rankings 2025 analytic file -> selected measures
raw = get("https://www.countyhealthrankings.org/sites/default/files/media/document/analytic_data2025_v3.csv").decode("utf-8", "replace")
rows = list(csv.reader(io.StringIO(raw))); codes = rows[1]
want = [("v053", "pct_age65plus", 3), ("v058", "pct_rural", 3), ("v063", "median_hh_income", 0), ("v024", "pct_child_poverty", 3), ("v023", "pct_unemployed", 3),
        ("v085", "pct_uninsured", 3), ("v125", "pm25_air_pollution", 1), ("v133", "food_env_index", 1), ("v139", "pct_food_insecure", 3),
        ("v132", "pct_exercise_access", 3), ("v147", "life_expectancy", 1)]
idx = [codes.index(c + "_rawvalue") for c, _, _ in want]
fi, si = codes.index("fipscode"), codes.index("state")
with open(os.path.join(RAW, f"CHR_2025_county_{tag}.csv"), "w", newline="") as f:
    w = csv.writer(f); w.writerow(["countyfips"] + [n for _, n, _ in want]); n = 0
    for r in rows[2:]:
        if len(r) > max(idx) and r[si] in states and not r[fi].endswith("000"):
            w.writerow([r[fi]] + [("" if r[i] == "" else f"{float(r[i]):.{d}f}") for i, (_, _, d) in zip(idx, want)]); n += 1
print("CHR rows:", n)

# 3. PubMed metadata (no abstracts stored)
DZ = {"CARDIOVASCULAR": "cardiovascular diseases", "DIABETES": "diabetes mellitus, type 2", "CANCER": "neoplasms",
      "HYPERLIPIDEMIA": "hyperlipidemias", "OBESITY": "obesity", "CHRONIC_RESP": "pulmonary disease, chronic obstructive"}
E = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/"
with open(os.path.join(RAW, "pubmed_chronic_disease_literature.jsonl"), "w") as out:
    for code, mesh in DZ.items():
        term = f'"{mesh}"[MeSH Major Topic] AND "risk factors"[MeSH Terms] AND (prediction OR forecasting) AND "united states"[MeSH Terms] AND 2020:2025[dp]'
        s = json.loads(get(E + "esearch.fcgi?" + urllib.parse.urlencode({"db": "pubmed", "retmode": "json", "retmax": 5, "sort": "relevance", "term": term})))
        ids = s["esearchresult"]["idlist"]; time.sleep(0.4)
        root = ET.fromstring(get(E + "efetch.fcgi?" + urllib.parse.urlencode({"db": "pubmed", "retmode": "xml", "id": ",".join(ids)}))); time.sleep(0.4)
        for a in root.findall(".//PubmedArticle"):
            t = lambda p: (a.findtext(p) or "").strip()
            out.write(json.dumps({"pmid": t(".//PMID"), "condition": code, "title": "".join(a.find(".//ArticleTitle").itertext()), "journal": t(".//Journal/ISOAbbreviation"),
                                  "year": t(".//PubDate/Year") or t(".//PubDate/MedlineDate")[:4],
                                  "doi": next((x.text for x in a.findall(".//ArticleId") if x.get("IdType") == "doi"), None),
                                  "mesh": [d.text for d in a.findall(".//MeshHeading/DescriptorName")], "total_hits": int(s["esearchresult"]["count"])}) + "\n")
print("PubMed done. Now run:  python3 lake.py && python3 verify2.py")
