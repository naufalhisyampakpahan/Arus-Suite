"""Actual browser native manufactured scalar verification and failed-target display."""
import os,tempfile,threading,json,csv
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());rev=w.revision();before=w.project.case.read_bytes();threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=b.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=workbench');expect(page.locator('#nativeScalarWB')).to_be_enabled(timeout=15000);page.click('#nativeScalarWB');expect(page.locator('#scalarLabThreads')).to_be_disabled()
   page.click('#scalarLabRun');expect(page.locator('#scalarLabVerdict')).to_contain_text('SEMUA TARGET NATIVE LULUS',timeout=30000);expect(page.locator('#scalarLabResult')).to_contain_text('2.0246');expect(page.locator('#scalarLabResult')).to_contain_text('0.8054');expect(page.locator('#scalarLabChart')).to_be_visible()
   page.screenshot(path='build/Arus-scalar-lab-compare.png')
   with page.expect_download() as dl:page.click('#scalarLabCSV')
   dl.value.save_as('build/Arus-scalar-lab.csv');rows=list(csv.DictReader(open('build/Arus-scalar-lab.csv')));assert len(rows)==6 and rows[2]['scheme']=='central'
   page.select_option('#scalarLabTarget','second_order');expect(page.locator('#scalarLabCSV')).to_be_disabled();page.click('#scalarLabRun');expect(page.locator('#scalarLabVerdict')).to_contain_text('SEBAGIAN TARGET NATIVE GAGAL',timeout=30000);expect(page.locator('#scalarLabResult')).to_contain_text('observed order 0.805');page.locator('#scalarLabResult').scroll_into_view_if_needed();page.screenshot(path='build/Arus-scalar-lab-failed-target.png')
   with page.expect_download() as dl:page.click('#scalarLabJSON')
   dl.value.save_as('build/Arus-scalar-lab.json');d=json.load(open('build/Arus-scalar-lab.json'));assert d['reports'][1]['exit_code']==2 and d['reports'][0]['exit_code']==0
   assert w.revision()==rev and w.project.case.read_bytes()==before and w.phase=='idle';assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print('PASS real native scalar comparison, failed target retained, CSV/JSON and active case unchanged')
