import os,math,tempfile,threading
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(t,find_solver())
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ["CHROME_TEST_EXE"],args=["--no-sandbox","--use-angle=swiftshader","--enable-unsafe-swiftshader"])
   ctx=browser.new_context(viewport={"width":1366,"height":768});page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
   page.goto(f"http://127.0.0.1:{srv.server_port}/?module=cad");expect(page.locator("#cadRibbon")).to_be_visible();page.click('[data-ribbon="curve"]');expect(page.locator("#curveCanvas")).to_be_visible()
   def point(x,y):
    b=page.locator("#curveCanvas").bounding_box();page.mouse.click(b["x"]+b["width"]/2+x*2.2,b["y"]+b["height"]/2-y*2.2)
   point(-40,-20);point(20,-20)
   page.click("#curveArc");point(40,0);point(20,20);page.click("#curveLine");point(-40,20);page.click("#curveClose")
   # Drag the arc toward an invalid collinear midpoint: block Build, show cause.
   def drag_curve(a,b):
    box=page.locator("#curveCanvas").bounding_box()
    def at(xy):return box["x"]+box["width"]/2+xy[0]*2.2,box["y"]+box["height"]/2-xy[1]*2.2
    page.mouse.move(*at(a));page.mouse.down();page.mouse.move(*at(b),steps=8);page.mouse.up()
   page.click("#curveEdit");drag_curve((40,0),(20,0))
   expect(page.locator("#curveBuild")).to_be_disabled()
   expect(page.locator("#curveMeasure")).to_contain_text("Segmen 2 tidak valid")
   page.click("#curveUndo");expect(page.locator("#curveBuild")).to_be_enabled()
   page.click("#curveRedo");expect(page.locator("#curveBuild")).to_be_disabled()
   page.keyboard.press("Control+z");expect(page.locator("#curveBuild")).to_be_enabled()
   page.screenshot(path="build/Arus14-curve-edit.png")
   expect(page.locator("#curveBuild")).to_be_enabled();page.fill("#curveHeight","50");page.locator("#curveHeight").blur();page.screenshot(path="build/Arus13-curve-sketch.png")
   page.click("#curveBuild");expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000);expect(page.locator("#cadShape")).to_have_value("curve_extrude")
   expected=(60*40+math.pi*20**2/2)*50e-9
   assert math.isclose(srv.app.cad_meta()["volume_m3"],expected,rel_tol=1e-6)
   page.screenshot(path="build/Arus13-curve-solid.png")
   page.click('[data-ribbon="curve"]');expect(page.locator("#curveCanvas")).to_be_visible();page.click("#curveClear");page.click("#curveLine");point(0,0)
   page.click("#curveBezier");point(0,20);point(40,20);point(40,0)
   page.click("#curveLine");point(0,0);page.click("#curveClose");page.click("#curveEdit")
   drag_curve((0,20),(0,30));expect(page.locator("#curveBuild")).to_be_enabled()
   page.click("#curveUndo");expect(page.locator("#curveBuild")).to_be_enabled()
   page.keyboard.press("Control+y");expect(page.locator("#curveBuild")).to_be_enabled()
   page.click("#curveUndo")
   # Moving explicitly closed start also moves final endpoint; undo preserves original.
   drag_curve((0,0),(-10,0));expect(page.locator("#curveBuild")).to_be_enabled()
   page.click("#curveUndo")
   drag_curve((0,20),(0,30));expect(page.locator("#curveStatus")).to_contain_text("XY 0, 30 mm")
   page.fill("#curveHeight","30");page.locator("#curveHeight").blur()
   page.screenshot(path="build/Arus13-bezier.png");page.click("#curveBuild")
   for _ in range(100):
    if srv.app.cad_meta()["parameters"].get("segments",[{}])[0].get("kind")=="bezier":break
    page.wait_for_timeout(100)
   assert math.isclose(srv.app.cad_meta()["volume_m3"],600*30e-9,rel_tol=1e-6),srv.app.cad_meta()["parameters"]
   assert srv.app.cad_meta()["parameters"]["segments"][0]["c1"]==[0,30]
   expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
   expect(page.locator("#cadShape")).to_have_value("curve_extrude")
   page.click('[data-ribbon="slot_extrude"]');expect(page.locator("#primCanvas")).to_be_visible()
   # Await canvas ResizeObserver after async CAD completion/layout changes.
   page.evaluate("new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
   def primpoint(x,y):
    box=page.locator("#primCanvas").bounding_box();page.mouse.click(box["x"]+box["width"]/2+x*2.2,box["y"]+box["height"]/2-y*2.2)
   primpoint(0,0);primpoint(40,0);primpoint(0,15);page.screenshot(path="build/Arus13-slot-draw.png");page.click("#primExtrude")
   expect(page.locator("#phaseTag")).to_have_text("SELESAI",timeout=45000)
   for _ in range(100):
    if srv.app.cad_meta()["parameters"]["shape"]=="slot_extrude":break
    page.wait_for_timeout(100)
   assert srv.app.cad_meta()["parameters"]["shape"]=="slot_extrude"
   assert math.isclose(srv.app.cad_meta()["volume_m3"],((80-30)*30+math.pi*15**2)*100e-9,rel_tol=1e-6),srv.app.cad_meta()["parameters"]
   page.click('[data-ribbon="ellipse_extrude"]');expect(page.locator("#primCanvas")).to_be_visible();page.evaluate("new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))");primpoint(0,0);primpoint(40,0);primpoint(0,25);page.screenshot(path="build/Arus13-ellipse-draw.png");page.click("#primExtrude")
   for _ in range(100):
    if srv.app.cad_meta()["parameters"]["shape"]=="ellipse_extrude":break
    page.wait_for_timeout(100)
   assert math.isclose(srv.app.cad_meta()["volume_m3"],math.pi*40*25*100e-9,rel_tol=1e-6)
   page.click('[data-ribbon="sketch"]');expect(page.locator("#sketchCanvas")).to_be_visible()
   page.click("#skRectangle");page.click("#skFit")
   def rectpoint(x,y):
    b=page.locator("#sketchCanvas").bounding_box();return (b["x"]+b["width"]/2+x*2.2,b["y"]+b["height"]/2-y*2.2)
   page.mouse.click(*rectpoint(-50,-30));page.mouse.click(*rectpoint(50,30));page.check("#skLockWidth")
   b=page.locator("#sketchCanvas").bounding_box();xy=rectpoint(50,30);page.mouse.move(*xy);page.mouse.down();page.mouse.move(xy[0]+30,xy[1]-44,steps=8);page.mouse.up()
   expect(page.locator("#skWidth")).to_have_value("100")
   expect(page.locator("#skStatus")).to_contain_text("DIMENSI DIKUNCI")
   assert not errors,errors
   print("PASS interactive curve handle edits, invalid arc rejection, undo/redo, exact edited Bézier volume, actual slot/ellipse and dimension locks")
   browser.close()
 finally:srv.shutdown();srv.server_close()
