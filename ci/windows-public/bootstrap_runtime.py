"""Install upstream dependencies directly on the owner's Windows PC; never bundle them."""
from __future__ import annotations
import hashlib, os, pathlib, shutil, subprocess, sys, tempfile, urllib.request, zipfile
ROOT=pathlib.Path(__file__).resolve().parent
RT=pathlib.Path(sys.executable).resolve().parent
SITE=RT/"Lib"/"site-packages"
GMSH_URL="https://files.pythonhosted.org/packages/05/fd/7206b41ca0b1d2e5b17ea5ce4b7a9071ccb5bc3d04221e01fb54a02f2198/gmsh-5.0.0-py2.py3-none-win_amd64.whl"
GMSH_SHA="f1883d840c1bccfd23b15076d039f20d1ddc04789ff142e12120f6e29d1b0ff8"
SOLVER_URL="https://github.com/chiefenne/Foehncraft/releases/download/v2.3.0/foehncraft-2.3.0-windows-x86_64.zip"
SOLVER_SHA="c7965ee7cb7600e5abe35386cf440a107f43ff93b3a4efa9902d05def4b8fbf7"
def log(text):
    print(text,flush=True)
    with LOG.open("a",encoding="utf-8") as f:f.write(text+"\n")
def download(url,target,expected):
    log("Downloading "+target.name)
    with urllib.request.urlopen(url,timeout=120) as src,target.open("wb") as dst:shutil.copyfileobj(src,dst)
    with target.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
    if actual!=expected:raise ValueError(f"SHA256 mismatch: {target.name}")
    log("Verified "+target.name)
def safe_extract(z,root):
    for item in z.infolist():
        p=(root/item.filename).resolve()
        if not p.is_relative_to(root.resolve()):raise ValueError("Unsafe archive path")
        if item.is_dir():p.mkdir(parents=True,exist_ok=True);continue
        p.parent.mkdir(parents=True,exist_ok=True)
        with z.open(item) as src,p.open("wb") as dst:shutil.copyfileobj(src,dst)
def run(args):
    log("Running: "+str(args[0])+" "+ " ".join(map(str,args[1:4])))
    proc=subprocess.Popen([str(a) for a in args],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace")
    for line in proc.stdout:log(line.rstrip())
    if proc.wait():raise RuntimeError(f"Command failed ({proc.returncode})")
def main():
    if os.name!="nt" or sys.version_info[:2]!=(3,12) or RT!=ROOT/"runtime.pending":
        raise RuntimeError("Expected isolated Windows setup runtime.")
    with tempfile.TemporaryDirectory(prefix="Arus dependency setup ") as t:
        work=pathlib.Path(t)
        wheel=work/"gmsh-5.0.0-py2.py3-none-win_amd64.whl"
        download(GMSH_URL,wheel,GMSH_SHA)
        # Official wheels only, no system site, no source compilation.
        run([sys.executable,"-m","pip","--isolated","install","--index-url","https://pypi.org/simple","--only-binary=:all:","--target",SITE,"--no-cache-dir",
             "-r",ROOT/"requirements-lock.txt","-r",ROOT/"requirements-cad-lock.txt","-r",ROOT/"requirements-mcp.txt",wheel])
        with zipfile.ZipFile(wheel) as z:
            with z.open("gmsh-5.0.0.data/data/lib/gmsh-5.0.dll") as src,(SITE/"gmsh-5.0.dll").open("wb") as dst:shutil.copyfileobj(src,dst)
            prefix="gmsh-5.0.0.data/data/share/doc/gmsh/"
            for item in z.infolist():
                if item.filename.startswith(prefix) and not item.is_dir():
                    base=SITE/"gmsh-notices";p=(base/item.filename[len(prefix):]).resolve()
                    if not p.is_relative_to(base.resolve()):raise ValueError("Unsafe license path")
                    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(item))
        solverzip=work/"foehn.zip";download(SOLVER_URL,solverzip,SOLVER_SHA)
        extracted=work/"solver";extracted.mkdir()
        with zipfile.ZipFile(solverzip) as z:safe_extract(z,extracted)
        found=list(extracted.rglob("foehn.exe"))
        if len(found)!=1:raise RuntimeError("Expected exactly one solver executable")
        target=ROOT/".tools"/"foehncraft-2.3.0"
        shutil.copytree(found[0].parent,target)
        run([target/"foehn.exe","info"])
        run([sys.executable,"-m","pip","check"])
        run([sys.executable,"-m","arus.preflight"])
        run([sys.executable,"-c","import cadquery,gmsh,mcp;gmsh.initialize();gmsh.finalize();print('CAD and MCP ready')"])
        run([sys.executable,"-c","import sys,pathlib,numpy,vtk,h5py,tomlkit; r=pathlib.Path(sys.executable).resolve().parent;paths=[pathlib.Path(m.__file__).resolve() for m in (numpy,vtk,h5py,tomlkit)];print('runtime:',r,'isolated:',sys.flags.isolated,'module locations:',paths);assert sys.flags.isolated, 'Python isolation is disabled';assert all(p.is_relative_to(r) for p in paths), ('Imported module outside isolated runtime',r,paths);print('isolated runtime verified')"])
        log("All runtime components verified.")
if __name__=="__main__":
    LOG=pathlib.Path(os.environ.get("LOCALAPPDATA",str(pathlib.Path.home())))/"Arus Suite Data"/"logs"/"online-setup.log"
    LOG.parent.mkdir(parents=True,exist_ok=True)
    LOG.write_text("",encoding="utf-8")
    try:main()
    except Exception as e:
        import traceback
        log(traceback.format_exc());sys.exit(1)
