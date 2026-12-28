"""Full actual Chromium novice workflow from ordinary CAD primitive to native named-flow Post."""
import os,tempfile,threading,csv,math
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':int(os.environ.get('ARUS_E2E_WIDTH','1366')),'height':int(os.environ.get('ARUS_E2E_HEIGHT','768'))},accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));url=f'http://127.0.0.1:{srv.server_port}'
   page.goto(url+'/?module=cad');page.select_option('#cadShape','box')
   for k,v in [('length',100),('width',80),('height',50),('wall',5)]:page.locator(f'[data-cad="{k}"]').fill(str(v))
   page.click('#buildCAD');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(page.locator('#prepareFaceMapping')).to_be_enabled();base=w.cad_ref;page.click('#prepareFaceMapping');expect(page.locator('#confirmFluid')).to_be_visible(timeout=60000);assert w.cad_ref!=base;assert w.cad_meta()['boundary_mapping_proof']['face_count']==6;expect(page.locator('#goMesh')).to_be_disabled();expect(page.locator('#faceStatus')).to_contain_text('Centang konfirmasi volume fluida');expect(page.locator('#faceStatus')).not_to_contain_text('Pilih minimal satu inlet');page.screenshot(path='build/Arus-mapping-primitive.png')
   assign={}
   for f in w.cad_meta()['faces']:
    x,y,z=f['center_mm'];g='inlet_feed' if abs(x)<1e-6 else 'outlet_product' if abs(x-100)<1e-6 else 'inlet_recycle' if abs(y)<1e-6 else 'wall_hot' if abs(z-50)<1e-6 else 'wall';assign[str(f['id'])]=g
   page.locator('#faceCustomPanel summary').click()
   for g in sorted(set(assign.values())-{'wall'}):
    role,slug=g.split('_',1);page.select_option('#faceCustomRole',role);page.fill('#faceCustomSlug',slug);page.click('#faceCustomAdd')
   for i,g in assign.items():page.select_option('#faceGroup'+i,g)
   page.check('#confirmFluid');expect(page.locator('#goMesh')).to_be_enabled();expect(page.locator('#faceStatus')).to_contain_text('SIAP LANJUT');page.click('#goMesh');page.goto(url+'/?module=mesh');expect(page.locator('#meshImported')).to_be_enabled()
   page.fill('#cadMeshSize','10');page.select_option('#cadLocalGroup','inlet_feed');page.fill('#cadLocalRatio','.7');page.fill('#cadLocalDistance','10');page.click('#meshImported');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);assert set(w.cad_meta()['boundaries'])==set(assign.values());page.screenshot(path='build/Arus-mapping-native-mesh.png')
   page.goto(url+'/?module=flow');expect(page.locator('#setupMesh')).to_be_visible();names=[x[0] for x in w.quality_report['quality']['boundaries']]
   expect(page.locator('#setupMesh')).to_be_disabled();expect(page.locator('#setupStatus')).to_contain_text('Pilih jenis untuk 5 batas')
   i=names.index('wall_hot');page.select_option('#bcType'+str(i),'symmetry');page.click('#suggestTypes');expect(page.locator('#bcType'+str(i))).to_have_value('symmetry');expect(page.locator('#suggestTypes')).to_be_disabled();expect(page.locator('#bcType'+str(names.index('inlet_feed')))).to_have_value('velocity-inlet');page.select_option('#bcType'+str(i),'wall')
   i=names.index('inlet_feed');page.fill('#bcVal'+str(i),'');expect(page.locator('#setupMesh')).to_be_disabled();expect(page.locator('#setupStatus')).to_contain_text('inlet_feed');page.screenshot(path='build/Arus-guided-physics-missing.png')
   for i,g in enumerate(names):
    kind='velocity-inlet' if g.startswith('inlet_') else 'static-pressure-outlet' if g.startswith('outlet_') else 'wall';page.select_option('#bcType'+str(i),kind)
    if kind=='velocity-inlet':page.fill('#bcVal'+str(i),'.05' if g=='inlet_feed' else '.025')
    elif kind=='static-pressure-outlet':page.fill('#bcVal'+str(i),'0')
   page.fill('#density','0');expect(page.locator('#setupMesh')).to_be_disabled();expect(page.locator('#setupStatus')).to_contain_text('harus positif');page.fill('#density','1.2');page.fill('#viscosity','0.000018');expect(page.locator('#setupMesh')).to_be_enabled();page.screenshot(path='build/Arus-guided-physics-ready.png');page.click('#setupMesh');expect(page.locator('#savePhysics')).to_be_visible(timeout=15000);expect(page.locator('#setupSaved')).to_be_visible();expect(page.locator('#dialog')).not_to_be_visible();page.screenshot(path='build/Arus-mapping-physics.png')
   page.click('#goSolveGuided');expect(page.locator('#startSolve')).to_be_enabled();page.click('#startSolve');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);assert w.result['solves'][-1]['converged']
   page.goto(url+'/?module=post');expect(page.locator('#viewroot canvas')).to_be_visible();expect(page.locator('#nativeDatumOpen')).to_be_enabled();page.click('#solverAudit');expect(page.locator('#auditBoundaryCSV')).to_be_visible();page.screenshot(path='build/Arus-mapping-post-audit.png')
   with page.expect_download() as get:page.click('#auditBoundaryCSV')
   get.value.save_as('build/Arus-mapping-native-boundary-mass.csv');rows={x['boundary']:float(x['mass_flow_kg_s']) for x in csv.DictReader(open('build/Arus-mapping-native-boundary-mass.csv'))};assert abs(rows['inlet_feed']+.00024)<1e-8 and abs(rows['inlet_recycle']+.00015)<1e-8 and abs(rows['outlet_product']-.00039)<1e-8
   assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS complete actual CAD primitive → advanced face mapping → named mesh → physics → converged flow → Post boundary CSV')
