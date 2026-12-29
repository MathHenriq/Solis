// as árvores de longe: uma placa por árvore, virada pra quem olha, com a foto do lado certo
import * as THREE from 'three/webgpu'; import * as T from 'three/tsl';
const {attribute,uv,vec2,vec3,vec4,float,atan,fract,floor,mix,texture,cameraPosition,positionGeometry,uniform,varying,clamp}=T;
const ESC=uniform(7.4);                                                 // a foto guarda até 4, com o céu e o sol na metade da força de agora
export function mata(J,B,t,N=12){
  const n=B.length/8,L=J.length; t.colorSpace=THREE.NoColorSpace; t.anisotropy=4; t.generateMipmaps=true; t.minFilter=THREE.LinearMipmapLinearFilter; t.needsUpdate=true;
  const g=new THREE.InstancedBufferGeometry(); g.setAttribute('position',new THREE.BufferAttribute(new Float32Array([-.5,0,0,.5,0,0,.5,1,0,-.5,1,0]),3)); g.setAttribute('uv',new THREE.BufferAttribute(new Float32Array([0,0,1,0,1,1,0,1]),2)); g.setIndex([0,1,2,0,2,3]); g.instanceCount=n;
  // pe: lugar e tipo; tam: largura, altura e quanto a foto sobra acima da árvore; som: a luz embaixo, no meio e no alto (1 = campo aberto)
  const o=[...Array(n).keys()].sort((a,b)=>Math.hypot(B[a*8],B[a*8+2])-Math.hypot(B[b*8],B[b*8+2])),p=new Float32Array(n*4),q=new Float32Array(n*3),s=new Float32Array(n*3); o.forEach((k,i)=>{ const [x,y,z,e,v,f0,f1,f2]=B.subarray(k*8,k*8+8),j=J[v]; p.set([x,y,z,v],i*4); q.set([j.larg*e,j.alt*e,j.alt/j.h],i*3); s.set([f0,f1,f2],i*3) });
  g.setAttribute('pe',new THREE.InstancedBufferAttribute(p,4)); g.setAttribute('tam',new THREE.InstancedBufferAttribute(q,3)); g.setAttribute('som',new THREE.InstancedBufferAttribute(s,3)); g.boundingSphere=new THREE.Sphere(new THREE.Vector3(),1e4);
  const pe=attribute('pe','vec4'),tam=attribute('tam','vec3'),som=varying(attribute('som','vec3')),alt=varying(positionGeometry.y.mul(tam.z)),m=new THREE.MeshBasicNodeMaterial({side:THREE.DoubleSide});
  const r=cameraPosition.xz.sub(pe.xz).normalize(),lado=vec3(r.y,0,r.x.negate()); m.positionNode=pe.xyz.add(lado.mul(positionGeometry.x).mul(tam.x)).add(vec3(0,1,0).mul(positionGeometry.y).mul(tam.y));
  // a câmera i ficou em (sin a, -cos a) no Blender: x=sin a, z(three)=+cos a
  const f=varying(fract(atan(r.x,r.y).div(Math.PI*2).add(1)).mul(N)),v=varying(pe.w),i0=floor(f.add(.0001)),k=f.sub(i0),pega=i=>texture(t,vec2(i.mod(N).add(uv().x.mul(.984).add(.008)).div(N),float(1).sub(v.add(.5).floor().add(float(1).sub(uv().y).mul(.99).add(.006)).div(L))));
  const c=mix(pega(i0),pega(i0.add(1)),k.smoothstep(.35,.65)).toVar(),lz=mix(mix(som.x,som.y,clamp(alt.sub(.22).div(.33),0,1)),som.z,clamp(alt.sub(.55).div(.37),0,1)); m.colorNode=vec4(c.rgb.mul(c.rgb).mul(ESC).mul(lz),1); m.opacityNode=c.a; m.alphaTest=.42;
  const O=new THREE.Mesh(g,m); O.frustumCulled=false; O.name='mata'; return {o:O,n,ESC} }
