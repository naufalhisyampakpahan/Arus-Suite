"""Bounded native FoehnCraft post.dataset export of a matching accepted steady run."""
from __future__ import annotations
import hashlib,json,math,os,re,secrets,shutil,subprocess,tempfile
from pathlib import Path
import numpy as np
from vtkmodules.util.numpy_support import vtk_to_numpy
from .native_inspector import _envelope,_file_digest
from .native_derived import _regular
from .viewer import meta
MAX_CELLS=100000;MAX_SOURCE=64*1024**2;MAX_OUTPUT=64*1024**2;MAX_FACES=800000
_FIELD=re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,63}\Z",re.ASCII)

def fields(grid):
    if grid is None:return []
    cd=grid.GetCellData();out=[]
    for i in range(cd.GetNumberOfArrays()):
        name=cd.GetArrayName(i);a=cd.GetArray(i)
        if isinstance(name,str) and _FIELD.fullmatch(name) and name not in ("vtkGhostType","GlobalCellIds","OriginalCellIds") and a and a.GetNumberOfComponents() in (1,3):
            out.append({"name":name,"components":a.GetNumberOfComponents()})
    return out[:128]
def fingerprint(case,run,root,source):
    root=Path(root).resolve();run=Path(run);source=Path(source);case=Path(case)
    if run.resolve()!=run or run.parent!=root/"runs" or not run.is_dir() or run.is_symlink() or source.parent!=run or source.name!="fields.vtkhdf":
        raise ValueError("Dataset requires original fields.vtkhdf of selected project run")
    files={"case":(case,512*1024),"manifest":(run/"arus-run.json",65536),"result":(run/"result.json",4*1024**2),"fields":(source,MAX_SOURCE)}
    digests={}
    for k,(p,n) in files.items():_regular(p,root,n);digests[k]=_file_digest(p)
    return hashlib.sha256(json.dumps(digests,sort_keys=True).encode()).hexdigest()
def _source_check(source,cells):
    import h5py
    with h5py.File(source,"r") as f:
        if not isinstance(f.get("VTKHDF",getlink=True),h5py.HardLink):raise ValueError("Unsafe VTKHDF source link")
        p=f["VTKHDF"]
        if not isinstance(p.get("internal",getlink=True),h5py.HardLink):raise ValueError("Unsafe native internal group")
        g=p["internal"]
        if not isinstance(g.get("NumberOfCells",getlink=True),h5py.HardLink):raise ValueError("Unsafe native internal count")
        a=g["NumberOfCells"]
        if a.shape!=(1,) or int(a[0])!=cells:raise ValueError("Dataset export currently supports one native block without ghost cells")
def _array(f,key,shape,kind="f"):
    import h5py
    # Native output from isolated solver root; reject unexpected nested links.
    node=f
    for part in key.split("/"):
        if not isinstance(node.get(part,getlink=True),h5py.HardLink):raise ValueError("Unexpected native dataset link: "+key)
        node=node[part]
    if not isinstance(node,h5py.Dataset) or node.shape!=shape or node.dtype.kind not in kind or node.dtype.itemsize>8:
        raise ValueError("Unexpected native dataset array: "+key)
    a=node[...]
    if not np.isfinite(a).all():raise ValueError("Nonfinite native dataset array: "+key)
    return a
def validate_output(out,n,grid,requested,fidelity,source,run):
    import h5py
    cells=grid.GetNumberOfCells();r=n.get("result")
    if not isinstance(r,dict) or r.get("format")!="foehncraft.dataset" or r.get("format_version")!=1 or Path(r.get("file","")).resolve()!=out or Path(r.get("source","")).resolve()!=source or r.get("cells")!=cells or r.get("fidelity")!=fidelity:
        raise ValueError("Unexpected native dataset provenance or scope")
    ni,nb=r.get("interior_faces"),r.get("boundary_faces");patches=r.get("patches");native_fields=r.get("fields")
    if any(type(v)is not int or not 0<=v<=MAX_FACES for v in (ni,nb)) or not isinstance(patches,list) or not 1<=len(patches)<=1000 or any(not isinstance(v,str) or not 1<=len(v)<=256 for v in patches) or len(set(patches))!=len(patches):
        raise ValueError("Invalid native graph or patch counts")
    expected=[[k,grid.GetCellData().GetArray(k).GetNumberOfComponents()] for k in requested]
    if native_fields!=expected:raise ValueError("Native dataset field selection differs from requested arrays")
    prov=r.get("provenance")
    if not isinstance(prov,dict) or prov.get("status")!="finished" or Path(prov.get("result","")).resolve()!=run/"result.json":
        raise ValueError("Dataset provenance does not identify selected finished native result")
    with h5py.File(out,"r") as f:
        if f.attrs.get("format")!="foehncraft.dataset" or int(f.attrs.get("format_version",-1))!=1 or int(f.attrs.get("cells",-1))!=cells or int(f.attrs.get("interior_faces",-1))!=ni or int(f.attrs.get("boundary_faces",-1))!=nb or f.attrs.get("fields")!="\n".join(requested) or f.attrs.get("patches")!="\n".join(patches):
            raise ValueError("Native HDF5 metadata differs from report")
        if json.loads(f.attrs["provenance"])!=prov or Path(f.attrs["source"]).resolve()!=source:raise ValueError("Native HDF5 provenance differs from report")
        if fidelity is not None and int(f.attrs.get("fidelity",-1))!=fidelity:raise ValueError("Fidelity attribute mismatch")
        for k in ("x","y","z"):_array(f,"cells/"+k,(cells,))
        volumes=_array(f,"cells/volume",(cells,))
        if np.any(volumes<=0):raise ValueError("Native dataset contains non-positive cell volume")
        gowner=_array(f,"graph/owner",(ni,),"iu");gnbr=_array(f,"graph/neighbour",(ni,),"iu");bowner=_array(f,"boundary/owner",(nb,),"iu");bpatch=_array(f,"boundary/patch",(nb,),"iu")
        for a,limit in ((gowner,cells),(gnbr,cells),(bowner,cells),(bpatch,len(patches))):
            if a.size and (a.min()<0 or a.max()>=limit):raise ValueError("Native graph index out of scope")
        if np.any(gowner==gnbr):raise ValueError("Native graph contains self-edge")
        if np.any(_array(f,"graph/distance",(ni,))<=0):raise ValueError("Native graph has non-positive distance")
        for group,N in (("graph",ni),("boundary",nb)):
            _array(f,group+"/face_centre",(N,3));_array(f,group+"/face_area",(N,3))
        for name,components in native_fields:
            a=_array(f,"fields/"+name,(cells,) if components==1 else (cells,components),"fiu")
            original=vtk_to_numpy(grid.GetCellData().GetArray(name))
            if not np.array_equal(a,original):raise ValueError("Native dataset values differ from selected loaded field: "+name)
    return {"cells":cells,"interior_faces":ni,"boundary_faces":nb,"patches":patches,"fields":native_fields,"fidelity":fidelity,"total_cell_volume_m3":float(volumes.sum()),"provenance":{k:v for k,v in prov.items() if k!="result"}}

def export(exe,case,run,root,source,grid,d):
    if not isinstance(d,dict) or set(d)!={"fields","fidelity"}:raise ValueError("Only selected fields and optional fidelity accepted")
    wanted=d["fields"];fidelity=d["fidelity"];available={x["name"] for x in fields(grid)}
    if not isinstance(wanted,list) or not 1<=len(wanted)<=8 or any(not isinstance(k,str) or k not in available for k in wanted) or len(set(wanted))!=len(wanted):raise ValueError("Select 1–8 distinct current native fields")
    if fidelity is not None and (type(fidelity)is not int or not 0<=fidelity<=100):raise ValueError("Fidelity must be null or integer 0–100")
    if not exe or not Path(exe).is_file() or grid is None or not 0<grid.GetNumberOfCells()<=MAX_CELLS or meta(grid)["partitions"]!=1 or meta(grid)["ghost_cells_removed"]:
        raise ValueError("Dataset requires original single-block accepted steady run, ≤100000 cells")
    root=Path(root).resolve();source=Path(source);run=Path(run);identity=fingerprint(case,run,root,source);_source_check(source,grid.GetNumberOfCells())
    target=root/"exports"
    if target.is_symlink() or target.resolve()!=target:raise ValueError("Unsafe project export folder")
    target.mkdir(exist_ok=True)
    if shutil.disk_usage(target).free<128*1024**2:raise ValueError("Dataset export needs at least 128 MiB free disk")
    if len(list(target.glob("Arus-dataset-*.h5")))>=20:raise ValueError("Project already has 20 datasets; archive old exports before another")
    token=secrets.token_hex(12);dest=target/f"Arus-dataset-{token}.h5";env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"};created=False
    with tempfile.TemporaryDirectory(prefix="arus-dataset-") as t:
        scratch=Path(t).resolve();out=scratch/"dataset.h5";payload={"source":str(source),"file":str(out),"fields":wanted,"fidelity":fidelity}
        args=[str(Path(exe).resolve()),"call","post.dataset","--json","--quiet","--read-root",str(root),"--write-root",str(scratch),"--input","-"]
        with tempfile.TemporaryFile(dir=scratch) as stdout,tempfile.TemporaryFile(dir=scratch) as stderr:
            try:r=subprocess.run(args,input=json.dumps(payload).encode(),stdout=stdout,stderr=stderr,cwd=run,timeout=25)
            except subprocess.TimeoutExpired:raise ValueError("Native dataset timed out; original run preserved") from None
            if stdout.tell()>2*1024**2:raise ValueError("Native dataset report exceeds 2 MiB")
            stdout.seek(0);n=_envelope(stdout.read(),"post.dataset",r.returncode)
        if r.returncode:raise ValueError("Native dataset rejected: "+str(n["diagnostics"])[:1500])
        size=_regular(out,scratch,MAX_OUTPUT);info=validate_output(out,n,grid,wanted,fidelity,source,run);digest=_file_digest(out)
        if fingerprint(case,run,root,source)!=identity:raise ValueError("Selected run changed during native export")
        try:
            with dest.open("xb") as f,out.open("rb") as src:created=True;shutil.copyfileobj(src,f);f.flush();os.fsync(f.fileno())
            if _file_digest(dest)!=digest or fingerprint(case,run,root,source)!=identity:raise ValueError("Dataset changed during export; original run preserved")
        except Exception:
            if created:dest.unlink(missing_ok=True)
            raise
    return dest,{**info,"ticket":token,"relative_file":dest.relative_to(root).as_posix(),"size_bytes":size,"dataset_sha256":digest,"source_sha256":identity,"run_id":run.name,"native_tool":"post.dataset","basis":"native HDF5, selected accepted steady single-block run; original file contains local source paths; numerical sample, not validated physical data"}
