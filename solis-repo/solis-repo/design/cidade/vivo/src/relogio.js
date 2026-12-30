// Os ponteiros do relógio da rua, na hora de verdade de quem olha: as duas faces.
import * as THREE from 'three/webgpu'; import {LUZ,U,paraB} from './luz.js'; import {vec3,positionWorld} from 'three/tsl';
const C=[-84.55,20.39-1.05,.12+4.35];
export function relogio(cena){ const m=new THREE.MeshBasicNodeMaterial(); m.colorNode=vec3(.016,.015,.014).mul(LUZ.media(paraB(positionWorld)).add(.05)); const L=[]; for(const s of [0,1]) for(const [q,w,l] of [['h',.03,.19],['m',.018,.28]]){ const g=new THREE.BoxGeometry(w,l,.006); g.translate(0,l/2-.015,0); const o=new THREE.Mesh(g,m); o.position.set(C[0],C[2],-(C[1]+(s?.118:-.118))); o.rotation.order='YXZ'; o.rotation.y=s?Math.PI:0; o.userData={reflete:1,sombra:null,q}; o.name='ponteiro'; cena.add(o); L.push(o) }
  return {passo(){ const d=new Date(),mi=d.getMinutes()+d.getSeconds()/60,h=d.getHours()%12+mi/60; for(const o of L) o.rotation.z=-(o.userData.q==='h'?h/12:mi/60)*Math.PI*2 }} }
