"""Real human-style path drawing, exact native sweep and native CFD handoff."""
import os,tempfile,threading,math
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[];ctx.on('page',lambda a:a.on('pageerror',lambda e:errors.append(str(e))))
   page=ctx.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');page.click('[data-ribbon="sweep_pipe"]');expect(page.locator('#sweepCanvas')).to_be_visible();expect(page.locator('#sweepBuild')).to_be_disabled()
   b=page.locator('#sweepCanvas').bounding_box();assert b['height']>200
   def xy(x,y):return b['x']+b['width']/2+x*1.5,b['y']+b['height']/2-y*1.5
   for x,y in [(-120,-60),(0,-60),(0,60),(120,60)]:page.mouse.click(*xy(x,y))
   expect(page.locator('[data-sweep-point]')).to_have_count(8);expect(page.locator('#sweepBuild')).to_be_enabled()
   page.fill('#sweepWall','3');page.fill('#sweepBend','150');expect(page.locator('#sweepBuild')).to_be_disabled();expect(page.locator('#sweepStatus')).to_contain_text('terlalu besar');page.fill('#sweepBend','35');expect(page.locator('#sweepBuild')).to_be_enabled()
   page.mouse.move(*xy(120,60));page.mouse.down();page.mouse.move(*xy(140,60),steps=6);page.mouse.up();expect(page.locator('[data-sweep-point="3"][data-axis="0"]')).to_have_value('140');page.click('#sweepUndo');expect(page.locator('[data-sweep-point="3"][data-axis="0"]')).to_have_value('120');page.click('#sweepRedo');expect(page.locator('[data-sweep-point="3"][data-axis="0"]')).to_have_value('140');page.fill('[data-sweep-point="3"][data-axis="0"]','120');page.locator('[data-sweep-point="3"][data-axis="0"]').blur();expect(page.locator('#sweepBuild')).to_be_enabled()
   page.screenshot(path='build/Arus-sweep-path.png');page.click('#sweepSave');expect(page.locator('#dialogContent')).to_contain_text('Draf jalur pipa tersimpan');page.click('#dialogClose');page.reload();page.click('[data-ribbon="sweep_pipe"]');expect(page.locator('[data-sweep-point="3"][data-axis="0"]')).to_have_value('120');expect(page.locator('#sweepBuild')).to_be_enabled();expect(page.locator('#sweepWall')).to_have_value('3');page.click('#sweepBuild');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);expect(page.locator('#phaseTag')).to_have_text('SELESAI');m=w.cad_meta();assert m['sweep_caps_suggested'];assert math.isclose(m['volume_m3'],math.pi*144*(360-140+35*math.pi)*1e-9,rel_tol=1e-6)
   assert m['wall_available'];assert math.isclose(m['wall_volume_m3'],math.pi*(15**2-12**2)*(360-140+35*math.pi)*1e-9,rel_tol=1e-6)
   expect(page.locator('#confirmFluid')).not_to_be_checked();page.click('#showWallSolid');expect(page.locator('#viewbadge')).to_contain_text('Dinding padat');expect(page.locator('#confirmFluid')).to_have_count(0);expect(page.locator('#nextBtn')).to_be_disabled();page.screenshot(path='build/Arus-sweep-wall.png')
   with page.expect_download() as wall_download:page.click('#wallStep')
   wall_download.value.save_as('build/Arus-sweep-wall.step');from pathlib import Path;assert Path('build/Arus-sweep-wall.step').read_bytes()==(w.cad_ref/'wall.step').read_bytes()
   page.click('#wallBackFluid');expect(page.locator('#confirmFluid')).to_be_visible();expect(page.locator('#goMesh')).to_be_disabled();page.check('#confirmFluid');expect(page.locator('#goMesh')).to_be_enabled();page.screenshot(path='build/Arus-sweep-solid.png')
   with page.expect_popup() as pop:page.click('#goMesh')
   mesh=pop.value;expect(mesh.locator('#meshImported')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','8');mesh.click('#meshImported');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(mesh.locator('#viewbadge')).to_contain_text('Mesh');mesh.screenshot(path='build/Arus-sweep-mesh.png')
   with mesh.expect_popup() as pop:mesh.click('#nextBtn')
   flow=pop.value;expect(flow.locator('#setupMesh')).to_be_visible(timeout=15000);names=[r[0] for r in w.quality_report['quality']['boundaries']]
   for i,n in enumerate(names):flow.select_option(f'#bcType{i}',{'inlet':'velocity-inlet','outlet':'static-pressure-outlet','wall':'wall'}[n]);flow.fill(f'#bcVal{i}','0.06' if n=='inlet' else '0')
   flow.click('#setupMesh');expect(flow.locator('#setupSaved')).to_be_visible(timeout=15000);expect(flow.locator('#dialog')).not_to_be_visible();flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
   with flow.expect_popup() as pop:flow.click('#nextBtn')
   post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.select_option('#displayMode','surface');post.wait_for_timeout(300);post.screenshot(path='build/Arus-sweep-flow.png');assert w.result['solves'][-1]['converged'];assert not errors,errors
   browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual drawn/dragged, undo/redo and numeric pipe sweep, known volume, suggested caps, mesh and converged native flow')
