"""Bounded native generated-hex graded segment editor and exact coordinate preview."""
from __future__ import annotations
import copy,math
import numpy as np
from vtk.util.numpy_support import vtk_to_numpy
def finite(x):return type(x) in (int,float) and math.isfinite(x)
def scope(case):
    g=case.value("mesh","generate",default=None)
    if not isinstance(g,dict) or g.get("type","hex")!="hex" or case.value("mesh","file",default=None) or set(g)-{"type","dimension","lower","upper","cells","grading","segments","refine","perturb","seed"} or g.get("perturb",0)!=0:
        raise ValueError("Segment editor supports only regular unperturbed generated hex grids; advanced zones, splits and other geometries remain intact")
    dim=g.get("dimension",3);n=g.get("cells",[8,8,8]);lo=g.get("lower",[0,0,0]);hi=g.get("upper",[1,1,1]);level=g.get("refine",0)
    if type(dim) is not int or dim not in (2,3) or not isinstance(n,list) or len(n)!=3 or any(type(v) is not int or not 1<=v<=512 for v in n) or not isinstance(lo,list) or not isinstance(hi,list) or len(lo)!=3 or len(hi)!=3 or any(not finite(a) or not finite(b) or abs(a)>1e6 or abs(b)>1e6 or b<=a for a,b in zip(lo,hi)) or type(level) is not int or not 0<=level<=4:raise ValueError("Invalid regular generated grid bounds/counts/refinement")
    return g,dim,n[:],list(map(float,lo)),list(map(float,hi)),level
def segment_axis(rows,lower,upper):
    if not isinstance(rows,list) or not 1<=len(rows)<=8:raise ValueError("Choose one to eight graded segments")
    left=lower;norm=[];coordinates=[lower]
    for i,row in enumerate(rows):
        if not isinstance(row,dict) or set(row)!={"to","cells","ratio"}:raise ValueError("Each segment requires upper coordinate, base cells and ratio")
        end,n,r=row["to"],row["cells"],row["ratio"]
        if not finite(end) or end<=left or end>upper+1e-10 or type(n) is not int or not 1<=n<=512 or not finite(r) or not .05<=r<=20 or n==1 and abs(r-1)>1e-10:raise ValueError("Segment endpoints strictly increase; cells 1–512; ratio .05–20 (single cell ratio 1)")
        if i==len(rows)-1:
            if not math.isclose(end,upper,rel_tol=1e-10,abs_tol=1e-12):raise ValueError("Last segment endpoint must equal the domain upper coordinate")
            end=upper
        if end-left<=max(1e-12,abs(upper-lower)*1e-10):raise ValueError("Segment length is too small")
        weights=[math.exp(math.log(r)*j/(n-1)) for j in range(n)] if n>1 else [1.]
        widths=[(end-left)*v/sum(weights) for v in weights];pos=left
        for j,w in enumerate(widths):pos+=w;coordinates.append(end if j==n-1 else pos)
        norm.append({"to":float(end),"cells":n,"ratio":float(r)});left=end
    if sum(x["cells"] for x in norm)>512:raise ValueError("Total base cells on one axis must not exceed 512")
    return norm,coordinates
def refined(c,level,rows):
    # Native FoehnCraft retains all base interval boundaries, but subdivides
    # each graded base interval geometrically. Root the segment growth per
    # refinement level, not a uniform half of each graded interval.
    k=2**level;out=[c[0]];offset=0
    groups=rows or [{"cells":len(c)-1,"ratio":1.}]
    for row in groups:
        n,r=row["cells"],row["ratio"]
        log_q=math.log(r)/(n-1) if n>1 else 0.
        w=[math.exp(log_q*j/k) for j in range(k)];norm=sum(w)
        for a,b in zip(c[offset:offset+n],c[offset+1:offset+n+1]):
            x=a
            for j,v in enumerate(w):x+=(b-a)*v/norm;out.append(b if j==k-1 else x)
        offset+=n
    return out
def metrics(c):
    d=np.diff(np.asarray(c,dtype=float))
    if not len(d) or not np.isfinite(d).all() or min(d)<=0:raise ValueError("Cell coordinate intervals are not finite and positive")
    adjacent=np.maximum(d[1:]/d[:-1],d[:-1]/d[1:]) if len(d)>1 else np.array([1.])
    return {"intervals":int(len(d)),"first_m":float(d[0]),"last_m":float(d[-1]),"min_m":float(d.min()),"max_m":float(d.max()),"max_adjacent_ratio":float(adjacent.max())}
def preview(case,d):
    if not isinstance(d,dict) or set(d)!={"axis","segments","budget"}:raise ValueError("Choose axis, segment rows and cell budget only")
    g,dim,n,lo,hi,lev=scope(case);axis=d["axis"];budget=d["budget"]
    if not isinstance(axis,str) or axis not in "xyz"[:dim] or len(axis)!=1 or type(budget) is not int or not 64<=budget<=250000:raise ValueError("Choose supported axis and budget64–250000")
    i="xyz".index(axis);current=copy.deepcopy(g.get("segments",{}))
    if not isinstance(current,dict) or set(current)-set("xyz"[:dim]):raise ValueError("Unsupported existing segments")
    if d["segments"]==[]:
        rows=[];current.pop(axis,None);c=np.linspace(lo[i],hi[i],n[i]+1).tolist()
    else:
        rows,c=segment_axis(d["segments"],lo[i],hi[i]);current[axis]=rows;n[i]=sum(v["cells"] for v in rows)
    for key,other in current.items():
        j="xyz".index(key);rr,_=segment_axis(other,lo[j],hi[j])
        if sum(v["cells"] for v in rr)!=n[j]:raise ValueError("Existing segment counts disagree with the case; preserve them and fix via native TOML")
    count=math.prod(n[:dim])*2**(dim*lev)
    if count>budget:raise ValueError(f"Estimated {count:,} cells exceeds budget {budget:,}")
    coordinates=refined(c,lev,rows)
    return {"axis":axis,"segments":rows,"all_segments":current,"cells":n,"refine":lev,"budget":budget,"total_cells":count,"base_coordinates_m":c,"coordinates_m":coordinates,"metrics":metrics(coordinates),"basis":"analytic geometric intervals, native mesh verification available after generation"}
def apply(case,d):
    r=preview(case,d);axis=r["axis"]
    case.set(("mesh","generate","cells"),r["cells"])
    if r["all_segments"]:case.set(("mesh","generate","segments"),r["all_segments"])
    elif "segments" in case.doc["mesh"]["generate"]:del case.doc["mesh"]["generate"]["segments"]
    # Reset explicitly sets uniform; active segments take precedence over ratio.
    if not r["segments"]:
        grade=case.value("mesh","generate","grading",default={});grade[axis]={"ratio":1.,"symmetric":False};case.set(("mesh","generate","grading"),grade)
    return r
def inspect(case,grid,axis):
    g,dim,n,lo,hi,lev=scope(case)
    if not isinstance(axis,str) or axis not in g.get("segments",{}):raise ValueError("Selected axis has no configured segments")
    r=preview(case,{"axis":axis,"segments":g["segments"][axis],"budget":250000})
    from .viewer import meta
    m=meta(grid)
    if m["partitions"]!=1 or m["ghost_cells_removed"] or m["cells"]!=r["total_cells"]:raise ValueError("Native grid cell count/partition does not match configured regular hex mesh")
    arr=vtk_to_numpy(grid.GetPoints().GetData())
    actual=np.unique(arr[:,"xyz".index(axis)]).astype(float)
    expected=np.asarray(r["coordinates_m"])
    if actual.shape!=expected.shape or not np.allclose(actual,expected,rtol=1e-9,atol=1e-12):raise ValueError("Native coordinates do not match exact configured segments")
    return {**r,"actual_coordinates_m":actual.tolist(),"actual_metrics":metrics(actual),"native_cells":m["cells"],"max_abs_coordinate_error_m":float(np.max(np.abs(actual-expected))),"basis":"actual native VTKHDF points verified against independent graded segment coordinates"}
