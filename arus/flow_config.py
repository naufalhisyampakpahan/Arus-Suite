"""Schema-backed, bounded graphical edits to real FoehnCraft case settings."""
from __future__ import annotations
import json,math,subprocess
from pathlib import Path
from functools import lru_cache
from .core import Case
from .transport import apply_transport,update_boundary_transport
from .multiphase import set_vof,update_vof_boundary
BOUNDARY_TYPES=("wall","slip-wall","symmetry","velocity-inlet","mass-flow-inlet","static-pressure-inlet","total-pressure-inlet","static-pressure-outlet","total-pressure-outlet","convective-outlet")
def number(data,key,lo,hi,default=None):
    v=data.get(key,default)
    try:v=float(v)
    except (TypeError,ValueError):raise ValueError(f"{key}: enter a number")
    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f"{key}: expected {lo}..{hi}")
    return v
def vector(data,key):
    v=data.get(key)
    if not isinstance(v,list) or len(v)!=3:raise ValueError(f"{key}: expected XYZ vector")
    return [number({"v":x},"v",-100000,100000) for x in v]
def solver_json(exe,args):
    if exe is None or not Path(exe).is_file():raise ValueError("Select FoehnCraft executable")
    r=subprocess.run([str(exe),*args],capture_output=True,encoding="utf-8",errors="replace",text=True,timeout=20)
    if r.returncode:raise ValueError("FoehnCraft: "+(r.stderr or r.stdout)[-900:])
    return json.loads(r.stdout)
@lru_cache(maxsize=4)
def schema_catalog(exe,modified):
    d=solver_json(exe,["schema","--json","--quiet"])
    defs=d["schema"]["$defs"]
    def enum(name):return [o["const"] for o in defs[name]["oneOf"] if "const" in o]
    types=[o["properties"]["type"]["const"] for o in defs["BoundaryCondition"]["oneOf"]]
    return {"version":d["foehncraft_version"],"algorithms":enum("Algorithm"),"schemes":enum("Scheme2"),"turbulence":[v for v in enum("TurbulenceModel") if v in ("laminar","k-omega-sst","k-epsilon","realizable-k-epsilon")],"time_schemes":[v for v in enum("TimeScheme") if v in ("bdf1","bdf2","crank-nicolson")],"boundary_types":[x for x in BOUNDARY_TYPES if x in types]}
def catalogue(exe):
    p=Path(exe).resolve() if exe else None
    if p is None or not p.is_file():raise ValueError("Select FoehnCraft executable")
    s=schema_catalog(str(p),p.stat().st_mtime_ns)
    d=solver_json(p,["materials","--json","--quiet"])
    return {**s,"materials":[{"name":x["name"],"kind":x["kind"],"description":x.get("description",""),"temperature_range":x.get("temperature_range")} for x in d["materials"] if x["kind"] in ("gas","liquid")],"database_sha256":d.get("database_sha256")}
def material_at(exe,name,T,p):
    cat=catalogue(exe)
    if name not in [x["name"] for x in cat["materials"]]:raise ValueError("Select a fluid from the FoehnCraft database")
    r=solver_json(exe,["materials",name,"--temperature",str(T),"--pressure",str(p),"--json","--quiet"])["materials"][0]
    tr=r.get("temperature_range")
    if tr and not tr[0]<=T<=tr[1]:raise ValueError(f"Temperature outside documented material range {tr[0]}–{tr[1]} K")
    for key in ("density","viscosity"):
        v=(r.get(key) or {}).get("value")
        if not isinstance(v,(int,float)) or not math.isfinite(v) or v<=0:raise ValueError("Material property invalid for selected temperature/pressure")
    return r
def choice(data,key,allowed):
    v=data.get(key)
    if v not in allowed:raise ValueError(f"{key}: unsupported option {v}")
    return v
def apply_config(c:Case,d,exe):
    action=d["action"];doc=c.doc
    if doc.get("two_fluid"):
        if (action=="energy" and d.get("enabled")) or (action=="time" and (not d.get("transient") or d.get("scheme")!="bdf1")) or (action=="numerics" and d.get("turbulence")!="laminar") or action in ("vof_set","species_set","scalar_set","buoyancy"):raise ValueError("Graphical dispersed model requires transient BDF1, laminar and isothermal; use TOML for advanced models")
        if action=="boundary_type":
            old=doc.get("boundary",{}).get(d.get("boundary"),{})
            from .transport import INLETS
            if (old.get("type") in INLETS)!=(d.get("type") in INLETS):raise ValueError("Update dispersed inlet definitions in TOML or disable two-fluid first")
    if doc.get("mrf"):
        if (action=="energy" and d.get("enabled")) or (action=="time" and d.get("transient")) or (action=="numerics" and d.get("turbulence")!="laminar") or action in ("vof_set","species_set","scalar_set","buoyancy"):raise ValueError("Graphical steady MRF supports single-phase laminar flow; advanced models use TOML")
        if action=="boundary_type" and d.get("boundary") in {w for r in doc["mrf"] for w in r.get("walls",[])}:raise ValueError("Rotor wall motion preserved; remove MRF first or edit TOML")
    if doc.get("regions") and any(r.get("kind")=="porous" for r in doc["regions"].values()):
        if (action=="energy" and d.get("enabled")) or (action=="numerics" and d.get("turbulence")!="laminar") or action in ("vof_set","species_set","scalar_set","buoyancy"):raise ValueError("Disable graphical porous model before enabling other physics; advanced combinations use TOML")
    if doc.get("regions") and any(r.get("kind")=="solid" for r in doc["regions"].values()):
        if (action=="energy" and (not d.get("enabled") or d.get("temperature_dependent"))) or action in ("vof_set","species_set","scalar_set","buoyancy"):raise ValueError("Solid CHT regions need constant-property energy; use TOML for advanced compatible models")
    if action in ("vof_set","vof_remove"):
        set_vof(c,d);return
    if "vof" in doc:
        if action in ("species_set","scalar_set","buoyancy") or (action=="energy" and d.get("enabled")):raise ValueError("Disable VOF before enabling single-phase transport, energy or buoyancy in this editor")
        if action=="time" and (not d.get("transient") or d.get("scheme")!="bdf1"):raise ValueError("Graphical VOF requires transient BDF1; disable VOF first")
        if action=="numerics" and d.get("turbulence")!="laminar":raise ValueError("Graphical VOF supports laminar only; advanced models use TOML")
    if action in ("scalar_set","scalar_remove","scalar_boundary","species_set","species_remove","buoyancy","transport_numerics"):
        apply_transport(c,d);return
    cat=catalogue(exe)
    if action=="material":
        mode=choice(d,"mode",("database","custom"))
        T=number(d,"temperature",10,5000,293.15);p=number(d,"pressure",1,1e9,101325)
        if "fluid" not in doc:doc["fluid"]={}
        f=doc["fluid"];f["temperature"]=T;f["operating_pressure"]=p
        if mode=="database":
            m=material_at(exe,d.get("material"),T,p)
            if doc.get("species") and m.get("kind")!="gas":raise ValueError("Nonreacting species transport requires gas properties")
            f["material"]=m["name"]
            # Native material forms should take precedence. Explicitly selecting database
            # clears scalar overrides; unrelated fluid keys remain untouched.
            for k in ("density","viscosity","specific_heat","conductivity"):f.pop(k,None)
        else:
            f.pop("material",None);f["density"]=number(d,"density",1e-9,1e6);f["viscosity"]=number(d,"viscosity",1e-12,1e6)
            for k,lo,hi in (("specific_heat",1e-3,1e7),("conductivity",1e-9,1e6)):
                if d.get(k) not in (None,""):f[k]=number(d,k,lo,hi)
                elif k in f:f.pop(k)
            if doc.get("energy") and ("specific_heat" not in f or "conductivity" not in f):raise ValueError("Energy requires specific heat and conductivity")
    elif action=="energy":
        if not d.get("enabled"):
            if doc.get("buoyancy",{}).get("model","none")!="none":raise ValueError("Disable buoyancy before disabling energy")
            doc.pop("energy",None)
            for bc in doc.get("boundary",{}).values():bc.pop("energy",None)
        else:
            fluid=doc.get("fluid",{})
            if not fluid.get("material") and not all(k in fluid for k in ("specific_heat","conductivity")):raise ValueError("Set material or custom Cp and conductivity before enabling energy")
            if "energy" not in doc:doc["energy"]={}
            e=doc["energy"];e["initial"]=number(d,"initial",10,5000,300)
            e["source"]=number(d,"source",-1e10,1e10,0)
            e["temperature_dependent"]=bool(d.get("temperature_dependent",False))
            # Variable/compressible density requires additional verified models, kept
            # intact if existing advanced cases are imported rather than overwritten.
            if "density" not in e:e["density"]="constant"
    elif action=="boundary_type":
        name=d.get("boundary")
        if name not in c.boundaries:raise ValueError("Select an existing boundary")
        typ=choice(d,"type",cat["boundary_types"]);old=doc["boundary"][name]
        if typ=="convective-outlet":
            if "time" not in doc:raise ValueError("Convective outlet requires transient time mode; enable Time first")
            if not any(b.get("type") in ("velocity-inlet","mass-flow-inlet") for n,b in doc["boundary"].items() if n!=name):raise ValueError("Convective outlet requires a prescribed velocity or mass-flow inlet")
        new={"type":typ}
        if typ=="wall":new["velocity"]=vector(d,"velocity")
        elif typ=="velocity-inlet":
            if d.get("velocity_mode")=="vector":new["velocity"]=vector(d,"velocity")
            else:new["normal_velocity"]=number(d,"value",0,1e5)
        elif typ=="mass-flow-inlet":new["mass_flow"]=number(d,"value",1e-15,1e8)
        elif typ in ("static-pressure-inlet","static-pressure-outlet"):new["pressure"]=number(d,"value",-1e9,1e9)
        elif typ in ("total-pressure-inlet","total-pressure-outlet"):new["total_pressure"]=number(d,"value",-1e9,1e9)
        if typ in ("velocity-inlet","mass-flow-inlet","static-pressure-inlet","total-pressure-inlet") and d.get("intensity") not in (None,""):
            new["turbulence_intensity"]=number(d,"intensity",0.00001,1)
            new["turbulence_length_scale"]=number(d,"length_scale",1e-8,1000)
        # preserve scalar and thermal configuration only for a compatible physical boundary
        update_vof_boundary(doc,name,typ)
        update_boundary_transport(doc,old,new,typ)
        if "energy" in old and typ not in ("symmetry","slip-wall","convective-outlet"):new["energy"]=old["energy"]
        doc["boundary"][name]=new
    elif action=="thermal_boundary":
        if "energy" not in doc:raise ValueError("Enable energy first")
        name=d.get("boundary")
        if name not in c.boundaries:raise ValueError("Select a boundary")
        bc=doc["boundary"][name];typ=bc.get("type");mode=choice(d,"mode",("default","temperature","heat_flux"))
        if mode=="default":bc.pop("energy",None)
        elif mode=="temperature":
            if typ not in ("wall","velocity-inlet","mass-flow-inlet","static-pressure-inlet","total-pressure-inlet","static-pressure-outlet","total-pressure-outlet"):raise ValueError("Temperature is not configured for that boundary type")
            bc["energy"]={"temperature":number(d,"value",10,5000)}
        else:
            if typ!="wall":raise ValueError("Heat flux applies to walls only")
            bc["energy"]={"heat_flux":number(d,"value",-1e9,1e9)}
    elif action=="numerics":
        if "solver" not in doc:doc["solver"]={}
        s=doc["solver"];alg=choice(d,"algorithm",cat["algorithms"]);
        if "time" in doc and alg!="piso":raise ValueError("Transient cases use PISO; change time mode first")
        if "time" not in doc and alg=="piso":raise ValueError("Enable transient time mode before selecting PISO")
        s["algorithm"]=alg;s["tolerance"]=number(d,"tolerance",1e-12,.1)
        s["max_iterations"]=int(number(d,"iterations",1,1e6))
        if "momentum" not in s:s["momentum"]={}
        if "pressure" not in s:s["pressure"]={}
        s["momentum"]["scheme"]=choice(d,"scheme",cat["schemes"])
        s["momentum"]["relaxation"]=number(d,"momentum_relaxation",.01,1,.7)
        s["pressure"]["relaxation"]=number(d,"pressure_relaxation",.01,1,.3)
        if "time" in doc and (s["momentum"]["relaxation"]<1 or s["pressure"]["relaxation"]<1) and int(s.get("outer_iterations",1))<=1:raise ValueError("Transient with one outer iteration requires unit relaxation")
        if "turbulence" not in doc:doc["turbulence"]={}
        doc["turbulence"]["model"]=choice(d,"turbulence",cat["turbulence"])
    elif action=="time":
        if not d.get("transient"):
            if any(b.get("type")=="convective-outlet" for b in doc.get("boundary",{}).values()):raise ValueError("Change convective outlet to a steady-compatible boundary before disabling transient mode")
            doc.pop("time",None)
            if "output" in doc and "fields_every" in doc["output"]:doc["output"]["fields_every"]=0
            if doc.get("solver",{}).get("algorithm")=="piso":doc["solver"]["algorithm"]="simplec"
        else:
            if "solver" not in doc:doc["solver"]={}
            doc["solver"]["algorithm"]="piso"
            if "momentum" not in doc["solver"]:doc["solver"]["momentum"]={}
            if "pressure" not in doc["solver"]:doc["solver"]["pressure"]={}
            doc["solver"]["momentum"]["relaxation"]=1.0;doc["solver"]["pressure"]["relaxation"]=1.0
            if "time" not in doc:doc["time"]={}
            t=doc["time"];t["scheme"]=choice(d,"scheme",cat["time_schemes"]);t["time_step"]=number(d,"dt",1e-9,1e4);t["steps"]=int(number(d,"steps",1,100000))
            t.pop("end_time",None)
            if "fields_every" in d:
                every=number(d,"fields_every",0,100000)
                if int(every)!=every:raise ValueError("Field interval must be an integer")
                if "output" not in doc:doc["output"]={}
                doc["output"]["fields_every"]=int(every);doc["output"]["vtkhdf"]=True
    else:raise ValueError("Unknown graphical physics action")
