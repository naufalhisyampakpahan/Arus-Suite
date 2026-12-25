"""Bounded one-factor native parameter studies on immutable steady case/mesh."""
import math,re
from .core import Case

def available(case):
    d=case.doc.unwrap()
    if "time" in d or any(k in d for k in ("vof","two_fluid","mrf","sliding","energy","regions","scalars","species","chemistry","sph","spray","schedule","analytic")) or d.get("run",{}).get("restart") or d.get("verification",{}).get("levels"):return []
    opts=[]
    f=d.get("fluid",{})
    if not f.get("material"):
        for k,lo,hi,u in (("density",1e-9,1e6,"kg/m³"),("viscosity",1e-12,1e6,"Pa·s")):
            if isinstance(f.get(k),(int,float)):opts.append({"key":"fluid."+k,"value":f[k],"min":lo,"max":hi,"unit":u})
    for n,b in d.get("boundary",{}).items():
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,48}",n):continue
        for typ,k,lo,hi,u in (("velocity-inlet","normal_velocity",1e-12,1e4,"m/s"),("mass-flow-inlet","mass_flow",1e-12,1e6,"kg/s"),("static-pressure-outlet","pressure",-1e9,1e9,"Pa")):
            if b.get("type")==typ and isinstance(b.get(k),(float,int)):opts.append({"key":f"boundary.{n}.{k}","value":b[k],"min":lo,"max":hi,"unit":u})
    return opts

def parameter_plan(case,d):
    opts={x["key"]:x for x in available(case)}
    key=d.get("key")
    if key not in opts:raise ValueError("Choose an available numeric parameter of a steady single-phase case without fixed analytic references")
    raw=d.get("values")
    if not isinstance(raw,list) or not 2<=len(raw)<=5:raise ValueError("Enter 2–5 distinct values")
    try:v=[float(x) for x in raw]
    except (ValueError,TypeError):raise ValueError("Enter finite numerical values")
    o=opts[key]
    if len(set(v))!=len(v) or not all(math.isfinite(x) and o["min"]<=x<=o["max"] for x in v):raise ValueError("Parameter values must be distinct, finite and inside range")
    return {"parameter":key,"values":v,"unit":o["unit"],"baseline":o["value"]}

def row(result,x,elapsed,mem):
    s=result.get("solves",[])
    if len(s)!=1:raise ValueError("Expected a single native result for each parameter value")
    s=s[0];b=s.get("boundaries",[])
    i=[z for z in b if "inlet" in z["kind"]];o=[z for z in b if "outlet" in z["kind"]]
    delta=i[0]["mean_pressure"]-o[0]["mean_pressure"] if len(i)==len(o)==1 else None
    return {"value":x,"cells":s["cells"],"mesh_hash":s["mesh_hash"],"iterations":s["iterations"],"converged":bool(s["converged"]),"mass_imbalance":s["mass_imbalance"],"delta_p":delta,"boundary_mass_flows":{z["name"]:z["mass_flow"] for z in b},"wall_seconds":elapsed,"native_estimate_mb":mem,"native_exit":result.get("exit_code"),"limitations":result.get("limitations",[])}
