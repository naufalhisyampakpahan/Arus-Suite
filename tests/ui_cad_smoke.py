from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os,re
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
root=Path.cwd()
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.getenv('CHROME_TEST_EXE',str((root.parent/'arus-studio/.tools/chrome-test/chrome-headless-shell-linux64/chrome-headless-shell').resolve())),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(f'http://127.0.0.1:{srv.server_port}/');page.wait_for_selector('#nav [data-stage]')
  page.click('[data-stage=geometry]');expect(page.locator('#buildCAD')).to_be_enabled()
  page.select_option('#cadShape','elbow');page.click('#buildCAD');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
  expect(page.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000)
  page.select_option('#cadSolid','wall');expect(page.locator('#viewbadge')).to_contain_text('Dinding padat',timeout=15000)
  page.screenshot(path='build/v03-CAD-Elbow.png');expect(page.locator('#runBtn')).to_be_disabled()
  with page.expect_download() as step:page.click('#exportSTEP')
  step.value.save_as('build/ui-wall.step');assert Path('build/ui-wall.step').stat().st_size>1000
  page.click('#goMesh');page.fill('#cadMeshSize','17');page.click('#meshCAD');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
  expect(page.locator('#viewbadge')).to_have_text(re.compile('.{3,}'),timeout=15000);page.screenshot(path='build/v03-Mesh-Elbow.png')
  expect(page.locator('#runBtn')).to_be_enabled();page.click('#runBtn');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(page.locator('#pageTitle')).to_contain_text('Hasil aliran',timeout=15000)
  expect(page.locator('#viewbadge')).to_contain_text('speed',timeout=15000);page.check('#streams');page.wait_for_timeout(1000);page.screenshot(path='build/v03-Results-Elbow.png')
  assert not errors,errors;print('PASS: all through UI — CAD elbow, wall/STEP export, mesh, solver, post-processing',flush=True);browser.close()
 srv.shutdown();srv.server_close()

