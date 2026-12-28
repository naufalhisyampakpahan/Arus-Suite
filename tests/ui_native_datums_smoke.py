"""Real browser native datum panel + provenance CSV + stale and input guards."""
import csv,os,tempfile,threading,time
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
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=post');expect(page.locator('#nativeDatumOpen')).to_be_enabled();page.click('#nativeDatumOpen');page.select_option('#datumAxis0','x');page.fill('#datumPos0','0');page.locator('#datumPos0').blur();expect(page.locator('#datumCompute')).to_be_disabled();page.fill('#datumPos0','50');page.locator('#datumPos0').blur();expect(page.locator('#datumCompute')).to_be_enabled();page.click('#datumAdd');page.select_option('#datumDir1','-1');page.select_option('#datumSnap1','faces');page.click('#datumCompute');expect(page.locator('.datum-report')).to_have_count(2,timeout=30000);expect(page.locator('#datumStatus')).to_contain_text('post.datums');expect(page.locator('#datumResults')).to_contain_text('native');expect(page.locator('#datumResults')).to_contain_text('Laju massa');page.screenshot(path='build/Arus-native-datums.png')
   with page.expect_download(timeout=30000) as download:page.click('#datumCSV')
   download.value.save_as('build/Arus-native-datums.csv');r=list(csv.DictReader(open('build/Arus-native-datums.csv')));mass=[x for x in r if x['field']=='mass_flow'];assert len(mass)==2;assert float(mass[0]['value'])>0 and abs(float(mass[1]['value'])+.03)<1e-9;assert all(x['native_tool']=='post.datums' and x['run_id']==w.out.name and len(x['source_sha256'])==64 for x in mass);page.click('#datumShow0');expect(page.locator('#sliceAxis')).to_have_value('x');expect(page.locator('#viewbadge')).to_contain_text('X 1');w.edit({'action':'solve','iterations':777,'tolerance':1e-5});expect(page.locator('#central')).to_contain_text('Hasil kedaluwarsa',timeout=15000);assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual native cut/faces signed datum, GUI, provenance CSV and stale case guard')
