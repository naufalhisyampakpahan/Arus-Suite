"""Build bounded WebGL geometry from genuine FoehnCraft datasets using VTK."""
from pathlib import Path
import numpy as np
from vtkmodules.util.numpy_support import numpy_to_vtk,numpy_to_vtkIdTypeArray,vtk_to_numpy
from vtkmodules.vtkCommonCore import vtkPoints
from vtkmodules.vtkCommonDataModel import vtkUnstructuredGrid,vtkCellArray,vtkPlane,vtkPolyData
from vtkmodules.vtkIOXML import vtkXMLUnstructuredGridReader
from vtkmodules.vtkFiltersCore import vtkCutter,vtkTriangleFilter,vtkCellDataToPointData
from vtkmodules.vtkFiltersGeometry import vtkDataSetSurfaceFilter
from vtkmodules.vtkFiltersFlowPaths import vtkStreamTracer
MAX_CELLS=250_000

def load_data(path):
    path=Path(path)
    if path.suffix.lower()==".vtu":
        raise ValueError("Preview uses solver-produced VTKHDF; import VTU as mesh and generate a preview first")
    elif path.suffix.lower()==".vtkhdf":
        import h5py
        with h5py.File(path,'r') as f:
            d=f['VTKHDF/internal']; typ=d['Types'][:]
            if len(typ)>MAX_CELLS:raise ValueError("Viewer size limit; export a reduced VTU or use ParaView")
            if 42 in typ:raise ValueError("Polyhedral VTKHDF is not supported in this version")
            if 'CellData/vtkGhostType' in d and np.any(d['CellData/vtkGhostType'][:]):raise ValueError("Partitioned results require consolidated VTU export")
            pts=d['Points'][:];offs=d['Offsets'][:];conn=d['Connectivity'][:]
            if len(offs)!=len(typ)+1 or offs[-1]!=len(conn) or np.any(np.diff(offs)<0) or conn.min(initial=0)<0 or conn.max(initial=0)>=len(pts):raise ValueError("Invalid VTKHDF connectivity")
            vp=vtkPoints();vp.SetData(numpy_to_vtk(pts,deep=True));ca=vtkCellArray();ca.SetData(numpy_to_vtkIdTypeArray(offs.astype(np.int64),deep=True),numpy_to_vtkIdTypeArray(conn.astype(np.int64),deep=True))
            g=vtkUnstructuredGrid();g.SetPoints(vp);g.SetCells(numpy_to_vtk(typ.astype(np.uint8),deep=True),ca)
            for name,a in d['CellData'].items():
                if a.ndim in (1,2) and len(a)==len(typ) and a.dtype.kind in 'fiu':
                    ar=numpy_to_vtk(a[:],deep=True);ar.SetName(name);g.GetCellData().AddArray(ar)
    else:raise ValueError("Choose a VTU or VTKHDF result")
    if not g.GetNumberOfCells() or g.GetNumberOfCells()>MAX_CELLS:raise ValueError("Empty dataset or viewer cell limit exceeded")
    return g

def fields(g):
    cd=g.GetCellData()
    return [cd.GetArrayName(i) for i in range(cd.GetNumberOfArrays()) if cd.GetArray(i) and cd.GetArray(i).GetNumberOfComponents()==1 and cd.GetArrayName(i) not in ('vtkGhostType','GlobalCellIds','OriginalCellIds') and (cd.GetArrayName(i)!='zone' or cd.GetArray(i).GetRange()[0]!=cd.GetArray(i).GetRange()[1])]

def meta(g):
    return {"cells":g.GetNumberOfCells(),"points":g.GetNumberOfPoints(),"fields":fields(g),"bounds":list(g.GetBounds()),"velocity":bool(g.GetCellData().GetArray("velocity"))}

def geometry(g,field=None,mode="slice",axis="z",position=.5,quality="low",streams=False,scalar_range=None):
    if field is not None and field not in fields(g):raise ValueError("Unknown field")
    if mode not in ("slice","surface","wire"):raise ValueError("Unknown display mode")
    if axis not in "xyz" or not 0<=position<=1:raise ValueError("Bad slice position")
    if quality not in ("low","medium","high"):raise ValueError("Bad render quality")
    b=np.array(g.GetBounds()).reshape(3,2);size=b[:,1]-b[:,0]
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
    return {"positions":positions,"values":colors,"range":[lo,hi],"bounds":list(g.GetBounds()),"streamlines":lines,"sampled":step>1 or poly.GetNumberOfCells()>keep,"field":field,"mode":mode,"slice":float(b["xyz".index(axis),0]+position*size["xyz".index(axis)])}

