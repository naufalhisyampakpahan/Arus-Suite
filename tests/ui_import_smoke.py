from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
root=Path.cwd()
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.getenv('CHROME_TEST_EXE',str((root.parent/'arus-studio/.tools/chrome-test/chrome-headless-shell-linux64/chrome-headless-shell').resolve())),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(f'http://127.0.0.1:{srv.server_port}/');page.wait_for_selector('#openElbow')
  page.click('[data-stage=geometry]');expect(page.locator('#viewbadge')).to_contain_text('Domain geometris');page.screenshot(path='build/v03-Initial-Domain.png')
  base=root/'examples/elbow'
  def imp(files):
   page.click('[data-stage=project]');page.locator('#caseImport').set_input_files([str(base/f) for f in files])
  imp(['case.toml','fluid.msh']);expect(page.locator('#pageTitle')).to_contain_text('Siapkan jaring',timeout=20000);expect(page.locator('#viewbadge')).to_contain_text('Mesh',timeout=20000)
  imp(['fluid.msh']);expect(page.locator('#pageTitle')).to_contain_text('Siapkan jaring',timeout=20000);expect(page.locator('#viewbadge')).to_contain_text('Mesh',timeout=20000);expect(page.locator('#runBtn')).to_be_disabled()
  page.click('[data-stage=physics]');expect(page.locator('#setupMesh')).to_be_visible()
  names=[r[0] for r in srv.app.quality_report['quality']['boundaries']]
  for i,n in enumerate(names):
   page.select_option(f'#bcType{i}',{'inlet':'velocity-inlet','outlet':'static-pressure-outlet','wall':'wall'}[n]);page.fill(f'#bcVal{i}','0.075' if n=='inlet' else '0')
  page.screenshot(path='build/v03-Boundary-Wizard.png');page.click('#setupMesh');expect(page.locator('#setupSaved')).to_be_visible(timeout=15000);expect(page.locator('#dialog')).not_to_be_visible();page.click('#runBtn')
  expect(page.locator('#pageTitle')).to_contain_text('Hasil aliran',timeout=60000);expect(page.locator('#phaseTag')).to_have_text('SELESAI');expect(page.locator('#viewbadge')).to_contain_text('speed',timeout=15000)
  page.once('dialog',lambda d:d.accept('mm'))
  imp(['fluid.stl']);expect(page.locator('#pageTitle')).to_contain_text('Bentuk geometri',timeout=20000);expect(page.locator('#viewbadge')).to_contain_text('Model impor',timeout=20000);expect(page.locator('#runBtn')).to_be_disabled();page.screenshot(path='build/v03-Imported-STL.png')
  if srv.app.cad_status:
   imp(['fluid.step']);expect(page.locator('#viewbadge')).to_contain_text('Model impor',timeout=25000);expect(page.locator('#runBtn')).to_be_disabled();page.screenshot(path='build/v03-Imported-STEP.png')
  imp(['case.toml']);expect(page.locator('dialog[open]')).to_be_visible(timeout=15000);expect(page.locator('#dialogContent')).to_contain_text('Mesh file not found')
  assert not errors,errors
  print('PASS: initial domain, TOML + MSH, MSH-only + graphical boundary setup + real solve, STL, optional STEP, missing-mesh error via UI',flush=True);browser.close()
 srv.shutdown();srv.server_close()
