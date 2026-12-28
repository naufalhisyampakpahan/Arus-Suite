"""Read-only, bounded rectangular/radial pattern for actual inner CAD profiles."""
from __future__ import annotations
import copy,hashlib,json,math
from .cad_worker import dimensions
from .polygon_holes import area

def num(v,label,lo,hi):
    if type(v) not in (int,float) or not lo<=v<=hi or not math.isfinite(v):raise ValueError(f"{label}: expected {lo}..{hi}")
    return float(v)
def _profile(d):
    if not d.get("closed") or d.get("inner_draft"):raise ValueError("Close or cancel pending inner loop before pattern")
    common={"height":d["height"],"plane":d.get("plane","XY"),"offset":d.get("offset",0),"holes":d.get("holes",[]),"polygon_holes":d.get("polygon_holes",[])}
    if d["mode"]=="circle":
        if d["center"] is None:raise ValueError("Close the outer circle first")
        return dimensions({"shape":"circle_extrude","cx":d["center"][0],"cy":d["center"][1],"radius":d["radius"],**common})
    if d["mode"]=="rectangle":
        if len(d["points"])!=2:raise ValueError("Rectangle needs two corners")
        (x,y),(u,v)=d["points"];points=[[x,y],[u,y],[u,v],[x,v]]
    else:points=d["points"]
    return dimensions({"shape":"extrude","points":points,**common})
def preview(draft,selection,pattern):
    source=_profile(draft)
    if not isinstance(selection,dict) or set(selection)!={"kind","index"} or selection["kind"] not in ("circle","polygon") or type(selection["index"]) is not int:
        raise ValueError("Select a circular hole or polygon loop by index")
    kind=selection["kind"];idx=selection["index"];key="holes" if kind=="circle" else "polygon_holes"
    existing=source.get(key,[])
    if not 0<=idx<len(existing):raise ValueError("Selected inner profile does not exist")
    seed=existing[idx];transforms=[]
    if not isinstance(pattern,dict) or pattern.get("kind") not in ("grid","radial"):raise ValueError("Choose rectangular grid or radial pattern")
    if pattern["kind"]=="grid":
        if set(pattern)!={"kind","cols","rows","pitch_u_mm","pitch_v_mm"}:raise ValueError("Grid requires columns, rows and U/V pitch")
        cols,rows=pattern["cols"],pattern["rows"]
        if type(cols)is not int or type(rows)is not int or not 1<=cols<=4 or not 1<=rows<=4 or cols*rows<2:raise ValueError("Grid 1–4 rows/columns and at least 2 instances")
        u=num(pattern["pitch_u_mm"],"U pitch",-1000,1000);v=num(pattern["pitch_v_mm"],"V pitch",-1000,1000)
        if cols>1 and abs(u)<.001 or rows>1 and abs(v)<.001:raise ValueError("Nonzero pitch is required along repeated axes")
        transforms=[("translate",i*u,j*v) for j in range(rows) for i in range(cols) if i or j]
    else:
        if set(pattern)!={"kind","count","center_u_mm","center_v_mm","step_deg"}:raise ValueError("Radial requires count, pivot U/V, angle step")
        count=pattern["count"]
        if type(count)is not int or not 2<=count<=8:raise ValueError("Radial pattern requires 2–8 instances")
        cu=num(pattern["center_u_mm"],"Pivot U",-1000,1000);cv=num(pattern["center_v_mm"],"Pivot V",-1000,1000);step=num(pattern["step_deg"],"Angle step",-359,359)
        if abs(step)<1 or abs(step)*(count-1)>=360-1e-8:raise ValueError("Radial angles must be distinct with a total span below 360°")
        transforms=[("rotate",cu,cv,math.radians(step*i)) for i in range(1,count)]
    def point(p,t):
        if t[0]=="translate":return [p[0]+t[1],p[1]+t[2]]
        _,u,v,a=t;dx=p[0]-u;dy=p[1]-v
        return [u+dx*math.cos(a)-dy*math.sin(a),v+dx*math.sin(a)+dy*math.cos(a)]
    clones=[]
    for t in transforms:
        if kind=="circle":
            x,y=point([seed["x"],seed["y"]],t);clones.append({"x":x,"y":y,"radius":seed["radius"]})
        else:clones.append([point(p,t) for p in seed])
    raw=copy.deepcopy(source);raw[key]=existing+clones
    candidate=dimensions(raw) # independent geometry validation incl overlap with any other holes
    outer_area=math.pi*candidate["radius"]**2 if candidate["shape"]=="circle_extrude" else area(candidate["points"])
    hole_area=sum(math.pi*h["radius"]**2 for h in candidate.get("holes",[]))+sum(area(p) for p in candidate.get("polygon_holes",[]))
    if outer_area-hole_area<=0:raise ValueError("Pattern removes entire profile")
    return {"selection":selection,"pattern":pattern,"new_instances":len(clones),"clones":clones,"candidate_profile":candidate,"net_area_mm2":outer_area-hole_area,"analytical_volume_mm3":(outer_area-hole_area)*candidate["height"],"source_sha256":hashlib.sha256(json.dumps(source,sort_keys=True,separators=(",",":")).encode()).hexdigest(),"basis":"read-only sketch preview and strict analytic validation; actual OCC extrusion required to verify native solid"}
