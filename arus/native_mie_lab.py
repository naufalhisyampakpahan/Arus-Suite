"""Bounded water-droplet optical table from original native radiation.mie."""
from __future__ import annotations
import hashlib,json,math,os,subprocess,tempfile
from pathlib import Path
from .native_inspector import _envelope
def numeric(x):return type(x) in (int,float) and math.isfinite(x)
def options(d):
    keys={"radius_min_um","radius_max_um","points_per_decade","temperature_min_k","temperature_max_k","temperature_step_k"}
    if not isinstance(d,dict) or set(d)!=keys:raise ValueError("Only bounded built-in water Mie grid options accepted")
    a,b,n,t,u,step=(d[k] for k in ("radius_min_um","radius_max_um","points_per_decade","temperature_min_k","temperature_max_k","temperature_step_k"))
    if not all(numeric(x) for x in (a,b,t,u,step)) or not .01<=a<b<=100 or type(n) is not int or not 2<=n<=12 or not 200<=t<u<=2500 or not 50<=step<=500:raise ValueError("Radius 0.01–100 µm, 2–12 points/decade, radiation temperature 200–2500 K and step 50–500 K")
    # Native radius uses ceil; temperature uses nearest interval. The actual
    # last point can be above or below the requested unaligned upper limit.
    nr=math.ceil(math.log10(b/a)*n-1e-11)+1;nt=math.floor((u-t)/step+0.5)+1
    expected_r=[a*1e-6*10**(i/n) for i in range(nr)];expected_t=[t+i*step for i in range(nt)]
    if nr>64 or nt<2 or nt>50 or nr*nt>2048 or expected_r[-1]>1e-4*(1+1e-10) or expected_t[-1]>2500+1e-10:raise ValueError("Native grid would exceed 100 µm, 2500 K or 2048 table cells; align range, reduce points or increase step")
    return expected_r,expected_t

def run(exe,d,free):
    expected_r,expected_t=options(d)
    if free is None or free<128:raise ValueError("Requires at least 128 MiB available RAM")
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft first")
    env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    with tempfile.TemporaryDirectory(prefix="arus-mie-") as t:
        root=Path(t).resolve();out=root/"water-mie.json"
        payload={"output":str(out),"material":"water","radii":[d["radius_min_um"]*1e-6,d["radius_max_um"]*1e-6,d["points_per_decade"]],"temperatures":[d["temperature_min_k"],d["temperature_max_k"],d["temperature_step_k"]]}
        args=[str(Path(exe).resolve()),"call","radiation.mie","--json","--quiet","--input","-","--read-root",str(root),"--write-root",str(root)]
        with tempfile.TemporaryFile(dir=root) as stdout,tempfile.TemporaryFile(dir=root) as stderr:
            try:r=subprocess.run(args,input=json.dumps(payload,allow_nan=False).encode(),stdout=stdout,stderr=stderr,cwd=root,env=env,timeout=20)
            except subprocess.TimeoutExpired:raise ValueError("Native optical table timed out; active project unchanged") from None
            if stdout.tell()>512*1024:raise ValueError("Native Mie envelope too large")
            stdout.seek(0);n=_envelope(stdout.read(),"radiation.mie",r.returncode)
        if r.returncode!=0 or n["status"]!="finished":raise ValueError("Native optical table rejected: "+str(n.get("diagnostics"))[:1000])
        summary=n["result"]
        if summary.get("file")!=str(out) or out.is_symlink() or not out.is_file() or not 0<out.stat().st_size<=1024*1024:raise ValueError("Native optical table missing or invalid")
        raw=out.read_bytes()
    def bad(_):raise ValueError("Native optical table contains nonfinite JSON")
    table=json.loads(raw,parse_constant=bad)
    if not isinstance(table,dict) or set(table)!={"format","material","provenance","radius","temperature","wavelengths","visible_band","q_abs","q_sca","g","q_ext_visible"} or table["format"]!="foehncraft-mie-table-1" or table["material"]!="water" or summary.get("material")!="water" or not isinstance(table["provenance"],str) or not table["provenance"] or len(table["provenance"])>512 or table["provenance"]!=summary.get("provenance"):raise ValueError("Unexpected native water table provenance or schema")
    def equal_grid(actual,expected):
        return isinstance(actual,list) and len(actual)==len(expected) and all(numeric(x) and math.isclose(x,y,rel_tol=1e-10,abs_tol=1e-14) for x,y in zip(actual,expected))
    if not equal_grid(table["radius"],expected_r) or not equal_grid(table["temperature"],expected_t) or summary.get("radii")!=len(expected_r) or summary.get("temperatures")!=len(expected_t):raise ValueError("Native optical grid differs from independently predicted grid")
    if not equal_grid(table["wavelengths"],[2e-7,2e-4,300]) or not equal_grid(table["visible_band"],[5e-7,6e-7]):raise ValueError("Unexpected native wavelength or visible band")
    for key in ("q_abs","q_sca","g"):
        v=table[key]
        if not isinstance(v,list) or len(v)!=len(expected_r) or any(not isinstance(row,list) or len(row)!=len(expected_t) or any(not numeric(x) or (not -1<=x<=1 if key=="g" else x<0) for x in row) for row in v):raise ValueError("Invalid native optical matrix: "+key)
    v=table["q_ext_visible"]
    if not isinstance(v,list) or len(v)!=len(expected_r) or any(not numeric(x) or x<0 for x in v):raise ValueError("Invalid native visible extinction")
    samples=summary.get("samples")
    if not isinstance(samples,list) or not 1<=len(samples)<=5 or not numeric(summary.get("seconds")) or summary["seconds"]<0:raise ValueError("Malformed native optical summary")
    for sample in samples:
        if not isinstance(sample,dict) or set(sample)!={"radius","q_abs","q_sca","g","q_ext_visible"} or not all(numeric(x) for x in sample.values()):raise ValueError("Malformed native optical sample")
        # Native summary samples are evaluated at fixed nominal radii (0.1, 1,
        # 10 µm), which may be off-grid. Only compare samples coinciding with
        # an actual table row; no native interpolation is re-created here.
        idx=min(range(len(expected_r)),key=lambda i:abs(table["radius"][i]-sample["radius"]))
        if math.isclose(table["radius"][idx],sample["radius"],rel_tol=1e-10):
            if any(not math.isclose(table[k][idx][0],sample[k],rel_tol=1e-10,abs_tol=1e-14) for k in ("q_abs","q_sca","g")) or not math.isclose(v[idx],sample["q_ext_visible"],rel_tol=1e-10,abs_tol=1e-14):raise ValueError("Native on-grid summary and optical table disagree")
    return {"native_tool":"radiation.mie","status":"finished","options":d,"native_table":table,"native_table_json":raw.decode("utf-8"),"native_table_sha256":hashlib.sha256(raw).hexdigest(),"seconds":summary["seconds"],"basis":"Built-in liquid-water optical constants at 25 C; temperature grid is Planck radiation weighting and not liquid temperature. Homogeneous spheres, no application to active flow."}
