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
   # Actual second editable region, overlapping first with separate sizing and transition.
   page.select_option("#cadRegionCount","3");expect(page.locator("#viewroot")).to_have_attribute("data-region-count","3");page.select_option("#cadRegionCount","2");expect(page.locator("#viewroot")).to_have_attribute("data-region-count","2")
   for i,v in enumerate([40,90,15,65,15,35]):page.fill(f"#cadBox2_{i}",str(v))
   page.fill("#cadBox2_Ratio","0.55");page.fill("#cadBox2_Transition","6")
   page.fill("#cadBox2_1","0");expect(page.locator("#cadMeshTop")).to_be_disabled();expect(page.locator("#cadMeshEstimate")).to_contain_text("#2")
   page.fill("#cadBox2_1","90");expect(page.locator("#cadMeshTop")).to_be_enabled();expect(page.locator("#viewroot")).to_have_attribute("data-region-count","2")
   page.screenshot(path="build/Arus-multi-region-controls.png");page.click("#cadMeshTop")
   for _ in range(240):
    if srv.app.cad_meta().get("mesh_regions_stats"):break
    page.wait_for_timeout(100)
   m=srv.app.cad_meta();assert len(m["mesh_controls"]["local_boxes"])==2;assert m["mesh_controls"]["local_boxes"][1]["ratio"]==.55
   result=m["mesh_regions_stats"];assert result["overlap_cells"]>0;assert result["union_cells"]<sum(r["inside_cells"] for r in result["regions"])
   expect(page.locator("#cadRegionResult")).to_contain_text("Sel unik dalam gabungan region",timeout=15000);expect(page.locator("#cadRegionCount")).to_have_value("2")
   page.select_option("#cadRegionInspect","1");page.click("#cadRegionSlice");expect(page.locator("#viewbadge")).to_contain_text("volume");page.locator("#cadRegionResult").scroll_into_view_if_needed();page.screenshot(path="build/Arus-multi-region-result.png")
   page.reload();expect(page.locator("#cadRegionCount")).to_have_value("2");expect(page.locator("#cadBox2_Ratio")).to_have_value("0.55")
   assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print("PASS mesh region UI actual native single and multi-box fields, invalid bounds, overlap/union counts, slice and persisted controls")
