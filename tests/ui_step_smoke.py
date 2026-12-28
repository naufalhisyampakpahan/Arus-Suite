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
  page.locator('#caseImport').set_input_files(str(root/'examples/transition.step'))
  expect(page.locator('#confirmFluid')).to_be_visible(timeout=30000)
  expect(page.locator('#viewbadge')).to_contain_text('Model impor',timeout=20000)
  expect(page.locator('#goMesh')).to_be_disabled()
  canvas=page.locator('#viewroot canvas');box=canvas.bounding_box();page.mouse.click(box['x']+box['width']/2,box['y']+box['height']/2);expect(page.locator('[data-face-row].selectedface')).to_have_count(1)
  ids=[(f['id'],f['center_mm'][2]) for f in srv.app.cad_meta()['faces']]
  assert len(ids)==6
  # The known external test fixture has two planar openings at z=0,200.
  inlet=next(i for i,z in ids if abs(z)<1e-6);outlet=next(i for i,z in ids if abs(z-200)<1e-6)
  page.locator(f'[data-face-pick="{inlet}"]').click()
  expect(page.locator(f'[data-face-row="{inlet}"]')).to_have_class('face-row selectedface')
  page.select_option(f'#faceGroup{inlet}','inlet');page.select_option(f'#faceGroup{outlet}','outlet')
  page.click('#remainingWalls');page.check('#confirmFluid');expect(page.locator('#goMesh')).to_be_enabled()
  page.screenshot(path='build/v04-Face-Assignment.png')
  page.click('#goMesh');expect(page.locator('#meshImported')).to_be_enabled()
  page.fill('#cadMeshSize','12');page.click('#meshImported');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(page.locator('#viewbadge')).to_contain_text('Mesh',timeout=15000)
  page.screenshot(path='build/v04-Imported-Mesh.png')
  page.click('#nextBtn');expect(page.locator('#setupMesh')).to_be_visible()
  names=[r[0] for r in srv.app.quality_report['quality']['boundaries']]
  for i,n in enumerate(names):
   page.select_option(f'#bcType{i}',{'inlet':'velocity-inlet','outlet':'static-pressure-outlet','wall':'wall'}[n]);page.fill(f'#bcVal{i}','0.06' if n=='inlet' else '0')
  page.click('#setupMesh');expect(page.locator('#setupSaved')).to_be_visible(timeout=15000);expect(page.locator('#dialog')).not_to_be_visible();page.click('#runBtn')
  expect(page.locator('#pageTitle')).to_contain_text('Hasil aliran',timeout=60000);expect(page.locator('#phaseTag')).to_have_text('SELESAI');expect(page.locator('#viewbadge')).to_contain_text('speed',timeout=15000)
  page.check('#streams');page.wait_for_timeout(1000);page.screenshot(path='build/v04-Imported-Result.png')
  assert srv.app.result['solves'][-1]['converged']
  assert not errors,errors
  print('PASS: external STEP -> manual face selection -> tetra mesh -> physical conditions -> real solve -> 3D results',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
