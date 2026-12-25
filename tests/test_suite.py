import json,tempfile,unittest,threading,urllib.request,urllib.error,time,subprocess,sys,os
from pathlib import Path
from arus.server import Workbench,Handler,ThreadingHTTPServer,TOKEN
from arus.core import find_solver
from arus.suite import SuiteLock,module_url
def wait(w):
 for _ in range(400):
  if w.phase!='running':break
  time.sleep(.1)
 assert w.phase=='done',list(w.logs)[-8:]
class SuiteTests(unittest.TestCase):
 def test_dependencies_and_stale_writes(self):
  with tempfile.TemporaryDirectory() as t:
   srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);w=srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
   base=f'http://127.0.0.1:{srv.server_port}/'
   def req(route,data=None,rev=None):
    headers={'X-Arus-Token':TOKEN}
    if rev:headers['X-Arus-Revision']=rev
    if data is not None:headers['Content-Type']='application/json'
    r=urllib.request.Request(base+'api/'+route,data=json.dumps(data).encode() if data is not None else None,headers=headers)
    with urllib.request.urlopen(r,timeout=20) as r:return json.load(r)
   try:
    s=req('state');self.assertEqual(s['pipeline']['cad']['state'],'ready')
    self.assertEqual(s['pipeline']['mesh']['state'],'pending')
    rev=s['revision_token']
    req('run',{'kind':'mesh','threads':2},rev);wait(w)
    s=req('state');self.assertEqual(s['pipeline']['mesh']['state'],'ready')
    with self.assertRaises(urllib.error.HTTPError) as ctx:req('edit',{'action':'solve','iterations':300,'tolerance':1e-5},rev)
    self.assertEqual(ctx.exception.code,409)
    req('run',{'kind':'flow','threads':2},s['revision_token']);wait(w)
    s=req('state');self.assertEqual(s['pipeline']['post']['state'],'ready')
    req('edit',{'action':'physics','density':1.25,'viscosity':.001},s['revision_token'])
    s=req('state');self.assertEqual(s['pipeline']['mesh']['state'],'ready')
    self.assertEqual(s['pipeline']['post']['state'],'stale')
    req('edit',{'action':'dimensions','lengths':[2.1,.5,.5],'cells':[24,8,8]},s['revision_token'])
    s=req('state');self.assertEqual(s['pipeline']['mesh']['state'],'stale')
    self.assertEqual(s['pipeline']['post']['state'],'stale')
    original=s['project']['id'];req('project',{'action':'duplicate','name':'Study B'},s['revision_token'])
    copied=req('state');self.assertEqual(copied['project']['name'],'Study B');self.assertNotEqual(copied['project']['id'],original);self.assertFalse(copied['history'])
    req('project',{'action':'open','id':original},copied['revision_token']);self.assertEqual(req('state')['project']['id'],original)
    for m in ('workbench','cad','mesh','flow','post'):
     data=req('launch',{'module':m});self.assertEqual(data['url'],module_url(srv.server_port,m));self.assertFalse(data['native'])
   finally:srv.shutdown();srv.server_close()
 def test_single_instance_lock(self):
  with tempfile.TemporaryDirectory() as t:
   a=SuiteLock(t);b=SuiteLock(t)
   try:self.assertTrue(a.owned);self.assertFalse(b.owned)
   finally:b.close();a.close()
 def test_cli_reuses_existing_backend(self):
  with tempfile.TemporaryDirectory() as t:
   env=dict(os.environ);env['FOEHNCRAFT_EXE']=str(find_solver())
   p=subprocess.Popen([sys.executable,'-m','arus.server','--data',t,'--module','workbench','--no-browser'],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,env=env)
   try:
    info=Path(t)/'.suite-instance.json'
    for _ in range(150):
     if info.exists():break
     if p.poll() is not None:raise RuntimeError(p.communicate())
     time.sleep(.2)
    self.assertTrue(info.exists())
    d=json.loads(info.read_text());r=subprocess.run([sys.executable,'-m','arus.server','--data',t,'--module','cad','--no-browser'],capture_output=True,text=True,timeout=50,env=env)
    self.assertEqual(r.returncode,0,r.stderr);self.assertIn(module_url(d['port'],'cad'),r.stdout)
    self.assertIsNone(p.poll())
   finally:p.terminate();p.communicate(timeout=15)
if __name__=='__main__':unittest.main(verbosity=2)
