"""Actual browser corner treatment, tangent preview, invalid radius and native CFD."""
from playwright.sync_api import sync_playwright,expect
import tempfile,threading,os,math
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
   page=ctx.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');page.click('#openSketchPanel');expect(page.locator('#sketchCanvas')).to_be_visible();page.wait_for_timeout(300)
   def point(x,y):
    b=page.locator('#sketchCanvas').bounding_box();page.mouse.click(b['x']+b['width']/2+x*2.2,b['y']+b['height']/2-y*2.2)
   page.click('#skRectangle');point(-60,-40);point(60,40);page.locator('#skCornerPanel').evaluate('(e)=>e.open=true')
   page.select_option('#skCornerVertex','0');page.fill('#skCornerSize','12');page.click('#skCornerApply');expect(page.locator('[data-corner-edit]')).to_have_count(1)
   page.select_option('#skCornerVertex','2');page.select_option('#skCornerKind','chamfer');page.fill('#skCornerSize','8');page.click('#skCornerApply');expect(page.locator('[data-corner-edit]')).to_have_count(2);expect(page.locator('#skHoleMode')).to_be_disabled()
   page.select_option('#skCornerVertex','1');page.select_option('#skCornerKind','fillet');page.fill('#skCornerSize','500');page.click('#skCornerApply');expect(page.locator('#skCornerStatus')).to_contain_text('overlap');expect(page.locator('[data-corner-edit]')).to_have_count(2)
   page.click('#skUndo');expect(page.locator('[data-corner-edit]')).to_have_count(1);page.click('#skRedo');expect(page.locator('[data-corner-edit]')).to_have_count(2);page.screenshot(path='build/Arus-corner-sketch-preview.png')
   page.fill('#skHeight','100');page.locator('#skHeight').blur();page.click('#skSave');page.wait_for_selector('dialog[open]');page.click('#dialogClose');assert len(w.sketch_draft()['corner_features'])==2
   page.reload();page.click('#openSketchPanel');expect(page.locator('[data-corner-edit]')).to_have_count(2);expect(page.locator('#skExtrude')).to_be_enabled();page.click('#skExtrude');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);m=w.cad_meta();expected=(9600-(144-math.pi*144/4)-32)*100e-9;assert m['parameters']['shape']=='polygon_corner_extrude';assert math.isclose(m['volume_m3'],expected,rel_tol=1e-6);page.screenshot(path='build/Arus-corner-sketch-solid.png')
   with page.expect_popup() as pop:page.click('#goMesh')
   mesh=pop.value;expect(mesh.locator('#meshCAD')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','12');mesh.click('#meshCAD');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
   with mesh.expect_popup() as pop:mesh.click('#nextBtn')
   flow=pop.value;expect(flow.locator('#density')).to_be_visible(timeout=15000);flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
   with flow.expect_popup() as pop:flow.click('#nextBtn')
   post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.screenshot(path='build/Arus-corner-sketch-flow.png');assert not errors,errors;print('CORNER SKETCH BROWSER',w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations']);browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual 2D tangent corner editing, illegal radius, undo/draft, exact CAD and native CFD')
