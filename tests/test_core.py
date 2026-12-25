import json, tempfile, unittest, time, threading, urllib.request, urllib.error
from pathlib import Path
from arus.core import *
from arus.viewer import *
from arus.server import Workbench,Handler,TOKEN,ThreadingHTTPServer

class CoreTests(unittest.TestCase):
 def test_generic_case_and_revision(self):
  with tempfile.TemporaryDirectory() as t:
   p=Project.create(Path(t)/'case','test')
   orig=p.case.read_bytes()
   c=Case(p.case);self.assertEqual(len(c.boundaries),6);c.set(('solver','tolerance'),1e-6);rev=c.save_copy()
   self.assertEqual(p.case.read_bytes(),orig);self.assertEqual(Case(rev).value('solver','tolerance'),1e-6)
   p.case=rev;p.persist();self.assertEqual(Project.open(p.folder/'project.arus.json').case,rev)
 def test_types(self):
  self.assertEqual(parse_typed('[1,0,0]',[0.,0.,0.]),[1,0,0])
  with self.assertRaises(ValueError):parse_typed('nan',1.0)
  with self.assertRaises(ValueError):block_case((1,2,-3),(10,10,10))
 def test_estimate(self):self.assertAlmostEqual(ram_estimate("host memory about 42.3 MB"),42.3)
 def test_real_solver_two_cases(self):
  sol=Solver(find_solver())
  for name in ('channel','cavity'):
   src=ROOT/'examples'/f'{name}.toml'
   with tempfile.TemporaryDirectory() as t:
    check=sol.execute('check',src);self.assertEqual(check.returncode,0,check.stderr);self.assertIsNotNone(ram_estimate(check.stdout+check.stderr))
    run=sol.execute('flow',src,Path(t),2);self.assertEqual(run.returncode,0,run.stderr)
    r=read_summary(t);self.assertTrue(r['solves'][-1]['converged'])
    g=load_data(Path(t)/'fields.vtkhdf');self.assertGreater(g.GetNumberOfCells(),0)
    v=geometry(g,'speed','slice','z',.5,'low',True)
    self.assertGreater(len(v['positions']),0);self.assertTrue(all(np.isfinite(v['positions'])))
    self.assertGreater(len(residuals(t)),0)
    print(name,'iterations',r['solves'][-1]['iterations'],'mass imbalance',r['solves'][-1]['mass_imbalance'])
 def test_done_published_after_manifest(self):
  import unittest.mock
  import arus.server as server
  with tempfile.TemporaryDirectory() as t:
   w=Workbench(t,find_solver());entered=threading.Event();release=threading.Event()
   real=server.atomic_write
   def slowed(path,content):
    if Path(path).name=="arus-run.json" and json.loads(content).get("status")=="done":
     entered.set();release.wait(timeout=10)
    return real(path,content)
   with unittest.mock.patch.object(server,"atomic_write",side_effect=slowed):
    w.start("flow",2)
    self.assertTrue(entered.wait(timeout=20))
    try:self.assertEqual(w.phase,"running")
    finally:release.set()
    for _ in range(200):
     if w.phase!="running":break
     time.sleep(.05)
    self.assertEqual(w.phase,"done");self.assertIn(b"Solution",w.report())
 def test_http_api_workflow(self):
  with tempfile.TemporaryDirectory() as t:
   srv=ThreadingHTTPServer(('127.0.0.1',0),Handler);srv.app=Workbench(t,find_solver());threading.Thread(target=srv.serve_forever,daemon=True).start()
   base=f'http://127.0.0.1:{srv.server_port}/'
   def req(path,d=None,token=True,extra=None):
    h={'X-Arus-Token':TOKEN} if token else {}
    if extra:h.update(extra)
    if d is not None:h['Content-Type']='application/json'
    r=urllib.request.Request(base+path,data=json.dumps(d).encode() if d is not None else None,headers=h)
    with urllib.request.urlopen(r,timeout=30) as r:return json.load(r)
   try:
    with self.assertRaises(urllib.error.HTTPError) as bad:req('api/state',token=False)
    self.assertEqual(bad.exception.code,403)
    with self.assertRaises(urllib.error.HTTPError):req('api/state',extra={'Origin':'https://example.com'})
    self.assertEqual(req('api/state')['project']['name'],'3D rectangular channel')
    req('api/settings',{'language':'en','quality':'medium'});self.assertEqual(req('api/state')['project']['language'],'en')
    req('api/edit',{'action':'physics','density':1.2,'viscosity':.001,'boundary':'xmin','values':{'normal_velocity':'0.1'}})
    for kind in ('check','mesh','flow'):
     req('api/run',{'kind':kind,'threads':2})
     limit=time.monotonic()+30
     while time.monotonic()<limit:
      s=req('api/state')
      if s['phase']!='running':break
      time.sleep(.1)
     self.assertEqual(s['phase'],'done',s['logs'][-10:])
    self.assertTrue(s['summary']['solves'][0]['converged'])
    history=[h for h in req('api/state')['history'] if h['kind']=='flow' and h['status']=='done'];self.assertTrue(history)
    req('api/project',{'action':'new','name':'Independent case','template':'cavity'})
    req('api/project',{'action':'open','id':'channel-demo'})
    self.assertTrue(req('api/state')['summary']['solves'][0]['converged'])
    req('api/history',{'id':history[0]['id']})
    v=req('api/view',{'field':'speed','mode':'surface','axis':'z','position':.5,'quality':'low','streams':True})
    self.assertTrue(v['positions']);self.assertTrue(v['streamlines'])
    with urllib.request.urlopen(urllib.request.Request(base+'api/report',headers={'X-Arus-Token':TOKEN})) as r:self.assertIn(b'Limitations',r.read())
   finally:srv.shutdown();srv.server_close()

if __name__=='__main__':unittest.main(verbosity=2)

