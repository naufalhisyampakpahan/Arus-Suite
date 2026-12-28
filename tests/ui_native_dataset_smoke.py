"""Real Chromium dataset export, HDF5 download and source identity."""
import os,tempfile,threading,time,hashlib
import h5py
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  w.edit({'action':'mesh_config','dimension':3,'cells':[12,4,4],'type':'hex','refine':0,'budget':20000});w.start('flow',2)
  for _ in range(800):
   if w.phase!='running':break
   time.sleep(.05)
  assert w.phase=='done'
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1366,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=post');expect(page.locator('#nativeDatasetOpen')).to_be_enabled();page.click('#nativeDatasetOpen');expect(page.locator('#datasetDownload')).to_be_disabled();page.fill('#datasetFidelity','101');expect(page.locator('#datasetCreate')).to_be_disabled();page.fill('#datasetFidelity','0');expect(page.locator('#datasetCreate')).to_be_enabled()
   rev=w.revision();page.click('#datasetCreate');expect(page.locator('#datasetStatus')).to_contain_text('TERVERIFIKASI',timeout=30000);expect(page.locator('#datasetOutput')).to_contain_text('192');expect(page.locator('#datasetOutput')).to_contain_text('464');page.screenshot(path='build/Arus-native-dataset.png')
   with page.expect_download() as download:page.click('#datasetDownload')
   download.value.save_as('build/Arus-native-dataset.h5');report=w._dataset_export[1]
   assert hashlib.sha256(open('build/Arus-native-dataset.h5','rb').read()).hexdigest()==report['dataset_sha256']
   with h5py.File('build/Arus-native-dataset.h5') as f:assert int(f.attrs['cells'])==192;assert f['fields/velocity'].shape==(192,3);assert f['fields/pressure'].shape==(192,)
   assert w.revision()==rev and not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual native dataset GUI controls, verified HDF5 download and unchanged run')
