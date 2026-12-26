"""Private Windows offline preview installer. No download, no admin, no runtime upgrade."""
from __future__ import annotations
import argparse,importlib,json,os,sys,tempfile,time,traceback,subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
HOME=Path(os.environ.get("LOCALAPPDATA",Path.home()))/"Arus Suite 1.2 Preview Data"
WORKSPACE=HOME/"projects"

def wait(w):
    for _ in range(900):
        if w.phase!="running":break
        time.sleep(.1)
    if w.phase!="done":raise RuntimeError("Native QA failed: "+str(list(w.logs)[-10:]))

def check():
    # Only the bundled runtime is allowed, even if compatible packages are installed globally.
    if os.name!="nt" or sys.version_info[:2]!=(3,12):raise RuntimeError("This complete package requires Windows x64.")
    runtime=(ROOT/"runtime").resolve()
    if not Path(sys.executable).resolve().is_relative_to(runtime):raise RuntimeError("Run the included Offline-Check.cmd, not another Python.")
    result={}
    for name in ("numpy","vtk","h5py","tomlkit","cadquery","gmsh","mcp"):
        m=importlib.import_module(name);path=Path(m.__file__).resolve()
        if not path.is_relative_to(runtime):raise RuntimeError(name+" was imported outside the included runtime")
        result[name]=str(path.relative_to(runtime))
        print(name+": OK",flush=True)
    import gmsh
    gmsh.initialize();gmsh.finalize()
    from arus.cad import cad_available
    from arus.server import Workbench
    from arus.mcp_server import create_server
    import asyncio
    if not cad_available():raise RuntimeError("CAD worker failed to initialize CadQuery/Gmsh.")
    result["mcp_tools"]=len(asyncio.run(create_server(WORKSPACE).list_tools()))
    exe=ROOT/".tools/foehncraft-2.3.0/foehn.exe"
    version=subprocess.run([str(exe),"--version"],check=True,capture_output=True,text=True,timeout=30)
    result["solver"]=version.stdout.strip()
    print("Running native CAD and CFD smoke test in an isolated temporary workspace...",flush=True)
    with tempfile.TemporaryDirectory(prefix="arus-offline-check-") as directory:
        w=Workbench(directory,exe)
        w.cad_start("build",{"shape":"extrude","points":[[0,0],[60,0],[60,40],[0,40]],"height":60,
                             "holes":[{"x":30,"y":20,"radius":7}]})
        wait(w)
        w.cad_start("mesh",{"mesh_size":15,"max_cells":20000});wait(w)
        result["native_mesh_cells"]=w.snapshot()["quality_report"]["quality"]["cells"]
        w.start("flow",2);wait(w)
        solved=w.result["solves"][-1]
        if not solved["converged"]:raise RuntimeError("Native smoke did not converge")
        result["native_converged"]=True;result["native_iterations"]=solved["iterations"]
    return result

def shortcuts():
    env=dict(os.environ,ARUS_PREVIEW_ROOT=str(ROOT),ARUS_PREVIEW_DATA=str(WORKSPACE))
    code=r"""
$ErrorActionPreference = 'Stop'
$root=$env:ARUS_PREVIEW_ROOT
$data=$env:ARUS_PREVIEW_DATA
$ws=New-Object -ComObject WScript.Shell
$programs=Join-Path $ws.SpecialFolders.Item('Programs') 'Arus Suite 1.2 Preview'
New-Item -ItemType Directory -Force -Path $programs | Out-Null
foreach ($module in @('workbench','cad','mesh','flow','post')) {
  $name=if($module -eq 'workbench'){'Arus Suite 1.2 Preview'}else{'Arus '+$module.ToUpper()}
  $lnk=$ws.CreateShortcut((Join-Path $programs ($name+'.lnk')))
  $lnk.TargetPath=Join-Path $root 'runtime\pythonw.exe'
  $lnk.Arguments='-m arus.desktop --module '+$module+' --data "'+$data+'"'
  $lnk.WorkingDirectory=$root
  $lnk.IconLocation=(Join-Path $root ('icons\'+$module+'.ico'))+',0'
  $lnk.Save()
}
$desktop=$ws.SpecialFolders.Item('Desktop')
$lnk=$ws.CreateShortcut((Join-Path $desktop 'Arus Suite 1.2 Preview.lnk'))
$lnk.TargetPath=Join-Path $root 'runtime\pythonw.exe'
$lnk.Arguments='-m arus.desktop --module workbench --data "'+$data+'"'
$lnk.WorkingDirectory=$root
$lnk.IconLocation=(Join-Path $root 'icons\workbench.ico')+',0'
$lnk.Save()
"""
    subprocess.run(["powershell.exe","-NoProfile","-NonInteractive","-Command",code],env=env,check=True,timeout=45)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check-only",action="store_true");p.add_argument("--no-launch",action="store_true");args=p.parse_args()
    HOME.mkdir(parents=True,exist_ok=True);log=HOME/"offline-preflight.json"
    try:
        result=check();log.write_text(json.dumps({"status":"passed",**result},indent=2),encoding="utf-8")
        if not args.check_only:
            shortcuts()
            if not args.no_launch:
                subprocess.Popen([str(ROOT/"runtime/pythonw.exe"),"-m","arus.desktop","--data",str(WORKSPACE)],cwd=ROOT,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
        print("ARUS COMPLETE: native CAD, mesh, solver and MCP passed. No additional packages required.",flush=True)
        return 0
    except Exception as e:
        log.write_text(json.dumps({"status":"failed","error":str(e),"trace":traceback.format_exc()},indent=2),encoding="utf-8")
        print("ARUS CHECK FAILED:",str(e),"\nLog:",log,flush=True)
        return 1

if __name__=="__main__":sys.exit(main())
