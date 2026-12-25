from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os,csv
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
root=Path.cwd()
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.getenv('CHROME_TEST_EXE',str((root.parent/'arus-studio/.tools/chrome-test/chrome-headless-shell-linux64/chrome-headless-shell').resolve())),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  mesh=ctx.new_page();mesh.goto(f'http://127.0.0.1:{srv.server_port}/?module=mesh')
  mesh.click('#meshResolution');expect(mesh.locator('#mType')).to_be_visible();mesh.fill('#mCount0','12');mesh.fill('#mCount1','4');mesh.fill('#mCount2','4')
  mesh.fill('#mRatioy','2');mesh.check('#mSymy');mesh.screenshot(path='build/Mesh-Resolution.png');mesh.click('#mSave');expect(mesh.locator('#dialogContent')).to_contain_text('Revisi disimpan');mesh.click('#dialogClose')
  mesh.click('#meshRun');expect(mesh.locator('#meshScalar')).to_be_visible(timeout=20000);mesh.select_option('#meshScalar','aspect_ratio');expect(mesh.locator('#viewbadge')).to_contain_text('aspect_ratio',timeout=15000)
  mesh.select_option('#meshDisplay','slice');expect(mesh.locator('#viewbadge')).to_contain_text('Z');mesh.screenshot(path='build/Mesh-Quality-Contour.png')
  mesh.click('#meshQuality');expect(mesh.locator('.quality-bars')).to_be_visible();mesh.select_option('#qualityField','aspect_ratio');expect(mesh.locator('.qbar')).to_have_count(12);mesh.screenshot(path='build/Mesh-Quality-Histogram.png')
  with mesh.expect_download() as dl:mesh.click('#qualityCSV')
  dl.value.save_as('build/Mesh-Quality-Histogram.csv')
  assert sum(int(r['cells']) for r in csv.DictReader(open('build/Mesh-Quality-Histogram.csv')))==192
  mesh.click('#dialogClose')
  # reset grading for same tested native uniform 192/1536/12288 case
  mesh.click('#meshResolution');mesh.fill('#mRatioy','1');mesh.uncheck('#mSymy');mesh.click('#mSave');expect(mesh.locator('#dialogContent')).to_contain_text('Revisi disimpan');mesh.click('#dialogClose')
  mesh.click('#meshStudy');expect(mesh.locator('#studyEstimate')).to_contain_text('12.288');mesh.click('#studyStart');expect(mesh.locator('#studyQuantity')).to_be_visible(timeout=60000)
  expect(mesh.locator('#studyMetrics')).to_contain_text('GCI fine (%)');assert srv.app.study_snapshot()['result']['valid_for_comparison']
  mesh.screenshot(path='build/Mesh-Study.png')
  with mesh.expect_download() as dl:mesh.click('#studyCSV')
  dl.value.save_as('build/Mesh-GCI.csv')
  row=next(r for r in csv.DictReader(open('build/Mesh-GCI.csv')) if r['quantity']=='boundaries.xmin.mean_pressure');assert abs(float(row['gci_fraction'])-.08553139)<1e-5
  assert not errors,errors
  print('PASS: native resolution config, contour, histogram CSV, three-grid GCI, study CSV',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
