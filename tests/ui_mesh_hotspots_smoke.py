"""Actual Chromium exact mesh hotspot bounds on two separated graded-wall bands."""
import os,tempfile,threading,csv
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
from tests.test_mesh_hotspots import graded
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());graded(w);rev=w.revision();threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=mesh');expect(page.locator('#meshHotspotOpen')).to_be_enabled();page.click('#meshHotspotOpen');page.select_option('#hotField','volume');page.fill('#hotThreshold','-1');page.click('#hotRun');expect(page.locator('#hotResult')).to_contain_text('0 komponen');expect(page.locator('#hotDisplay')).to_be_disabled()
   page.fill('#hotThreshold','.0004');page.click('#hotRun');expect(page.locator('#hotResult')).to_contain_text('288/768');expect(page.locator('#hotResult')).to_contain_text('2 komponen');expect(page.locator('#hotResult tbody tr')).to_have_count(2);page.screenshot(path='build/Arus-hotspot-table.png')
   with page.expect_download() as get:page.click('#hotCSV')
   get.value.save_as('build/Arus-mesh-hotspots.csv');r=list(csv.DictReader(open('build/Arus-mesh-hotspots.csv')));assert len(r)==2 and all(int(x['cells'])==144 and len(x['mesh_sha256'])==64 for x in r)
   page.click('#hotDisplay');expect(page.locator('#viewroot')).to_have_attribute('data-hotspot-preview','on');expect(page.locator('#viewroot')).to_have_attribute('data-region-count','2');expect(page.locator('#meshFilterStatus')).to_contain_text('288 / 768');page.screenshot(path='build/Arus-hotspot-bands.png');page.click('#meshFilterReset');expect(page.locator('#viewroot')).not_to_have_attribute('data-hotspot-preview','on');assert w.revision()==rev;assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual native mesh connected hotspots, empty guard, CSV/source and 3D boxes/reset')
