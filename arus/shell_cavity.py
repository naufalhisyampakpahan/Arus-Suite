"""Exact native inward shell and complementary fluid cavity of a selected envelope."""
from __future__ import annotations
import math
def normalize(data,faces,digest):
    if not isinstance(data,dict) or set(data)!={"operation","face_hash","face_ids","thickness_mm"} or data["operation"]!="shell_cavity" or data.get("face_hash")!=digest:raise ValueError("Stale or invalid shell face reference; choose current STEP faces")
    ids=data["face_ids"];t=data["thickness_mm"]
    if not isinstance(ids,list) or not 1<=len(ids)<=6 or any(type(i) is not int or not 1<=i<=len(faces) or not faces[i-1]["planar"] for i in ids) or len(set(ids))!=len(ids) or len(ids)>=len(faces):raise ValueError("Choose 1–6 distinct planar openings, leaving at least one wall face")
    if type(t) not in (int,float) or not .5<=t<=100 or not math.isfinite(t):raise ValueError("Inward shell thickness must be 0.5–100 mm")
    return {"operation":"shell_cavity","face_hash":digest,"face_ids":ids,"thickness_mm":float(t)}
def volume(s):return float(s.Volume()) if s is not None else 0.
def close(a,b):return math.isclose(a,b,rel_tol=1e-7,abs_tol=1e-5)
def make_shell(outer,params):
    """OCC shell, subtract to derive fluid cavity; validate material partition and cap footprints."""
    before=outer.Volume();faces=outer.Faces();selected=[faces[i-1] for i in params["face_ids"]]
    t=params["thickness_mm"];bounds=outer.BoundingBox()
    if t>=min(bounds.xlen,bounds.ylen,bounds.zlen):raise ValueError("Shell thickness exceeds smallest envelope dimension")
    try:
        wall=outer.shell(selected,-t,kind="intersection").clean()
        if len(wall.Solids())!=1 or not wall.isValid() or not 0<wall.Volume()<before:raise ValueError("Invalid inward wall")
        cavity=outer.cut(wall).clean()
        if len(cavity.Solids())!=1 or not cavity.isValid() or not 0<cavity.Volume()<before:raise ValueError("Invalid or disconnected cavity")
        wall=wall.Solids()[0];cavity=cavity.Solids()[0]
        wv,cv=wall.Volume(),cavity.Volume();overlap=volume(wall.intersect(cavity))
        if not close(wv+cv,before) or overlap>max(1e-5,before*1e-7) or not close(volume(outer.intersect(wall)),wv) or not close(volume(outer.intersect(cavity)),cv):raise ValueError("Shell/cavity do not form a disjoint partition of the envelope")
        caps=[];seen=set()
        for idx,face in zip(params["face_ids"],selected):
            matches=[]
            for j,f in enumerate(cavity.Faces(),1):
                if f.geomType()!="PLANE":continue
                ar=sum(g.Area() for g in face.intersect(f).Faces())
                if ar>1e-5 and close(ar,f.Area()):matches.append((j,f))
            if len(matches)!=1 or matches[0][0] in seen:raise ValueError("Opening does not map uniquely to a native cavity cap")
            j,f=matches[0];seen.add(j);caps.append({"source_face_id":idx,"cavity_face_id":j,"center_mm":list(f.Center().toTuple()),"area_mm2":f.Area()})
    except Exception as e:
        raise ValueError("Native inward shell rejected; reduce thickness or reselect planar openings. Prior solid preserved. ("+type(e).__name__+": "+str(e)+")") from e
    return cavity,wall,{"envelope_volume_mm3":before,"fluid_volume_mm3":cv,"wall_volume_mm3":wv,"overlap_volume_mm3":overlap,"relative_partition_error":abs(cv+wv-before)/before,"openings":caps,"thickness_mm":t}
