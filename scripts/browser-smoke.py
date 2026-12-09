"""Optional no-network browser regression. Requires Playwright + Chromium.
Usage: python scripts/browser-smoke.py path/to/trial.html [path/to/chromium]
"""
import json
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect


def run(trial, chromium=None):
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium, args=["--no-sandbox"])
        page = browser.new_page(accept_downloads=True)
        errors, requests = [], []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requests.append(r.url))
        page.goto(Path(trial).resolve().as_uri())
        expect(page).to_have_title("FounderLab · Offline synthetic trial")
        # Atomic CSV + quoted newlines + id collisions; reject whole invalid batch.
        files = page.locator("#files")
        csv = b'id,title,text\nB,"Buyer, Q1","First line, quoted\nSecond line"\n'
        files.set_input_files({"name": "notes.csv", "mimeType": "text/csv", "buffer": csv})
        expect(page.locator(".stext")).to_have_value("First line, quoted\nSecond line")
        files.set_input_files({"name": "bad.csv", "mimeType": "text/csv",
                               "buffer": b'id,title,text\nX,New,New note\nB,Old,Existing id\n'})
        expect(page.locator("#status")).to_contain_text("duplicate source ID")
        expect(page.locator(".source")).to_have_count(1)
        page.locator("#bulk").fill("\n---\n".join("Source note" for _ in range(20)))
        page.locator("#import-text").click()
        expect(page.locator("#status")).to_contain_text("20 sources")
        expect(page.locator(".source")).to_have_count(1)
        # Python code-point offsets: two UTF-16 units precede a verified quote.
        assert page.evaluate("""()=>excerpt('🧪 trial failed',{span_start:2,span_end:7,quote:'trial'}).querySelector('mark').textContent""") == "trial"
        page.once("dialog", lambda d: d.accept())
        page.locator("#sample-inputs").click()
        page.locator("#precommitment").fill("Pause if two buyers cannot name an approved budget.")
        page.locator("#demo").click()
        expect(page.locator("#before-analysis")).to_contain_text("two buyers")
        expect(page.locator("#claims mark").first).not_to_be_empty()
        # Add corrections directly at different observations.
        for i, correction in enumerate(["Interest alone does not establish a buying decision.",
                                        "An interview quote is not a signed commitment."]):
            claim = page.locator(".claim").nth(i)
            claim.get_by_text("Challenge or qualify this observation").click()
            claim.locator(".inline-note").fill(correction)
            claim.get_by_role("button", name="Add to decision").click()
        expect(page.locator("#corrections .note")).to_have_count(2)
        page.locator("#choice").select_option("pause")
        page.locator("#reason").fill("Current evidence does not establish that anyone has authority to pay.")
        page.locator("#experiment-choice").select_option("none")
        page.locator("#stop-condition").fill("Revisit only when a buyer identifies a funded pilot.")
        page.locator("#experiment-result").fill("Fictional follow-up: the buyer declined the pilot.")
        page.locator("#decide").click()
        with page.expect_download() as download:
            page.locator("#export").click()
        data = json.loads(Path(download.value.path()).read_text())
        record = data["decisions"][-1]["human_review"]
        assert len(record["challenges"]) == 2 and record["evidence_source_ids"]
        assert "declined" in record["experiment_result"]
        # Archive export must remain available without validating a changed draft.
        page.locator("#hypothesis").fill("A changed assumption must invalidate the old analysis.")
        expect(page.locator("#export")).to_be_disabled()
        page.get_by_role("button", name="Open saved brief").first.click()
        with page.expect_download() as download:
            page.locator("#archive-actions").get_by_role("button", name="Download Markdown").click()
        assert "declined" in Path(download.value.path()).read_text()
        page.once("dialog", lambda d: d.accept())
        page.get_by_role("button", name="Start a follow-up from this decision").click()
        assert "declined" in page.locator("#experiment-result").input_value()
        expect(page.locator("#export")).to_be_disabled()
        page.locator("#experiment-result").fill("Fictional follow-up two: buyer reopened the conversation.")
        page.locator("#decide").click()
        expect(page.locator("#history .history")).to_have_count(2)
        with page.expect_download() as download:
            page.locator("#export").click()
        ds = json.loads(Path(download.value.path()).read_text())["decisions"]
        assert "declined" in ds[0]["human_review"]["experiment_result"]
        assert "reopened" in ds[1]["human_review"]["experiment_result"]
        assert not errors, errors
        assert not any(url.startswith(("http://", "https://")) for url in requests), requests
        browser.close()


if __name__ == "__main__":
    run(*sys.argv[1:])
    print("Offline Chromium checks passed: CSV atomicity, Unicode spans, precommitment, multi-correction, experiment outcome, archive re-export and zero HTTP requests.")
