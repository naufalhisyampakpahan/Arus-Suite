"""Optional CAD process orchestration and triangle preview (no CAD import here)."""
from __future__ import annotations
import importlib.util,json,os,struct,subprocess,sys
from pathlib import Path
import numpy as np
from .core import ROOT,atomic_write

def cad_python():
    return Path(os.getenv("ARUS_CAD_PYTHON",sys.executable)).expanduser().resolve()
def cad_detected():
    """Cheap dependency discovery; intentionally does not import native CAD/Gmsh."""
    try:
        # Default worker shares this Python installation: no child or CAD import at all.
        if not os.getenv("ARUS_CAD_PYTHON"):
            return all(importlib.util.find_spec(n) is not None for n in ("cadquery","gmsh"))
        p=subprocess.run([str(cad_python()),"-c","import importlib.util; print(1 if all(importlib.util.find_spec(n) is not None for n in ('cadquery','gmsh')) else 0)"],capture_output=True,text=True,timeout=8)
        return p.returncode==0 and p.stdout.strip()=="1"
    except (OSError,ImportError,ValueError,subprocess.SubprocessError):return False

def cad_available():
    """Actual heavy native initialization, still required for setup/offline verification."""
    try:
        p=subprocess.run([str(cad_python()),"-c","import cadquery,gmsh; gmsh.initialize(); gmsh.finalize(); print(1)"],capture_output=True,text=True,timeout=45)
        return p.returncode==0 and p.stdout.strip()=="1"
    except (OSError,subprocess.SubprocessError):return False
def worker_args(kind,folder,config):
    return [str(cad_python()),str(ROOT/"arus/cad_worker.py"),kind,str(folder),"--input",str(config)]
def cad_case(folder):
    text='''# Demonstration setup attached to the CAD fluid domain. Check physical assumptions.
case_format = "0.6"
[mesh]
file = "fluid.msh"
format = "gmsh"
renumber = "rcm"
[fluid]
density = 1.2
viscosity = 1.8e-5
[boundary.inlet]
type = "velocity-inlet"
normal_velocity = 0.075
[boundary.outlet]
type = "static-pressure-outlet"
pressure = 0.0
[boundary.wall]
type = "wall"
[solver]
algorithm = "simple"
tolerance = 1e-5
max_iterations = 1000
[solver.momentum]
scheme = "upwind"
relaxation = 0.6
[solver.pressure]
relaxation = 0.3
'''
    p=folder/"case.toml";atomic_write(p,text);return p
def surface_preview(folder,mode="fluid"):
    # Preserve per-face identity from the original OCC topology. STEP display is not a volume mesh.
    facefile=folder/"face-preview.json"
    if mode=="fluid" and facefile.is_file():
        data=json.loads(facefile.read_text(encoding="utf-8"))
        tags=data["face_tags"];pos=np.asarray(data["positions"],dtype=float)
        if not 0<len(tags)<=100000 or pos.size!=9*len(tags) or not np.isfinite(pos).all():raise ValueError("Malformed CAD face preview")
        pts=pos.reshape(-1,3);bounds=[z for pair in zip(pts.min(axis=0),pts.max(axis=0)) for z in pair]
        return {"positions":pos.tolist(),"face_tags":tags,"values":[.5]*len(pts),"range":[0,1],"bounds":bounds,"streamlines":[],"sampled":False,"field":None,"mode":"surface","cad":True,"solid":mode}

    if mode not in ("fluid","wall"):raise ValueError("Unknown CAD solid")
    p=folder/(mode+".stl")
    if not p.is_file():raise ValueError("This design does not have a separate wall solid")
    b=p.read_bytes()
    if len(b)<84:raise ValueError("Invalid STL")
    n=struct.unpack_from("<I",b,80)[0]
    if n<1 or n>300_000 or len(b)!=84+50*n:raise ValueError("Unsupported binary STL preview size")
    dt=np.dtype([("normal","<f4",(3,)),("xyz","<f4",(3,3)),("attribute","<u2")])
    faces=np.frombuffer(b,offset=84,count=n,dtype=dt)["xyz"].astype(float)*.001
    if not np.isfinite(faces).all():raise ValueError("Invalid STL geometry")
    pts=faces.reshape(-1,3);lo=pts.min(axis=0);hi=pts.max(axis=0)
    bounds=[z for pair in zip(lo,hi) for z in pair]
    return {"positions":pts.ravel().tolist(),"values":[.5]*len(pts),"range":[0,1],"bounds":bounds,"streamlines":[],"sampled":False,"field":None,"mode":"surface","cad":True,"solid":mode}


def import_surface(source,folder,units="mm"):
    """Normalize a user-selected STL to the viewer's documented mm convention."""
    from vtkmodules.vtkIOGeometry import vtkSTLReader,vtkSTLWriter
    from vtkmodules.vtkFiltersGeneral import vtkTransformPolyDataFilter
    from vtkmodules.vtkCommonTransforms import vtkTransform
    if units not in ("mm","cm","m"):raise ValueError("Select STL units: mm, cm, or m")
    reader=vtkSTLReader();reader.SetFileName(str(source));reader.Update();poly=reader.GetOutput()
    if not 0<poly.GetNumberOfPolys()<=300_000:raise ValueError("STL empty or too many triangles (max 300000)")
    transform=vtkTransform();scale={"mm":1,"cm":10,"m":1000}[units];transform.Scale(scale,scale,scale)
    f=vtkTransformPolyDataFilter();f.SetInputData(poly);f.SetTransform(transform);f.Update()
    writer=vtkSTLWriter();writer.SetFileName(str(folder/"fluid.stl"));writer.SetInputData(f.GetOutput());writer.SetFileTypeToBinary()
    if writer.Write()!=1:raise ValueError("Could not normalize STL")
    b=surface_preview(folder)["bounds"]
    atomic_write(folder/"cad-meta.json",json.dumps({"parameters":{"shape":"imported"},"cad_valid":False,"preview_only":True,"bounds_m":b,"volume_m3":None,"cad_units":"mm","mesh_units":"m","wall_available":False,"source":source.name,"source_units":units},indent=2))
