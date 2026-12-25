"""Port-based heat and mass ledgers for the included single-pass counterflow example."""
from math import isfinite, log

def summarize(doc, result):
    # Never infer an exchanger from arbitrary case geometry. This is a fixed named-port
    # contract for the generated flat plate passage pair. Other cases use native reports.
    gen=doc.get("mesh",{}).get("generate",{})
    if {z.get("name") for z in gen.get("zones",[])}!={"hot_channel","steel_plate","cold_channel"} or not doc.get("energy") or not doc.get("regions",{}).get("plate"):
        return None
    if doc.get("time") or doc.get("energy",{}).get("temperature_dependent",True) or not result or not result.get("solves"):
        return None
    s=result["solves"][-1]
    thermal=next((x for x in s.get("scalars",[]) if x.get("name")=="temperature"),{})
    heat={x["boundary"]:x for x in thermal.get("boundaries",[])}
    flow={x["name"]:x for x in s.get("boundaries",[])}
    ports=("xmin","xmax","cold_inlet","cold_outlet")
    if not all(x in heat and x in flow for x in ports):return None
    def port(name, direction):
        f,t=flow[name],heat[name]
        vals=(f.get("mass_flow"), f.get("mean_pressure"), t.get("mixed_mean"), t.get("enthalpy_flow"),t.get("heat_flow"))
        if not all(isinstance(v,(float,int)) and isfinite(v) for v in vals):raise ValueError("incomplete native port")
        m,p,temp,h,q=vals
        if m*direction<=0:raise ValueError("reversed flow")
        return {"name":name,"mass_kg_s":m,"pressure_pa":p,"temperature_k":temp,"enthalpy_in_w":h,"conduction_in_w":q}
    try:
        hi,ho,ci,co=(port(n,d) for n,d in zip(ports,(-1,1,-1,1)))
        qhot=sum(x["enthalpy_in_w"]+x["conduction_in_w"] for x in (hi,ho))
        qcold=-sum(x["enthalpy_in_w"]+x["conduction_in_w"] for x in (ci,co))
        d1=hi["temperature_k"]-co["temperature_k"];d2=ho["temperature_k"]-ci["temperature_k"]
        cp=float(doc["fluid"]["specific_heat"])
        if min(d1,d2,cp,qhot,qcold)<=0:return None
        lmtd=(d1-d2)/log(d1/d2) if abs(d1-d2)>1e-7 else (d1+d2)/2
        area=(gen["upper"][0]-gen.get("lower",[0,0,0])[0])*(gen["upper"][2]-gen.get("lower",[0,0,0])[2])
        if area<=0:return None
        qmean=(qhot+qcold)/2
        qmax=min(abs(hi["mass_kg_s"]),abs(ci["mass_kg_s"]))*cp*(hi["temperature_k"]-ci["temperature_k"])
        if qmax<=0:return None
        return {"converged":s.get("converged",False),"hot_in":hi,"hot_out":ho,"cold_in":ci,"cold_out":co,
            "hot_duty_w":qhot,"cold_duty_w":qcold,"duty_w":qmean,"imbalance_fraction":abs(qhot-qcold)/qmean,
            "hot_mass_imbalance_fraction":abs(hi["mass_kg_s"]+ho["mass_kg_s"])/abs(hi["mass_kg_s"]),
            "cold_mass_imbalance_fraction":abs(ci["mass_kg_s"]+co["mass_kg_s"])/abs(ci["mass_kg_s"]),
            "hot_dp_pa":hi["pressure_pa"]-ho["pressure_pa"],"cold_dp_pa":ci["pressure_pa"]-co["pressure_pa"],
            "lmtd_k":lmtd,"area_m2":area,"overall_u_w_m2k":qmean/(area*lmtd),
            "effectiveness":qmean/qmax,"method":"Native port enthalpy + conductive heat, mixed-mean temperature; apparent U of smooth single pair."}
    except (KeyError,TypeError,ValueError,ZeroDivisionError):return None
