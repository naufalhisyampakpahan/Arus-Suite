from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os,re
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
root=Path.cwd()
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 assert not srv.app.cad_status,"Run test without optional gmsh in PYTHONPATH"
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.getenv('CHROME_TEST_EXE',str((root.parent/'arus-studio/.tools/chrome-test/chrome-headless-shell-linux64/chrome-headless-shell').resolve())),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
  page.goto(f'http://127.0.0.1:{srv.server_port}/');page.wait_for_selector('#openElbow')
  page.screenshot(path='build/v03-Guided-Start.png');page.click('#openElbow');expect(page.locator('#pageTitle')).to_contain_text('Bentuk geometri',timeout=15000)
  expect(page.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000);page.select_option('#cadSolid','wall');expect(page.locator('#viewbadge')).to_contain_text('Dinding padat',timeout=10000)
  page.screenshot(path='build/v03-Guided-CAD.png')
  page.click('#nextBtn');expect(page.locator('#pageTitle')).to_contain_text('Siapkan jaring');page.click('#previewExisting');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=45000);expect(page.locator('#viewbadge')).to_contain_text('Mesh',timeout=15000)
  page.screenshot(path='build/v03-Guided-Mesh.png');page.click('#nextBtn');expect(page.locator('#pageTitle')).to_contain_text('Atur fisika')
  page.click('#nextBtn');expect(page.locator('#pageTitle')).to_contain_text('Jalankan hitung');page.click('#startSolve');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(page.locator('#pageTitle')).to_contain_text('Hasil aliran',timeout=15000);expect(page.locator('#viewbadge')).to_contain_text('speed',timeout=15000)
  page.check('#streams');page.wait_for_timeout(1000);page.screenshot(path='build/v03-Guided-Result.png')
  page.click('#nextBtn');expect(page.locator('#pageTitle')).to_contain_text('Baca hasil')
  with page.expect_download() as d:page.click('#exportBundleReport')
  d.value.save_as('build/one-file-demo.zip')
  page.click('[data-stage=project]');page.locator('#caseImport').set_input_files(str(root/'build/one-file-demo.zip'))
  expect(page.locator('#pageTitle')).to_contain_text('Bentuk geometri',timeout=15000);expect(page.locator('#viewbadge')).to_contain_text('Volume fluida',timeout=15000)
  assert not errors,errors;print('PASS: no CAD deps — one-click demo, immediate CAD, existing mesh, solve, ZIP export/import',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()

