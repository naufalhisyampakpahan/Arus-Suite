from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os,math
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
root=Path.cwd()
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.getenv('CHROME_TEST_EXE',str((root.parent/'arus-studio/.tools/chrome-test/chrome-headless-shell-linux64/chrome-headless-shell').resolve())),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  cad=ctx.new_page();cad.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad')
  cad.select_option('#cadShape','box')
  for k,v in [('length',120),('width',80),('height',150)]:cad.locator(f'[data-cad={k}]').fill(str(v))
  cad.click('#buildCAD');expect(cad.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=60000);expect(cad.locator('#phaseTag')).to_have_text('SELESAI');expect(cad.locator('#openFeatures')).to_be_enabled()
  source=srv.app.cad_ref
  cad.click('#openFeatures');expect(cad.locator('#featureOp')).to_be_visible()
  cad.fill('#f_x','60');cad.fill('#f_y','40');cad.fill('#f_radius','12')
  cad.screenshot(path='build/Feature-Hole-Setup.png');cad.click('#applyFeature')
  expect(cad.locator('#confirmFluid')).to_be_visible(timeout=60000);expect(cad.locator('#viewbadge')).to_contain_text('Solid fitur',timeout=15000)
  m=srv.app.cad_meta();assert m['operation']=='hole';assert math.isclose(m['volume_m3'],(120*80*150-math.pi*12**2*150)*1e-9,rel_tol=1e-7)
  cad.screenshot(path='build/Feature-Hole-Result.png')
  inlet=next(f['id'] for f in m['faces'] if abs(f['center_mm'][2])<1e-6);outlet=next(f['id'] for f in m['faces'] if abs(f['center_mm'][2]-150)<1e-6)
  cad.select_option(f'#faceGroup{inlet}','inlet');cad.select_option(f'#faceGroup{outlet}','outlet');cad.click('#remainingWalls');cad.check('#confirmFluid')
  with cad.expect_popup() as pop:cad.click('#goMesh')
  mesh=pop.value;expect(mesh.locator('#meshImported')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','15');mesh.click('#meshImported')
  expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(mesh.locator('#viewbadge')).to_contain_text('Mesh',timeout=15000)
  with mesh.expect_popup() as pop:mesh.click('#nextBtn')
  flow=pop.value;expect(flow.locator('#setupMesh')).to_be_visible(timeout=15000)
  names=[r[0] for r in srv.app.quality_report['quality']['boundaries']]
  for i,n in enumerate(names):
   flow.select_option(f'#bcType{i}',{'inlet':'velocity-inlet','outlet':'static-pressure-outlet','wall':'wall'}[n]);flow.fill(f'#bcVal{i}','0.06' if n=='inlet' else '0')
  flow.click('#setupMesh');flow.wait_for_selector('dialog[open]');flow.click('#dialogClose');flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=20000);post.select_option('#sliceAxis','x');post.check('#streams');post.wait_for_timeout(700);post.screenshot(path='build/Feature-Hole-Flow.png')
  # Restore original revision then select an actual edge and apply fillet.
  cad.click('#cadHistory');expect(cad.locator('dialog[open]')).to_be_visible();cad.screenshot(path='build/Feature-History.png')
  revision=next(r['id'] for r in srv.app.cad_history() if r['name']=='box')
  cad.locator('[data-revision="'+revision+'"]').click();expect(cad.locator('#cadShape')).to_have_value('box',timeout=15000)
  assert srv.app.cad_ref==source
  cad.click('#openFeatures');cad.select_option('#featureOp','fillet');cad.locator('[data-edge="1"]').check();cad.fill('#f_amount','3');cad.screenshot(path='build/Feature-Edge-Pick.png');cad.click('#applyFeature')
  expect(cad.locator('#confirmFluid')).to_be_visible(timeout=60000);expect(cad.locator('#phaseTag')).to_have_text('SELESAI')
  assert srv.app.cad_meta()['operation']=='fillet';expect(post.locator('#central')).to_contain_text('Hasil kedaluwarsa',timeout=15000)
  cad.screenshot(path='build/Feature-Fillet.png')
  # Revolve a drawn rectangle on +X about Y axis, no scripted coordinates in the app.
  cad.click('#openSketch');expect(cad.locator('#sketchCanvas')).to_be_visible();cad.click('#skRectangle');cad.click('#skFit');cad.wait_for_timeout(250)
  def point(x,y):
   b=cad.locator('#sketchCanvas').bounding_box();cad.mouse.click(b['x']+b['width']/2+x*2.2,b['y']+b['height']/2-y*2.2)
  point(20,-50);point(60,50);expect(cad.locator('#skStatus')).to_contain_text('PROFIL TERTUTUP')
  cad.click('#skRevolveTop');expect(cad.locator('#skRevolve')).to_be_visible();expect(cad.locator('#skRevolve')).to_be_enabled();cad.screenshot(path='build/Feature-Revolve-Sketch.png');cad.click('#skRevolve')
  expect(cad.locator('#confirmFluid')).to_be_visible(timeout=60000);expect(cad.locator('#phaseTag')).to_have_text('SELESAI')
  m=srv.app.cad_meta();assert m['operation']=='revolve';assert math.isclose(m['volume_m3'],math.pi*(60**2-20**2)*100*.5e-9,rel_tol=1e-7)
  cad.screenshot(path='build/Feature-Revolve.png');assert not errors,errors
  print('PASS: hole -> named faces -> mesh -> actual flow; revision restore, edge selection + fillet; drawn revolve',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
