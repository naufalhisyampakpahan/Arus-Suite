"""Reproducible, user-local Arus setup. No administrator rights or shell scripts fetched."""
from __future__ import annotations
import argparse, hashlib, os, platform, shutil, subprocess, sys, tarfile, tempfile, urllib.request, venv, zipfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
BASE = "https://github.com/chiefenne/Foehncraft/releases/download/v2.3.0/"
ASSETS = {
    "Windows": ("foehncraft-2.3.0-windows-x86_64.zip", "c7965ee7cb7600e5abe35386cf440a107f43ff93b3a4efa9902d05def4b8fbf7", "foehn.exe"),
    "Linux": ("foehncraft-2.3.0-linux-x86_64.tar.gz", "0484700d0e289d370c9b11e977982cc7141cfec96542d26c9a54361d4f9c27fa", "foehn"),
}
def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()
def acquire(system, target, supplied=None):
    name, expected, executable = ASSETS[system]
    target.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target) as work:
        work=Path(work); archive=work/name
        if supplied:
            shutil.copyfile(supplied, archive)
        else:
            with urllib.request.urlopen(BASE+name, timeout=90) as src, archive.open("wb") as dest:
                shutil.copyfileobj(src,dest)
        if digest(archive)!=expected: raise ValueError("FoehnCraft archive SHA256 mismatch; no binary installed.")
        dest=work/"extracted";dest.mkdir()
        def write_member(name, stream):
            p=(dest/name).resolve()
            if not p.is_relative_to(dest.resolve()):raise ValueError("Archive contains unsafe path")
            p.parent.mkdir(parents=True,exist_ok=True)
            with p.open("wb") as f:shutil.copyfileobj(stream,f)
        if system=="Windows":
            with zipfile.ZipFile(archive) as z:
                for info in z.infolist():
                    if not info.is_dir():
                        with z.open(info) as f:write_member(info.filename,f)
        else:
            with tarfile.open(archive,"r:gz") as z:
                for info in z:
                    if info.isdir():continue
                    if not info.isfile():raise ValueError("Unsupported archive member")
                    with z.extractfile(info) as f:write_member(info.name,f)
        found=list(dest.rglob(executable))
        if len(found)!=1:raise ValueError("Expected exactly one solver executable.")
        source=found[0].parent
        if system=="Linux":found[0].chmod(0o755)
        subprocess.run([str(found[0]),"info"],check=True,timeout=30)
        # Store versioned sibling files, then publish executable as the final step.
        output=target/executable
        for p in source.iterdir():
            if p.is_dir(): raise ValueError("Unexpected solver directory")
            if p.name!=executable:shutil.copy2(p,target/p.name)
        os.replace(found[0],output)
        return output
def run(args, **kw):
    subprocess.run([str(a) for a in args],check=True,cwd=ROOT,**kw)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cad",action="store_true",help="also install optional CAD kernel and mesher")
    p.add_argument("--mcp",action="store_true",help="also install MCP SDK")
    p.add_argument("--complete",action="store_true",help="single setup for core, CAD/Gmsh and MCP")
    p.add_argument("--solver-archive",type=Path,help="use a local official archive (still SHA256 verified)")
    p.add_argument("--wheelhouse",type=Path,help="install dependencies from local wheel directory")
    opts=p.parse_args()
    if opts.complete:opts.cad=opts.mcp=True
    system=platform.system()
    if system not in ASSETS or platform.machine().lower() not in {"x86_64","amd64"}:
        p.error("This installation supports 64-bit Windows and Linux x86_64 only.")
    if sys.version_info[:2]!=(3,12):p.error("Use 64-bit Python 3.12.")
    if shutil.disk_usage(ROOT).free < (3 if opts.cad else 2)*1024**3:p.error("Insufficient free disk space for isolated setup.")
    vdir=ROOT/".venv";venv.EnvBuilder(with_pip=True,system_site_packages=False).create(vdir)
    py=vdir/("Scripts/python.exe" if system=="Windows" else "bin/python")
    pip=[py,"-m","pip","--isolated","install","--only-binary=:all:"]
    pip+=["--no-index","--find-links",opts.wheelhouse.resolve()] if opts.wheelhouse else ["--index-url","https://pypi.org/simple"]
    run(pip+["-r","requirements-lock.txt"])
    if opts.cad:
        run(pip+["-c","requirements-lock.txt","-r","requirements-cad-lock.txt"])
        run([py,"-c","import cadquery,gmsh; gmsh.initialize(); gmsh.finalize(); print('CAD worker OK')"])
    if opts.mcp:run(pip+["-r","requirements-mcp.txt"]);run([py,"-c","from arus.mcp_server import create_server; print('MCP SDK OK')"])
    run([py,"-m","pip","check"])
    run([py,"-m","arus.preflight"])
    solver=acquire(system,ROOT/".tools"/"foehncraft-2.3.0",opts.solver_archive)
    run([solver,"--version"])
    print("Setup complete. Launch-Arus.bat (Windows) or ./launch.sh (Linux).")
if __name__=="__main__":
    try:main()
    except (OSError,ValueError,subprocess.SubprocessError) as e:
        print(f"Setup failed: {e}",file=sys.stderr);sys.exit(1)
