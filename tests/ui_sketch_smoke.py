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
  cad.click('#openSketchPanel');expect(cad.locator('#sketchCanvas')).to_be_visible();cad.wait_for_timeout(400)
  def point(x,y):
   b=cad.locator('#sketchCanvas').bounding_box();cad.mouse.click(b['x']+b['width']/2+x*2.2,b['y']+b['height']/2-y*2.2)
  # draw a genuinely concave pentagon by mouse, no coordinates entered in the input fields
  for x,y in [(-65,-35),(65,-35),(65,45),(0,20),(-65,45)]:point(x,y)
  cad.click('#skClose');expect(cad.locator('#skStatus')).to_contain_text('PROFIL TERTUTUP')
  cad.fill('#skHeight','180');cad.locator('#skHeight').blur()
  cad.click('#skSave');cad.wait_for_selector('dialog[open]');cad.click('#dialogClose')
  cad.screenshot(path='build/Sketch-Polygon.png')
  assert srv.app.sketch_draft()['points']==[[-65,-35],[65,-35],[65,45],[0,20],[-65,45]]
  cad.click('#skExtrude');expect(cad.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(cad.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=20000)
  m=srv.app.cad_meta();assert m['cad_valid'];assert m['parameters']['shape']=='extrude';assert m['parameters']['height']==180
  cad.screenshot(path='build/Sketch-Extruded.png')
  with cad.expect_popup(timeout=15000) as pop:cad.click('#goMesh')
  mesh=pop.value;expect(mesh.locator('#meshCAD')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','14');mesh.click('#meshCAD')
  expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(mesh.locator('#viewbadge')).to_contain_text('Mesh')
  with mesh.expect_popup() as pop:mesh.click('#nextBtn')
  flow=pop.value;expect(flow.locator('#density')).to_be_visible(timeout=15000);flow.click('#runBtn');expect(flow.locator('#pageTitle')).to_contain_text('Jalankan hitung',timeout=15000);expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000);expect(flow.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
  assert srv.app.result['solves'][-1]['converged']
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.select_option('#sliceAxis','x');post.check('#streams');post.wait_for_timeout(700);post.screenshot(path='build/Sketch-Result.png')
  # new circle by mouse: shape switch, center, radius, exact B-Rep extrusion.
  cad.click('#openSketch');expect(cad.locator('#sketchCanvas')).to_be_visible();cad.click('#skCircle');cad.click('#skReset');cad.click('#skFit');cad.wait_for_timeout(300)
  point(0,0);point(35,0);expect(cad.locator('#skStatus')).to_contain_text('PROFIL TERTUTUP')
  cad.fill('#skHeight','150');cad.locator('#skHeight').blur();cad.screenshot(path='build/Sketch-Circle.png')
  cad.click('#skExtrude');expect(cad.locator('#cadShape')).to_have_value('circle_extrude',timeout=60000);expect(cad.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
  m=srv.app.cad_meta();assert m['parameters']['shape']=='circle_extrude';assert math.isclose(m['volume_m3'],math.pi*35**2*150*1e-9,rel_tol=1e-7)
  cad.screenshot(path='build/Sketch-Cylinder.png')
  # CAD change must invalidate previously computed flow result in Post.
  expect(post.locator('#central')).to_contain_text('Hasil kedaluwarsa',timeout=15000)
  cad.click('#openSketch');cad.click('#skRectangle');cad.click('#skFit');cad.wait_for_timeout(150)
  point(-50,-30);point(50,30);expect(cad.locator('#skStatus')).to_contain_text('PROFIL TERTUTUP')
  cad.click('#skUndo');expect(cad.locator('#skStatus')).to_contain_text('SKETSA TERBUKA');point(50,30)
  cad.fill('#skHeight','120');cad.locator('#skHeight').blur();cad.screenshot(path='build/Sketch-Rectangle.png')
  cad.click('#skExtrude');expect(cad.locator('#cadShape')).to_have_value('extrude',timeout=60000);expect(cad.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
  assert math.isclose(srv.app.cad_meta()['volume_m3'],100*60*120*1e-9,rel_tol=1e-7)
  assert not errors,errors
  print('PASS: mouse polygon -> saved draft -> exact BRep -> mesh -> real flow -> post; mouse circle exact extrusion; stale propagation',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
