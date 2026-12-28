"""Bounded wall-face original FoehnCraft CSV data audit, no inferred y+."""
from __future__ import annotations
import csv,math,re
from pathlib import Path
import numpy as np
from .native_derived import _regular
from .native_inspector import _file_digest
from .result_pages import browse
MAX_ROWS=20000
MAX_BYTES=8*1024**2
SERIES=re.compile(r"wall_[A-Za-z0-9_.-]{1,100}")
METRICS={"y_plus":("y_plus","-"),"u_tau":("u_tau","m/s"),"pressure":("pressure","Pa"),"shear_magnitude":(("tau_x","tau_y","tau_z"),"Pa")}
def targets(low,high):
    if low is None and high is None:return None
    if type(low) not in (int,float) or type(high) not in (int,float) or not all(math.isfinite(x) for x in (low,high)) or not 0<=low<high<=1e6:raise ValueError("Optional y+ target must satisfy 0 ≤ lower < upper ≤ 1e6")
    return [float(low),float(high)]
def parse(p,root,expected_case,expected_iteration,metric):
    _regular(p,root,MAX_BYTES);source=_file_digest(p)
    with p.open(encoding="utf-8-sig",newline="") as f:
        header=[];line=f.readline()
        while line.startswith("#"):
            header.append(line.rstrip("\r\n"))
            if len(header)>200 or len(line)>4096:raise ValueError("Native wall header exceeds limits")
            line=f.readline()
        if not line:raise ValueError("Wall table empty")
        metadata={}
        for h in header:
            m=re.fullmatch(r'# (format|version|foehncraft|case|solve|iteration) = (.+)',h)
            if m:metadata[m[1]]=m[2].strip('"')
        if metadata.get("format")!="foehncraft-wall" or metadata.get("version")!="2" or metadata.get("foehncraft")!="2.3.0" or metadata.get("case")!=expected_case or metadata.get("solve")!="steady" or metadata.get("iteration")!=str(expected_iteration):raise ValueError("Native wall table does not match selected steady result identity")
        columns=next(csv.reader([line]));unit_headers={}
        for h in header:
            m=re.match(r'# (\w+)\s*=\s*\{.*?unit\s*=\s*"([^"]+)"',h)
            if m:unit_headers[m[1]]=m[2]
        if len(set(columns))!=len(columns) or not all(x in columns and unit_headers.get(x)=="m" for x in ("x","y","z")):raise ValueError("Native wall table has no verified centroid coordinates")
        allowed=[]
        for key,(cols,unit) in METRICS.items():
            cols=(cols,) if isinstance(cols,str) else cols
            if all(x in columns and unit_headers.get(x)==unit for x in cols):allowed.append(key)
        if metric not in allowed:raise ValueError("Selected metric not exported by native wall table; do not infer missing y+")
        needed=METRICS[metric][0];needed=(needed,) if isinstance(needed,str) else needed
        index={k:columns.index(k) for k in ("x","y","z",*needed)}
        rows=[]
        for i,row in enumerate(csv.reader(f)):
            if i>=MAX_ROWS or len(row)!=len(columns):raise ValueError("Native wall table exceeds 20,000 rows or has malformed rows")
            try:
                point=[float(row[index[k]]) for k in ("x","y","z")]
                vals=[float(row[index[k]]) for k in needed]
            except (TypeError,ValueError,OverflowError):raise ValueError("Native wall table contains missing or malformed values") from None
            val=math.hypot(*vals) if len(vals)>1 else vals[0]
            if not all(math.isfinite(x) for x in (*point,val)) or metric in ("y_plus","u_tau","shear_magnitude") and val<0:raise ValueError("Native wall table contains invalid or nonfinite values")
            rows.append([*point,val])
    if not rows or _file_digest(p)!=source:raise ValueError("Native wall source empty or changed during audit")
    return rows,source,allowed,columns
def catalogue(exe,run):
    cat=browse(exe,run,{})
    entries=cat.get("native",{}).get("result",{}).get("available",[])
    walls=[]
    for v in entries:
        name=v.get("name","")
        if not SERIES.fullmatch(name) or not 0<v.get("rows",0)<=MAX_ROWS:continue
        cols=v.get("columns",[]);metrics=[]
        for k,(needed,_) in METRICS.items():
            needed=(needed,) if isinstance(needed,str) else needed
            if all(x in cols for x in needed):metrics.append(k)
        if metrics:walls.append({"series":name,"rows":v["rows"],"metrics":metrics})
    return {"walls":walls,"source_sha256":cat["source_sha256"]}
def audit(exe,run,root,case_name,iteration,series,metric,low,high,expected_source):
    if not isinstance(series,str) or not SERIES.fullmatch(series) or not isinstance(metric,str) or metric not in METRICS:raise ValueError("Choose native wall series and supported metric")
    band=targets(low,high)
    if band is not None and metric!="y_plus":raise ValueError("Optional band only applies to native y+")
    cat=browse(exe,run,{})
    if cat.get("source_sha256")!=expected_source:raise ValueError("Native wall source catalogue changed; reopen")
    entries=cat.get("native",{}).get("result",{}).get("available",[])
    match=next((x for x in entries if x.get("name")==series),None)
    if not match or match.get("file")!=series+".csv" or not 0<match.get("rows",0)<=MAX_ROWS:raise ValueError("Select bounded native wall series from current native catalogue")
    rows,source,allowed,columns=parse(run/match["file"],root,case_name,iteration,metric)
    if len(rows)!=match["rows"] or columns!=match["columns"]:raise ValueError("Wall CSV and native result catalogue disagree")
    arr=np.asarray(rows,dtype=float);values=arr[:,3];s=max(abs(float(values.min())),abs(float(values.max())))
    mean=float(np.mean(values/s))*s if s else 0.
    p95=float(np.percentile(values,95));median=float(np.median(values))
    if not all(math.isfinite(v) for v in (mean,p95,median)):raise ValueError("Wall statistics nonfinite")
    extent=np.ptp(arr[:,:3],axis=0)
    if not np.isfinite(extent).all():raise ValueError("Native wall coordinate extent is nonfinite")
    axes=sorted(range(3),key=lambda i:extent[i],reverse=True)[:2];normal=next(i for i in range(3) if i not in axes);planar=bool(extent[normal]<=max(1e-12,max(extent)*1e-9))
    stats={"min":float(values.min()),"max":float(values.max()),"mean":mean,"median":median,"p95":p95,"count":int(len(values))}
    if band is not None:stats["band"]={"below":int(np.count_nonzero(values<band[0])),"within":int(np.count_nonzero((values>=band[0])&(values<=band[1]))),"above":int(np.count_nonzero(values>band[1])),"target":band}
    return {"series":series,"source_sha256":source,"native_tool":"result.page catalogue + original wall CSV","available_metrics":allowed,"metric":metric,"units":METRICS[metric][1],"rows":rows,"stats":stats,"projection":{"axes":["xyz"[i] for i in axes],"axis_aligned_planar":planar},"basis":"original native wall face rows; unweighted samples, no area weighting or interpolation; y+ only when native exported"}
