"""Optional no-network browser regression. Requires Playwright + Chromium.
Usage: python scripts/browser-smoke.py path/to/trial.html [path/to/chromium]
"""
import json
import re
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
        expect(page.locator("#analyze")).to_have_text("Simulate model unavailable")
        # Import the real distributed case files through the visible file chooser.
        cases = Path(__file__).resolve().parents[1] / "docs" / "pilot-v03"
        for stem, prefix in [("microscopy", "M"), ("restaurant", "R"), ("agency", "S")]:
            case = cases / (stem + ".txt")
            content = case.read_text(encoding="utf-8")
            page.locator("#files").set_input_files(str(case))
            expect(page.locator("#status")).to_contain_text("Appended 7 source(s)")
            expect(page.locator(".source")).to_have_count(7)
            parts = re.split(r"(?m)^## ([^ ]+) \| (.+)\n", content)[1:]
            assert [i for i in parts[::3]] == [prefix + str(i) for i in range(1, 8)]
            for i, (sid, title, body) in enumerate(zip(parts[::3], parts[1::3], parts[2::3])):
                source = page.locator(".source").nth(i)
                expect(source.locator(".sid")).to_have_value(sid)
                expect(source.locator(".stitle")).to_have_value(title)
                expect(source.locator(".stext")).to_have_value(body.strip())
            page.reload()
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
        # Demo cites all three sources: explain why an omission cannot be added.
        opt = page.locator('#challenge-kind option[value="omission"]')
        expect(opt).to_be_disabled()
        expect(opt).to_contain_text("All sources are cited")
        # Exercise a second coverage shape with a deterministic fixture; no model runs.
        page.evaluate("""()=>{const r=structuredClone(current);r.output.claims=r.output.claims.filter(c=>c.source_id!=='S3');render(r)}""")
        expect(opt).to_be_enabled()
        picker = page.locator("#challenge-source")
        page.locator("#challenge-kind").select_option("omission")
        assert picker.locator("option").evaluate_all("(os)=>os.map(o=>o.value)") == ["", "S3"]
        page.locator("#challenge-kind").select_option("claim")
        assert picker.locator("option").evaluate_all("(os)=>os.map(o=>o.value)") == ["", "S1", "S2", "S3"]
        picker.select_option("S1")
        page.locator("#challenge-kind").select_option("omission")
        expect(picker).to_have_value("")
        page.locator("#demo").click()
        expect(opt).to_be_disabled()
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
        # A failed analysis must leave the draft intact and its previous export locked.
        previous = page.locator("#hypothesis").input_value()
        expect(page.locator("#export")).to_be_enabled()
        page.locator("#analyze").click()
        expect(page.locator("#status")).to_contain_text("Simulated model failure")
        expect(page.locator("#hypothesis")).to_have_value(previous)
        expect(page.locator("#export")).to_be_disabled()
        expect(page.locator("#history .history")).to_have_count(2)
        assert not errors, errors
        assert not any(url.startswith(("http://", "https://")) for url in requests), requests
        browser.close()


if __name__ == "__main__":
    run(*sys.argv[1:])
    print("Offline Chromium checks passed: three pilot file imports (21 IDs and exact bodies), omission source filters, CSV atomicity, Unicode spans, precommitment, multi-correction, experiment outcome, archive re-export, stale-export lock and zero HTTP requests.")
