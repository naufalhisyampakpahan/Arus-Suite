from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 srv.app.change_project({'action':'new','name':'Packed bed','template':'porous-channel'})
 threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/'
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROME_TEST_EXE'),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  mesh=ctx.new_page();mesh.goto(url+'?module=mesh');mesh.click('#meshRun');expect(mesh.locator('#meshScalar')).to_be_visible(timeout=30000)
  flow=ctx.new_page();flow.goto(url+'?module=flow');flow.click('#flowPorous');expect(flow.locator('#porZone0')).to_be_checked()
  flow.select_option('#porMode','ergun');flow.fill('#porDiameter','0.003');expect(flow.locator('#porK')).to_be_disabled();flow.screenshot(path='build/Porous-Setup.png')
  flow.click('#porSave');expect(flow.locator('#dialogContent')).to_contain_text('Revisi disimpan',timeout=20000);flow.click('#dialogClose')
  flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);post.select_option('#scalar','pressure');expect(post.locator('#viewbadge')).to_contain_text('pressure',timeout=15000);post.screenshot(path='build/Porous-Pressure.png')
  post.click('#nextBtn');expect(post.locator('#central')).to_contain_text('JATUH TEKANAN');expect(post.locator('#central')).to_contain_text('Δp inlet')
  with post.expect_download() as dl:post.click('#porCSV')
  dl.value.save_as('build/Porous-boundaries.csv');assert 'mean_pressure_Pa' in Path('build/Porous-boundaries.csv').read_text()
  post.screenshot(path='build/Porous-Report.png')
  assert not errors,errors
  print('PASS: native porous zone selection, Ergun coefficients, solver, pressure contour, pressure drop and native CSV',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
