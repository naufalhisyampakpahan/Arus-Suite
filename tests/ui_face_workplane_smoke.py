"""Real GUI face pick, projected boundary, mouse sketch, native join and invalid cut."""
import os,tempfile,threading,time
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
def wait(w):
 for _ in range(300):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-10:]
with tempfile.TemporaryDirectory() as td:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(td,find_solver());w=srv.app
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  w.cad_start('build',dict(shape='box',length=100,width=80,height=50));wait(w);original=w.cad_ref
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
   page=b.new_page(viewport={'width':1366,'height':768});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   url=f'http://127.0.0.1:{srv.server_port}/?module=cad';page.goto(url)
   page.click('[data-ribbon=workplane]');expect(page.locator('#facePlaneStart')).to_be_disabled()
   page.click('#cadTop');box=page.locator('#viewroot canvas').bounding_box();page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2)
   expect(page.locator('#facePlaneStart')).to_be_enabled()
   top=next(f for f in w.cad_workplanes()['faces'] if f['normal'][2]>.99)
   expect(page.locator('#facePlanePick')).to_have_value(str(top['id']));page.screenshot(path='build/Arus20-face-pick.png')
   page.click('#facePlaneStart');expect(page.locator('#skPlaneBadge')).to_contain_text('MUKA');expect(page.locator('#skPlane')).to_be_disabled()
   page.click('#skRectangle')
   cv=page.locator('#sketchCanvas').bounding_box()
   sc=max(.2,min(12,(cv['width']-110)/100,(cv['height']-100)/80))
   cx=cv['x']+cv['width']/2;cy=cv['y']+cv['height']/2
   page.mouse.click(cx-10*sc,cy+15*sc);page.mouse.click(cx+10*sc,cy-15*sc)
   expect(page.locator('#skExtrudeTop')).to_be_enabled();page.screenshot(path='build/Arus20-face-sketch.png')
   page.click('#skExtrudeTop');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
   expect(page.locator('#sketchCanvas')).to_have_count(0,timeout=15000)
   assert abs(w.cad_meta()['volume_m3']-.000412)<1e-10,w.cad_meta()['feature_chain']
   assert original.exists();page.screenshot(path='build/Arus20-face-join.png')
   w.select_cad_revision(str(original.relative_to(w.project.folder)));page.reload()
   page.click('[data-ribbon=workplane]');page.select_option('#facePlanePick',str(top['id']))
   page.click('#facePlaneStart');page.select_option('#faceFeatureMode','cut');page.click('#skRectangle')
   cv=page.locator('#sketchCanvas').bounding_box();sc=max(.2,min(12,(cv['width']-110)/100,(cv['height']-100)/80))
   cx=cv['x']+cv['width']/2;cy=cv['y']+cv['height']/2
   page.mouse.click(cx+55*sc,cy+10*sc);page.mouse.click(cx+70*sc,cy-10*sc)
   expect(page.locator('#skExtrudeTop')).to_be_enabled();page.click('#skExtrudeTop')
   expect(page.locator('#faceFeatureError')).to_contain_text('footprint',timeout=60000);assert w.cad_ref==original
   page.click('#skReset');page.mouse.click(cx-10*sc,cy+15*sc);page.mouse.click(cx+10*sc,cy-15*sc)
   expect(page.locator('#skExtrudeTop')).to_be_enabled();page.click('#skExtrudeTop')
   expect(page.locator('#sketchCanvas')).to_have_count(0,timeout=60000);assert abs(w.cad_meta()['volume_m3']-.000388)<1e-10
   page.screenshot(path='build/Arus20-face-cut.png')
   # A curved face must not open the editor.
   w.cad_start('build',dict(shape='pipe',diameter=100,length=150));wait(w);page.reload()
   page.click('[data-ribbon=workplane]');expect(page.locator('#facePlanePick')).to_be_visible()
   cyl=next(f for f in w.cad_workplanes()['faces'] if not f['planar'])
   page.select_option('#facePlanePick',str(cyl['id']));expect(page.locator('#facePlaneStart')).to_be_disabled();expect(page.locator('#facePlaneInfo')).to_contain_text('melengkung')
   assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print('PASS face picker direct 3D click, mouse rectangle, exact native join/cut, invalid footprint recovery and curved-face rejection')
