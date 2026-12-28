"""Read-only bounded browser of the actual FoehnCraft D77 JSON Schema."""
from __future__ import annotations
import hashlib,json
from functools import lru_cache
from pathlib import Path
from .native_inspector import _native
_LIMIT=6000
_META=("type","format","enum","const","default","minimum","maximum","exclusiveMinimum","exclusiveMaximum","minItems","maxItems","x-unit","x-runtime","$ref","required")

def _pointer(parts):
    return "#/"+"/".join(str(p).replace("~","~0").replace("/","~1") for p in parts)
def _canonical(v):
    return json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
def _entry(node,parts,label,group,category,required=None):
    desc=node.get("description","")
    if not isinstance(desc,str):raise ValueError("Invalid native schema description")
    fields={k:node[k] for k in _META if k in node}
    return {"pointer":_pointer(parts),"path":label,"group":group,"category":category,"description":desc,"meta":fields,"required_here":required}
def index_native(result):
    if not isinstance(result,dict) or result.get("format")!="foehncraft.schema" or result.get("format_version")!="1.0" or not isinstance(result.get("foehncraft_version"),str):
        raise ValueError("Unsupported native schema envelope")
    root=result.get("schema")
    if not isinstance(root,dict) or not isinstance(root.get("properties"),dict) or not isinstance(root.get("$defs"),dict) or not 1<=len(root["properties"])<=200 or not 1<=len(root["$defs"])<=1000:
        raise ValueError("Unsupported native schema roots")
    rows=[];nodes={}
    def add(node,parts,label,group,cat,required=None,depth=0):
        if not isinstance(node,dict):return
        if len(rows)>=_LIMIT or depth>32:raise ValueError("Native schema exceeds bounded index")
        row=_entry(node,parts,label,group,cat,required);ptr=row["pointer"]
        if ptr in nodes:raise ValueError("Duplicate schema pointer")
        refs=row["meta"].get("$ref")
        if refs is not None and (not isinstance(refs,str) or not refs.startswith("#/$defs/")):
            raise ValueError("Unsupported non-local native schema reference")
        rows.append(row);nodes[ptr]=node
        for key in ("properties","patternProperties"):
            props=node.get(key,{})
            if not isinstance(props,dict):raise ValueError("Malformed schema properties")
            for k,v in props.items():
                req=node.get("required",[])
                add(v,parts+(key,k),label+"."+k,group,cat,k in req if key=="properties" and isinstance(req,list) else None,depth+1)
        for key in ("anyOf","oneOf","allOf","prefixItems"):
            arr=node.get(key,[])
            if not isinstance(arr,list):raise ValueError("Malformed schema variants")
            for i,v in enumerate(arr):add(v,parts+(key,i),label+f".{key}[{i+1}]",group,cat,None,depth+1)
        for key in ("items","additionalProperties","not","if","then","else"):
            if key in node:add(node[key],parts+(key,),label+("[]" if key=="items" else ".*" if key=="additionalProperties" else "."+key),group,cat,None,depth+1)
    for cat,key in (("section","properties"),("definition","$defs")):
        for name,node in root[key].items():add(node,(key,name),name,name,cat,None)
    for row in rows:
        ref=row["meta"].get("$ref")
        if ref is not None and ref not in nodes:raise ValueError("Unresolved native local reference")
    groups=[{"category":cat,"name":name,"count":sum(r["category"]==cat and r["group"]==name for r in rows)} for cat,key in (("section","properties"),("definition","$defs")) for name in root[key]]
    return {"native":result,"sha256":hashlib.sha256(_canonical(result)).hexdigest(),"rows":rows,"nodes":nodes,"groups":groups}
@lru_cache(maxsize=2)
def _load(exe,mtime,size):
    return index_native(_native(exe,"case.schema")["result"])
def _get(exe):
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft executable first")
    p=Path(exe).resolve();st=p.stat();return _load(str(p),st.st_mtime_ns,st.st_size)

def browse(exe,d):
    if not isinstance(d,dict) or d.get("mode") not in ("inventory","search","detail","raw"):raise ValueError("Choose inventory/search/detail/raw")
    mode=d["mode"];allowed={"inventory":{"mode"},"search":{"mode","schema_sha256","scope","group","query","offset","limit"},"detail":{"mode","schema_sha256","pointer"},"raw":{"mode","schema_sha256"}}[mode]
    if set(d)!=allowed:raise ValueError("Invalid native schema query keys")
    data=_get(exe);rows=data["rows"];groups=data["groups"];sha=data["sha256"]
    info={"schema_sha256":sha,"foehncraft_version":data["native"]["foehncraft_version"],"sections":sum(g["category"]=="section" for g in groups),"definitions":sum(g["category"]=="definition" for g in groups),"indexed_nodes":len(rows),"basis":"actual FoehnCraft case.schema D77 reference; not proof every parameter has an Arus editor or compatible physics"}
    if mode=="inventory":return {**info,"groups":groups}
    if d["schema_sha256"]!=sha:raise ValueError("Native schema changed; reopen the browser")
    if mode=="raw":return {**info,"native":data["native"]}
    if mode=="detail":
        ptr=d["pointer"]
        if not isinstance(ptr,str) or len(ptr)>512 or ptr not in data["nodes"]:raise ValueError("Choose exact indexed schema pointer")
        node=data["nodes"][ptr];row=next(r for r in rows if r["pointer"]==ptr)
        if len(_canonical(node))>256*1024:raise ValueError("Native node exceeds 256 KiB detail limit")
        children=[{"pointer":r["pointer"],"path":r["path"]} for r in rows if r["pointer"].startswith(ptr+"/") and len(r["pointer"][len(ptr):].split("/"))<=3][:128]
        return {**info,"entry":row,"schema":node,"children":children}
    scope=d["scope"];group=d["group"];query=d["query"];offset=d["offset"];limit=d["limit"]
    if scope not in ("all","section","definition") or not isinstance(group,str) or len(group)>100 or group and not any(g["name"]==group and g["category"]==scope for g in groups):
        raise ValueError("Choose All/section/definition and known group")
    if not isinstance(query,str) or len(query)>120 or type(offset) is not int or not 0<=offset<=_LIMIT or type(limit) is not int or not 1<=limit<=40:raise ValueError("Invalid schema query or page bounds")
    terms=query.casefold().split()
    matches=[]
    for row in rows:
        if scope!="all" and row["category"]!=scope or group and row["group"]!=group:continue
        hay=(row["path"]+" "+row["description"]+" "+json.dumps(row["meta"],ensure_ascii=False,default=str)).casefold()
        if all(term in hay for term in terms):matches.append(row)
    if terms:matches.sort(key=lambda r:(not all(t in r["path"].casefold() for t in terms),not all(t in r["description"].casefold() for t in terms)))
    page=[]
    for r in matches[offset:offset+limit]:
        # Search summary is bounded; exact values are always in detail.
        m={k:v for k,v in r["meta"].items() if k!="default" and len(_canonical(v))<=300}
        default=r["meta"].get("default");has="default" in r["meta"]
        if has and len(_canonical(default))<=300:m["default"]=default
        page.append({**r,"description":r["description"][:360],"description_truncated":len(r["description"])>360,"meta":m,"default_in_detail":has and "default" not in m})
    return {**info,"matched":len(matches),"offset":offset,"limit":limit,"rows":page}
