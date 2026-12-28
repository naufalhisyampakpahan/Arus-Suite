"""Exact-cell steady comparison; never interpolate or alter original runs."""
from __future__ import annotations
import hashlib,json,math,tomllib
from pathlib import Path
import numpy as np
from vtk.util.numpy_support import vtk_to_numpy,numpy_to_vtk
from vtkmodules.vtkCommonDataModel import vtkUnstructuredGrid
from .native_derived import _regular
from .native_inspector import _file_digest
from .viewer import load_data,meta

FIELDS={"speed":"m/s","velocity_x":"m/s","velocity_y":"m/s","velocity_z":"m/s","pressure":"Pa","temperature":"K"}
MAX_CELLS=100000
MAX_SOURCE=64*1024**2

def fingerprint(run,root):
    if run.parent!=root/"runs" or run.resolve()!=run or run.is_symlink() or not run.is_dir():raise ValueError("Select a run inside the active project")
    result={}
    for name,limit in (("arus-run.json",65536),("result.json",16*1024**2),("case.resolved.toml",512*1024),("fields.vtkhdf",MAX_SOURCE)):
        p=run/name;_regular(p,root,limit);result[name]=_file_digest(p)
    return result

def metadata(run):
    m=json.loads((run/"arus-run.json").read_text(encoding="utf-8"))
    r=json.loads((run/"result.json").read_text(encoding="utf-8"))
    ss=r.get("solves",[])
    if m.get("kind")!="flow" or m.get("status")!="done" or r.get("format")!="foehncraft.result" or r.get("status")!="finished" or r.get("exit_code")!=0 or len(ss)!=1 or ss[0].get("converged") is not True or ss[0].get("transient"):
        raise ValueError("Both runs must be accepted converged single-solve steady native results")
    if not isinstance(ss[0].get("mesh_hash"),str) or not ss[0]["mesh_hash"]:raise ValueError("Native mesh identity missing")
    return m,ss[0],tomllib.loads((run/"case.resolved.toml").read_text(encoding="utf-8-sig"))

def pressure_signature(case):
    fluid=case.get("fluid",{})
    mode=fluid.get("pressure_values")
    if mode=="absolute":return (mode,None)
    if mode=="gauge":
        p=fluid.get("operating_pressure",101325)
        if type(p) in (int,float) and math.isfinite(p) and p>0:return (mode,float(p))
    raise ValueError("Pressure convention must be explicit and consistent in both native resolved cases")

def same_topology(a,b):
    pairs=((a.GetPoints().GetData(),b.GetPoints().GetData()),
           (a.GetCells().GetConnectivityArray(),b.GetCells().GetConnectivityArray()),
           (a.GetCells().GetOffsetsArray(),b.GetCells().GetOffsetsArray()),
           (a.GetCellTypesArray(),b.GetCellTypesArray()))
    return all(np.array_equal(vtk_to_numpy(x),vtk_to_numpy(y)) for x,y in pairs)

def scalar(g,field):
    v=g.GetCellData().GetArray(field)
    if v is None:raise ValueError(f"Field not present in both original native datasets: {field}")
    a=vtk_to_numpy(v).astype(np.float64,copy=False)
    if a.ndim!=1 or len(a)!=g.GetNumberOfCells() or not np.isfinite(a).all():raise ValueError("Comparison requires finite native scalar values")
    return a

def compare(current,baseline,root,field,case_hash,mesh_hash):
    if field not in FIELDS:raise ValueError("Unsupported comparison field")
    if current==baseline:raise ValueError("Choose another earlier flow run")
    sources={r.name:fingerprint(r,root) for r in (current,baseline)}
    cm,cs,cc=metadata(current);bm,bs,bc=metadata(baseline)
    if cm.get("case_hash")!=case_hash or not mesh_hash or cm.get("mesh_hash")!=mesh_hash or bm.get("mesh_hash")!=mesh_hash or cs["mesh_hash"]!=bs["mesh_hash"]:raise ValueError("Comparison requires identical Arus and native mesh identities")
    if field=="pressure" and pressure_signature(cc)!=pressure_signature(bc):raise ValueError("Different native pressure conventions or operating-pressure references")
    a,b=(load_data(r/"fields.vtkhdf") for r in (current,baseline))
    for g,s in ((a,cs),(b,bs)):
        m=meta(g)
        if not 0<m["cells"]<=MAX_CELLS or m["cells"]!=s.get("cells") or m["partitions"]!=1 or m["ghost_cells_removed"]:raise ValueError("Comparison requires single-block nonpartitioned runs of <=100,000 cells")
    if not same_topology(a,b):raise ValueError("Native point order, coordinates, connectivity or cell types differ; no interpolation")
    x,y=scalar(a,field),scalar(b,field)
    with np.errstate(over="ignore",invalid="ignore"):d=x-y
    if not np.isfinite(d).all():raise ValueError("Nonfinite field difference")
    scale=float(np.max(np.abs(d)))
    if scale>np.finfo(np.float64).max/4:raise ValueError("Difference exceeds safe display range")
    norm=d/scale if scale else d
    name="arus_delta_"+field;g=vtkUnstructuredGrid();g.ShallowCopy(a)
    arr=numpy_to_vtk(d,deep=True);arr.SetName(name);g.GetCellData().AddArray(arr)
    if {r.name:fingerprint(r,root) for r in (current,baseline)}!=sources:raise ValueError("Native source changed during comparison")
    hashes={k:hashlib.sha256(json.dumps(v,sort_keys=True).encode()).hexdigest() for k,v in sources.items()}
    info={"current_run":current.name,"baseline_run":baseline.name,"source_sha256":hashes,"native_mesh_hash":cs["mesh_hash"],"field":field,"delta_field":name,"units":FIELDS[field],"cells":int(len(d)),"min":float(d.min()),"max":float(d.max()),"mean":float(np.mean(norm))*scale,"mae":float(np.mean(np.abs(norm)))*scale,"rms":float(np.sqrt(np.mean(norm*norm)))*scale,"max_abs":scale,"current_range":[float(x.min()),float(x.max())],"baseline_range":[float(y.min()),float(y.max())],"method":"current minus baseline; exact native cell order; unweighted cell statistics"}
    return g,info,sources
