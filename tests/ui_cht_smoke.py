from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 srv.app.change_project({'action':'new','name':'Heated plate','template':'cht-channel'})
 threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/'
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROME_TEST_EXE'),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  mesh=ctx.new_page();mesh.goto(url+'?module=mesh');mesh.click('#meshRun')
  expect(mesh.locator('#meshScalar')).to_be_visible(timeout=30000)
  mesh.select_option('#meshScalar','zone');expect(mesh.locator('#viewbadge')).to_contain_text('zone',timeout=15000);mesh.screenshot(path='build/CHT-Zones.png')
  flow=ctx.new_page();flow.goto(url+'?module=flow')
  flow.click('#flowCHT');expect(flow.locator('#chtZ1')).to_be_checked()
  flow.screenshot(path='build/CHT-Setup.png')
  flow.fill('#chtR','0.001');flow.click('#chtSave');expect(flow.locator('#dialogContent')).to_contain_text('Revisi disimpan',timeout=20000);flow.click('#dialogClose')
  flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('temperature',timeout=15000)
  post.screenshot(path='build/CHT-Temperature.png')
  post.select_option('#scalar','zone');expect(post.locator('#viewbadge')).to_contain_text('zone',timeout=15000)
  post.select_option('#scalar','temperature');expect(post.locator('#viewbadge')).to_contain_text('temperature',timeout=15000)
  post.click('#nextBtn');expect(post.locator('#central')).to_contain_text('ALIRAN KALOR ANTARREGION')
  with post.expect_download() as dl:post.click('#chtCSV')
  dl.value.save_as('build/CHT-interfaces.csv');assert 'heat_flow_W' in Path('build/CHT-interfaces.csv').read_text()
  post.locator('#chtCSV').scroll_into_view_if_needed();post.screenshot(path='build/CHT-Report.png')
  assert not errors,errors
  print('PASS: native mesh zone display, thermal material editor, CHT solve, Post temperature and zone fields, native interface CSV',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
