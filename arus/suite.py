"""One local engine, independent module windows; lock by project workspace."""
from __future__ import annotations
import json,os,secrets,subprocess,time,urllib.request,webbrowser
from pathlib import Path
MODULES=("workbench","cad","mesh","flow","post","studio")
NAMES={"workbench":"Arus Workbench","cad":"Arus CAD","mesh":"Arus Mesh","flow":"Arus Flow","post":"Arus Post","studio":"Arus Studio"}
def module_url(port,module):
    if module not in MODULES:raise ValueError("Unknown Arus module")
    port=int(port)
    if not 1<=port<=65535:raise ValueError("Invalid port")
    return f"http://127.0.0.1:{port}/?module={module}"
def native_open(port,module,root):
    url=module_url(port,module)
    if os.name=="nt":
        candidates=[]
        for env in ("PROGRAMFILES(X86)","PROGRAMFILES","LOCALAPPDATA"):
            if os.getenv(env):
                candidates.extend([Path(os.environ[env])/"Microsoft/Edge/Application/msedge.exe",Path(os.environ[env])/"Google/Chrome/Application/chrome.exe"])
        browser=next((p for p in candidates if p.is_file()),None)
        if browser:
            subprocess.Popen([str(browser),"--app="+url,"--no-first-run","--disable-sync","--user-data-dir="+str(Path(root).resolve()/".browser-profile")]);return True
    return False
class SuiteLock:
    def __init__(self,root):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True)
        self.file=(self.root/".suite.lock").open("a+b");self.file.seek(0,2)
        if self.file.tell()==0:self.file.write(b"0");self.file.flush()
        self.file.seek(0);self.owned=False
        try:
            if os.name=="nt":
                import msvcrt;msvcrt.locking(self.file.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl;fcntl.flock(self.file,fcntl.LOCK_EX|fcntl.LOCK_NB)
            self.owned=True
        except OSError:pass
        self.info=self.root/".suite-instance.json"
    def publish(self,port,instance):
        if not self.owned:raise RuntimeError("Workspace is locked")
        temp=self.info.with_name(".suite-instance.tmp")
        temp.write_text(json.dumps({"port":port,"id":instance,"pid":os.getpid()}),encoding="utf-8");os.replace(temp,self.info)
    def existing(self,timeout=50):
        deadline=time.monotonic()+timeout
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        while time.monotonic()<deadline:
            try:
                d=json.loads(self.info.read_text(encoding="utf-8"))
                port=int(d["port"]);url=module_url(port,"workbench").split("?")[0]+"api/health"
                with opener.open(url,timeout=1) as r:health=json.load(r)
                if health.get("suite")=="arus" and health.get("id")==d["id"]:return port
            except (OSError,ValueError,KeyError):pass
            time.sleep(.3)
        raise RuntimeError("Arus project workspace is busy but its local engine is not ready. Do not start a second server.")
    def close(self):
        if self.owned:
            try:self.info.unlink(missing_ok=True)
            finally:
                self.file.seek(0)
                if os.name=="nt":
                    import msvcrt;msvcrt.locking(self.file.fileno(),msvcrt.LK_UNLCK,1)
                else:
                    import fcntl;fcntl.flock(self.file,fcntl.LOCK_UN)
        self.file.close()
