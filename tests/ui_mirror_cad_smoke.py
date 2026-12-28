"""Real Chromium reflection, blocked separate-wall join and native Boolean union."""
import os,tempfile,threading,math,time
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
from tests.test_rigid_transform import wait
from tests.test_mirror_cad import BASE
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':60,'height':40});wait(w);base=w.cad_ref
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');expect(page.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000)
   page.click('[data-ribbon="mirror"]');expect(page.locator('#featureOp')).to_have_value('mirror')
   page.select_option('#mirrorMode','join');expect(page.locator('#applyFeature')).to_be_disabled();expect(page.locator('#rigidReason')).to_contain_text('dinding terpisah');page.select_option('#mirrorMode','replace');page.fill('#f_nx','0');expect(page.locator('#applyFeature')).to_be_disabled();page.fill('#f_nx','1');page.fill('#f_ny','1')
   for k in ('px','py','pz'):page.fill('#f_'+k,'0')
   page.click('#rigidPreview');expect(page.locator('#viewroot')).to_have_attribute('data-rigid-preview','on');assert w.cad_ref==base;page.screenshot(path='build/Arus-mirror-wall-preview.png');page.click('#applyFeature');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);assert w.cad_meta()['operation']=='mirror' and w.cad_meta()['wall_available'];assert math.dist(w.cad_meta()['mirror_proof']['actual_mirror_center_mm'],[-30,-50,20])<1e-7
   w.cad_start('build',BASE);wait(w);page.reload();expect(page.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000);old=w.cad_ref
   page.click('[data-ribbon="mirror"]');page.select_option('#mirrorMode','join');page.click('#rigidPreview');expect(page.locator('#viewroot')).to_have_attribute('data-rigid-preview','on');assert old==w.cad_ref;page.screenshot(path='build/Arus-mirror-join-preview.png')
   page.click('#applyFeature');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);assert w.cad_meta()['operation']=='mirror';assert abs(w.cad_meta()['volume_m3']-.00074)<1e-10;page.screenshot(path='build/Arus-mirror-join-native.png')
   page.click('[data-ribbon="parametric"]');expect(page.locator('#paramSteps button')).to_have_count(2);page.locator('[data-param-step="1"]').click();expect(page.locator('[data-param="mode"]')).to_have_value('join');page.locator('[data-param-step="0"]').click();page.locator('[data-param="height"]').fill('60');page.click('#paramRebuild')
   for _ in range(800):
    if w.phase=='done' and w.cad_meta()['operation']=='rebuild':break
    time.sleep(.05)
   assert w.cad_meta()['operation']=='rebuild' and abs(w.cad_meta()['volume_m3']-.000888)<1e-10;assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS native mirror preview, wall guard/preservation, connected union and timeline rebuild')
