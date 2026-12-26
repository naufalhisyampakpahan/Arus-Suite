"""Actual native poor-mesh remediation and audit UI, CSV, failure distinction."""
import os,tempfile,threading,json,csv
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
from test_solver_audit import build_remediated_case,wait
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(t,find_solver());w=srv.app
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  build_remediated_case(w);a=w.solution_audit()
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
   ctx=b.new_context(viewport={'width':1366,'height':768},accept_downloads=True);errors=[]
   ctx.on('page',lambda p:p.on('pageerror',lambda e:errors.append(str(e))))
   url=f'http://127.0.0.1:{srv.server_port}/?module='
   flow=ctx.new_page();flow.goto(url+'flow');flow.click('[data-stage=solve]')
   expect(flow.locator('#solverAudit')).to_be_visible()
   expect(flow.locator('#dock')).to_contain_text('1.473e-7 %')
   flow.click('#solverAudit')
   expect(flow.locator('#dialogContent')).to_contain_text('3.115e-12 kg/s')
   expect(flow.locator('#dialogContent')).to_contain_text('1.473e-7 %')
   expect(flow.locator('#dialogContent')).to_contain_text('least-squares')
   expect(flow.locator('#dialogContent')).to_contain_text('bounded')
   flow.screenshot(path='build/Arus21-solver-audit.png')
   flow.click('[data-audit-jump=remediation]');flow.screenshot(path='build/Arus21-remediation.png')
   flow.click('[data-audit-jump=ledger]');flow.select_option('#auditLedgerSelect','1');expect(flow.locator('#auditLedgerTerms')).to_contain_text('Kontribusi native')
   with flow.expect_download() as dl:flow.click('#auditCSV')
   dl.value.save_as('build/Arus-native-balance.csv')
   rows=list(csv.DictReader(open('build/Arus-native-balance.csv')));assert len(rows)==len(a['ledger'])
   assert float(rows[0]['relative_fraction'])==a['ledger'][0]['relative']
   with flow.expect_download() as dl:flow.click('#auditBoundaryCSV')
   dl.value.save_as('build/Arus-native-boundary-mass.csv')
   br=list(csv.DictReader(open('build/Arus-native-boundary-mass.csv')));assert len(br)==len(a['boundaries'])
   assert sum(float(x['mass_flow_kg_s']) for x in br)==sum(x['mass_flow_kg_s'] for x in a['boundaries'])
   with flow.expect_download() as dl:flow.click('#auditJSON')
   dl.value.save_as('build/Arus-native-solver-audit.json')
   assert json.loads(Path('build/Arus-native-solver-audit.json').read_text())==a
   flow.click('#dialogClose')
   post=ctx.new_page();post.goto(url+'post');expect(post.locator('#viewbadge')).to_contain_text('speed')
   post.click('#solverAudit');expect(post.locator('#dialogContent')).to_contain_text('3.115e-12 kg/s');post.click('#dialogClose')
   post.click('#nextBtn');expect(post.locator('.listpad')).to_contain_text('least-squares');expect(post.locator('.listpad')).to_contain_text('3.115e-12 kg/s')
   with post.expect_download() as dl:post.click('#exportReport')
   dl.value.save_as('build/Arus21-example-report.html')
   assert 'Native solver audit' in Path('build/Arus21-example-report.html').read_text()
   w.change_project({'action':'new','name':'Failed check','template':'channel'});w.edit({'action':'solve','iterations':1,'tolerance':1e-12});w.start('flow',2);wait(w,'diagnostic')
   flow.reload();flow.click('[data-stage=solve]');flow.click('#solverAudit')
   expect(flow.locator('#dialogContent')).to_contain_text('failed-checks');expect(flow.locator('#dialogContent')).to_contain_text('Belum konvergen')
   assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual native remediation UI, correct units, ledger, CSV/JSON/HTML, diagnostic status')
