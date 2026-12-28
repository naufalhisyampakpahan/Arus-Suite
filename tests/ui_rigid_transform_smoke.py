"""Actual Chromium transform preview and native OCC STEP revisions."""
import os,tempfile,threading,math,time
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
from tests.test_rigid_transform import wait
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':60,'height':40});wait(w);base=w.cad_ref
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
   page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');expect(page.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000)
   page.click('[data-ribbon="translate"]');expect(page.locator('#featureOp')).to_have_value('translate');expect(page.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000)
   page.fill('#f_tx','0');expect(page.locator('#applyFeature')).to_be_disabled();expect(page.locator('#rigidReason')).to_contain_text('sumbu bukan nol')
   for k,v in [('tx',25),('ty',-15),('tz',10)]:page.fill('#f_'+k,str(v))
   page.click('#rigidPreview');expect(page.locator('#viewroot')).to_have_attribute('data-rigid-preview','on');assert w.cad_ref==base
   page.screenshot(path='build/Arus-translate-ghost.png');page.click('#applyFeature');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);assert w.cad_meta()['operation']=='translate'
   trans=w.cad_ref;assert math.dist(w.cad_meta()['rigid_transform']['after_center_mm'],[75,15,30])<1e-7;assert (trans/'wall.step').exists()
   page.click('[data-ribbon="rotate"]');expect(page.locator('#featureOp')).to_have_value('rotate');expect(page.locator('#viewbadge')).to_contain_text('Solid fitur',timeout=15000)
   page.fill('#f_az','0');expect(page.locator('#applyFeature')).to_be_disabled();page.fill('#f_az','1')
   for k,v in [('px',0),('py',0),('pz',0),('angle',90)]:page.fill('#f_'+k,str(v))
   page.click('#rigidPreview');expect(page.locator('#viewroot')).to_have_attribute('data-rigid-preview','on');page.screenshot(path='build/Arus-rotate-ghost.png');page.click('#applyFeature');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);assert w.cad_meta()['operation']=='rotate'
   assert math.dist(w.cad_meta()['rigid_transform']['after_center_mm'],[-15,75,30])<1e-7;page.screenshot(path='build/Arus-rotate-exact.png')
   page.click('[data-ribbon="parametric"]');expect(page.locator('#paramSteps button')).to_have_count(3);page.locator('[data-param="length"]').fill('120');page.click('#paramRebuild');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000)
   for _ in range(200):
    if w.phase=='done' and w.cad_meta()['operation']=='rebuild':break
    time.sleep(.05)
   assert w.cad_meta()['operation']=='rebuild';assert abs(w.cad_meta()['volume_m3']-.000288)<1e-10
   assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS native OCC translate/rotation UI, zero rejection, nonmutating previews, wall preserved and parametric rebuild')
