from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
root=Path.cwd()
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver());srv.app.edit({'action':'dimensions','lengths':[.2,.04,.04],'cells':[24,8,8]})
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.getenv('CHROME_TEST_EXE',str((root.parent/'arus-studio/.tools/chrome-test/chrome-headless-shell-linux64/chrome-headless-shell').resolve())),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900});errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  flow=ctx.new_page();flow.goto(f'http://127.0.0.1:{srv.server_port}/?module=flow')
  def save(id):
   flow.click(id);expect(flow.locator('#dialogContent')).to_contain_text('Revisi disimpan',timeout=20000);flow.click('#dialogClose')
  flow.click('#flowMaterial');expect(flow.locator('#fmMode')).to_be_visible(timeout=15000)
  flow.select_option('#fmMode','database');flow.select_option('#fmMaterial','air');flow.fill('#fmT','300');flow.fill('#fmP','101325');flow.click('#fmQuery')
  expect(flow.locator('#fmPreview')).to_contain_text('300 K',timeout=15000);expect(flow.locator('#fmPreview')).to_contain_text('Cp')
  flow.screenshot(path='build/Flow-Materials.png');save('#fmSave')
  assert srv.app.snapshot()['case']['fluid']['material']=='air';assert 'density' not in srv.app.snapshot()['case']['fluid']
  flow.click('#flowBoundary');expect(flow.locator('#fbName')).to_be_visible();flow.select_option('#fbName','xmin');flow.select_option('#fbType','mass-flow-inlet');flow.fill('#fbValue','0.0000094')
  flow.screenshot(path='build/Flow-Boundary-Type.png');save('#fbSave')
  flow.click('#flowEnergy');expect(flow.locator('#feEnabled')).to_be_visible();flow.check('#feEnabled');flow.fill('#feInitial','300');flow.uncheck('#feVariable');save('#feSave')
  for name,T in [('xmin',300),('ymax',330)]:
   flow.click('#flowThermal');expect(flow.locator('#ftName')).to_be_visible();flow.select_option('#ftName',name);flow.select_option('#ftMode','temperature');flow.fill('#ftValue',str(T))
   if name=='ymax':flow.screenshot(path='build/Flow-Thermal-Wall.png')
   save('#ftSave')
  flow.click('#flowNumerics');expect(flow.locator('#fnAlgorithm')).to_be_visible();flow.select_option('#fnAlgorithm','simplec');flow.select_option('#fnScheme','upwind');flow.select_option('#fnTurb','laminar');flow.fill('#fnTol','0.00001');flow.fill('#fnIter','1500');flow.fill('#fnMr','0.7');flow.fill('#fnPr','0.3');flow.screenshot(path='build/Flow-Numerics.png');save('#fnSave')
  flow.screenshot(path='build/Flow-Overview.png');flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('temperature',timeout=15000);post.select_option('#sliceAxis','z');post.screenshot(path='build/Flow-Temperature.png')
  lo,hi=srv.app.grid.GetCellData().GetArray('temperature').GetRange();assert 300<=lo<310 and 320<hi<330
  post.click('#nextBtn');expect(post.locator('#central')).to_contain_text('Neraca energi');post.screenshot(path='build/Flow-Heat-Balance.png')
  assert not errors,errors
  print('PASS: native database lookup, mass-flow boundary, energy + wall temperature, numerics, solver, temperature contour, first-law report',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
