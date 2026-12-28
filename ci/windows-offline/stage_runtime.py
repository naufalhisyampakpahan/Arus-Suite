"""Prepare exact Windows runtime from verified official artifacts for INTERNAL QA ONLY."""
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
import hashlib, json, os, pathlib, shutil, subprocess, sys, urllib.request, zipfile
from urllib.parse import urlparse
ROOT=pathlib.Path(__file__).resolve().parents[2]
STAGE=ROOT/"build/windows-public"
WORK=ROOT/"build/offline-wheelhouse"
PINS=ROOT/"ci/windows-offline/wheel-lock.json"
PY_URL="https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip"
PY_SHA="4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3"
SOLVER_URL="https://github.com/chiefenne/Foehncraft/releases/download/v2.3.0/foehncraft-2.3.0-windows-x86_64.zip"
SOLVER_SHA="c7965ee7cb7600e5abe35386cf440a107f43ff93b3a4efa9902d05def4b8fbf7"
ALLOWED={"www.python.org","files.pythonhosted.org","github.com"}
def digest(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def get(url,name,sha):
    if urlparse(url).scheme!="https" or urlparse(url).hostname not in ALLOWED or pathlib.Path(name).name!=name:raise ValueError("Unapproved upstream URL or filename")
    target=WORK/name
    with urllib.request.urlopen(url,timeout=120) as src,target.open("wb") as dst:shutil.copyfileobj(src,dst)
    if digest(target)!=sha:raise ValueError("Checksum mismatch for "+name)
    return target
def extract(source,root):
    with zipfile.ZipFile(source) as z:
        for item in z.infolist():
            p=(root/item.filename).resolve()
            if not p.is_relative_to(root.resolve()):raise ValueError("Archive path escapes destination")
            if item.is_dir():p.mkdir(parents=True,exist_ok=True);continue
            p.parent.mkdir(parents=True,exist_ok=True)
            with z.open(item) as a,p.open("wb") as b:shutil.copyfileobj(a,b)
def run(args,cwd=STAGE):
    subprocess.run([str(x) for x in args],cwd=cwd,check=True)
def main():
    if os.name!="nt" or sys.version_info[:2]!=(3,12):raise SystemExit("Windows 64-bit Python 3.12 build runner required")
    if not STAGE.is_dir():raise SystemExit("Stage application sources first")
    WORK.mkdir()
    rows=json.loads(PINS.read_text(encoding="utf8"))
    if len(rows)!=72:raise ValueError("Unexpected dependency matrix")
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda q:get(q["url"],q["filename"],q["sha256"]),rows))
    pyzip=get(PY_URL,"python-embed.zip",PY_SHA)
    solverzip=get(SOLVER_URL,"foehn.zip",SOLVER_SHA)
    runtime=STAGE/"runtime";runtime.mkdir();extract(pyzip,runtime)
    site=runtime/"Lib/site-packages";site.mkdir(parents=True)
    piprow=next(q for q in rows if q["name"]=="pip")
    extract(WORK/piprow["filename"],site)
    (runtime/"python312._pth").write_text("python312.zip\n.\nLib/site-packages\n..\nimport site\n",encoding="ascii")
    py=runtime/"python.exe"
    req=ROOT/"ci/windows-offline/requirements-win-x64.lock"
    # All required versions and hashes are explicitly pinned, not newly resolved.
    run([py,"-m","pip","--isolated","install","--no-index","--find-links",WORK,"--require-hashes","--no-deps","--only-binary=:all:","--target",site,"-r",req])
    gm=next(q for q in rows if q["name"]=="gmsh")
    with zipfile.ZipFile(WORK/gm["filename"]) as z:
        with z.open("gmsh-5.0.0.data/data/lib/gmsh-5.0.dll") as a,(site/"gmsh-5.0.dll").open("wb") as b:shutil.copyfileobj(a,b)
    # Retain exact license material separately even when a wheel's .data files are not
    # installed by pip --target. Do not assert the inventory resolves license gaps.
    notices=STAGE/"THIRD_PARTY/wheel-notices"
    for q in rows:
        with zipfile.ZipFile(WORK/q["filename"]) as z:
            sub=notices/(q["name"]+"-"+q["version"]);sub.mkdir(parents=True)
            for i,name in enumerate(q["license_files"]):
                f=sub/f"{i:03d}-{pathlib.PurePosixPath(name).name}"
                f.write_bytes(z.read(name))
            (sub/"ORIGINAL-PATHS.json").write_text(json.dumps(q["license_files"],indent=2),encoding="utf8")
    shutil.copy2(PINS,STAGE/"THIRD_PARTY/runtime-wheel-inventory.json")
    sys.path.insert(0,str(ROOT))
    from ci.install import acquire
    acquire("Windows",STAGE/".tools/foehncraft-2.3.0",solverzip)
    run([py,ROOT/"ci/windows-public/validate_runtime.py",STAGE])
    run([py,"-m","arus.preflight"])
    print("Internal offline runtime built and locally verified; no redistribution clearance implied.")
if __name__=="__main__":main()
