"""Download NF-CSE-CIC-IDS2018-v2 from UQ RDM using Playwright."""
from playwright.sync_api import sync_playwright
from pathlib import Path

OUT_DIR = Path("D:/project/complex-networks-paper/data/raw")
OUT_DIR.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    browser = p.chromium.launch(headless=True)
    page = browser.new_page()

    # Step 1: Get the RDM file page URL from the datasets page
    page.goto("https://staff.itee.uq.edu.au/marius/NIDS_datasets/", wait_until="networkidle")
    rdm_url = page.locator('#v2-nf-cse-cic-ids2018-v2 a[href]').get_attribute("href")
    print(f"RDM page: {rdm_url}")

    # Step 2: Go to RDM file page and click DOWNLOAD FILE button
    page.goto(rdm_url, wait_until="networkidle", timeout=30000)
    page.wait_for_timeout(3000)

    with page.expect_download(timeout=300000) as download_info:
        page.locator('button:has-text("DOWNLOAD FILE")').click()

    download = download_info.value
    fname = download.suggested_filename or "NF-CSE-CIC-IDS2018-v2.csv"
    out_path = OUT_DIR / fname
    download.save_as(str(out_path))
    print(f"Downloaded: {out_path} ({out_path.stat().st_size / 1024 / 1024:.1f} MB)")

    browser.close()
    print("Done.")
