/* Exact straight-loop constraints independent of the viewport; native OCC validates solid volume. */
const EPS=1e-5;
const edges=p=>p.map((a,i)=>[a,p[(i+1)%p.length]]);
export const holeArea=p=>Math.abs(edges(p).reduce((s,[a,b])=>s+a[0]*b[1]-a[1]*b[0],0))/2;
export const holePerimeter=p=>edges(p).reduce((s,[a,b])=>s+Math.hypot(a[0]-b[0],a[1]-b[1]),0);
const distance=(p,a,b)=>{let dx=b[0]-a[0],dy=b[1]-a[1],t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy||1)));return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy)};
const orient=(a,b,c)=>(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);
const touch=(a,b,c,d)=>orient(a,b,c)*orient(a,b,d)<0&&orient(c,d,a)*orient(c,d,b)<0||Math.min(distance(a,c,d),distance(b,c,d),distance(c,a,b),distance(d,a,b))<=EPS;
function inside(p,poly){let [x,y]=p,hit=false;for(const [a,b] of edges(poly)){if(distance(p,a,b)<=EPS)return false;if((a[1]>y)!==(b[1]>y)&&x<(b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0])hit=!hit}return hit}
function simple(p){
 if(!Array.isArray(p)||p.length<3||p.length>20||p.some(q=>!Array.isArray(q)||q.length!==2||q.some(v=>!Number.isFinite(v)||Math.abs(v)>1000))||holeArea(p)<1)return false;
 const E=edges(p),n=p.length;if(new Set(p.map(q=>q.join(','))).size!==n||E.some(([a,b])=>Math.hypot(a[0]-b[0],a[1]-b[1])<=EPS))return false;
 for(let i=0;i<n;i++){const a=p[(i+n-1)%n],b=p[i],c=p[(i+1)%n];if(Math.abs(orient(a,b,c))<=EPS*Math.max(Math.hypot(a[0]-b[0],a[1]-b[1]),Math.hypot(b[0]-c[0],b[1]-c[1]))&&(b[0]-a[0])*(c[0]-b[0])+(b[1]-a[1])*(c[1]-b[1])<0)return false;for(let j=i+2;j<n;j++){if(i===0&&j===n-1)continue;if(touch(...E[i],...E[j]))return false}}
 return true
}
export function polygonHolesValid(d,outer){
 const loops=d.polygon_holes||[];
 if(loops.length>8||loops.reduce((s,p)=>s+p.length,0)>100)return false;
 for(let i=0;i<loops.length;i++){
  const p=loops[i];if(!simple(p))return false;
  if(d.mode==='circle'){if(!d.center||p.some(q=>Math.hypot(q[0]-d.center[0],q[1]-d.center[1])>=d.radius-EPS))return false}
  else if(outer.length<3||p.some(q=>!inside(q,outer))||edges(p).some(e=>edges(outer).some(f=>touch(...e,...f))))return false;
  for(let j=0;j<i;j++){const q=loops[j];if(edges(p).some(e=>edges(q).some(f=>touch(...e,...f)))||inside(p[0],q)||inside(q[0],p))return false}
  for(const h of d.holes||[]){const q=[h.x,h.y];if(inside(q,p)||edges(p).some(e=>distance(q,...e)<=h.radius+EPS))return false}
 }return true
}
