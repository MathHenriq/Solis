// as árvores de longe: uma placa por árvore, virada pra quem olha, com a foto do lado certo
import * as THREE from 'three/webgpu'; import * as T from 'three/tsl';
const {attribute,uv,vec2,vec3,vec4,float,atan,fract,floor,mix,texture,cameraPosition,positionGeometry,uniform,varying,clamp,interleavedGradientNoise,screenCoordinate}=T; import {U} from './luz.js';
const ESC=uniform(7.4);                                                 // a foto guarda até 4, com o céu e o sol na metade da força de agora
// As de perto também têm placa, mas só o espelho da água usa: ali a árvore inteira não faz diferença e pesa muito
/** J: o tamanho de cada variação; B: x y z escala variação e a luz em três alturas; tex: a folha de cada variação, doze lados em fila */
export function mata(J,B,tex,N=12){
  const n=B.length/8,G=new THREE.Group(),pos=new THREE.BufferAttribute(new Float32Array([-.5,0,0,.5,0,0,.5,1,0,-.5,1,0]),3),luv=new THREE.BufferAttribute(new Float32Array([0,0,1,0,1,1,0,1]),2); G.name='mata';
  for(const perto of [0,10]) J.forEach((j,v)=>{ const o=[...Array(n).keys()].filter(i=>B[i*8+4]===v+perto).sort((a,b)=>Math.hypot(B[a*8],B[a*8+2])-Math.hypot(B[b*8],B[b*8+2])),p=new Float32Array(o.length*3),q=new Float32Array(o.length*3),s=new Float32Array(o.length*3),t=tex('placa'+v),g=new THREE.InstancedBufferGeometry(); if(!o.length) return;
    // pe: lugar; tam: largura, altura e quanto a foto sobra acima da árvore; som: a luz embaixo, no meio e no alto (1 = campo aberto)
    o.forEach((k,i)=>{ const [x,y,z,e,,f0,f1,f2]=B.subarray(k*8,k*8+8); p.set([x,y,z],i*3); q.set([j.larg*e,j.alt*e,j.alt/j.h],i*3); s.set([f0,f1,f2],i*3) });
    g.setAttribute('position',pos); g.setAttribute('uv',luv); g.setIndex([0,1,2,0,2,3]); g.instanceCount=o.length; [['pe',p],['tam',q],['som',s]].forEach(([k,a])=>g.setAttribute(k,new THREE.InstancedBufferAttribute(a,3)));
    const pe=attribute('pe','vec3'),tam=attribute('tam','vec3'),som=varying(attribute('som','vec3')),alt=varying(positionGeometry.y.mul(tam.z)),m=new THREE.MeshBasicNodeMaterial({side:THREE.DoubleSide}),r=cameraPosition.xz.sub(pe.xz).normalize(),lado=vec3(r.y,0,r.x.negate()); m.positionNode=pe.add(lado.mul(positionGeometry.x).mul(tam.x)).add(vec3(0,1,0).mul(positionGeometry.y).mul(tam.y));
    // a câmera i ficou em (sin a, -cos a) no Blender: x=sin a, z(three)=+cos a
    const f=varying(fract(atan(r.x,r.y).div(Math.PI*2).add(1)).mul(N)),i0=floor(f.add(.0001)),k=f.sub(i0),pega=i=>texture(t,vec2(i.mod(N).add(uv().x.mul(.984).add(.008)).div(N),float(1).sub(uv().y).mul(.99).add(.006)));
    const c=mix(pega(i0),pega(i0.add(1)),k.smoothstep(.35,.65)).toVar(),lz=mix(mix(som.x,som.y,clamp(alt.sub(.22).div(.33),0,1)),som.z,clamp(alt.sub(.55).div(.37),0,1)); m.colorNode=vec4(c.rgb.mul(c.rgb).mul(ESC).mul(lz),1);
    // recorte por sorteio: a ponta fina do galho vira alguns pontos por quadro, e a acumulação no tempo os junta. Com corte fixo ela some ou engorda
    m.opacityNode=c.a.sub(interleavedGradientNoise(screenCoordinate.xy.add(U.quadro.mul(5.588))).mul(.70).add(.15)).add(.5); m.alphaTest=.5;
    const O=new THREE.Mesh(g,m); O.frustumCulled=false; O.name='mata'+v; O.userData=perto?{reflete:2}:{reflete:1}; O.visible=!perto; G.add(O) });
  return {o:G,n,ESC} }
