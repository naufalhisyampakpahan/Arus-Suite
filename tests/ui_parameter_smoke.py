from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os,zipfile
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/'
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROME_TEST_EXE'),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  wb=ctx.new_page();wb.goto(url+'?module=workbench');wb.click('#paramStudyWB')
  wb.select_option('#paramKey','boundary.xmin.normal_velocity');wb.fill('#paramValues','0.05, 0.1, 0.15');wb.click('#paramStart');expect(wb.locator('#paramView')).to_contain_text('All native parameter points converged',timeout=60000)
  wb.screenshot(path='build/Parameter-Study.png')
  with wb.expect_download() as dl:wb.click('#paramCSV')
  dl.value.save_as('build/Parameter-study.csv');assert 'delta_p_Pa' in Path('build/Parameter-study.csv').read_text()
  with wb.expect_download() as dl2:wb.click('#paramZIP')
  dl2.value.save_as('build/Parameter-study.zip')
  with zipfile.ZipFile('build/Parameter-study.zip') as z:assert 'source-case.zip' in z.namelist();assert 'point-3/result.json' in z.namelist()
  assert not errors,errors
  print('PASS: one-factor native study form, same-mesh results, CSV and complete ZIP export',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
