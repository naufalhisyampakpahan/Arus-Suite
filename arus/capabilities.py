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
 "case.upgrade":"Actual native legacy case format preview, exact copy and native resolver check; original remains unchanged",
 "case.resolve":"Actual native read-only resolution of active case with bounded thread/iteration previews",
 "case.estimate":"Actual native read-only cost preview for bounded supported meshes; host/device bytes, output volume, step budget and nullable wall time",
 "diag.codes":"Actual native diagnostic registry, severity and searchable code lookup",
 "case.schema":"Actual full native D77 JSON Schema reference with paginated index and local reference navigation; not editor coverage",
 "case.check":"Native precheck through flow --check",
 "materials.list":"Native material catalogue (curated fluids)",
 "materials.show":"Native material property lookup",
 "materials.steam":"Native IF97 steam state, seven input modes and saturation table",
 "mesh.process":"Native mesh generation and report",
 "mesh.surface":"Actual native STL triangle topology audit of bounded active original or generated/normalized file; read-only, no repair",
 "flow.run":"Native solver for covered case models",
 "result.read":"Native result reader and diagnostic reports",
 "result.page":"Actual native bounded result catalogue, CSV and JSONL paging for selected finished/diagnostic flow run",
}
PARTIAL={
 "journal.replay":"Original bounded same-thread fixed educational session lifecycle journal, native call status/diagnostic parity; no arbitrary user journal",
 "session.open":"Actual same-thread journal lifecycle call status verified; separate native MCP thread cannot preserve session and replay returns no field arrays",
 "session.info":"Actual same-thread journal lifecycle call status verified; separate native MCP thread cannot preserve session and replay returns no field arrays",
 "session.advance":"Actual same-thread journal lifecycle call status verified; separate native MCP thread cannot preserve session and replay returns no field arrays",
 "session.get":"Actual same-thread journal lifecycle call status verified; separate native MCP thread cannot preserve session and replay returns no field arrays",
 "session.set":"Actual same-thread journal lifecycle call status verified; separate native MCP thread cannot preserve session and replay returns no field arrays",
 "session.snapshot":"Actual same-thread journal lifecycle call status verified; separate native MCP thread cannot preserve session and replay returns no field arrays",
 "session.restore":"Actual same-thread journal lifecycle call status verified; separate native MCP thread cannot preserve session and replay returns no field arrays",
 "session.close":"Actual same-thread journal lifecycle call status verified; separate native MCP thread cannot preserve session and replay returns no field arrays",
 "session.list":"Actual same-thread journal lifecycle call status verified; separate native MCP thread cannot preserve session and replay returns no field arrays",

 "body.run":"Actual native isolated ideal no-contact mass-spring-damper response with independent analytic velocity/displacement and energy checks; other forces, impact and coupling unverified",
 "body.springcurve":"Actual native isolated educational linear/progressive and two-linear-series/parallel spring curves, closed-form force comparison and original CSV; other elements and coupling unverified",
 "radiation.mie":"Actual native built-in liquid-water Lorenz-Mie table, bounded Planck temperature and radius grid; other materials, imported indices and coupling unverified",
 "expression.eval":"Actual native D53 compilation and bounded evaluation with numeric constants; external tables not mapped",
 "system.commands":"Read-only native catalogue (this view)",

 "run.status":"Local run phase and logs",
 "run.stop":"Local process stop; exact native stop not mapped",
 "post.dataset":"Actual bounded native graph/field HDF5 export for accepted single-block steady run, not every native source type",
 "post.derive":"Actual scoped steady native derived fields (five families), partial broader native coverage",
 "post.datums":"Actual scoped steady native axis-aligned cut/faces plus oblique planes, finite discs/rectangles, boundary, box and cylinder; other native datums/transient remain unverified",
 "study.poisson":"Actual bounded manufactured native Poisson verification lab, CPU/serial backends and selected solvers",
 "study.scalar":"Actual bounded native manufactured scalar verification with central/upwind, diffusion/advection, CPU grids and original error/order checks; not arbitrary scalar cases",
 "bench.suite":"Actual native bounded CPU bench.suite timing using pinned original channel/cavity fixtures, native no_reference and memory stops retained; other cases/GPU not mapped",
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
