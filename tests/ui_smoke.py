from playwright.sync_api import sync_playwright, expect
import re
from pathlib import Path
import time,threading,tempfile,os
from arus.server import ThreadingHTTPServer,Handler,Workbench
from arus.core import find_solver
temp=tempfile.TemporaryDirectory()
srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(temp.name,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{srv.server_port}/"
OUT=Path("build")
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.environ.get("CHROME_TEST_EXE",str(Path(".tools/chrome-test/chrome-headless-shell-linux64/chrome-headless-shell").resolve())),headless=True,args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader","--disable-dev-shm-usage"])
    page=browser.new_page(viewport={"width":1440,"height":900},device_scale_factor=1)
    errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    page.on("console",lambda m:print("CONSOLE",m.type,m.text[:180]) if m.type=="error" else None)
    page.goto(url);page.wait_for_selector("#nav [data-stage]")
    assert "Mulai proyek" in page.locator("#pageTitle").text_content()
    page.screenshot(path=str(OUT/"App-Project.png"))
    page.select_option("#locale","en");expect(page.locator("#pageTitle")).to_contain_text("Start project",timeout=8000)
    page.select_option("#locale","id");expect(page.locator("#pageTitle")).to_contain_text("Mulai proyek",timeout=8000)
    page.click("[data-stage=physics]");page.wait_for_selector("#density")
    page.fill("#density","1.2");page.click("#savePhysics");page.wait_for_selector("dialog[open]");assert "Revisi" in page.locator("#dialogContent").inner_text();page.click("#dialogClose")
    page.click("[data-stage=geometry]");page.wait_for_selector("#saveDim")
    expect(page.locator("#viewbadge")).to_contain_text("Domain geometris");page.click("[data-stage=mesh]");page.click("#meshRun");expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
    page.wait_for_selector("#viewroot canvas",timeout=15000)
    expect(page.locator("#viewbadge")).to_have_text(re.compile(".{3,}"),timeout=15000)
    page.screenshot(path=str(OUT/"App-Mesh.png"))
    page.click("#runBtn");expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=60000)
    expect(page.locator("#pageTitle")).to_contain_text("Hasil aliran",timeout=10000)
    page.wait_for_selector("#viewroot canvas")
    expect(page.locator("#viewbadge")).to_contain_text("speed",timeout=15000)
    page.select_option("#displayMode","slice");page.check("#streams")
    page.wait_for_timeout(1800)
    page.click("#playTrace");page.wait_for_timeout(500)
    page.screenshot(path=str(OUT/"App-Results.png"))
    with page.expect_download(timeout=15000) as video:page.click("#recordView")
    video.value.save_as(str(OUT/"Arus-steady-traces.webm"));assert (OUT/"Arus-steady-traces.webm").stat().st_size>1000
    page.click("[data-stage=report]");page.wait_for_selector("#exportReport");assert "Ya" in page.locator("#central").inner_text()
    page.screenshot(path=str(OUT/"App-Report.png"))
    with page.expect_download() as dl:page.click("#exportReport")
    dl.value.save_as(str(OUT/"Actual-CFD-Report.html"));assert "Limitations" in (OUT/"Actual-CFD-Report.html").read_text()
    page.click("[data-stage=project]");page.click("#runHistory");page.wait_for_selector("[data-run]:not([disabled])");page.locator("[data-run]:not([disabled])").first.click();expect(page.locator("#pageTitle")).to_contain_text("Hasil aliran",timeout=10000)
    print("PAGE_ERRORS",errors);assert not errors,errors
    print("PASS: project, locale ID/EN, safe revision, mesh, solver, result geometry, trace animation, report export")
    browser.close()
    srv.shutdown();srv.server_close();temp.cleanup()

