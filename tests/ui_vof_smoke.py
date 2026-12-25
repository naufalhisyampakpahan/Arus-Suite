from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 srv.app.change_project({'action':'new','name':'Dam breakdown','template':'vof-dam-break'})
 threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/'
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROME_TEST_EXE'),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[]
  ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  flow=ctx.new_page();flow.goto(url+'?module=flow')
  flow.click('#flowVOF');expect(flow.locator('#vofName0')).to_have_value('water')
  flow.click('#vofAdd');expect(flow.locator('#vofShape1')).to_be_visible();flow.select_option('#vofShape1','sphere');expect(flow.locator('#vofRad1')).to_be_visible();flow.click('#vofDel1')
  flow.screenshot(path='build/VOF-Setup.png')
  flow.click('#vofSave');expect(flow.locator('#dialogContent')).to_contain_text('Revisi disimpan',timeout=20000);flow.click('#dialogClose')
  flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('TRANSIENT SELESAI',timeout=60000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('volume_fraction',timeout=15000);expect(post.locator('#timeLabel')).to_contain_text('6/6')
  post.screenshot(path='build/VOF-Final.png')
  post.locator('#timeFrame').evaluate("(el)=>{el.value=0;el.dispatchEvent(new Event('change'))}");expect(post.locator('#timeLabel')).to_contain_text('1/6');post.wait_for_timeout(400)
  post.screenshot(path='build/VOF-First.png')
  post.click('#nextBtn');expect(post.locator('#central')).to_contain_text('DIAGNOSTIK NATIVE')
  with post.expect_download() as dl:post.click('#vofCSV')
  dl.value.save_as('build/VOF-native.csv');assert 'alpha_min' in Path('build/VOF-native.csv').read_text()
  post.screenshot(path='build/VOF-Report.png')
  assert not errors,errors
  print('PASS: Native VOF editor, region CRUD, timeline, fixed phase contour, native CSV download and report',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
