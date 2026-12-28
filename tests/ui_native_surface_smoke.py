"""Actual Chromium native original and normalized STL topology reports."""
import tempfile,threading,os,base64,json,csv,hashlib
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
from tests.test_native_surface import STL,wait
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver())
 w.change_project({'action':'import','files':[{'name':'defective.stl','data':base64.b64encode(STL).decode()}],'units':'cm'})
 native_hash=hashlib.sha256(STL).hexdigest()
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
   page=browser.new_page(viewport={'width':1366,'height':768},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');expect(page.locator('#nativeSurfaceOpen')).to_be_enabled(timeout=15000)
   page.click('#nativeSurfaceOpen');expect(page.locator('#surfaceVariant')).to_have_value('original');expect(page.locator('#surfaceVariant')).to_contain_text('defective.stl (cm)');page.click('#surfaceCheck');expect(page.locator('#surfaceStatus')).to_contain_text('AUDIT SELESAI')
   expect(page.locator('#surfaceReport')).to_contain_text('CACAT TERDETEKSI');expect(page.locator('#surfaceReport')).to_contain_text('IMM006');expect(page.locator('#surfaceReport')).to_contain_text('Tidak bermakna (terbuka)')
   page.screenshot(path='build/Arus-STL-defective-original.png')
   with page.expect_download() as dl:page.click('#surfaceJSON')
   dl.value.save_as('build/Arus-STL-audit-original.json');r=json.load(open('build/Arus-STL-audit-original.json'));assert r['source_sha256']==native_hash and r['native']['result']['report']['n_degenerate']==1
   with page.expect_download() as dl:page.click('#surfaceCSV')
   dl.value.save_as('build/Arus-STL-audit-original.csv');rows=list(csv.DictReader(open('build/Arus-STL-audit-original.csv')));assert next(v for v in rows if v['metric']=='volume')['value']==''
   page.select_option('#surfaceVariant','fluid');expect(page.locator('#surfaceJSON')).to_be_disabled();page.click('#surfaceCheck');expect(page.locator('#surfaceReport')).to_contain_text('mm → m');page.screenshot(path='build/Arus-STL-normalized.png')
   page.click('#dialogClose');assert not w.cad_meta()['cad_valid']
   w.change_project({'action':'new','name':'Clean STL','template':'channel'});w.cad_start('build',{'shape':'box','length':100,'width':80,'height':50});wait(w)
   page.reload();expect(page.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000);page.click('#nativeSurfaceOpen');expect(page.locator('#surfaceVariant')).to_have_value('fluid');page.click('#surfaceCheck');expect(page.locator('#surfaceReport')).to_contain_text('TIDAK ADA CACAT');expect(page.locator('#surfaceReport')).to_contain_text('0.0004000000');page.screenshot(path='build/Arus-STL-clean.png')
   page.select_option('#surfaceVariant','wall');page.click('#surfaceCheck');expect(page.locator('#surfaceReport')).to_contain_text('TIDAK ADA CACAT');assert not errors,errors
   browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS native original STL defects and units, normalized source selection, signed-volume caution, JSON/CSV, clean generated fluid and wall')
