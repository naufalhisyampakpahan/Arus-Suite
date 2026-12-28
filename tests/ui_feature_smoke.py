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
  flow.click('#setupMesh');expect(flow.locator('#setupSaved')).to_be_visible(timeout=15000);expect(flow.locator('#dialog')).not_to_be_visible();flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=20000);post.select_option('#sliceAxis','x');post.check('#streams');post.wait_for_timeout(700);post.screenshot(path='build/Feature-Hole-Flow.png')
  # Restore original revision then select an actual edge and apply fillet.
  cad.click('#cadHistory');expect(cad.locator('dialog[open]')).to_be_visible();cad.screenshot(path='build/Feature-History.png')
  revision=next(r['id'] for r in srv.app.cad_history() if r['name']=='box')
  cad.locator('[data-revision="'+revision+'"]').click();expect(cad.locator('#cadShape')).to_have_value('box',timeout=15000)
  assert srv.app.cad_ref==source
  cad.click('#openFeatures');cad.select_option('#featureOp','fillet');expect(cad.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000)
  expect(cad.locator('#applyFeature')).to_be_disabled();cad.click('#cadTop');cad.wait_for_timeout(200)
  # Orthographic-like top camera, known native box; compute CSS coordinates from the actual perspective fit.
  canvas=cad.locator('#viewroot canvas');rect=canvas.bounding_box();w,h=rect['width'],rect['height'];half=math.radians(19);diag=math.sqrt(.12**2+.08**2+.15**2)
  distance=diag*.5/math.sin(min(half,math.atan(math.tan(half)*w/h)))*1.09
  scale=h/(2*math.tan(half)*(distance-.075));m=srv.app.cad_meta()
  def top_edge(x,y):return next(e['id'] for e in m['edges'] if all(abs(a-b)<1e-5 for a,b in zip(e['center_mm'],[x,y,150])))
  def click_top(x,y):
   edge=top_edge(x,y);px=rect['x']+w/2+(x-60)*.001*scale;py=rect['y']+h/2-(y-40)*.001*scale
   cad.mouse.move(px,py);expect(cad.locator('#edgeHover')).to_have_attribute('data-edge-id',str(edge));cad.mouse.click(px,py);return edge
  edge=click_top(60,0);expect(cad.locator(f'[data-edge="{edge}"]')).to_be_checked();expect(cad.locator('#applyFeature')).to_be_enabled()
  second=click_top(120,40);expect(cad.locator(f'[data-edge="{second}"]')).to_be_checked()
  click_top(120,40);expect(cad.locator(f'[data-edge="{second}"]')).not_to_be_checked();cad.screenshot(path='build/Feature-Edge-Pick.png')
  # No accidental face selection or ambiguous vertex selection when clicking the interior or corner.
  cad.mouse.click(rect['x']+w/2,rect['y']+h/2);expect(cad.locator('[data-edge]:checked')).to_have_count(1)
  cad.click('#clearEdges');expect(cad.locator('#applyFeature')).to_be_disabled()
  # Keyboard/list fallback, invalid amount, failed real kernel rollback and retained selection.
  edge=click_top(60,0);cad.fill('#f_amount','0');expect(cad.locator('#applyFeature')).to_be_disabled();cad.fill('#f_amount','100');cad.click('#applyFeature')
  expect(cad.locator('[role="alert"]')).to_contain_text('Solid sebelumnya aman',timeout=60000);expect(cad.locator(f'[data-edge="{edge}"]')).to_be_checked();expect(cad.locator('#f_amount')).to_have_value('100');assert srv.app.cad_ref==source
  cad.fill('#f_amount','3');cad.screenshot(path='build/Feature-Edge-Recovery.png');cad.click('#applyFeature')
  expect(cad.locator('#confirmFluid')).to_be_visible(timeout=60000);expect(cad.locator('#phaseTag')).to_have_text('SELESAI')
  assert srv.app.cad_meta()['operation']=='fillet';assert srv.app.cad_meta()['feature_chain'][-1]['parameters']['edges']==[edge];assert math.isclose(srv.app.cad_meta()['volume_m3'],(120*80*150-(1-math.pi/4)*3**2*120)*1e-9,rel_tol=1e-6);expect(post.locator('#central')).to_contain_text('Hasil kedaluwarsa',timeout=15000)
  cad.screenshot(path='build/Feature-Fillet.png')
  # Other CAD window restores the original model while a selection is active.
  cad.click('#openFeatures');cad.select_option('#featureOp','chamfer');cad.locator('[data-edge="1"]').check();expect(cad.locator('#applyFeature')).to_be_enabled()
  other=ctx.new_page();other.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');other.click('#cadHistory');other.locator('[data-revision="'+revision+'"]').click();expect(other.locator('#cadShape')).to_have_value('box',timeout=15000)
  expect(cad.locator('[data-edge]:checked')).to_have_count(0,timeout=15000);expect(cad.locator('#applyFeature')).to_be_disabled();assert srv.app.cad_ref==source
  # List selection remains a real editable fallback in a restored native revision.
  cad.locator(f'[data-edge="{edge}"]').focus();cad.keyboard.press('Space');expect(cad.locator(f'[data-edge="{edge}"]')).to_be_checked();cad.fill('#f_amount','3');cad.click('#applyFeature')
  expect(cad.locator('#confirmFluid')).to_be_visible(timeout=60000);expect(cad.locator('#phaseTag')).to_have_text('SELESAI');assert srv.app.cad_meta()['operation']=='chamfer'
  assert math.isclose(srv.app.cad_meta()['volume_m3'],(120*80*150-.5*3**2*120)*1e-9,rel_tol=1e-6);cad.screenshot(path='build/Feature-Chamfer.png');other.close()
  # Revolve a drawn rectangle on +X about Y axis, no scripted coordinates in the app.
  cad.click('#openSketch');expect(cad.locator('#sketchCanvas')).to_be_visible();cad.click('#skRectangle');cad.click('#skFit');cad.wait_for_timeout(250)
  def point(x,y):
   b=cad.locator('#sketchCanvas').bounding_box();cad.mouse.click(b['x']+b['width']/2+x*2.2,b['y']+b['height']/2-y*2.2)
  point(20,-50);point(60,50);expect(cad.locator('#skStatus')).to_contain_text('PROFIL TERTUTUP')
  cad.click('#skRevolveTop');expect(cad.locator('#skRevolve')).to_be_visible();expect(cad.locator('#skRevolve')).to_be_enabled();cad.screenshot(path='build/Feature-Revolve-Sketch.png');cad.click('#skRevolve')
  expect(cad.locator('#confirmFluid')).to_be_visible(timeout=60000);expect(cad.locator('#phaseTag')).to_have_text('SELESAI')
  m=srv.app.cad_meta();assert m['operation']=='revolve';assert math.isclose(m['volume_m3'],math.pi*(60**2-20**2)*100*.5e-9,rel_tol=1e-7)
  cad.screenshot(path='build/Feature-Revolve.png');assert not errors,errors
  print('PASS: hole -> named faces -> mesh -> actual flow; revision restore, viewport multi-edge selection, failed kernel recovery, stale cross-window reset, fillet/chamfer analytical volumes, keyboard fallback; drawn revolve',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
