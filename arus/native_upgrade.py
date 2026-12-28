"""Native, bounded case format migration on a temporary copy only."""
from __future__ import annotations
import difflib, hashlib, json, os, subprocess, tempfile, tomllib
from pathlib import Path
from .native_inspector import _envelope, compare_toml

MAX_CASE=512*1024

def digest(raw):return hashlib.sha256(raw).hexdigest()

def _call(exe,scratch,path,write=False,check=False):
    env={k:v for k,v in os.environ.items() if k!="FOEHN_JOURNAL"}
    args=[str(exe),"call","case.upgrade","--json","--quiet","--read-root",str(scratch),"--write-root",str(scratch),"--input","-"]
    with tempfile.TemporaryFile(dir=scratch) as out,tempfile.TemporaryFile(dir=scratch) as err:
        try:r=subprocess.run(args,input=json.dumps({"files":[str(path)],"write":write,"check":check}).encode(),stdout=out,stderr=err,cwd=scratch,env=env,timeout=12)
        except subprocess.TimeoutExpired:raise ValueError("Native upgrade timed out; original preserved") from None
        if out.tell()>2*1024**2:raise ValueError("Native migration output exceeds 2 MiB")
        out.seek(0);raw=out.read()
    # Unlike the read-only inspector actions, case.upgrade returns a structured
    # per-file result even on an unsuccessful upgrade; preserve the native reason.
    if r.returncode:
        try:n=json.loads(raw)
        except ValueError:raise ValueError("Native case upgrade returned invalid JSON") from None
        if not isinstance(n,dict) or n.get("format")!="foehn.tool-result" or n.get("version")!=1 or n.get("tool")!="case.upgrade" or n.get("tool_version")!=1 or n.get("exit_code")!=r.returncode or n.get("status")!="error" or not isinstance(n.get("diagnostics"),list) or not isinstance(n.get("limitations"),list):
            raise ValueError("Unexpected native migration error envelope")
        if not isinstance(n.get("result"),dict):raise ValueError("Native case upgrade rejected: "+str(n["diagnostics"])[:1500])
    else:n=_envelope(raw,"case.upgrade",r.returncode)
    data=n["result"];rows=data.get("files")
    if data.get("format")!="foehncraft.case_upgrade" or data.get("format_version")!="2.0" or not isinstance(data.get("current"),str) or not isinstance(rows,list) or len(rows)!=1 or not isinstance(rows[0],dict):
        raise ValueError("Unexpected native migration result")
    row=rows[0]
    if Path(row.get("file","")).resolve()!=path:raise ValueError("Native migration returned unexpected file")
    if row.get("error"):raise ValueError("Native format migration rejected: "+str(row["error"])[:1500])
    if r.returncode:raise ValueError("Native case upgrade did not pass its check")
    if type(row.get("changed")) is not bool or type(row.get("written")) is not bool or not isinstance(row.get("notes"),list) or not all(isinstance(s,str) for s in row["notes"]):
        raise ValueError("Invalid native migration flags or notes")
    if row["written"]!=(write and row["changed"]):raise ValueError("Unexpected native migration write flag")
    return data["current"],row

def preview(exe,case,root):
    if not exe or not Path(exe).is_file():raise ValueError("Select original FoehnCraft executable first")
    root=Path(root).resolve();case=Path(case)
    if case.is_symlink() or case.resolve()!=case or not case.is_relative_to(root) or not case.is_file() or case.suffix.lower()!=".toml" or case.stat().st_size>MAX_CASE:
        raise ValueError("Migration requires current project TOML, regular file <=512 KiB")
    source=case.read_bytes()
    if not 0<len(source)<=MAX_CASE:raise ValueError("Invalid case size")
    old=source.decode("utf-8-sig");old_doc=tomllib.loads(old)
    with tempfile.TemporaryDirectory(prefix="arus-case-migrate-") as t:
        scratch=Path(t).resolve();p=scratch/"case.toml";p.write_bytes(source)
        current,row=_call(Path(exe).resolve(),scratch,p)
        if p.read_bytes()!=source:raise ValueError("Native preview unexpectedly wrote the temporary source")
        if row["changed"]:
            v,written=_call(Path(exe).resolve(),scratch,p,write=True)
            if v!=current or not written["changed"] or written["notes"]!=row["notes"]:raise ValueError("Native migration preview differs from temporary write")
        if p.is_symlink() or not p.is_file() or p.stat().st_size>MAX_CASE:raise ValueError("Invalid migrated temporary TOML")
        candidate=p.read_bytes();new=candidate.decode("utf-8-sig");new_doc=tomllib.loads(new)
        v,checked=_call(Path(exe).resolve(),scratch,p,check=True)
        if v!=current or checked["changed"] or checked["written"] or p.read_bytes()!=candidate:raise ValueError("Native migration is not idempotent")
        if row["changed"]!=(source!=candidate):raise ValueError("Native migration change flag differs from bytes")
    if case.read_bytes()!=source:raise ValueError("Original case changed during preview; refresh")
    rows=[r for r in compare_toml(old,new) if r["status"]!="unchanged"]
    diff="".join(difflib.unified_diff(old.splitlines(keepends=True),new.splitlines(keepends=True),fromfile="original",tofile="native-upgraded",n=2))
    return {"case_name":case.name,"source_format":old_doc.get("case_format"),"target_format":current,"changed":row["changed"],"notes":row["notes"],"case_sha256":digest(source),"candidate_sha256":digest(candidate),"comparison":rows,"diff":diff,"format_check_passed":True,"target_declared":new_doc.get("case_format"),"basis":"native case.upgrade preview and temporary copy; format check only, not mesh check or solve"},candidate
