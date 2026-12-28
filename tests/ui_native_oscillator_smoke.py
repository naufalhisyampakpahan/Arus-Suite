"""Real Chromium native oscillator no-contact time trace, analytic overlay and source export."""
import os,tempfile,threading,hashlib,csv
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());rev=w.revision();case=w.project.case.read_bytes();threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=workbench');expect(page.locator('#nativeOscillatorWB')).to_be_enabled();page.click('#nativeOscillatorWB');page.fill('#oscZ','1');expect(page.locator('#oscRun')).to_be_disabled();page.fill('#oscZ','.2');expect(page.locator('#oscPreview')).to_contain_text('401');page.click('#oscRun');expect(page.locator('#oscResult')).to_contain_text('400 langkah, 0 benturan');expect(page.locator('.spring-chart svg')).to_have_count(3);page.locator('#oscResult').scroll_into_view_if_needed();page.screenshot(path='build/Arus-native-oscillator.png')
   with page.expect_download() as get:page.click('#oscCSV')
   get.value.save_as('build/Arus-native-oscillator.csv');raw=open('build/Arus-native-oscillator.csv','rb').read();sha=hashlib.sha256(raw).hexdigest();expect(page.locator('#oscResult')).to_contain_text(sha);rows=list(csv.DictReader(raw.decode().splitlines()));assert len(rows)==401 and all(x['mode']=='free' and x['impacts']=='0' for x in rows)
   with page.expect_download() as get:page.click('#oscTOML')
   get.value.save_as('build/Arus-educational-oscillator.toml');assert 'educational_oscillator' in open('build/Arus-educational-oscillator.toml').read()
   page.fill('#oscZ','0');expect(page.locator('#oscCSV')).to_be_disabled();page.click('#oscRun');expect(page.locator('#oscResult')).to_contain_text('0 benturan')
   assert rev==w.revision() and case==w.project.case.read_bytes();assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS native oscillator input guard, 401 rows, analytic charts, no-contact CSV and TOML')
