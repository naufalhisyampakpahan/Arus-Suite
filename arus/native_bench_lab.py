"""Bounded original FoehnCraft bench.suite timing lab, official pinned fixtures, no reference mutation."""
from __future__ import annotations
import hashlib,json,math,os,shutil,subprocess,tempfile
from pathlib import Path
from .native_inspector import _envelope
PRESETS={"light":[1000,8000],"standard":[8000,27000]}
ACTUAL={"channel":{1000:1024,8000:8192,27000:27648},"cavity":{1000:1000,8000:8000,27000:27000}}
IDS={"channel":"steady-sst-channel","cavity":"transient-cavity"}
FILES={"channel":("suite_channel_sst.toml","aabbdd7caf03b60ea481e783450c3ffb571076aa8aaaeefa194ac4e63a737838"),"cavity":("suite_cavity_transient.toml","59ca761fc8a6442267558cb9d32cc0fd91551087c976620880e4cbe3ccd2768b")}
STATUSES={"ok","invalid","no_reference","out_of_memory","failed"}
FIXTURE_ROOT=Path(__file__).resolve().parent/"native_bench_fixtures"
def finite(x):return type(x) in (int,float) and math.isfinite(x)
def run(exe,d,free):
    if not isinstance(d,dict) or set(d)!={"preset","cases","threads","iterations","budget_mib"}:raise ValueError("Choose only bounded native benchmark options")
    preset,cases,threads,it,budget=(d[k] for k in ("preset","cases","threads","iterations","budget_mib"))
    if not isinstance(preset,str) or preset not in PRESETS or not isinstance(cases,list) or not 1<=len(cases)<=2 or any(not isinstance(c,str) or c not in IDS for c in cases) or len(set(cases))!=len(cases) or type(threads) is not int or not 1<=threads<=4 or type(it) is not int or it not in (5,10,20) or type(budget) is not int or budget not in (32,64,128,256,512):raise ValueError("Invalid CPU benchmark options")
    if free is None or free<budget+256:raise ValueError("Requires measured available RAM at least budget plus 256 MiB headroom")
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft executable")
    sizes=PRESETS[preset];env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"};sources={}
    with tempfile.TemporaryDirectory(prefix="arus-native-bench-") as t:
        root=Path(t).resolve();out=root/"out";case_dir=root/"examples/cases/bench";case_dir.mkdir(parents=True)
        for key in cases:
            name,h=FILES[key];source=FIXTURE_ROOT/"examples/cases/bench"/name
            if source.is_symlink() or not source.is_file() or source.stat().st_size>65536:raise ValueError("Pinned official benchmark case missing")
            b=source.read_bytes()
            if hashlib.sha256(b).hexdigest()!=h:raise ValueError("Pinned official benchmark case integrity differs")
            (case_dir/name).write_bytes(b);sources[key]={"sha256":h,"source":"https://github.com/chiefenne/Foehncraft/blob/v2.3.0/examples/cases/bench/"+name}
        payload={"cases":cases,"sizes":sizes,"iterations":it,"threads":threads,"backend":"cpu","memory_gib":budget/1024,"out":str(out)}
        args=[str(Path(exe).resolve()),"call","bench.suite","--json","--quiet","--input","-","--read-root",str(root),"--write-root",str(root)]
        with tempfile.TemporaryFile(dir=root) as stdout,tempfile.TemporaryFile(dir=root) as stderr:
            try:r=subprocess.run(args,input=json.dumps(payload).encode(),stdout=stdout,stderr=stderr,cwd=root,env=env,timeout=35)
            except subprocess.TimeoutExpired:raise ValueError("Native benchmark timed out; current project untouched") from None
            if stdout.tell()>2*1024**2:raise ValueError("Native benchmark envelope exceeds2 MiB")
            stdout.seek(0);n=_envelope(stdout.read(),"bench.suite",r.returncode)
        if r.returncode:raise ValueError("Native benchmark rejected: "+str(n["diagnostics"])[:1200])
        result=n["result"];rows=result.get("runs")
        if result.get("references_written") is not None or not isinstance(rows,list) or not 1<=len(rows)<=len(cases)*len(sizes):raise ValueError("Unexpected native benchmark result matrix")
        records=[];seen=set();mapping={v:k for k,v in IDS.items()}
        for row in rows:
            if not isinstance(row,dict) or row.get("case") not in mapping or row.get("status") not in STATUSES:raise ValueError("Invalid native benchmark row")
            key=mapping[row["case"]];actual=row.get("cells");pair=(key,actual)
            requested=next((x for x in sizes if ACTUAL[key][x]==actual),None)
            if key not in cases or requested is None or pair in seen:raise ValueError("Unexpected benchmark case or cell count")
            seen.add(pair);p=out/f"bench-{key}-{actual}.json"
            if row.get("file")!=str(p) or p.is_symlink() or p.resolve()!=p or not p.is_file() or p.stat().st_size>256*1024:raise ValueError("Native benchmark report missing or invalid")
            j=json.loads(p.read_text(encoding="utf-8"),parse_constant=lambda _: (_ for _ in ()).throw(ValueError("Nonfinite native benchmark JSON")));c=j.get("case");m=j.get("metrics");hardware=j.get("hardware")
            if j.get("format")!="foehncraft.bench-result" or j.get("format_version")!=1 or j.get("code",{}).get("version")!="2.3.0" or not isinstance(c,dict) or not isinstance(m,dict) or not isinstance(hardware,dict) or c.get("id")!=row["case"] or c.get("cells")!=actual or c.get("backend")!="cpu" or c.get("threads")!=threads or c.get("ranks")!=1 or c.get("iterations")!=it or m.get("status")!=row["status"] or m.get("mcell_iterations_per_s")!=row.get("mcell_iterations_per_s"):raise ValueError("Native detailed benchmark report disagrees with envelope")
            for f in ("seconds_per_iteration","mcell_iterations_per_s","peak_memory_gib","memory_estimate_gib"):
                if m.get(f) is not None and (not finite(m[f]) or m[f]<0):raise ValueError("Invalid native benchmark metric")
            if m.get("check_value") is not None and not finite(m["check_value"]):raise ValueError("Invalid native benchmark check value")
            if m["status"] in ("ok","no_reference") and (not m.get("seconds_per_iteration") or not m.get("mcell_iterations_per_s") or not math.isclose(m["mcell_iterations_per_s"],actual/1e6/m["seconds_per_iteration"],rel_tol=1e-8)):raise ValueError("Native benchmark rate fails independent unit check")
            records.append({"requested_cells":requested,"case_key":key,"native":j,"status":row["status"]})
        missing=[{"case":c,"requested_cells":s,"actual_cells":ACTUAL[c][s]} for c in cases for s in sizes if (c,ACTUAL[c][s]) not in seen]
        for c in cases:
            native_rows=[v for v in records if v["case_key"]==c]
            if not native_rows or any(v["case"]==c for v in missing) and native_rows[-1]["status"]!="out_of_memory":raise ValueError("Unexpected missing native benchmark run")
    return {"native_tool":"bench.suite","options":{**d,"sizes":sizes,"backend":"cpu"},"reports":records,"unattempted":missing,"fixture_sources":sources,"available_ram_mib":free,"basis":"official v2.3.0 fixed-iteration timing fixtures; no_reference is unranked timing only; not physical convergence or a hardware prediction"}
