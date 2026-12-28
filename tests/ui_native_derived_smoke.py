"""Native derived post fields through real Chromium and actual solver restart."""
import os,tempfile,threading,time,csv
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('mesh',2)
  def wait():
   for _ in range(700):
    if w.phase!='running':break
    time.sleep(.05)
   assert w.phase=='done',list(w.logs)[-12:]
  wait();w.start('flow',2);wait()
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1366,'height':768},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=post');expect(page.locator('#viewbadge')).to_contain_text('speed',timeout=15000)
   page.click('#nativeDerivedCompute');expect(page.locator('#nativeDerivedInfo')).to_contain_text('post.derive',timeout=30000);expect(page.locator('#scalar')).to_have_value('vorticity_magnitude');expect(page.locator('#viewbadge')).to_contain_text('native post.derive')
   page.select_option('#scalar','q_criterion');expect(page.locator('#viewbadge')).to_contain_text('q_criterion');page.select_option('#sliceAxis','x');expect(page.locator('#viewbadge')).to_contain_text('X');page.screenshot(path='build/Arus-native-derived-Q.png')
   page.click('#probeView');page.fill('#probeA','1, 0.25, 0.25');page.click('#probeApply');expect(page.locator('#probeResult')).to_contain_text('1/1');page.screenshot(path='build/Arus-native-derived-probe.png')
   with page.expect_download() as download:page.click('#probeCSV')
   download.value.save_as('build/Arus-native-derived-probe.csv');data=list(csv.DictReader(open('build/Arus-native-derived-probe.csv')));assert data[0]['native_tool']=='post.derive' and data[0]['run_id']==w.out.name and len(data[0]['source_sha256'])==64
   page.click('#dialogClose')
   page.select_option('#scalar','speed');expect(page.locator('#viewbadge')).not_to_contain_text('native post.derive');page.reload();expect(page.locator('#nativeDerivedInfo')).to_be_visible();page.select_option('#scalar','lambda2');expect(page.locator('#viewbadge')).to_contain_text('native post.derive')
   # A changed case invalidates the old native field cache; no obsolete values shown.
   w.edit({'action':'solve','iterations':777,'tolerance':1e-5});expect(page.locator('#central')).to_contain_text('Hasil kedaluwarsa',timeout=15000);assert w.native_derived_status()['current'] is None
   assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS real native derived field selection, slice, probe, base-field return, reload, and stale case rejection')
