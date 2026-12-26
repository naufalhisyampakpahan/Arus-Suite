"""Read-only native catalogue and scoped equivalent-workflow audit registry.

The tool list comes from the real selected executable. Status describes tested
Arus 2.3.0 baseline workflows, not tool invocation, solver feature availability,
or physical validation of the user's current case. Never run a catalogue action.
"""
from functools import lru_cache
from pathlib import Path
from .flow_config import solver_json

WORKFLOW={
 "system.info":"Actual native engine identity, platform, features and advertised flow backends",
 "system.backends":"Actual compiled kernel backend inventory; not runtime GPU validation",
 "case.resolve":"Actual native read-only resolution of active case with bounded thread/iteration previews",
 "case.estimate":"Actual native read-only cost preview for bounded supported meshes; host/device bytes, output volume, step budget and nullable wall time",
 "diag.codes":"Actual native diagnostic registry, severity and searchable code lookup",
 "case.check":"Native precheck through flow --check",
 "materials.list":"Native material catalogue (curated fluids)",
 "materials.show":"Native material property lookup",
 "materials.steam":"Native IF97 steam state, seven input modes and saturation table",
 "mesh.process":"Native mesh generation and report",
 "flow.run":"Native solver for covered case models",
 "result.read":"Native result reader and diagnostic reports",
 "result.page":"Actual native bounded result catalogue, CSV and JSONL paging for selected finished/diagnostic flow run",
}
PARTIAL={
 "system.commands":"Read-only native catalogue (this view)",
 "case.schema":"Curated flow schema fields",
 "mesh.surface":"CAD surface and boundaries; exact tool not mapped",
 "run.status":"Local run phase and logs",
 "run.stop":"Local process stop; exact native stop not mapped",
 "post.dataset":"Native VTU/VTKHDF reader",
 "post.derive":"Viewer speed, slices, probes",
 "study.scalar":"Passive scalar solver workflow",
 "bench.suite":"Local engineering benchmarks",
}
def parse(data):
    if not isinstance(data,dict) or data.get("format")!="foehn.tool-catalogue" or data.get("version")!=1:
        raise ValueError("Unsupported FoehnCraft tool catalogue format")
    version=data.get("foehncraft_version");tools=data.get("tools")
    if not isinstance(version,str) or len(version)>80 or not isinstance(tools,list) or not 1<=len(tools)<=256:
        raise ValueError("Invalid FoehnCraft catalogue")
    seen=set();out=[]
    for row in tools:
        if not isinstance(row,dict):raise ValueError("Malformed native tool entry")
        key,cat,summary,action=(row.get(k) for k in ("id","category","summary","action"))
        if not all(isinstance(v,str) and 0<len(v)<=n for v,n in ((key,100),(cat,80),(summary,1500),(action,40))) or key in seen:
            raise ValueError("Malformed or duplicate native tool entry")
        seen.add(key)
        status,reason="unverified","No equivalent Arus workflow verified in this registry"
        if version=="2.3.0":
            if key in WORKFLOW:status,reason="workflow",WORKFLOW[key]
            elif key in PARTIAL:status,reason="partial",PARTIAL[key]
        else:reason="Audit registry is scoped to solver 2.3.0; this version has not been verified"
        out.append({"id":key,"category":cat,"summary":summary,"action":action,"status":status,"evidence":reason})
    return {"version":version,"audit_version":"2.3.0","tools":out,"categories":sorted({r["category"] for r in out})}
@lru_cache(maxsize=4)
def _read(exe,mtime,size):
    return parse(solver_json(exe,["commands","--json"]))
def capabilities(exe):
    if exe is None or not Path(exe).is_file():raise ValueError("Select the original FoehnCraft executable in Workbench first")
    path=Path(exe).resolve();stat=path.stat()
    return _read(str(path),stat.st_mtime_ns,stat.st_size)
