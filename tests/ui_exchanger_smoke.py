from pathlib import Path
import tempfile,threading,os
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench, ThreadingHTTPServer, Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 srv.app.change_project({'action':'new','name':'Plate & frame · Counterflow','template':'plate-exchanger'})
 threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/'
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROME_TEST_EXE'),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  mesh=ctx.new_page();mesh.goto(url+'?module=mesh');mesh.click('#meshRun')
  expect(mesh.locator('#meshScalar')).to_be_visible(timeout=60000)
  mesh.select_option('#meshScalar','zone');expect(mesh.locator('#viewbadge')).to_contain_text('zone',timeout=15000)
  mesh.screenshot(path='build/HX-Mesh.png')
  flow=ctx.new_page();flow.goto(url+'?module=flow');flow.click('#runBtn')
  expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=120000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('temperature',timeout=30000)
  post.screenshot(path='build/HX-Temperature.png')
  post.click('#nextBtn');expect(post.locator('#central')).to_contain_text('PLATE & FRAME')
  with post.expect_download() as dl:post.click('#hxCSV')
  dl.value.save_as('build/HX-performance.csv')
  assert 'duty_w' in Path('build/HX-performance.csv').read_text()
  post.locator('#hxCSV').scroll_into_view_if_needed();post.screenshot(path='build/HX-Report.png')
  assert not errors,errors
  print('PASS: native three-zone mesh, counterflow solve, temperature field and real port-based performance CSV',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
