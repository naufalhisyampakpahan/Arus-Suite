"""Bounded native OCC circular through-bore pattern on an arbitrary plane."""
from __future__ import annotations
import math,itertools
if __package__:
    from .rigid_transform import triplet
else:
    from rigid_transform import triplet

def dot(a,b):return sum(x*y for x,y in zip(a,b))
def cross(a,b):return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def unit(a,label):
    length=math.hypot(*a)
    if length<1e-8:raise ValueError(label+" must be nonzero")
    return [x/length for x in a]
def scalar(data,k,lo,hi):
    x=data[k]
    if type(x) not in (int,float) or not math.isfinite(x) or not lo<=x<=hi:raise ValueError(f"{k}: expected {lo:g}–{hi:g}")
    return float(x)

def normalize(data):
    keys={"operation","center_mm","axis_vector","radial_vector","pitch_radius_mm","hole_radius_mm","count","sweep_deg"}
    if not isinstance(data,dict) or set(data)!=keys or data["operation"]!="circular_holes":raise ValueError("Circular holes need centre, axis, start direction, pitch radius, bore radius, count and sweep")
    c=triplet(data["center_mm"],"Pattern centre",2000);n=unit(triplet(data["axis_vector"],"Hole axis",1000),"Hole axis")
    raw=triplet(data["radial_vector"],"Start radial direction",1000);d=dot(n,raw);u=unit([x-d*q for x,q in zip(raw,n)],"In-plane start direction")
    pr=scalar(data,"pitch_radius_mm",.5,1000);hr=scalar(data,"hole_radius_mm",.5,500);count=data["count"];sweep=scalar(data,"sweep_deg",-360,360)
    if type(count) is not int or not 2<=count<=24:raise ValueError("Pattern needs 2–24 holes")
    if abs(sweep)<1:raise ValueError("Sweep must be at least one degree, clockwise or counterclockwise")
    if hr>=pr:raise ValueError("Bore radius must be smaller than pitch radius")
    params={"operation":"circular_holes","center_mm":c,"axis_vector":n,"radial_vector":u,"pitch_radius_mm":pr,"hole_radius_mm":hr,"count":count,"sweep_deg":sweep}
    points=centers(params)
    if min(math.dist(a,b) for a,b in itertools.combinations(points,2))<=2*hr+1e-6:raise ValueError("Pattern holes overlap or touch; increase pitch/sweep or reduce hole radius/count")
    if max(abs(x) for p in points for x in p)>4000:raise ValueError("Pattern centres exceed workspace bounds")
    return params

def centers(p):
    c=p["center_mm"];n=p["axis_vector"];u=p["radial_vector"];v=cross(n,u);pitch=p["pitch_radius_mm"];count=p["count"];sweep=p["sweep_deg"]
    divisor=count if abs(sweep)==360 else count-1
    return [[c[i]+pitch*(math.cos(math.radians(sweep*j/divisor))*u[i]+math.sin(math.radians(sweep*j/divisor))*v[i]) for i in range(3)] for j in range(count)]

def native_pattern(solid,data):
    import cadquery as cq
    p=normalize(data);pts=centers(p);n=p["axis_vector"];r=p["hole_radius_mm"];bb=solid.BoundingBox()
    corners=itertools.product((bb.xmin,bb.xmax),(bb.ymin,bb.ymax),(bb.zmin,bb.zmax));proj=[dot(c,n) for c in corners];start=min(proj)-1;end=max(proj)+1
    f=solid;initial=solid.Volume();rows=[]
    for i,c in enumerate(pts,1):
        base=[x+(start-dot(c,n))*a for x,a in zip(c,n)];tool=cq.Solid.makeCylinder(r,end-start,cq.Vector(*base),cq.Vector(*n));before=f.Volume()
        overlap=f.intersect(tool).Volume()
        if overlap<=max(1e-5,before*1e-10):raise ValueError(f"Pattern bore {i} does not intersect solid; original preserved")
        after=f.cut(tool).clean()
        if not after.isValid() or len(after.Solids())!=1 or after.Volume()<=1e-6:raise ValueError(f"Pattern bore {i} disconnects or invalidates solid; original preserved")
        removed=before-after.Volume()
        if not math.isclose(removed,overlap,rel_tol=1e-6,abs_tol=1e-5):raise ValueError(f"Pattern bore {i} failed native intersection-volume check")
        rows.append({"number":i,"center_mm":c,"removed_mm3":removed,"intersection_mm3":overlap});f=after.Solids()[0]
    removed=sum(q["removed_mm3"] for q in rows)
    if not math.isclose(initial-f.Volume(),removed,rel_tol=1e-7,abs_tol=1e-5):raise ValueError("Pattern total removed volume mismatch")
    proof={"axis_vector":n,"radial_vector":p["radial_vector"],"holes":rows,"before_mm3":initial,"after_mm3":f.Volume(),"removed_mm3":removed,"through_projection_mm":[start,end],"minimum_center_spacing_mm":min(math.dist(a,b) for a,b in itertools.combinations(pts,2))}
    return f,{k:v for k,v in p.items() if k!="operation"},proof
