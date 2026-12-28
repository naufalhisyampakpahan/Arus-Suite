"""Read actual native post.datums on requested bounded axis-aligned cutting planes.

No original case or run mutation. Resolve the active matching case through the
native tool, write a temporary resolved TOML containing just requested datums,
then call native post.datums on the selected original steady restart.
"""
from __future__ import annotations
import json,math,os,re,subprocess,tempfile
from pathlib import Path
import tomlkit
from .native_derived import fingerprint
from .native_inspector import _native,_envelope

def normalize_planes(data,bounds):
    if not isinstance(data,dict) or set(data)!={"planes"} or not isinstance(data["planes"],list) or not 1<=len(data["planes"])<=4:raise ValueError("Select 1–4 datum planes")
    if len(bounds)!=6 or any(not math.isfinite(x) for x in bounds) or any(bounds[i]>=bounds[i+1] for i in (0,2,4)):raise ValueError("No valid native 3D domain bounds")
    out=[]
    for idx,p in enumerate(data["planes"],1):
        if not isinstance(p,dict) or set(p)!={"axis","position","direction","snap"} or p["axis"] not in ("x","y","z") or type(p["position"]) not in (int,float) or not math.isfinite(p["position"]) or not .01<=p["position"]<=.99 or type(p["direction"]) is not int or p["direction"] not in (-1,1) or p["snap"] not in ("cut","faces"):raise ValueError(f"Plane {idx}: choose axis, position .01–.99, direction ±1 and cut/faces")
        a="xyz".index(p["axis"]);point=[(bounds[i]+bounds[i+1])/2 for i in (0,2,4)];point[a]=bounds[2*a]+p["position"]*(bounds[2*a+1]-bounds[2*a]);normal=[0,0,0];normal[a]=p["direction"]
        out.append({"name":f"arus_plane_{idx}","axis":p["axis"],"position":float(p["position"]),"requested_coordinate_m":point[a],"direction":p["direction"],"snap":p["snap"],"point":point,"normal":normal})
    return out

def measure(exe,case,run,root,grid,data):
    planes=normalize_planes(data,grid.GetBounds())
    entries=[(p,{"type":"plane","point":p["point"],"normal":p["normal"],"snap":p["snap"]}) for p in planes]
    result=_measure(exe,case,run,root,entries)
    result["planes"]=result.pop("datums");return result

def _measure(exe,case,run,root,entries):
    case=Path(case);run=Path(run);root=Path(root).resolve();source,identity=fingerprint(case,run,root)
    planes=[p for p,_ in entries]
    resolved=_native(exe,"case.resolve",{"case":str(case)},root,case.parent)
    if resolved.get("status")!="finished":raise ValueError("Native case resolution failed; original run preserved")
    r=resolved["result"];text=r.get("toml")
    if r.get("format")!="foehncraft.resolved" or r.get("format_version")!="2.0" or not isinstance(text,str) or len(text.encode())>512*1024 or not isinstance(r.get("case_file"),str) or Path(r["case_file"]).resolve()!=case:
        raise ValueError("Native resolved case does not match active source")
    doc=tomlkit.parse(text)
    if "datum" in doc:del doc["datum"]
    datums=tomlkit.aot()
    for p,fields in entries:
        d=tomlkit.table();d.update(name=p["name"],**fields);datums.append(d)
    doc["datum"]=datums
    env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-datum-") as td:
        scratch=Path(td).resolve();temp=scratch/"datum.toml";temp.write_text(tomlkit.dumps(doc),encoding="utf8")
        payload={"case":str(temp),"restart":str(run/"restart.h5"),"datums":[p["name"] for p in planes]}
        args=[str(Path(exe).resolve()),"call","post.datums","--input","-","--json","--quiet","--read-root",str(root),"--read-root",str(scratch),"--write-root",str(scratch)]
        with tempfile.TemporaryFile(dir=scratch) as stdout,tempfile.TemporaryFile(dir=scratch) as stderr:
            try:ret=subprocess.run(args,input=json.dumps(payload,allow_nan=False).encode(),stdout=stdout,stderr=stderr,cwd=scratch,env=env,timeout=25,check=False)
            except subprocess.TimeoutExpired:raise ValueError("Native datum report timed out; original run preserved") from None
            if stdout.tell()>2*1024**2:raise ValueError("Native datum response exceeds 2 MiB")
            stdout.seek(0);native=_envelope(stdout.read(),"post.datums",ret.returncode)
        if ret.returncode or native.get("status")!="finished":
            details=[str(x.get("code",""))+": "+str(x.get("message",""))[:240] for x in native.get("diagnostics",[])[:3] if isinstance(x,dict)]
            raise ValueError("Native datum rejected this case/method"+(" — "+"; ".join(details) if details else ""))
        result=native["result"]
        if result.get("restart")!=str(run/"restart.h5") or result.get("step") is not None or result.get("time") is not None or type(result.get("iteration")) is not int or result["iteration"]<0 or not isinstance(result.get("datums"),list) or len(result["datums"])!=len(planes):raise ValueError("Native datum result does not match selected steady restart")
        rows=[]
        byname={p["name"]:(p,fields["type"]) for p,fields in entries}
        for item in result["datums"]:
            if not isinstance(item,dict) or item.get("name") not in byname or item.get("kind")!=byname[item["name"]][1] or type(item.get("exact")) is not bool or not isinstance(item.get("values"),dict) or len(item["values"])>128:raise ValueError("Malformed native datum report")
            values=item["values"]
            if any(not isinstance(k,str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}",k) or (v is not None and (type(v) not in (int,float) or not math.isfinite(v) or type(v) is int and abs(v)>2**53-1)) for k,v in values.items()):raise ValueError("Native datum report contains invalid values")
            rows.append({**byname.pop(item["name"])[0],"exact":item["exact"],"values":values})
        if byname:raise ValueError("Native datum report omitted requested datums")
    if fingerprint(case,run,root)[1]!=identity:raise ValueError("Run source changed while computing datum; retry")
    return {"native_tool":"post.datums","run_id":run.name,"source_sha256":identity,"iteration":result["iteration"],"datums":rows}
