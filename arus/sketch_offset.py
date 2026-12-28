"""Exact mitered polygon / circular sketch offset, bounded topology-preserving edit."""
from __future__ import annotations
import copy,math
from .polygon_holes import normalize_loop,edges,area,dist,touch,inside,EPS
from .sketch_patterns import _profile
from .cad_worker import dimensions

def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def dot(a,b):return a[0]*b[0]+a[1]*b[1]
def sub(a,b):return [a[0]-b[0],a[1]-b[1]]
def add(a,b):return [a[0]+b[0],a[1]+b[1]]
def mul(a,t):return [a[0]*t,a[1]*t]
def signed_area(p):return sum(cross(a,b) for a,b in edges(p))/2
def gap(p,q):
    out=math.inf
    for a,b in edges(p):
        for c,d in edges(q):
            if touch(a,b,c,d):return 0.
            out=min(out,dist(a,c,d),dist(b,c,d),dist(c,a,b),dist(d,a,b))
    return out
def offset_polygon(points,d):
    p=normalize_loop(points);n=len(p);sign=math.copysign(1,signed_area(p));directions=[];shifted=[]
    for a,b in edges(p):
        u=mul(sub(b,a),1/math.dist(a,b));directions.append(u);shifted.append(add(a,mul([u[1],-u[0]],d*sign)))
    q=[]
    for i in range(n):
        u,v=directions[i-1],directions[i];a,b=shifted[i-1],shifted[i]
        den=cross(u,v)
        if abs(den)<math.sin(math.radians(1)):raise ValueError("Offset requires non-collinear adjacent edges (at least 1° turn)")
        point=add(a,mul(u,cross(sub(b,a),v)/den))
        if math.dist(p[i],point)>20*abs(d)+EPS:raise ValueError("Offset miter is excessively long; reduce angle sharpness")
        q.append(point)
    q=normalize_loop(q)
    if math.copysign(1,signed_area(q))!=sign or any(dot(sub(b,a),directions[i])<=EPS for i,(a,b) in enumerate(edges(q))):raise ValueError("Offset collapses or reverses an edge; reduce the distance")
    inner,outer=(p,q) if d>0 else (q,p)
    if not all(inside(a,outer) for a in inner) or gap(inner,outer)<abs(d)-max(EPS,abs(d)*1e-8):raise ValueError("Offset changes topology or breaches clearance; reduce the distance")
    if area(outer)<=area(inner):raise ValueError("Offset did not change area in requested direction")
    return q
def net_area(p):
    return (math.pi*p["radius"]**2 if p["shape"]=="circle_extrude" else area(p["points"]))-sum(math.pi*h["radius"]**2 for h in p.get("holes",[]))-sum(area(q) for q in p.get("polygon_holes",[]))
def preview(draft,distance_mm,mode):
    if mode not in ("replace","inner_loop") or type(distance_mm) not in (float,int) or not math.isfinite(distance_mm) or not .1<=abs(distance_mm)<=500:raise ValueError("Choose signed offset distance 0.1–500 mm; positive outward")
    if mode=="inner_loop" and distance_mm>0:raise ValueError("Inner offset loop needs a negative (inward) distance")
    if draft.get("corner_features") or draft.get("inner_draft"):raise ValueError("Finish pending loops; rounded corners are not supported by this offset")
    if mode=="replace" and (draft.get("constraints") or draft.get("lockWidth") or draft.get("lockHeight")):raise ValueError("Remove driving constraints and dimension locks before replacing the outline; inner-loop mode preserves them")
    source=_profile(draft);raw=copy.deepcopy(source)
    if source["shape"]=="circle_extrude":
        r=source["radius"]+distance_mm
        if not 3<=r<=500:raise ValueError("Offset circle radius must remain within 3–500 mm")
        shape={"kind":"circle","x":source["cx"],"y":source["cy"],"radius":r}
        if mode=="replace":raw["radius"]=r
        else:raw["holes"]=[*raw.get("holes",[]),{k:v for k,v in shape.items() if k!="kind"}]
    else:
        q=offset_polygon(source["points"],distance_mm);shape={"kind":"polygon","points":q}
        if mode=="replace":raw["points"]=q
        else:raw["polygon_holes"]=[*raw.get("polygon_holes",[]),q]
    result=dimensions(raw)
    return {"mode":mode,"distance_mm":distance_mm,"offset_shape":shape,"candidate_profile":result,"source_net_area_mm2":net_area(source),"net_area_mm2":net_area(result),"analytic_volume_mm3":net_area(result)*result["height"],"basis":"parallel mitered lines or concentric circle; exact containment, clearance and native profile validation; no topology repair"}
