"""Playwright through normal CAD and Flow screens, including failed-check diagnostic navigation."""
import os,tempfile,threading,math
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,Handler,ThreadingHTTPServer
from arus.core import find_solver
with tempfile.TemporaryDirectory() as t:
    srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(t,find_solver())
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage"])
            ctx=browser.new_context(viewport={"width":1440,"height":900});errors=[]
            ctx.on("page",lambda pg:pg.on("pageerror",lambda err:errors.append(str(err))))
            url=f"http://127.0.0.1:{srv.server_port}/?module="
            cad=ctx.new_page();cad.goto(url+"cad");cad.click("#openSketchPanel");expect(cad.locator("#sketchCanvas")).to_be_visible()
            expect(cad.locator("#skExtrudeTop")).to_be_disabled()
            cad.click("#whyBtn");expect(cad.locator("#dialogContent")).to_contain_text("Tutup profil");cad.click("#dialogClose")
            cad.click("#skRectangle")
            def point(x,y):
                box=cad.locator("#sketchCanvas").bounding_box();cad.mouse.click(box["x"]+box["width"]/2+x*2.2,box["y"]+box["height"]/2-y*2.2)
            point(-50,-30);point(50,30)
            cad.click("#skHoleMode");point(0,0);point(10,0);expect(cad.locator("#skHoleMessage")).to_contain_text("1")
            cad.click("#skHoleMode");cad.fill("#skHeight","40");cad.locator("#skHeight").blur()
            cad.screenshot(path="build/Arus12-sketch-inner-profile.png");cad.click("#skExtrudeTop")
            expect(cad.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
            assert math.isclose(srv.app.cad_meta()["volume_m3"],(6000-math.pi*100)*40e-9)
            cad.click('[data-cadtool="parametric"]');expect(cad.locator("#paramFields")).to_be_visible()
            cad.fill('[data-param="height"]',"70");cad.screenshot(path="build/Arus12-editable-timeline.png");cad.click("#paramRebuild")
            expect(cad.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
            # Rebuild is async; assert active step actually has new height.
            expect(cad.locator('[data-cad="height"]')).to_have_value("70",timeout=45000)
            assert math.isclose(srv.app.cad_meta()["volume_m3"],(6000-math.pi*100)*70e-9)
            wb=ctx.new_page();wb.goto(url+"workbench");wb.click("#quickNew");wb.fill("#newName","Diagnostic QA");wb.select_option("#newTemplate","channel");wb.click("#createConfirm")
            flow=ctx.new_page();flow.goto(url+"flow");flow.click('[data-stage="solve"]')
            flow.fill("#maxIter","1");flow.fill("#tol","0.000000000001");flow.click("#saveSolve");flow.click("#dialogClose")
            flow.click("#startSolve");expect(flow.locator("#phaseTag")).to_contain_text("DIAGNOSTIK",timeout=45000)
            expect(flow.locator("#solveBanner")).to_contain_text("CEK SOLVER GAGAL")
            expect(flow.locator("#nextBtn")).to_be_enabled();flow.screenshot(path="build/Arus12-solver-diagnostic.png")
            with flow.expect_popup() as popup:flow.click("#nextBtn")
            post=popup.value;expect(post.locator(".diagnostic-flag")).to_be_visible(timeout=15000)
            expect(post.locator("#viewbadge")).to_contain_text("speed",timeout=15000)
            post.screenshot(path="build/Arus12-post-diagnostic.png")
            assert (srv.app.result["solves"][-1]["converged"] is False and srv.app.grid is not None)
            assert not errors,errors
            print("PASS actual GUI: locked reason, inner profiles, editable timeline, nonconverged fields visible as diagnostic.")
            browser.close()
    finally:srv.shutdown();srv.server_close()
