"""Actual Chromium schema search, raw export, exact metadata and references."""
import os,tempfile,threading,json
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1366,'height':900},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=workbench');page.click('#nativeInspectorWB');page.click('[data-native-tab=schema]');rev=w.revision();raw=w.project.case.read_bytes();expect(page.locator('#nativeSchemaStatus')).to_contain_text('2758',timeout=10000);expect(page.locator('#nativeSchemaRows article')).to_have_count(25);page.click('#nativeSchemaNext');expect(page.locator('#nativeSchemaStatus')).to_contain_text('2 /');page.click('#nativeSchemaPrev')
   page.fill('#nativeSchemaSearch','max_iterations');page.click('#nativeSchemaGo');expect(page.locator('#nativeSchemaRows article').first).to_contain_text('Settings.max_iterations');page.click('#nativeSchemaRow0');expect(page.locator('#nativeSchemaDetailTitle')).to_have_text('Settings.max_iterations');expect(page.locator('#nativeSchemaDetail')).to_contain_text('2000');expect(page.locator('#nativeSchemaDetail')).to_contain_text('x-runtime');page.screenshot(path='build/Arus-native-schema-parameter.png')
   page.click('#nativeSchemaCloseDetail');page.fill('#nativeSchemaSearch','');page.select_option('#nativeSchemaScope','section');page.select_option('#nativeSchemaGroup','fluid');expect(page.locator('#nativeSchemaRows article').first).to_contain_text('fluid');page.click('#nativeSchemaRow0');expect(page.locator('#nativeSchemaRef')).to_contain_text('FluidSection');page.click('#nativeSchemaRef');expect(page.locator('#nativeSchemaDetailTitle')).to_have_text('FluidSection');page.click('#nativeSchemaBack');expect(page.locator('#nativeSchemaDetailTitle')).to_have_text('fluid')
   page.click('#nativeSchemaCloseDetail');page.select_option('#nativeSchemaScope','definition');page.select_option('#nativeSchemaGroup','FluidSection');page.fill('#nativeSchemaSearch','density');page.click('#nativeSchemaGo');expect(page.locator('#nativeSchemaRows')).to_contain_text('FluidSection.density');page.screenshot(path='build/Arus-native-schema-density.png')
   with page.expect_download() as download:page.click('#nativeSchemaRaw')
   download.value.save_as('build/Arus-FoehnCraft-native-schema.json');r=json.load(open('build/Arus-FoehnCraft-native-schema.json'));assert len(r['schema']['properties'])==50 and len(r['schema']['$defs'])==283
   assert w.revision()==rev and w.project.case.read_bytes()==raw;assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual schema browser; pagination, query, exact default/runtime, references and native raw export')
