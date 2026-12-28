"""Actual Chromium native CPU timing, unranked results and native memory stop."""
import os,tempfile,threading,json,csv
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,Handler,ThreadingHTTPServer
from arus.core import find_solver
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());rev=w.revision();before=w.project.case.read_bytes();threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=b.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=workbench');expect(page.locator('#nativeBenchWB')).to_be_enabled(timeout=15000);page.click('#nativeBenchWB');page.click('#benchRun');expect(page.locator('#benchStatus')).to_contain_text('Laporan native selesai',timeout=30000)
   expect(page.locator('#benchResult')).to_contain_text('Tanpa referensi · tidak diranking');expect(page.locator('#benchResult')).to_contain_text('8192');expect(page.locator('#benchResult')).to_contain_text('8000');page.locator('#benchResult').scroll_into_view_if_needed();page.screenshot(path='build/Arus-native-bench-rates.png')
   with page.expect_download() as dl:page.click('#benchCSV')
   dl.value.save_as('build/Arus-native-bench.csv');rows=list(csv.DictReader(open('build/Arus-native-bench.csv')));assert len(rows)==4 and all(r['status']=='no_reference' and float(r['mcell_iterations_per_s'])>0 for r in rows)
   page.select_option('#benchPreset','standard');page.select_option('#benchBudget','32');page.click('#benchRun');expect(page.locator('#benchResult')).to_contain_text('Ditolak oleh estimasi memori');expect(page.locator('#benchResult')).to_contain_text('27648 sel dilewati');page.locator('#benchResult').scroll_into_view_if_needed();page.screenshot(path='build/Arus-native-bench-memory-stop.png')
   with page.expect_download() as dl:page.click('#benchJSON')
   dl.value.save_as('build/Arus-native-bench.json');r=json.load(open('build/Arus-native-bench.json'));assert len(r['unattempted'])==2 and all(v['status']=='out_of_memory' for v in r['reports'])
   assert w.revision()==rev and w.project.case.read_bytes()==before;assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual native CPU benchmark unranked timings, native memory stop, skipped ladder, exports and unchanged project')
