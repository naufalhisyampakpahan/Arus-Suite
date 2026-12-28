"""Bounded native D53 expression compiler and explicit sample evaluation."""
from __future__ import annotations
import math,re
from .native_inspector import _native
_AXES="xyzt"
_NAME=re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,31}\Z",re.ASCII)
# The native grammar is authoritative. Restrict transport to simple expressions,
# not quoted strings, file paths, assignments, raw tables or TOML.
_SOURCE=re.compile(r"[ A-Za-z0-9_+*/^%().,<>=!&|?:\-]+\Z",re.ASCII)

def _real(v,label,bound):
    if type(v) not in (int,float) or not -bound<=v<=bound or not math.isfinite(v):
        raise ValueError(f"{label}: finite number within ±{bound:g}")
    return float(v)

def evaluate(exe,d):
    if not isinstance(d,dict) or set(d)!={"source","allowed","constants","points"}:
        raise ValueError("Expression preview accepts source, allowed variables, numeric constants and points only")
    source=d["source"];allowed=d["allowed"];constants=d["constants"];points=d["points"]
    if not isinstance(source,str) or not 1<=len(source)<=512 or not source.strip() or not _SOURCE.fullmatch(source):
        raise ValueError("Expression must be 1–512 characters of native math syntax (no quoted strings or paths)")
    level=0
    for c in source:
        if c=="(":level+=1
        elif c==")":level-=1
        if level>32:raise ValueError("Expression nesting is limited to 32")
    if not isinstance(allowed,str) or len(allowed)>4 or any(c not in _AXES for c in allowed) or len(set(allowed))!=len(allowed):
        raise ValueError("Allowed variables must be a unique subset of xyzt")
    allowed="".join(x for x in _AXES if x in allowed)
    if not isinstance(constants,dict) or len(constants)>16:raise ValueError("Maximum sixteen named numeric constants")
    parsed={}
    for k,v in constants.items():
        if not isinstance(k,str) or not _NAME.fullmatch(k) or k in ("x","y","z","t","pi","e"):
            raise ValueError("Invalid/reserved constant name")
        parsed[k]=_real(v,"Constant "+k,1e12)
    if not isinstance(points,list) or not 1<=len(points)<=128:raise ValueError("Choose 1–128 explicit sample points")
    coords=[]
    for i,p in enumerate(points,1):
        if not isinstance(p,list) or len(p)!=4:raise ValueError("Every point contains x, y, z, t")
        coords.append([_real(v,f"Point {i} coordinate {k}",1e9) for k,v in zip(_AXES,p)])
    env="[constants]\n"+"\n".join(f"{k} = {v!r}" for k,v in parsed.items()) if parsed else ""
    n=_native(exe,"expression.eval",{"source":source,"allowed":allowed,"env":env,"points":coords})
    values=[];uses=None
    if n["status"]=="finished":
        r=n["result"];uses=r.get("uses");values=r.get("values")
        if not isinstance(uses,str) or len(set(uses))!=len(uses) or any(k not in allowed for k in uses) or not isinstance(values,list) or len(values)!=len(coords):
            raise ValueError("Native expression returned mismatched points or variables")
        # FoehnCraft serializes undefined/non-finite samples as null.
        if any(v is not None and (type(v) not in (int,float) or not math.isfinite(v)) for v in values):
            raise ValueError("Invalid native expression sample")
    finite=[v for v in values if v is not None]
    return {"native":n,"source":source,"allowed":allowed,"constants":parsed,"points":coords,"uses":uses,"samples":[{"point":p,"value":v} for p,v in zip(coords,values)],"finite_count":len(finite),"undefined_count":len(values)-len(finite),"min":min(finite) if finite else None,"max":max(finite) if finite else None,"basis":"native expression.eval on explicit coordinates; null is undefined/nonfinite, not zero; no case or boundary mutation or solver run"}
