/* Exact affine coordinate graph for closed polygon sketches.
 * H/V: zero coordinate difference. Length: signed difference on the
 * perpendicular coordinate of a declared H/V constraint. FIX: anchor.
 * One free translation per connected component not anchored.
 * No nonlinear/angular constraints; no general CAD solver. */
const EPS=1e-8;
export function axisGraph(points,constraints=[]){
 const n=points.length,adj=[Array.from({length:n},()=>[]),Array.from({length:n},()=>[])],axisByEdge=new Map(),lengths=new Map(),fixed=new Map();
 function edge(c){if(!Number.isInteger(c.edge)||c.edge<0||c.edge>=n)throw Error('Invalid constraint edge');return c.edge}
 function join(axis,a,b,delta){adj[axis][a].push([b,delta]);adj[axis][b].push([a,-delta])}
 for(const c of constraints){
  if(c.kind==='horizontal'||c.kind==='vertical'){
   const e=edge(c);if(axisByEdge.has(e))throw Error('An edge can have only one axis constraint');
   const axis=c.kind==='horizontal'?1:0;axisByEdge.set(e,axis);join(axis,e,(e+1)%n,0);
  }else if(c.kind==='fixed'){
   if(!Number.isInteger(c.vertex)||c.vertex<0||c.vertex>=n||!Array.isArray(c.position)||c.position.length!==2||!c.position.every(Number.isFinite))throw Error('Invalid fixed vertex');
   if(fixed.has(c.vertex))throw Error('Vertex already fixed');fixed.set(c.vertex,c.position);
  }else if(c.kind==='length'){
   const e=edge(c);if(lengths.has(e))throw Error('Duplicate length constraint');
   if(!Number.isFinite(c.delta)||Math.abs(c.delta)<.001||Math.abs(c.delta)>2000)throw Error('Length must be 0.001–2000 mm');
   lengths.set(e,c.delta);
  }else throw Error('Unknown constraint');
 }
 for(const [e,delta] of lengths){
  if(!axisByEdge.has(e))throw Error('Length requires an H/V axis constraint');
  join(1-axisByEdge.get(e),e,(e+1)%n,delta);
 }
 const groups=[Array(n).fill(-1),Array(n).fill(-1)],offsets=[Array(n).fill(0),Array(n).fill(0)],anchors=[new Map(),new Map()];
 for(let a=0;a<2;a++){
  for(let i=0;i<n;i++){
   if(groups[a][i]!==-1)continue;
   groups[a][i]=i;const queue=[i];
   for(let j=0;j<queue.length;j++){
    const u=queue[j];
    for(const [v,delta] of adj[a][u]){
     const next=offsets[a][u]+delta;
     if(groups[a][v]===-1){groups[a][v]=i;offsets[a][v]=next;queue.push(v)}
     else if(Math.abs(offsets[a][v]-next)>EPS)throw Error('Conflicting length cycle');
    }
   }
  }
  for(const [i,position] of fixed){
   const g=groups[a][i],v=position[a]-offsets[a][i];
   if(anchors[a].has(g)&&Math.abs(anchors[a].get(g)-v)>EPS)throw Error('Conflicting fixed coordinates');
   anchors[a].set(g,v);
  }
 }
 const dof=groups.reduce((sum,g,a)=>sum+new Set(g).size-anchors[a].size,0);
 return {groups,offsets,anchors,dof};
}
export function projectAxis(points,constraints,index=-1,target=null){
 const graph=axisGraph(points,constraints);
 const values=graph.groups.map((groups,a)=>{
  const result=new Map();groups.forEach((g,i)=>{if(!result.has(g))result.set(g,points[i][a]-graph.offsets[a][i])});
  if(index>=0&&target&&!graph.anchors[a].has(groups[index]))result.set(groups[index],target[a]-graph.offsets[a][index]);
  for(const [g,v] of graph.anchors[a])result.set(g,v);
  return result;
 });
 return {points:points.map((_,i)=>[0,1].map(a=>values[a].get(graph.groups[a][i])+graph.offsets[a][i])),dof:graph.dof};
}
