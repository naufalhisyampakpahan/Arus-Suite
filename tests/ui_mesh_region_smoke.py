"""Actual mesh-module local volume control with invalid region feedback."""
import os,tempfile,threading,time
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(t,find_solver())
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  srv.app.cad_start("build",{"shape":"box","length":100,"width":80,"height":50})
  for _ in range(300):
   if srv.app.phase!="running":break
   time.sleep(.1)
  assert srv.app.phase=="done"
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
   page=browser.new_page(viewport={"width":1366,"height":768});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
   page.goto(f"http://127.0.0.1:{srv.server_port}/?module=mesh")
   expect(page.locator("#cadBoxEnabled")).to_be_visible();page.check("#cadBoxEnabled")
   page.fill("#cadMeshSize","12");page.fill("#cadBudget","100000")
   for i,v in enumerate([25,75,20,60,10,40]):page.fill(f"#cadBox{i}",str(v))
   page.fill("#cadBoxRatio","0.4");page.fill("#cadBoxTransition","8")
   expect(page.locator("#viewroot")).to_have_attribute("data-region-preview","on")
   page.fill("#cadBox1","0");expect(page.locator("#cadMeshTop")).to_be_disabled()
   expect(page.locator(".region-overlay-label")).to_have_count(0)
   expect(page.locator("#cadMeshEstimate")).to_contain_text("Region")
   page.fill("#cadBox1","75");expect(page.locator("#cadMeshTop")).to_be_enabled();expect(page.locator(".region-overlay-label")).to_be_visible()
   page.locator("#cadBoxRatio").blur();page.screenshot(path="build/Arus18-mesh-region-controls.png")
   page.click("#cadMeshTop");expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=60000)
   for _ in range(150):
    if srv.app.cad_meta().get("mesh_region_stats"):break
    page.wait_for_timeout(100)
   m=srv.app.cad_meta();assert m["mesh_controls"]["local_box"]["bounds_mm"]==[25,75,20,60,10,40]
   assert m["mesh_region_stats"]["inside_cells"]>0
   expect(page.locator("#cadRegionResult")).to_be_visible(timeout=10000)
   expect(page.locator("#cadRegionResult")).to_contain_text("Sel dalam region")
   expect(page.locator("#cadBudget")).to_have_value("100000")
   page.click("#cadRegionSlice");expect(page.locator("#viewbadge")).to_contain_text("volume")
   expect(page.locator("#viewbadge")).to_contain_text("Z")
   page.locator("#cadRegionResult").scroll_into_view_if_needed()
   page.screenshot(path="build/Arus18-mesh-region-result.png")
   assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print("PASS mesh region UI actual native box field, invalid bounds, results and persisted controls")
