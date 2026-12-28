"""Actual Chromium migration preview, explicit confirmation, stale guard and native format."""
import os,tempfile,threading,json
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1366,'height':768},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   url=f'http://127.0.0.1:{srv.server_port}/?module=workbench';page.goto(url)
   expect(page.locator('#nativeInspectorWB')).to_be_enabled();page.click('#nativeInspectorWB');page.click('[data-native-tab=upgrade]');page.click('#nativeUpgradeRun');expect(page.locator('#nativeUpgradeVerdict')).to_contain_text('0.6 → 0.7');expect(page.locator('#nativeUpgradeOutput')).to_contain_text('gauge');expect(page.locator('#nativeUpgradeApply')).to_be_disabled()
   old=w.project.case;original=old.read_bytes();rev=w.revision()
   page.screenshot(path='build/Arus-native-migration.png')
   with page.expect_download() as download:page.click('#nativeUpgradeJSON')
   download.value.save_as('build/Arus-native-migration.json');a=json.load(open('build/Arus-native-migration.json'));assert a['changed'] and a['format_check_passed'] and a['revision_token']==rev
   page.check('#nativeUpgradeConfirm');expect(page.locator('#nativeUpgradeApply')).to_be_enabled()
   w.edit({'action':'solve','iterations':50,'tolerance':1e-5});page.click('#nativeUpgradeApply');expect(page.locator('#nativeUpgradeStatus')).to_contain_text('kedaluwarsa',timeout=15000)
   assert old.read_bytes()==original
   page.click('#nativeClose');page.reload();page.click('#nativeInspectorWB');page.click('[data-native-tab=upgrade]');page.click('#nativeUpgradeRun');expect(page.locator('#nativeUpgradeVerdict')).to_contain_text('0.6 → 0.7')
   edited=w.project.case;original=edited.read_bytes();page.check('#nativeUpgradeConfirm');page.click('#nativeUpgradeApply');expect(page.locator('#nativeUpgradeStatus')).to_contain_text('SALINAN BARU AKTIF',timeout=30000);assert edited.read_bytes()==original;assert w.project.case.name.startswith('case-upgraded-')
   page.click('#nativeUpgradeRun');expect(page.locator('#nativeUpgradeVerdict')).to_contain_text('FORMAT SUDAH TERKINI');expect(page.locator('#nativeUpgradeApply')).to_have_count(0);assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual Chromium native format preview, explicit apply, stale and idempotence')
