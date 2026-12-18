"""End-to-end browser test of the whole workflow application; saves the screenshots used in the report.

    bash part4/reset_demo.sh && (cd part4/app && python3 manage.py runserver 8000 &) && python3 part4/tests/e2e_screenshots.py

Each step asserts what the page must show, so the run fails if any use case breaks.
"""
import os, shutil, sys, time
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get("APP_URL", "http://127.0.0.1:8000")
P4 = Path(__file__).resolve().parents[1]
OUT = P4 / "evidence" / "screens"
OUT.mkdir(parents=True, exist_ok=True)
PW = "Demo!2026"
n = 0


def shot(page, name, full=True):
    global n
    n += 1
    page.screenshot(path=str(OUT / f"{n:02d}_{name}.png"), full_page=full)
    print(f"{n:02d}_{name}")


def login(page, user):
    page.goto(f"{BASE}/login/")
    page.fill("#id_username", user); page.fill("#id_password", PW)
    page.click("button:has-text('Sign in')")
    page.wait_for_load_state()


def logout(page):
    page.click("button:has-text('Sign out')")


def land(src, folder, name):
    d = P4 / "lake" / "bronze" / folder / "ingest_date=2026-12-12"
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(src, d / name)


with sync_playwright() as p:
    br = p.chromium.launch()
    page = br.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=1.5)
    page.goto(f"{BASE}/login/"); shot(page, "login", full=False)

    # --- UC-R1: actuary approves the Part III model v2.0 left as CANDIDATE
    login(page, "act.patel"); shot(page, "actuary_registry")
    page.click("a:has-text('Review')"); expect(page.locator("h1")).to_contain_text("v2.0"); shot(page, "actuary_review_v2")
    page.fill("#id_effective_date", "2027-01-01"); page.fill("#id_note", "Part III model v2.0 reviewed: LOSO R2 0.787, income calibration gap 0.18 pp (limit 0.25). Filing complete; effective Jan 1, 2027.")
    page.click("button[value=approve]"); expect(page.locator(".msg")).to_contain_text("approved"); shot(page, "actuary_approved_v2")
    logout(page)

    # --- UC-Q1/Q2: customer James (Jersey City, NJ) requests and accepts a quote
    login(page, "james"); shot(page, "customer_home_empty", full=False)
    page.click("text=Get a quote >> nth=0")
    page.select_option("#id_hosp_benefit", "2000"); page.select_option("#id_ci_amount", "30000")
    shot(page, "quote_form")
    page.click("button:has-text('Show my price')"); expect(page.locator(".price")).to_be_visible(); shot(page, "quote_with_explanation")
    page.click("button:has-text('Accept quote')")
    # --- UC-A1: application, declares no conditions (records on file say otherwise)
    page.check("#id_none_apply"); page.check("#id_consent"); page.fill("#id_signed_name", "James Warbucks"); page.check("#id_attest")
    shot(page, "application_form")
    page.click("button:has-text('Submit application')"); expect(page.locator(".msg")).to_contain_text("underwriter"); shot(page, "application_referred")
    logout(page)

    # --- UC-U1: underwriter sees the non-disclosure finding and approves with exclusions
    login(page, "uw.chen"); shot(page, "uw_queue")
    page.click("a:has-text('Review') >> nth=0"); expect(page.locator(".flag.bad").first).to_contain_text("not declared"); shot(page, "uw_review_nondisclosure")
    page.check("input[value=APPROVE_EXCL]"); page.fill("#id_note", "APS of 2023-01-20 documents type 2 diabetes and cardiovascular risk that were not declared. Approve with exclusions for both conditions.")
    page.click("button:has-text('Record decision')"); logout(page)

    # --- UC-B1 / UC-P1 / UC-I1: binder, declined card, approved card, policy issued
    login(page, "james"); page.click(".btn:has-text('Sign binder and pay')")
    shot(page, "binder_sign")
    page.fill("#id_typed_name", "James Warbucks"); page.check("#id_agree"); page.click("button[name=sign]")
    page.fill("#id_number", "4000 0000 0000 0002"); page.click("button[name=pay]"); expect(page.locator(".msg.error")).to_contain_text("declined"); shot(page, "payment_declined")
    page.fill("#id_number", "4242 4242 4242 4242"); page.click("button[name=pay]"); expect(page.locator("h1")).to_contain_text("Policy H-"); shot(page, "policy_issued")
    logout(page)

    # --- straight-through processing: Sam (Birmingham, AL), small amounts, no adverse evidence
    login(page, "sam"); page.click("text=Get a quote >> nth=0"); page.select_option("#id_ci_amount", "10000")
    page.click("button:has-text('Show my price')"); page.click("button:has-text('Accept quote')")
    page.check("#id_none_apply"); page.check("#id_consent"); page.fill("#id_signed_name", "Sam Ortiz"); page.check("#id_attest")
    page.click("button:has-text('Submit application')"); expect(page.locator(".msg")).to_contain_text("straight through"); shot(page, "stp_approved")
    logout(page)

    # --- agent-assisted worksite enrolment in New York (NYC company), declared condition + physician statement (NLP)
    login(page, "maya"); page.click("text=New quote >> nth=0")
    page.fill("#id_first_name", "Elena"); page.fill("#id_last_name", "Park"); page.fill("#id_dob", "1979-03-18")
    page.select_option("#id_county", "36119"); page.select_option("#id_ci_amount", "20000"); page.select_option("#id_account", label="Pepsi Co.")
    page.click("button:has-text('Show my price')"); shot(page, "agent_worksite_quote")
    page.click("button:has-text('Accept quote')")
    aps = P4 / "tests" / "fixtures" / "aps_elena_park.txt"
    page.check("input[value=HYPERLIPIDEMIA]"); page.check("#id_consent"); page.set_input_files("#id_evidence", str(aps))
    page.fill("#id_signed_name", "Elena Park"); page.check("#id_attest"); page.click("button:has-text('Submit application')")
    expect(page.locator(".msg")).to_contain_text("underwriter"); logout(page)
    login(page, "uw.chen"); page.click("a:has-text('Review') >> nth=0"); shot(page, "uw_review_nlp_upload")
    page.check("input[value=APPROVE]"); page.fill("#id_note", "Declared hyperlipidemia confirmed by APS, controlled on statin; family cancer history does not apply to the applicant. Standard.")
    page.click("button:has-text('Record decision')"); logout(page)
    login(page, "maya"); page.click("a:has-text('Open') >> nth=0")
    page.fill("#id_typed_name", "Elena Park"); page.check("#id_agree"); page.click("button[name=sign]")
    page.check("input[value=ACH]"); page.fill("#id_number", "021000021 123456789"); page.click("button[name=pay]")
    expect(page.locator("h1")).to_contain_text("Policy H-"); shot(page, "policy_worksite_ny"); page.goto(f"{BASE}/"); shot(page, "agent_book")
    logout(page)

    # --- data pipeline: a bad file is blocked, the real March 2026 CHR release triggers re-training
    login(page, "steward.lee"); shot(page, "steward_before")
    land(P4 / "tests" / "fixtures" / "CHR_2026_supplement_BAD.csv", "chr_supp", "CHR_2026_supplement_BAD.csv")
    page.click("button:has-text('Run pipeline')"); expect(page.locator("h1")).to_contain_text("BLOCKED"); shot(page, "pipeline_blocked")
    land(P4 / "data_release" / "CHR_2026_supplement_GA_AL_FL_NJ_NY.csv", "chr_supp", "CHR_2026_supplement_GA_AL_FL_NJ_NY.csv")
    page.goto(f"{BASE}/steward/"); page.click("button:has-text('Run pipeline')"); expect(page.locator("h1")).to_contain_text("CANDIDATE"); shot(page, "pipeline_retrained")
    page.goto(f"{BASE}/steward/"); shot(page, "steward_after")
    logout(page)

    # --- actuary reviews and approves v3.0
    login(page, "act.patel"); shot(page, "actuary_registry_v3")
    page.click("a:has-text('Review') >> nth=0"); expect(page.locator("h1")).to_contain_text("v3.0"); shot(page, "actuary_review_v3")
    page.fill("#id_effective_date", "2027-04-01"); page.fill("#id_note", "v3.0 refit on the CHR March 2026 supplement (uninsured, food environment, food insecurity). Gates passed; factor changes small. Effective Apr 1, 2027.")
    page.click("button[value=approve]"); expect(page.locator(".msg")).to_contain_text("approved"); shot(page, "actuary_approved_v3")
    logout(page)

    # --- a quote after the change: April coverage is priced with v3.0
    login(page, "james"); page.click("text=Get a quote >> nth=0"); page.select_option("#id_coverage_start", index=3)
    page.click("button:has-text('Show my price')"); expect(page.locator("text=Model v3.0")).to_be_visible(); shot(page, "quote_priced_v3")
    logout(page)

    # --- unstructured source changes: a new coded APS delivery re-trains the condition-from-text model
    src = P4 / "data_release" / "aps_coded" / "ingest_date=2026-12-13"
    dst = P4 / "lake" / "bronze" / "ins_aps_coded" / "ingest_date=2026-12-13"
    shutil.copytree(src, dst, dirs_exist_ok=True)
    login(page, "steward.lee"); page.click("button:has-text('Run pipeline')"); expect(page.locator("h1")).to_contain_text("CANDIDATE")
    expect(page.locator("text=text_model_monitor_and_retrain")).to_be_visible(); shot(page, "pipeline_text_model_retrained")
    logout(page)
    login(page, "uw.chen"); shot(page, "uw_queue_text_model")
    page.click("a.btn:has-text('Review') >> nth=-1"); expect(page.locator("h1")).to_contain_text("v2.0"); shot(page, "text_model_review_v2")
    page.fill("input[name=note]", "New GLP-1/SGLT2, heart-failure and oncology wording now recognised; no regression on the frozen test set.")
    page.click("button[value=approve]"); expect(page.locator(".msg")).to_contain_text("approved"); shot(page, "text_model_approved_v2")
    logout(page)

    login(page, "admin"); page.goto(f"{BASE}/admin/workflow/workflowinstance/"); shot(page, "admin_workflows", full=False)
    br.close()
print("e2e OK:", n, "screenshots in", OUT)
