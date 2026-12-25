"""Native Windows launcher support: private data directory, logs, optional CAD, graceful stop."""
from __future__ import annotations
import argparse,ctypes,hashlib,json,os,re,subprocess,sys,tempfile,time,traceback,urllib.request,urllib.error,zipfile
from pathlib import Path
from .core import ROOT
from .suite import MODULES,SuiteLock

def ui(message,error=False,quiet=False):
    if quiet:print(message,flush=True)
    elif os.name=="nt":ctypes.windll.user32.MessageBoxW(None,message,"Arus Suite",0x10 if error else 0x40)
    else:print(message,flush=True)
def app_data():
    if os.name=="nt":return Path(os.environ.get("LOCALAPPDATA",Path.home()))/"Arus Suite Data"
    return Path.home()/".local/share/Arus Suite"
def get_engine(data):
    info=Path(data)/".suite-instance.json"
    if not info.exists():return None
    instance=json.loads(info.read_text(encoding="utf-8"));port=int(instance["port"])
    if not 1<=port<=65535:raise ValueError("Invalid Arus port")
    base=f"http://127.0.0.1:{port}"
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def http(path,token=None,body=None):
        headers={"X-Arus-Token":token,"Content-Type":"application/json"} if token else {}
        with opener.open(urllib.request.Request(base+path,headers=headers,data=json.dumps(body).encode() if body is not None else None),timeout=10) as r:return r.read()
    try:health=json.loads(http("/api/health"))
    except OSError:return None
    if health.get("suite")!="arus" or health.get("id")!=instance.get("id"):raise ValueError("Local engine identity mismatch; no action taken.")
    return http
def stop(data,quiet):
    http=get_engine(data)
    if http is None:ui("Arus engine is not running.",quiet=quiet);return
    match=re.search(r'<meta\s+name="arus-token"\s+content="([^"]+)"',http("/").decode())
    if not match:raise ValueError("Arus engine token unavailable.")
    try:http("/api/shutdown",match.group(1),{})
    except urllib.error.HTTPError as e:
        detail=json.loads(e.read()).get("error","Unable to stop")
        raise RuntimeError(detail) from None
    deadline=time.monotonic()+20
    while Path(data,".suite-instance.json").exists() and time.monotonic()<deadline:time.sleep(.15)
    if Path(data,".suite-instance.json").exists():raise RuntimeError("Engine has not stopped; close the app and retry.")
    ui("Arus engine stopped. All saved projects are preserved.",quiet=quiet)
def cad_addon(data,quiet):
    import shutil
    runtime=Path(sys.executable).resolve().parent
    if runtime!=(ROOT/"runtime").resolve():raise ValueError("CAD add-on only supports installed Windows runtime.")
    lock=SuiteLock(data)
    if not lock.owned:
        lock.close();raise RuntimeError("Stop Arus engine before installing the CAD add-on.")
    try:
        from .cad import cad_available
        if cad_available():ui("CAD add-on is already installed.",quiet=quiet);return
        lib=runtime/"Lib";target=lib/"cad-packages"
        if shutil.disk_usage(runtime).free<2*1024**3:raise RuntimeError("At least 2 GB of free disk is needed for the optional CAD add-on.")
        with tempfile.TemporaryDirectory(prefix="cad-install-",dir=lib) as stage, tempfile.TemporaryDirectory(prefix="gmsh-wheel-",dir=lib) as wheelhouse:
            stage=Path(stage);wheelhouse=Path(wheelhouse)
            flags={"check":True,"stdout":sys.stdout,"stderr":sys.stderr,"creationflags":getattr(subprocess,"CREATE_NO_WINDOW",0)}
            # Official Windows wheel contains the DLL in .data/data/lib, which
            # pip --target may omit when its temporary Windows lib paths collide.
            # Fetch the pinned wheel, verify its exact digest, and extract that
            # single native DLL and all upstream license notices without modification.
            subprocess.run([sys.executable,"-m","pip","--isolated","download","--index-url","https://pypi.org/simple","--platform","win_amd64","--only-binary=:all:","--no-deps","--dest",str(wheelhouse),"gmsh==5.0.0"],**flags)
            wheel=wheelhouse/"gmsh-5.0.0-py2.py3-none-win_amd64.whl"
            with wheel.open("rb") as stream:
                digest=hashlib.file_digest(stream,"sha256").hexdigest()
            if digest!="f1883d840c1bccfd23b15076d039f20d1ddc04789ff142e12120f6e29d1b0ff8":raise RuntimeError("Official Gmsh wheel SHA256 mismatch")
            subprocess.run([sys.executable,"-m","pip","--isolated","install","--index-url","https://pypi.org/simple","--only-binary=:all:","--target",str(stage),"-c",str(ROOT/"requirements-lock.txt"),"-r",str(ROOT/"requirements-cad-lock.txt"),str(wheel)],**flags)
            with zipfile.ZipFile(wheel) as z:
                member="gmsh-5.0.0.data/data/lib/gmsh-5.0.dll"
                with z.open(member) as source, (stage/"gmsh-5.0.dll").open("wb") as dest:shutil.copyfileobj(source,dest)
                prefix="gmsh-5.0.0.data/data/share/doc/gmsh/"
                for name in z.namelist():
                    if name.startswith(prefix) and not name.endswith("/") and "license" in name.lower():
                        relative=Path(name[len(prefix):])
                        dest=(stage/"gmsh-notices"/relative).resolve()
                        if not dest.is_relative_to(stage.resolve()):raise ValueError("Unsafe notice path")
                        dest.parent.mkdir(parents=True,exist_ok=True)
                        dest.write_bytes(z.read(name))
            print("Gmsh official native DLL extracted and verified:",digest,flush=True)
            # Validation under the new overlay; do not publish an incomplete wheel install.
            subprocess.run([sys.executable,"-c","import sys;sys.path.append(sys.argv[1]);import cadquery,gmsh;gmsh.initialize();gmsh.finalize();print('CAD add-on validation OK')",str(stage)],check=True,stdout=sys.stdout,stderr=sys.stderr,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if target.exists():
                if any(target.iterdir()):target.rename(lib/("cad-packages-backup-"+str(time.time_ns())))
                else:target.rmdir()
            stage.rename(target)
        if not cad_available():raise RuntimeError("CAD runtime installed but validation failed; see log.")
        ui("CAD add-on is ready. Open Arus CAD.",quiet=quiet)
    finally:lock.close()
def main():
    p=argparse.ArgumentParser();p.add_argument("--module",choices=MODULES,default="workbench");p.add_argument("--data",type=Path,default=app_data()/"projects");p.add_argument("--no-browser",action="store_true");p.add_argument("--stop",action="store_true");p.add_argument("--install-cad",action="store_true");opts=p.parse_args()
    logdir=app_data()/"logs";logdir.mkdir(parents=True,exist_ok=True)
    path=logdir/("arus-"+str(os.getpid())+".log")
    with path.open("w",encoding="utf-8",buffering=1) as log:
        sys.stdout=log;sys.stderr=log
        try:
            if opts.stop:stop(opts.data,opts.no_browser)
            elif opts.install_cad:cad_addon(opts.data,opts.no_browser)
            else:
                # Bundled solver can never be replaced by a global PATH value.
                exe=ROOT/".tools"/"foehncraft-2.3.0"/("foehn.exe" if os.name=="nt" else "foehn")
                if not exe.is_file():raise FileNotFoundError("Bundled solver missing. Reinstall Arus Suite.")
                from . import server
                sys.argv=["arus.server","--solver",str(exe),"--data",str(opts.data),"--module",opts.module]+(["--no-browser"] if opts.no_browser else [])
                server.main()
            return 0
        except Exception as e:
            traceback.print_exc(file=log);ui(f"{e}\n\nLog: {path}",error=True,quiet=opts.no_browser);return 1
if __name__=="__main__":sys.exit(main())
