"""Real browser mixed loft per-station edit, undo, save, reload and native CFD."""
import os,tempfile,threading,math
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[];ctx.on('page',lambda a:a.on('pageerror',lambda e:errors.append(str(e))))
   page=ctx.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');page.click('[data-ribbon="loft_stations"]');expect(page.locator('#loftCanvas')).to_be_visible()
   page.select_option('#loftType','mixed');expect(page.locator('#loftStationType')).to_have_value('rectangle');page.select_option('#loftStationType','circle');expect(page.locator('#loftR')).to_be_visible();page.fill('#loftR','25');page.locator('#loftR').blur();expect(page.locator('#loftBuild')).to_be_enabled()
   page.click('[data-station="2"]');page.select_option('#loftStationType','circle');page.click('#loftUndo');expect(page.locator('#loftStationType')).to_have_value('rectangle');page.click('#loftRedo');expect(page.locator('#loftStationType')).to_have_value('circle')
   page.fill('#loftR','18');page.locator('#loftR').blur();page.click('#loftAdd');expect(page.locator('[data-station]')).to_have_count(4);page.select_option('#loftStationType','rectangle');page.fill('#loftW','55');page.locator('#loftW').blur();page.fill('#loftD','75');page.locator('#loftD').blur();expect(page.locator('#loftBuild')).to_be_enabled();page.click('#loftFit');page.screenshot(path='build/Arus-mixed-loft-layout.png')
   page.click('#loftSave');expect(page.locator('#dialogContent')).to_contain_text('Draf loft tersimpan');page.click('#dialogClose');page.reload();page.click('[data-ribbon="loft_stations"]');expect(page.locator('#loftType')).to_have_value('mixed');expect(page.locator('[data-station]')).to_have_count(4);page.click('#loftBuild');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);m=w.cad_meta();assert m['loft_caps_suggested'];assert [r['profile_type'] for r in m['parameters']['stations']]==['circle','rectangle','circle','rectangle'];assert math.isclose(m['volume_m3'],m['analytical_volume_m3'],rel_tol=1e-6);page.screenshot(path='build/Arus-mixed-loft-solid.png');page.check('#confirmFluid')
   with page.expect_popup() as pop:page.click('#goMesh')
   mesh=pop.value;expect(mesh.locator('#meshImported')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','12');mesh.click('#meshImported');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
   with mesh.expect_popup() as pop:mesh.click('#nextBtn')
   flow=pop.value;expect(flow.locator('#setupMesh')).to_be_visible(timeout=15000);names=[r[0] for r in w.quality_report['quality']['boundaries']]
   for i,n in enumerate(names):flow.select_option(f'#bcType{i}',{'inlet':'velocity-inlet','outlet':'static-pressure-outlet','wall':'wall'}[n]);flow.fill(f'#bcVal{i}','0.06' if n=='inlet' else '0')
   flow.click('#setupMesh');expect(flow.locator('#setupSaved')).to_be_visible(timeout=15000);expect(flow.locator('#dialog')).not_to_be_visible();flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
   with flow.expect_popup() as pop:flow.click('#nextBtn')
   post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.select_option('#displayMode','surface');post.wait_for_timeout(300);post.screenshot(path='build/Arus-mixed-loft-flow.png');assert not errors,errors;assert w.result['solves'][-1]['converged'];print('MIXED BROWSER',w.cad_meta()['mesh_cells'],w.result['solves'][-1]['iterations']);browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual mixed per-station GUI, draft and native CFD')
