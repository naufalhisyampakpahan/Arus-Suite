"""Actual turbulent wall samples/y+ native UI, user band and CSV."""
import tempfile,threading,os,csv,json,math
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
from tests.test_native_wall_audit import sst,wait
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());sst(w);rev=w.revision();threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=b.new_page(viewport={'width':1440,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=post');expect(page.locator('#nativeWallOpen')).to_be_enabled(timeout=15000);page.click('#nativeWallOpen');expect(page.locator('#wallAuditSeries')).to_be_visible(timeout=15000);page.select_option('#wallAuditSeries','wall_ymin');expect(page.locator('#wallAuditMetric')).to_have_value('y_plus');page.check('#wallAuditUseBand');page.click('#wallAuditRead');expect(page.locator('#wallAuditStatus')).to_contain_text('DATA NATIVE TERVERIFIKASI',timeout=30000);expect(page.locator('#wallAuditOutput')).to_contain_text('50.9388');expect(page.locator('#wallAuditOutput')).to_contain_text('0 / 0 / 192');expect(page.locator('#wallAuditPlot')).to_be_visible();page.locator('#wallAuditOutput').scroll_into_view_if_needed();page.screenshot(path='build/Arus-native-yplus-coarse.png')
   with page.expect_download() as dl:page.click('#wallAuditCSV')
   dl.value.save_as('build/Arus-native-yplus-coarse.csv');rows=list(csv.DictReader(open('build/Arus-native-yplus-coarse.csv')));assert len(rows)==192 and abs(sum(float(v['y_plus [-]']) for v in rows)/192-50.93884027279302)<1e-10
   page.select_option('#wallAuditMetric','shear_magnitude');expect(page.locator('#wallAuditUseBand')).not_to_be_visible();page.click('#wallAuditRead');expect(page.locator('#wallAuditOutput')).to_contain_text('Magnitudo tegangan geser');assert w.revision()==rev
   page.click('#dialogClose')
   d=[{'to':.008,'cells':4,'ratio':2},{'to':.032,'cells':8,'ratio':1},{'to':.04,'cells':4,'ratio':.5}]
   w.edit({'action':'mesh_segments','axis':'y','segments':d,'budget':20000});w.start('flow',2);wait(w);page.reload();page.click('#nativeWallOpen');expect(page.locator('#wallAuditSeries')).to_be_visible();page.select_option('#wallAuditSeries','wall_ymin');page.click('#wallAuditRead');expect(page.locator('#wallAuditOutput')).to_contain_text('15.4200',timeout=30000);page.locator('#wallAuditOutput').scroll_into_view_if_needed();page.screenshot(path='build/Arus-native-yplus-graded.png')
   with page.expect_download() as dl:page.click('#wallAuditJSON')
   dl.value.save_as('build/Arus-native-yplus-graded.json');r=json.load(open('build/Arus-native-yplus-graded.json'));assert r['stats']['mean']<16 and r['stats']['count']==192
   assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual native wall y+ sample projection, band counts, shear field, exports and graded case retry')
