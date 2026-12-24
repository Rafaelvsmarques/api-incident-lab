"""Optional Chromium E2E checks against a disposable loopback lab server."""
import argparse
import json
from pathlib import Path
import threading

from playwright.sync_api import expect, sync_playwright

from api_incident_lab.server import LabServer


def run(executable=None):
    with LabServer(("127.0.0.1", 0)) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=executable)
                try:
                    for width, height in ((1280, 900), (390, 844)):
                        context = browser.new_context(
                            viewport={"width": width, "height": height},
                            accept_downloads=True,
                        )
                        try:
                            base = f"http://127.0.0.1:{server.server_port}"
                            # Each viewport starts with the current server history.
                            before = server.state.metrics()
                            page = context.new_page()
                            errors = []
                            page.on("pageerror", lambda err: errors.append(str(err)))
                            page.goto(base)
                            expect(page.locator("#scenario option")).to_have_count(9)
                            expect(page.locator("#total")).to_have_text(str(before["total"]))
                            expect(page.locator("#export")).to_be_disabled()
                            # Verify keyboard focus and selection using native controls.
                            page.get_by_label("Mock scenario").focus()
                            expect(page.get_by_label("Mock scenario")).to_be_focused()
                            page.keyboard.press("Home")
                            page.get_by_label("Mock scenario").select_option("transient")
                            expect(page.locator("#expected")).to_contain_text("Expected response:")
                            page.get_by_label("Maximum attempts").select_option("3")
                            page.get_by_label("Maximum attempts").focus()
                            page.keyboard.press("Tab")
                            expect(page.get_by_role("button", name="Run diagnostic")).to_be_focused()
                            page.keyboard.press("Enter")
                            expect(page.locator("#message")).to_have_text("Diagnostic complete.")
                            expect(page.locator("#final-status")).to_have_text("200")
                            expect(page.locator("#outcome")).to_have_text("RECOVERED")
                            expect(page.locator("#trace tr")).to_have_count(2)
                            expect(page.locator("#trace tr").nth(0)).to_contain_text("503")
                            expect(page.locator("#trace tr").nth(1)).to_contain_text("200")
                            expect(page.locator("#total")).to_have_text(str(before["total"] + 1))
                            expect(page.locator("#successful")).to_have_text(str(before["successful"] + 1))
                            expect(page.locator("#recovered")).to_have_text(f'{before["recovered"] + 1} recovered by retry')
                            expect(page.locator("#history tr").first).to_contain_text("transient")
                            with page.expect_download() as pending:
                                page.get_by_role("button", name="Export JSON").click()
                            download = pending.value
                            assert download.suggested_filename.startswith("incident-")
                            report = json.loads(Path(download.path()).read_text())
                            assert report["scenario"] == "transient"
                            assert report["outcome"] == "recovered"
                            assert [a["status"] for a in report["attempts"]] == [503, 200]
                            # A failure must not be counted as a recovered request.
                            page.get_by_label("Mock scenario").select_option("forbidden")
                            page.get_by_role("button", name="Run diagnostic").click()
                            expect(page.locator("#message")).to_have_text("Diagnostic complete.")
                            expect(page.locator("#final-status")).to_have_text("403")
                            expect(page.locator("#outcome")).to_have_text("FAILURE")
                            expect(page.locator("#trace tr")).to_have_count(1)
                            expect(page.locator("#failed")).to_have_text(str(before["failed"] + 1))
                            expect(page.locator("#total")).to_have_text(str(before["total"] + 2))
                            page.get_by_role("button", name="Refresh").click()
                            page.locator("#history tr").filter(has_text="transient").first.get_by_role("button", name="View report").click()
                            expect(page.locator("#outcome")).to_have_text("RECOVERED")
                            # The document must fit the viewport; scrollable table regions
                            # may overflow horizontally by design.
                            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
                            assert not errors, errors
                            print(f"PASS {width}x{height}: keyboard, recovery, failure, metrics, history, export, viewport")
                        finally:
                            context.close()
                    print(f"Chromium {browser.version}: 2/2 viewport flows passed")
                finally:
                    browser.close()
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", help="Optional system Chromium executable")
    run(parser.parse_args().chromium)
