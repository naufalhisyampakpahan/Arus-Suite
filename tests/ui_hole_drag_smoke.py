"""Direct multi-hole editing through ordinary mouse gestures and native OCC."""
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
   page.click('[data-ribbon="sketch"]');expect(page.locator("#sketchCanvas")).to_be_visible();page.click("#skRectangle");page.click("#skFit")
   page.evaluate("new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
   def at(x,y):
    b=page.locator("#sketchCanvas").bounding_box()
    return (b["x"]+b["width"]/2+x*2.2,b["y"]+b["height"]/2-y*2.2)
   def point(x,y):page.mouse.click(*at(x,y))
   def drag(a,b):
    page.mouse.move(*at(*a));page.mouse.down();page.mouse.move(*at(*b),steps=10);page.mouse.up()
   point(-60,-40);point(60,40)
   page.click("#skHoleMode");point(-25,0);point(-15,0);point(25,0);point(35,0)
   page.click("#skHoleMode")
   expect(page.locator("[data-hole-edit]")).to_have_count(2)
   drag((-25,0),(-30,10));expect(page.locator("#skHoleX")).to_have_value("-30");expect(page.locator("#skHoleY")).to_have_value("10")
   drag((-20,10),(-15,10));expect(page.locator("#skHoleR")).to_have_value("15")
   page.click("#skUndo");page.click('[data-hole-edit="0"]');expect(page.locator("#skHoleR")).to_have_value("10")
   page.click("#skRedo");page.click('[data-hole-edit="0"]');expect(page.locator("#skHoleR")).to_have_value("15")
   # Drag first hole into second: invalid preview blocks build; release rolls back.
   page.mouse.move(*at(-30,10));page.mouse.down();page.mouse.move(*at(25,0),steps=10)
   expect(page.locator("#skExtrudeTop")).to_be_disabled();page.mouse.up()
   expect(page.locator("#skHoleMessage")).to_contain_text("Dibatalkan")
   expect(page.locator("#skHoleX")).to_have_value("-30");expect(page.locator("#skExtrudeTop")).to_be_enabled()
   # Keyboard undo / redo yields the same geometry without touching numeric fields.
   page.locator("#sketchCanvas").click(position={"x":15,"y":120});page.keyboard.press("Control+z")
   page.click('[data-hole-edit="0"]');expect(page.locator("#skHoleR")).to_have_value("10")
   page.keyboard.press("Control+y");page.click('[data-hole-edit="0"]');expect(page.locator("#skHoleR")).to_have_value("15")
   page.fill("#skHeight","30");page.locator("#skHeight").blur();page.screenshot(path="build/Arus16-hole-drag.png")
   page.click("#skExtrudeTop");expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
   meta=srv.app.cad_meta();assert math.isclose(meta["volume_m3"],(120*80-math.pi*(225+100))*30e-9,rel_tol=1e-6),meta
   assert meta["parameters"]["holes"][0]=={"x":-30,"y":10,"radius":15},meta["parameters"]
   # Off-grid start still closes after grid changes; raw hit, not rounded coordinate.
   page.click('[data-ribbon="sketch"]');expect(page.locator("#sketchCanvas")).to_be_visible()
   page.click("#skPolygon");page.click("#skReset");page.click("#skFit")
   page.select_option("#skSnap","5");point(5,5);point(65,5);point(65,45)
   page.select_option("#skSnap","20");page.mouse.move(*at(5,5))
   expect(page.locator("#skHint")).to_contain_text("Snap ke titik awal")
   point(5,5);expect(page.locator("#skExtrudeTop")).to_be_enabled();page.screenshot(path="build/Arus16-endpoint-snap.png")
   page.fill("#skHeight","30");page.locator("#skHeight").blur();page.click("#skExtrudeTop")
   expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
   for _ in range(150):
    if srv.app.cad_meta()["parameters"].get("points")==[[5,5],[65,5],[65,45]]:break
    page.wait_for_timeout(100)
   assert math.isclose(srv.app.cad_meta()["volume_m3"],60*40/2*30e-9,rel_tol=1e-6),srv.app.cad_meta()["parameters"]
   assert not errors,errors
   browser.close()
 finally:srv.shutdown();srv.server_close()
print("PASS two direct hole handles, radius, rejected overlap, undo/redo, exact native solid volume, off-grid endpoint snap")
