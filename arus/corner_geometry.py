"""Exact line/circular-arc outer polygon corners and independent Green area."""
from __future__ import annotations
import math
if __package__:
    from .polygon_holes import normalize_loop,touch,EPS
else:
    from polygon_holes import normalize_loop,touch,EPS
def cross(a,b):return a[0]*b[1]-a[1]*b[0]
def sub(a,b):return [a[0]-b[0],a[1]-b[1]]
def dot(a,b):return a[0]*b[0]+a[1]*b[1]
def normalize_features(points,features):
    if not isinstance(features,list) or len(features)>12:raise ValueError("At most 12 corner features")
    n=len(points);out=[];seen=set()
    for f in features:
        if not isinstance(f,dict) or set(f)!={"vertex","kind","size_mm"} or type(f["vertex"]) is not int or not 0<=f["vertex"]<n or f["vertex"] in seen or f["kind"] not in ("fillet","chamfer") or type(f["size_mm"]) not in (int,float) or not .5<=f["size_mm"]<=500 or not math.isfinite(f["size_mm"]):
            raise ValueError("Choose distinct corner, fillet/chamfer size 0.5–500 mm")
        seen.add(f["vertex"]);out.append({"vertex":f["vertex"],"kind":f["kind"],"size_mm":float(f["size_mm"])})
    return sorted(out,key=lambda f:f["vertex"])
def on_arc(p,a):
    v=sub(p,a["center"]);s=sub(a["start"],a["center"]);r=a["radius"]
    if abs(math.hypot(*v)-r)>EPS:return False
    ang=math.atan2(cross(s,v),dot(s,v));tol=EPS/r
    if abs(ang)<=tol:return True
    delta=(ang if a["sweep"]>0 else -ang)%(2*math.pi)
    return delta<=abs(a["sweep"])+tol
def line_arc(l,a):
    p=l["start"];d=sub(l["end"],p);q=sub(a["center"],p);den=dot(d,d);t=dot(q,d)/den
    m=[p[i]+t*d[i] for i in (0,1)];h=a["radius"]**2-dot(sub(m,a["center"]),sub(m,a["center"]))
    if h<-EPS*a["radius"]:return False
    dt=math.sqrt(max(0,h)/den);te=EPS/math.sqrt(den)
    return any(-te<=u<=1+te and on_arc([p[i]+u*d[i] for i in (0,1)],a) for u in (t-dt,t+dt))
def arc_arc(a,b):
    delta=sub(b["center"],a["center"]);d=math.hypot(*delta);r,s=a["radius"],b["radius"]
    if d<=EPS:
        return abs(r-s)<=EPS and (any(on_arc(p,a) for p in (b["start"],b["end"])) or any(on_arc(p,b) for p in (a["start"],a["end"])))
    if d>r+s+EPS or d<abs(r-s)-EPS:return False
    x=(r*r-s*s+d*d)/(2*d);h=r*r-x*x
    if h<-EPS*max(r,s):return False
    y=math.sqrt(max(0,h));u=[v/d for v in delta];q=[a["center"][i]+x*u[i] for i in (0,1)]
    return any(on_arc(p,a) and on_arc(p,b) for p in ([q[0]-y*u[1],q[1]+y*u[0]],[q[0]+y*u[1],q[1]-y*u[0]]))
def intersect(a,b):
    if a["kind"]==b["kind"]=="line":return touch(a["start"],a["end"],b["start"],b["end"])
    if a["kind"]==b["kind"]=="arc":return arc_arc(a,b)
    return line_arc(a,b) if a["kind"]=="line" else line_arc(b,a)

def corner_profile(points,features):
    pts=normalize_loop(points);n=len(pts);features=normalize_features(pts,features)
    fby={f["vertex"]:f for f in features};rows=[]
    for i,b in enumerate(pts):
        f=fby.get(i)
        if f is None:rows.append({"p":b,"q":b,"t":0.});continue
        a,c=pts[i-1],pts[(i+1)%n];u=[v/math.dist(a,b) for v in sub(a,b)];v=[x/math.dist(c,b) for x in sub(c,b)]
        theta=math.acos(max(-1.,min(1.,dot(u,v))))
        if not math.radians(1)<theta<math.radians(179):raise ValueError(f"Corner {i+1}: angle is too close to straight or collapsed")
        size=f["size_mm"];t=size/math.tan(theta/2) if f["kind"]=="fillet" else size
        p=[b[k]+t*u[k] for k in (0,1)];q=[b[k]+t*v[k] for k in (0,1)];row={"p":p,"q":q,"t":t}
        if f["kind"]=="fillet":
            bis=[u[k]+v[k] for k in (0,1)];norm=math.hypot(*bis)
            o=[b[k]+bis[k]/norm*size/math.sin(theta/2) for k in (0,1)]
            mid=[o[k]+size*(b[k]-o[k])/math.dist(b,o) for k in (0,1)]
            sweep=math.copysign(math.pi-theta,cross([-u[0],-u[1]],v));row.update(center=o,mid=mid,radius=size,sweep=sweep)
        rows.append(row)
    for i,r in enumerate(rows):
        if r["t"]+rows[(i+1)%n]["t"]>=math.dist(pts[i],pts[(i+1)%n])-EPS:raise ValueError(f"Corner features overlap along edge {i+1}")
    segments=[];current=rows[0]["q"];start=current
    for j in range(1,n+1):
        i=j%n;r=rows[i];p,q=r["p"],r["q"]
        segments.append({"kind":"line","start":current,"end":p})
        if r["t"]:
            if "mid" in r:segments.append({"kind":"arc","start":p,"end":q,"center":r["center"],"mid":r["mid"],"radius":r["radius"],"sweep":r["sweep"]})
            else:segments.append({"kind":"line","start":p,"end":q})
        current=q
    if any(math.dist(s["start"],s["end"])<=EPS for s in segments):raise ValueError("Rounded corner produces collapsed edge")
    # Exact line/arc intersections between nonadjacent segments.
    for i,a in enumerate(segments):
        for j in range(i+2,len(segments)):
            if i==0 and j==len(segments)-1:continue
            if intersect(a,segments[j]):raise ValueError("Rounded or chamfered profile intersects another segment")
    signed=perimeter=0.
    for s in segments:
        if s["kind"]=="line":signed+=cross(s["start"],s["end"])/2;perimeter+=math.dist(s["start"],s["end"])
        else:signed+=(cross(s["center"],sub(s["end"],s["start"]))+s["radius"]**2*s["sweep"])/2;perimeter+=s["radius"]*abs(s["sweep"])
    if not math.isfinite(signed) or abs(signed)<25:raise ValueError("Rounded profile area too small")
    return {"points":pts,"corner_features":features,"start":start,"segments":segments,"area_mm2":abs(signed),"perimeter_mm":perimeter}
