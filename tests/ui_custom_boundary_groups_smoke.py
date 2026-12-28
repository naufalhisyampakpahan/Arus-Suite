"""Actual CAD browser custom group names, remesh native names and local sizing."""
import os,tempfile,threading
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
from tests.test_custom_boundary_groups import mapped_box
from tests.test_rigid_transform import wait
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());assign=mapped_box(w);threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   url=f'http://127.0.0.1:{srv.server_port}';page.goto(url+'/?module=cad');expect(page.locator('#confirmFluid')).to_be_visible();page.locator('#faceCustomPanel summary').click();page.fill('#faceCustomSlug','Bad name');expect(page.locator('#faceCustomAdd')).to_be_disabled()
   for name in sorted(set(assign.values())):
    role,slug=name.split('_',1);page.select_option('#faceCustomRole',role);page.fill('#faceCustomSlug',slug);expect(page.locator('#faceCustomAdd')).to_be_enabled();page.click('#faceCustomAdd')
   for i,name in assign.items():page.select_option('#faceGroup'+i,name)
   page.check('#confirmFluid');expect(page.locator('#goMesh')).to_be_enabled();page.screenshot(path='build/Arus-custom-boundary-CAD.png');page.click('#goMesh')
   page.goto(url+'/?module=mesh');expect(page.locator('#meshImported')).to_be_enabled()
   page.select_option('#cadLocalGroup','inlet_feed');page.fill('#cadMeshSize','8');page.fill('#cadLocalRatio','.7');page.fill('#cadLocalDistance','10');page.click('#meshImported');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
   assert set(w.cad_meta()['boundaries'])==set(assign.values());assert w.cad_meta()['mesh_controls']['local_group']=='inlet_feed';page.screenshot(path='build/Arus-custom-boundary-mesh.png')
   assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual named CAD boundary groups, validation, persistence and native custom local sizing')
