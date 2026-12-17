"""
SchemeSaarthi AI - Automated Section-Wise Screenshot Generator
Captures pixel-perfect screenshots of all UI sections with live data:
1. Header & Hero Section (Telemetry, Live API badge, 3 Metric Boxes)
2. Section 1: Conversational Profile Extractor (Persona pills, live JSON terminal)
3. Section 2: Ranked Recommendations & Audit Trail (Cards, Match %, Audit table)
4. Section 3: Scheme Comparison Matrix (Comparative table, CSV/Print actions)
5. Section 4: Document Q&A Sandbox (Grounded answers, Citations, Raw JSON)
6. Footer & Civic Welfare Attribution
7. Full Page Comprehensive Overview
"""

import os
import shutil
import sys
import time
import threading
import urllib.request
import uvicorn
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

# Target paths
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCREENSHOTS_DIR = os.path.join(BASE_DIR, "docs", "screenshots")
ARTIFACT_DIR = r"C:\Users\priyanshu\.gemini\antigravity\brain\604f08ba-69a4-49c9-963a-c9190a664d6f"

os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
if os.path.exists(ARTIFACT_DIR):
    os.makedirs(ARTIFACT_DIR, exist_ok=True)


def get_active_server_url():
    """Checks if server is already running on port 8000; otherwise starts it on 8008."""
    # Check port 8000
    try:
        with urllib.request.urlopen("http://127.0.0.1:8000/health", timeout=1) as resp:
            if resp.status == 200:
                print("Detected existing SchemeSaarthi server running on port 8000!")
                return "http://127.0.0.1:8000"
    except Exception:
        pass

    # Start on 8008
    print("Starting background uvicorn server on port 8008...")
    sys.path.insert(0, BASE_DIR)
    from main import app
    def run():
        uvicorn.run(app, host="127.0.0.1", port=8008, log_level="warning")
    t = threading.Thread(target=run, daemon=True)
    t.start()
    
    # Wait for 8008
    for _ in range(30):
        try:
            with urllib.request.urlopen("http://127.0.0.1:8008/health", timeout=1) as resp:
                if resp.status == 200:
                    print("Started server on http://127.0.0.1:8008 successfully!")
                    return "http://127.0.0.1:8008"
        except Exception:
            time.sleep(0.5)
    raise RuntimeError("Failed to start server on port 8008")


def capture_screenshots():
    server_base = get_active_server_url()

    # 2. Configure Headless Chrome
    print("Configuring Chrome WebDriver (Headless with High-DPI)...")
    chrome_options = Options()
    chrome_options.add_argument("--headless=new")
    chrome_options.add_argument("--window-size=1440,1100")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--force-device-scale-factor=1.5")

    driver = webdriver.Chrome(options=chrome_options)
    driver.set_window_size(1440, 1100)

    saved_files = []

    def save_and_copy(filepath, name):
        filename = os.path.basename(filepath)
        saved_files.append(filepath)
        print(f"Captured: {name} -> {filepath}")
        if os.path.exists(ARTIFACT_DIR):
            target_artifact = os.path.join(ARTIFACT_DIR, filename)
            shutil.copy2(filepath, target_artifact)
            print(f"  Mirrored to artifact dir: {target_artifact}")

    try:
        url = f"{server_base}/app"
        print(f"Navigating to {url}...")
        driver.get(url)

        # Wait for telemetry to load
        WebDriverWait(driver, 15).until(
            EC.presence_of_element_located((By.ID, "hero-schemes-val"))
        )
        time.sleep(2)  # Give JS transitions time to settle

        # ---------------------------------------------------------
        # 1. Capture Header & Hero Section
        # ---------------------------------------------------------
        print("Capturing 01: Header & Hero Section...")
        driver.execute_script("window.scrollTo(0, 0);")
        time.sleep(1)
        hero_path = os.path.join(SCREENSHOTS_DIR, "01_hero_and_telemetry.png")
        
        # Take viewport screenshot at top
        driver.save_screenshot(hero_path)
        save_and_copy(hero_path, "01 Header & Hero Section")

        # ---------------------------------------------------------
        # 2. Capture Section 1: Conversational Profile Extractor
        # ---------------------------------------------------------
        print("Interacting with Section 1 (Profile Extractor)...")
        # Scroll to profile section
        profile_sec = driver.find_element(By.ID, "profile-section")
        driver.execute_script("arguments[0].scrollIntoView({block: 'start'});", profile_sec)
        time.sleep(1)

        # Click Persona Pill 1 (UP Small Farmer)
        farmer_pill = driver.find_element(By.CSS_SELECTOR, ".persona-pill[data-persona='farmer']")
        farmer_pill.click()

        # Wait for profile extraction JSON to populate
        WebDriverWait(driver, 10).until(
            lambda d: "awaiting_input" not in d.find_element(By.ID, "json-code-box").text
        )
        # Wait until "Run 381 Eligibility Rules" button is enabled
        WebDriverWait(driver, 10).until(
            lambda d: not d.find_element(By.ID, "run-rules-btn").get_attribute("disabled")
        )
        time.sleep(1.5)

        profile_path = os.path.join(SCREENSHOTS_DIR, "02_conversational_profile_extractor.png")
        profile_sec.screenshot(profile_path)
        save_and_copy(profile_path, "02 Conversational Profile Extractor")

        # ---------------------------------------------------------
        # 3. Capture Section 2: Ranked Recommendations & Audit Trail
        # ---------------------------------------------------------
        print("Interacting with Section 2 (Recommendations & Audit Trail)...")
        run_rules_btn = driver.find_element(By.ID, "run-rules-btn")
        run_rules_btn.click()

        # Wait for recommendation cards to render
        WebDriverWait(driver, 15).until(
            lambda d: len(d.find_elements(By.CSS_SELECTOR, "#recs-grid .scheme-card")) > 0
        )
        time.sleep(1.5)

        # Expand Audit Trail on first card
        first_card = driver.find_element(By.CSS_SELECTOR, "#recs-grid .scheme-card")
        audit_btn = first_card.find_element(By.CSS_SELECTOR, ".audit-toggle-btn")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", audit_btn)
        time.sleep(0.5)
        audit_btn.click()

        # Wait for audit content to expand (check for audit table)
        WebDriverWait(driver, 10).until(
            lambda d: len(first_card.find_elements(By.CSS_SELECTOR, ".audit-table")) > 0
        )
        time.sleep(1.5)

        recs_sec = driver.find_element(By.ID, "recommendations-section")
        driver.execute_script("arguments[0].scrollIntoView({block: 'start'});", recs_sec)
        time.sleep(1)
        recs_path = os.path.join(SCREENSHOTS_DIR, "03_ranked_recommendations_and_audit_trail.png")
        recs_sec.screenshot(recs_path)
        save_and_copy(recs_path, "03 Ranked Recommendations & Audit Trail")

        # ---------------------------------------------------------
        # 4. Capture Section 3: Scheme Comparison Matrix
        # ---------------------------------------------------------
        print("Interacting with Section 3 (Comparison Matrix)...")
        compare_sec = driver.find_element(By.ID, "compare-section")
        driver.execute_script("arguments[0].scrollIntoView({block: 'start'});", compare_sec)
        time.sleep(1)

        # Click Compare Now button
        execute_compare_btn = driver.find_element(By.ID, "execute-compare-btn")
        # Ensure enabled
        WebDriverWait(driver, 10).until(
            lambda d: not d.find_element(By.ID, "execute-compare-btn").get_attribute("disabled")
        )
        execute_compare_btn.click()

        # Wait for compare table to render
        WebDriverWait(driver, 10).until(
            lambda d: "hidden" not in d.find_element(By.ID, "compare-table-wrapper").get_attribute("class")
        )
        time.sleep(1.5)

        compare_path = os.path.join(SCREENSHOTS_DIR, "04_scheme_comparison_matrix.png")
        compare_sec.screenshot(compare_path)
        save_and_copy(compare_path, "04 Scheme Comparison Matrix")

        # ---------------------------------------------------------
        # 5. Capture Section 4: Document Q&A Sandbox
        # ---------------------------------------------------------
        print("Interacting with Section 4 (Document Q&A Sandbox)...")
        qa_sec = driver.find_element(By.ID, "qa-section")
        driver.execute_script("arguments[0].scrollIntoView({block: 'start'});", qa_sec)
        time.sleep(1)

        # Ensure target scheme is loaded in dropdown
        qa_select = driver.find_element(By.ID, "qa-scheme-select")
        WebDriverWait(driver, 10).until(
            lambda d: len(qa_select.find_elements(By.TAG_NAME, "option")) > 0 and qa_select.find_elements(By.TAG_NAME, "option")[0].get_attribute("value") != ""
        )

        # Click Quick Question pill 1 ("What is the benefit amount?")
        qq_benefit = driver.find_element(By.CSS_SELECTOR, ".qq-pill[data-question='What is the benefit amount?']")
        qq_benefit.click()

        # Wait for QA result box to be visible
        WebDriverWait(driver, 15).until(
            lambda d: "hidden" not in d.find_element(By.ID, "qa-result-box").get_attribute("class")
        )
        time.sleep(1)

        # Expand Citations Accordion
        citations_toggle = driver.find_element(By.ID, "citations-toggle-btn")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", citations_toggle)
        time.sleep(0.5)
        citations_toggle.click()
        time.sleep(0.8)

        # Expand Raw JSON View
        raw_toggle = driver.find_element(By.ID, "qa-raw-toggle-btn")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", raw_toggle)
        time.sleep(0.5)
        raw_toggle.click()
        time.sleep(1)

        driver.execute_script("arguments[0].scrollIntoView({block: 'start'});", qa_sec)
        time.sleep(1)
        qa_path = os.path.join(SCREENSHOTS_DIR, "05_document_qa_sandbox.png")
        qa_sec.screenshot(qa_path)
        save_and_copy(qa_path, "05 Document Q&A Sandbox")

        # ---------------------------------------------------------
        # 6. Capture Section 5: Civic Welfare Footer
        # ---------------------------------------------------------
        print("Capturing 06: Civic Welfare Footer...")
        footer_el = driver.find_element(By.CSS_SELECTOR, ".footer-nav")
        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", footer_el)
        time.sleep(1)
        footer_path = os.path.join(SCREENSHOTS_DIR, "06_civic_footer.png")
        footer_el.screenshot(footer_path)
        save_and_copy(footer_path, "06 Civic Welfare Footer")

        # ---------------------------------------------------------
        # 7. Bonus: Full-Page Panoramic Capture
        # ---------------------------------------------------------
        print("Capturing 00: Full-Page Panoramic Overview...")
        # Get total page height
        total_height = driver.execute_script("return Math.max(document.body.scrollHeight, document.documentElement.scrollHeight);")
        driver.set_window_size(1440, total_height + 200)
        time.sleep(2)
        full_path = os.path.join(SCREENSHOTS_DIR, "00_full_page_overview.png")
        driver.save_screenshot(full_path)
        save_and_copy(full_path, "00 Full Page Panoramic Overview")

        print("\nAll section screenshots captured successfully!")
        return saved_files

    finally:
        print("Closing Chrome WebDriver...")
        driver.quit()


if __name__ == "__main__":
    capture_screenshots()
