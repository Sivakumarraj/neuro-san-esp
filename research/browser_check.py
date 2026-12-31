"""Regression test using a system Chrome and a temporary, local experiment store."""

import shutil
import sys
import tempfile
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

from esp.review_web import server


def test(path):
    root = Path(path)
    root.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        reports = Path(tmp) / "data"
        shutil.copytree("experiments/allocation", reports)
        with server(reports, 0) as srv:
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            browser = pw.chromium.launch(channel="chrome", headless=True)
            for width, height, label in [(1350, 900, "desktop"), (390, 844, "mobile")]:
                page = browser.new_page(viewport=dict(width=width, height=height))
                errors = []
                page.on("pageerror", lambda exc, errors=errors: errors.append(str(exc)))
                page.on(
                    "response",
                    lambda r, errors=errors: errors.append(r.url) if r.status >= 400 else None,
                )
                page.on(
                    "console",
                    lambda m, errors=errors: errors.append(m.text) if m.type == "error" else None,
                )
                page.set_default_timeout(10000)
                page.goto(f"http://127.0.0.1:{srv.server_port}")
                page.wait_for_selector("#final tr")
                page.get_by_text("Diagnostics", exact=True).click()
                assert page.locator("#frontier tr").count() == 7
                assert "50" in page.locator("#risk").inner_text()
                page.select_option("#diagnostic-arm", "diverse")
                assert "62" in page.locator("#risk").inner_text()
                page.select_option("#cost", "all")
                assert "138,880" in page.locator("#frontier").inner_text()

                def snap(name, page=page, label=label):
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                    page.screenshot(path=root / f"{label}-{name}.png", full_page=True)

                snap("diagnostics")
                page.get_by_text("Benchmark", exact=True).click()
                snap("benchmark")
                page.click("#explore")
                assert page.locator("#pool tr").count() == 6
                snap("decisions")
                page.select_option("#arm", "diverse")
                page.click("#next")
                page.select_option("#seed", "/seed/605")
                page.wait_for_function(
                    "document.querySelector('#seed').value===' /seed/605'.trim()"
                )
                page.wait_for_timeout(800)
                with page.expect_download() as evt:
                    page.click("#download")
                assert evt.value.suggested_filename == "ESP09-605.json"
                page.locator("#pool button").first.click()
                page.locator("#edit select").first.select_option("1")
                page.select_option("#fail", "1")
                page.select_option("#retry", "1")
                page.click("#run")
                page.get_by_text("timeout, recovered", exact=False).first.wait_for()
                snap("network")
                page.get_by_text("Reproduce", exact=True).click()
                page.fill("#newseed", str(width))
                page.click("#start")
                page.wait_for_selector("#pool tr")
                assert page.input_value("#seed") == f"/interactive/{width}"
                page.reload()
                page.wait_for_selector(
                    f'#seed option[value="/interactive/{width}"]', state="attached"
                )
                page.get_by_text("Decisions", exact=True).click()
                page.select_option("#seed", f"/interactive/{width}")
                page.wait_for_function("() => !document.querySelector('#download').disabled")
                with page.expect_download() as restored:
                    page.click("#download")
                assert restored.value.suggested_filename == f"ESP09-{width}.json"
                assert not errors, errors
                print(label, "passed")
                page.close()
            browser.close()
            srv.shutdown()


if __name__ == "__main__":
    test(sys.argv[1])
