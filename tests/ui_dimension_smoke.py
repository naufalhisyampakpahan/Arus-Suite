"""Driving H/V lengths via the installed editor, persistence, conflict rollback, and native OCC extrusion."""
import math,os,tempfile,threading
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
   def dof(n):expect(page.locator("#skDof")).to_have_text(f"DOF koordinat bebas: {n}")
   def choose(e):page.select_option("#skConstraintEdge",value=str(e))
   def length(e,v):choose(e);page.fill("#skEdgeLength",str(v));page.click("#skSetLength")
   def msg(text):expect(page.locator("#skConstraintMessage")).to_contain_text(text)
   for xy in [(-50,-30),(40,-30),(40,30),(-50,30)]:point(*xy)
   page.click("#skClose");page.click("#skConstraintOpen");dof(8)
   expect(page.locator("#skSetLength")).to_be_disabled();expect(page.locator("#skLengthWhy")).to_contain_text("Aktifkan H atau V")
   for e,k in [(0,"Horizontal"),(1,"Vertical"),(2,"Horizontal"),(3,"Vertical")]:choose(e);page.click("#sk"+k)
   dof(4);page.select_option("#skConstraintVertex",value="v0");page.click("#skFixVertex");dof(2)
   length(0,120);dof(1);drag((70,30),(90,40));dof(1);length(1,80);dof(0)
   # Lock all coordinates. An attempted drag cannot change the fixed profile.
   drag((70,50),(85,65));dof(0);msg("tertahan")
   choose(0);expect(page.locator("#skEdgeLength")).to_have_value("120")
   length(0,0);msg("Masukkan panjang");dof(0)
   length(0,2000);msg("melewati batas");dof(0)
   # Opposite edge length is redundant if consistent, and rejected if inconsistent.
   length(2,120);dof(0);expect(page.locator("[data-sk-constraint-remove]")).to_have_count(8)
   length(2,119);msg("bertentangan");dof(0);expect(page.locator("#skEdgeLength")).to_have_value("119")
   page.locator("#skConstraintMessage").scroll_into_view_if_needed();page.screenshot(path="build/Arus24-conflict.png")
   # Undo/redo the redundant constraint. Edit an active dimension after removing the redundant opposite edge.
   page.click("#skUndo");expect(page.locator("[data-sk-constraint-remove]")).to_have_count(7)
   page.click("#skRedo");expect(page.locator("[data-sk-constraint-remove]")).to_have_count(8)
   page.click('[data-sk-constraint-remove="7"]');length(0,130);dof(0)
   # A dimension change that would put a genuine inner circle outside must fail transactionally.
   page.locator("#skInnerPanel > summary").click()
   page.fill("#skHoleX","75");page.fill("#skHoleY","40");page.fill("#skHoleR","3");page.click("#skHoleApply")
   expect(page.locator("[data-hole-remove]")).to_have_count(1)
   length(0,120);msg("profil/lubang tidak valid");dof(0)
   expect(page.locator("[data-hole-remove]")).to_have_count(1);choose(0);expect(page.locator("#skEdgeLength")).to_have_value("130")
   page.click('[data-hole-remove="0"]')
   page.click("#skSave");expect(page.locator("#dialogContent")).to_contain_text("Draf sketsa disimpan")
   d=srv.app.sketch_draft();assert d["points"]==[[-50,-30],[80,-30],[80,50],[-50,50]],d
   assert len(d["constraints"])==7 and d["constraints"][-1]=={"kind":"length","edge":0,"delta":130},d
   page.click("#dialogClose")
   page.reload();page.click('[data-ribbon="sketch"]');dof(0);page.click("#skConstraintOpen");choose(0)
   expect(page.locator("#skEdgeLength")).to_have_value("130")
   page.screenshot(path="build/Arus24-dimensions.png")
   # Removing the axis also removes its dependent dimension; undo restores both.
   page.click('[data-sk-constraint-remove="0"]');msg("bergantung");dof(2);expect(page.locator("#skSetLength")).to_be_disabled()
   page.click("#skUndo");dof(0)
   page.fill("#skHeight","30");page.locator("#skHeight").blur();page.click("#skExtrudeTop")
   expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
   assert math.isclose(srv.app.cad_meta()["volume_m3"],130*80*30e-9,rel_tol=1e-6),srv.app.cad_meta()
   assert not errors,errors
   browser.close()
 finally:srv.shutdown();srv.server_close()
print("PASS installed editor driving H/V length, dependent removal, locked drag, conflict, persistence, and exact OCC volume")
