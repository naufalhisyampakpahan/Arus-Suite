"""Native dispersed gas/liquid two-fluid model: laminar isothermal, one bubble size."""
import csv,math,re
from functools import lru_cache
from .transport import number,INLETS

def simple_two_fluid(doc):
    p=doc.get("two_fluid")
    if not p:return True
    if set(p)-{"gas","surface_tension","initial","inflow","lift","wall_lubrication","max_courant","transport","virtual_mass","bubble_viscosity","turbulent_dispersion"}:return False
    if set(p.get("gas",{}))-{"name","density","viscosity","diameter"}:return False
    if p.get("lift","none") not in ("none","tomiyama") or p.get("wall_lubrication","none") not in ("none","hosokawa"):return False
    if any(set(v)-{"alpha","velocity"} for v in p.get("inflow",{}).values()):return False
    return True
def vec(d,key):
    v=d.get(key)
    if not isinstance(v,list) or len(v)!=3:raise ValueError("Enter XYZ vector")
    return [number({"x":x},"x",-1000,1000) for x in v]
def apply_dispersed(c,d):
    doc=c.doc
    if not simple_two_fluid(doc):raise ValueError("Advanced two-fluid setup preserved; use TOML")
    if d["action"]=="two_fluid_remove":
        doc.pop("two_fluid",None);return
    if any(k in doc for k in ("vof","energy","regions","interfaces","chemistry","species","scalars","buoyancy","mrf","sliding","sph","spray","fog")):raise ValueError("The graphical dispersed model uses single continuous liquid and one isothermal gas bubble size only")
    if doc.get("time",{}).get("scheme")!="bdf1" or doc.get("solver",{}).get("algorithm")!="piso":raise ValueError("Enable transient PISO/BDF1 first")
    if doc.get("turbulence",{}).get("model","laminar")!="laminar":raise ValueError("Choose laminar numerics first")
    f=doc.get("fluid",{})
    if not all(isinstance(f.get(k),(int,float)) and f[k]>0 for k in ("density","viscosity")) or f.get("material"):raise ValueError("Set explicit constant liquid density and viscosity in Material first")
    name=d.get("name")
    if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}",name):raise ValueError("Use a valid gas phase name")
    gas={"name":name,"density":number(d,"density",1e-8,1e5),"viscosity":number(d,"viscosity",1e-12,1e3),"diameter":number(d,"diameter",1e-8,10)}
    if gas["density"]>=f["density"]:raise ValueError("Dispersed gas density must be below liquid density")
    g=vec(d,"gravity")
    if not any(g):raise ValueError("Gravity must be nonzero for the tested dispersed setup")
    ins={n for n,b in doc.get("boundary",{}).items() if b.get("type") in INLETS}
    inlets=d.get("inlets")
    if not isinstance(inlets,dict) or set(inlets)!=ins:raise ValueError("Enter gas fraction for each inlet")
    old=doc.get("two_fluid",{});p=dict(old);p.update(gas=gas,surface_tension=number(d,"surface_tension",1e-10,1000),initial=number(d,"initial",0,.99),max_courant=number(d,"max_courant",.001,1,.5),lift=d.get("lift","none"),wall_lubrication=d.get("wall_lubrication","none"),transport=d.get("transport","upwind"))
    if p["lift"] not in ("none","tomiyama") or p["wall_lubrication"] not in ("none","hosokawa") or p["transport"] not in ("upwind","bounded","bounded-upwind"):raise ValueError("Select native models")
    rows={}
    for n,v in inlets.items():
        row={"alpha":number(v,"alpha",0,.99)}
        if v.get("explicit_velocity"):row["velocity"]=vec(v,"velocity")
        rows[n]=row
    p["inflow"]=rows
    doc["two_fluid"]=p
    doc["gravity"]={"vector":g}
    it=number(d,"outer_iterations",2,50,doc["solver"].get("outer_iterations",10))
    if it!=int(it):raise ValueError("Outer iterations must be an integer")
    doc["solver"]["outer_iterations"]=int(it)
    doc["solver"]["outer_tolerance"]=number(d,"outer_tolerance",1e-12,.01,doc["solver"].get("outer_tolerance",1e-6))
    if "output" not in doc:doc["output"]={}
    doc["output"]["vtkhdf"]=True
    if not doc["output"].get("fields_every"):doc["output"]["fields_every"]=max(1,math.ceil(doc["time"].get("steps",100)/20))
def two_fluid_summary(out):
    p=out/"two_fluid.csv"
    if not p.is_file():return None
    try:s=p.stat();return _summary(p,s.st_mtime_ns,s.st_size)
    except OSError:return None
@lru_cache(maxsize=4)
def _summary(p,mt,size):
    keys=("step","time","volume","volume_out","clipped","substeps","dispersion_iterations","alpha_min","alpha_max","gas_residual")
    first=last=None;count=0
    try:
        with p.open(encoding="utf-8-sig",newline="") as f:
            for row in csv.DictReader(l for l in f if not l.startswith("#")):
                v={k:float(row[k]) for k in keys}
                if not all(math.isfinite(v[k]) for k in keys):return None
                if first is None:first=v
                last=v;count+=1
    except (OSError,TypeError,ValueError,KeyError):return None
    if count:return dict(first=first,last=last,rows=count,source="two_fluid.csv")
