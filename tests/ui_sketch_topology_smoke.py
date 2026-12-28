"""Real Chromium profile topology, preview/apply/undo, constraints and actual native solid."""
import os,tempfile,threading,math
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
from tests.test_sketch_topology import D
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());w.save_sketch(D);before=w.sketch_draft();threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   page.goto(f'http://127.0.0.1:{srv.server_port}/?module=cad');page.click('[data-ribbon="sketch"]');expect(page.locator('#sketchCanvas')).to_be_visible();page.click('#skTopoOpen');expect(page.locator('#skTopoPanel')).to_have_attribute('open','')
   page.fill('#skTopoFraction','40');page.select_option('#skTopoIndex','0');page.click('#skTopoPreview');expect(page.locator('#skTopoStatus')).to_contain_text('4 → 5');expect(page.locator('#skExtrudeTop')).to_be_disabled();expect(page.locator('#skStatus')).to_contain_text('PRATINJAU TOPOLOGI');assert w.sketch_draft()==before;page.screenshot(path='build/Arus-topology-split-preview.png')
   page.click('#skTopoApply');expect(page.locator('#skTopoStatus')).to_contain_text('diterapkan');expect(page.locator('[data-sk-constraint-remove]')).to_have_count(5);page.click('#skUndo');expect(page.locator('[data-sk-constraint-remove]')).to_have_count(3);page.click('#skRedo');expect(page.locator('[data-sk-constraint-remove]')).to_have_count(5)
   page.click('#skSave');expect(page.locator('#dialogContent')).to_contain_text('Draf sketsa disimpan');assert w.sketch_draft()['points'][1]==[40,0];page.click('#dialogClose')
   page.click('#skTopoOpen');page.select_option('#skTopoOperation','remove');page.select_option('#skTopoIndex','4');expect(page.locator('#skTopoPreview')).to_be_disabled();expect(page.locator('#skTopoStatus')).to_contain_text('titik tetap')
   page.select_option('#skTopoIndex','1');page.click('#skTopoPreview');expect(page.locator('#skTopoStatus')).to_contain_text('5 → 4');page.click('#skTopoApply');expect(page.locator('[data-sk-constraint-remove]')).to_have_count(3)
   page.select_option('#skTopoOperation','split');page.select_option('#skTopoIndex','1');page.fill('#skTopoFraction','50');page.click('#skTopoPreview');expect(page.locator('#skTopoStatus')).to_contain_text('4 → 5')
   page.fill('#skHeight','25');page.locator('#skHeight').blur();expect(page.locator('#skTopoApply')).to_be_disabled();page.fill('#skHeight','20');page.locator('#skHeight').blur();page.click('#skTopoPreview');expect(page.locator('#skTopoStatus')).to_contain_text('4 → 5');page.click('#skTopoApply')
   page.locator('details').filter(has=page.locator('#skVertex')).locator('summary').click();page.select_option('#skVertex','2');page.fill('#skX','90');page.fill('#skY','40');page.click('#skApplyPoint');page.screenshot(path='build/Arus-topology-notch.png')
   page.click('#skExtrudeTop');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);assert abs(w.cad_meta()['volume_m3']-.000152)<1e-11;assert not errors,errors;page.screenshot(path='build/Arus-topology-native.png');browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS topology mouse-accessible editor, split/rejoin, fixed guard, stale preview, undo/redo and native extruded notch')
