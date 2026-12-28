"""Select exact native Gmsh face through visual CAD raycast and remesh."""
import math,os,tempfile,threading,time
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,ThreadingHTTPServer,Handler

def wait(w):
 for _ in range(700):
  if w.phase!='running':break
  time.sleep(.05)
 assert w.phase=='done',list(w.logs)[-12:]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def norm(a):return math.sqrt(dot(a,a))
def unit(a):return [v/norm(a) for v in a]
def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
with tempfile.TemporaryDirectory() as t:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
 try:
  rows=[{'z_mm':z,'cx_mm':0,'cy_mm':0,'width_mm':80,'depth_mm':60} for z in [0,100]];w.cad_start('build',{'shape':'loft_stations','profile_type':'rectangle','plane':'XY','stations':rows});wait(w);m=w.cad_meta();cat=w.cad_mesh_face_catalogue();face=next(f['id'] for f in cat['faces'] if abs(f['center_mm'][0]-40)<1e-6);w.cad_start('mesh',{'mesh_size':12,'max_cells':100000,'fluid_confirmed':True,'assignments':m['draft_assignments']});wait(w)
  with sync_playwright() as p:
   browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);page=browser.new_page(viewport={'width':1440,'height':900});errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.goto(f'http://127.0.0.1:{srv.server_port}/?module=mesh');page.check('#cadFaceRefineEnabled');expect(page.locator('#cadMeshTop')).to_be_disabled();expect(page.locator('#cadMeshEstimate')).to_contain_text('Pilih 1–16 muka');page.click('#cadRefinePreview');expect(page.locator('#viewbadge')).to_contain_text('Volume fluida');page.wait_for_timeout(200)
   b=page.locator('#viewroot canvas').bounding_box();width,height=b['width'],b['height'];fov=math.radians(19);diag=math.sqrt(.08**2+.06**2+.1**2);dist=diag*.5/math.sin(min(fov,math.atan(math.tan(fov)*width/height)))*1.09;direction=unit([1.05,-1.35,.92]);right=unit(cross([0,0,1],direction));up=cross(direction,right);center=[0,0,.05];camera=[center[i]+direction[i]*dist for i in range(3)];v=[a-c for a,c in zip([.04,0,.05],camera)];depth=-dot(v,direction);px=b['x']+width/2+dot(v,right)*height/(2*depth*math.tan(fov));py=b['y']+height/2-dot(v,up)*height/(2*depth*math.tan(fov));page.mouse.click(px,py);expect(page.locator('#cadAddActiveFace')).to_be_enabled();page.click('#cadAddActiveFace');expect(page.locator(f'[data-mesh-face="{face}"]')).to_be_checked();expect(page.locator('#cadRefineFaceStatus')).to_contain_text('1 muka');page.fill('#cadFaceRatio','.1');expect(page.locator('#cadMeshTop')).to_be_disabled();page.fill('#cadFaceRatio','.45');expect(page.locator('#cadMeshTop')).to_be_enabled();page.screenshot(path='build/Arus-mesh-face-pick.png')
   page.click('#cadRefineMeshView');expect(page.locator('[data-mesh-face]:checked')).to_have_count(1);page.click('#cadMeshTop');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(page.locator('#cadFaceResult')).to_contain_text('Statistik segitiga',timeout=15000);m=w.cad_meta();assert m['mesh_controls']['local_faces']['face_ids']==[face];assert m['mesh_face_stats']['selected_triangles']>200;page.locator('#cadFaceResult').scroll_into_view_if_needed();page.screenshot(path='build/Arus-mesh-face-result.png');page.reload();expect(page.locator('#cadFaceRefineEnabled')).to_be_checked();expect(page.locator(f'[data-mesh-face="{face}"]')).to_be_checked();assert not errors,errors;browser.close()
 finally:srv.shutdown();srv.server_close()
print('PASS actual Gmsh face picked visually, local sizing controls, native triangle statistics and persistence')
