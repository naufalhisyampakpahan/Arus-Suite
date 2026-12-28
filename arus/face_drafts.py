"""Revision-scoped planar face sketch drafts, separate from the ordinary XY draft.

The server derives the reference frame from actual STEP, never client axes.
Save is local draft storage, not CAD validation, replay or feature execution.
"""
from __future__ import annotations
import hashlib,json,math,re,uuid
from datetime import datetime,timezone
from pathlib import Path
from .core import atomic_write
from .cad_worker import dimensions

LIMIT=32
MAX_BYTES=512*1024
FRAME_KEYS=("center_mm","normal","x_dir","y_dir")
def _hex(value,n):
    return isinstance(value,str) and re.fullmatch("[0-9a-f]{"+str(n)+"}",value) is not None
def _key(h,i):
    return hashlib.sha256(f"{h}:{i}".encode()).hexdigest()[:32]
def _frame(row):
    if not row or row.get("planar") is not True:raise ValueError("Select a planar face")
    result={k:row.get(k) for k in FRAME_KEYS}
    for v in result.values():
        if not isinstance(v,list) or len(v)!=3 or any(type(x) not in (int,float) or not math.isfinite(x) for x in v):
            raise ValueError("Invalid native plane frame")
    return result
def _number(v,lo,hi):
    return type(v) in (int,float) and lo<=v<=hi and math.isfinite(v)
def _point(p):
    return isinstance(p,list) and len(p)==2 and all(_number(x,-1000,1000) for x in p)
def normalize_face_sketch(w,d):
    if not isinstance(d,dict) or set(d)-{"mode","points","center","radius","height","snap","closed","plane","offset","holes","polygon_holes","inner_draft","corner_features","constraints","lockWidth","lockHeight"}:
        raise ValueError("Unsupported face draft keys")
    mode=d.get("mode");pts=d.get("points");center=d.get("center");closed=d.get("closed")
    if mode not in ("polygon","rectangle","circle") or type(closed) is not bool or not isinstance(pts,list) or len(pts)>20 or any(not _point(p) for p in pts) or len(set(map(tuple,pts)))!=len(pts):
        raise ValueError("Invalid face draft points or profile")
    if center is not None and not _point(center):raise ValueError("Invalid circle center")
    if (not _number(d.get("height"),10,1000) or not _number(d.get("radius"),0,500) or
        type(d.get("snap")) not in (int,float) or d["snap"] not in (0,1,2,5,10,20) or
        d.get("plane","XY")!="XY" or not _number(d.get("offset",0),0,0) or d.get("holes",[])!=[] or d.get("polygon_holes",[])!=[] or d.get("inner_draft",[])!=[] or d.get("corner_features",[])!=[]):
        raise ValueError("Face draft requires fixed UV plane, valid height/radius/snap and no inner holes")
    for k in ("lockWidth","lockHeight"):
        if k in d and type(d[k]) is not bool:raise ValueError("Invalid rectangle lock")
    if mode=="circle":
        if pts or center is None or (not closed and d["radius"]!=0):raise ValueError("Place circle center first; no polygon points")
        if closed:dimensions({"shape":"circle_extrude","cx":center[0],"cy":center[1],"radius":d["radius"],"height":d["height"]})
    else:
        if center is not None or d["radius"]!=0 or not pts:raise ValueError("Place a point first; no circle center/radius")
        if mode=="rectangle":
            if len(pts)!=(2 if closed else 1):raise ValueError("Rectangle needs one open or two closed corners")
            if closed:
                (x,y),(u,v)=pts
                dimensions({"shape":"extrude","points":[[x,y],[u,y],[u,v],[x,v]],"height":d["height"]})
        elif closed:dimensions({"shape":"extrude","points":pts,"height":d["height"]})
    out=w.normalize_sketch({**d,"plane":"XY","offset":0,"holes":[],"constraints":d.get("constraints",[])})
    # Preserve UX flags in normalized form; they do not constrain other profile types.
    if mode!="rectangle":out.update(lockWidth=False,lockHeight=False)
    else:out.update(lockWidth=d.get("lockWidth",False),lockHeight=d.get("lockHeight",False))
    return out

def _read(w,path):
    if not path.exists():return []
    if path.stat().st_size>MAX_BYTES:raise ValueError("Face draft store exceeds size limit; preserve file for recovery")
    try:
        data=json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data,dict) or data.get("version")!=1 or data.get("project_id")!=w.project.folder.name:raise ValueError()
        rows=data["drafts"]
        if not isinstance(rows,list) or len(rows)>LIMIT:raise ValueError()
        seen=set()
        for r in rows:
            if not isinstance(r,dict) or not _hex(r.get("id"),32) or not _hex(r.get("version"),32) or not _hex(r.get("face_hash"),64) or type(r.get("face_id")) is not int or not 1<=r["face_id"]<=200 or r["id"]!=_key(r["face_hash"],r["face_id"]) or r["id"] in seen or r.get("operation") not in ("join","cut"):raise ValueError()
            if not isinstance(r.get("origin_revision"),str) or not re.fullmatch(r"geometry/[A-Za-z0-9_-]+",r["origin_revision"]):raise ValueError()
            if not isinstance(r.get("updated_at"),str) or len(r["updated_at"])>60:raise ValueError()
            if _frame({"planar":True,**r["frame"]})!=r["frame"]:raise ValueError()
            if normalize_face_sketch(w,r["sketch"])!=r["sketch"]:raise ValueError()
            seen.add(r["id"])
        return rows
    except (ValueError,TypeError,KeyError,AttributeError,OverflowError,RecursionError) as e:raise ValueError("Face draft store is invalid; original file preserved for recovery") from e

def _write(w,path,rows):
    raw=json.dumps({"version":1,"project_id":w.project.folder.name,"drafts":rows},ensure_ascii=False,allow_nan=False,indent=2)
    if len(raw.encode("utf-8"))>MAX_BYTES:raise ValueError("Face draft store exceeds 512 KiB")
    atomic_write(path,raw)
def face_draft_action(w,data):
    if not isinstance(data,dict):raise ValueError("Invalid face draft request")
    action=data.get("action")
    allowed={"list":{"action"},"save":{"action","face_hash","face_id","operation","sketch","expected_version"},"restore":{"action","id","expected_version"},"discard":{"action","id","expected_version"}}
    if not isinstance(action,str) or action not in allowed or set(data)!=allowed[action]:raise ValueError("Invalid face draft action/keys")
    path=w.project.folder/"face-sketch-drafts.json";rows=_read(w,path)
    catalog=w.cad_workplanes();h=catalog["face_hash"];faces={f["id"]:f for f in catalog["faces"]}
    def restorable(r):
        f=faces.get(r["face_id"])
        return r["face_hash"]==h and f is not None and f.get("planar") is True and _frame(f)==r["frame"]
    def summary(r):
        return {**{k:v for k,v in r.items() if k not in ("sketch","frame")},"profile_mode":r["sketch"]["mode"],"closed":r["sketch"]["closed"],"height":r["sketch"]["height"],"restorable":restorable(r)}
    def response(r=None):
        result={"project_id":w.project.folder.name,"face_hash":h,"drafts":[summary(x) for x in rows],"limit":LIMIT}
        if r is not None:result["record"]=r
        return result
    if action=="list":return response()
    if action=="save":
        i=data["face_id"]
        if data["face_hash"]!=h:raise ValueError("Stale face reference; open current geometry or recover original revision")
        if type(i) is not int or i not in faces:raise ValueError("Select a planar face")
        frame=_frame(faces[i]);mode=data["operation"]
        if mode not in ("join","cut"):raise ValueError("Choose join or cut")
        sketch=normalize_face_sketch(w,data["sketch"]);ident=_key(h,i);old=next((r for r in rows if r["id"]==ident),None)
        if data["expected_version"]!=(old["version"] if old else None):raise ValueError("Saved face draft changed in another window; reopen saved draft before replacing")
        if old and not restorable(old):raise ValueError("Stored plane frame changed; restore original revision or explicitly discard the stale draft")
        if old is None and len(rows)>=LIMIT:raise ValueError("32 face drafts already saved; explicitly discard unused drafts before saving")
        r={"id":ident,"version":uuid.uuid4().hex,"face_hash":h,"face_id":i,"frame":frame,"operation":mode,
           "origin_revision":w.cad_ref.relative_to(w.project.folder).as_posix(),"updated_at":datetime.now(timezone.utc).isoformat(),"sketch":sketch}
        if old:rows[rows.index(old)]=r
        else:rows.append(r)
        _write(w,path,rows);return response(r)
    r=next((r for r in rows if r["id"]==data["id"]),None)
    if r is None or r["version"]!=data["expected_version"]:raise ValueError("Saved face draft changed or no longer exists; reopen list")
    if action=="restore":
        if not restorable(r):raise ValueError("Stale face draft; select its original STEP revision in model history")
        return response(r)
    rows.remove(r);_write(w,path,rows);return response()
