"""Actual mouse polygon inner loops, open draft recovery/edit, native CAD and flow."""
from playwright.sync_api import sync_playwright,expect
import tempfile,threading,os,math
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(temp,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
   page=ctx.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');page.click('#openSketchPanel');expect(page.locator('#sketchCanvas')).to_be_visible();page.wait_for_timeout(300);scale=2.2
   def point(x,y):
    b=page.locator('#sketchCanvas').bounding_box();page.mouse.click(b['x']+b['width']/2+x*scale,b['y']+b['height']/2-y*scale)
   page.click('#skRectangle');point(-80,-60);point(80,60);expect(page.locator('#skExtrude')).to_be_enabled()
   page.click('#skPolyHoleMode')
   for x,y in [(-60,-40),(-20,-40),(-40,-10)]:point(x,y)
   expect(page.locator('#skExtrude')).to_be_disabled();page.click('#skPolyClose');expect(page.locator('[data-poly-edit]')).to_have_count(1);expect(page.locator('#skExtrude')).to_be_enabled()
   page.click('#skPolyHoleMode')
   for x,y in [(20,-40),(55,-40),(55,-15),(40,-15),(40,5),(20,5)]:point(x,y)
   page.click('#skPolyClose');expect(page.locator('[data-poly-edit]')).to_have_count(2)
   page.locator('#skInnerPanel').evaluate('(e)=>e.open=true');page.fill('#skHoleX','-20');page.fill('#skHoleY','30');page.fill('#skHoleR','8');page.click('#skHoleApply');expect(page.locator('[data-hole-edit]')).to_have_count(1)
   page.click('#skPolyHoleMode');point(20,30);point(40,30);expect(page.locator('#skExtrude')).to_be_disabled();page.click('#skSave');page.wait_for_selector('dialog[open]');page.click('#dialogClose')
   assert w.sketch_draft()['inner_draft']==[[20.,30.],[40.,30.]]
   page.reload();page.click('#openSketchPanel');expect(page.locator('#skPolyMessage')).to_contain_text('Draf loop: 2');expect(page.locator('#skExtrude')).to_be_disabled()
   b=page.locator('#sketchCanvas').bounding_box();scale=max(.2,min(12,(b['width']-110)/160,(b['height']-100)/120));point(40,45);point(20,45);page.click('#skPolyClose');expect(page.locator('[data-poly-edit]')).to_have_count(3);expect(page.locator('#skExtrude')).to_be_enabled()
   page.click('[data-poly-edit="2"]');page.select_option('#skPolyVertex','2');page.fill('#skPolyX','100');page.click('#skPolyApply');expect(page.locator('#skPolyMessage')).to_contain_text('ditolak');expect(page.locator('#skExtrude')).to_be_enabled()
   page.fill('#skPolyX','45');page.click('#skPolyApply');page.click('#skUndo');page.click('#skRedo');page.screenshot(path='build/Arus-polygon-holes-sketch.png')
   page.fill('#skHeight','100');page.locator('#skHeight').blur();page.click('#skExtrude');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);m=w.cad_meta();assert len(m['parameters']['polygon_holes'])==3 and len(m['parameters']['holes'])==1;assert math.isclose(m['volume_m3'],m['analytical_volume_m3'],rel_tol=1e-6);page.screenshot(path='build/Arus-polygon-holes-solid.png')
   with page.expect_popup() as pop:page.click('#goMesh')
   mesh=pop.value;expect(mesh.locator('#meshCAD')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','12');mesh.click('#meshCAD');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
   with mesh.expect_popup() as pop:mesh.click('#nextBtn')
   flow=pop.value;expect(flow.locator('#density')).to_be_visible(timeout=15000);flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
   with flow.expect_popup() as pop:flow.click('#nextBtn')
   post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.select_option('#displayMode','surface');post.wait_for_timeout(300);post.screenshot(path='build/Arus-polygon-holes-flow.png');assert not errors,errors;print('POLYGON HOLES BROWSER',w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations'],flush=True);browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual mouse inner polygons, pending draft, numeric edits, native CAD mesh flow')
