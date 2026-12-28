"""Actual Chromium circular pattern UX, preview, exact native result and persisted model."""
import os,tempfile,threading,math,time
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
from tests.test_rigid_transform import wait
from tests.test_circular_pattern import BASE
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());w.cad_start('build',BASE);wait(w);old=w.cad_ref
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');expect(page.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000)
   page.click('[data-ribbon="circular_holes"]');expect(page.locator('#featureOp')).to_have_value('circular_holes')
   for k,v in [('pitch',30),('radius',4),('count',6),('sweep',360)]:page.fill('#f_'+k,str(v))
   page.fill('#f_sweep','10');expect(page.locator('#applyFeature')).to_be_disabled();expect(page.locator('#patternReason')).to_contain_text('bertumpuk');expect(page.locator('#applyFeature')).to_have_attribute('data-disabled-reason',__import__('re').compile('bertumpuk'))
   page.fill('#f_sweep','360');page.fill('#f_rz','1');page.fill('#f_rx','0');expect(page.locator('#applyFeature')).to_be_disabled();expect(page.locator('#patternReason')).to_contain_text('sejajar')
   page.fill('#f_rz','0');page.fill('#f_rx','1');expect(page.locator('#patternPreview')).to_be_enabled();page.click('#patternPreview');expect(page.locator('#viewroot')).to_have_attribute('data-rigid-preview','on');assert old==w.cad_ref;page.click('#cadTop');page.screenshot(path='build/Arus-circular-pattern-preview.png')
   page.click('#applyFeature');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);expect(page.locator('#nativePatternResult')).to_contain_text('6 potongan');assert w.cad_meta()['operation']=='circular_holes';assert abs(w.cad_meta()['circular_pattern']['removed_mm3']-6*math.pi*16*20)<1e-6;page.click('#cadTop');page.screenshot(path='build/Arus-circular-pattern-native.png')
   page.click('[data-ribbon="parametric"]');expect(page.locator('#paramSteps button')).to_have_count(2);page.locator('[data-param-step="1"]').click();page.locator('[data-param="count"]').fill('8');page.click('#paramRebuild')
   for _ in range(800):
    if w.phase=='done' and w.cad_meta()['operation']=='rebuild':break
    time.sleep(.05)
   assert w.cad_meta()['operation']=='rebuild' and len(w.cad_meta()['circular_pattern']['holes'])==8;assert abs(w.cad_meta()['circular_pattern']['removed_mm3']-8*math.pi*16*20)<1e-6
   w.cad_start('build',{'shape':'box','length':100,'width':60,'height':40});wait(w);page.reload();page.click('[data-ribbon="circular_holes"]');expect(page.locator('#applyFeature')).to_be_disabled();expect(page.locator('#patternReason')).to_contain_text('dinding terpisah');expect(page.locator('#applyFeature')).to_have_attribute('data-disabled-reason',__import__('re').compile('dinding terpisah'));assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual native circular pattern, preview/invalid guards, result proof, timeline, wall guard')
