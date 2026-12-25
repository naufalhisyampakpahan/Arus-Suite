"""Build a relocatable private Windows runtime from runner CPython + verified wheels."""
from pathlib import Path
from importlib.metadata import distributions
import json, os, shutil, subprocess, sys, zipfile
REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO))
from ci.install import acquire
def main():
    if os.name!="nt" or sys.version_info[:2]!=(3,12):raise SystemExit("Windows x64 Python 3.12 required")
    dst=REPO/"build"/"windows-app"
    if dst.exists():raise SystemExit("Stage must be created in a clean build directory")
    dst.mkdir(parents=True)
    for folder in ("arus","examples","web","THIRD_PARTY"):
        shutil.copytree(REPO/folder,dst/folder,ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    for name in ("README.md","BACA-DULU.txt","ROADMAP.md","requirements-lock.txt","requirements-cad-lock.txt"):
        shutil.copy2(REPO/name,dst/name)
    rt=dst/"runtime";rt.mkdir()
    base=Path(sys.base_prefix)
    # Runner's official CPython installation. No system packages, user data, registry settings.
    for p in base.glob("*.dll"):shutil.copy2(p,rt/p.name)
    for name in ("python.exe","pythonw.exe","LICENSE.txt"):
        p=base/name
        if not p.is_file():raise FileNotFoundError(p)
        shutil.copy2(p,rt/name)
    shutil.copytree(base/"DLLs",rt/"DLLs",ignore=shutil.ignore_patterns("__pycache__","*.pyc"))
    shutil.copytree(base/"Lib",rt/"Lib",ignore=shutil.ignore_patterns("site-packages","__pycache__","*.pyc"))
    site=rt/"Lib"/"site-packages";site.mkdir()
    subprocess.run([sys.executable,"-m","pip","--isolated","install","--only-binary=:all:","--index-url","https://pypi.org/simple","--target",str(site),"-r",str(REPO/"requirements-lock.txt"),"pip==26.3"],check=True)
    # _pth enables isolated Python mode, ignores registry/PYTHONPATH/user site.
    (rt/"python312._pth").write_text("DLLs\nLib\nLib/site-packages\nLib/cad-packages\n..\nimport site\n",encoding="ascii")
    (rt/"Lib"/"cad-packages").mkdir()
    info=[]
    for d in distributions(path=[str(site)]):
        m=d.metadata
        info.append({"name":m["Name"],"version":d.version,"license_expression":m.get("License-Expression"),"license":m.get("License"),"license_files":m.get_all("License-File") or []})
    (dst/"THIRD_PARTY"/"runtime-wheel-inventory.json").write_text(json.dumps(sorted(info,key=lambda d:d["name"].lower()),indent=2),encoding="utf-8")
    # Solver archive from CI's official release download, SHA-256 verified in acquire().
    archive=REPO/".tools"/"foehn.zip"
    solver=acquire("Windows",dst/".tools"/"foehncraft-2.3.0",archive)
    py=rt/"python.exe"
    subprocess.run([py,"-m","arus.preflight"],cwd=dst,check=True)
    subprocess.run([py,"-c","import sys,numpy,vtk,h5py,tomlkit, pathlib; r=pathlib.Path(sys.executable).parent.resolve(); assert all(pathlib.Path(x.__file__).resolve().is_relative_to(r) for x in (numpy,vtk,h5py,tomlkit)); assert sys.flags.isolated; print(sys.version,sys.path)"],cwd=dst,check=True)
    subprocess.run([py,"-m","pip","check"],cwd=dst,check=True)
    subprocess.run([py,str(REPO/"ci/windows/icon.py"),str(dst/"Arus.ico")],cwd=dst,check=True)
    subprocess.run([solver,"--version"],check=True)
    print("Stage bytes",sum(p.stat().st_size for p in dst.rglob("*") if p.is_file()))
if __name__=="__main__":main()
