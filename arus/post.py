"""Native FoehnCraft time series and bounded, cell-centred postprocessing."""
from pathlib import Path
import math,json,re
import numpy as np
from .viewer import load_data,fields,MAX_CELLS

def series(folder):
    """Never infer a timestamp from a filename or interpolate an unsaved state."""
    root=Path(folder).resolve()
    p=root/'series.json'
    if not p.is_file():return []
    d=json.loads(p.read_text(encoding='utf-8'))
    if d.get('format')!='foehncraft.series' or d.get('format_version')!=1:return []
    rows=[]
    for e in d.get('entries',[]):
        name=e.get('files',{}).get('fields')
        t=e.get('time');step=e.get('step')
        if not isinstance(name,str) or not re.fullmatch(r'fields(?:_\d+)?\.vtkhdf',name):continue
        if isinstance(t,bool) or not isinstance(t,(float,int)) or not math.isfinite(t) or t<0:continue
        if type(step) is not int or step<0:continue
        f=root/name
        if f.resolve().parent!=root or not f.is_file():continue
        rows.append({'step':step,'time':float(t),'file':name})
    rows.sort(key=lambda x:(x['time'],x['step']))
    if any(a['time']>=b['time'] or a['step']>=b['step'] for a,b in zip(rows,rows[1:])):raise ValueError('Duplicate or out-of-order native time series')
    return rows

class PostSeries:
    def __init__(self,folder,final_grid,final_path):
        self.root=Path(folder);self.frames=series(folder);self.final=final_grid;self.final_path=Path(final_path).resolve() if final_path else None
        self.cached=None;self.cached_index=None;self.ranges={}
    def grid(self,index):
        if type(index) is not int or not (0<=index<len(self.frames)):raise ValueError('Invalid time-frame index')
        p=(self.root/self.frames[index]['file']).resolve()
        if p==self.final_path:return self.final
        if index!=self.cached_index:
            self.cached=None;self.cached_index=None
            self.cached=load_data(p);self.cached_index=index
        return self.cached
    def scalar_range(self,field):
        if field in self.ranges:return self.ranges[field]
        if field not in fields(self.final):raise ValueError('Unknown scalar field')
        import h5py
        lo,hi=math.inf,-math.inf
        # Read only scalar arrays, in bounded blocks. Never keep all frames in RAM.
        for e in self.frames:
            with h5py.File(self.root/e['file'],'r') as h:
                d=h['VTKHDF/internal'];a=d['CellData'][field]
                from .viewer import owned_mask,MAX_RAW_CELLS
                keep=owned_mask(d)
                if a.ndim not in (1,2) or (a.ndim==2 and a.shape[1]!=1) or len(a)>MAX_RAW_CELLS or len(a)!=len(keep) or int(keep.sum())>MAX_CELLS:raise ValueError('Incompatible frame field')
                for start in range(0,len(a),65536):
                    v=a[start:start+65536][keep[start:start+65536]]
                    if not np.isfinite(v).all():raise ValueError('Nonfinite frame data')
                    if v.size:lo=min(lo,float(v.min()));hi=max(hi,float(v.max()))
        if not math.isfinite(lo) or not math.isfinite(hi):raise ValueError('Empty time-series field')
        self.ranges[field]=[lo,hi]
        return self.ranges[field]

def probe(g,field,start,end=None,count=1):
    """Use containing cell value, not nearest arbitrary point or invented interpolation."""
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator
    if field not in fields(g):raise ValueError('Unknown scalar field')
    def point(a):
        if not isinstance(a,list) or len(a)!=3:raise ValueError('Provide XYZ in metres')
        try:v=np.array(a,dtype=float)
        except (TypeError,ValueError):raise ValueError('Invalid coordinates')
        if not np.isfinite(v).all():raise ValueError('Nonfinite coordinates')
        return v
    a=point(start);b=point(end) if end is not None else a
    if type(count) is not int or not 1<=count<=501:raise ValueError('Probe count must be 1–501')
    if end is not None and (count<2 or np.linalg.norm(b-a)==0):raise ValueError('Line needs two distinct points and at least 2 samples')
    loc=vtkStaticCellLocator();loc.SetDataSet(g);loc.BuildLocator();arr=g.GetCellData().GetArray(field)
    result=[]
    for f in np.linspace(0,1,count):
        p=a+(b-a)*f;cell=int(loc.FindCell(p.tolist()))
        val=float(arr.GetTuple1(cell)) if cell>=0 else None
        result.append({'distance':float(np.linalg.norm(p-a)),'x':float(p[0]),'y':float(p[1]),'z':float(p[2]),'cell':cell if cell>=0 else None,'value':val if val is not None and math.isfinite(val) else None})
    return result
