"""Actual multi-station visual editing, draft, native solid+mesh+flow."""
import os,tempfile,threading,math
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[];ctx.on('page',lambda a:a.on('pageerror',lambda e:errors.append(str(e))))
   page=ctx.new_page();page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');page.click('[data-ribbon="loft_stations"]');expect(page.locator('#loftCanvas')).to_be_visible();expect(page.locator('[data-station]')).to_have_count(3)
   page.click('[data-station="2"]');page.click('#loftAdd');expect(page.locator('[data-station]')).to_have_count(4);page.fill('#loftZ','180');page.locator('#loftZ').blur();expect(page.locator('#loftBuild')).to_be_disabled();expect(page.locator('#loftStatus')).to_contain_text('harus naik')
   for id,val in [('loftZ',320),('loftW',30),('loftD',25),('loftU',25),('loftV',-5)]:page.fill('#'+id,str(val));page.locator('#'+id).blur()
   expect(page.locator('#loftBuild')).to_be_enabled();page.select_option('#loftView','xz');page.click('#loftFit');b=page.locator('#loftCanvas').bounding_box();k=.76*min(b['width']/100,b['height']/320);px=b['x']+b['width']/2+25*k;py=b['y']+b['height']/2-160*k
   page.mouse.move(px,py);page.mouse.down();page.mouse.move(px+10*k,py-10*k,steps=5);page.mouse.up();expect(page.locator('#loftU')).to_have_value('35');expect(page.locator('#loftZ')).to_have_value('330');page.click('#loftUndo');expect(page.locator('#loftZ')).to_have_value('320');page.click('#loftRedo');expect(page.locator('#loftZ')).to_have_value('330');page.fill('#loftZ','');page.locator('#loftZ').blur();expect(page.locator('#loftBuild')).to_be_disabled();page.fill('#loftZ','330');page.locator('#loftZ').blur();page.select_option('#loftType','circle');expect(page.locator('#loftR')).to_be_visible();expect(page.locator('#loftBuild')).to_be_enabled();page.click('#loftUndo');expect(page.locator('#loftType')).to_have_value('rectangle');expect(page.locator('#loftZ')).to_have_value('330')
   page.select_option('#loftView','iso');page.click('#loftFit');page.screenshot(path='build/Arus-loft-stations-layout.png');page.click('#loftSave');expect(page.locator('#dialogContent')).to_contain_text('Draf loft tersimpan');page.click('#dialogClose');page.reload();page.click('[data-ribbon="loft_stations"]');expect(page.locator('[data-station]')).to_have_count(4);page.click('[data-station="3"]');expect(page.locator('#loftZ')).to_have_value('330');page.click('#loftBuild');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);expect(page.locator('#phaseTag')).to_have_text('SELESAI');m=w.cad_meta();assert m['loft_station_count']==4;assert m['loft_caps_suggested'];rows=m['parameters']['stations'];expected=0
   for a,b in zip(rows,rows[1:]):
    A,D=a['width_mm'],a['depth_mm'];dw,dd=b['width_mm']-A,b['depth_mm']-D;expected+=(b['z_mm']-a['z_mm'])*(A*D+(A*dd+D*dw)/2+dw*dd/3)
   assert math.isclose(m['volume_m3'],expected*1e-9,rel_tol=1e-6);page.screenshot(path='build/Arus-loft-stations-solid.png');page.check('#confirmFluid')
   with page.expect_popup() as pop:page.click('#goMesh')
   mesh=pop.value;expect(mesh.locator('#meshImported')).to_be_enabled(timeout=15000);mesh.fill('#cadMeshSize','12');mesh.click('#meshImported');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(mesh.locator('#viewbadge')).to_contain_text('Mesh')
   with mesh.expect_popup() as pop:mesh.click('#nextBtn')
   flow=pop.value;expect(flow.locator('#setupMesh')).to_be_visible(timeout=15000);names=[r[0] for r in w.quality_report['quality']['boundaries']]
   for i,n in enumerate(names):flow.select_option(f'#bcType{i}',{'inlet':'velocity-inlet','outlet':'static-pressure-outlet','wall':'wall'}[n]);flow.fill(f'#bcVal{i}','0.06' if n=='inlet' else '0')
   flow.click('#setupMesh');expect(flow.locator('#setupSaved')).to_be_visible(timeout=15000);expect(flow.locator('#dialog')).not_to_be_visible();flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
   with flow.expect_popup() as pop:flow.click('#nextBtn')
   post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.select_option('#displayMode','surface');post.wait_for_timeout(300);post.screenshot(path='build/Arus-loft-stations-flow.png');assert not errors,errors;assert w.result['solves'][-1]['converged'];browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual station table+drag, draft, exact loft, native cap review, mesh and converged flow')
