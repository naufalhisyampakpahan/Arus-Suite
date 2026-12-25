"""Optional separate CAD/meshing worker. No runtime dependency when viewer-only.
Accepts a fixed parametric JSON schema, never executes user scripts.
"""
from __future__ import annotations
import argparse,json,math,sys
from pathlib import Path

def number(d,key,lo,hi,default=None):
    v=float(d.get(key,default))
    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f"{key}: expected {lo}..{hi} mm")
    return v

def dimensions(d):
    kind=d.get("shape")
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
    if kind=="circle_extrude":
        cx=number(d,"cx",-1000,1000,0);cy=number(d,"cy",-1000,1000,0);r=number(d,"radius",3,500,30)
        if abs(cx)+r>1000 or abs(cy)+r>1000:raise ValueError("Circle outside sketch bounds")
        return {"shape":kind,"cx":cx,"cy":cy,"radius":r,"height":number(d,"height",10,1000,150)}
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
        return {"shape":kind,"points":p,"height":number(d,"height",10,1000,150)}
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
            pts,_=e.sample(min(36,max(4,int(length/10)+2)))
            points=[[v.x*.001,v.y*.001,v.z*.001] for v in pts]
        except Exception:pass
        rows.append({"id":i,"type":e.geomType(),"length_mm":length,"center_mm":[c.x,c.y,c.z],"points_m":points})
    return rows,hashlib.sha256(path.read_bytes()).hexdigest()

def add_edges(folder,meta):
    try:meta["edges"],meta["edge_hash"]=edge_catalogue(folder/"fluid.step")
    except Exception as e:meta["edge_error"]=str(e)

def make_feature(data,folder):
    import cadquery as cq,hashlib
    op=data.get("operation")
    allowed=("hole","cut","union","fillet","chamfer","revolve")
    if op not in allowed:raise ValueError("Unsupported CAD feature")
    parent={}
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
        if op=="hole":
            x=number(data,"x",-2000,2000,0);y=number(data,"y",-2000,2000,0);r=number(data,"radius",.5,500,10)
            tool=cq.Solid.makeCylinder(r,bb.zlen+2,cq.Vector(x,y,bb.zmin-1),cq.Vector(0,0,1));f=a.cut(tool).clean()
            args={"x":x,"y":y,"radius":r,"axis":"Z"}
        elif op in ("cut","union"):
            x,y,z=[number(data,k,-2000,2000,0) for k in ("x","y","z")]
            dx,dy,dz=[number(data,k,1,2000,20) for k in ("dx","dy","dz")]
            tool=cq.Solid.makeBox(dx,dy,dz,cq.Vector(x,y,z));f=(a.cut(tool) if op=="cut" else a.fuse(tool)).clean()
            args={"x":x,"y":y,"z":z,"dx":dx,"dy":dy,"dz":dz}
        else:
            amount=number(data,"amount",.1,100,2);ids=data.get("edges")
            if not isinstance(ids,list) or not 1<=len(ids)<=50 or any(type(i) is not int for i in ids) or len(set(ids))!=len(ids):raise ValueError("Select 1–50 distinct edges")
            rows,digest=edge_catalogue(source);expected=parent.get("edges")
            if not expected or digest!=parent.get("edge_hash") or len(rows)!=len(expected):raise ValueError("Edge catalogue no longer matches this STEP revision")
            for current,prior in zip(rows,expected):
                if current["id"]!=prior["id"] or current["type"]!=prior["type"] or not math.isclose(current["length_mm"],prior["length_mm"],rel_tol=1e-7,abs_tol=1e-5) or any(not math.isclose(x,y,rel_tol=1e-7,abs_tol=1e-5) for x,y in zip(current["center_mm"],prior["center_mm"])):raise ValueError("Edge signatures changed")
            edges=a.Edges()
            if any(i<1 or i>len(edges) for i in ids):raise ValueError("Unknown edge")
            selected=[edges[i-1] for i in ids]
            f=(a.fillet(amount,selected) if op=="fillet" else a.chamfer(amount,None,selected)).clean()
            args={"amount":amount,"edges":ids}
    solids=f.Solids()
    if len(solids)!=1 or not f.isValid() or f.Volume()<=1e-6:raise ValueError("Feature did not produce one valid connected solid")
    f=solids[0];after=f.Volume()
    if before is not None:
        if op=="union" and after<=before+max(1e-6,before*1e-8):raise ValueError("Union must add volume and connect to the solid")
        if op in ("hole","cut") and after>=before-max(1e-6,before*1e-8):raise ValueError("Tool does not remove material; check position/dimensions")
        if op in ("fillet","chamfer") and abs(after-before)<max(1e-6,before*1e-8):raise ValueError("Feature produced no volume change")
    cq.exporters.export(cq.Workplane(obj=f),str(folder/"fluid.step"))
    cq.exporters.export(cq.Workplane(obj=f),str(folder/"fluid.stl"),tolerance=.12,angularTolerance=.12)
    b=f.BoundingBox();chain=list(parent.get("feature_chain",[]))[-49:]
    chain.append({"operation":op,"parameters":args,"before_mm3":before,"after_mm3":after})
    meta={"parameters":{"shape":"imported"},"cad_valid":True,"preview_only":True,"meshable":False,"bounds_m":[b.xmin*.001,b.xmax*.001,b.ymin*.001,b.ymax*.001,b.zmin*.001,b.zmax*.001],"volume_m3":after*1e-9,"cad_units":"mm","mesh_units":"m","wall_available":False,"source":"STEP","source_units":"STEP","feature_chain":chain,"operation":op}
    try:inspect_step(folder,meta)
    except Exception as e:meta["mesh_error"]=str(e)
    add_edges(folder,meta)
    (folder/"cad-meta.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")

def build(data,folder):
    import cadquery as cq
    p=dimensions(data);kind=p["shape"];V=cq.Vector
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
    elif kind=="circle_extrude":
        r,h=p["radius"],p["height"];f=cyl(r,h,(p["cx"],p["cy"],0),(0,0,1))
        exact=math.pi*r*r*h;caps={"inlet":[2,0],"outlet":[2,h]}
    else:
        pts=p["points"];h=p["height"];f=cq.Workplane("XY").polyline(pts).close().extrude(h).val()
        area=abs(sum(pts[i][0]*pts[(i+1)%len(pts)][1]-pts[(i+1)%len(pts)][0]*pts[i][1] for i in range(len(pts))))/2
        exact=area*h;caps={"inlet":[2,0],"outlet":[2,h]}
    solids=f.Solids() if hasattr(f,"Solids") else []
    volume=f.Volume()
    if not f.isValid() or len(solids)!=1 or volume<=0 or abs(volume-exact)/exact>1e-6:raise ValueError("CAD solid or analytical volume validation failed")
    bbox=f.BoundingBox()
    if wall is not None:
        if not wall.isValid() or wall.Volume()<=1e-5:raise ValueError("Pipe wall validation failed")
        cq.exporters.export(wrap(wall),str(folder/"wall.step"));cq.exporters.export(wrap(wall),str(folder/"wall.stl"),tolerance=.12,angularTolerance=.12)
    cq.exporters.export(wrap(f),str(folder/"fluid.step"));cq.exporters.export(wrap(f),str(folder/"fluid.stl"),tolerance=.12,angularTolerance=.12)
    m={"parameters":p,"caps_mm":caps,"volume_m3":volume*1e-9,"analytical_volume_m3":exact*1e-9,"bounds_m":[bbox.xmin*.001,bbox.xmax*.001,bbox.ymin*.001,bbox.ymax*.001,bbox.zmin*.001,bbox.zmax*.001],"cad_valid":True,"cad_units":"mm","mesh_units":"m","wall_available":wall is not None}
    add_edges(folder,m)
    (folder/"cad-meta.json").write_text(json.dumps(m,indent=2),encoding="utf-8")

def mesh(data,folder):
    import gmsh
    m=json.loads((folder/"cad-meta.json").read_text())
    h=number(data,"mesh_size",1,250,15)*.001
    local_group=data.get("local_group","none")
    if local_group not in ("none","wall","inlet","outlet","symmetry"):raise ValueError("Unknown local sizing group")
    local_ratio=number(data,"local_ratio",.25,1,.6) if local_group!="none" else 1.0
    local_distance=number(data,"local_distance_mm",1,1000,20)*.001 if local_group!="none" else 0.0
    algorithm=data.get("algorithm","hxt")
    if algorithm not in ("hxt","delaunay"):raise ValueError("Unknown tetrahedral algorithm")
    max_cells=max(1000,min(int(data.get("max_cells",180_000)),250_000))
    # Volume/target spacing estimate conservative for tetrahedra; no solver discretization changes in viewer.
    est=m["volume_m3"]/(h*local_ratio)**3*9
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
            if set(assign)!=set(str(f["id"]) for f in actual):raise ValueError("Assign every imported face")
            groups={}
            for tag,name in assign.items():
                if name not in ("inlet","outlet","wall","symmetry"):raise ValueError("Unknown face group")
                groups.setdefault(name,[]).append(int(tag))
            if not groups.get("inlet") or not groups.get("outlet"):raise ValueError("For this flow setup assign at least one inlet and one outlet")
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
        gmsh.option.setNumber("General.NumThreads",2);gmsh.option.setNumber("Mesh.MeshSizeMin",h*min(.65,local_ratio));gmsh.option.setNumber("Mesh.MeshSizeMax",h);gmsh.option.setNumber("Mesh.Algorithm3D",10 if algorithm=="hxt" else 1);gmsh.option.setNumber("Mesh.MshFileVersion",4.1);gmsh.option.setNumber("Mesh.Binary",0)
        if local_group!="none":
            surfaces=groups.get(local_group,[])
            if not surfaces:raise ValueError("Local sizing group contains no faces")
            dist=gmsh.model.mesh.field.add("Distance")
            gmsh.model.mesh.field.setNumbers(dist,"FacesList",surfaces)
            gmsh.model.mesh.field.setNumber(dist,"Sampling",100)
            threshold=gmsh.model.mesh.field.add("Threshold")
            for key,val in (("InField",dist),("SizeMin",h*local_ratio),("SizeMax",h),("DistMin",0),("DistMax",local_distance)):
                gmsh.model.mesh.field.setNumber(threshold,key,val)
            gmsh.model.mesh.field.setAsBackgroundMesh(threshold)
        gmsh.model.mesh.generate(3);gmsh.model.mesh.optimize("")
        _,ids,_=gmsh.model.mesh.getElements(3);n=sum(len(a) for a in ids)
        if n>max_cells:raise ValueError(f"Generated {n} cells exceeds configured budget {max_cells}")
        gmsh.write(str(folder/"fluid.msh"))
        m.update(mesh_cells=n,mesh_size_mm=h*1000,mesh_controls={"algorithm":algorithm,"local_group":local_group,"local_ratio":local_ratio,"local_distance_mm":local_distance*1000},boundaries={name:len(ids) for name,ids in groups.items()})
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
def scan_edges(data,folder):
    rows,digest=edge_catalogue(folder/"fluid.step")
    (folder/"edge-info.json").write_text(json.dumps({"edges":rows,"edge_hash":digest},indent=2),encoding="utf-8")

def main():
    ap=argparse.ArgumentParser();ap.add_argument("kind",choices=["build","mesh","import-step","feature","edges"]);ap.add_argument("folder",type=Path);ap.add_argument("--input",required=True,type=Path);a=ap.parse_args()
    folder=a.folder.resolve();folder.mkdir(exist_ok=True,parents=True);data=json.loads(a.input.read_text())
    {"build":build,"mesh":mesh,"import-step":import_step,"feature":make_feature,"edges":scan_edges}[a.kind](data,folder)
    print("CAD_WORKER_OK",flush=True)
if __name__=="__main__":main()

