"""Closed polygon axis constraints, real mouse editing and native geometry."""
import math,os,tempfile,threading,json
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(t,find_solver())
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
   page=browser.new_page(viewport={"width":1366,"height":768});errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
   page.goto(f"http://127.0.0.1:{srv.server_port}/?module=cad")
   page.click('[data-ribbon="sketch"]');expect(page.locator("#sketchCanvas")).to_be_visible();page.click("#skPolygon");page.click("#skFit")
   page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
   def at(x,y):
    b=page.locator("#sketchCanvas").bounding_box();return (b["x"]+b["width"]/2+x*2.2,b["y"]+b["height"]/2-y*2.2)
   def point(x,y):page.mouse.click(*at(x,y))
   def drag(a,b):
    page.mouse.move(*at(*a));page.mouse.down();page.mouse.move(*at(*b),steps=10);page.mouse.up()
   for xy in [(-50,-30),(45,-20),(55,30),(-50,35)]:point(*xy)
   page.click("#skClose");expect(page.locator("#skDof")).to_contain_text("8")
   page.click("#skConstraintOpen")
   page.select_option("#skConstraintVertex",value="v0");page.click("#skFixVertex")
   page.select_option("#skConstraintVertex",value="v1");expect(page.locator("#skConstraintVertex")).to_have_value("v1");expect(page.locator("#skFixVertex")).to_be_enabled();page.click("#skFixVertex")
   page.select_option("#skConstraintEdge",value="0");page.click("#skHorizontal")
   expect(page.locator("#skConstraintMessage")).to_contain_text("Ditolak")
   expect(page.locator("[data-sk-constraint-remove]")).to_have_count(2)
   page.click('[data-sk-constraint-remove="1"]');page.click('[data-sk-constraint-remove="0"]')
   expect(page.locator("#skDof")).to_contain_text("8")
   # Click the slanted bottom edge in canvas, apply horizontal.
   point(-2.5,-25);expect(page.locator("#skConstraintEdge")).to_have_value("0")
   page.click("#skHorizontal");expect(page.locator("#skDof")).to_contain_text("7")
   page.select_option("#skConstraintEdge",value="1");page.click("#skVertical")
   expect(page.locator("#skDof")).to_contain_text("6")
   page.select_option("#skConstraintEdge",value="2");page.click("#skHorizontal")
   page.select_option("#skConstraintEdge",value="3");page.click("#skVertical")
   expect(page.locator("#skDof")).to_contain_text("4")
   page.select_option("#skConstraintVertex",value="v0");page.click("#skFixVertex")
   expect(page.locator("#skDof")).to_contain_text("2")
   page.click("#skUndo");expect(page.locator("#skDof")).to_contain_text("4")
   page.click("#skRedo");expect(page.locator("#skDof")).to_contain_text("2")
   # Moving upper-right corner propagates x/y equalities to adjacent vertices.
   drag((45,30),(70,50));expect(page.locator("#skDof")).to_contain_text("2")
   # Locked lower-left cannot be displaced.
   drag((-50,-30),(-65,-45))
   page.click("#skSave");expect(page.locator("#dialogContent")).to_contain_text("Draf sketsa disimpan")
   d=srv.app.sketch_draft();assert d["points"]==[[-50,-30],[70,-30],[70,50],[-50,50]],d
   assert len(d["constraints"])==5,d
   page.click("#dialogClose")
   # Reload: no hidden reset of graph or coordinates.
   page.reload();page.click('[data-ribbon="sketch"]');expect(page.locator("#skDof")).to_contain_text("2")
   expect(page.locator("[data-sk-constraint-remove]")).to_have_count(5)
   page.click("#skConstraintOpen");page.screenshot(path="build/Arus17-constraints.png")
   page.fill("#skHeight","30");page.locator("#skHeight").blur();page.click("#skExtrudeTop")
   expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
   assert math.isclose(srv.app.cad_meta()["volume_m3"],120*80*30e-9,rel_tol=1e-6)
   assert not errors,errors
   browser.close()
 finally:srv.shutdown();srv.server_close()
print("PASS H/V graph, fixed anchor, free-coordinate count, drag propagation, persisted graph and exact OCC volume")
