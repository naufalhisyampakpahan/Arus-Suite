"""Build bounded WebGL geometry from genuine FoehnCraft datasets using VTK."""
from pathlib import Path
import numpy as np
from vtkmodules.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
from vtkmodules.vtkCommonCore import vtkPoints,vtkIdList
from vtkmodules.vtkCommonDataModel import vtkUnstructuredGrid,vtkCellArray,vtkPlane,vtkPolyData
from vtkmodules.vtkIOXML import vtkXMLUnstructuredGridReader
from vtkmodules.vtkFiltersCore import vtkCutter,vtkTriangleFilter,vtkCellDataToPointData
from vtkmodules.vtkFiltersGeometry import vtkDataSetSurfaceFilter
from vtkmodules.vtkFiltersCore import vtkExtractCells
from vtkmodules.vtkFiltersFlowPaths import vtkStreamTracer
MAX_CELLS=250_000
MAX_RAW_CELLS=400_000
MAX_RAW_BYTES=160*1024**2
MAX_POINTS=2_000_000
MAX_CONNECTIVITY=4_000_000

def _counts(d,name):
    v=d[name]
    if v.ndim!=1 or not 1<=len(v)<=256 or v.dtype.kind not in 'iu':raise ValueError("Invalid VTKHDF partition counts")
    a=v[:].astype(np.int64)
    if (a<0).any():raise ValueError("Negative VTKHDF partition count")
    return a

def owned_mask(d):
    total=len(d['Types'])
    if total>MAX_RAW_CELLS:raise ValueError("Raw mesh including ghosts exceeds lightweight viewer limit")
    if 'CellData/vtkGhostType' not in d:return np.ones(total,dtype=bool)
    a=d['CellData/vtkGhostType'][:]
    if a.shape!=(total,) or a.dtype.kind not in 'iu' or np.any((a!=0)&(a!=1)):raise ValueError("Unsupported VTKHDF ghost-cell flags")
    return a==0

def checked_internal(d):
    """Validate block-local topology and resource bounds, then use the upstream reader."""
    from ._foehn_vtkhdf import internal
    nc,npt,nk=(_counts(d,k) for k in ('NumberOfCells','NumberOfPoints','NumberOfConnectivityIds'))
    if not(len(nc)==len(npt)==len(nk)):raise ValueError("VTKHDF block counts disagree")
    if np.any(nc>MAX_RAW_CELLS) or np.any(npt>MAX_POINTS) or np.any(nk>MAX_CONNECTIVITY):
        raise ValueError("VTKHDF block exceeds viewer resource limits")
    raw,pts_count,conn_count=map(lambda a:int(a.sum()),(nc,npt,nk))
    if not 0<raw<=MAX_RAW_CELLS or not 0<pts_count<=MAX_POINTS or not 0<conn_count<=MAX_CONNECTIVITY:raise ValueError("VTKHDF exceeds lightweight viewer limits")
    points,typ,offs,conn=(d[k] for k in ('Points','Types','Offsets','Connectivity'))
    if points.shape!=(pts_count,3) or typ.shape!=(raw,) or offs.shape!=(raw+len(nc),) or conn.shape!=(conn_count,):
        raise ValueError("VTKHDF array lengths do not match partition counts")
    if points.dtype.kind!='f' or any(a.dtype.kind not in 'iu' for a in (typ,offs,conn)):
        raise ValueError("Invalid VTKHDF numeric type")
    if np.any(typ[:]==42):raise ValueError("Polyhedral cells require a dedicated polyhedral reader; use ParaView for this dataset")
    # Resource limits are checked before reading cell fields into the upstream reader.
    total_bytes=0
    for k,v in d.items():
        if hasattr(v,"shape"):total_bytes+=v.size*v.dtype.itemsize
        elif k in ("CellData","PointData"):
            for a in v.values():
                if a.ndim not in (1,2) or a.dtype.kind not in 'fiu':raise ValueError("Unsupported VTKHDF field format")
                expected=raw if k=="CellData" else pts_count
                if len(a)!=expected or (a.ndim==2 and a.shape[1]>12):raise ValueError("Inconsistent VTKHDF field length")
                total_bytes+=a.size*a.dtype.itemsize
    if total_bytes>MAX_RAW_BYTES:raise ValueError("VTKHDF fields exceed 160 MB raw-data viewer budget")
    keep=owned_mask(d);count=int(keep.sum())
    if not 0<count<=MAX_CELLS:raise ValueError("Owned cells exceed viewer limit (250,000)")
    row=pos=0
    for n,k,m in zip(nc,nk,npt):
        n,k,m=int(n),int(k),int(m);o=offs[row:row+n+1];c=conn[pos:pos+k]
        if o[0]!=0 or o[-1]!=k or np.any(np.diff(o.astype(np.int64))<0) or (k and (int(c.min())<0 or int(c.max())>=m)):
            raise ValueError("Invalid partition-local VTKHDF connectivity")
        row+=n+1;pos+=k
    if len(nc)>1 or count!=raw:
        if 'PointData/GlobalPointIds' not in d or 'CellData/OriginalCellIds' not in d:
            raise ValueError("Partitioned VTKHDF is missing native point/cell identities")
        pids=d['PointData/GlobalPointIds'][:];cids=d['CellData/OriginalCellIds'][:]
        if pids.shape!=(pts_count,) or cids.shape!=(raw,) or pids.dtype.kind not in 'iu' or cids.dtype.kind not in 'iu':
            raise ValueError("Invalid partition identity arrays")
        if len(np.unique(cids[keep]))!=count:raise ValueError("Duplicate owned cell identities")
    result=internal(d)
    if result['Types'].shape!=(count,) or not np.isfinite(result['Points']).all():raise ValueError("Invalid consolidated VTKHDF output")
    return result,len(nc),raw-count

def load_data(path):
    path=Path(path)
    if path.suffix.lower()==".vtu":
        raise ValueError("Preview uses solver-produced VTKHDF; import VTU as mesh and generate a preview first")
    elif path.suffix.lower()==".vtkhdf":
        import h5py
        with h5py.File(path,'r') as f:
            d=f['VTKHDF/internal']
            if 'NumberOfCells' not in d:raise ValueError("Invalid VTKHDF internal grid")
            data,parts,ghosts=checked_internal(d)
            pts,offs,conn,typ=(data[k] for k in ('Points','Offsets','Connectivity','Types'))
            if len(offs)!=len(typ)+1 or offs[0]!=0 or offs[-1]!=len(conn) or np.any(np.diff(offs)<0) or conn.min(initial=0)<0 or conn.max(initial=0)>=len(pts):
                raise ValueError("Invalid consolidated VTKHDF connectivity")
            vp=vtkPoints();vp.SetData(numpy_to_vtk(pts,deep=True));ca=vtkCellArray();ca.SetData(numpy_to_vtkIdTypeArray(offs.astype(np.int64),deep=True),numpy_to_vtkIdTypeArray(conn.astype(np.int64),deep=True))
            g=vtkUnstructuredGrid();g.SetPoints(vp);g.SetCells(numpy_to_vtk(typ.astype(np.uint8),deep=True),ca)
            for name,a in data['CellData'].items():
                if a.ndim in (1,2) and len(a)==len(typ) and a.dtype.kind in 'fiu':
                    ar=numpy_to_vtk(a,deep=True);ar.SetName(name);g.GetCellData().AddArray(ar)
            for name,val in (('ArusSourcePartitions',parts),('ArusGhostCellsRemoved',ghosts)):
                ar=numpy_to_vtk(np.array([val],dtype=np.int32),deep=True);ar.SetName(name);g.GetFieldData().AddArray(ar)
    else:raise ValueError("Choose a VTU or VTKHDF result")
    if not g.GetNumberOfCells() or g.GetNumberOfCells()>MAX_CELLS:raise ValueError("Empty dataset or viewer cell limit exceeded")
    return g

def fields(g):
    cd=g.GetCellData()
    return [cd.GetArrayName(i) for i in range(cd.GetNumberOfArrays()) if cd.GetArray(i) and cd.GetArray(i).GetNumberOfComponents()==1 and cd.GetArrayName(i) not in ('vtkGhostType','GlobalCellIds','OriginalCellIds') and (cd.GetArrayName(i)!='zone' or cd.GetArray(i).GetRange()[0]!=cd.GetArray(i).GetRange()[1])]

def meta(g):
    def field_int(name,default):
        a=g.GetFieldData().GetArray(name);return int(a.GetTuple1(0)) if a else default
    return {"cells":g.GetNumberOfCells(),"points":g.GetNumberOfPoints(),"fields":fields(g),"bounds":list(g.GetBounds()),"velocity":bool(g.GetCellData().GetArray("velocity")),"partitions":field_int("ArusSourcePartitions",1),"ghost_cells_removed":field_int("ArusGhostCellsRemoved",0)}

def geometry(g,field=None,mode="slice",axis="z",position=.5,quality="low",streams=False,scalar_range=None,domain_bounds=None,vectors=None):
    if field is not None and field not in fields(g):raise ValueError("Unknown field")
    if mode not in ("slice","surface","wire"):raise ValueError("Unknown display mode")
    if axis not in "xyz" or not 0<=position<=1:raise ValueError("Bad slice position")
    if quality not in ("low","medium","high"):raise ValueError("Bad render quality")
    b=np.array(domain_bounds if domain_bounds is not None else g.GetBounds()).reshape(3,2);size=b[:,1]-b[:,0]
    if mode=="slice":
        a="xyz".index(axis);origin=b.mean(axis=1);origin[a]=b[a,0]+position*size[a]
        normal=[0,0,0];normal[a]=1;plane=vtkPlane();plane.SetOrigin(origin);plane.SetNormal(normal)
        f=vtkCutter();f.SetCutFunction(plane);f.SetInputData(g)
    else:
        f=vtkDataSetSurfaceFilter();f.SetInputData(g)
    tri=vtkTriangleFilter();tri.SetInputConnection(f.GetOutputPort());tri.PassVertsOff();tri.PassLinesOff();tri.Update();poly=tri.GetOutput()
    keep=min(poly.GetNumberOfCells(),{'low':50000,'medium':100000,'high':180000}[quality]);step=max(1,poly.GetNumberOfCells()//max(keep,1))
    # Render cap deliberately affects visible subset only, never solver or reported field ranges.
    positions=[];colors=[];arr=poly.GetCellData().GetArray(field) if field else None
    lo,hi=scalar_range if scalar_range is not None else g.GetCellData().GetArray(field).GetRange() if field else (0.,1.)
    if not np.isfinite([lo,hi]).all():raise ValueError("Nonfinite result field")
    span=hi-lo
    scale=span if span>0 else 1.0
    for i in range(0,poly.GetNumberOfCells(),step):
        ids=poly.GetCell(i).GetPointIds()
        if ids.GetNumberOfIds()!=3:continue
        val=arr.GetTuple1(i) if arr else .5
        frac=float(np.clip((val-lo)/scale,0,1)) if arr else .5
        for j in range(3):
            positions.extend(poly.GetPoint(ids.GetId(j)));colors.append(frac)
        if len(colors)//3>=keep:break
    lines=[]
    if streams and g.GetCellData().GetArray('velocity'):
        g.GetCellData().SetActiveVectors('velocity');to=vtkCellDataToPointData();to.SetInputData(g);to.Update();pg=to.GetOutput();pg.GetPointData().SetActiveVectors('velocity')
        seed=vtkPoints();num={'low':4,'medium':5,'high':7}[quality]
        for x in np.linspace(.10,.9,num):
            for y in np.linspace(.1,.9,num):
                for z in (.25,.65):seed.InsertNextPoint(*(b[:,0]+size*np.array([x,y,z])))
        src=vtkPolyData();src.SetPoints(seed);tr=vtkStreamTracer();tr.SetInputData(pg);tr.SetSourceData(src);tr.SetIntegrationDirectionToForward();tr.SetMaximumPropagation(float(np.linalg.norm(size)*2.4));tr.SetMaximumNumberOfSteps(450);tr.SetInitialIntegrationStep(.30);tr.Update();p=tr.GetOutput()
        for i in range(p.GetNumberOfCells()):
            ids=p.GetCell(i).GetPointIds();line=[list(p.GetPoint(ids.GetId(j))) for j in range(ids.GetNumberOfIds())]
            if len(line)>1:lines.append(line)
    out={"positions":positions,"values":colors,"range":[lo,hi],"bounds":b.ravel().tolist(),"streamlines":lines,"sampled":step>1 or poly.GetNumberOfCells()>keep,"field":field,"mode":mode,"slice":float(b["xyz".index(axis),0]+position*size["xyz".index(axis)])}
    if vectors is not None:
        from .velocity_vectors import sampled_vectors
        out["vectors"]=sampled_vectors(g,mode,axis,position,vectors,display=f.GetOutput())
    return out


def quality_geometry(g,config,mode="surface",axis="z",position=.5,quality="low"):
    """Isolate actual matching volume cells before cutting or extracting a surface."""
    from .mesh_tools import quality_selection
    ids,stats=quality_selection(g,config)
    field=stats["field"];bound=list(g.GetBounds())
    array=g.GetCellData().GetArray(field);values=vtk_to_numpy(array)
    finite=values[np.isfinite(values)]
    if not finite.size:raise ValueError("No finite native quality values")
    extent=(float(finite.min()),float(finite.max()))
    if mode not in ("slice","surface","wire") or axis not in ("x","y","z") or not 0<=position<=1 or quality not in ("low","medium","high"):
        raise ValueError("Invalid quality display settings")
    if not len(ids):
        a="xyz".index(axis)*2
        out={"positions":[],"values":[],"range":list(extent),"bounds":bound,"streamlines":[],
             "sampled":False,"field":field,"mode":mode,"slice":bound[a]+position*(bound[a+1]-bound[a])}
    else:
        il=vtkIdList()
        for i in ids:il.InsertNextId(int(i))
        extract=vtkExtractCells();extract.SetInputData(g);extract.SetCellList(il);extract.Update()
        out=geometry(extract.GetOutput(),field,mode,axis,position,quality,False,extent,bound)
    out["selection"]=stats
    return out
