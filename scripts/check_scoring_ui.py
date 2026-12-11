"""Exercise the applicant UI with disposable accounts in a test deployment."""
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    base = os.getenv("DEMO_URL", "http://127.0.0.1:3000")
    output = Path(os.environ["EVIDENCE_DIR"])
    output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
        page = browser.new_page(viewport={"width": 1440, "height": 960})
        page.goto(base + "/score")
        page.locator("summary").filter(has_text="Sign in").click()
        page.get_by_label("Email", exact=True).fill("analyst@example.test")
        page.get_by_label("Password", exact=True).fill(os.environ["DEMO_PASSWORD"])
        page.get_by_role("button", name="Sign in", exact=True).click()
        submit = page.get_by_role("button", name="Score applicant", exact=True)
        expect(submit).to_be_visible()
        page.reload()
        submit.click()
        expect(page.get_by_text("highlighted fields.", exact=False)).to_be_visible()
        page.get_by_role("button", name="Load sample applicant").click()
        submit.click()
        expect(page.locator(".probability-value")).to_have_count(1)
        expect(page.locator(".reason-item").first).to_be_visible()
        page.get_by_label("Scoring mode").select_option("thin_file")
        submit.click()
        expect(page.locator(".result-mode")).to_have_text("Thin-file form")
        page.get_by_label("Scoring mode").select_option("compare")
        submit.click()
        expect(page.locator(".probability-value")).to_have_count(2)
        print("Synthetic comparison:", page.locator(".probability-value").all_text_contents())
        page.screenshot(path=output / "applicant-comparison.png", full_page=True)
        page.route("**/predict/compare", lambda route: route.abort())
        submit.click()
        expect(page.get_by_text("The backend is unavailable.", exact=False)).to_be_visible()
        expect(page.locator(".probability-value")).to_have_count(0)
        browser.close()


if __name__ == "__main__":
    main()
