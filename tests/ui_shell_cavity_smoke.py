"""Native OCC cavity shell selected with real viewport and list, then CFD."""
import tempfile,threading,os,math
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
from tests.test_shell_cavity import wait
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());w.cad_start('build',{'shape':'box','length':100,'width':80,'height':60});wait(w);source=w.cad_ref;c=w.cad_workplanes();ids=[f['id'] for f in c['faces'] if abs(f['center_mm'][0])<1e-6 or abs(f['center_mm'][0]-100)<1e-6]
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
   page=ctx.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');page.click('[data-ribbon="shell"]');expect(page.locator('#shellApply')).to_be_disabled(timeout=15000)
   page.click('#cadTop');rect=page.locator('#viewroot canvas').bounding_box();page.mouse.click(rect['x']+rect['width']/2,rect['y']+rect['height']/2);expect(page.locator('[data-shell-face]:checked')).to_have_count(1)
   page.click('#shellClear');expect(page.locator('[data-shell-face]:checked')).to_have_count(0)
   for i in ids:page.locator(f'[data-shell-face="{i}"]').check()
   expect(page.locator('#shellApply')).to_be_disabled();page.check('#shellConfirm');expect(page.locator('#shellApply')).to_be_enabled();page.fill('#shellThickness','40');page.click('#shellApply');expect(page.locator('[role="alert"]')).to_contain_text('Solid lama aman',timeout=60000);assert w.cad_ref==source;expect(page.locator('[data-shell-face]:checked')).to_have_count(2)
   page.fill('#shellThickness','5');page.screenshot(path='build/Arus-shell-openings.png');page.click('#shellApply');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);assert w.cad_meta()['operation']=='shell_cavity';sh=w.cad_meta()['shell_cavity'];assert math.isclose(w.cad_meta()['volume_m3'],.00035) and math.isclose(w.cad_meta()['wall_volume_m3'],.00013)
   expect(page.locator('#properties')).to_contain_text('Bukaan kandidat muka mesh');page.screenshot(path='build/Arus-shell-cavity.png')
   page.click('#showWallSolid');expect(page.locator('#viewbadge')).to_contain_text('Dinding padat',timeout=15000);page.screenshot(path='build/Arus-shell-wall.png');page.click('#wallBackFluid')
   inlet,outlet=[f['mesh_face_id'] for f in sh['openings']];page.select_option(f'#faceGroup{inlet}','inlet');page.select_option(f'#faceGroup{outlet}','outlet');page.click('#remainingWalls');page.check('#confirmFluid')
   with page.expect_popup() as pop:page.click('#goMesh')
   mesh=pop.value;expect(mesh.locator('#meshImported')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','8');mesh.click('#meshImported');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000)
   with mesh.expect_popup() as pop:mesh.click('#nextBtn')
   flow=pop.value;expect(flow.locator('#setupMesh')).to_be_visible(timeout=15000);names=[r[0] for r in w.quality_report['quality']['boundaries']]
   for i,n in enumerate(names):
    flow.select_option(f'#bcType{i}',{'inlet':'velocity-inlet','outlet':'static-pressure-outlet','wall':'wall'}[n]);flow.fill(f'#bcVal{i}','0.06' if n=='inlet' else '0')
   flow.click('#setupMesh');expect(flow.locator('#setupSaved')).to_be_visible(timeout=15000);expect(flow.locator('#dialog')).not_to_be_visible();flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
   with flow.expect_popup() as pop:flow.click('#nextBtn')
   post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.screenshot(path='build/Arus-shell-flow.png');assert not errors,errors
   print('SHELL BROWSER',w.grid.GetNumberOfCells(),w.result['solves'][-1]['iterations'],flush=True);browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual 3D shell pick/list, kernel rollback and retry, separate wall/cavity, boundary assignment and native CFD')
