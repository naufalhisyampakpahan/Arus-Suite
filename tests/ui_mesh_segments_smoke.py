"""Actual browser segmented mesh graded near walls, native coordinates and reset."""
import os,tempfile,threading,csv,math
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver,Case
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());before=w.project.case.read_bytes();orig=w.project.case;threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=b.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=mesh');expect(page.locator('#meshSegments')).to_be_enabled(timeout=15000);page.click('#meshSegments');expect(page.locator('#segAxis')).to_have_value('y')
   page.click('#segWall');expect(page.locator('#segRows tr')).to_have_count(3);page.fill('#segBudget','64');page.click('#segPreview');expect(page.locator('#segStatus')).to_contain_text('exceeds budget');expect(page.locator('#segApply')).to_be_disabled()
   page.fill('#segBudget','20000');page.click('#segPreview');expect(page.locator('#segResult')).to_contain_text('3072 sel');expect(page.locator('#segResult')).to_contain_text('5.4901e-3');page.locator('#segResult').scroll_into_view_if_needed();page.screenshot(path='build/Arus-mesh-segments-preview.png');assert orig.read_bytes()==before and w.project.case==orig
   page.click('#segGenerate');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(page.locator('#viewbadge')).to_contain_text('Mesh',timeout=15000);assert w.grid.GetNumberOfCells()==3072
   page.click('#meshSegments');expect(page.locator('#segRows tr')).to_have_count(3);expect(page.locator('#segReadNative')).to_be_enabled();page.click('#segReadNative');expect(page.locator('#segResult')).to_contain_text('KOORDINAT MESH NATIVE TERVERIFIKASI');page.locator('#segResult').scroll_into_view_if_needed();page.screenshot(path='build/Arus-mesh-segments-native.png')
   with page.expect_download() as dl:page.click('#segCSV')
   dl.value.save_as('build/Arus-mesh-segments-native.csv');rows=list(csv.DictReader(open('build/Arus-mesh-segments-native.csv')));assert len(rows)==17 and rows[0]['source']=='native_verified' and math.isclose(float(rows[1]['coordinate_m']),.005490135616984009)
   page.click('#dialogClose');page.screenshot(path='build/Arus-mesh-segments-grid.png');page.click('#meshSegments');page.click('#segReset');page.click('#segPreview');expect(page.locator('#segApply')).to_be_enabled();page.click('#segApply');expect(page.locator('#phaseTag')).to_have_text('SIAP',timeout=15000);assert Case(w.project.case).value('mesh','generate','segments') is None and orig.read_bytes()==before
   assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print('PASS analytic near-wall preview, budget guard, save+native mesh, actual verified coordinates, CSV and uniform reset')
