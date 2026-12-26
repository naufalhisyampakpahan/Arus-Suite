from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os,csv
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
root=Path.cwd()
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver());srv.app.change_project({'action':'new','name':'Heated channel · transient','template':'heated-channel'})
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.getenv('CHROME_TEST_EXE',str((root.parent/'arus-studio/.tools/chrome-test/chrome-headless-shell-linux64/chrome-headless-shell').resolve())),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  flow=ctx.new_page();flow.goto(f'http://127.0.0.1:{srv.server_port}/?module=flow')
  flow.click('#flowTime');expect(flow.locator('#ftimeEnabled')).to_be_visible()
  flow.check('#ftimeEnabled');flow.select_option('#ftimeScheme','bdf1');flow.fill('#ftimeDt','0.05');flow.fill('#ftimeSteps','8');flow.fill('#ftimeFields','2')
  flow.screenshot(path='build/Post-Snapshot-Setup.png');flow.click('#ftimeSave');expect(flow.locator('#dialogContent')).to_contain_text('Revisi disimpan');flow.click('#dialogClose')
  flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('TRANSIENT SELESAI',timeout=60000)
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('langkah 8',timeout=15000);expect(post.locator('#timeLabel')).to_contain_text('4/4')
  expect(post.locator('#scalar')).to_have_value('temperature')
  post.screenshot(path='build/Post-Frame-04.png');legend=post.locator('#legendLabels').inner_text()
  post.click('#timePrev');expect(post.locator('#viewbadge')).to_contain_text('langkah 6')
  post.click('#timePrev');expect(post.locator('#viewbadge')).to_contain_text('langkah 4')
  post.click('#timePrev');expect(post.locator('#viewbadge')).to_contain_text('langkah 2')
  assert post.locator('#legendLabels').inner_text()==legend
  post.screenshot(path='build/Post-Frame-01.png')
  post.click('#probeView');post.select_option('#probeMode','line');post.fill('#probeA','0.1, 0.02, 0.02');post.fill('#probeB','0.1, 0.039, 0.02');post.fill('#probeCount','21');post.click('#probeApply');expect(post.locator('#probeResult')).to_contain_text('21/21')
  post.screenshot(path='build/Post-Probe-Graph.png')
  with post.expect_download() as dc:post.click('#probeCSV')
  dc.value.save_as('build/Post-Probe.csv')
  rows=list(csv.DictReader(open('build/Post-Probe.csv')));assert len(rows)==21 and float(rows[0]['time_s'])==.1
  post.click('#dialogClose');post.select_option('#timeSpeed','0.1')
  post.click('#timePlay');expect(post.locator('#viewbadge')).to_contain_text('langkah 8',timeout=20000)
  with post.expect_download(timeout=30000) as dl:post.click('#recordView')
  dl.value.save_as('build/Arus-Post-Playback.webm')
  assert Path('build/Arus-Post-Playback.webm').stat().st_size>10000
  assert not errors,errors
  print('PASS: real 4-frame UI browsing, fixed legend, point/line CSV chart, playback and WebM download',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
