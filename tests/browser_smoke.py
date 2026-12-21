"""Optional end-to-end test on isolated synthetic data. Run as a module."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from oper.store import Desk
from run import make_server


def scenario(browser, width):
    with TemporaryDirectory() as tmp, make_server(0, Desk(Path(tmp) / "demo.sqlite3")) as http:
        thread = Thread(target=http.serve_forever, daemon=True)
        thread.start()
        page = browser.new_page(viewport={"width": width, "height": 850})
        page.set_default_timeout(7000)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        try:
            page.goto(f"http://127.0.0.1:{http.server_port}/")
            expect(page.locator("#matchCount")).to_have_text("5 of 7")
            for viewport in (width, 320, 385, 641, 760, 976, 1040, 1280):
                page.set_viewport_size({"width": viewport, "height": 850})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), viewport
                assert not page.locator("#tabs, .ticket, .filters").evaluate_all(
                    "nodes => nodes.some(n => n.scrollWidth > n.clientWidth + 1)"
                ), viewport
            page.set_viewport_size({"width": width, "height": 850})
            page.locator("#review").click()
            expect(page.locator(".planRow")).to_have_count(7)
            expect(page.locator(".planRow").nth(0)).to_contain_text("Deniz Kaya")
            expect(page.locator(".planRow").nth(1)).to_contain_text("Aida Tokto")
            page.keyboard.press("Escape")
            page.get_by_role("switch", name="Kamila Bek available").click()
            expect(page.locator("#matchCount")).to_have_text("7 of 7")
            page.locator("#review").click()
            page.locator("#confirmPlan").click()
            expect(page.locator("#matchCount")).to_have_text("0 of 0")
            page.locator("#language").select_option("ky")
            page.locator("#query").fill("1048")
            expect(page.locator(".ticket")).to_have_count(1)
            page.locator(".ticket").click()
            expect(page.locator(".message")).to_contain_text("шилтеме")
            page.locator("[name=resolution]").fill("Reissued the invitation.")
            page.get_by_role("button", name="Resolve ticket").click()
            expect(page.locator("#popup")).not_to_be_visible()
            expect(page.locator(".ticket")).to_have_count(0)
            page.locator("#add").click()
            page.locator("[name=customer]").fill("Demo")
            page.locator("[name=subject]").fill("Language <test>")
            page.locator("[name=message]").fill("Кыргыз тили")
            page.get_by_role("button", name="Create ticket").click()
            expect(page.locator("#matchCount")).to_have_text("1 of 1")
            page.reload()
            expect(page.locator(".ticket").filter(has_text="Language <test>")).to_have_count(1)
            assert not errors, errors
            print(f"{width}px scenario passed")
        finally:
            page.close()
            http.shutdown()
            thread.join()


def offline_preview(browser):
    page = browser.new_page(viewport={"width": 393, "height": 850})
    page.goto((Path(__file__).resolve().parents[1] / "preview.html").as_uri())
    expect(page.locator("#score")).to_have_text("5 / 7")
    page.get_by_role("checkbox", name="Kamila Bek").check()
    expect(page.locator("#score")).to_have_text("7 / 7")
    page.get_by_role("checkbox", name="Aida Tokto").uncheck()
    expect(page.locator("#score")).to_have_text("6 / 7")
    page.locator("#reset").click()
    expect(page.locator("#score")).to_have_text("5 / 7")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.close()
    print("Offline preview passed")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        for size in (1440, 393):
            scenario(chromium, size)
        offline_preview(chromium)
        chromium.close()
