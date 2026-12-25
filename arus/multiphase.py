"""Native two-phase isothermal volume-of-fluid setup and solver CSV reporting."""
from __future__ import annotations
import csv,math,re
from functools import lru_cache
from .transport import number,INLETS
UNSUPPORTED = {"species","chemistry","fuel","spray","fog","two_fluid","energy","buoyancy","scalars","cht","regions","interfaces","mrf","sliding"}
KEYS={"phase","surface_tension","scheme","max_courant","initial","region","inflow"}
def vec(d,key):
    v=d.get(key)
    if not isinstance(v,list) or len(v)!=3:raise ValueError(key+": enter three coordinates")
    return [number({"v":x},"v",-1e5,1e5) for x in v]
def simple_vof(doc):
    if any(k in doc for k in UNSUPPORTED):return False
    v=doc.get("vof")
    if not v:return True
    if set(v)-KEYS or len(v.get("phase",[]))!=2:return False
    if any(set(p)-{"name","density","viscosity"} for p in v["phase"]):return False
    if any(r.get("shape") not in {"box","sphere"} or set(r)-{"shape","lower","upper","centre","radius","alpha"} for r in v.get("region",[])):return False
    if set(doc.get("gravity",{}))-{"vector"}:return False
    return doc.get("turbulence",{}).get("model","laminar")=="laminar"
def set_vof(c,d):
    doc=c.doc
    if not simple_vof(doc):raise ValueError("Advanced or incompatible physics preserved. This editor supports isothermal laminar two-phase VOF only.")
    if d.get("action")=="vof_remove":
        doc.pop("vof",None)
        # Gravity and time are independent user-selected settings: preserve them.
        return
    if "time" not in doc or doc.get("solver",{}).get("algorithm")!="piso":raise ValueError("Enable transient PISO in Time first")
    if doc.get("time",{}).get("scheme","bdf1")!="bdf1":raise ValueError("The graphical VOF subset uses BDF1; set it in Time first")
    if doc.get("turbulence",{}).get("model","laminar")!="laminar":raise ValueError("Select laminar in Numerics first")
    if not doc.get("fluid") or not doc.get("boundary"):raise ValueError("Configure fluid and boundaries before VOF")
    phases=d.get("phases")
    if not isinstance(phases,list) or len(phases)!=2:raise ValueError("Enter exactly two phases")
    ps=[]
    for p in phases:
        name=p.get("name")
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}",name):raise ValueError("Use a phase name with letters, numbers or underscore")
        ps.append({"name":name,"density":number(p,"density",1e-6,1e6),"viscosity":number(p,"viscosity",1e-12,1e6)})
    if ps[0]["name"].lower()==ps[1]["name"].lower():raise ValueError("Phase names must be distinct")
    if d.get("scheme") not in {"thinc","cicsam","upwind"}:raise ValueError("Select a native VOF scheme")
    v={"phase":ps,"surface_tension":number(d,"surface_tension",0,1000,0),"scheme":d["scheme"],"max_courant":number(d,"max_courant",.001,1,.25),"initial":number(d,"initial",0,1,0)}
    regions=d.get("regions",[])
    if not isinstance(regions,list) or len(regions)>8:raise ValueError("At most eight initial regions")
    rows=[]
    for r in regions:
        shape=r.get("shape");a=number(r,"alpha",0,1,1)
        if shape=="box":
            lo,hi=vec(r,"lower"),vec(r,"upper")
            if any(l>=h for l,h in zip(lo,hi)):raise ValueError("Box upper corner must exceed lower corner")
            rows.append({"shape":shape,"lower":lo,"upper":hi,"alpha":a})
        elif shape=="sphere":rows.append({"shape":shape,"centre":vec(r,"centre"),"radius":number(r,"radius",1e-9,1e5),"alpha":a})
        else:raise ValueError("Select box or sphere")
    if rows:v["region"]=rows
    inflow=d.get("inflow",{})
    expected={n for n,b in doc["boundary"].items() if b.get("type") in INLETS}
    if not isinstance(inflow,dict) or set(inflow)!=expected:raise ValueError("Enter phase-1 volume fraction for every inlet")
    if expected:v["inflow"]={n:number(inflow,n,0,1) for n in expected}
    doc["vof"]=v
    gravity=vec(d,"gravity")
    if any(gravity):doc["gravity"]={"vector":gravity}
    else:doc.pop("gravity",None)
    if "output" not in doc:doc["output"]={}
    doc["output"]["vtkhdf"]=True
    if not doc["output"].get("fields_every"):doc["output"]["fields_every"]=max(1,math.ceil(doc["time"].get("steps",100)/20))

def update_vof_boundary(doc,name,typ):
    if "vof" not in doc:return
    if not simple_vof(doc):raise ValueError("Advanced VOF preserved; edit boundary in TOML")
    inflow=doc["vof"].get("inflow",{})
    if name in inflow and typ not in INLETS:raise ValueError("Changing this inlet removes its VOF composition; disable VOF or edit TOML explicitly")
    if typ in INLETS and name not in inflow:raise ValueError("Define new inlet and phase-1 fraction together in TOML, or disable VOF first")

def vof_summary(out):
    """Read genuine native CSV; never infer a phase balance from a rendered field."""
    p=out/"vof.csv"
    if not p.is_file():return None
    try:st=p.stat()
    except OSError:return None
    return _read_vof(p,st.st_mtime_ns,st.st_size)

@lru_cache(maxsize=4)
def _read_vof(p,modified,size):
    keys=("step","time","volume","volume_out","clipped","substeps","alpha_min","alpha_max","x_min","x_max","y_min","y_max","z_min","z_max")
    first=last=None;count=0
    try:
        with p.open(encoding="utf-8-sig",newline="") as f:
            for row in csv.DictReader(line for line in f if not line.startswith("#")):
                x={k:float(row[k]) for k in keys}
                for k in keys[8:]:
                    if not math.isfinite(x[k]):x[k]=None  # Native empty extent (no cells with alpha > 0.5).
                if not all(math.isfinite(x[k]) for k in keys[:8]):return None
                if first is None:first=x
                last=x;count+=1
    except (OSError,ValueError,TypeError,KeyError):return None
    if not count:return None
    return {"first":first,"last":last,"rows":count,"source":"vof.csv"}
