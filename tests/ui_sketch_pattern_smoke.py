"""Actual browser grid and radial hole pattern preview/apply and real native flow."""
from playwright.sync_api import sync_playwright,expect
import tempfile,threading,os,math
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
   page=ctx.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');page.click('#openSketchPanel');expect(page.locator('#sketchCanvas')).to_be_visible();page.wait_for_timeout(400)
   def point(x,y):
    b=page.locator('#sketchCanvas').bounding_box();page.mouse.click(b['x']+b['width']/2+x*2.2,b['y']+b['height']/2-y*2.2)
   page.click('#skRectangle');point(-100,-100);point(100,100);page.locator('#skInnerPanel').evaluate('(e)=>e.open=true');page.fill('#skHoleX','-55');page.fill('#skHoleY','-55');page.fill('#skHoleR','6');page.click('#skHoleApply');expect(page.locator('[data-hole-edit]')).to_have_count(1)
   page.click('#skPolyHoleMode')
   for x,y in [(35,-10),(50,-10),(45,5)]:point(x,y)
   page.click('#skPolyClose');expect(page.locator('[data-poly-edit]')).to_have_count(1)
   page.locator('#skPatternPanel').evaluate('(e)=>e.open=true');page.select_option('#skPatternSeed','circle:0');page.fill('#skPatternU','5');page.fill('#skPatternV','25');page.click('#skPatternPreview');expect(page.locator('#skPatternStatus')).to_contain_text('overlap');expect(page.locator('#skPatternApply')).to_be_disabled();expect(page.locator('[data-hole-edit]')).to_have_count(1)
   page.fill('#skPatternU','25');page.click('#skPatternPreview');expect(page.locator('#skPatternStatus')).to_contain_text('PRATINJAU VALID: 3');expect(page.locator('[data-hole-edit]')).to_have_count(1);expect(page.locator('#skPatternApply')).to_be_enabled();page.screenshot(path='build/Arus-sketch-pattern-grid-preview.png');assert w.sketch_draft() is None;expect(page.locator('#skExtrude')).to_be_disabled();expect(page.locator('#skExtrude')).to_have_attribute('data-block-reason','Terapkan atau batalkan pratinjau pola terlebih dahulu.');page.click('#skPatternCancel');expect(page.locator('#skExtrude')).to_be_enabled();expect(page.locator('[data-hole-edit]')).to_have_count(1);page.click('#skPatternPreview');expect(page.locator('#skPatternApply')).to_be_enabled()
   page.click('#skPatternApply');expect(page.locator('[data-hole-edit]')).to_have_count(4)
   page.select_option('#skPatternSeed','polygon:0');page.select_option('#skPatternKind','radial');page.fill('#skPatternCount','3');page.fill('#skPatternAngle','90');page.click('#skPatternPreview');expect(page.locator('#skPatternStatus')).to_contain_text('PRATINJAU VALID: 2');expect(page.locator('[data-poly-edit]')).to_have_count(1);page.screenshot(path='build/Arus-sketch-pattern-radial-preview.png');page.click('#skPatternApply');expect(page.locator('[data-poly-edit]')).to_have_count(3)
   page.click('#skUndo');expect(page.locator('[data-poly-edit]')).to_have_count(1);page.click('#skRedo');expect(page.locator('[data-poly-edit]')).to_have_count(3);page.fill('#skHeight','100');page.locator('#skHeight').blur();page.click('#skSave');page.wait_for_selector('dialog[open]');page.click('#dialogClose')
   assert len(w.sketch_draft()['holes'])==4 and len(w.sketch_draft()['polygon_holes'])==3
   page.reload();page.click('#openSketchPanel');expect(page.locator('[data-hole-edit]')).to_have_count(4);expect(page.locator('[data-poly-edit]')).to_have_count(3);page.click('#skExtrude');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);m=w.cad_meta();assert len(m['parameters']['holes'])==4 and len(m['parameters']['polygon_holes'])==3;assert math.isclose(m['volume_m3'],m['analytical_volume_m3'],rel_tol=1e-6);page.screenshot(path='build/Arus-sketch-pattern-solid.png')
   with page.expect_popup() as pop:page.click('#goMesh')
   mesh=pop.value;expect(mesh.locator('#meshCAD')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','14');mesh.click('#meshCAD');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
   with mesh.expect_popup() as pop:mesh.click('#nextBtn')
   flow=pop.value;expect(flow.locator('#density')).to_be_visible(timeout=15000);flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
   with flow.expect_popup() as pop:flow.click('#nextBtn')
   post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.screenshot(path='build/Arus-sketch-pattern-flow.png');assert not errors,errors;print('PATTERN BROWSER',w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations']);browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual grid/radial ghost preview, overlap rejection, apply, undo, draft and native CFD')
