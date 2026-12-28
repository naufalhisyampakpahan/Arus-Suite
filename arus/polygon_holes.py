"""Bounded simple polygon void loops, strict nonintersection and analytic area."""
from __future__ import annotations
import math
EPS=1e-5
def edges(p):return [(a,p[(i+1)%len(p)]) for i,a in enumerate(p)]
def area(p):return abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in edges(p)))/2
def dist(p,a,b):
    dx,dy=b[0]-a[0],b[1]-a[1];den=dx*dx+dy*dy
    t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/den)) if den else 0.
    return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)
def orient(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def touch(a,b,c,d):
    if orient(a,b,c)*orient(a,b,d)<0 and orient(c,d,a)*orient(c,d,b)<0:return True
    return min(dist(a,c,d),dist(b,c,d),dist(c,a,b),dist(d,a,b))<=EPS
def inside(p,poly):
    x,y=p;hit=False
    for a,b in edges(poly):
        if dist(p,a,b)<=EPS:return False
        if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:hit=not hit
    return hit
def normalize_loop(raw):
    if not isinstance(raw,list) or not 3<=len(raw)<=20:raise ValueError("Polygon inner profile needs 3–20 vertices")
    p=[]
    for x in raw:
        if not isinstance(x,list) or len(x)!=2 or any(type(v) not in (int,float) or not -1000<=v<=1000 or not math.isfinite(v) for v in x):raise ValueError("Inner polygon coordinate outside ±1000 mm")
        p.append(list(map(float,x)))
    if len(set(map(tuple,p)))!=len(p) or any(math.dist(a,b)<=EPS for a,b in edges(p)):raise ValueError("Inner polygon has duplicate or collapsed edge")
    n=len(p)
    for i in range(n):
        a,b,c=p[i-1],p[i],p[(i+1)%n]
        if abs(orient(a,b,c))<=EPS*max(math.dist(a,b),math.dist(b,c)) and (b[0]-a[0])*(c[0]-b[0])+(b[1]-a[1])*(c[1]-b[1])<0:
            raise ValueError("Inner polygon doubles back on an adjacent edge")
    for i,(a,b) in enumerate(edges(p)):
        for j,(c,d) in enumerate(edges(p)):
            if j<=i+1 or i==0 and j==n-1:continue
            if touch(a,b,c,d):raise ValueError("Inner polygon is self-intersecting")
    if area(p)<1:raise ValueError("Inner polygon area must be at least 1 mm²")
    return p
def normalize_polygon_holes(raw,outer=None,circles=None):
    if not isinstance(raw,list) or len(raw)>8:raise ValueError("At most 8 polygon inner profiles")
    loops=[]
    for row in raw:
        p=normalize_loop(row)
        if sum(map(len,loops))+len(p)>100:raise ValueError("Maximum 100 inner polygon vertices")
        if outer:
            if outer["shape"]=="circle_extrude":
                if any(math.hypot(x-outer["cx"],y-outer["cy"])>=outer["radius"]-EPS for x,y in p):raise ValueError("Polygon inner profile must lie strictly inside outer circle")
            else:
                q=outer["points"]
                if any(not inside(v,q) for v in p) or any(touch(a,b,c,d) for a,b in edges(p) for c,d in edges(q)):
                    raise ValueError("Polygon inner profile crosses or touches outer profile")
        for other in loops:
            if any(touch(a,b,c,d) for a,b in edges(p) for c,d in edges(other)) or inside(p[0],other) or inside(other[0],p):
                raise ValueError("Inner polygon loops may not overlap, touch or nest")
        for c in circles or []:
            center=[c["x"],c["y"]]
            if inside(center,p) or any(dist(center,a,b)<=c["radius"]+EPS for a,b in edges(p)):
                raise ValueError("Polygon inner profile overlaps or touches circular hole")
        loops.append(p)
    return loops
def normalize_pending(raw):
    if not isinstance(raw,list) or len(raw)>20:raise ValueError("Incomplete inner draft supports up to 20 vertices")
    p=[]
    for x in raw:
        if not isinstance(x,list) or len(x)!=2 or any(type(v) not in (int,float) or not -1000<=v<=1000 or not math.isfinite(v) for v in x):raise ValueError("Invalid incomplete inner polygon coordinate")
        p.append(list(map(float,x)))
    return p
