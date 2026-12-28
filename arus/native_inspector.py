"""Narrow, read-only wrappers for original FoehnCraft inspection tools.

No generic call endpoint, input path or raw override is accepted from clients.
Native commands use a private write root; inherited journaling is disabled.
"""
from __future__ import annotations
import hashlib,json,math,os,re,subprocess,tempfile,tomllib
from pathlib import Path

_MAX_CASE=512*1024
_MAX_OUTPUT=2*1024*1024
_SYSTEM_TOOLS=("system.info","system.backends","diag.codes","case.schema")
def _text(v,limit):
    return isinstance(v,str) and 0<len(v)<=limit
def _string_list(v):
    return isinstance(v,list) and len(v)<=128 and all(_text(x,256) for x in v) and len(v)==len(set(v))
def _envelope(raw,tool,rc):
    def nonfinite(_):raise ValueError("Nonfinite native JSON")
    try:d=json.loads(raw,parse_constant=nonfinite)
    except (TypeError,ValueError):raise ValueError("Native inspector did not return a valid JSON envelope") from None
    if not isinstance(d,dict) or d.get("format")!="foehn.tool-result" or d.get("version")!=1 or d.get("tool")!=tool or d.get("tool_version")!=1:
        raise ValueError("Unsupported or mismatched native result envelope")
    if type(d.get("exit_code")) is not int or d["exit_code"]!=rc or not isinstance(d.get("diagnostics"),list) or not isinstance(d.get("limitations"),list):
        raise ValueError("Malformed native result envelope")
    if rc==0 and (d.get("status")!="finished" or not isinstance(d.get("result"),dict)):
        raise ValueError("Native inspector did not complete")
    if rc!=0 and (d.get("status")!="error" or d.get("result") is not None):
        raise ValueError("Unexpected native inspector error envelope")
    return d
def _native(exe,tool,payload=None,read_root=None,cwd=None):
    p=Path(exe).resolve() if exe else None
    if p is None or not p.is_file():raise ValueError("Select original FoehnCraft executable first")
    if tool not in (*_SYSTEM_TOOLS,"case.resolve","case.estimate","result.page","expression.eval"):raise ValueError("Unsupported native inspector tool")
    if tool in _SYSTEM_TOOLS and payload is not None:raise ValueError("System inspector takes no input")
    env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-inspector-") as td:
        scratch=Path(td).resolve()
        args=[str(p),"call",tool,"--json","--quiet","--read-root",str(read_root or scratch),"--write-root",str(scratch)]
        if payload is not None:args+=["--input","-"]
        # Keep output out of memory until the subprocess exits; enforce a read cap.
        with tempfile.TemporaryFile(dir=scratch) as out,tempfile.TemporaryFile(dir=scratch) as err:
            try:r=subprocess.run(args,input=None if payload is None else json.dumps(payload,allow_nan=False).encode("utf-8"),stdout=out,stderr=err,cwd=cwd or scratch,env=env,timeout=12,check=False)
            except subprocess.TimeoutExpired:raise ValueError("Native inspector timed out; no case was changed") from None
            if out.tell()>_MAX_OUTPUT:raise ValueError("Native inspector response exceeds 2 MiB")
            out.seek(0);raw=out.read()
        result=_envelope(raw,tool,r.returncode)
    if r.returncode and tool not in ("case.resolve","case.estimate","result.page","expression.eval"):
        codes=[x.get("code","") for x in result["diagnostics"] if isinstance(x,dict)]
        raise ValueError("Native inspector rejected query"+(": "+", ".join(codes) if codes else ""))
    return result
def engine_inventory(exe):
    info=_native(exe,"system.info")["result"]
    native_backends=_native(exe,"system.backends")["result"]
    if info.get("format")!="foehncraft.info" or info.get("format_version")!="2.0" or not all(_text(info.get(k),512) for k in ("version","commit","platform","cpu")):
        raise ValueError("Unsupported native engine info")
    if not all(type(info.get(k)) is int and info[k]>=0 for k in ("threads","ranks")) or not all(_string_list(info.get(k)) for k in ("features","backends","flow_backends")):
        raise ValueError("Malformed native engine info")
    if not _string_list(native_backends.get("backends")) or native_backends["backends"]!=info["backends"]:
        raise ValueError("Native backend inventory and engine info differ")
    return {"info":info,"kernel_backends":native_backends["backends"],"flow_backends":info["flow_backends"],
            "basis":"compiled/advertised native backends only; not proof of GPU hardware availability or successful execution"}
def diagnostic_codes(exe):
    data=_native(exe,"diag.codes")["result"];rows=data.get("codes")
    if data.get("format")!="foehncraft.codes" or data.get("format_version")!="2.0" or not isinstance(rows,list) or not 1<=len(rows)<=2000:
        raise ValueError("Unsupported native diagnostic registry")
    seen=set()
    for c in rows:
        if not isinstance(c,dict) or not _text(c.get("code"),40) or not re.fullmatch("[A-Z][A-Z0-9_]+",c["code"]) or c["code"] in seen or c.get("severity") not in ("note","warning","error") or not _text(c.get("title"),8000):
            raise ValueError("Malformed native diagnostic registry")
        seen.add(c["code"])
    return data
def _flatten(d,prefix=()):
    for k,v in d.items():
        path=prefix+(k,)
        if isinstance(v,dict) and v:yield from _flatten(v,path)
        else:yield path,v
def _display(v):
    # The result is a display string (not a raw JSON value); timestamps and
    # unusual TOML float tokens are preserved as text, with no fabricated zero.
    return json.dumps(v,ensure_ascii=False,sort_keys=True,default=str,separators=(", ",": "))
def compare_toml(source,resolved):
    try:a=dict(_flatten(tomllib.loads(source)));b=dict(_flatten(tomllib.loads(resolved)))
    except (ValueError,TypeError,RecursionError):raise ValueError("Cannot compare source and resolved TOML") from None
    paths=sorted(a.keys()|b.keys())
    if len(paths)>4000:raise ValueError("Resolved input exceeds the 4000-key comparison limit")
    rows=[]
    for k in paths:
        before=_display(a[k]) if k in a else None;after=_display(b[k]) if k in b else None
        # Numeric 1 versus 1.0 is semantically equivalent except bool.
        same=(before==after) or (k in a and k in b and type(a[k]) in (int,float) and type(b[k]) in (int,float) and a[k]==b[k])
        status="added" if k not in a else "removed" if k not in b else "unchanged" if same else "changed"
        rows.append({"path":list(k),"before":before,"after":after,"status":status})
    return rows
def resolve_case(exe,case,root,overrides):
    if not isinstance(overrides,dict) or set(overrides)-{"threads","max_iterations"}:
        raise ValueError("Only threads and max_iterations may be previewed; no paths or raw overrides")
    args={}
    for k,hi in (("threads",64),("max_iterations",1_000_000)):
        if k in overrides:
            v=overrides[k]
            if type(v) is not int or not 1<=v<=hi:raise ValueError(f"{k}: enter integer 1–{hi}")
            args[k]=v
    root=Path(root).resolve();case=Path(case).resolve()
    if not root.is_dir() or not case.is_file() or case.suffix.lower()!=".toml" or not case.is_relative_to(root):
        raise ValueError("Resolve only the active project TOML inside its project directory")
    if case.stat().st_size>_MAX_CASE:raise ValueError("Case exceeds 512 KiB inspector limit")
    raw=case.read_bytes()
    if len(raw)>_MAX_CASE:raise ValueError("Case exceeds 512 KiB inspector limit")
    source=raw.decode("utf-8-sig");digest=hashlib.sha256(raw).hexdigest()
    native=_native(exe,"case.resolve",{"case":str(case),**args},root,case.parent)
    if hashlib.sha256(case.read_bytes()).hexdigest()!=digest:raise ValueError("Case changed during inspection; refresh and retry")
    rows=[]
    if native["status"]=="finished":
        r=native["result"];text=r.get("toml")
        if r.get("format")!="foehncraft.resolved" or r.get("format_version")!="2.0" or not isinstance(text,str) or len(text)>_MAX_OUTPUT or not _text(r.get("case_file"),4096):
            raise ValueError("Unsupported native resolved case result")
        # The native case path is checked independently; never accept another case.
        if Path(r["case_file"]).resolve()!=case:raise ValueError("Native resolved result references a different case")
        rows=compare_toml(source,text)
    return {"native":native,"comparison":rows,"case_sha256":digest,"case_name":case.name,"overrides":args,
            "basis":"native case.resolve read-only preview; not case.check, mesh validation, solve, or applied overrides"}

# Native case.estimate prepares mesh topology, not just a formula. Bound known
# kinds before issuing it (including refinement sweeps and imported mesh headers).
_ESTIMATE_CELLS=250_000
_ESTIMATE_MESH_BYTES=32*1024**2
def _uint(x,lo=0,hi=2**53-1):
    return type(x) is int and lo<=x<=hi
def _nonnegative(x):
    return type(x) in (int,float) and 0<=x<=2**53-1 and math.isfinite(x)
def _file_digest(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def _gmsh_bound(p):
    if p.stat().st_size>_ESTIMATE_MESH_BYTES:
        raise ValueError("Preview mesh exceeds 32 MiB; use a smaller ASCII Gmsh mesh")
    with p.open("rb") as f:
        if f.readline(256).strip()!=b"$MeshFormat":raise ValueError("Preview requires ASCII Gmsh 2.2 or 4.1 mesh")
        header=f.readline(256).split()
        if len(header)!=3 or header[0] not in (b"2.2",b"4.1") or header[1:]!=[b"0",b"8"]:
            raise ValueError("Preview requires ASCII Gmsh 2.2 or 4.1 mesh")
        counts={}
        for line in f:
            key=line.strip()
            if key in (b"$Nodes",b"$Elements"):
                fields=f.readline(256).split()
                expected=1 if header[0]==b"2.2" else 4
                if len(fields)!=expected or key in counts or any(not x.isdigit() or len(x)>10 for x in fields):
                    raise ValueError("Invalid Gmsh count header")
                nums=list(map(int,fields));count=nums[0] if expected==1 else nums[1]
                if not 1<=count<=(_ESTIMATE_CELLS if key==b"$Elements" else 500_000):
                    raise ValueError("Gmsh mesh exceeds 250,000 total element / 500,000 node preview limit")
                if expected==4 and (nums[0]>count or nums[2]<1 or nums[3]<nums[2] or nums[3]>10_000_000):
                    raise ValueError("Unsupported Gmsh block or tag counts")
                counts[key]=count
        if set(counts)!={b"$Nodes",b"$Elements"}:raise ValueError("Missing Gmsh node/element counts")
    return counts[b"$Elements"]
def _bound_estimate(d,root,case):
    mesh=d.get("mesh") or {};run=d.get("run") or {};verification=d.get("verification") or {}
    if mesh.get("polyhedral"):raise ValueError("Resource preview does not yet support polyhedral conversion")
    if run.get("threads") is not None and not _uint(run["threads"],1,64):raise ValueError("Resource preview supports 1–64 configured CPU threads")
    if run.get("restart"):raise ValueError("Resource preview supports fresh cases only, not restart input")
    if not _uint(run.get("rank_count",1),1,64):raise ValueError("Resource preview supports 1–64 ranks")
    levels=verification.get("levels",[])
    if not isinstance(levels,list) or len(levels)>8 or any(not _uint(x,0,4) for x in levels):
        raise ValueError("Resource preview supports at most 8 refinement levels, each 0–4")
    times=verification.get("time_steps",[])
    if not isinstance(times,list) or len(times)>8:raise ValueError("At most 8 time-step levels supported by resource preview")
    meshfile=None
    if mesh.get("file"):
        meshfile=(case.parent/mesh["file"]).resolve()
        if (not meshfile.is_relative_to(root) or not meshfile.is_file() or meshfile.suffix.lower()!=".msh" or mesh.get("format")!="gmsh" or any(levels)):
            raise ValueError("Resource preview supports project-local ASCII Gmsh mesh files without refinement sweeps")
        bound=_gmsh_bound(meshfile)
    elif isinstance(mesh.get("generate"),dict):
        g=mesh["generate"];dim=g.get("dimension");cells=g.get("cells");refine=g.get("refine",0)
        permitted={"type","dimension","lower","upper","cells","grading","refine","perturb","seed","zones","segments","split"}
        if (set(g)-permitted or dim not in (2,3) or not isinstance(cells,list) or len(cells)!=3 or
            any(not _uint(x,1,512) for x in cells) or not _uint(refine,0,4) or g.get("type") not in ("hex","tet")
            or (dim==2 and cells[2]!=1)):
            raise ValueError("Resource preview supports bounded generated hex/tet meshes, 1–512 cells per axis")
        seg=g.get("segments",{})
        if not isinstance(seg,dict):raise ValueError("Unsupported segmented mesh")
        for axis,parts in seg.items():
            if axis not in "xyz"[:dim] or not isinstance(parts,list) or not parts or any(not isinstance(v,dict) or not _uint(v.get("cells"),1,512) for v in parts) or sum(v["cells"] for v in parts)!=cells["xyz".index(axis)]:
                raise ValueError("Segment counts do not match the base grid")
        bound=math.prod(cells)*2**(dim*(refine+max(levels,default=0)))*(6 if g["type"]=="tet" else 1)
    elif isinstance(mesh.get("annulus"),dict):
        g=mesh["annulus"];counts=[g.get(k) for k in ("n_theta","n_r","n_z")];refine=g.get("refine",0)
        if any(not _uint(x,1,512) for x in counts) or not _uint(refine,0,4) or any(g.get(k,0) for k in ("n_theta_stator","n_theta_outer","outer_rotor_layers")):
            raise ValueError("Resource preview supports simple annulus only, without complex rotor/stator subdivisions")
        bound=math.prod(counts)*8**(refine+max(levels,default=0))
    else:raise ValueError("Resource preview supports generated hex/tet, simple annulus and project-local ASCII Gmsh only")
    if not 1<=bound<=_ESTIMATE_CELLS:raise ValueError("Conservative mesh size exceeds 250,000-cell preview limit; coarsen/refine less")
    return meshfile,bound
def _validate_estimate(r):
    def fail():raise ValueError("Malformed native resource estimate")
    if not isinstance(r,dict):fail()
    for k in ("cells","faces","interior_faces","ranks","gpus"):
        if not _uint(r.get(k)):fail()
    if not 1<=r["cells"]<=_ESTIMATE_CELLS or r["faces"]<r["interior_faces"] or r["ranks"]<1:fail()
    levels=r.get("level_cells");steps=r.get("steps")
    if not isinstance(levels,list) or not isinstance(steps,list) or not 1<=len(levels)<=64 or len(levels)!=len(steps) or any(not _uint(x,1,_ESTIMATE_CELLS) for x in levels) or max(levels)!=r["cells"] or any(not _uint(s) for s in steps) or type(r.get("steps_approximate")) is not bool:fail()
    for k in ("host_memory","device_memory","output_bytes"):
        if not _nonnegative(r.get(k)):fail()
    for k in ("wall_time","cell_hours","gpu_hours"):
        if r.get(k) is not None and not _nonnegative(r[k]):fail()
    if not _text(r.get("wall_time_basis"),4000):fail()
    outputs=r.get("outputs")
    if not isinstance(outputs,list) or len(outputs)>2000 or any(not isinstance(o,dict) or not _text(o.get("name"),4000) or not _uint(o.get("count")) or not _nonnegative(o.get("bytes")) for o in outputs):fail()
    budget=r.get("iteration_budget")
    if budget is not None and (not isinstance(budget,dict) or not _uint(budget.get("iterations")) or not _text(budget.get("source"),256) or budget.get("diagnosis") not in ("record","stop") or (budget.get("diagnose_at") is not None and not _uint(budget["diagnose_at"]))):fail()
def estimate_case(exe,case,root,overrides):
    # Reuse the exact resolver and its guarded scope before preparing topology.
    root=Path(root).resolve();case=Path(case).resolve()
    resolved=resolve_case(exe,case,root,overrides);digest=resolved["case_sha256"];args=resolved["overrides"]
    meshfile=None;meshhash=None;bound=None;kind=None;threads=None
    if resolved["native"]["status"]=="finished":
        d=tomllib.loads(resolved["native"]["result"]["toml"])
        meshfile,bound=_bound_estimate(d,root,case)
        if meshfile:meshhash=_file_digest(meshfile)
        kind="transient" if d.get("time") else "steady"
        threads=(d.get("run") or {}).get("threads")
    # Native resolution errors short-circuit before mesh preparation; call exact
    # estimate to obtain its own diagnostic (not a relabelled resolver error).
    if _file_digest(case)!=digest:raise ValueError("Case changed during resource preview; refresh and retry")
    native=_native(exe,"case.estimate",{"case":str(case),**args},root,case.parent)
    if _file_digest(case)!=digest or (meshfile and _file_digest(meshfile)!=meshhash):raise ValueError("Case or mesh changed during resource preview; refresh and retry")
    if native["status"]=="finished":
        if bound is None:raise ValueError("Native estimate succeeded without a safe resolved mesh scope")
        _validate_estimate(native["result"])
        if native["result"]["cells"]>bound:raise ValueError("Native mesh exceeds conservative resource preview bound")
    return {"native":native,"case_sha256":digest,"mesh_sha256":meshhash,"case_name":case.name,
            "run_kind":kind,"configured_threads":threads,"overrides":args,"preview_cell_bound":bound,
            "basis":"native case.estimate read-only cost preview, not measured peak memory, disk use, runtime, convergence or solve readiness"}
