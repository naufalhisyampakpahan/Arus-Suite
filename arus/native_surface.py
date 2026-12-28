"""Read-only bounded original FoehnCraft STL surface audit. No repair."""
from __future__ import annotations
import json,math,os,re,struct,subprocess,tempfile
from pathlib import Path
from .native_inspector import _envelope,_file_digest
from .native_derived import _regular

MAX_BYTES=8*1024**2
MAX_TRIANGLES=15000
SCALES={"mm":.001,"cm":.01,"m":1.}
def count_stl(p,root):
    _regular(p,root,MAX_BYTES);raw=p.read_bytes()
    if len(raw)>=84:
        n=struct.unpack_from("<I",raw,80)[0]
        if 84+50*n==len(raw):
            if not 1<=n<=MAX_TRIANGLES:raise ValueError("STL audit supports 1–15,000 triangles")
            return n,"binary"
    try:s=raw.decode("ascii")
    except UnicodeError:raise ValueError("Invalid STL: neither bounded binary nor ASCII") from None
    # Bound every facet declaration, not just successfully parsed facets.
    n=len(re.findall(r"(?im)^\s*facet\b",s))
    if not s.lstrip().lower().startswith("solid") or not 1<=n<=MAX_TRIANGLES:raise ValueError("STL audit supports ASCII or binary STL with 1–15,000 triangles")
    return n,"ascii"
def audit(exe,p,root,units,variant,free):
    if units not in SCALES or variant not in ("original","fluid","wall"):raise ValueError("Invalid STL source or units")
    if free is None or free<256:raise ValueError("Native surface audit requires 256 MiB measured available RAM")
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft first")
    _regular(p,root,MAX_BYTES);source_hash=_file_digest(p);n,encoding=count_stl(p,root)
    payload={"input":str(p),"scale":SCALES[units]}
    env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-surface-") as t:
        scratch=Path(t).resolve()
        args=[str(Path(exe).resolve()),"call","mesh.surface","--json","--quiet","--input","-","--read-root",str(root),"--write-root",str(scratch)]
        with tempfile.TemporaryFile(dir=scratch) as stdout,tempfile.TemporaryFile(dir=scratch) as stderr:
            try:proc=subprocess.run(args,input=json.dumps(payload).encode(),stdout=stdout,stderr=stderr,cwd=p.parent,env=env,timeout=18,check=False)
            except subprocess.TimeoutExpired:raise ValueError("Native surface audit timed out; original STL remains unchanged") from None
            if stdout.tell()>2*1024**2:raise ValueError("Native surface response exceeds 2 MiB")
            stdout.seek(0);native=_envelope(stdout.read(),"mesh.surface",proc.returncode)
    if proc.returncode:raise ValueError("Native surface audit rejected source: "+str(native["diagnostics"])[:1200])
    result=native["result"];r=result.get("report")
    nonneg=("triangles","vertices","components","boundary_edges","non_manifold_edges","flipped_edges","n_degenerate","n_duplicates","n_intersecting","near_duplicate_vertices")
    if not isinstance(r,dict) or type(result.get("clean")) is not bool or type(r.get("closed")) is not bool or any(type(r.get(k)) is not int or r[k]<0 for k in nonneg) or r["triangles"]!=n:raise ValueError("Native triangle count or topology report does not match audited STL")
    def finite(x):return type(x) in (float,int) and math.isfinite(x)
    if any(not isinstance(r.get(k),list) or len(r[k])!=3 or not all(finite(x) for x in r[k]) for k in ("lower","upper")) or any(a>b for a,b in zip(r["lower"],r["upper"])) or any(not finite(r.get(k)) for k in ("diagonal","area","volume")) or r["area"]<0 or r["diagonal"]<0:raise ValueError("Native STL metric report is nonfinite or malformed")
    if not isinstance(r.get("findings"),list) or len(r["findings"])>64 or any(not isinstance(v,dict) or not re.fullmatch(r"IMM\d{3}",v.get("code","")) or not isinstance(v.get("message"),str) or len(v["message"])>3000 for v in r["findings"]):raise ValueError("Invalid native surface findings")
    for k,size in (("degenerate",1),("duplicates",2),("intersecting",2)):
        rows=r.get(k)
        if not isinstance(rows,list) or len(rows)>MAX_TRIANGLES:raise ValueError("Invalid native defect references")
        for row in rows:
            refs=[row] if size==1 else row
            if not isinstance(refs,list) or len(refs)!=size or any(type(x) is not int or x<0 or x>n for x in refs):raise ValueError("Invalid native defect reference")
    if _file_digest(p)!=source_hash:raise ValueError("STL source changed during audit; retry")
    return {"native_tool":"mesh.surface","source_variant":variant,"source_filename":p.name,"source_units":units,"scale_to_m":SCALES[units],"encoding":encoding,"source_sha256":source_hash,"native":native,"basis":"original FoehnCraft exact triangle topology report; no repair, no STEP or CFD acceptance"}
