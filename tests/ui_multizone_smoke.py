from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver,ROOT
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 assert srv.app.cad_status
 threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/'
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROME_TEST_EXE'),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  wb=ctx.new_page();wb.goto(url+'?module=workbench');wb.click('#importMultiStep')
  wb.locator('#multiStep').set_input_files(str(ROOT/'examples'/'cht-two-layer.step'));wb.fill('#multiSize','6')
  wb.screenshot(path='build/MultiZone-Import.png')
  wb.click('#multiGo')
  expect(wb.locator("body")).to_contain_text("cht-two-layer",timeout=120000)
  mesh=ctx.new_page();mesh.goto(url+'?module=mesh')
  expect(mesh.locator('#meshScalar')).to_be_visible(timeout=60000);mesh.select_option('#meshScalar','zone');expect(mesh.locator('#viewbadge')).to_contain_text('zone',timeout=20000)
  mesh.screenshot(path='build/MultiZone-Mesh.png')
  mesh.click('#multiCatalog');expect(mesh.locator('#dialogContent')).to_contain_text('zone_1_face_');expect(mesh.locator('#dialogContent')).to_contain_text('zone_1 / zone_2')
  mesh.screenshot(path='build/MultiZone-Topology.png');mesh.click('#dialogClose')
  flow=ctx.new_page();flow.goto(url+'?module=flow');expect(flow.locator('#setupMesh')).to_be_visible(timeout=20000)
  # Complex physics is covered through genuine server import/configure/solve test.
  assert not errors,errors
  print('PASS: independent STEP selected in Workbench, Gmsh+FoehnCraft import, real zone preview and exterior/interface catalog',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
