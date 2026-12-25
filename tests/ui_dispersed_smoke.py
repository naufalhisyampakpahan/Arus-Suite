from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 srv.app.change_project({'action':'new','name':'Bubble column','template':'two-fluid-column'})
 threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/'
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROME_TEST_EXE'),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  flow=ctx.new_page();flow.goto(url+'?module=flow');flow.click('#flowDispersed');expect(flow.locator('#tfName')).to_have_value('air');flow.screenshot(path='build/Two-fluid-Setup.png')
  flow.click('#tfSave');expect(flow.locator('#dialogContent')).to_contain_text('Revisi disimpan',timeout=20000);flow.click('#dialogClose');flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('TRANSIENT SELESAI',timeout=60000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('volume_fraction',timeout=15000);expect(post.locator('#timeLabel')).to_contain_text('5/5')
  post.screenshot(path='build/Two-fluid-Alpha.png')
  post.select_option('#scalar','gas_velocity_y');expect(post.locator('#viewbadge')).to_contain_text('gas_velocity_y',timeout=15000);post.screenshot(path='build/Two-fluid-GasVelocity.png')
  post.click('#nextBtn');expect(post.locator('#central')).to_contain_text('DUA FLUIDA · DIAGNOSTIK NATIVE')
  with post.expect_download() as dl:post.click('#tfCSV')
  dl.value.save_as('build/Two-fluid-native.csv');assert 'gas_residual' in Path('build/Two-fluid-native.csv').read_text()
  post.screenshot(path='build/Two-fluid-Report.png')
  assert not errors,errors
  print('PASS: dispersed editor, native alpha/time fields, gas velocity and native two-fluid CSV',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
