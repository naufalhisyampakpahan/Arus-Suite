"""Conformal non-overlapping STEP solid regions -> native Gmsh 4.1 mesh.
Only closed touching solid volumes. Never assigns physical fluid/solid types.
"""
import json,math,sys,hashlib
from pathlib import Path
def build(folder,h_mm,budget,algorithm="hxt"):
    import gmsh
    h=float(h_mm)
    if not math.isfinite(h) or not .1<=h<=1000 or type(budget) is not int or not 1000<=budget<=250000:raise ValueError("Element size 0.1–1000 mm; cell budget 1000–250000")
    if algorithm not in ("hxt","delaunay"):raise ValueError("Choose HXT or Delaunay")
    src=folder/"multizone-source.step"
    gmsh.initialize()
    try:
        gmsh.option.setNumber("General.NumThreads",2)
        gmsh.model.add("multizone")
        gmsh.model.occ.importShapes(str(src))
        gmsh.model.occ.synchronize()
        vols=sorted(gmsh.model.getEntities(3))
        if not 2<=len(vols)<=8:raise ValueError("Choose a STEP with 2–8 closed touching solids")
        volumes=[gmsh.model.occ.getMass(*x) for x in vols]
        if any(not math.isfinite(v) or v<=1e-9 for v in volumes):raise ValueError("Invalid STEP solid volume")
        centres=[tuple(gmsh.model.occ.getCenterOfMass(*x)) for x in vols]
        orig=sum(volumes)
        # Volume estimate is a conservative preflight, not a guarantee; final native cell count is checked.
        estimate=math.ceil(8*orig/h**3)
        if estimate>budget:raise ValueError(f"Estimated {estimate} cells exceeds budget; increase element size")
        out,mapping=gmsh.model.occ.fragment(vols[:1],vols[1:],removeObject=True,removeTool=True)
        gmsh.model.occ.synchronize()
        if len(mapping)!=len(vols) or any(len([v for v in row if v[0]==3])!=1 for row in mapping):raise ValueError("Overlapping/split solids are not supported; provide conformal non-overlapping closed volumes")
        mapped=[next(v for v in row if v[0]==3) for row in mapping]
        if len(set(mapped))!=len(vols) or set(mapped)!=set(gmsh.model.getEntities(3)):raise ValueError("Ambiguous region mapping after fragmentation")
        if any(abs(gmsh.model.occ.getMass(*v)/old-1)>1e-6 for v,old in zip(mapped,volumes)):raise ValueError("Overlapping volumes or region geometry changed")
        ordered=sorted(range(len(mapped)),key=lambda i:centres[i])
        gmsh.model.occ.dilate(mapped,0,0,0,.001,.001,.001);gmsh.model.occ.synchronize()
        # Determine shared topology from actual OCC adjacency, not identical bounding boxes.
        owners={};per={}
        for i in ordered:
            tag=mapped[i][1];name="zone_"+str(ordered.index(i)+1)
            per[tag]=name
            for dim,f in gmsh.model.getBoundary([(3,tag)],oriented=False):
                if dim==2:owners.setdefault(f,set()).add(tag)
        if any(len(v)>2 for v in owners.values()):raise ValueError("Non-manifold interface")
        adj={x:set() for x in per}
        for own in owners.values():
            if len(own)==2:
                a,b=own;adj[a].add(b);adj[b].add(a)
        reachable={next(iter(adj))}
        for _ in adj:reachable |= {b for a in list(reachable) for b in adj[a]}
        if len(reachable)!=len(adj):raise ValueError("Solids are disconnected; conformal CFD requires shared faces")
        # All exterior faces get separate boundary groups. Internal interface faces
        # intentionally have no physical boundary group (they remain interior).
        exterior=[]
        for tag,zone in per.items():
            k=gmsh.model.addPhysicalGroup(3,[tag]);gmsh.model.setPhysicalName(3,k,zone)
            faces=sorted((f for f,own in owners.items() if own=={tag}),key=lambda f:tuple(gmsh.model.occ.getCenterOfMass(2,f)))
            for i,f in enumerate(faces,1):
                name=f"{zone}_face_{i}";k=gmsh.model.addPhysicalGroup(2,[f]);gmsh.model.setPhysicalName(2,k,name)
                exterior.append({"name":name,"zone":zone,"centre_m":list(gmsh.model.occ.getCenterOfMass(2,f)),"area_m2":gmsh.model.occ.getMass(2,f)})
        if not exterior or len(exterior)>120:raise ValueError("Exterior face count must be 1–120")
        gmsh.option.setNumber("Mesh.MeshSizeMin",h*.001*.65)
        gmsh.option.setNumber("Mesh.MeshSizeMax",h*.001)
        gmsh.option.setNumber("Mesh.Algorithm3D",10 if algorithm=="hxt" else 1)
        gmsh.option.setNumber("Mesh.MshFileVersion",4.1);gmsh.option.setNumber("Mesh.Binary",0)
        gmsh.model.mesh.generate(3);gmsh.model.mesh.optimize("")
        counts={name:sum(len(ids) for ids in gmsh.model.mesh.getElements(3,tag)[1]) for tag,name in per.items()}
        n=sum(counts.values())
        if n>budget or any(v<=0 for v in counts.values()):raise ValueError("Native mesh cell count exceeds budget or empty region")
        gmsh.write(str(folder/"multizone.msh"))
        meta={"schema":1,"source_sha256":hashlib.sha256(src.read_bytes()).hexdigest(),"mesh_sha256":hashlib.sha256((folder/"multizone.msh").read_bytes()).hexdigest(),"source":src.name,"mesh":"multizone.msh","cells":n,"mesher":algorithm,"element_mm":h,"volume_m3":orig*1e-9,"zones":[{"name":per[mapped[i][1]],"volume_m3":volumes[i]*1e-9,"cells":counts[per[mapped[i][1]]]} for i in ordered],"interfaces":[{"regions":sorted(per[t] for t in own),"area_m2":gmsh.model.occ.getMass(2,f)} for f,own in owners.items() if len(own)==2],"boundaries":exterior}
        (folder/"multizone-meta.json").write_text(json.dumps(meta,indent=2),encoding="utf-8")
        return meta
    finally:gmsh.finalize()
if __name__=="__main__":
    try:
        folder=Path(sys.argv[1]).resolve();d=json.loads((folder/"multi-input.json").read_text(encoding="utf-8"));print(json.dumps(build(folder,d["size_mm"],d["budget"],d["algorithm"])))
    except Exception as e:print("MULTIZONE ERROR: "+str(e),file=sys.stderr);sys.exit(1)
