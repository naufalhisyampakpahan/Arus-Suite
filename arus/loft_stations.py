"""Exact parallel-section ruled fluid loft; independent station-volume check."""
from __future__ import annotations
import math

def _number(v,name,lo,hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f"{name}: expected {lo}..{hi} mm")
    return float(v)
def normalize_loft(data,draft=False):
    if not isinstance(data,dict) or set(data)-{"shape"}!={"profile_type","plane","stations"}:raise ValueError("Loft requires profile_type, plane and stations")
    typ=data["profile_type"];plane=data["plane"]
    if typ not in ("circle","rectangle","ellipse","mixed") or plane not in ("XY","YZ","XZ"):raise ValueError("Choose circle/rectangle/ellipse/mixed and XY/YZ/XZ")
    rows=data["stations"]
    if not isinstance(rows,list) or not (0 if draft else 2)<=len(rows)<=8:raise ValueError("Loft requires 2–8 stations" if not draft else "Loft draft supports up to 8 stations")
    out=[]
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict):raise ValueError(f"Station {i}: invalid profile")
        kind=row.get("profile_type") if typ=="mixed" else typ
        if kind not in ("circle","rectangle","ellipse"):raise ValueError(f"Station {i}: choose circle, ellipse or rectangle")
        dims=("radius_mm",) if kind=="circle" else ("radius_u_mm","radius_v_mm") if kind=="ellipse" else ("width_mm","depth_mm")
        keys={"z_mm","cx_mm","cy_mm",*dims}|({"profile_type"} if typ=="mixed" else set())
        if set(row)!=keys:raise ValueError(f"Station {i}: invalid fields for {kind}")
        p={k:_number(row[k],f"Station {i} {k}",-1000,1000) for k in ("z_mm","cx_mm","cy_mm")}
        p.update({k:_number(row[k],f"Station {i} {k}",5 if kind=="rectangle" else 3,1000 if kind=="rectangle" else 500) for k in dims})
        radii=[p['radius_mm']]*2 if kind=='circle' else [p['radius_u_mm'],p['radius_v_mm']] if kind=='ellipse' else [p['width_mm']/2,p['depth_mm']/2]
        if not draft and any(abs(p[k])+r>1000 for k,r in zip(("cx_mm","cy_mm"),radii)):raise ValueError(f"Station {i}: profile exceeds ±1000 mm workplane bounds")
        if not draft and out and p["z_mm"]-out[-1]["z_mm"]<1:raise ValueError(f"Station {i}: axial coordinate must increase at least 1 mm")
        if typ=="mixed":p["profile_type"]=kind
        out.append(p)
    return {"shape":"loft_stations","profile_type":typ,"plane":plane,"stations":out}
def axes(row,kind):
    return (row["radius_mm"],row["radius_mm"]) if kind=="circle" else (row["radius_u_mm"],row["radius_v_mm"])

def loft_volume(data):
    p=normalize_loft(data);typ=p['profile_type'];rows=p['stations'];volume=0.
    for a,b in zip(rows,rows[1:]):
        h=b['z_mm']-a['z_mm']
        k0,k1=a.get("profile_type",typ),b.get("profile_type",typ)
        if k0!="rectangle" and k1!="rectangle":
            u0,v0=axes(a,k0);u1,v1=axes(b,k1)
            volume+=math.pi*h*((u0*v0+u1*v1)/3+(u0*v1+v0*u1)/6)
        elif k0==k1=="rectangle":
            w,d=a['width_mm'],a['depth_mm'];dw,dd=b['width_mm']-w,b['depth_mm']-d;volume+=h*(w*d+(w*dd+d*dw)/2+dw*dd/3)
        else:
            # Corresponding quarter arcs and rectangle edges are ruled linearly.
            # Green's theorem cross-term for U,V semiaxes and W,D
            # rectangular dimensions is 4sqrt(2)*(v*w+u*d)/pi.
            c,rect,kind=(a,b,k0) if k0!="rectangle" else (b,a,k1)
            u,v=axes(c,kind);w,d=rect["width_mm"],rect["depth_mm"]
            cross=4*math.sqrt(2)*(v*w+u*d)/math.pi
            volume+=h*((math.pi*u*v+w*d)/3+cross/6)
    return p,volume

def make_loft(data):
    import cadquery as cq
    p,exact=loft_volume(data);typ=p['profile_type'];plane=p['plane'];V=cq.Vector
    def v(z,x,y):return V(x,y,z) if plane=='XY' else V(z,x,y) if plane=='YZ' else V(x,-z,y)
    normal=V(0,0,1) if plane=='XY' else V(1,0,0) if plane=='YZ' else V(0,-1,0)
    xdir=V(1,0,0) if plane in ("XY","XZ") else V(0,1,0)
    explicit=typ=="ellipse" or any(row.get("profile_type")=="ellipse" for row in p["stations"])
    wires=[];caps=[]
    for row in p['stations']:
        z,x,y=row['z_mm'],row['cx_mm'],row['cy_mm'];center=v(z,x,y)
        kind=row.get("profile_type",typ)
        if kind!="rectangle":
            u,vv=axes(row,kind);area=math.pi*u*vv
            if (typ=="mixed" or explicit) and u==vv:
                def at(angle):
                    t=math.radians(angle);return v(z,x+u*math.cos(t),y+vv*math.sin(t))
                wire=cq.Wire.assembleEdges([cq.Edge.makeThreePointArc(at(q),at(q+45),at(q+90)) for q in (45,135,225,315)])
            elif kind=="ellipse":
                wire=cq.Wire.assembleEdges([cq.Edge.makeEllipse(u,vv,center,normal,xdir,q,q+90) for q in (45,135,225,315)])
            else:wire=cq.Wire.makeCircle(u,center,normal)
        else:
            a,b=row['width_mm']/2,row['depth_mm']/2;area=4*a*b
            points=[v(z,x+a,y+b),v(z,x-a,y+b),v(z,x-a,y-b),v(z,x+a,y-b)] if typ=="mixed" else [v(z,x-a,y-b),v(z,x+a,y-b),v(z,x+a,y+b),v(z,x-a,y+b)]
            wire=cq.Wire.makePolygon(points,close=True)
        if not wire.isValid() or not wire.IsClosed():raise ValueError("Invalid native station wire")
        wires.append(wire);caps.append((center.toTuple(),area))
    try:
        if explicit:
            # All stations have explicit ordered quarter edges. OCC automatic
            # compatibility may shift correspondence when ellipse aspect flips.
            # Preserve the exact parameter correspondence used by the integral.
            from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
            builder=BRepOffsetAPI_ThruSections(True,True);builder.CheckCompatibility(False)
            for wire in wires:builder.AddWire(wire.wrapped)
            builder.Build();f=cq.Solid(builder.Shape()).clean()
        else:f=cq.Solid.makeLoft(wires,ruled=True).clean()
    except Exception as exc:raise ValueError("Native ruled loft failed; inspect station spacing and sizes") from exc
    if not f.isValid() or len(f.Solids())!=1 or not math.isclose(f.Volume(),exact,rel_tol=1e-6,abs_tol=1e-4):raise ValueError("Native loft failed single solid or analytical ruled-section volume validation")
    return f,p,exact,[caps[0],caps[-1]]
