"""Native steady moving-reference-frame setup; one rotor zone and explicit wall motion."""
import math
from .transport import number

def vector(data,key,lo,hi):
    v=data.get(key)
    if not isinstance(v,list) or len(v)!=3:raise ValueError("Enter three components for "+key)
    return [number({"v":x},"v",lo,hi) for x in v]
def simple_mrf(doc):
    r=doc.get("mrf",[])
    return isinstance(r,list) and len(r)<=1 and all(not set(x)-{"zone","axis","origin","omega","rpm","walls"} for x in r)
def wall_velocity(axis,origin,omega):
    x,y,z=[f"({v}-{o:.15g})" if o>=0 else f"({v}+{-o:.15g})" for v,o in zip("xyz",origin)]
    a,b,c=[omega*q for q in axis]
    def mul(k,v):return f"({k:.15g})*{v}"
    return [f"{mul(b,z)}-{mul(c,y)}",f"{mul(c,x)}-{mul(a,z)}",f"{mul(a,y)}-{mul(b,x)}"]
def apply_mrf(c,d,zones):
    doc=c.doc
    if not simple_mrf(doc):raise ValueError("Existing multi-rotor or advanced MRF is preserved; use TOML")
    if d["action"]=="mrf_remove":
        doc.pop("mrf",None);return
    if any(k in doc for k in ("time","vof","two_fluid","regions","interfaces","energy","species","chemistry","scalars","buoyancy","radiation","sliding","mesh_motion","sph")):raise ValueError("Graphical MRF supports steady, single-phase, isothermal flow without other advanced models")
    if doc.get("turbulence",{}).get("model","laminar")!="laminar":raise ValueError("This tested MRF editor supports laminar flow; advanced RANS use TOML")
    if not doc.get("fluid") or not doc.get("boundary"):raise ValueError("Configure fluid and boundaries")
    zone=d.get("zone")
    if zone not in {r["name"] for r in zones}:raise ValueError("Preview actual rotor mesh and choose a native zone")
    if len(zones)<2:raise ValueError("Select mesh with distinct rotor and stationary zones")
    axis=vector(d,"axis",-1e6,1e6);mag=math.sqrt(sum(x*x for x in axis))
    if mag<1e-12:raise ValueError("Nonzero axis required")
    axis=[x/mag for x in axis];origin=vector(d,"origin",-1e5,1e5)
    unit=d.get("unit","rpm")
    if unit not in ("rpm","rad/s"):raise ValueError("Select rpm or rad/s")
    speed=number(d,"speed",-100000,100000);omega=speed*2*math.pi/60 if unit=="rpm" else speed
    walls=d.get("walls",[])
    if not isinstance(walls,list) or len(set(walls))!=len(walls) or any(doc["boundary"].get(n,{}).get("type")!="wall" for n in walls):raise ValueError("Choose existing wall boundary groups only")
    row={"zone":zone,"origin":origin,"axis":axis,"omega":omega}
    if walls:row["walls"]=walls
    if d.get("set_wall_motion"):
        if not walls:raise ValueError("Select at least one rotor wall to set motion")
        if doc.get("analytic"):raise ValueError("This case has a fixed analytic reference; wall motion changes must use TOML and update reference")
        for w in walls:doc["boundary"][w]["velocity"]=wall_velocity(axis,origin,omega)
    doc["mrf"]=[row]
