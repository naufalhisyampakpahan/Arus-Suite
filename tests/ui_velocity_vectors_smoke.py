"""Actual browser original native vector arrows in slice/volume/transient and CSV."""
import os,tempfile,threading,time,csv,math
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
def wait(w):
 for _ in range(800):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done'
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('flow',2);wait(w)
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=post');expect(page.locator('#vectorToggle')).to_be_enabled();page.check('#vectorToggle');page.select_option('#sliceAxis','x');page.select_option('#vectorDensity','64');expect(page.locator('#viewroot')).to_have_attribute('data-vector-count','32',timeout=15000);expect(page.locator('#vectorStatus')).to_contain_text('32 / 32');page.screenshot(path='build/Arus-velocity-vectors-slice.png')
   page.select_option('#vectorScope','volume');expect(page.locator('#viewroot')).to_have_attribute('data-vector-count','64',timeout=15000);page.select_option('#vectorLength','direction');page.fill('#vectorScale','1.5');page.locator('#vectorScale').blur();page.screenshot(path='build/Arus-velocity-vectors-volume.png')
   with page.expect_download() as download:page.click('#vectorCSV')
   download.value.save_as('build/Arus-velocity-vectors.csv');rows=list(csv.DictReader(open('build/Arus-velocity-vectors.csv')));assert len(rows)==64
   for q in rows:assert math.isclose(float(q['speed_m_s']),math.hypot(float(q['u_m_s']),float(q['v_m_s']),float(q['w_m_s'])),rel_tol=1e-12)
   page.uncheck('#vectorToggle');expect(page.locator('#viewroot')).not_to_have_attribute('data-vector-count','64',timeout=15000);page.check('#vectorToggle');expect(page.locator('#viewroot')).to_have_attribute('data-vector-count','64',timeout=15000)
   page.click('#nativeDerivedCompute');expect(page.locator('#scalar')).to_have_value('vorticity_magnitude',timeout=30000);expect(page.locator('#vectorToggle')).to_be_disabled();expect(page.locator('#vectorStatus')).to_contain_text('medan asli');page.select_option('#scalar','speed');expect(page.locator('#vectorToggle')).to_be_enabled()
   w.change_project({'action':'new','name':'Transient vectors','template':'heated-transient'});w.start('flow',2);wait(w);page.reload();expect(page.locator('#vectorToggle')).to_be_enabled();page.check('#vectorToggle');expect(page.locator('#viewroot')).to_have_attribute('data-vector-count',__import__('re').compile(r'[1-9]\d*'),timeout=15000);page.click('#timePrev');expect(page.locator('#vectorStatus')).to_contain_text('sampel native');page.screenshot(path='build/Arus-velocity-vectors-transient.png');assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual original slice/volume/transient arrows, exact vector CSV and derived guard')
