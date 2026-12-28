"""Actual Chromium native D53 plots, undefined holes, code lookup and CSV."""
import os,tempfile,threading,csv,json
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1366,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=workbench');page.click('#nativeInspectorWB');page.click('[data-native-tab=expression]')
   rev=w.revision();original=w.project.case.read_bytes();page.click('#nativeExprRun');expect(page.locator('#nativeExprVerdict')).to_contain_text('KOMPILASI NATIVE LULUS');expect(page.locator('#nativeExprChart')).to_be_visible();expect(page.locator('#nativeExprChart polyline')).to_have_count(1);page.locator('#nativeExprChart').scroll_into_view_if_needed();page.screenshot(path='build/Arus-native-expression-wave.png')
   page.select_option('#nativeExprPreset','gap');page.click('#nativeExprRun');expect(page.locator('#nativeExprGap')).to_be_visible();expect(page.locator('#nativeExprChart polyline')).to_have_count(2);page.locator('#nativeExprChart').scroll_into_view_if_needed();page.screenshot(path='build/Arus-native-expression-gaps.png')
   with page.expect_download() as download:page.click('#nativeExprCSV')
   download.value.save_as('build/Arus-native-expression.csv');rows=list(csv.DictReader(open('build/Arus-native-expression.csv')));assert len(rows)==41;assert sum(v['status']=='undefined' for v in rows)==2;assert all(v['value']=='' for v in rows if v['status']=='undefined')
   page.select_option('#nativeExprPreset','profile');page.click('#nativeExprRun');expect(page.locator('#nativeExprChart')).to_be_visible();page.fill('#nativeExprSource','x+t');page.select_option('#nativeExprAllowed','x');page.click('#nativeExprRun');expect(page.locator('#nativeExprVerdict')).to_contain_text('DITOLAK');expect(page.locator('#nativeExprOutput')).to_contain_text('EXPR003');page.click('#nativeExprDiag0');expect(page.locator('#nativeDiagSearch')).to_have_value('EXPR003')
   assert w.revision()==rev;assert w.project.case.read_bytes()==original;assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual native expression compiler GUI, plotted gaps, CSV, code lookup and no mutation')
