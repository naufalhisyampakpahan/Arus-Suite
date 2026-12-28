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
  ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[]
  ctx.on('page',lambda page:page.on('pageerror',lambda e:errors.append(str(e))))
  wb=ctx.new_page();url=f'http://127.0.0.1:{srv.server_port}/';wb.goto(url+'?module=workbench')
  expect(wb.locator('.schematic')).to_be_visible(timeout=15000);expect(wb.locator('body')).to_have_attribute('data-module','workbench');expect(wb.locator('.navpanel')).to_be_hidden();expect(wb.locator('.dock')).to_be_hidden()
  wb.screenshot(path='build/Suite-Workbench-Start.png')
  with wb.expect_popup() as pop:wb.locator('[data-open-module=cad]').click()
  cad=pop.value;expect(cad.locator('#pageTitle')).to_contain_text('Bentuk geometri');expect(cad.locator('body')).to_have_attribute('data-module','cad');expect(cad.locator('.dock')).to_be_hidden();expect(cad.locator('#workflow')).to_have_text('MODEL TREE')
  cad.locator('#caseImport').set_input_files(str(root/'examples/transition.step'))
  expect(cad.locator('#confirmFluid')).to_be_visible(timeout=30000);expect(cad.locator('#viewbadge')).to_contain_text('Model impor')
  m=srv.app.cad_meta();inlet=next(f['id'] for f in m['faces'] if abs(f['center_mm'][2])<1e-6);outlet=next(f['id'] for f in m['faces'] if abs(f['center_mm'][2]-200)<1e-6)
  cad.select_option(f'#faceGroup{inlet}','inlet');cad.select_option(f'#faceGroup{outlet}','outlet');cad.click('#remainingWalls');cad.check('#confirmFluid')
  cad.screenshot(path='build/Suite-CAD.png')
  with cad.expect_popup(timeout=15000) as pop:cad.click('#goMesh')
  mesh=pop.value;expect(mesh.locator('body')).to_have_attribute('data-module','mesh');expect(mesh.locator('.dock')).to_be_hidden();expect(mesh.locator('#workflow')).to_have_text('MESH INSPECTOR')
  expect(mesh.locator('#meshImported')).to_be_enabled(timeout=15000)
  expect(mesh.locator('[data-mesh-group=inlet]')).to_contain_text('1 muka');expect(mesh.locator('[data-mesh-group=outlet]')).to_contain_text('1 muka');assert srv.app.cad_meta()['draft_assignments'][str(inlet)]=='inlet'
  mesh.fill('#cadMeshSize','12');mesh.click('#meshImported');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(mesh.locator('#viewbadge')).to_contain_text('Mesh',timeout=15000)
  mesh.screenshot(path='build/Suite-Mesh.png');expect(wb.locator('[data-module-card=mesh] .modbadge')).to_have_text('SIAP',timeout=15000)
  with mesh.expect_popup() as pop:mesh.click('#nextBtn')
  flow=pop.value;expect(flow.locator('body')).to_have_attribute('data-module','flow');expect(flow.locator('.dock')).to_be_visible();expect(flow.locator('#setupMesh')).to_be_visible(timeout=15000)
  names=[r[0] for r in srv.app.quality_report['quality']['boundaries']]
  for i,n in enumerate(names):
   flow.select_option(f'#bcType{i}',{'inlet':'velocity-inlet','outlet':'static-pressure-outlet','wall':'wall'}[n]);flow.fill(f'#bcVal{i}','0.06' if n=='inlet' else '0')
  flow.click('#setupMesh');expect(flow.locator('#setupSaved')).to_be_visible(timeout=15000);expect(flow.locator('#dialog')).not_to_be_visible();flow.click('#runBtn');expect(flow.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
  expect(flow.locator('#pageTitle')).to_contain_text('Jalankan hitung');flow.screenshot(path='build/Suite-Flow.png')
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('body')).to_have_attribute('data-module','post');expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000)
  post.check('#streams');post.wait_for_timeout(700);post.screenshot(path='build/Suite-Post.png');expect(post.locator('.navpanel')).to_be_hidden();expect(post.locator('.dock')).to_be_hidden()
  post.click('#toggleSettings');expect(post.locator('.properties')).to_be_hidden();post.screenshot(path='build/Suite-Post-Full.png')
  post.click('#toggleAnalytics');expect(post.locator('.dock')).to_be_visible();post.click('#toggleAnalytics');expect(post.locator('.dock')).to_be_hidden();post.click('#toggleSettings');expect(post.locator('.properties')).to_be_visible()
  expect(wb.locator('[data-module-card=post] .modbadge')).to_have_text('SIAP',timeout=15000)
  wb.screenshot(path='build/Suite-Workbench-Done.png')
  # Editing the setup in Flow invalidates post results in its already open window.
  flow.click('[data-stage=physics]');expect(flow.locator('#density')).to_be_visible();flow.fill('#density','1.25');flow.click('#savePhysics');flow.wait_for_selector('dialog[open]');flow.click('#dialogClose')
  expect(post.locator('#central')).to_contain_text('Hasil kedaluwarsa',timeout=15000)
  expect(wb.locator('[data-module-card=post] .modbadge')).to_have_text('PERLU DIPERBARUI',timeout=15000)
  expect(wb.locator('[data-module-card=mesh] .modbadge')).to_have_text('SIAP')
  wb.screenshot(path='build/Suite-Workbench-Stale.png')
  assert not errors,errors
  print('PASS: separate Workbench/CAD/Mesh/Flow/Post windows, shared mapping, real solve, stale propagation',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
