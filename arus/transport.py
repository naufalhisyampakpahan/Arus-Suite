"""Bounded non-reacting native FoehnCraft transport and Boussinesq controls."""
from __future__ import annotations
import math,re
INLETS={"velocity-inlet","mass-flow-inlet","static-pressure-inlet","total-pressure-inlet"}
GASES=("N2","O2","CO2","H2O","AR","CH4","CO","H2")
RESERVED={"T","temperature","pressure","static_pressure","velocity","velocity_x","velocity_y","velocity_z","speed","volume","zone","density","k","omega","epsilon","vtkGhostType","GlobalCellIds","OriginalCellIds"}
def number(d,key,lo,hi,default=None):
    try:v=float(d.get(key,default))
    except (TypeError,ValueError):raise ValueError(f"{key}: enter a number")
    if not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f"{key}: expected {lo}..{hi}")
    return v

def simple_species(doc):
    """Only edit the graphical non-reacting, fixed-fluid, constant-Schmidt subset."""
    s=doc.get("species")
    if not s:return True
    if any(k in doc for k in ("chemistry","fuel","spray","fog","two_fluid","vof")):return False
    if s.get("properties","mixture")!="fluid" or s.get("diffusion","schmidt")!="schmidt" or not isinstance(s.get("schmidt",.7),(int,float)):return False
    if set(s)-{"names","closure","initial","diffusion","schmidt","properties","turbulent_schmidt"}:return False
    if not set(s.get("names",[]))<=set(GASES):return False
    for x in [s.get("initial",{}),*(b.get("species",{}) for b in doc.get("boundary",{}).values())]:
        if set(x)-{"mass_fractions","convective_only"} or not all(isinstance(v,(int,float)) for v in x.get("mass_fractions",{}).values()):return False
    return True

def fractions(names,obj):
    if not isinstance(obj,dict) or set(obj)!=set(names):raise ValueError("Enter a mass fraction for every species")
    a={n:number(obj,n,0,1) for n in names}
    if abs(sum(a.values())-1)>1e-8:raise ValueError("Mass fractions must sum to 1 (no automatic normalization)")
    return a

def apply_transport(c,d):
    doc=c.doc;action=d["action"];bd=doc.get("boundary",{})
    if action in ("scalar_set","scalar_remove","scalar_boundary"):
        name=d.get("name")
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}",name) or name in RESERVED or name.startswith("Y_"):raise ValueError("Choose a unique scalar name, letters/numbers/underscore; native field names are reserved")
        if action=="scalar_set":
            if name not in doc.get("scalars",{}) and len(doc.get("scalars",{}))>=8:raise ValueError("Graphical editor supports up to 8 passive scalars")
            if "scalars" not in doc:doc["scalars"]={}
            old=doc["scalars"].get(name)
            if old is not None and any(isinstance(old.get(k),str) for k in ("initial","source","diffusivity")):raise ValueError("Expression-defined scalar is preserved; edit it in TOML")
            v=dict(old) if old else {}
            v.update(diffusivity=number(d,"diffusivity",1e-15,100),initial=number(d,"initial",-1e12,1e12,0),source=number(d,"source",-1e12,1e12,0),turbulent_prandtl=number(d,"turbulent_schmidt",.01,100,.85))
            if d.get("bounded"):
                lo=number(d,"minimum",-1e12,1e12,0);hi=number(d,"maximum",-1e12,1e12,1)
                if not lo<hi or not lo<=v["initial"]<=hi:raise ValueError("Scalar bounds must increase and contain initial value")
                for b in bd.values():
                    x=b.get("scalar",{}).get(name,{}).get("value")
                    if isinstance(x,(float,int)) and not lo<=x<=hi:raise ValueError("Existing fixed boundary lies outside requested bounds")
                v["bounds"]=[lo,hi]
            else:v.pop("bounds",None)
            doc["scalars"][name]=v
            if old is None:
                for b in bd.values():
                    if b.get("type") in INLETS:
                        if "scalar" not in b:b["scalar"]={}
                        b["scalar"][name]={"value":v["initial"]}
        elif name not in doc.get("scalars",{}):raise ValueError("Select an existing scalar")
        elif action=="scalar_remove":
            # Never delete a scalar referenced by another native source/expression silently.
            import tomlkit
            temp=tomlkit.parse(tomlkit.dumps(doc));temp["scalars"].pop(name,None)
            for b in temp.get("boundary",{}).values():
                if "scalar" in b:b["scalar"].pop(name,None)
            if re.search(r"(?<![A-Za-z0-9_])"+re.escape(name)+r"(?![A-Za-z0-9_])",tomlkit.dumps(temp)):raise ValueError("Scalar may be referenced elsewhere; review TOML before deleting")
            doc["scalars"].pop(name)
            for b in bd.values():
                if "scalar" in b:
                    b["scalar"].pop(name,None)
                    if not b["scalar"]:b.pop("scalar")
            if not doc["scalars"]:doc.pop("scalars")
        else:
            boundary=d.get("boundary")
            if boundary not in bd:raise ValueError("Choose an existing boundary")
            b=bd[boundary];typ=b.get("type");mode=d.get("mode")
            existing=b.get("scalar",{}).get(name,{})
            if set(existing)-{"value","flux","convective_only"} or any(isinstance(existing.get(k),str) for k in ("value","flux")):raise ValueError("Advanced scalar boundary preserved; edit via TOML")
            if mode=="default":
                if typ in INLETS:raise ValueError("Inlet needs an explicit scalar value")
                if "scalar" in b:
                    b["scalar"].pop(name,None)
                    if not b["scalar"]:b.pop("scalar")
                return
            if mode=="value":
                if typ not in INLETS|{"wall"}:raise ValueError("Fixed scalar value applies on inlets and walls")
                value=number(d,"value",-1e12,1e12)
                bounds=doc["scalars"][name].get("bounds")
                if bounds and not bounds[0]<=value<=bounds[1]:raise ValueError("Value outside declared bounds")
                row={"value":value}
                if d.get("convective_only"):
                    if typ not in INLETS:raise ValueError("Convective-only applies to inlet values")
                    row["convective_only"]=True
            elif mode=="flux":
                if typ not in {"wall","slip-wall","symmetry","wedge"}:raise ValueError("Scalar surface flux applies to walls/slip/symmetry/wedge")
                row={"flux":number(d,"value",-1e12,1e12)}
            else:raise ValueError("Unknown scalar boundary mode")
            if "scalar" not in b:b["scalar"]={}
            b["scalar"][name]=row
    elif action in ("species_set","species_remove"):
        if not simple_species(doc):raise ValueError("Advanced/reacting species config preserved; use TOML")
        if any(k in doc for k in ("chemistry","fuel","spray","fog","two_fluid","vof")):raise ValueError("Graphical species module is non-reacting single phase only")
        if action=="species_remove":
            refs=set(doc.get("species",{}).get("names",[]))
            if any(k.startswith("Y_") for k in doc.get("scalars",{})):raise ValueError("Review scalar species dependencies in TOML")
            import tomlkit
            temp=tomlkit.parse(tomlkit.dumps(doc));temp.pop("species",None)
            for b in temp.get("boundary",{}).values():b.pop("species",None)
            text=tomlkit.dumps(temp)
            if any(re.search(r"(?<![A-Za-z0-9_])Y_"+re.escape(n)+r"(?![A-Za-z0-9_])",text) for n in refs):raise ValueError("Species field referenced by another model; use TOML")
            doc.pop("species",None)
            for b in bd.values():b.pop("species",None)
            return
        names=d.get("names")
        if not isinstance(names,list) or not 2<=len(names)<=len(GASES) or len(set(names))!=len(names) or not set(names)<=set(GASES):raise ValueError("Select 2–8 distinct supported gas species")
        if d.get("closure") not in names:raise ValueError("Select the closure species")
        if doc.get("energy",{}).get("density","constant")!="constant":raise ValueError("GUI species transport uses fixed fluid density; advanced density models remain TOML")
        if doc.get("fluid",{}).get("material") not in (None,"air","steam"):raise ValueError("Select a gas or valid constant gas properties")
        init=fractions(names,d.get("initial"));inlets=[n for n,b in bd.items() if b.get("type") in INLETS];bc=d.get("inlets",{})
        if not isinstance(bc,dict) or set(bc)!=set(inlets):raise ValueError("Specify each inlet composition")
        rows={n:{"mass_fractions":fractions(names,bc[n].get("fractions")),"convective_only":bool(bc[n].get("convective_only"))} for n in inlets}
        doc["species"]={"names":names,"closure":d["closure"],"initial":{"mass_fractions":init},"diffusion":"schmidt","schmidt":number(d,"schmidt",.001,100,.7),"turbulent_schmidt":number(d,"turbulent_schmidt",.001,100,.7),"properties":"fluid"}
        for n,b in bd.items():
            if n in rows:b["species"]=rows[n]
            else:b.pop("species",None)
    elif action=="transport_numerics":
        scheme=d.get("scheme")
        if scheme not in ("upwind","linear-upwind","central"):raise ValueError("Choose a native scalar convection scheme")
        if "solver" not in doc:doc["solver"]={}
        if "scalar" not in doc["solver"]:doc["solver"]["scalar"]={}
        n=doc["solver"]["scalar"]
        n["scheme"]=scheme;n["bounded"]=bool(d.get("bounded",False))
        n["tolerance"]=number(d,"tolerance",1e-12,.01,1e-8)
    elif action=="buoyancy":
        b=doc.get("buoyancy",{})
        if b.get("model","none") not in ("none","boussinesq"):raise ValueError("Advanced variable-density buoyancy preserved; use TOML")
        mode=d.get("mode")
        if mode=="none":
            doc.pop("buoyancy",None);doc.pop("gravity",None);return
        if mode!="boussinesq":raise ValueError("Choose Boussinesq or off")
        if not doc.get("energy") or doc["energy"].get("density","constant")!="constant":raise ValueError("Enable constant-density energy before Boussinesq")
        vec=d.get("vector")
        if not isinstance(vec,list) or len(vec)!=3:raise ValueError("Gravity requires XYZ")
        g=[number({"v":x},"v",-1000,1000) for x in vec]
        if sum(x*x for x in g)==0:raise ValueError("Gravity must not be zero")
        doc["gravity"]={**dict(doc.get("gravity",{})),"vector":g}
        doc["buoyancy"]={**dict(b),"model":"boussinesq","reference_temperature":number(d,"reference_temperature",10,5000,300),"expansion_coefficient":number(d,"expansion_coefficient",1e-9,1,.003333333)}
    else:raise ValueError("Unknown transport action")

def update_boundary_transport(doc,old,new,typ):
    """Retain compatible transport only; no unannounced loss of specified scalar BCs."""
    for name,r in old.get("scalar",{}).items():
        if ("value" in r and typ not in INLETS|{"wall"}) or ("flux" in r and typ not in {"wall","slip-wall","symmetry","wedge"}) or (r.get("convective_only") and typ not in INLETS) or ("periodic" in r and typ!="periodic"):
            raise ValueError("Scalar boundary conflicts with new physical type; first review scalar condition")
    if old.get("scalar"):new["scalar"]=old["scalar"]
    if typ in INLETS:
        for name,s in doc.get("scalars",{}).items():
            if "scalar" not in new:new["scalar"]={}
            if name not in new["scalar"]:new["scalar"][name]={"value":s.get("initial",0)}
        if doc.get("species"):
            if old.get("species"):new["species"]=old["species"]
            elif simple_species(doc):new["species"]={"mass_fractions":dict(doc["species"]["initial"]["mass_fractions"])}
            else:raise ValueError("Set inlet species through TOML for this advanced case")
    elif old.get("species") and not simple_species(doc):raise ValueError("Advanced species boundary preserved; edit TOML")
