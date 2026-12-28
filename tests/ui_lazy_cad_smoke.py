"""Actual first-use status and simulated missing native loader feedback in Chromium."""
import os,tempfile,threading,stat
from pathlib import Path
from unittest.mock import patch
from playwright.sync_api import sync_playwright,expect
from arus.core import find_solver
from arus.server import Workbench,Handler,ThreadingHTTPServer

def open_server(path):
 s=ThreadingHTTPServer(('127.0.0.1',0),Handler);s.app=Workbench(path,find_solver());threading.Thread(target=s.serve_forever,daemon=True).start();return s
with tempfile.TemporaryDirectory() as t,sync_playwright() as p:
 browser=p.chromium.launch(executable_path=os.environ['CHROME_TEST_EXE'],args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader']);ctx=browser.new_context(viewport={'width':1366,'height':768});errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
 s=open_server(Path(t)/'valid')
 try:
  page=ctx.new_page();page.goto(f'http://127.0.0.1:{s.server_port}/?module=cad');expect(page.locator('#cadReadiness')).to_contain_text('Paket CAD terdeteksi');page.select_option('#cadShape','box');page.click('#buildCAD');expect(page.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(page.locator('#cadReadiness')).to_contain_text('Kernel CAD berhasil');assert s.app.cad_readiness()['status']=='partial'
  with page.expect_popup() as pop:page.click('#goMesh')
  mesh=pop.value;expect(mesh.locator('#cadReadiness')).to_contain_text('Gmsh divalidasi');mesh.fill('#cadMeshSize','20');mesh.click('#meshCAD');expect(mesh.locator('#phaseTag')).to_have_text('SELESAI',timeout=60000);expect(mesh.locator('#cadReadiness')).to_have_count(0);assert s.app.cad_readiness()['status']=='verified'
 finally:s.shutdown();s.server_close()
 if os.name=='posix':
  wrapper=Path(t)/'simulated-broken-cad';wrapper.write_text('#!/usr/bin/env python3\nimport sys\nif len(sys.argv)>1 and sys.argv[1]=="-c": print(1)\nelse:\n print("ImportError: simulated DLL load failed",file=sys.stderr);sys.exit(1)\n');wrapper.chmod(wrapper.stat().st_mode|stat.S_IXUSR)
  with patch.dict(os.environ,{'ARUS_CAD_PYTHON':str(wrapper)}):
   broken=open_server(Path(t)/'broken')
   try:
    page=ctx.new_page();page.goto(f'http://127.0.0.1:{broken.server_port}/?module=cad');expect(page.locator('#cadReadiness')).to_contain_text('Paket CAD terdeteksi');page.select_option('#cadShape','box');page.click('#buildCAD');expect(page.locator('#phaseTag')).to_have_text('GAGAL',timeout=15000);expect(page.locator('#cadReadiness')).to_contain_text('Dependensi CAD gagal dimuat');expect(page.locator('#buildCAD')).to_be_disabled();page.screenshot(path='build/Arus-lazy-cad-loader-error.png')
   finally:broken.shutdown();broken.server_close()
 assert not errors,errors;browser.close()
print('PASS actual lazy CAD→Gmsh verification and simulated native dependency loader failure explanation')
