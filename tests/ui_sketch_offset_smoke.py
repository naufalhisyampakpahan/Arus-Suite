"""Actual Chromium offset preview, apply/cancel/undo, persistence and native mesh/flow."""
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
   page.click('#skRectangle');point(-60,-40);point(60,40);page.click('#skProfileOffsetOpen');expect(page.locator('#skProfileOffsetPreview')).to_be_enabled()
   page.fill('#skProfileOffsetDistance','-45');page.click('#skProfileOffsetPreview');expect(page.locator('#skProfileOffsetStatus')).to_contain_text('Offset');expect(page.locator('#skProfileOffsetApply')).to_be_disabled()
   page.fill('#skProfileOffsetDistance','5');page.click('#skProfileOffsetPreview');expect(page.locator('#skProfileOffsetStatus')).to_contain_text('11.700');expect(page.locator('#skExtrude')).to_be_disabled();assert w.sketch_draft() is None
   page.screenshot(path='build/Arus-offset-outward-preview.png');page.click('#skProfileOffsetCancel');expect(page.locator('#skExtrude')).to_be_enabled()
   page.click('#skProfileOffsetPreview');expect(page.locator('#skProfileOffsetApply')).to_be_enabled();page.click('#skProfileOffsetApply');expect(page.locator('#skWidth')).to_have_value('130');page.click('#skUndo');expect(page.locator('#skWidth')).to_have_value('120')
   page.check('#skLockWidth');expect(page.locator('#skProfileOffsetPreview')).to_be_disabled();expect(page.locator('#skProfileOffsetStatus')).to_contain_text('konstraint')
   page.select_option('#skProfileOffsetMode','inner_loop');page.fill('#skProfileOffsetDistance','-5');page.click('#skProfileOffsetPreview');expect(page.locator('#skProfileOffsetStatus')).to_contain_text('1.900');expect(page.locator('[data-poly-edit]')).to_have_count(0);page.screenshot(path='build/Arus-offset-inner-preview.png')
   page.click('#skProfileOffsetApply');expect(page.locator('[data-poly-edit]')).to_have_count(1);expect(page.locator('#skLockWidth')).to_be_checked();page.click('#skUndo');expect(page.locator('[data-poly-edit]')).to_have_count(0);page.click('#skRedo');expect(page.locator('[data-poly-edit]')).to_have_count(1)
   page.fill('#skHeight','100');page.locator('#skHeight').blur();page.click('#skSave');page.wait_for_selector('dialog[open]');page.click('#dialogClose');assert w.sketch_draft()['lockWidth']
   page.reload();page.click('#openSketchPanel');expect(page.locator('[data-poly-edit]')).to_have_count(1);page.click('#skExtrude');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);assert math.isclose(w.cad_meta()['volume_m3'],.00019,rel_tol=1e-8);page.screenshot(path='build/Arus-offset-solid.png')
   with page.expect_popup() as pop:page.click('#goMesh')
   mesh=pop.value;expect(mesh.locator('#meshCAD')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','8');mesh.click('#meshCAD');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
   with mesh.expect_popup() as pop:mesh.click('#nextBtn')
   flow=pop.value;expect(flow.locator('#density')).to_be_visible(timeout=15000);flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
   with flow.expect_popup() as pop:flow.click('#nextBtn')
   post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.screenshot(path='build/Arus-offset-flow.png')
   print('OFFSET BROWSER',w.grid.GetNumberOfCells(),w.result['solves'][-1]['iterations']);assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual sketch profile offset preview, invalid offset rejection, apply/cancel/undo, lock, persistence, native CAD/CFD')
