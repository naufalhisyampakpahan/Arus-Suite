"""Optional separate CAD/meshing worker. No runtime dependency when viewer-only.
Accepts a fixed parametric JSON schema, never executes user scripts.
"""
from __future__ import annotations
import argparse,json,math,sys
from pathlib import Path
if not __package__:
    # Embedded Python's ._pth omits the script directory; resolve the bundled package explicitly.
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    __package__ = "arus"
if __package__:
    from .sweep_path import sweep_spec,make_sweep,make_pipe_wall
    from .loft_stations import normalize_loft,make_loft
    from .polygon_holes import normalize_polygon_holes,area as polygon_area
    from .corner_geometry import corner_profile
    from .rigid_transform import native_rigid
    from .cad_mirror import native_mirror
    from .circular_pattern import native_pattern
    from .boundary_groups import role as boundary_role,validate as validate_boundary_groups
    from .shell_cavity import normalize as normalize_shell,make_shell
else:
    from sweep_path import sweep_spec,make_sweep,make_pipe_wall
    from loft_stations import normalize_loft,make_loft
    from polygon_holes import normalize_polygon_holes,area as polygon_area
    from corner_geometry import corner_profile
    from rigid_transform import native_rigid
    from cad_mirror import native_mirror
    from circular_pattern import native_pattern
    from boundary_groups import role as boundary_role,validate as validate_boundary_groups
    from shell_cavity import normalize as normalize_shell,make_shell

def number(d,key,lo,hi,default=None):
    v=float(d.get(key,default))
    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f"{key}: expected {lo}..{hi} mm")
    return v

def sketch_plane(d):
    plane=d.get("plane","XY")
    if plane not in ("XY","YZ","XZ"):raise ValueError("Choose XY, YZ or XZ sketch plane")
    return {"plane":plane,"offset":number(d,"offset",-1000,1000,0)}

def hole_list(d, outer=None):
    raw=d.get("holes",[])
    if not isinstance(raw,list) or len(raw)>16:raise ValueError("At most 16 circular inner profiles")
    holes=[]
    for item in raw:
        if not isinstance(item,dict):raise ValueError("Inner profile must be a circle")
        h={k:number(item,k,-1000,1000) for k in ("x","y")}
        h["radius"]=number(item,"radius",.5,500)
        x,y,r=h["x"],h["y"],h["radius"]
        if abs(x)+r>1000 or abs(y)+r>1000:raise ValueError("Inner profile outside sketch bounds")
        if outer:
            if outer["shape"]=="circle_extrude":
                if math.hypot(x-outer["cx"],y-outer["cy"])+r>=outer["radius"]-1e-5:raise ValueError("Inner circle must lie strictly inside outer circle")
            else:
                points=outer["points"];inside=False;dist=float("inf")
                for i,a in enumerate(points):
                    b=points[(i+1)%len(points)]
                    if (a[1]>y)!=(b[1]>y) and x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]:inside=not inside
                    dx,dy=b[0]-a[0],b[1]-a[1];t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/(dx*dx+dy*dy)))
                    dist=min(dist,math.hypot(x-a[0]-t*dx,y-a[1]-t*dy))
                if not inside or dist<=r+1e-5:raise ValueError("Inner circle must lie strictly inside outer profile")
        for other in holes:
            if math.hypot(x-other["x"],y-other["y"])<=r+other["radius"]+1e-5:raise ValueError("Inner circles may not overlap or touch")
        holes.append(h)
    return holes

def attach_holes(d,outer):
    holes=hole_list(d,outer)
    if holes:outer["holes"]=holes
    inner=normalize_polygon_holes(d.get("polygon_holes",[]),outer,holes)
    if inner:outer["polygon_holes"]=inner
    return outer

def curve_profile(data):
    def point(p):
        if not isinstance(p,list) or len(p)!=2:raise ValueError("Curve vertex needs XY coordinates")
        a=[float(v) for v in p]
        if not all(math.isfinite(x) and abs(x)<=1000 for x in a):raise ValueError("Curve vertex outside ±1000 mm")
        return a
    start=point(data.get("start"));segments=data.get("segments")
    if not isinstance(segments,list) or not 2<=len(segments)<=32:raise ValueError("Curve profile needs 2–32 segments")
    out=[];current=start
    for i,row in enumerate(segments):
        if not isinstance(row,dict) or row.get("kind") not in ("line","arc","bezier"):raise ValueError("Choose line, three-point arc or cubic Bezier")
        end=point(row.get("end"));kind=row["kind"]
        if math.dist(current,end)<1e-5:raise ValueError(f"Segment {i+1}: coincident endpoints")
        r={"kind":kind,"end":end}
        if kind=="arc":
            mid=point(row.get("mid"))
            cross=(mid[0]-current[0])*(end[1]-current[1])-(mid[1]-current[1])*(end[0]-current[0])
            if math.dist(current,mid)<1e-5 or math.dist(mid,end)<1e-5 or abs(cross)<1e-5:raise ValueError(f"Arc {i+1}: midpoint must not be collinear")
            r["mid"]=mid
        elif kind=="bezier":
            r["c1"]=point(row.get("c1"));r["c2"]=point(row.get("c2"))
            if math.dist(current,r["c1"])<1e-5 or math.dist(end,r["c2"])<1e-5:raise ValueError(f"Bezier {i+1}: controls must differ from endpoint")
        out.append(r);current=end
    return {"start":start,"segments":out}

def dimensions(d):
    kind=d.get("shape")
    if kind=="loft_stations":return normalize_loft(d)
    if kind=="sweep_pipe":
        p,_,_,_=sweep_spec(d)
        return {**p,**sketch_plane(d)}
    if kind=="box":
        L=number(d,"length",20,2000,300);W=number(d,"width",10,1000,100);H=number(d,"height",10,1000,100)
        return {"shape":kind,"length":L,"width":W,"height":H,"wall":number(d,"wall",1,20,4)}
    if kind=="pipe":
        D=number(d,"diameter",10,1000,100);L=number(d,"length",20,2000,400)
        return {"shape":kind,"diameter":D,"length":L,"wall":number(d,"wall",1,20,5)}
    if kind=="elbow":
        D=number(d,"diameter",10,500,100);R=number(d,"radius",D*.65,1000,1.5*D)
        return {"shape":kind,"diameter":D,"radius":R,"inlet_length":number(d,"inlet_length",20,1200,300),"outlet_length":number(d,"outlet_length",20,1200,300),"wall":number(d,"wall",1,min(20,R-D/2-0.1),5)}
    if kind=="tank":
        D=number(d,"diameter",80,1000,300);dn=number(d,"nozzle",10,D*.6,50)
        return {"shape":kind,"diameter":D,"height":number(d,"height",80,1800,450),"nozzle":dn,"nozzle_length":number(d,"nozzle_length",10,350,80),"wall":number(d,"wall",1,20,4)}
    if kind=="obstacle":
        L=number(d,"length",100,2000,300);W=number(d,"width",30,1000,120);H=number(d,"height",10,1000,60)
        return {"shape":kind,"length":L,"width":W,"height":H,"obstacle":number(d,"obstacle",5,min(W,L)*.65,40)}
    if kind=="curve_extrude":
        return {"shape":kind,**curve_profile(d),"height":number(d,"height",10,1000,100),**sketch_plane(d)}
    if kind=="ellipse_extrude":
        cx=number(d,"cx",-1000,1000,0);cy=number(d,"cy",-1000,1000,0)
        rx=number(d,"rx",3,500,40);ry=number(d,"ry",3,500,25)
        if abs(cx)+rx>1000 or abs(cy)+ry>1000:raise ValueError("Ellipse outside sketch bounds")
        return {"shape":kind,"cx":cx,"cy":cy,"rx":rx,"ry":ry,"height":number(d,"height",10,1000,100),**sketch_plane(d)}
    if kind=="slot_extrude":
        cx=number(d,"cx",-1000,1000,0);cy=number(d,"cy",-1000,1000,0)
        length=number(d,"length",6,1000,80);width=number(d,"width",3,length-0.001,30)
        angle=number(d,"angle",-360,360,0)
        if abs(cx)+length/2>1000 or abs(cy)+length/2>1000:raise ValueError("Slot outside sketch bounds")
        return {"shape":kind,"cx":cx,"cy":cy,"length":length,"width":width,"angle":angle,"height":number(d,"height",10,1000,100),**sketch_plane(d)}
    if kind=="loft_rect":
        p={"shape":kind,**sketch_plane(d)}
        for k,default in (("width1",100),("depth1",80),("width2",65),("depth2",50),("height",150)):
            p[k]=number(d,k,5 if k!="height" else 10,1000,default)
        p["shift_x"]=number(d,"shift_x",-500,500,20);p["shift_y"]=number(d,"shift_y",-500,500,0)
        return p
    if kind=="circle_extrude":
        cx=number(d,"cx",-1000,1000,0);cy=number(d,"cy",-1000,1000,0);r=number(d,"radius",3,500,30)
        if abs(cx)+r>1000 or abs(cy)+r>1000:raise ValueError("Circle outside sketch bounds")
        return attach_holes(d,{"shape":kind,"cx":cx,"cy":cy,"radius":r,"height":number(d,"height",10,1000,150),**sketch_plane(d)})
    if kind=="polygon_corner_extrude":
        if d.get("holes") or d.get("polygon_holes") or d.get("inner_draft"):raise ValueError("Rounded outer sketch currently excludes inner profiles")
        base=dimensions({**d,"shape":"extrude"})
        profile=corner_profile(base["points"],d.get("corner_features",[]))
        if not profile["corner_features"]:raise ValueError("Choose at least one corner feature")
        return {**base,"shape":kind,"corner_features":profile["corner_features"]}
    if kind=="extrude":
        pts=d.get("points")
        if not isinstance(pts,list) or not 3<=len(pts)<=20:raise ValueError("Sketch requires 3..20 vertices")
        p=[]
        for point in pts:
            if not isinstance(point,list) or len(point)!=2:raise ValueError("Each sketch point is [x,y]")
            xy=[float(x) for x in point]
            if not all(math.isfinite(x) and -1000<=x<=1000 for x in xy):raise ValueError("Sketch coordinate outside bounds")
            p.append(xy)
        if len(set(map(tuple,p)))!=len(p):raise ValueError("Duplicate sketch point")
        def orient(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
        for i in range(len(p)):
            for j in range(i+2,len(p)):
                if i==0 and j==len(p)-1:continue
                a,b,c,e=p[i],p[(i+1)%len(p)],p[j],p[(j+1)%len(p)]
                if orient(a,b,c)*orient(a,b,e)<=0 and orient(c,e,a)*orient(c,e,b)<=0:
                    if max(min(a[0],b[0]),min(c[0],e[0]))<=min(max(a[0],b[0]),max(c[0],e[0])) and max(min(a[1],b[1]),min(c[1],e[1]))<=min(max(a[1],b[1]),max(c[1],e[1])):raise ValueError("Self-intersecting sketch")
        area=abs(sum(p[i][0]*p[(i+1)%len(p)][1]-p[(i+1)%len(p)][0]*p[i][1] for i in range(len(p))))/2
        if area<25:raise ValueError("Sketch area too small")
        return attach_holes(d,{"shape":kind,"points":p,"height":number(d,"height",10,1000,150),**sketch_plane(d)})
    raise ValueError("Unsupported shape")

def read_solid(path):
    import cadquery as cq
    model=cq.importers.importStep(str(path))
    solids=[solid for shape in model.vals() for solid in shape.Solids()]
    if len(solids)!=1 or not solids[0].isValid() or solids[0].Volume()<=0:raise ValueError("Expected exactly one valid closed solid")
    return solids[0]

def edge_catalogue(path):
    import hashlib
    solid=read_solid(path);edges=solid.Edges()
    if len(edges)>200:return [],hashlib.sha256(path.read_bytes()).hexdigest()
    rows=[]
    for i,e in enumerate(edges,1):
        c=e.Center();length=e.Length();points=[]
        try:
            pts,_=e.sample(4 if e.geomType()=="LINE" else 36)
            if e.IsClosed():pts.append(pts[0])
            points=[[v.x*.001,v.y*.001,v.z*.001] for v in pts]
        except Exception:pass
        rows.append({"id":i,"type":e.geomType(),"length_mm":length,"center_mm":[c.x,c.y,c.z],"points_m":points})
    return rows,hashlib.sha256(path.read_bytes()).hexdigest()

def add_edges(folder,meta):
    try:meta["edges"],meta["edge_hash"]=edge_catalogue(folder/"fluid.step")
    except Exception as e:meta["edge_error"]=str(e)


def workplane_catalogue(path,preview=False):
    """Revision-scoped OCC face IDs, exact planar frames and display-only outlines."""
    import cadquery as cq,hashlib
    solid=read_solid(path);faces=solid.Faces()
    if not 1<=len(faces)<=200:raise ValueError("Workplane picker supports 1–200 faces")
    rows=[];positions=[];tags=[]
    for i,face in enumerate(faces,1):
        c=face.Center();kind=face.geomType();row={"id":i,"type":kind,"area_mm2":face.Area(),"center_mm":list(c.toTuple()),"planar":kind=="PLANE"}
        if row["planar"]:
            n=face.normalAt().normalized()
            # Project a deterministic global basis into the plane; Y = N × X.
            basis=min((cq.Vector(1,0,0),cq.Vector(0,1,0),cq.Vector(0,0,1)),key=lambda a:abs(a.dot(n)))
            x=(basis-n.multiply(basis.dot(n))).normalized();y=n.cross(x).normalized()
            row.update(normal=list(n.toTuple()),x_dir=list(x.toTuple()),y_dir=list(y.toTuple()))
            if preview:
                outlines=[]
                for edge in face.Edges():
                    pts,_=edge.sample(min(60,max(4,int(edge.Length()/4)+2)))
                    outlines.append([[float((v-c).dot(x)),float((v-c).dot(y))] for v in pts])
                row["outline_uv_mm"]=outlines
        if preview:
            pts,tri=face.tessellate(.25,.15)
            if not tri:raise ValueError("CAD face has no display triangles")
            if len(tags)+len(tri)>100000:raise ValueError("Workplane preview exceeds 100,000 triangles")
            for t in tri:
                for j in t:positions.extend(a*.001 for a in pts[j].toTuple())
                tags.append(i)
        rows.append(row)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    return rows,digest,{"positions":positions,"face_tags":tags} if preview else None

def scan_workplanes(data,folder):
    rows,digest,preview=workplane_catalogue(folder/"fluid.step",True)
    (folder/"workplanes.json").write_text(json.dumps({"faces":rows,"face_hash":digest,"preview":preview},separators=(",",":")),encoding="utf-8")

def face_extrusion(source,data):
    """Resolve the exact selected planar face from this STEP only, not client axes."""
    import cadquery as cq
    rows,digest,_=workplane_catalogue(source)
    if data.get("face_hash")!=digest:raise ValueError("Stale face reference; reselect face on current STEP revision")
    i=data.get("face_id")
    if type(i) is not int or not 1<=i<=len(rows) or not rows[i-1]["planar"]:raise ValueError("Select a planar face; curved faces are unsupported")
    mode=data.get("mode")
    if mode not in ("join","cut"):raise ValueError("Choose join or cut")
    raw=data.get("profile")
    if not isinstance(raw,dict) or raw.get("shape") not in ("extrude","circle_extrude") or raw.get("holes") or raw.get("polygon_holes") or raw.get("inner_draft"):raise ValueError("Face sketch supports a polygon/rectangle or circle without inner holes")
    p=dimensions({**raw,"plane":"XY","offset":0})
    a=read_solid(source);face=a.Faces()[i-1];r=rows[i-1]
    n=cq.Vector(*r["normal"]);plane=cq.Plane(origin=tuple(r["center_mm"]),xDir=tuple(r["x_dir"]),normal=tuple(r["normal"]))
    wp=cq.Workplane(plane)
    if p["shape"]=="circle_extrude":wp=wp.center(p["cx"],p["cy"]).circle(p["radius"])
    else:wp=wp.polyline(p["points"]).close()
    wire=wp.val();foot=cq.Face.makeFromWires(wire)
    # An exact OCC common-area test prevents sketches on holes or beyond the selected face.
    common=face.intersect(foot);area=sum(f.Area() for f in common.Faces())
    if foot.Area()<=0 or not math.isclose(area,foot.Area(),rel_tol=1e-7,abs_tol=1e-6):
        raise ValueError("Sketch footprint must lie within the selected planar face; move or resize the profile / Profil harus di dalam muka; geser atau perkecil")
    tool=cq.Solid.extrudeLinear(wire,[],n.multiply(p["height"]*(1 if mode=="join" else -1)))
    if not tool.isValid() or not math.isclose(tool.Volume(),foot.Area()*p["height"],rel_tol=1e-7,abs_tol=1e-5):
        raise ValueError("Face extrusion volume validation failed")
    return a,tool,{"face_id":i,"face_hash":digest,"mode":mode,"profile":p,"frame":{k:r[k] for k in ("center_mm","normal","x_dir","y_dir")},"footprint_area_mm2":foot.Area()}

def make_feature(data,folder):
    import cadquery as cq,hashlib
    op=data.get("operation")
    allowed=("hole","hole_pattern","circular_holes","cut","union","fillet","chamfer","revolve","face_extrude","translate","rotate","mirror","shell_cavity")
    if op not in allowed:raise ValueError("Unsupported CAD feature")
    parent={};rigid=None;wall=None;wall_proof=None;shell=None;mirror_proof=None;wall_mirror=None;pattern_proof=None
    if op=="revolve":
        p=dimensions({"shape":"extrude","points":data.get("points"),"height":10})
        pts=p["points"]
        if any(x<0 for x,y in pts) or max(x for x,y in pts)<3:raise ValueError("Revolve profile must lie on the +X side of the Y axis")
        angle=number(data,"angle",30,360,180)
        f=cq.Workplane("XY").polyline(pts).close().revolve(angle,(0,0,0),(0,1,0),combine=False).val()
        # Pappus volume from polygon first moment about Y; valid for one non-self-intersecting profile
        moment=sum((pts[i][0]+pts[(i+1)%len(pts)][0])*(pts[i][0]*pts[(i+1)%len(pts)][1]-pts[(i+1)%len(pts)][0]*pts[i][1]) for i in range(len(pts)))/6
        exact=abs(moment)*math.radians(angle)
        if exact<=0 or not math.isclose(f.Volume(),exact,rel_tol=1e-6,abs_tol=1e-5):raise ValueError("Revolve analytical volume mismatch")
        args={"points":pts,"angle":angle};before=None
    else:
        source=folder/"source.step";a=read_solid(source);before=a.Volume()
        parent=json.loads((folder/"source-cad.json").read_text(encoding="utf-8"))
        bb=a.BoundingBox()
        if op=="shell_cavity":
            rows,digest,_=workplane_catalogue(source);params=normalize_shell(data,rows,digest)
            f,wall,shell=make_shell(a,params);args={k:v for k,v in params.items() if k!="operation"}
        elif op in ("translate","rotate"):
            f,args,rigid=native_rigid(a,data)
            if parent.get("wall_available"):
                wall,args2,wall_proof=native_rigid(read_solid(folder/"source-wall.step"),data)
                if args2!=args:raise ValueError("Fluid and wall transformation disagree")
        elif op=="mirror":
            if parent.get("wall_available") and data["mode"]=="join":raise ValueError("Mirror Join requires a single fluid solid without a separate wall; use Replace to preserve both solids")
            f,args,mirror_proof=native_mirror(a,data)
            if parent.get("wall_available"):
                wall,args2,wall_mirror=native_mirror(read_solid(folder/"source-wall.step"),data)
                if args2!=args:raise ValueError("Fluid and wall reflection parameters disagree")
        elif op=="face_extrude":
            a,tool,args=face_extrusion(source,data);f=(a.fuse(tool) if args["mode"]=="join" else a.cut(tool)).clean()
        elif op=="hole":
            x=number(data,"x",-2000,2000,0);y=number(data,"y",-2000,2000,0);r=number(data,"radius",.5,500,10)
            tool=cq.Solid.makeCylinder(r,bb.zlen+2,cq.Vector(x,y,bb.zmin-1),cq.Vector(0,0,1));f=a.cut(tool).clean()
            args={"x":x,"y":y,"radius":r,"axis":"Z"}
        elif op=="circular_holes":
            if parent.get("wall_available"):raise ValueError("Circular drilling requires a single fluid solid without a separate wall. Use a sketch solid or explicitly create the wall after drilling.")
            f,args,pattern_proof=native_pattern(a,data)
        elif op=="hole_pattern":
            x=number(data,"x",-2000,2000,0);y=number(data,"y",-2000,2000,0);r=number(data,"radius",.5,500,5)
            nx=data.get("nx",2);ny=data.get("ny",2)
            if type(nx) is not int or type(ny) is not int or not 1<=nx<=8 or not 1<=ny<=8 or nx*ny>32:raise ValueError("Pattern supports 1–32 holes, max 8 per axis")
            sx=number(data,"sx",1,1000,20);sy=number(data,"sy",1,1000,20)
            if (nx>1 and sx<=2*r) or (ny>1 and sy<=2*r):raise ValueError("Hole pattern circles may not overlap or touch")
            f=a
            for j in range(ny):
                for i in range(nx):
                    tool=cq.Solid.makeCylinder(r,bb.zlen+2,cq.Vector(x+i*sx,y+j*sy,bb.zmin-1),cq.Vector(0,0,1))
                    prior=f.Volume();f=f.cut(tool).clean()
                    if prior-f.Volume()<1e-6:raise ValueError(f"Pattern hole {i+1},{j+1} does not remove material")
            args={"x":x,"y":y,"radius":r,"nx":nx,"ny":ny,"sx":sx,"sy":sy}
        elif op in ("cut","union"):
            x,y,z=[number(data,k,-2000,2000,0) for k in ("x","y","z")]
            dx,dy,dz=[number(data,k,1,2000,20) for k in ("dx","dy","dz")]
            tool=cq.Solid.makeBox(dx,dy,dz,cq.Vector(x,y,z));f=(a.cut(tool) if op=="cut" else a.fuse(tool)).clean()
            args={"x":x,"y":y,"z":z,"dx":dx,"dy":dy,"dz":dz}
        else:
            amount=number(data,"amount",.1,100,2);ids=data.get("edges")
            if not isinstance(ids,list) or not 1<=len(ids)<=50 or any(type(i) is not int for i in ids) or len(set(ids))!=len(ids):raise ValueError("Select 1–50 distinct edges")
            rows,digest=edge_catalogue(source);expected=parent.get("edges")
            if not expected or digest!=parent.get("edge_hash") or ("edge_hash" in data and data["edge_hash"]!=digest) or len(rows)!=len(expected):raise ValueError("Edge catalogue no longer matches this STEP revision")
            for current,prior in zip(rows,expected):
                if current["id"]!=prior["id"] or current["type"]!=prior["type"] or not math.isclose(current["length_mm"],prior["length_mm"],rel_tol=1e-7,abs_tol=1e-5) or any(not math.isclose(x,y,rel_tol=1e-7,abs_tol=1e-5) for x,y in zip(current["center_mm"],prior["center_mm"])):raise ValueError("Edge signatures changed")
            edges=a.Edges()
            if any(i<1 or i>len(edges) for i in ids):raise ValueError("Unknown edge")
            selected=[edges[i-1] for i in ids]
            try:
                f=(a.fillet(amount,selected) if op=="fillet" else a.chamfer(amount,None,selected)).clean()
            except Exception as exc:
                raise ValueError(f"Edge feature rejected by CAD kernel: {op} {amount:g} mm on edges {ids}. Reduce the size or select fewer edges. Previous solid preserved. ({type(exc).__name__}: {exc})") from exc
            args={"amount":amount,"edges":ids}
    solids=f.Solids()
    if len(solids)!=1 or not f.isValid() or f.Volume()<=1e-6:raise ValueError("Feature did not produce one valid connected solid")
    f=solids[0];after=f.Volume()
    if before is not None:
        if (op=="union" or op=="face_extrude" and args["mode"]=="join") and after<=before+max(1e-6,before*1e-8):raise ValueError("Union must add volume and connect to the solid")
        if (op in ("hole","hole_pattern","circular_holes","cut") or op=="face_extrude" and args["mode"]=="cut") and after>=before-max(1e-6,before*1e-8):raise ValueError("Tool does not remove material; check position/dimensions")
        if op in ("fillet","chamfer") and abs(after-before)<max(1e-6,before*1e-8):raise ValueError("Feature produced no volume change")
    cq.exporters.export(cq.Workplane(obj=f),str(folder/"fluid.step"))
    cq.exporters.export(cq.Workplane(obj=f),str(folder/"fluid.stl"),tolerance=.12,angularTolerance=.12)
    if wall is not None:
        cq.exporters.export(cq.Workplane(obj=wall),str(folder/"wall.step"))
        cq.exporters.export(cq.Workplane(obj=wall),str(folder/"wall.stl"),tolerance=.12,angularTolerance=.12)
    b=f.BoundingBox();chain=list(parent.get("feature_chain",[]))[-49:]
    chain.append({"operation":op,"parameters":args,"before_mm3":before,"after_mm3":after})
    history=parent.get("parametric_history");history=({**history,"steps":[*history["steps"],{"operation":op,**args}],"replayable":history.get("replayable",False) and op in ("hole","hole_pattern","circular_holes","cut","union","translate","rotate","mirror")} if history else None)
    meta={"parameters":{"shape":"imported"},"cad_valid":True,"preview_only":True,"meshable":False,"bounds_m":[b.xmin*.001,b.xmax*.001,b.ymin*.001,b.ymax*.001,b.zmin*.001,b.zmax*.001],"volume_m3":after*1e-9,"cad_units":"mm","mesh_units":"m","wall_available":False,"source":"STEP","source_units":"STEP","feature_chain":chain,"operation":op}
    if history:meta["parametric_history"]=history
    if rigid is not None:meta["rigid_transform"]=rigid
    if mirror_proof is not None:meta["mirror_proof"]=mirror_proof
    if pattern_proof is not None:meta["circular_pattern"]=pattern_proof
    if wall_mirror is not None:meta["wall_mirror_proof"]=wall_mirror
    if wall is not None:meta.update(wall_available=True,wall_volume_m3=wall.Volume()*1e-9)
    if wall_proof is not None:meta["wall_rigid_transform"]=wall_proof
    if shell is not None:meta["shell_cavity"]=shell
    try:inspect_step(folder,meta)
    except Exception as e:meta["mesh_error"]=str(e)
    if shell is not None:
        for opening in shell["openings"]:
            matches=[face["id"] for face in meta.get("faces",[]) if math.dist(face["center_mm"],opening["center_mm"])<1e-5 and math.isclose(face["area_mm2"],opening["area_mm2"],rel_tol=1e-6,abs_tol=1e-5)]
            opening["mesh_face_id"]=matches[0] if len(matches)==1 else None
    add_edges(folder,meta)
    (folder/"cad-meta.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")

def build(data,folder):
    import cadquery as cq
    p=dimensions(data);kind=p["shape"];V=cq.Vector
    if kind=="loft_stations":
        f,p,exact,caps=make_loft(p);b=f.BoundingBox();cq.exporters.export(cq.Workplane(obj=f),str(folder/"fluid.step"));cq.exporters.export(cq.Workplane(obj=f),str(folder/"fluid.stl"),tolerance=.12,angularTolerance=.12)
        m={"parameters":p,"parametric_history":{"base":p,"steps":[],"replayable":True},"source":"STEP","source_units":"STEP","cad_units":"mm","mesh_units":"m","cad_valid":True,"preview_only":True,"meshable":False,"wall_available":False,"volume_m3":f.Volume()*1e-9,"analytical_volume_m3":exact*1e-9,"loft_station_count":len(p["stations"]),"bounds_m":[b.xmin*.001,b.xmax*.001,b.ymin*.001,b.ymax*.001,b.zmin*.001,b.zmax*.001]}
        inspect_step(folder,m);add_edges(folder,m);found=[]
        for center,area in caps:
            rows=[face for face in m.get("faces",[]) if face.get("type","").lower()=="plane" and math.dist(face["center_mm"],center)<1e-5 and math.isclose(face["area_mm2"],area,rel_tol=1e-6,abs_tol=1e-5)]
            if len(rows)==1:found.append(rows[0]["id"])
        if len(found)==2 and found[0]!=found[1]:
            m["draft_assignments"]={str(face["id"]):"inlet" if face["id"]==found[0] else "outlet" if face["id"]==found[1] else "wall" for face in m["faces"]};m["draft_confirmed"]=False;m["loft_caps_suggested"]=True
        (folder/"cad-meta.json").write_text(json.dumps(m,indent=2),encoding="utf-8");return
    if kind=="sweep_pipe":
        f,p,length,exact,caps=make_sweep(p);b=f.BoundingBox();wall,wexact=make_pipe_wall(p,f,length)
        cq.exporters.export(cq.Workplane(obj=f),str(folder/"fluid.step"));cq.exporters.export(cq.Workplane(obj=f),str(folder/"fluid.stl"),tolerance=.12,angularTolerance=.12)
        if wall is not None:
            cq.exporters.export(cq.Workplane(obj=wall),str(folder/"wall.step"));cq.exporters.export(cq.Workplane(obj=wall),str(folder/"wall.stl"),tolerance=.12,angularTolerance=.12)
        m={"parameters":p,"parametric_history":{"base":p,"steps":[],"replayable":True},"source":"STEP","source_units":"STEP","cad_units":"mm","mesh_units":"m","cad_valid":True,"preview_only":True,"meshable":False,"wall_available":wall is not None,"wall_volume_m3":wall.Volume()*1e-9 if wall is not None else None,"wall_analytical_volume_m3":wexact*1e-9 if wall is not None else None,"volume_m3":f.Volume()*1e-9,"analytical_volume_m3":exact*1e-9,"sweep_length_mm":length,"bounds_m":[b.xmin*.001,b.xmax*.001,b.ymin*.001,b.ymax*.001,b.zmin*.001,b.zmax*.001]}
        inspect_step(folder,m);add_edges(folder,m)
        # Identify circular caps from actual imported STEP face centres and areas; require user confirmation.
        area=math.pi*(p["diameter"]/2)**2;found=[]
        for center in caps:
            rows=[face for face in m.get("faces",[]) if face.get("type","").lower()=="plane" and math.dist(face["center_mm"],center)<1e-5 and math.isclose(face["area_mm2"],area,rel_tol=1e-6,abs_tol=1e-5)]
            if len(rows)==1:found.append(rows[0]["id"])
        if len(found)==2 and found[0]!=found[1]:
            m["draft_assignments"]={str(face["id"]):"inlet" if face["id"]==found[0] else "outlet" if face["id"]==found[1] else "wall" for face in m["faces"]};m["draft_confirmed"]=False;m["sweep_caps_suggested"]=True
        (folder/"cad-meta.json").write_text(json.dumps(m,indent=2),encoding="utf-8");return
    def wrap(s):return cq.Workplane(obj=s)
    def cyl(r,l,pt,axis):return cq.Solid.makeCylinder(r,l,V(*pt),V(*axis))
    wall=None
    if kind=="box":
        L,W,H,t=(p[k] for k in ("length","width","height","wall"))
        f=cq.Solid.makeBox(L,W,H);o=cq.Solid.makeBox(L,W+2*t,H+2*t,V(0,-t,-t));wall=o.cut(f).clean()
        exact=L*W*H;caps={"inlet":[0,0],"outlet":[0,L]}
    elif kind=="pipe":
        D,L,t=(p[k] for k in ("diameter","length","wall"));r=D/2
        f=cyl(r,L,(0,0,0),(1,0,0));wall=cyl(r+t,L,(0,0,0),(1,0,0)).cut(f).clean()
        exact=math.pi*r*r*L;caps={"inlet":[0,0],"outlet":[0,L]}
    elif kind=="elbow":
        r=p["diameter"]/2;R=p["radius"];li=p["inlet_length"];lo=p["outlet_length"];t=p["wall"]
        def path():return cq.Workplane("XY").moveTo(0,0).lineTo(li,0).threePointArc((li+R/math.sqrt(2),R-R/math.sqrt(2)),(li+R,R)).lineTo(li+R,R+lo)
        f=cq.Workplane("YZ").circle(r).sweep(path(),transition="transformed").val()
        wall=cq.Workplane("YZ").circle(r+t).circle(r).sweep(path(),transition="transformed").val()
        exact=math.pi*r*r*(li+lo+math.pi*R/2);caps={"inlet":[0,0],"outlet":[1,R+lo]}
    elif kind=="tank":
        r=p["diameter"]/2;H=p["height"];rn=p["nozzle"]/2;L=p["nozzle_length"];t=p["wall"]
        a=cyl(r,H,(0,0,0),(0,0,1))
        f=a.fuse(cyl(rn,L+.2,(0,0,-L),(0,0,1))).fuse(cyl(rn,L+.2,(0,0,H-.2),(0,0,1))).clean()
        o=cyl(r+t,H+2*t,(0,0,-t),(0,0,1)).fuse(cyl(rn+t,L+t+.2,(0,0,-L),(0,0,1))).fuse(cyl(rn+t,L+t+.2,(0,0,H-t-.2),(0,0,1))).clean()
        # Outer nozzles have the same end planes as the fluid.
        # Clip any excess above the outlet plane caused by the overlap.
        wall=o.cut(f).clean();exact=math.pi*r*r*H+2*math.pi*rn*rn*L
        caps={"inlet":[2,-L],"outlet":[2,H+L]}
    elif kind=="obstacle":
        L,W,H,R=p["length"],p["width"],p["height"],p["obstacle"]/2
        f=cq.Solid.makeBox(L,W,H).cut(cyl(R,H+2,(L/2,W/2,-1),(0,0,1))).clean()
        exact=L*W*H-math.pi*R*R*H;caps={"inlet":[0,0],"outlet":[0,L]}
    elif kind=="polygon_corner_extrude":
        cp=corner_profile(p["points"],p["corner_features"]);h=p["height"];wp=cq.Workplane(p["plane"]).workplane(offset=p["offset"]).moveTo(*cp["start"])
        for seg in cp["segments"]:
            if seg["kind"]=="line":wp=wp.lineTo(*seg["end"])
            else:wp=wp.threePointArc(tuple(seg["mid"]),tuple(seg["end"]))
        wp=wp.close();wire=wp.val();face=cq.Face.makeFromWires(wire)
        if not wire.isValid() or not face.isValid() or not math.isclose(face.Area(),cp["area_mm2"],rel_tol=1e-7,abs_tol=1e-5):raise ValueError("Native corner profile failed exact area validation")
        exact=cp["area_mm2"]*h;f=wp.extrude(h).val()
        axis,sign={"XY":(2,1),"YZ":(0,1),"XZ":(1,-1)}[p["plane"]];caps={"inlet":[axis,sign*p["offset"]],"outlet":[axis,sign*(p["offset"]+h)]}
    elif kind=="curve_extrude":
        h=p["height"];wp=cq.Workplane(p["plane"]).workplane(offset=p["offset"]).moveTo(*p["start"])
        for seg in p["segments"]:
            if seg["kind"]=="line":wp=wp.lineTo(*seg["end"])
            elif seg["kind"]=="arc":wp=wp.threePointArc(tuple(seg["mid"]),tuple(seg["end"]))
            else:wp=wp.bezier([tuple(seg["c1"]),tuple(seg["c2"]),tuple(seg["end"])],includeCurrent=True)
        wp=wp.close()
        wire=wp.val();face=cq.Face.makeFromWires(wire)
        if not wire.isValid() or not face.isValid() or face.Area()<25:raise ValueError("Invalid closed curved profile (intersection or insufficient area)")
        exact=face.Area()*h;f=wp.extrude(h).val()
        axis,sign={"XY":(2,1),"YZ":(0,1),"XZ":(1,-1)}[p["plane"]];caps={"inlet":[axis,sign*p["offset"]],"outlet":[axis,sign*(p["offset"]+h)]}
    elif kind in ("ellipse_extrude","slot_extrude"):
        h=p["height"];wp=cq.Workplane(p["plane"]).workplane(offset=p["offset"]).center(p["cx"],p["cy"])
        if kind=="ellipse_extrude":
            f=wp.ellipse(p["rx"],p["ry"]).extrude(h).val();exact=math.pi*p["rx"]*p["ry"]*h
        else:
            f=wp.slot2D(p["length"],p["width"],p["angle"]).extrude(h).val()
            exact=((p["length"]-p["width"])*p["width"]+math.pi*(p["width"]/2)**2)*h
        axis,sign={"XY":(2,1),"YZ":(0,1),"XZ":(1,-1)}[p["plane"]];caps={"inlet":[axis,sign*p["offset"]],"outlet":[axis,sign*(p["offset"]+h)]}
    elif kind=="loft_rect":
        h=p["height"];w1,d1,w2,d2=p["width1"],p["depth1"],p["width2"],p["depth2"]
        f=cq.Workplane(p["plane"]).workplane(offset=p["offset"]).rect(w1,d1).workplane(offset=h).center(p["shift_x"],p["shift_y"]).rect(w2,d2).loft(ruled=True,combine=False).val()
        dw,dd=w2-w1,d2-d1
        exact=h*(w1*d1+(w1*dd+d1*dw)/2+dw*dd/3)
        axis,sign={"XY":(2,1),"YZ":(0,1),"XZ":(1,-1)}[p["plane"]];caps={"inlet":[axis,sign*p["offset"]],"outlet":[axis,sign*(p["offset"]+h)]}
    elif kind=="circle_extrude":
        r,h=p["radius"],p["height"]
        f=cq.Workplane(p["plane"]).workplane(offset=p["offset"]).center(p["cx"],p["cy"]).circle(r).extrude(h).val()
        axis,sign={"XY":(2,1),"YZ":(0,1),"XZ":(1,-1)}[p["plane"]]
        exact=math.pi*r*r*h;caps={"inlet":[axis,sign*p["offset"]],"outlet":[axis,sign*(p["offset"]+h)]}
    else:
        pts=p["points"];h=p["height"];f=cq.Workplane(p["plane"]).workplane(offset=p["offset"]).polyline(pts).close().extrude(h).val()
        area=abs(sum(pts[i][0]*pts[(i+1)%len(pts)][1]-pts[(i+1)%len(pts)][0]*pts[i][1] for i in range(len(pts))))/2
        axis,sign={"XY":(2,1),"YZ":(0,1),"XZ":(1,-1)}[p["plane"]]
        exact=area*h;caps={"inlet":[axis,sign*p["offset"]],"outlet":[axis,sign*(p["offset"]+h)]}
    if p.get("holes"):
        for h0 in p["holes"]:
            cut=cq.Workplane(p["plane"]).workplane(offset=p["offset"]-1).center(h0["x"],h0["y"]).circle(h0["radius"]).extrude(p["height"]+2).val()
            f=f.cut(cut).clean()
            exact-=math.pi*h0["radius"]**2*p["height"]
    for loop in p.get("polygon_holes",[]):
        cut=cq.Workplane(p["plane"]).workplane(offset=p["offset"]-1).polyline(loop).close().extrude(p["height"]+2).val()
        f=f.cut(cut).clean();exact-=polygon_area(loop)*p["height"]
    solids=f.Solids() if hasattr(f,"Solids") else []
    volume=f.Volume()
    if not f.isValid() or len(solids)!=1 or volume<=0 or abs(volume-exact)/exact>1e-6:raise ValueError("CAD solid or analytical volume validation failed")
    bbox=f.BoundingBox()
    if wall is not None:
        if not wall.isValid() or wall.Volume()<=1e-5:raise ValueError("Pipe wall validation failed")
        cq.exporters.export(wrap(wall),str(folder/"wall.step"));cq.exporters.export(wrap(wall),str(folder/"wall.stl"),tolerance=.12,angularTolerance=.12)
    cq.exporters.export(wrap(f),str(folder/"fluid.step"));cq.exporters.export(wrap(f),str(folder/"fluid.stl"),tolerance=.12,angularTolerance=.12)
    m={"parameters":p,"parametric_history":{"base":p,"steps":[],"replayable":True},"caps_mm":caps,"volume_m3":volume*1e-9,"analytical_volume_m3":exact*1e-9,"bounds_m":[bbox.xmin*.001,bbox.xmax*.001,bbox.ymin*.001,bbox.ymax*.001,bbox.zmin*.001,bbox.zmax*.001],"cad_valid":True,"cad_units":"mm","mesh_units":"m","wall_available":wall is not None}
    add_edges(folder,m)
    (folder/"cad-meta.json").write_text(json.dumps(m,indent=2),encoding="utf-8")

def mesh_box_config(data,meta):
    box=data.get("local_box")
    if box is None:return None
    if not isinstance(box,dict) or set(box)!={"bounds_mm","ratio","transition_mm"}:raise ValueError("Region box requires bounds_mm, ratio and transition_mm")
    raw=box["bounds_mm"]
    if not isinstance(raw,list) or len(raw)!=6 or any(type(v) not in (int,float) for v in raw):raise ValueError("Region box requires six numeric bounds in mm")
    bounds=[float(x) for x in raw]
    if any(not math.isfinite(v) or abs(v)>100000 for v in bounds) or any(bounds[i]>=bounds[i+1] for i in (0,2,4)):raise ValueError("Region box: min must be smaller than max on every axis")
    cad=[float(x)*1000 for x in meta["bounds_m"]]
    if any(min(bounds[i+1],cad[i+1])<=max(bounds[i],cad[i]) for i in (0,2,4)):raise ValueError("Region box does not overlap the CAD bounding box")
    ratio=number(box,"ratio",.25,.999999)
    transition=number(box,"transition_mm",0,1000)
    return {"bounds_mm":bounds,"ratio":ratio,"transition_mm":transition}

def mesh_boxes_config(data,meta):
    """Normalize legacy one-region and explicit multi-region inputs; no ambiguous mixes."""
    if "local_boxes" not in data:
        one=mesh_box_config(data,meta)
        return [one] if one else []
    if data.get("local_box") is not None:raise ValueError("Use local_box or local_boxes, not both")
    boxes=data["local_boxes"]
    if not isinstance(boxes,list) or not 1<=len(boxes)<=3:raise ValueError("Select 1–3 local region boxes")
    out=[]
    for i,box in enumerate(boxes,1):
        try:
            result=mesh_box_config({"local_box":box},meta)
            if result is None:raise ValueError("Region may not be null")
            out.append(result)
        except ValueError as exc:raise ValueError(f"Region {i}: {exc}") from exc
    return out

def mesh_face_rule(data,meta):
    rule=data.get("local_faces")
    if rule is None:return None
    if not isinstance(rule,dict) or set(rule)!={"geometry_hash","face_ids","ratio","distance_mm"}:raise ValueError("Face refinement requires geometry_hash, face_ids, ratio and distance_mm")
    faces=meta.get("faces")
    if not meta.get("meshable") or not isinstance(faces,list) or not 1<=len(faces)<=500 or rule["geometry_hash"]!=meta.get("geometry_hash") or not isinstance(rule["geometry_hash"],str):raise ValueError("Face refinement requires the matching STEP Gmsh face catalogue (maximum 500 faces)")
    ids=rule["face_ids"];allowed={f["id"] for f in faces}
    if not isinstance(ids,list) or not 1<=len(ids)<=16 or any(type(i) is not int or i not in allowed for i in ids) or len(set(ids))!=len(ids):raise ValueError("Select 1–16 distinct actual Gmsh face IDs from this STEP revision")
    if any(type(rule[k]) not in (int,float) for k in ("ratio","distance_mm")):raise ValueError("Face refinement ratio and distance must be numeric")
    return {"geometry_hash":rule["geometry_hash"],"face_ids":ids,"ratio":number(rule,"ratio",.25,.999999),"distance_mm":number(rule,"distance_mm",1,1000)}

def mesh_face_statistics(gmsh,rule):
    import numpy as np
    def triangle_areas(face=None):
        tags,_=gmsh.model.mesh.getElementsByType(2,-1 if face is None else face)
        areas=np.asarray(gmsh.model.mesh.getElementQualities(tags,"volume"))
        if len(tags)!=len(areas) or not len(areas) or not np.isfinite(areas).all() or (areas<=0).any():raise ValueError("Native boundary triangle areas unavailable")
        return areas
    all_areas=triangle_areas();rows=[];count=0;total=0.
    for face in rule["face_ids"]:
        a=triangle_areas(face);rows.append({"face_id":face,"triangles":len(a),"mean_triangle_area_m2":float(a.mean()),"total_area_m2":float(a.sum())});count+=len(a);total+=float(a.sum())
    other=len(all_areas)-count;other_area=float(all_areas.sum())-total
    if other<0 or other_area < -1e-12:raise ValueError("Native face triangle count/area mismatch")
    return {"basis":"Gmsh native boundary triangle area","geometry_hash":rule["geometry_hash"],"faces":rows,"selected_triangles":count,"selected_mean_triangle_area_m2":total/count,"other_triangles":other,"other_mean_triangle_area_m2":max(0.,other_area)/other if other else None}

def mesh_regions_stats(gmsh,boxes,vols,n):
    import numpy as np
    # Native linear tetrahedron centroid and individual element volumes, obtained once.
    tags,_=gmsh.model.mesh.getElementsByType(4,vols[0][1])
    centers=np.asarray(gmsh.model.mesh.getBarycenters(4,vols[0][1],False,True)).reshape(-1,3)
    volumes=np.asarray(gmsh.model.mesh.getElementQualities(tags,"volume"))
    if len(tags)!=n or len(centers)!=n or len(volumes)!=n or not np.isfinite(centers).all() or not np.isfinite(volumes).all() or (volumes<=0).any():
        raise ValueError("Could not measure native tetrahedron region statistics")
    membership=np.zeros(n,dtype=np.uint8);rows=[]
    for i,box in enumerate(boxes,1):
        b=np.asarray(box["bounds_mm"])*.001
        inside=np.all((centers>=b[::2])&(centers<=b[1::2]),axis=1)
        membership+=inside;count=int(inside.sum())
        rows.append({"region":i,"box":box,"method":"tetrahedron centroid","inside_cells":count,"outside_cells":n-count,
            "mean_inside_volume_m3":float(volumes[inside].mean()) if count else None,
            "mean_outside_volume_m3":float(volumes[~inside].mean()) if count<n else None})
    return {"method":"tetrahedron centroid","regions":rows,"total_cells":n,"union_cells":int((membership>0).sum()),"overlap_cells":int((membership>1).sum())}

def mesh_region_stats(gmsh,box,vols,n):
    """Legacy single-box report shape."""
    return {k:v for k,v in mesh_regions_stats(gmsh,[box],vols,n)["regions"][0].items() if k not in ("region","box")}

def mesh(data,folder):
    import gmsh
    m=json.loads((folder/"cad-meta.json").read_text())
    h=number(data,"mesh_size",1,250,15)*.001
    local_group=data.get("local_group","none")
    if local_group!="none" and boundary_role(local_group) is None:raise ValueError("Unknown or invalid local sizing group")
    local_ratio=number(data,"local_ratio",.25,1,.6) if local_group!="none" else 1.0
    local_distance=number(data,"local_distance_mm",1,1000,20)*.001 if local_group!="none" else 0.0
    boxes=mesh_boxes_config(data,m);face_rule=mesh_face_rule(data,m);min_ratio=min([local_ratio,*[box["ratio"] for box in boxes],face_rule["ratio"] if face_rule else 1.0])
    algorithm=data.get("algorithm","hxt")
    if algorithm not in ("hxt","delaunay"):raise ValueError("Unknown tetrahedral algorithm")
    optimizer=data.get("optimizer","standard")
    if optimizer not in ("standard","relocate","netgen"):raise ValueError("Unknown tetrahedral optimizer")
    raw_budget=data.get("max_cells",180_000)
    if type(raw_budget) not in (int,float) or not math.isfinite(raw_budget) or not 1000<=raw_budget<=250000 or int(raw_budget)!=raw_budget:raise ValueError("Cell budget must be an integer 1000–250000")
    max_cells=int(raw_budget)
    # Volume/target spacing estimate conservative for tetrahedra; no solver discretization changes in viewer.
    est=m["volume_m3"]/(h*min_ratio)**3*9
    if est>max_cells:raise ValueError(f"Estimated {est:.0f} cells exceeds budget {max_cells}; choose a coarser size")
    gmsh.initialize()
    try:
        gmsh.model.add("fluid")
        tags=gmsh.model.occ.importShapes(str(folder/"fluid.step"))
        vols=[(dim,tag) for dim,tag in tags if dim==3]
        if len(vols)!=1:raise ValueError("Expected one fluid solid")
        gmsh.model.occ.synchronize()
        if m.get("meshable"):
            import hashlib
            if hashlib.sha256((folder/"fluid.step").read_bytes()).hexdigest()!=m["geometry_hash"]:raise ValueError("STEP file changed: reimport to refresh face mapping")
            if not data.get("fluid_confirmed"):raise ValueError("Confirm imported solid represents the fluid domain, not the pipe wall")
            assign=data.get("assignments",{})
            actual=topology(gmsh,vols)
            if [f["id"] for f in actual]!=[f["id"] for f in m["faces"]]:raise ValueError("Face topology changed; reimport STEP")
            for a,b in zip(actual,m["faces"]):
                if not math.isclose(a["area_mm2"],b["area_mm2"],rel_tol=1e-7,abs_tol=1e-5) or any(not math.isclose(x,y,rel_tol=1e-7,abs_tol=1e-5) for x,y in zip(a["center_mm"],b["center_mm"])):raise ValueError("Face signatures changed; reimport STEP")
            group_roles=validate_boundary_groups(assign,[f["id"] for f in actual],data.get("fluid_confirmed"))
            groups={}
            for tag,name in assign.items():groups.setdefault(name,[]).append(int(tag))
            m["boundary_roles"]=group_roles
            m["assignments"]=assign;m["preview_only"]=False
            gmsh.model.occ.dilate(vols,0,0,0,.001,.001,.001);gmsh.model.occ.synchronize()
        else:
            gmsh.model.occ.dilate(vols,0,0,0,.001,.001,.001);gmsh.model.occ.synchronize()
            groups={"inlet":[],"outlet":[],"wall":[]}
            for dim,tag in gmsh.model.getBoundary(vols,oriented=False):
                bb=gmsh.model.getBoundingBox(dim,tag);match=[]
                for name,(axis,val) in m["caps_mm"].items():
                    x=val*.001;tol=2e-6
                    if abs(bb[axis]-x)<tol and abs(bb[axis+3]-x)<tol:match.append(name)
                groups[match[0] if len(match)==1 else "wall"].append(tag)
            if not groups["inlet"] or not groups["outlet"] or not groups["wall"]:raise ValueError("Could not identify all boundary groups")
        for name,ids in groups.items():
            if not ids:continue
            k=gmsh.model.addPhysicalGroup(2,ids);gmsh.model.setPhysicalName(2,k,name)
        k=gmsh.model.addPhysicalGroup(3,[x[1] for x in vols]);gmsh.model.setPhysicalName(3,k,"fluid")
        gmsh.option.setNumber("General.NumThreads",2);gmsh.option.setNumber("Mesh.MeshSizeMin",h*min(.65,min_ratio));gmsh.option.setNumber("Mesh.MeshSizeMax",h);gmsh.option.setNumber("Mesh.Algorithm3D",10 if algorithm=="hxt" else 1);gmsh.option.setNumber("Mesh.MshFileVersion",4.1);gmsh.option.setNumber("Mesh.Binary",0)
        fields=[]
        if local_group!="none":
            surfaces=groups.get(local_group,[])
            if not surfaces:raise ValueError("Local sizing group contains no faces")
            dist=gmsh.model.mesh.field.add("Distance")
            gmsh.model.mesh.field.setNumbers(dist,"FacesList",surfaces)
            gmsh.model.mesh.field.setNumber(dist,"Sampling",100)
            threshold=gmsh.model.mesh.field.add("Threshold")
            for key,val in (("InField",dist),("SizeMin",h*local_ratio),("SizeMax",h),("DistMin",0),("DistMax",local_distance)):
                gmsh.model.mesh.field.setNumber(threshold,key,val)
            fields.append(threshold)
        if face_rule:
            dist=gmsh.model.mesh.field.add("Distance");gmsh.model.mesh.field.setNumbers(dist,"FacesList",face_rule["face_ids"]);gmsh.model.mesh.field.setNumber(dist,"Sampling",100)
            threshold=gmsh.model.mesh.field.add("Threshold")
            for key,val in (("InField",dist),("SizeMin",h*face_rule["ratio"]),("SizeMax",h),("DistMin",0),("DistMax",face_rule["distance_mm"]*.001)):gmsh.model.mesh.field.setNumber(threshold,key,val)
            fields.append(threshold)
        for box in boxes:
            region=gmsh.model.mesh.field.add("Box")
            for key,val in zip(("XMin","XMax","YMin","YMax","ZMin","ZMax"),box["bounds_mm"]):
                gmsh.model.mesh.field.setNumber(region,key,val*.001)
            for key,val in (("VIn",h*box["ratio"]),("VOut",h),("Thickness",box["transition_mm"]*.001)):
                gmsh.model.mesh.field.setNumber(region,key,val)
            fields.append(region)
        if len(fields)>1:
            combined=gmsh.model.mesh.field.add("Min")
            gmsh.model.mesh.field.setNumbers(combined,"FieldsList",fields)
            gmsh.model.mesh.field.setAsBackgroundMesh(combined)
        elif fields:gmsh.model.mesh.field.setAsBackgroundMesh(fields[0])
        gmsh.model.mesh.generate(3);gmsh.model.mesh.optimize("")
        if optimizer!="standard":gmsh.model.mesh.optimize({"relocate":"Relocate3D","netgen":"Netgen"}[optimizer],niter=3)
        _,ids,_=gmsh.model.mesh.getElements(3);n=sum(len(a) for a in ids)
        if n>max_cells:raise ValueError(f"Generated {n} cells exceeds configured budget {max_cells}")
        region_stats=mesh_regions_stats(gmsh,boxes,vols,n) if boxes else None;face_stats=mesh_face_statistics(gmsh,face_rule) if face_rule else None
        gmsh.write(str(folder/"fluid.msh"))
        m.update(mesh_cells=n,mesh_size_mm=h*1000,mesh_controls={"max_cells":max_cells,"algorithm":algorithm,"optimizer":optimizer,"local_group":local_group,"local_ratio":local_ratio,"local_distance_mm":local_distance*1000,**({"local_boxes":boxes} if "local_boxes" in data else {"local_box":boxes[0]} if boxes else {}),**({"local_faces":face_rule} if face_rule else {})},boundaries={name:len(ids) for name,ids in groups.items()})
        m.pop("mesh_region_stats",None);m.pop("mesh_regions_stats",None);m.pop("mesh_face_stats",None)
        if face_stats is not None:m["mesh_face_stats"]=face_stats
        if region_stats is not None:
            if "local_boxes" in data:m["mesh_regions_stats"]=region_stats
            else:m["mesh_region_stats"]={k:v for k,v in region_stats["regions"][0].items() if k not in ("region","box")}
        (folder/"cad-meta.json").write_text(json.dumps(m,indent=2),encoding="utf-8")
    finally:gmsh.finalize()

def topology(gmsh,vols):
    faces=[]
    for dim,tag in sorted(gmsh.model.getBoundary(vols,oriented=False)):
        faces.append({"id":tag,"type":gmsh.model.getType(dim,tag),"area_mm2":gmsh.model.occ.getMass(dim,tag),"center_mm":list(gmsh.model.occ.getCenterOfMass(dim,tag)),"bounds_mm":list(gmsh.model.getBoundingBox(dim,tag))})
    return faces

def inspect_step(folder,meta):
    import gmsh,hashlib
    gmsh.initialize()
    try:
        gmsh.model.add("imported")
        tags=gmsh.model.occ.importShapes(str(folder/"fluid.step"))
        gmsh.model.occ.synchronize();vols=gmsh.model.getEntities(3)
        if len(vols)!=1:return
        faces=topology(gmsh,vols)
        if not faces or len(faces)>200:return
        box=gmsh.model.getBoundingBox(*vols[0]);extent=max(box[i+3]-box[i] for i in range(3))
        if not 1e-6<extent<100000:return
        volume=gmsh.model.occ.getMass(*vols[0])
        if not math.isfinite(volume) or volume<=0:return
        gmsh.option.setNumber("General.NumThreads",2)
        gmsh.option.setNumber("Mesh.MeshSizeMin",max(extent/55,0.001))
        gmsh.option.setNumber("Mesh.MeshSizeMax",max(extent/26,0.002))
        gmsh.model.mesh.generate(2)
        node_tags,coords,_=gmsh.model.mesh.getNodes()
        nodes={int(t):[float(coords[i*3+j])*.001 for j in range(3)] for i,t in enumerate(node_tags)}
        positions=[];face_tags=[]
        for face in faces:
            types,_,connectivity=gmsh.model.mesh.getElements(2,face["id"])
            count=0
            for typ,conn in zip(types,connectivity):
                if int(typ)!=2:raise ValueError("Expected linear surface triangles")
                for i in range(0,len(conn),3):
                    for j in range(3):positions.extend(nodes[int(conn[i+j])])
                    count+=1
                    face_tags.append(face["id"])
            if not count:raise ValueError("No surface triangulation for a face")
            if len(face_tags)>100000:raise ValueError("Face preview exceeds 100k triangles")
        (folder/"face-preview.json").write_text(json.dumps({"positions":positions,"face_tags":face_tags},separators=(",",":")),encoding="utf-8")
        meta.update(meshable=True,faces=faces,volume_m3=volume*1e-9,cad_valid=True,geometry_hash=hashlib.sha256((folder/"fluid.step").read_bytes()).hexdigest(),suggested_size_mm=max(1,min(250,extent/25)))
    finally:gmsh.finalize()

def import_step(data,folder):
    import cadquery as cq
    model=cq.importers.importStep(str(folder/"source.step"))
    shapes=model.vals()
    if not shapes:raise ValueError("STEP contains no geometry")
    cq.exporters.export(model,str(folder/"fluid.stl"),tolerance=.12,angularTolerance=.12)
    b=model.val().BoundingBox()
    meta={"parameters":{"shape":"imported"},"cad_valid":False,"preview_only":True,"meshable":False,"bounds_m":[b.xmin*.001,b.xmax*.001,b.ymin*.001,b.ymax*.001,b.zmin*.001,b.zmax*.001],"volume_m3":None,"cad_units":"mm","mesh_units":"m","wall_available":False,"source":"STEP","source_units":"STEP"}
    # Only a valid single closed B-Rep is eligible; assemblies and open surfaces remain preview-only.
    solids=[solid for shape in shapes for solid in shape.Solids()]
    if len(solids)==1 and len(shapes)==1 and solids[0].isValid() and solids[0].Volume()>0:
        try:inspect_step(folder,meta)
        except Exception as e:meta["mesh_error"]=str(e)
    else:meta["mesh_error"]="Requires exactly one valid closed solid representing the fluid volume."
    if meta.get("cad_valid"):add_edges(folder,meta)
    (folder/"cad-meta.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
def replay(data,folder):
    import shutil,tempfile
    base=data.get("base");steps=data.get("steps")
    if not isinstance(base,dict) or not isinstance(steps,list) or len(steps)>16:
        raise ValueError("Parametric rebuild supports one base and at most 16 features")
    allowed={"hole","hole_pattern","circular_holes","cut","union","translate","rotate","mirror"}
    if any(not isinstance(step,dict) or step.get("operation") not in allowed for step in steps):
        raise ValueError("Only position-based holes, patterns, cuts, unions and rigid transformations can be replayed; edge-dependent operations need manual reselection")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        root=Path(tmp);active=root/"base";active.mkdir();build(base,active)
        for index,step in enumerate(steps):
            nxt=root/f"step-{index+1}";nxt.mkdir()
            shutil.copy2(active/"fluid.step",nxt/"source.step");shutil.copy2(active/"cad-meta.json",nxt/"source-cad.json")
            if (active/"wall.step").is_file():shutil.copy2(active/"wall.step",nxt/"source-wall.step")
            try:make_feature(step,nxt)
            except Exception as exc:raise ValueError(f"Feature {index+1} ({step['operation']}) failed: {exc}") from exc
            active=nxt
        for name in ("fluid.step","fluid.stl","wall.step","wall.stl","face-preview.json","cad-meta.json"):
            if (active/name).is_file():shutil.copy2(active/name,folder/name)
        m=json.loads((folder/"cad-meta.json").read_text());m["operation"]="rebuild"
        (folder/"cad-meta.json").write_text(json.dumps(m,indent=2),encoding="utf-8")

def map_boundaries(data,folder):
    """Native Gmsh face catalogue on exact cloned STEP; no OCC geometry edit."""
    import hashlib
    m=json.loads((folder/"cad-meta.json").read_text(encoding="utf8"))
    source=folder/"fluid.step";digest=hashlib.sha256(source.read_bytes()).hexdigest()
    if set(data)!={"geometry_hash"} or data["geometry_hash"]!=digest or m.get("meshable") or not m.get("cad_valid"):raise ValueError("Mapped or stale native solid; select a valid unmapped geometry")
    volume=m.get("volume_m3")
    wall=folder/"wall.step"
    wall_sha=hashlib.sha256(wall.read_bytes()).hexdigest() if wall.is_file() else None
    if m.get("wall_available") and wall_sha is None:raise ValueError("Separate wall source unavailable")
    old_caps=m.get("caps_mm",{})
    inspect_step(folder,m)
    if not m.get("meshable") or not m.get("faces") or m.get("geometry_hash")!=digest:raise ValueError("Native face catalogue could not be generated; previous geometry preserved")
    if not math.isclose(m["volume_m3"],volume,rel_tol=1e-7,abs_tol=1e-12) or hashlib.sha256(source.read_bytes()).hexdigest()!=digest or (wall_sha and hashlib.sha256(wall.read_bytes()).hexdigest()!=wall_sha):raise ValueError("Face mapping changed native geometry or volume")
    # Suggest original primitive cap mapping only if one exact matching
    # plane per inlet and outlet. Other groups are not silently inferred.
    candidate={};caps={"inlet":[],"outlet":[]}
    for f in m["faces"]:
        matches=[]
        for name,v in old_caps.items():
            if name not in caps or not isinstance(v,list) or len(v)!=2:continue
            a,x=v;b=f["bounds_mm"];tol=.002
            if abs(b[a]-x)<tol and abs(b[a+3]-x)<tol:matches.append(name)
        if len(matches)==1:caps[matches[0]].append(f["id"])
        candidate[str(f["id"])]=matches[0] if len(matches)==1 else "wall"
    if all(len(v)==1 for v in caps.values()):m["draft_assignments"]=candidate;m["draft_confirmed"]=False
    else:m.pop("draft_assignments",None);m.pop("draft_confirmed",None)
    for k in ("mesh_cells","mesh_size_mm","mesh_controls","boundaries","boundary_roles","assignments","mesh_region_stats","mesh_regions_stats","mesh_face_stats"):m.pop(k,None)
    m.update(operation="map_boundaries",preview_only=True,boundary_mapping_proof={"original_step_sha256":digest,"wall_step_sha256":wall_sha,"previous_volume_m3":volume,"mapped_volume_m3":m["volume_m3"],"face_count":len(m["faces"])})
    (folder/"cad-meta.json").write_text(json.dumps(m,indent=2),encoding="utf8")

def scan_edges(data,folder):
    rows,digest=edge_catalogue(folder/"fluid.step")
    (folder/"edge-info.json").write_text(json.dumps({"edges":rows,"edge_hash":digest},indent=2),encoding="utf-8")

def main():
    ap=argparse.ArgumentParser();ap.add_argument("kind",choices=["build","mesh","import-step","feature","replay","edges","workplanes","map-boundaries"]);ap.add_argument("folder",type=Path);ap.add_argument("--input",required=True,type=Path);a=ap.parse_args()
    folder=a.folder.resolve();folder.mkdir(exist_ok=True,parents=True);data=json.loads(a.input.read_text())
    {"build":build,"mesh":mesh,"import-step":import_step,"feature":make_feature,"replay":replay,"edges":scan_edges,"workplanes":scan_workplanes,"map-boundaries":map_boundaries}[a.kind](data,folder)
    print("CAD_WORKER_OK",flush=True)
if __name__=="__main__":main()

