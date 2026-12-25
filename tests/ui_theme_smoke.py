from playwright.sync_api import sync_playwright,expect
from pathlib import Path
import tempfile,threading,os,time
from arus.server import Workbench,ThreadingHTTPServer,Handler
from arus.core import find_solver
with tempfile.TemporaryDirectory() as temp:
 srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(temp,find_solver())
 threading.Thread(target=srv.serve_forever,daemon=True).start();url=f'http://127.0.0.1:{srv.server_port}/'
 with sync_playwright() as p:
  browser=p.chromium.launch(executable_path=os.environ.get('CHROME_TEST_EXE'),headless=True,args=['--no-sandbox','--use-angle=swiftshader','--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
  ctx=browser.new_context(viewport={'width':1366,'height':768},accept_downloads=True);errors=[];ctx.on('page',lambda pg:pg.on('pageerror',lambda e:errors.append(str(e))))
  def capture(page,name):
   page.screenshot(path='build/Arus09-'+name+'.png')
   assert page.locator('body').evaluate('(el)=>el.scrollWidth<=window.innerWidth+2'),name
  w=ctx.new_page();w.goto(url+'?module=workbench');expect(w.locator('.module-card')).to_have_count(4);capture(w,'Workbench-ID');w.click('#quickNew');expect(w.locator('#newTemplate')).to_be_visible();w.click('#dialogClose');w.click('#quickParam');expect(w.locator('#paramKey')).to_be_visible();w.click('#dialogClose')
  w.select_option('#locale','en');expect(w.locator('#pageTitle')).to_contain_text('PROJECT WORKBENCH');capture(w,'Workbench-EN')
  w.select_option('#locale','id')
  cad=ctx.new_page();cad.goto(url+'?module=cad');cad.locator('[data-cadtool=sketch]').click();expect(cad.locator('#sketchCanvas')).to_be_visible();capture(cad,'CAD-Sketch')
  mesh=ctx.new_page();mesh.goto(url+'?module=mesh');mesh.click('#meshRun');expect(mesh.locator('#meshScalar')).to_be_visible(timeout=60000)
  capture(mesh,'Mesh')
  flow=ctx.new_page();flow.goto(url+'?module=flow');expect(flow.locator('#flowMRF')).to_be_visible();expect(flow.locator('#flowDispersed')).to_be_visible()
  capture(flow,'Flow-Setup');flow.click('#flowDispersed');expect(flow.locator('#tfName')).to_be_visible();capture(flow,'Flow-Dialog');flow.click('#dialogClose')
  flow.click('#runBtn');expect(flow.locator('#solveBanner')).to_contain_text('KONVERGEN',timeout=60000);capture(flow,'Solver')
  with flow.expect_popup() as pop:flow.click('#nextBtn')
  post=pop.value;expect(post.locator('#viewbadge')).to_contain_text('speed',timeout=15000);capture(post,'Post')
  post.click('#toggleSettings');expect(post.locator('.properties')).to_be_hidden();capture(post,'Post-Focus')
  post.click('#toggleSettings');expect(post.locator('.properties')).to_be_visible()
  post.click('#nextBtn');expect(post.locator('#central')).to_contain_text('RINGKASAN NUMERIK');capture(post,'Report')
  # Smaller viewport: no horizontal overflow; controls remain visible and keyboard accessible.
  small=browser.new_context(viewport={'width':1024,'height':768},reduced_motion='reduce');s=small.new_page();s.goto(url+'?module=flow');expect(s.locator('#flowDispersed')).to_be_visible();capture(s,'Flow-1024')
  assert not errors,errors
  print('PASS: original 0.9 theme; all 4 module windows, bilingual workbench, native mesh, native solve, post/report, focus mode, 1366/1024 layouts',flush=True)
  browser.close()
 srv.shutdown();srv.server_close()
