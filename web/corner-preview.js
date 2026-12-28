/* Independent tangent guide and exact Green area for local sketch preview.
 * The server also checks exact line/arc intersections and OCC solid volume. */
const sub=(a,b)=>[a[0]-b[0],a[1]-b[1]],cross=(a,b)=>a[0]*b[1]-a[1]*b[0],dot=(a,b)=>a[0]*b[0]+a[1]*b[1],dist=(a,b)=>Math.hypot(...sub(a,b));
export function cornerLayout(points,features){
 if(!features?.length)return null;
 if(points.length<3||features.length>12)return {error:'Invalid corner features'};
 const rows=[],map=new Map(features.map(f=>[f.vertex,f])),n=points.length;
 for(let i=0;i<n;i++){const b=points[i],f=map.get(i);if(!f){rows.push({p:b,q:b,t:0});continue}
  const a=points[(i+n-1)%n],c=points[(i+1)%n],u=sub(a,b).map(v=>v/dist(a,b)),v=sub(c,b).map(x=>x/dist(c,b)),theta=Math.acos(Math.max(-1,Math.min(1,dot(u,v))));
  if(!Number.isFinite(theta)||theta<=Math.PI/180||theta>=179*Math.PI/180||!Number.isFinite(f.size_mm)||f.size_mm<.5||f.size_mm>500)return {error:'Corner '+(i+1)+': angle or size invalid'};
  const r=f.size_mm,t=f.kind==='fillet'?r/Math.tan(theta/2):r,p=b.map((x,k)=>x+t*u[k]),q=b.map((x,k)=>x+t*v[k]),row={p,q,t};
  if(f.kind==='fillet'){const bis=u.map((x,k)=>x+v[k]),norm=Math.hypot(...bis),center=b.map((x,k)=>x+bis[k]/norm*r/Math.sin(theta/2)),sweep=Math.sign(cross(u.map(x=>-x),v))*(Math.PI-theta);Object.assign(row,{center,r,sweep})}
  rows.push(row)
 }
 for(let i=0;i<n;i++)if(rows[i].t+rows[(i+1)%n].t>=dist(points[i],points[(i+1)%n])-1e-5)return {error:'Corner features overlap along edge '+(i+1)};
 let current=rows[0].q,sampled=[current],signed=0,perimeter=0;
 function line(p){signed+=cross(current,p)/2;perimeter+=dist(current,p);sampled.push(p);current=p}
 for(let j=1;j<=n;j++){const row=rows[j%n];line(row.p);if(row.t){if(row.center){signed+=(cross(row.center,sub(row.q,row.p))+row.r**2*row.sweep)/2;perimeter+=row.r*Math.abs(row.sweep);const theta=Math.atan2(row.p[1]-row.center[1],row.p[0]-row.center[0]),steps=Math.max(4,Math.ceil(Math.abs(row.sweep)*12));for(let k=1;k<=steps;k++){const a=theta+row.sweep*k/steps;sampled.push(k===steps?row.q:[row.center[0]+row.r*Math.cos(a),row.center[1]+row.r*Math.sin(a)])}current=row.q}else line(row.q)}}
 const area=Math.abs(signed);if(!Number.isFinite(area)||area<25)return {error:'Rounded profile area too small'};
 return {area,perimeter,sampled};
}
