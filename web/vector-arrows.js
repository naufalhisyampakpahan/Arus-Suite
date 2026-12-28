import * as THREE from 'three';
/* Single bounded line buffer; directions come from native velocity, length is display-only. */
export function vectorArrowOverlay(group,data){
 if(!data?.rows?.length)return 0;const pts=[];let count=0;
 for(const row of data.rows){
  if(!(row.display_length_m>0)||!(row.speed_m_s>0))continue;
  const origin=new THREE.Vector3(...row.origin_m),dir=new THREE.Vector3(...row.velocity_m_s).normalize(),length=row.display_length_m,tip=origin.clone().addScaledVector(dir,length);
  const helper=Math.abs(dir.z)<.8?new THREE.Vector3(0,0,1):new THREE.Vector3(0,1,0),u=new THREE.Vector3().crossVectors(dir,helper).normalize(),v=new THREE.Vector3().crossVectors(dir,u).normalize(),head=tip.clone().addScaledVector(dir,-length*.26);
  pts.push(...origin.toArray(),...tip.toArray());for(const d of [u,v])for(const sign of [-1,1])pts.push(...tip.toArray(),...head.clone().addScaledVector(d,length*.13*sign).toArray());count++;
 }
 if(!count)return 0;const g=new THREE.BufferGeometry();g.setAttribute('position',new THREE.Float32BufferAttribute(pts,3));const obj=new THREE.LineSegments(g,new THREE.LineBasicMaterial({color:'#ffe18d',depthTest:false,depthWrite:false}));obj.renderOrder=90;group.add(obj);return count;
}
