"""Real native mesh and actual browser: filter, empty selection, slice and reset."""
import os,tempfile,threading,time
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(t,find_solver())
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  w=srv.app
  w.edit(dict(action='mesh_config',type='hex',dimension=3,cells=[8,8,8],refine=0,budget=10000,grading={'y':{'ratio':4,'symmetric':False}}))
  w.start('mesh',2)
  for _ in range(300):
   if w.phase!='running':break
   time.sleep(.1)
  assert w.phase=='done',list(w.logs)[-10:]
  threshold=w.mesh_hist({'field':'volume'})['mean'];n=w.mesh_filter_count(dict(field='volume',operator='le',threshold=threshold))['matched_cells']
  assert 0<n<512
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader'])
   page=browser.new_page(viewport={'width':1366,'height':768});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=mesh')
   expect(page.locator('#meshFilterOpen')).to_be_visible()
   page.click('#meshFilterOpen');page.select_option('#filterField','volume')
   page.fill('#filterThreshold','');expect(page.locator('#filterApply')).to_be_disabled();expect(page.locator('#filterHint')).to_contain_text('valid')
   page.fill('#filterThreshold',str(threshold));page.click('#filterApply')
   expect(page.locator('#viewbadge')).to_contain_text(f'ISOLASI {n}/512',timeout=15000)
   expect(page.locator('#meshFilterStatus')).to_contain_text(f'{n} / 512')
   page.locator('#meshFilterStatus').scroll_into_view_if_needed();page.screenshot(path='build/Arus19-quality-isolation.png')
   page.select_option('#meshDisplay','slice');expect(page.locator('#viewbadge')).to_contain_text('Z')
   page.click('#meshFilterOpen');page.fill('#filterThreshold','0');page.click('#filterApply')
   expect(page.locator('#viewbadge')).to_contain_text('Tidak ada sel cocok');expect(page.locator('#meshFilterStatus')).to_contain_text('Tidak ada sel')
   page.click('#meshFilterReset');expect(page.locator('#meshFilterStatus')).to_contain_text('tidak aktif');expect(page.locator('#meshFilterReset')).to_be_disabled()
   assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual browser: isolation, counts, empty feedback, slice and reset')
