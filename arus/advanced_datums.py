"""Strict, bounded requested geometries for original steady native post.datums."""
from __future__ import annotations
import math
from .native_datums import _measure

def cross(a,b):
    return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
def dot(a,b):return sum(x*y for x,y in zip(a,b))
def norm(v):
    m=math.hypot(*v)
    if not math.isfinite(m) or m<1e-12:raise ValueError("Direction vector must have nonzero length")
    return [x/m for x in v]
def vec(v):
    if not isinstance(v,list) or len(v)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) or abs(x)>1e9 for x in v):raise ValueError("Expected three finite numeric coordinates/components")
    return [float(x) for x in v]
def positive(v):
    if type(v) not in (int,float) or not math.isfinite(v) or not 0<v<=1e9:raise ValueError("Size must be positive and finite")
    return float(v)
def normalize(data,bounds,boundaries):
    if not isinstance(data,dict) or set(data)!={"datums"} or not isinstance(data["datums"],list) or not 1<=len(data["datums"])<=4:raise ValueError("Select 1–4 advanced datum geometries")
    if len(bounds)!=6 or any(not math.isfinite(x) for x in bounds) or any(bounds[i]>=bounds[i+1] for i in (0,2,4)):raise ValueError("No valid native 3D bounds")
    lo=list(bounds[::2]);hi=list(bounds[1::2]);tol=max(hi[i]-lo[i] for i in range(3))*1e-10
    def fits(low,high):
        if any(low[i]<lo[i]-tol or high[i]>hi[i]+tol for i in range(3)):raise ValueError("Requested geometry lies outside native domain bounding box")
    def extent(p,e):
        fits([p[i]-e[i] for i in range(3)],[p[i]+e[i] for i in range(3)])
    out=[]
    keys={"plane":{"point","normal"},"disc":{"point","normal","radius"},"rectangle":{"point","normal","up","width","height"},"boundary":{"boundary"},"box":{"lower","upper"},"cylinder":{"start","end","radius"}}
    for j,d in enumerate(data["datums"],1):
        if not isinstance(d,dict) or not isinstance(d.get("shape"),str) or d["shape"] not in keys or set(d)!=(keys[d["shape"]]|{"shape"}):raise ValueError(f"Datum {j}: invalid shape or unsupported parameters")
        shape=d["shape"];p={"name":f"arus_advanced_{j}","shape":shape};native={"type":shape if shape not in ("disc","rectangle") else "plane"};nominal=None
        if shape in ("plane","disc","rectangle"):
            center=vec(d["point"]);n=norm(vec(d["normal"]));extent(center,[0,0,0]);native.update(point=center,normal=n,snap="cut")
            if shape=="disc":
                r=positive(d["radius"]);extent(center,[r*math.sqrt(max(0,1-n[i]**2)) for i in range(3)]);native.update(radius=r);nominal={"area_m2":math.pi*r*r}
            elif shape=="rectangle":
                up=vec(d["up"]);projection=dot(n,up);up=norm([up[i]-projection*n[i] for i in range(3)]);right=norm(cross(up,n));width=positive(d["width"]);height=positive(d["height"])
                extent(center,[abs(right[i])*width/2+abs(up[i])*height/2 for i in range(3)]);native.update(up=up,width=width,height=height);nominal={"area_m2":width*height}
        elif shape=="boundary":
            b=d["boundary"]
            if not isinstance(b,str) or b not in boundaries:raise ValueError("Boundary name must be in the selected native result")
            native.update(boundary=b)
        elif shape=="box":
            a=vec(d["lower"]);b=vec(d["upper"])
            if any(a[i]>=b[i] for i in range(3)):raise ValueError("Box upper coordinates must exceed lower coordinates")
            fits(a,b);native.update(lower=a,upper=b);nominal={"volume_m3":math.prod(b[i]-a[i] for i in range(3))}
        elif shape=="cylinder":
            a=vec(d["start"]);b=vec(d["end"]);delta=[b[i]-a[i] for i in range(3)];n=norm(delta);r=positive(d["radius"]);e=[r*math.sqrt(max(0,1-n[i]**2)) for i in range(3)]
            fits([min(a[i],b[i])-e[i] for i in range(3)],[max(a[i],b[i])+e[i] for i in range(3)])
            native.update(start=a,end=b,radius=r);nominal={"volume_m3":math.pi*r*r*math.hypot(*delta)}
        p.update({k:v for k,v in native.items() if k!="type"});p["nominal"]=nominal
        out.append((p,native))
    return out

def measure(exe,case,run,root,grid,data,boundaries):
    return _measure(exe,case,run,root,normalize(data,grid.GetBounds(),boundaries))
