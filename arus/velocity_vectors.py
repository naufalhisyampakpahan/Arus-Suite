"""Deterministic bounded arrows from actual cell velocity vectors (not invented flow)."""
from __future__ import annotations
import math
import numpy as np
from vtkmodules.util.numpy_support import vtk_to_numpy
from vtkmodules.vtkCommonDataModel import vtkPlane
from vtkmodules.vtkFiltersCore import vtkCutter,vtkCellCenters
from vtkmodules.vtkFiltersGeometry import vtkDataSetSurfaceFilter
MAX_CANDIDATES=400000
def config(d):
    if not isinstance(d,dict) or set(d)!={"scope","limit","scale","length_mode"} or d["scope"] not in ("display","volume") or d["length_mode"] not in ("magnitude","direction"):
        raise ValueError("Choose display/volume and magnitude/direction vector options")
    if type(d["limit"]) is not int or not 1<=d["limit"]<=900 or type(d["scale"]) not in (int,float) or not math.isfinite(d["scale"]) or not .25<=d["scale"]<=3:
        raise ValueError("Vector sample limit 1–900; display scale .25–3")
    return d
def sampled_vectors(g,mode,axis,position,options,display=None):
    d=config(options)
    if mode not in ("slice","surface","wire") or axis not in ("x","y","z") or type(position) not in (int,float) or not math.isfinite(position) or not 0<=position<=1:
        raise ValueError("Invalid vector sampling view")
    if g is None or not g.GetCellData().GetArray("velocity"):raise ValueError("Actual native velocity vector is unavailable")
    bounds=np.asarray(g.GetBounds(),dtype=float).reshape(3,2);di=float(np.linalg.norm(bounds[:,1]-bounds[:,0]))
    if not math.isfinite(di) or di<=0:raise ValueError("Invalid native domain bounds")
    scope="volume" if d["scope"]=="volume" else "slice" if mode=="slice" else "surface"
    if scope=="volume":source=g
    else:
        if display is None:
            if scope=="slice":
                k="xyz".index(axis);origin=bounds.mean(axis=1);origin[k]=bounds[k,0]+position*(bounds[k,1]-bounds[k,0]);plane=vtkPlane();plane.SetOrigin(*origin);normal=[0,0,0];normal[k]=1;plane.SetNormal(*normal);f=vtkCutter();f.SetCutFunction(plane)
            else:f=vtkDataSetSurfaceFilter()
            f.SetInputData(g);f.Update();source=f.GetOutput()
        else:source=display
    n=source.GetNumberOfCells()
    if n>MAX_CANDIDATES:raise ValueError("Vector candidate count exceeds lightweight 400000 limit; choose slice or smaller mesh")
    basis={"volume":"native cell centre","slice":"native cut-cell polygon centre with containing cell vector","surface":"native exterior face centre with adjacent cell vector"}[scope]
    out={"scope":scope,"candidate_count":n,"zero_count":0,"invalid_count":0,"sample_count":0,"speed_range_m_s":None,"max_display_length_m":di*.04*d["scale"],"length_mode":d["length_mode"],"basis":basis,"rows":[]}
    if n==0:return out
    arr=source.GetCellData().GetArray("velocity")
    if not arr or arr.GetNumberOfComponents()!=3 or arr.GetNumberOfTuples()!=n:raise ValueError("Native velocity vector is missing from selected sampling geometry")
    cc=vtkCellCenters();cc.SetInputData(source);cc.CopyArraysOff();cc.Update();centres=cc.GetOutput()
    if centres.GetNumberOfPoints()!=n:raise ValueError("Native vector centres differ from sampled geometry")
    p=vtk_to_numpy(centres.GetPoints().GetData());v=vtk_to_numpy(arr)
    with np.errstate(over="ignore",invalid="ignore"):speed=np.hypot(np.hypot(v[:,0],v[:,1]),v[:,2])
    finite=np.isfinite(p).all(axis=1)&np.isfinite(v).all(axis=1)&np.isfinite(speed)
    nonzero=finite&(speed>0);valid=np.flatnonzero(nonzero)
    out["invalid_count"]=int((~finite).sum());out["zero_count"]=int((finite&~nonzero).sum())
    if finite.any():out["speed_range_m_s"]=[float(speed[finite].min()),float(speed[finite].max())]
    if not len(valid):return out
    max_speed=float(speed[valid].max());selected=valid[np.linspace(0,len(valid)-1,min(d["limit"],len(valid)),dtype=int)]
    rows=[]
    for i in selected:
        length=out["max_display_length_m"]*(float(speed[i])/max_speed if d["length_mode"]=="magnitude" else 1.)
        rows.append({"origin_m":p[i].astype(float).tolist(),"velocity_m_s":v[i].astype(float).tolist(),"speed_m_s":float(speed[i]),"display_length_m":length})
    out["rows"]=rows;out["sample_count"]=len(rows);return out
