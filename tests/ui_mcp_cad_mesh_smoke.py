"""Actual new controls: settings -> generate and plane/dimension sketch -> native CAD mesh."""
import math, os, tempfile, threading
from playwright.sync_api import sync_playwright, expect
from arus.server import Workbench, ThreadingHTTPServer, Handler
from arus.core import find_solver

with tempfile.TemporaryDirectory() as temp:
    srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(temp,find_solver())
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage"])
            ctx=browser.new_context(viewport={"width":1366,"height":768});err=[]
            ctx.on("page",lambda pg:pg.on("pageerror",lambda e:err.append(str(e))))
            url=f"http://127.0.0.1:{srv.server_port}/?module="
            m=ctx.new_page();m.goto(url+"mesh")
            m.click("#meshResolution")
            m.fill("#mCount0","12");m.fill("#mCount1","4");m.fill("#mCount2","4")
            m.fill("#mBudget","100")
            expect(m.locator("#mGenerate")).to_be_disabled()
            m.fill("#mBudget","10000")
            expect(m.locator("#mGenerate")).to_be_enabled()
            m.screenshot(path="build/Arus-mesh-resolution-new.png")
            m.click("#mGenerate")
            expect(m.locator("#phaseTag")).to_have_text("SELESAI",timeout=30000)
            assert srv.app.snapshot()["quality_report"]["quality"]["cells"]==192
            cad=ctx.new_page();cad.goto(url+"cad")
            cad.click("#openSketchPanel");cad.click("#skRectangle")
            expect(cad.locator("#sketchCanvas")).to_be_visible()
            cad.select_option("#skPlane","YZ");cad.fill("#skOffset","15");cad.locator("#skOffset").blur()
            def point(x,y):
                b=cad.locator("#sketchCanvas").bounding_box()
                cad.mouse.click(b["x"]+b["width"]/2+x*2.2,b["y"]+b["height"]/2-y*2.2)
            point(0,0);point(30,20)
            expect(cad.locator("#skRectDims")).to_be_visible()
            cad.fill("#skWidth","40");cad.fill("#skLength","25");cad.click("#skApplyDims")
            cad.fill("#skHeight","30");cad.locator("#skHeight").blur()
            expect(cad.locator("#skPlaneBadge")).to_have_text("YZ / 15 mm")
            cad.screenshot(path="build/Arus-cad-plane-new.png")
            cad.click("#skExtrudeTop");expect(cad.locator("#cadShape")).to_have_value("extrude",timeout=30000);expect(cad.locator("#phaseTag")).to_have_text("SELESAI",timeout=30000)
            assert math.isclose(srv.app.cad_meta()["volume_m3"],40*25*30e-9)
            assert srv.app.cad_meta()["parameters"]["plane"]=="YZ"
            expect(m.locator("#cadMeshSize")).to_be_visible(timeout=15000)
            expect(m.locator("#meshResolution")).to_have_count(0)
            m.fill("#cadMeshSize","1");m.fill("#cadBudget","1000")
            expect(m.locator("#meshCAD")).to_be_disabled()
            m.fill("#cadMeshSize","10");m.fill("#cadBudget","20000")
            expect(m.locator("#meshCAD")).to_be_enabled()
            m.screenshot(path="build/Arus-cad-mesh-new.png")
            m.click("#cadMeshTop");expect(m.locator("#downloadMesh")).to_be_visible(timeout=30000);expect(m.locator("#phaseTag")).to_have_text("SELESAI",timeout=30000)
            assert srv.app.snapshot()["quality_report"]["quality"]["cells"]>0
            wb=ctx.new_page();wb.goto(url+"workbench")
            wb.click("#quickNew");wb.fill("#newName","Plate refined");wb.select_option("#newTemplate","plate-exchanger");wb.click("#createConfirm")
            expect(m.locator("#meshResolution")).to_be_visible(timeout=15000);m.click("#meshResolution")
            expect(m.locator("#alignedRefine")).to_be_visible();m.fill("#alignedRefine","1");m.fill("#alignedBudget","50000")
            expect(m.locator("#alignedGenerate")).to_be_enabled()
            m.screenshot(path="build/Arus-aligned-refine.png")
            m.click("#alignedGenerate")
            expect(m.locator("#meshScalar")).to_be_visible(timeout=30000)
            assert srv.app.snapshot()["quality_report"]["quality"]["cells"]==44800
            print("PASS: generated and CAD meshes; budget guard; YZ rectangle; aligned multizone refinement to 44800 cells")
            assert not err,err
            browser.close()
    finally:
        srv.shutdown();srv.server_close()
