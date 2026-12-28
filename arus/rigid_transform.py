"""Bounded rigid transformations, with independently checked centroid and invariants."""
from __future__ import annotations
import math

def triplet(raw,label,limit):
    if not isinstance(raw,(list,tuple)) or len(raw)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>limit for x in raw):raise ValueError(f"{label} requires three finite coordinates within ±{limit:g}")
    return [float(x) for x in raw]

def normalize(data):
    op=data.get("operation")
    if op=="translate":
        if set(data)!={"operation","offset_mm"}:raise ValueError("Translation requires only an XYZ offset in mm")
        offset=triplet(data["offset_mm"],"Translation",2000)
        if math.hypot(*offset)<1e-6:raise ValueError("Translation must move the solid by at least 0.000001 mm")
        return {"operation":op,"offset_mm":offset}
    if op=="rotate":
        if set(data)!={"operation","axis_vector","pivot_mm","angle_deg"}:raise ValueError("Rotation requires axis, pivot (mm), and signed angle (degrees)")
        axis=triplet(data["axis_vector"],"Rotation axis",1000);norm=math.hypot(*axis)
        if norm<1e-8:raise ValueError("Rotation axis must not be zero")
        pivot=triplet(data["pivot_mm"],"Rotation pivot",2000);angle=data["angle_deg"]
        if type(angle) not in (int,float) or not math.isfinite(angle) or not 1e-5<=abs(angle)<=359.99999:raise ValueError("Rotation angle must be nonzero and less than 360 degrees in magnitude")
        return {"operation":op,"axis_vector":[x/norm for x in axis],"pivot_mm":pivot,"angle_deg":float(angle)}
    raise ValueError("Unsupported rigid transformation")

def transform_point(point,params):
    if params["operation"]=="translate":return [x+d for x,d in zip(point,params["offset_mm"])]
    pivot=params["pivot_mm"];axis=params["axis_vector"];a,b,c=axis;x,y,z=[v-p for v,p in zip(point,pivot)]
    dot=x*a+y*b+z*c;cross=(b*z-c*y,c*x-a*z,a*y-b*x);theta=math.radians(params["angle_deg"]);co=math.cos(theta);si=math.sin(theta)
    return [p+u*co+v*si+k*dot*(1-co) for p,u,v,k in zip(pivot,(x,y,z),cross,axis)]

def native_rigid(solid,data):
    params=normalize(data);before=solid.Volume();area=solid.Area();center=list(solid.Center().toTuple());target=transform_point(center,params)
    if params["operation"]=="translate":result=solid.translate(tuple(params["offset_mm"]))
    else:
        pivot=params["pivot_mm"];end=[a+b for a,b in zip(pivot,params["axis_vector"])]
        result=solid.rotate(tuple(pivot),tuple(end),params["angle_deg"])
    actual=list(result.Center().toTuple());bounds=result.BoundingBox()
    if not result.isValid() or len(result.Solids())!=1 or not math.isclose(result.Volume(),before,rel_tol=1e-7,abs_tol=1e-5) or not math.isclose(result.Area(),area,rel_tol=1e-7,abs_tol=1e-5) or math.dist(actual,target)>1e-5:raise ValueError("Rigid operation failed independent centroid, area or volume verification")
    if max(abs(x) for x in (bounds.xmin,bounds.xmax,bounds.ymin,bounds.ymax,bounds.zmin,bounds.zmax))>5000:raise ValueError("Transformed solid exceeds ±5000 mm workspace bounds")
    return result,{k:v for k,v in params.items() if k!="operation"},{"before_center_mm":center,"expected_center_mm":target,"after_center_mm":actual,"before_area_mm2":area,"after_area_mm2":result.Area(),"volume_relative_error":abs(result.Volume()-before)/before}
