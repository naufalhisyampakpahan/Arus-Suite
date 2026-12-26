"""Real native Gmsh+Foehn comparison, non-mutation, apply gated exact candidate."""
import os,tempfile,threading,csv,hashlib
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
from test_solver_audit import build_remediated_case
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(t,find_solver());w=srv.app
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  build_remediated_case(w);old=w.cad_ref;result=w.result;oldmesh=w.mesh_digest()
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
   ctx=b.new_context(viewport={'width':1366,'height':768},accept_downloads=True);errors=[]
   ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
   page=ctx.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/?module=mesh')
   page.click('#meshCandidateTop');expect(page.locator('#candidateStart')).to_be_enabled()
   page.fill('#candidateBudget','1000');expect(page.locator('#candidateStart')).to_be_disabled()
   page.fill('#candidateBudget','50000');page.click('#candidateStart')
   expect(page.locator('#candidateApply')).to_be_enabled(timeout=60000)
   assert w.result is result and w.cad_ref==old and w.mesh_digest()==oldmesh
   m=w.study_snapshot();best=next(x for x in m['result']['candidates'] if x['id']==m['result']['recommended'])
   expect(page.locator('.candidate-best')).to_contain_text(best['optimizer'])
   expect(page.locator('#candidateView')).to_contain_text('Ditolak')
   page.locator('.candidate-table').scroll_into_view_if_needed()
   page.screenshot(path='build/Arus22-mesh-candidates.png')
   with page.expect_download() as dl:page.click('#candidateCSV')
   dl.value.save_as('build/Arus22-mesh-candidates.csv')
   rows=list(csv.DictReader(open('build/Arus22-mesh-candidates.csv')));assert len(rows)==4
   page.click('#candidateApply')
   expect(page.locator('#dialog')).not_to_be_visible()
   expect(page.locator('#cadOptimizer')).to_have_value(best['optimizer'])
   assert w.result is None and w.cad_ref!=old and old.exists()
   assert hashlib.sha256((w.cad_ref/'fluid.msh').read_bytes()).hexdigest()==best['file_sha256']
   assert w.snapshot()['inspection']['quality']['skewness_above_0_9']==0
   assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print('PASS native comparison UI, budget, tradeoff verdict, CSV, exact gated candidate apply')
