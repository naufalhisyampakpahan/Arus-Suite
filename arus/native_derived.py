"""Bounded native FoehnCraft post.derive for a selected steady flow restart.

The original run is read only; derived VTKHDF is written to an isolated temporary
folder, verified, read into an independent grid, and removed with the folder.
"""
from __future__ import annotations
import hashlib,json,os,stat,subprocess,tempfile
from pathlib import Path
import numpy as np
from vtk.util.numpy_support import vtk_to_numpy
from .native_inspector import _envelope,_file_digest
from .viewer import load_data,meta

FIELDS={"vorticity":("vorticity_x","vorticity_y","vorticity_z","vorticity_magnitude"),
        "q-criterion":("q_criterion",),"lambda2":("lambda2",),"enstrophy":("enstrophy",),"strain-rate":("strain_rate",)}
MAX_CELLS=100000
MAX_RESTART=64*1024**2
MAX_DERIVED=128*1024**2

def _regular(p,root,limit):
    if p.is_symlink() or p.resolve()!=p or not p.is_relative_to(root):raise ValueError("Unsafe native derive source path")
    try:s=p.lstat()
    except OSError:raise ValueError(f"Native derive source is missing: {p.name}") from None
    if not stat.S_ISREG(s.st_mode) or not 0<s.st_size<=limit:raise ValueError(f"Native derive source exceeds supported size or is not regular: {p.name}")
    return s.st_size

def fingerprint(case,run,root):
    root=Path(root).resolve();case=Path(case);run=Path(run)
    if run.is_symlink() or run.resolve()!=run or run.parent!=root/"runs" or not run.is_dir():raise ValueError("Select a run in the active project")
    if any(x.is_symlink() for x in (root/"runs",case.parent)):raise ValueError("Unsafe derive source parent")
    paths={"case":(case,512*1024),"manifest":(run/"arus-run.json",65536),"restart":(run/"restart.h5",MAX_RESTART)}
    data={}
    for name,(p,limit) in paths.items():_regular(p,root,limit);data[name]=_file_digest(p)
    return data,hashlib.sha256(json.dumps(data,sort_keys=True).encode()).hexdigest()

def derive(exe,case,run,root,base_grid,requested):
    if not isinstance(requested,list) or not 1<=len(requested)<=len(FIELDS) or any(not isinstance(x,str) or x not in FIELDS for x in requested) or len(set(requested))!=len(requested):raise ValueError("Choose 1–5 supported native derived fields without duplicates")
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft executable first")
    if base_grid is None or not 0<base_grid.GetNumberOfCells()<=MAX_CELLS:raise ValueError("Native derive currently supports at most 100,000 cells with a loaded steady field")
    root=Path(root).resolve();case=Path(case);run=Path(run);source,identity=fingerprint(case,run,root)
    env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-derived-") as td:
        scratch=Path(td).resolve();out=scratch/"derived.vtkhdf"
        payload={"case":str(case),"restart":str(run/"restart.h5"),"fields":requested,"file":str(out)}
        args=[str(Path(exe).resolve()),"call","post.derive","--input","-","--json","--quiet","--read-root",str(root),"--write-root",str(scratch)]
        with tempfile.TemporaryFile(dir=scratch) as stdout,tempfile.TemporaryFile(dir=scratch) as stderr:
            try:ret=subprocess.run(args,input=json.dumps(payload,allow_nan=False).encode(),stdout=stdout,stderr=stderr,cwd=case.parent,env=env,timeout=25,check=False)
            except subprocess.TimeoutExpired:raise ValueError("Native derive timed out; original run preserved") from None
            if stdout.tell()>2*1024**2:raise ValueError("Native derive response exceeds 2 MiB")
            stdout.seek(0);native=_envelope(stdout.read(),"post.derive",ret.returncode)
        if ret.returncode or native.get("status")!="finished":
            details=[]
            for x in native.get("diagnostics",[])[:3]:
                if isinstance(x,dict):details.append(str(x.get("code",""))+": "+str(x.get("message",""))[:240])
            raise ValueError("Native derive rejected this case or restart; original run preserved"+(" — "+"; ".join(details) if details else ""))
        result=native["result"]
        expected=[item for name in requested for item in FIELDS[name]]
        if result.get("file")!=str(out) or result.get("restart")!=str(run/"restart.h5") or result.get("cells")!=base_grid.GetNumberOfCells() or result.get("step") is not None or result.get("time") is not None or type(result.get("iteration")) is not int or result["iteration"]<0 or not isinstance(result.get("derived"),list) or any(not isinstance(x,str) for x in result["derived"]) or len(result["derived"])!=len(requested) or set(result["derived"])!=set(requested) or not isinstance(result.get("datasets"),list) or any(not isinstance(x,str) for x in result["datasets"]) or set(result["datasets"])!=set(expected):raise ValueError("Native derive output does not match the selected steady run and requested fields")
        _regular(out,scratch,MAX_DERIVED);data=load_data(out);info=meta(data)
        if info["cells"]!=base_grid.GetNumberOfCells() or not np.allclose(info["bounds"],base_grid.GetBounds(),rtol=1e-8,atol=1e-10) or not set(expected).issubset(info["fields"]):raise ValueError("Derived grid topology/fields differ from selected steady grid")
        # The native restart must match the exact displayed topology, not merely its
        # cell count and bounding box. Compare native point order and connectivity.
        pairs=((data.GetPoints().GetData(),base_grid.GetPoints().GetData()),
               (data.GetCells().GetConnectivityArray(),base_grid.GetCells().GetConnectivityArray()),
               (data.GetCells().GetOffsetsArray(),base_grid.GetCells().GetOffsetsArray()),
               (data.GetCellTypesArray(),base_grid.GetCellTypesArray()))
        if not all(np.array_equal(vtk_to_numpy(a),vtk_to_numpy(b)) for a,b in pairs):raise ValueError("Derived grid does not match exact mesh point order and connectivity")
        stats=[]
        for name in expected:
            array=vtk_to_numpy(data.GetCellData().GetArray(name))
            if array.ndim!=1 or len(array)!=info["cells"] or not np.isfinite(array).all():raise ValueError(f"Native derived field is missing or nonfinite: {name}")
            stats.append({"field":name,"min":float(array.min()),"max":float(array.max())})
        result_digest=_file_digest(out)
    if fingerprint(case,run,root)[1]!=identity:raise ValueError("Run source changed during native derive; retry")
    # Output path is intentionally not exposed: it was temporary and removed.
    return data,{"run_id":run.name,"source_sha256":identity,"derived_sha256":result_digest,"fields":expected,"requested":requested,"cells":info["cells"],"iteration":result["iteration"],"stats":stats,"native_tool":"post.derive"}
