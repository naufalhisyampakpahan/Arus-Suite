"""Native OCC reflection and optional connected mirror union."""
from __future__ import annotations
import math
if __package__:
    from .rigid_transform import triplet
else:
    from rigid_transform import triplet

def normalize(data):
    if not isinstance(data,dict) or set(data)!={"operation","normal","point_mm","mode"} or data["operation"]!="mirror" or data["mode"] not in ("replace","join"):raise ValueError("Mirror needs a plane normal, point in mm and replace/join mode")
    n=triplet(data["normal"],"Mirror plane normal",1000);length=math.hypot(*n)
    if length<1e-8:raise ValueError("Mirror plane normal must not be zero")
    return {"operation":"mirror","mode":data["mode"],"normal":[x/length for x in n],"point_mm":triplet(data["point_mm"],"Mirror plane point",2000)}

def reflect(point,params):
    a=params["point_mm"];n=params["normal"];d=sum((x-y)*q for x,y,q in zip(point,a,n));return [x-2*d*q for x,q in zip(point,n)]

def native_mirror(solid,data):
    params=normalize(data);base=solid.Volume();area=solid.Area();center=list(solid.Center().toTuple());target=reflect(center,params)
    mirror=solid.mirror(tuple(params["normal"]),tuple(params["point_mm"]));actual=list(mirror.Center().toTuple())
    close=lambda a,b:math.isclose(a,b,rel_tol=1e-7,abs_tol=1e-5)
    if not mirror.isValid() or len(mirror.Solids())!=1 or not close(mirror.Volume(),base) or not close(mirror.Area(),area) or math.dist(actual,target)>1e-5:
        raise ValueError("Native mirror failed independent centroid, surface area or volume verification")
    proof={"mode":params["mode"],"original_center_mm":center,"expected_mirror_center_mm":target,"actual_mirror_center_mm":actual,"original_area_mm2":area,"mirror_area_mm2":mirror.Area(),"original_volume_mm3":base,"mirror_volume_mm3":mirror.Volume()}
    result=mirror
    if params["mode"]=="join":
        overlap=solid.intersect(mirror).Volume()
        result=solid.fuse(mirror).clean()
        union=base+mirror.Volume()-overlap
        if not result.isValid() or len(result.Solids())!=1:raise ValueError("Mirror copy does not create one connected solid; move the plane or use Replace. Original preserved.")
        if overlap<0 or overlap>base+max(1e-5,base*1e-7) or not close(result.Volume(),union):raise ValueError("Mirror union failed native inclusion-exclusion volume check")
        if result.Volume()<=base+max(1e-5,base*1e-7):raise ValueError("Mirror copy adds no volume; move plane or use Replace. Original preserved.")
        proof.update(overlap_mm3=overlap,expected_union_mm3=union,actual_union_mm3=result.Volume())
    bounds=result.BoundingBox()
    if max(abs(x) for x in (bounds.xmin,bounds.xmax,bounds.ymin,bounds.ymax,bounds.zmin,bounds.zmax))>5000:raise ValueError("Mirrored solid exceeds ±5000 mm workspace bounds")
    return result,{k:v for k,v in params.items() if k!="operation"},proof
