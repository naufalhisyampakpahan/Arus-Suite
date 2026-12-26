"""Bounded native result.page for an already selected, finished flow run."""
from __future__ import annotations
import hashlib,json,math,re,stat
from pathlib import Path
from .native_inspector import _native,_uint,_file_digest

_MAX_TOTAL=32*1024**2
_MAX_FILE=16*1024**2
_NAME=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_TYPE=re.compile(r"[A-Za-z][A-Za-z0-9_.-]{0,63}")

def _safe_file(p):
    s=p.lstat()
    if not stat.S_ISREG(s.st_mode) or p.is_symlink() or s.st_size>_MAX_FILE:
        raise ValueError("Result source must be a regular local file no larger than 16 MiB")
    return s.st_size

def fingerprint(run):
    """Native discovers top-level CSVs and run.jsonl; hash every candidate."""
    entries=[]
    if run.is_symlink() or not run.is_dir():raise ValueError("Unsafe selected run folder")
    for p in sorted(run.iterdir()):
        if p.suffix.lower()==".csv" or p.name in ("run.jsonl","arus-run.json"):
            if not _NAME.fullmatch(p.name):raise ValueError("Unsupported result source name")
            entries.append((p,_safe_file(p)))
    if len(entries)>129 or sum(s for _,s in entries)>_MAX_TOTAL:
        raise ValueError("Result sources exceed 128 series / 32 MiB browsing limit")
    hashes={p.name:_file_digest(p) for p,_ in entries}
    return hashes,hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()

def _record_types(run,files):
    if "run.jsonl" not in files:return []
    kinds=set()
    with (run/"run.jsonl").open("rb") as f:
        for line in f:
            if not line.strip():continue
            if len(line)>256*1024:raise ValueError("Record line exceeds 256 KiB browsing limit")
            try:r=json.loads(line)
            except (ValueError,RecursionError):raise ValueError("Invalid native JSONL record") from None
            kind=r.get("type") if isinstance(r,dict) else None
            if not isinstance(kind,str) or not _TYPE.fullmatch(kind):raise ValueError("Unsupported native record type")
            kinds.add(kind)
            if len(kinds)>128:raise ValueError("Too many native record types")
    return sorted(kinds)

def _safe_values(v,depth=0):
    # Browser JSON uses IEEE-754 numbers. Fail closed for a native integer that
    # cannot be represented exactly there rather than silently round a counter.
    if depth>64:raise ValueError("Native JSON nesting exceeds browsing limit")
    if type(v) is int and abs(v)>2**53-1:
        raise ValueError("Native integer exceeds exact browser range; inspect original local file")
    if type(v) is float and not math.isfinite(v):
        raise ValueError("Native nonfinite number cannot be represented in JSON")
    if isinstance(v,list):
        for x in v:_safe_values(x,depth+1)
    elif isinstance(v,dict):
        for x in v.values():_safe_values(x,depth+1)

def _base(n,run):
    if n["status"]!="finished":
        return None
    r=n["result"]
    if r.get("format")!="foehn.result-page" or r.get("dir")!=str(run):
        raise ValueError("Native result page references an unexpected run")
    if not isinstance(r.get("rows"),list) or not _uint(r.get("first")) or not _uint(r.get("total")):
        raise ValueError("Malformed native page")
    return r

def _catalog(n,run,files):
    r=_base(n,run)
    if r is None:return []
    data=r.get("available")
    if not isinstance(data,list) or len(data)>128 or r["total"]!=len(data) or r["first"]!=0 or r["rows"] or r.get("next_cursor") is not None:
        raise ValueError("Malformed native result catalogue")
    seen=set()
    for a in data:
        if not isinstance(a,dict):raise ValueError("Malformed native series")
        name=a.get("name");file=a.get("file");cols=a.get("columns")
        if not isinstance(name,str) or not _NAME.fullmatch(name) or name in seen or file not in files or file!=("run.jsonl" if name=="record" else name+".csv"):
            raise ValueError("Native series is outside selected run")
        if not _uint(a.get("rows")) or not isinstance(cols,list) or len(cols)>256 or any(not isinstance(c,str) or len(c)>256 for c in cols) or len(set(cols))!=len(cols):
            raise ValueError("Malformed native columns")
        seen.add(name)
    return data

def browse(exe,run,query):
    if not isinstance(query,dict) or set(query)-{"series","cursor","limit","types","source_sha256"}:
        raise ValueError("Only series, cursor, limit, types and source_sha256 are accepted")
    if run.resolve()!=run or run.is_symlink():raise ValueError("Unsafe selected run folder")
    files,digest=fingerprint(run)
    if "arus-run.json" not in files:raise ValueError("Selected run manifest missing")
    expected=query.get("source_sha256")
    if expected is not None and expected!=digest:raise ValueError("Result sources changed; reopen the native series explorer")
    native=_native(exe,"result.page",{"dir":str(run)},run,run)
    catalogue=_catalog(native,run,files)
    types=_record_types(run,files) if any(a["name"]=="record" for a in catalogue) else []
    series=query.get("series")
    if series is not None:
        if expected is None:raise ValueError("Read the native result catalogue before paging")
        if not isinstance(series,str) or series not in {a["name"] for a in catalogue}:raise ValueError("Choose a series from the native catalogue")
        a=next(a for a in catalogue if a["name"]==series)
        limit=query.get("limit",25);cursor=query.get("cursor");filters=query.get("types",[])
        if not _uint(limit,1,200):raise ValueError("Page limit must be 1–200")
        if not isinstance(filters,list) or any(not isinstance(v,str) or v not in types for v in filters) or len(filters)!=len(set(filters)) or (filters and series!="record"):raise ValueError("Choose observed record types only for record")
        first=0
        payload={"dir":str(run),"series":series,"limit":limit}
        if cursor is not None:
            if not isinstance(cursor,str) or not re.fullmatch(re.escape(series)+r":(?:0|[1-9][0-9]{0,11})",cursor):
                raise ValueError("Invalid native cursor for selected series")
            first=int(cursor.rsplit(":",1)[1])
            if first>=a["rows"]:raise ValueError("Cursor is outside selected series")
            payload["cursor"]=cursor
        if filters:payload["types"]=filters
        native=_native(exe,"result.page",payload,run,run)
        r=_base(native,run)
        if r is not None:
            rows=r["rows"];total=r["total"];_safe_values(rows)
            if r.get("series")!=series or r["first"]!=first or total>a["rows"] or (not filters and total!=a["rows"]) or first>total or (first==total and first!=0) or len(rows)!=min(limit,total-first):
                raise ValueError("Native page bounds do not match requested series")
            if r.get("next_cursor")!=(f"{series}:{first+len(rows)}" if first+len(rows)<total else None):
                raise ValueError("Unexpected native pagination continuation")
            if series=="record":
                if any(not isinstance(row,dict) or row.get("type") not in (filters or types) for row in rows):raise ValueError("Malformed native record row")
            elif r.get("columns")!=a["columns"] or any(not isinstance(row,list) or len(row)!=len(a["columns"]) or any(type(v) not in (str,int,float,type(None),bool) for v in row) for row in rows):
                raise ValueError("Malformed native CSV row")
    elif set(query)-{"source_sha256"}:
        raise ValueError("Choose a series before setting page options")
    if fingerprint(run)[1]!=digest:raise ValueError("Result sources changed during inspection; reopen explorer")
    return {"native":native,"available":catalogue,"record_types":types,"source_sha256":digest,
            "basis":"Original native result.page values; names and units are unchanged; no new solve or physical validation"}
