"""Actual Workbench spring law controls, native plots and native file export."""
import os,tempfile,threading,hashlib,csv
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler,TOKEN
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());rev=w.revision();case=w.project.case.read_bytes();threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=workbench');expect(page.locator('#nativeSpringWB')).to_be_enabled();page.click('#nativeSpringWB');expect(page.locator('#springK2')).to_be_disabled();expect(page.locator('#springKnee')).to_be_disabled();expect(page.locator('#springReason')).to_contain_text('tidak dipakai')
   page.fill('#springPoints','5');page.click('#springRun');expect(page.locator('#springResult')).to_contain_text('50 N');expect(page.locator('.spring-chart svg')).to_have_count(2)
   page.select_option('#springLaw','progressive');page.fill('#springKnee','40');expect(page.locator('#springRun')).to_be_disabled();page.fill('#springKnee','20');page.click('#springRun');expect(page.locator('#springResult')).to_contain_text('80 N');page.locator('#springResult').scroll_into_view_if_needed();page.screenshot(path='build/Arus-spring-progressive.png')
   with page.expect_download() as get:page.click('#springCSV')
   get.value.save_as('build/Arus-native-spring-progressive.csv');raw=open('build/Arus-native-spring-progressive.csv','rb').read();sha=hashlib.sha256(raw).hexdigest();expect(page.locator('#springResult')).to_contain_text(sha);rows=list(csv.DictReader(raw.decode().splitlines()));assert len(rows)==5 and abs(float(rows[-1]['force'])-80)<1e-8
   with page.expect_download() as get:page.click('#springTOML')
   get.value.save_as('build/Arus-spring-educational.toml');assert 'type = "progressive"' in open('build/Arus-spring-educational.toml').read()
   page.select_option('#springLaw','series');expect(page.locator('#springP')).to_be_disabled();expect(page.locator('#springReason')).to_contain_text('nol');page.fill('#springK2','3000');page.click('#springRun');expect(page.locator('#springResult')).to_contain_text('30 N')
   page.select_option('#springLaw','parallel');page.click('#springRun');expect(page.locator('#springResult')).to_contain_text('160 N')
   assert rev==w.revision() and case==w.project.case.read_bytes();assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS native spring four modes, input and disabled explanations, exact CSV and TOML')
