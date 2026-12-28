"""Exact native cell hotspot connectivity; full shared faces, bounded single-block mesh."""
from __future__ import annotations
import math
import numpy as np
from vtk.util.numpy_support import vtk_to_numpy
from .mesh_tools import quality_selection
from .viewer import meta

MAX_CELLS=100000
MAX_SELECTED=25000
def clusters(grid,data):
    if not isinstance(data,dict) or set(data)!={"field","operator","threshold","limit"} or type(data["limit"]) is not int or not 1<=data["limit"]<=20:raise ValueError("Choose native cell criterion and 1–20 listed hotspots")
    info=meta(grid);total=info["cells"]
    if not 0<total<=MAX_CELLS or info["partitions"]!=1 or info["ghost_cells_removed"] or grid.GetCell(0).GetCellDimension()!=3:raise ValueError("Hotspots require a matching single-block 3D native mesh of at most 100,000 cells without ghosts")
    ids,stats=quality_selection(grid,{k:data[k] for k in ("field","operator","threshold")})
    n=len(ids)
    if n>MAX_SELECTED:raise ValueError("More than 25,000 matching cells; tighten threshold for lightweight hotspot grouping")
    values=vtk_to_numpy(grid.GetCellData().GetArray(stats["field"]))
    va=grid.GetCellData().GetArray("volume")
    if not va or va.GetNumberOfComponents()!=1 or va.GetNumberOfTuples()!=total:raise ValueError("Native cell volume array required")
    volumes=vtk_to_numpy(va)
    if not np.isfinite(volumes[ids]).all():raise ValueError("Selected native cell volumes contain nonfinite values")
    if any(grid.GetCellType(int(i)) not in (10,11,12,13,14) for i in ids):raise ValueError("Hotspots currently support linear tetra, voxel, hex, wedge and pyramid cells only")
    if not n:return {**stats,"component_count":0,"listed":[],"omitted_components":0,"omitted_cells":0,"signed_volume_m3":0.,"absolute_volume_m3":0.,"definition":"selected native cells connected through full identical faces, no interpolation"}
    parents=list(range(n));ranks=[0]*n;faces={};bounds=np.empty((n,6),dtype=float)
    def find(a):
        while parents[a]!=a:
            parents[a]=parents[parents[a]];a=parents[a]
        return a
    def union(a,b):
        a=find(a);b=find(b)
        if a==b:return
        if ranks[a]<ranks[b]:a,b=b,a
        parents[b]=a
        if ranks[a]==ranks[b]:ranks[a]+=1
    for j,i in enumerate(ids):
        c=grid.GetCell(int(i));nf=c.GetNumberOfFaces()
        if c.GetCellDimension()!=3 or nf<4 or nf>6:raise ValueError("Native selected cell has unsupported face topology")
        bounds[j]=c.GetBounds()
        for f in range(nf):
            z=c.GetFace(f);points=z.GetPointIds();key=tuple(sorted(points.GetId(k) for k in range(points.GetNumberOfIds())))
            if len(key) not in (3,4) or len(set(key))!=len(key):raise ValueError("Native selected cell face is invalid")
            if key in faces:
                prior=faces[key]
                if prior is None:raise ValueError("Selected cells have nonmanifold full-face adjacency")
                union(j,prior);faces[key]=None
            else:faces[key]=j
    if not np.isfinite(bounds).all():raise ValueError("Selected cell bounds nonfinite")
    groups={}
    for j in range(n):groups.setdefault(find(j),[]).append(j)
    ordered=sorted(groups.values(),key=lambda g:(-len(g),int(ids[g[0]])))
    listed=[]
    for members in ordered[:data["limit"]]:
        pos=np.asarray(members,dtype=np.int64);ix=ids[pos];b=bounds[pos];v=volumes[ix];q=values[ix]
        box=[float(b[:,k].min() if k%2==0 else b[:,k].max()) for k in range(6)]
        listed.append({"component_id":int(ix.min()),"cells":len(ix),"fraction_of_selected":len(ix)/n,"bounds_m":box,"field_min":float(q.min()),"field_mean":float(q.mean()),"field_max":float(q.max()),"signed_volume_m3":float(v.sum()),"absolute_volume_m3":float(np.abs(v).sum()),"sample_cell_ids":[int(x) for x in ix[:8]]})
    return {**stats,"component_count":len(ordered),"listed":listed,"omitted_components":max(0,len(ordered)-data["limit"]),"omitted_cells":sum(len(x) for x in ordered[data["limit"]:]),"signed_volume_m3":float(volumes[ids].sum()),"absolute_volume_m3":float(np.abs(volumes[ids]).sum()),"definition":"selected native cells connected through full identical faces, no interpolation"}
