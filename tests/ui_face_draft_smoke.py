"""Actual pointer drawing, save, reload, restore, stale and native feature."""
import os,tempfile,threading,time,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
from arus.server import Workbench,ThreadingHTTPServer,Handler,TOKEN
from arus.core import find_solver
def wait(w):
 for _ in range(400):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-10:]
def draw_rect(page,a=(-10,-15),z=(10,15)):
 page.click('#skRectangle');cv=page.locator('#sketchCanvas').bounding_box()
 sc=max(.2,min(12,(cv['width']-110)/100,(cv['height']-100)/80))
 cx=cv['x']+cv['width']/2;cy=cv['y']+cv['height']/2
 page.mouse.click(cx+a[0]*sc,cy-a[1]*sc);page.mouse.click(cx+z[0]*sc,cy-z[1]*sc)
with tempfile.TemporaryDirectory() as td:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(td,find_solver());w=srv.app
 threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  w.cad_start('build',dict(shape='box',length=100,width=80,height=50));wait(w);original=w.cad_ref
  catalog=w.cad_workplanes();top=next(f for f in catalog['faces'] if f['normal'][2]>.99)
  with sync_playwright() as p:
   b=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=b.new_page(viewport={'width':1366,'height':768});errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
   base=f'http://127.0.0.1:{srv.server_port}';url=base+'/?module=cad';page.goto(url)
   page.click('[data-ribbon=workplane]');page.select_option('#facePlanePick',str(top['id']));page.click('#facePlaneStart')
   expect(page.locator('#skSave')).to_be_disabled();draw_rect(page)
   expect(page.locator('#skSave')).to_be_enabled(timeout=3000)
   page.select_option('#faceFeatureMode','cut');page.fill('#skHeight','25');page.locator('#skHeight').press('Tab')
   page.click('#skSave');expect(page.locator('#faceDraftStatus')).to_contain_text('TERSIMPAN')
   page.screenshot(path='build/Arus27-face-saved.png')
   # Close and reopen; actual persisted state, not local browser data.
   page.click('#skBack');expect(page.locator('[data-face-restore]')).to_have_count(1)
   page.close();page=b.new_page(viewport={'width':1366,'height':768});page.on('pageerror',lambda e:errors.append(str(e)));page.goto(url);page.click('[data-ribbon=workplane]')
   expect(page.locator('[data-face-restore]')).to_be_enabled();page.screenshot(path='build/Arus27-face-list.png')
   page.click('[data-face-restore]');expect(page.locator('#skWidth')).to_have_value('20');expect(page.locator('#skLength')).to_have_value('30');expect(page.locator('#skHeight')).to_have_value('25');expect(page.locator('#faceFeatureMode')).to_have_value('cut');expect(page.locator('#faceDraftStatus')).to_contain_text('TERSIMPAN')
   page.screenshot(path='build/Arus27-face-restored.png')
   page.click('#skExtrudeTop');expect(page.locator('#sketchCanvas')).to_have_count(0,timeout=60000);assert abs(w.cad_meta()['volume_m3']-.000385)<1e-10
   # The old saved draft is preserved and never rebound to a different STEP.
   page.click('[data-ribbon=workplane]');expect(page.locator('[data-face-restore]')).to_be_disabled();expect(page.locator('#faceDraftList')).to_contain_text('REVISI LAMA');page.screenshot(path='build/Arus27-face-stale.png')
   page.click('#faceDraftHistory');page.click('[data-revision="'+original.relative_to(w.project.folder).as_posix()+'"]');expect(page.locator('[data-face-restore]')).to_be_enabled();assert w.cad_ref==original
   page.click('[data-face-restore]');page.select_option('#faceFeatureMode','join');expect(page.locator('#faceDraftStatus')).to_contain_text('BELUM DISIMPAN');page.click('#skSave');expect(page.locator('#faceDraftStatus')).to_contain_text('TERSIMPAN')
   page.click('#skBack');page.once('dialog',lambda d:d.dismiss());page.click('[data-face-discard]');expect(page.locator('[data-face-restore]')).to_have_count(1)
   page.once('dialog',lambda d:d.accept());page.click('[data-face-discard]');expect(page.locator('[data-face-restore]')).to_have_count(0)
   # Partial polygon saved via top toolbar, recovered, and extended with a true H/V driving length.
   page.select_option('#facePlanePick',str(top['id']));page.click('#facePlaneStart')
   cv=page.locator('#sketchCanvas').bounding_box();sc=max(.2,min(12,(cv['width']-110)/100,(cv['height']-100)/80))
   cx=cv['x']+cv['width']/2;cy=cv['y']+cv['height']/2
   page.mouse.click(cx-10*sc,cy+15*sc);page.mouse.click(cx+10*sc,cy+15*sc)
   expect(page.locator('#skStatus')).to_contain_text('SKETSA TERBUKA');page.click('#skSaveTop');expect(page.locator('#faceDraftBadge')).to_have_text('DRAF TERSIMPAN')
   page.click('#skBack');page.click('[data-face-restore]');expect(page.locator('#skVertex option')).to_have_count(3)
   cv=page.locator('#sketchCanvas').bounding_box();sc=max(.2,min(12,(cv['width']-110)/100,(cv['height']-100)/80));cx=cv['x']+cv['width']/2;cy=cv['y']+cv['height']/2
   page.mouse.click(cx+10*sc,cy-15*sc);page.mouse.click(cx-10*sc,cy-15*sc);page.click('#skClose')
   page.click('#skConstraintOpen');page.select_option('#skConstraintEdge','0');page.click('#skHorizontal');page.fill('#skEdgeLength','20');page.click('#skSetLength')
   expect(page.locator('#skStatus')).to_contain_text('DOF 6');expect(page.locator('#faceDraftBadge')).to_have_text('BELUM DISIMPAN')
   page.once('dialog',lambda d:d.dismiss());page.click('#skBack');expect(page.locator('#sketchCanvas')).to_be_visible()
   page.click('#skSaveTop');expect(page.locator('#faceDraftBadge')).to_have_text('DRAF TERSIMPAN');page.click('#skBack');page.click('[data-face-restore]')
   expect(page.locator('#skStatus')).to_contain_text('DOF 6');page.click('#skConstraintOpen');expect(page.locator('#skConstraints')).to_contain_text('20 mm')
   page.screenshot(path='build/Arus27-face-constraint.png')
   page.click('#skExtrudeTop');expect(page.locator('#sketchCanvas')).to_have_count(0,timeout=60000)
   assert abs(w.cad_meta()['volume_m3']-.000412)<1e-10
   assert page.request.post(base+'/api/cad/face-drafts',data={'action':'list'}).status==403
   assert page.request.post(base+'/api/cad/face-drafts',data={'action':'list'},headers={'X-Arus-Token':TOKEN}).status==409
   assert not errors,errors;b.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual face draft pointer draw, durable save and restore, mode/height, native cut exact volume, stale recovery, explicit discard, token/revision')
