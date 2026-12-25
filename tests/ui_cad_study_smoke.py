from pathlib import Path
import tempfile,threading,os,csv,zipfile
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver());srv.app.change_project({'action':'new','name':'Elbow CAD study','template':'elbow'})
 srv.app.edit({'action':'physics','density':1.4,'viscosity':.000018,'boundary':'inlet','values':{'normal_velocity':'.055'}});prior=srv.app.case_digest()
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(f'http://127.0.0.1:{srv.server_port}/?module=mesh')
  page.click('#cadStudy');expect(page.locator('#cadStudyStart')).to_be_visible();page.fill('#cadStudySize0','26');page.fill('#cadStudySize1','18');page.fill('#cadStudySize2','12');page.screenshot(path='build/CAD-Study-Setup.png')
  page.click('#cadStudyStart');expect(page.locator('#cadStudyQuantity')).to_be_visible(timeout=120000);expect(page.locator('#cadStudyQuantity')).to_have_value(str(next(i for i,q in enumerate(srv.app.study_snapshot()['result']['quantities']) if q['quantity']=='pressure_drop.inlet_to_outlet')))
  page.locator('#cadStudyMetric').scroll_into_view_if_needed();page.screenshot(path='build/CAD-Study-Results.png')
  with page.expect_download() as dl:page.click('#cadStudyCSV')
  dl.value.save_as('build/CAD-Study-Sensitivity.csv')
  d=next(x for x in csv.DictReader(open('build/CAD-Study-Sensitivity.csv')) if x['quantity']=='pressure_drop.inlet_to_outlet')
  assert .05<float(d['medium_fine_relative'])<1
  with page.expect_download(timeout=30000) as dl:page.click('#cadStudyZip')
  dl.value.save_as('build/CAD-Study-Reproducible.zip')
  with zipfile.ZipFile('build/CAD-Study-Reproducible.zip') as z:
   assert z.testzip() is None and 'grid-3/fluid.msh' in z.namelist()
  with page.expect_download(timeout=30000) as dl:page.click('#cadStudyFieldDownload')
  dl.value.save_as('build/CAD-Study-Fine.vtkhdf')
  assert Path('build/CAD-Study-Fine.vtkhdf').read_bytes()[:8]==b'\x89HDF\r\n\x1a\n'
  assert srv.app.case_digest()==prior
  assert not errors,errors
  print('PASS: CAD native refinement setup, three actual grids, plot, CSV and reproducible cases ZIP',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
