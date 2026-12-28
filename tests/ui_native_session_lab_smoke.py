"""Real Workbench session lifecycle statuses and reproducible exported fixture."""
import os,tempfile,threading,csv,json,hashlib,subprocess
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler,TOKEN
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());rev=w.revision();case=w.project.case.read_bytes();threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=workbench');expect(page.locator('#nativeSessionWB')).to_be_enabled();page.click('#nativeSessionWB');expect(page.locator('#dialogContent')).to_contain_text('bukan sesi interaktif persisten');page.select_option('#sessionPreset','thermal_transient');page.select_option('#sessionSteps','5');page.click('#sessionRun');expect(page.locator('#sessionResult')).to_contain_text('16/16');expect(page.locator('#sessionResult')).to_contain_text('3 penolakan');expect(page.locator('#sessionRows tbody tr')).to_have_count(16);expect(page.locator('#sessionResult')).to_contain_text('SES003');expect(page.locator('#sessionResult')).to_contain_text('SES004');expect(page.locator('#sessionResult')).to_contain_text('SES002');page.screenshot(path='build/Arus-native-session-audit.png')
   with page.expect_download() as get:page.click('#sessionCSV')
   get.value.save_as('build/Arus-native-session-audit.csv');rows=list(csv.DictReader(open('build/Arus-native-session-audit.csv')));assert len(rows)==16 and sum(bool(x['diagnostic_code']) for x in rows)==3
   with tempfile.TemporaryDirectory() as td:
    root=Path(td).resolve()
    with page.expect_download() as get:page.click('#sessionTOML')
    get.value.save_as(root/'session-case.toml')
    with page.expect_download() as get:page.click('#sessionJSONL')
    get.value.save_as(root/'session-script.jsonl')
    sha=hashlib.sha256((root/'session-script.jsonl').read_bytes()).hexdigest();assert all(x['journal_sha256']==sha for x in rows);expect(page.locator('#sessionResult')).to_contain_text(sha)
    out=root/'out';out.mkdir();r=subprocess.run([str(w.exe),'run','--script',str(root/'session-script.jsonl'),'--json','--quiet','--read-root',str(root),'--write-root',str(out)],cwd=root,capture_output=True,text=True,check=True,timeout=15);assert json.loads(r.stdout)['different']==0
   page.select_option('#sessionPreset','steady');expect(page.locator('#sessionCSV')).to_be_disabled();page.click('#sessionRun');expect(page.locator('#sessionResult')).to_contain_text('16/16');assert rev==w.revision() and case==w.project.case.read_bytes();assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS native session lifecycle actual status table and exported TOML/JSONL direct replay')
