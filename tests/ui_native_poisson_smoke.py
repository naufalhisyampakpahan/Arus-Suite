"""Actual browser native Poisson benchmark, measured rows and failed checks."""
import os,tempfile,threading,csv
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1400,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=workbench');expect(page.locator('#nativePoissonWB')).to_be_enabled();page.click('#nativePoissonWB');rev=w.revision();raw=w.project.case.read_bytes()
   page.fill('#poissonThreads','9');expect(page.locator('#poissonRun')).to_be_disabled();page.fill('#poissonThreads','2');page.click('#poissonRun');expect(page.locator('#poissonVerdict')).to_contain_text('NATIVE LULUS',timeout=30000);expect(page.locator('#poissonRows tr')).to_have_count(18);expect(page.locator('#poissonChart')).to_be_visible();page.locator('#poissonChart').scroll_into_view_if_needed();page.screenshot(path='build/Arus-native-poisson-pass.png')
   with page.expect_download() as download:page.click('#poissonCSV')
   download.value.save_as('build/Arus-native-poisson.csv');r=list(csv.DictReader(open('build/Arus-native-poisson.csv')));assert len(r)==18;assert {int(v['cells']) for v in r}=={512,4096,32768};assert all(float(v['true_residual'])<=1e-10 for v in r)
   page.select_option('#poissonPreset','light');page.click('#poissonRun');expect(page.locator('#poissonVerdict')).to_contain_text('GAGAL',timeout=30000);expect(page.locator('#poissonOutput')).to_contain_text('ratio 5.50');expect(page.locator('#poissonRows tr')).to_have_count(18);page.locator('#poissonVerdict').scroll_into_view_if_needed();page.screenshot(path='build/Arus-native-poisson-failed-checks.png')
   assert w.revision()==rev and w.project.case.read_bytes()==raw and w.out is None and not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual native Poisson GUI standard checks, failed-checks retained, CSV and no mutation')
