"""Bounded polygon vertex insertion/removal with explicit constraint remapping."""
from __future__ import annotations
import copy,math,hashlib,json
from .cad_worker import dimensions
from .polygon_holes import normalize_loop,area
from .corner_geometry import corner_profile

def profile(d):
    if d.get("mode")!="polygon" or d.get("closed") is not True or d.get("inner_draft"):raise ValueError("Select a closed ordinary polygon without pending inner loop")
    points=normalize_loop(d["points"]);common={"height":d["height"],"plane":d.get("plane","XY"),"offset":d.get("offset",0),"holes":d.get("holes",[]),"polygon_holes":d.get("polygon_holes",[])}
    if d.get("corner_features"):
        p=dimensions({"shape":"polygon_corner_extrude","points":points,"corner_features":d["corner_features"],**common})
        net=corner_profile(points,d["corner_features"])["area_mm2"]
    else:
        p=dimensions({"shape":"extrude","points":points,**common})
        net=area(points)-sum(math.pi*h["radius"]**2 for h in p.get("holes",[]))-sum(area(q) for q in p.get("polygon_holes",[]))
    return p,net

def preview(draft,operation,index,fraction):
    source,source_area=profile(draft);n=len(draft["points"]);d=copy.deepcopy(draft);pts=d["points"];cs=d.get("constraints",[]);fs=d.get("corner_features",[])
    if operation not in ("split","remove") or type(index) is not int or not 0<=index<n:raise ValueError("Select an existing polygon edge or vertex")
    if operation=="split":
        if n>=20:raise ValueError("Polygon supports at most 20 vertices")
        if type(fraction) not in (int,float) or not math.isfinite(fraction) or not .05<=fraction<=.95:raise ValueError("Split position must be 5–95% along the selected edge")
        j=(index+1)%n
        if any(f["vertex"] in (index,j) for f in fs):raise ValueError("Remove the corner features at the selected edge endpoints before splitting")
        a,b=pts[index],pts[j];insert=index+1;q=[x+fraction*(y-x) for x,y in zip(a,b)]
        if min(math.dist(a,q),math.dist(q,b))<.001:raise ValueError("Split creates an edge shorter than 0.001 mm")
        pts.insert(insert,q)
        def remap(i):return i+1 if i>=insert else i
        out=[]
        for c in cs:
            if c["kind"]=="fixed":out.append({**c,"vertex":remap(c["vertex"])})
            elif c["edge"]!=index:out.append({**c,"edge":remap(c["edge"])})
            elif c["kind"]=="length":
                x=c["delta"]*fraction;y=c["delta"]-x
                if min(abs(x),abs(y))<.001:raise ValueError("Split makes a driving length too small")
                out.extend([{**c,"edge":index,"delta":x},{**c,"edge":index+1,"delta":y}])
            else:out.extend([{**c,"edge":index},{**c,"edge":index+1}])
        d["constraints"]=out;d["corner_features"]=[{**f,"vertex":remap(f["vertex"])} for f in fs];selection=insert
    else:
        if fraction is not None:raise ValueError("Remove does not take an edge fraction")
        if n<=3:raise ValueError("A polygon must retain at least three vertices")
        prev=(index-1)%n;nxt=(index+1)%n
        if any(f["vertex"] in (prev,index,nxt) for f in fs):raise ValueError("Remove adjacent corner features before removing this vertex")
        if any(c["kind"]=="fixed" and c["vertex"]==index for c in cs):raise ValueError("Remove the fixed vertex constraint first")
        old_edges={prev,index};axis=[next((c for c in cs if c.get("edge")==i and c["kind"] in ("horizontal","vertical")),None) for i in (prev,index)]
        lengths=[next((c for c in cs if c.get("edge")==i and c["kind"]=="length"),None) for i in (prev,index)]
        if bool(axis[0])!=bool(axis[1]) or bool(lengths[0])!=bool(lengths[1]) or axis[0] and axis[0]["kind"]!=axis[1]["kind"]:raise ValueError("Adjacent driving constraints cannot be merged without changing their meaning; remove them explicitly first")
        if axis[0] and lengths[0] and lengths[0]["delta"]*lengths[1]["delta"]<=0:raise ValueError("Adjacent driving lengths reverse direction; remove them explicitly first")
        pts.pop(index)
        def remap(i):return i-1 if i>index else i
        out=[]
        for c in cs:
            if c["kind"]=="fixed":out.append({**c,"vertex":remap(c["vertex"])})
            elif c["edge"] not in old_edges:out.append({**c,"edge":remap(c["edge"])})
        if axis[0]:out.append({"kind":axis[0]["kind"],"edge":remap(prev)})
        if lengths[0]:out.append({"kind":"length","edge":remap(prev),"delta":lengths[0]["delta"]+lengths[1]["delta"]})
        d["constraints"]=out;d["corner_features"]=[{**f,"vertex":remap(f["vertex"])} for f in fs];selection=remap(nxt) if index==0 else remap(prev)
    if len(d["constraints"])>60:raise ValueError("Split exceeds constraint count limit")
    candidate,net=profile(d)
    if operation=="split" and not math.isclose(source_area,net,rel_tol=1e-8,abs_tol=1e-5):raise ValueError("Edge split unexpectedly changes net profile area")
    return {"operation":operation,"index":index,"fraction":fraction,"candidate_draft":d,"candidate_profile":candidate,"selected_vertex":selection,"net_area_mm2":net,"source_area_mm2":source_area,"area_change_mm2":net-source_area,"constraints_before":len(cs),"constraints_after":len(d["constraints"]),"draft_sha256":hashlib.sha256(json.dumps(draft,sort_keys=True,separators=(",",":")).encode()).hexdigest()}
