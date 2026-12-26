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
   for xy in [(-50,-40),(50,-40),(50,0),(10,0),(10,40),(-50,40)]:point(*xy)
   page.click("#skClose");page.click("#skConstraintOpen");dof(12)
   for e,k in [(0,"Horizontal"),(1,"Vertical"),(2,"Horizontal"),(3,"Vertical"),(4,"Horizontal"),(5,"Vertical")]:
    choose(e);page.click("#sk"+k)
   dof(6);page.select_option("#skConstraintVertex",value="v0");page.click("#skFixVertex");dof(4)
   for e,v,n in [(0,120,3),(1,40,2),(2,50,1),(3,50,0)]:length(e,v);dof(n)
   # A larger notch crosses the vertical side. The preceding valid drawing must remain.
   length(2,150);msg("profil/lubang tidak valid");dof(0)
   choose(2);expect(page.locator("#skEdgeLength")).to_have_value("50")
   page.click("#skSave");expect(page.locator("#dialogContent")).to_contain_text("Draf sketsa disimpan")
   d=srv.app.sketch_draft();assert d["points"]==[[-50,-40],[70,-40],[70,0],[20,0],[20,50],[-50,50]],d
   assert len(d["constraints"])==11,d
   page.click("#dialogClose");page.click("#skFit");page.screenshot(path="build/Arus24-L-profile.png")
   page.fill("#skHeight","30");page.locator("#skHeight").blur();page.click("#skExtrudeTop")
   expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
   assert math.isclose(srv.app.cad_meta()["volume_m3"],8300*30e-9,rel_tol=1e-6),srv.app.cad_meta()
   expect(page.locator("#sketchCanvas")).to_have_count(0,timeout=15000)
   expect(page.locator("#viewroot canvas")).to_be_visible(timeout=15000)
   page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
   page.screenshot(path="build/Arus24-L-solid.png")
   assert not errors,errors
   browser.close()
 finally:srv.shutdown();srv.server_close()
print("PASS concave six-vertex L profile, four independent lengths, crossing rollback, and exact OCC volume")
