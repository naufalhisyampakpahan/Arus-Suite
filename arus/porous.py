"""Native isotropic Darcy–Forchheimer porous media (constant property laminar flow)."""
from .transport import number
def ergun(porosity,diameter):
    e,d=porosity,diameter
    return 150*(1-e)**2/(e**3*d*d),3.5*(1-e)/(e**3*d)

def apply_porous(c,d,zones):
    doc=c.doc
    existing=doc.get("regions",{})
    if len(existing)>1 or any(r.get("kind")!="porous" or set(r)-{"kind","zones","porous"} or set(r.get("porous",{}))-{"porosity","viscous","inertial","source"} or any(not isinstance(r["porous"].get(k,0),(float,int)) for k in ("porosity","viscous","inertial")) for r in existing.values()):raise ValueError("Advanced or non-porous regions are preserved; use TOML")
    if doc.get("interfaces") or any(k in doc for k in ("vof","two_fluid","energy","species","chemistry","scalars","buoyancy","mrf","sliding","spray","fog","sph")):raise ValueError("This graphical porous model supports isothermal laminar flow only")
    if d["action"]=="porous_remove":
        doc.pop("regions",None);return
    if not doc.get("fluid") or not doc.get("boundary"):raise ValueError("Configure fluid and boundaries first")
    if doc.get("turbulence",{}).get("model","laminar")!="laminar":raise ValueError("Choose laminar numerics for this verified subset")
    valid={z["name"] for z in zones}
    selected=d.get("zones",[])
    if not isinstance(selected,list) or not selected or len(set(selected))!=len(selected) or not set(selected)<=valid:raise ValueError("Preview mesh and select actual native cell zones")
    e=number(d,"porosity",.001,1)
    mode=d.get("mode")
    if mode=="ergun":
        dia=number(d,"diameter",1e-7,1e2)
        k,f=ergun(e,dia)
        if not 0<=k<=1e20 or not 0<=f<=1e14:raise ValueError("Computed resistance outside supported numeric range")
        source=f"Ergun spherical packing, particle diameter {dia:.12g} m; coefficients based on superficial velocity"
    elif mode=="manual":
        k=number(d,"viscous",0,1e20);f=number(d,"inertial",0,1e14);source="User supplied isotropic Darcy–Forchheimer coefficients"
    else:raise ValueError("Select manual coefficients or Ergun")
    name=next(iter(existing),"arus_porous")
    doc["regions"]={name:{"kind":"porous","zones":selected,"porous":{"porosity":e,"viscous":k,"inertial":f,"source":source}}}
