from pathlib import Path
import tempfile,threading,os
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver,Case
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver());srv.app.change_project({'action':'new','name':'Elbow local refinement','template':'elbow'});srv.app.edit({'action':'physics','density':1.4,'viscosity':.000018,'boundary':'inlet','values':{'normal_velocity':'.055'}})
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(f'http://127.0.0.1:{srv.server_port}/?module=mesh')
  page.fill('#cadMeshSize','18');page.select_option('#cadAlgorithm','hxt');page.select_option('#cadLocalGroup','inlet');page.fill('#cadLocalRatio','.5');page.fill('#cadLocalDistance','35');page.screenshot(path='build/Mesh-Local-Setup.png')
  page.click('#meshCAD');expect(page.locator('#meshScalar')).to_be_visible(timeout=60000);page.select_option('#meshScalar','volume');expect(page.locator('#viewbadge')).to_contain_text('volume',timeout=10000);page.screenshot(path='build/Mesh-Local-Result.png')
  m=srv.app.cad_meta();assert m['mesh_controls']['local_group']=='inlet' and m['mesh_cells']>5900
  c=Case(srv.app.project.case).doc.unwrap();assert c['fluid']['density']==1.4 and c['boundary']['inlet']['normal_velocity']==.055
  assert not errors,errors
  print('PASS: CAD local sizing from UI, contour, fluid preserved',m['mesh_cells'],flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
