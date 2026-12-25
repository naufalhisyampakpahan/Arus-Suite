import json,tempfile,unittest,threading,urllib.request,urllib.error
from arus.server import Workbench,ThreadingHTTPServer,Handler,TOKEN
class DesktopShutdown(unittest.TestCase):
 def test_auth_and_idle_guard(self):
  with tempfile.TemporaryDirectory() as tmp:
   srv=ThreadingHTTPServer(("127.0.0.1",0),Handler);srv.app=Workbench(tmp,None)
   work=threading.Thread(target=srv.serve_forever,daemon=True);work.start()
   url=f"http://127.0.0.1:{srv.server_port}/api/shutdown"
   def request(token=None):
    h={"Content-Type":"application/json"}
    if token:h["X-Arus-Token"]=token
    return urllib.request.urlopen(urllib.request.Request(url,data=b"{}",headers=h),timeout=5)
   try:
    with self.assertRaises(urllib.error.HTTPError) as result:request()
    self.assertEqual(result.exception.code,403)
    srv.app.phase="running"
    with self.assertRaises(urllib.error.HTTPError) as result:request(TOKEN)
    self.assertEqual(result.exception.code,400)
    self.assertFalse(getattr(srv,"closing",False))
    srv.app.phase="idle"
    with request(TOKEN) as r:self.assertTrue(json.load(r)["ok"])
    work.join(3);self.assertFalse(work.is_alive())
   finally:
    srv.shutdown();srv.server_close()
if __name__=="__main__":unittest.main(verbosity=2)
