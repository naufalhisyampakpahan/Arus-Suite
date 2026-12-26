"""Read-only real solver catalogue, filters, locale, missing-engine behavior."""
import os,tempfile,threading
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
    srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(t,find_solver())
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            b=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
            page=b.new_page(viewport={"width":1366,"height":768})
            err=[];page.on("pageerror",lambda e:err.append(str(e)))
            url=f"http://127.0.0.1:{srv.server_port}"
            page.goto(url+"/?module=workbench")
            # No token, no catalogue.
            assert page.request.get(url+"/api/capabilities").status==403
            before=srv.app.revision()
            page.click("#nativeCapabilitiesWB")
            expect(page.locator("#capSummary")).to_have_text("FoehnCraft 2.3.0 · 61 perintah · 23 kelompok")
            expect(page.locator("[data-cap-id]")).to_have_count(61)
            page.select_option("#capCategory","chemistry")
            expect(page.locator("[data-cap-id]")).to_have_count(5)
            page.fill("#capSearch","chemistry.reactor")
            expect(page.locator("[data-cap-id]")).to_have_count(1)
            expect(page.locator('[data-cap-id="chemistry.reactor"]')).to_contain_text("Belum terverifikasi")
            page.select_option("#capStatus","workflow")
            expect(page.locator("[data-cap-id]")).to_have_count(0)
            page.select_option("#capCategory","all");page.fill("#capSearch","flow.run")
            expect(page.locator("[data-cap-id]")).to_have_count(1)
            expect(page.locator('[data-cap-id="flow.run"]')).to_contain_text("Alur setara teruji")
            page.select_option("#capStatus","all");page.fill("#capSearch","");page.select_option("#capCategory","all")
            page.screenshot(path="build/Arus15-capabilities.png")
            page.click("#capClose")
            assert srv.app.revision()==before
            page.select_option("#locale","en");page.click("#nativeCapabilitiesWB")
            expect(page.locator("#capSummary")).to_have_text("FoehnCraft 2.3.0 · 61 tools · 23 categories")
            page.click("#capClose")
            srv.app.exe=None;page.reload();expect(page.locator("#nativeCapabilitiesWB")).to_be_disabled()
            page.click("#whyBtn");expect(page.locator("#dialogContent")).to_contain_text("Select the original FoehnCraft executable")
            assert not err,err
            b.close()
    finally:srv.shutdown();srv.server_close()
print("PASS capability registry from real native binary, filters, token, locale, no project mutation, missing solver")
