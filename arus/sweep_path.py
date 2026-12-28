"""Native rounded planar pipe centreline and exact circular sweep."""
from __future__ import annotations
import math

def _add(a,b):return (a[0]+b[0],a[1]+b[1])
def _sub(a,b):return (a[0]-b[0],a[1]-b[1])
def _mul(a,s):return (a[0]*s,a[1]*s)
def _dot(a,b):return a[0]*b[0]+a[1]*b[1]
def _cross(a,b):return a[0]*b[1]-a[1]*b[0]
def _norm(a):return math.hypot(*a)
def _unit(a):return _mul(a,1/_norm(a))
def _left(a):return (-a[1],a[0])
def _rotate(a,t):return (a[0]*math.cos(t)-a[1]*math.sin(t),a[0]*math.sin(t)+a[1]*math.cos(t))
def _point_distance(p,a,b):
 v=_sub(b,a);u=max(0,min(1,_dot(_sub(p,a),v)/_dot(v,v)));return _norm(_sub(p,_add(a,_mul(v,u))))
def _segment_distance(a,b,c,d):
 # Exact crossing test for non-collinear segments; collinear overlap is covered by endpoint distance.
 v=_sub(b,a);w=_sub(d,c);den=_cross(v,w)
 if abs(den)>1e-9:
  t=_cross(_sub(c,a),w)/den;u=_cross(_sub(c,a),v)/den
  if 0<=t<=1 and 0<=u<=1:return 0.
 return min(_point_distance(a,c,d),_point_distance(b,c,d),_point_distance(c,a,b),_point_distance(d,a,b))

def _number(v,name,lo,hi):
 if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:raise ValueError(f'{name}: expected {lo}..{hi} mm')
 return float(v)
def normalize_sweep_draft(data):
    """Safe editable draft, including incomplete or geometrically invalid paths."""
    if not isinstance(data,dict) or set(data)-{"wall_thickness"}!={"points","diameter","bend_radius","plane","offset","snap"}:raise ValueError("Invalid pipe draft fields")
    if data["plane"] not in ("XY","YZ","XZ"):raise ValueError("Invalid pipe draft plane")
    raw=data["points"]
    if not isinstance(raw,list) or len(raw)>16:raise ValueError("Pipe draft supports up to 16 points")
    points=[]
    for p in raw:
        if not isinstance(p,list) or len(p)!=2:raise ValueError("Path point needs X,Y coordinates (mm)")
        points.append([_number(p[0],"X",-1000,1000),_number(p[1],"Y",-1000,1000)])
    return {"points":points,"diameter":_number(data["diameter"],"Diameter",6,300),"bend_radius":_number(data["bend_radius"],"Bend radius",4,500),"plane":data["plane"],"offset":_number(data["offset"],"Offset",-1000,1000),"snap":_number(data["snap"],"Snap",.1,50),"wall_thickness":_number(data.get("wall_thickness",0),"Wall thickness",0,20)}

def sweep_spec(data):
 raw=data.get('points');diameter=_number(data.get('diameter',30),'Inner diameter',6,300);bend=_number(data.get('bend_radius',50),'Bend radius',4,500);wall=_number(data.get('wall_thickness',0),'Wall thickness',0,20);outer=diameter+2*wall
 if outer>300:raise ValueError('Outer diameter must not exceed 300 mm')
 if bend<=outer*.5:raise ValueError('Bend centreline radius must be larger than outer pipe radius')
 if not isinstance(raw,list) or not 2<=len(raw)<=16:raise ValueError('Draw 2–16 distinct open path points')
 pts=[]
 for q in raw:
  if not isinstance(q,list) or len(q)!=2:raise ValueError('Path point needs X,Y coordinates (mm)')
  pts.append([_number(q[0],'X',-1000,1000),_number(q[1],'Y',-1000,1000)])
 segs=[_sub(b,a) for a,b in zip(pts,pts[1:])];lengths=[_norm(x) for x in segs]
 if any(l<1 for l in lengths):raise ValueError('Consecutive path points need at least 1 mm spacing')
 directions=[_unit(x) for x in segs];turns=[0.]*len(pts);trim=[0.]*len(pts);arcs={}
 for i in range(1,len(pts)-1):
  u,v=directions[i-1:i+1];theta=math.atan2(_cross(u,v),_dot(u,v))
  if abs(theta)<1e-6:raise ValueError(f'Point {i+1}: straight continuation; remove the redundant point')
  if abs(theta)>math.radians(175):raise ValueError(f'Point {i+1}: near U-turn is not supported')
  T=bend*math.tan(abs(theta)/2);trim[i]=T;turns[i]=theta
  start=_sub(pts[i],_mul(u,T));end=_add(pts[i],_mul(v,T));center=_add(start,_mul(_left(u),math.copysign(bend,theta)));mid=_add(center,_rotate(_sub(start,center),theta/2));arcs[i]=(start,mid,end)
 for i,L in enumerate(lengths):
  if trim[i]+trim[i+1]>=L-1e-3:raise ValueError(f'Segment {i+1}: bend radius too large for adjacent lengths')
 # Reject intersecting or too-close nonadjacent raw legs; exact solid verification below also catches self-overlap after rounding.
 for i in range(len(segs)):
  for j in range(i+2,len(segs)):
   if _segment_distance(pts[i],pts[i+1],pts[j],pts[j+1])<=outer+1e-4:raise ValueError(f'Path legs {i+1} and {j+1} cross or are closer than the outer diameter')
 line_segments=[];current=tuple(pts[0]);length=sum(lengths)-2*sum(trim)+bend*sum(map(abs,turns))
 for i in range(1,len(pts)-1):
  a,m,b=arcs[i];line_segments.append(('line',current,a));line_segments.append(('arc',a,m,b));current=b
 line_segments.append(('line',current,tuple(pts[-1])))
 return {'shape':'sweep_pipe','points':pts,'diameter':diameter,'bend_radius':bend,'wall_thickness':wall},line_segments,length,directions[0]

def make_sweep(data):
 import cadquery as cq
 p,parts,L,u=sweep_spec(data)
 offset=_number(data.get('offset',0),'Plane offset',-1000,1000);plane=data.get('plane','XY')
 if plane not in ('XY','YZ','XZ'):raise ValueError('Choose XY, YZ or XZ sketch plane')
 def v(q):
  a,b=q
  return cq.Vector(a,b,offset) if plane=='XY' else cq.Vector(offset,a,b) if plane=='YZ' else cq.Vector(a,-offset,b)
 n=v(u)-v((0,0));z={'XY':(0,0,1),'YZ':(1,0,0),'XZ':(0,-1,0)}[plane]
 edges=[]
 for part in parts:
  if part[0]=='line':edges.append(cq.Edge.makeLine(v(part[1]),v(part[2])))
  else:edges.append(cq.Edge.makeThreePointArc(v(part[1]),v(part[2]),v(part[3])))
 wire=cq.Wire.assembleEdges(edges)
 if not wire.isValid() or not math.isclose(wire.Length(),L,rel_tol=1e-8,abs_tol=1e-6):raise ValueError('Native wire length differs from analytic rounded centreline')
 profile=cq.Plane(v(p['points'][0]),xDir=z,normal=n)
 try:f=cq.Workplane(profile).circle(p['diameter']/2).sweep(wire,combine=False,makeSolid=True,isFrenet=False).val().clean()
 except Exception as exc:raise ValueError('Native pipe sweep failed: increase path clearance or bend radius') from exc
 exact=math.pi*(p['diameter']/2)**2*L
 if not f.isValid() or len(f.Solids())!=1 or not math.isclose(f.Volume(),exact,rel_tol=1e-6,abs_tol=1e-4):raise ValueError('Native sweep failed one-solid or analytical volume validation; inspect path clearance')
 return f,{**p,'plane':plane,'offset':offset},L,exact,[v(p['points'][0]).toTuple(),v(p['points'][-1]).toTuple()]


def make_pipe_wall(data,inner,length):
    """Generate a separate physical pipe-wall solid, never replace the fluid domain."""
    thickness=data.get("wall_thickness",0)
    if not thickness:return None,0.
    radius=data["diameter"]/2
    outer,_,outer_length,outer_volume,_=make_sweep({**data,"diameter":2*(radius+thickness),"wall_thickness":0})
    if not math.isclose(outer_length,length,rel_tol=0,abs_tol=1e-7):raise ValueError("Outer and inner sweep length mismatch")
    try:wall=outer.cut(inner).clean()
    except Exception as exc:raise ValueError("Native pipe wall cut failed: increase bend clearance") from exc
    exact=math.pi*((radius+thickness)**2-radius**2)*length
    if not wall.isValid() or len(wall.Solids())!=1 or not math.isclose(wall.Volume(),exact,rel_tol=1e-6,abs_tol=1e-4) or not math.isclose(wall.Volume()+inner.Volume(),outer_volume,rel_tol=1e-6,abs_tol=1e-4):raise ValueError("Native pipe wall failed solid/analytical volume validation")
    return wall,exact
