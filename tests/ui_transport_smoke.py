from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os,csv
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/'
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROME_TEST_EXE'),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  flow=ctx.new_page();flow.goto(url+'?module=flow')
  def save(id):
   flow.click(id);expect(flow.locator('#dialogContent')).to_contain_text('Revisi disimpan',timeout=20000);flow.click('#dialogClose')
  flow.click('#flowTransport');expect(flow.locator('#trD')).to_be_visible();flow.check('#trBounded');save('#trSave')
  for name,value in [('xmin','1'),('ymin','0'),('ymax','0')]:
   flow.click('#flowTransport');expect(flow.locator('#trBoundaryName')).to_be_visible();flow.select_option('#trBoundaryName',name);flow.select_option('#trBCMode','value');flow.fill('#trBCValue',value);save('#trBCSave')
  flow.click('#flowTransport');flow.screenshot(path='build/Transport-Scalar-Setup.png');flow.click('#dialogClose')
  flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('tracer',timeout=15000);post.screenshot(path='build/Transport-Scalar-Contour.png')
  post.click('#nextBtn');expect(post.locator('#central')).to_contain_text('TRANSPORT SKALAR');expect(post.locator('#central')).to_contain_text('Nilai native keluar dari batas')
  with post.expect_download() as dl:post.click('#transportResultCSV')
  dl.value.save_as('build/Transport-Scalar.csv');assert 'tracer' in Path('build/Transport-Scalar.csv').read_text()
  # Use the same UI to edit a genuine nonreacting species mixing template.
  srv.app.change_project({'action':'new','name':'Two gas streams','template':'species-channel'});flow.reload()
  flow.click('#flowTransport');flow.click('[data-transport=species]');expect(flow.locator('#spFrac1_0')).to_be_visible();flow.screenshot(path='build/Transport-Species-Setup.png');save('#spSave')
  flow.click('#flowTransport');flow.click('[data-transport=numerics]');expect(flow.locator('#tnScheme')).to_have_value('upwind');save('#tnSave')
  flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000);post.reload();expect(post.locator('#viewbadge')).to_contain_text('Y_CO2',timeout=15000);post.screenshot(path='build/Transport-Species-Contour.png')
  post.click('#nextBtn');expect(post.locator('#central')).to_contain_text('species CO2');post.screenshot(path='build/Transport-Species-Report.png')
  # Buoyant cavity numerical input via UI, no synthetic animation.
  srv.app.change_project({'action':'new','name':'Heated cavity','template':'buoyant-cavity'});flow.reload()
  flow.click('#flowTransport');flow.click('[data-transport=buoyancy]');expect(flow.locator('#buMode')).to_have_value('boussinesq');flow.screenshot(path='build/Transport-Buoyancy-Setup.png');save('#buSave')
  flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000);post.reload();expect(post.locator('#viewbadge')).to_contain_text('temperature',timeout=15000);post.check('#streams');post.screenshot(path='build/Transport-Buoyancy-Contour.png')
  assert not errors,errors
  print('PASS: scalar editor/BC/CSV, species compositions/numerics/ledger, buoyancy native solve, actual contours',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
