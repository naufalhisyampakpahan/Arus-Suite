"""Verify installed runtime without modifying it or downloading anything."""
from pathlib import Path
import hashlib, importlib, importlib.metadata as md, subprocess, sys
def main():
    root=Path(sys.argv[1]).resolve()
    runtime=(root/"runtime").resolve()
    if sys.version_info[:2]!=(3,12) or not sys.flags.isolated or Path(sys.executable).resolve().parent!=runtime:
        raise RuntimeError("Expected isolated local Python 3.12")
    for name,version in {"numpy":"2.3.5","vtk":"9.3.1","h5py":"3.16.0","tomlkit":"0.15.3","cadquery":"2.7.0","gmsh":"5.0.0","mcp":"1.29.0","pip":"26.3"}.items():
        if md.version(name)!=version:raise RuntimeError(f"{name} version mismatch")
        mod=importlib.import_module(name)
        if not Path(mod.__file__).resolve().is_relative_to(runtime):raise RuntimeError(f"{name} outside isolated runtime")
    import gmsh
    gmsh.initialize();gmsh.finalize()
    solver=root/".tools/foehncraft-2.3.0/foehn.exe"
    with solver.open("rb") as f:sha=hashlib.file_digest(f,"sha256").hexdigest()
    if sha!="7ed9f8a86bc00ef3c41ec4d6c6bafaf925acd28e53aad4bd7367cd3367b6c83b":raise RuntimeError("Pinned solver executable checksum mismatch")
    subprocess.run([str(solver),"info"],check=True,timeout=30,stdout=subprocess.DEVNULL)
    subprocess.run([sys.executable,"-m","pip","check"],check=True,timeout=90)
    print("Verified reusable local runtime, CAD/MCP and original solver")
if __name__=="__main__":
    try:main()
    except Exception as e:print(f"Runtime verification: {e}",file=sys.stderr);sys.exit(1)
