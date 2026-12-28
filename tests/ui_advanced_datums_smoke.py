"""Actual Chromium advanced datum shape, inputs, native result and CSV."""
import csv,os,tempfile,threading
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler,TOKEN
from tests.test_native_datums import wait
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('flow',2);wait(w)
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1366,'height':768},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=post')
   direct=page.request.post(f'http://127.0.0.1:{srv.server_port}/api/native/advanced-datums',headers={'X-Arus-Token':TOKEN},data={'datums':[{'shape':'boundary','boundary':'xmin'}]});assert direct.status==409,direct.text()
   expect(page.locator('#nativeAdvancedDatumOpen')).to_be_enabled();page.click('#nativeAdvancedDatumOpen');page.fill('#adv_normal_0','0');expect(page.locator('#advancedCompute')).to_be_disabled();page.fill('#adv_normal_0','1');page.fill('#adv_normal_1','1');expect(page.locator('#advancedPreview svg line')).to_have_count(16);page.click('#advancedCompute');expect(page.locator('#advancedResults')).to_contain_text('0.353553391',timeout=30000);page.screenshot(path='build/Arus-advanced-plane.png')
   page.select_option('#advancedShape','disc');page.fill('#adv_radius','1');expect(page.locator('#advancedCompute')).to_be_disabled();page.fill('#adv_radius','.1');page.click('#advancedCompute');expect(page.locator('#advancedResults')).to_contain_text('0.0314159265',timeout=30000);expect(page.locator('#advancedResults')).to_contain_text('cut_error');page.screenshot(path='build/Arus-advanced-disc.png')
   with page.expect_download(timeout=30000) as download:page.click('#advancedCSV')
   download.value.save_as('build/Arus-advanced-disc.csv');rows=list(csv.DictReader(open('build/Arus-advanced-disc.csv')));assert rows and all(r['shape']=='disc' and r['exact']=='false' and r['run_id']==w.out.name and len(r['source_sha256'])==64 for r in rows)
   page.select_option('#advancedShape','rectangle');page.fill('#adv_up_0','1');page.fill('#adv_up_2','0');expect(page.locator('#advancedCompute')).to_be_disabled();page.fill('#adv_up_0','0');page.fill('#adv_up_2','1');page.click('#advancedCompute');expect(page.locator('#advancedResults')).to_contain_text('0.04',timeout=30000)
   page.select_option('#advancedShape','boundary');page.select_option('#adv_boundary','xmin');page.click('#advancedCompute');expect(page.locator('#advancedResults')).to_contain_text('-0.03',timeout=30000);expect(page.locator('#advancedResults')).to_contain_text('EXACT NATIVE')
   page.select_option('#advancedShape','box');page.click('#advancedCompute');expect(page.locator('#advancedResults')).to_contain_text('Volume sel native',timeout=30000)
   page.select_option('#advancedShape','cylinder');page.click('#advancedCompute');expect(page.locator('#advancedResults')).to_contain_text('Volume sel native',timeout=30000);expect(page.locator('#advancedResults')).to_contain_text('Ukuran nominal');page.screenshot(path='build/Arus-advanced-cylinder.png')
   assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual six datum shapes, requested geometry preview, guards and source-bound CSV')
