"""Conjugate heat transfer using actual mesh cell zones and native solid materials."""
from functools import lru_cache
import math,re
from .transport import number

MATERIAL="arus_cht_solid"
REGION="arus_solid"
CONTACT="arus_contact"
def native_zones(path):
    if not path or not path.is_file():return []
    try:s=path.stat();return _native_zones(path,s.st_mtime_ns,s.st_size)
    except (OSError,ValueError,KeyError):return []
@lru_cache(maxsize=8)
def _native_zones(path,modified,size):
    import h5py,numpy as np
    with h5py.File(path,"r") as f:
        d=f["VTKHDF/internal"];ids=d["CellData/zone"]
        from .viewer import owned_mask,MAX_CELLS,MAX_RAW_CELLS
        if len(ids)>MAX_RAW_CELLS:return []
        keep=owned_mask(d)
        if int(keep.sum())>MAX_CELLS or len(ids)!=len(keep):return []
        names={}
        for row in d["FieldData/zone_names"][:]:
            raw=row.decode("utf-8") if isinstance(row,bytes) else str(row)
            key,name=raw.split("=",1);names[int(key)]=name
        keys,counts=np.unique(ids[:][keep],return_counts=True)
        if any(int(k) not in names for k in keys):return []
        return [{"id":int(k),"name":names[int(k)],"cells":int(n)} for k,n in zip(keys,counts)]

def simple_cht(doc):
    """Do not overwrite user-authored advanced materials, separate fluid regions or couplings."""
    r=doc.get("regions",{});i=doc.get("interfaces",{});m=doc.get("materials",{})
    if not r and not i:return MATERIAL not in m
    if len(r)!=1 or len(i)>1:return False
    name,row=next(iter(r.items()))
    if row.get("kind")!="solid" or set(row)-{"kind","material","zones","initial"} or set(row.get("initial",{}))-{"temperature"}:return False
    material=m.get(row.get("material"))
    if not material or set(material)-{"kind","density","specific_heat","conductivity","description"} or material.get("kind")!="solid":return False
    if not all(isinstance(material.get(k),(int,float)) for k in ("density","specific_heat","conductivity")):return False
    if any(set(x)-{"regions","contact_resistance"} or set(x.get("regions",[]))!={"fluid",name} for x in i.values()):return False
    return True

def apply_cht(c,d,zones):
    doc=c.doc
    if d["action"]=="cht_zone":
        # Add a named grid-aligned solid zone to a simple generated uniform hex domain.
        g=doc.get("mesh",{}).get("generate")
        if not g or g.get("type","hex")!="hex" or set(g)-{"type","dimension","lower","upper","cells","zones","refine"} or g.get("refine",0):raise ValueError("Zone creator requires a uniform generated hex box; use an existing multi-zone mesh or TOML")
        if doc.get("regions") or doc.get("interfaces") or g.get("zones"):raise ValueError("Existing zones or regions are preserved; use TOML to modify them")
        name=d.get("name","plate")
        if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}",name) or name=="fluid":raise ValueError("Choose a distinct solid zone name")
        axis=d.get("axis")
        if axis not in ("x","y","z"):raise ValueError("Choose an axis")
        j="xyz".index(axis);dim=g.get("dimension",3)
        if j>=dim:raise ValueError("Choose an active mesh direction")
        lo=list(g.get("lower",[0,0,0]));hi=list(g["upper"]);n=g["cells"][j]
        cut=number(d,"cut",lo[j],hi[j]);q=(cut-lo[j])*n/(hi[j]-lo[j])
        if abs(q-round(q))>1e-7 or not 1<=round(q)<n:raise ValueError("Cut must be on an interior cell face; choose an aligned grid coordinate")
        side=d.get("side")
        if side=="lower":hi[j]=cut
        elif side=="upper":lo[j]=cut
        else:raise ValueError("Choose lower or upper side")
        g["zones"]=[{"name":name,"lower":lo,"upper":hi}]
        return
    if not simple_cht(doc):raise ValueError("Advanced region/interface/material model preserved; use TOML")
    if any(k in doc for k in ("vof","two_fluid","species","chemistry","scalars","buoyancy","radiation","mrf","sliding","sph")):raise ValueError("This CHT editor supports a single incompressible fluid and a solid region, without other advanced models")
    if d["action"]=="cht_remove":
        doc.pop("regions",None);doc.pop("interfaces",None)
        # Keep material and mesh zones for reuse; the old region no longer changes physics.
        if MATERIAL in doc.get("materials",{}):doc["materials"].pop(MATERIAL)
        if "materials" in doc and not doc["materials"]:doc.pop("materials")
        return
    if not doc.get("energy") or doc["energy"].get("density","constant")!="constant" or doc["energy"].get("temperature_dependent",True):raise ValueError("Enable constant-property, constant-density energy first")
    available={z["name"] for z in zones}
    selected=d.get("zones")
    if not isinstance(selected,list) or not selected or len(set(selected))!=len(selected) or not set(selected)<available:raise ValueError("Preview a native multi-zone mesh and select solid zones, leaving at least one fluid zone")
    r=doc.get("regions",{});name=next(iter(r),REGION)
    previous=r.get(name,{})
    material=previous.get("material",MATERIAL)
    if material in doc.get("materials",{}) and not r:raise ValueError("Solid material name already exists; use TOML")
    props={"kind":"solid","density":number(d,"density",1e-3,1e6),"specific_heat":number(d,"specific_heat",1e-3,1e7),"conductivity":number(d,"conductivity",1e-9,1e6)}
    if "materials" not in doc:doc["materials"]={}
    doc["materials"][material]=props
    doc["regions"]={name:{"kind":"solid","zones":selected,"material":material,"initial":{"temperature":number(d,"initial",1,5000,300)}}}
    interface=next(iter(doc.get("interfaces",{})),CONTACT)
    doc["interfaces"]={interface:{"regions":["fluid",name],"contact_resistance":number(d,"resistance",0,100,0)}}
    # Deliberate, user-visible energy solve controls; no silent convergence relaxation.
    if "energy_tolerance" in d:
        if "solver" not in doc:doc["solver"]={}
        if "energy" not in doc["solver"]:doc["solver"]["energy"]={}
        en=doc["solver"]["energy"]
        en["tolerance"]=number(d,"energy_tolerance",1e-12,.01,1e-9)
        it=number(d,"energy_iterations",1,10000,300);sw=number(d,"energy_sweeps",1,20,2)
        if int(it)!=it or int(sw)!=sw:raise ValueError("Energy iterations and sweeps must be integers")
        en["max_iter"]=int(it);en["sweeps"]=int(sw)

def interfaces(s):
    """Exact inter-region heat transfer rows returned by the native result."""
    return [row for x in s.get("scalars",[]) if x.get("name")=="temperature" for row in x.get("boundaries",[]) if row.get("interface")]
