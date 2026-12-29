// as árvores de longe: uma placa por árvore, virada pra quem olha, com a foto do lado certo
import * as THREE from 'three/webgpu'; import * as T from 'three/tsl';
const {attribute,uv,vec2,vec3,vec4,float,atan,fract,floor,mix,texture,cameraPosition,positionGeometry,modelWorldMatrix,Fn}=T;
export async function mata(base,N=12){
  const J=await (await fetch(base+'placas.json')).json(),B=new Float32Array(await (await fetch(base+'mata.bin')).arrayBuffer()),n=B.length/6;
  const t=await new THREE.TextureLoader().loadAsync(base+'placas.png'); t.colorSpace=THREE.NoColorSpace; t.anisotropy=4; t.generateMipmaps=true; t.minFilter=THREE.LinearMipmapLinearFilter;
  const g=new THREE.InstancedBufferGeometry(); g.setAttribute('position',new THREE.BufferAttribute(new Float32Array([-.5,0,0,.5,0,0,.5,1,0,-.5,1,0]),3)); g.setAttribute('uv',new THREE.BufferAttribute(new Float32Array([0,0,1,0,1,1,0,1]),2)); g.setIndex([0,1,2,0,2,3]); g.instanceCount=n;
  const p=new Float32Array(n*4),q=new Float32Array(n*3); for(let i=0;i<n;i++){ const [x,y,z,e,v]=B.subarray(i*6,i*6+6),j=J[v]; p.set([x,z,-y,v],i*4); q.set([j.larg*e,j.alt*e,B[i*6+5]],i*3) }
  g.setAttribute('pe',new THREE.InstancedBufferAttribute(p,4)); g.setAttribute('tam',new THREE.InstancedBufferAttribute(q,3)); g.boundingSphere=new THREE.Sphere(new THREE.Vector3(),1e4);
  const pe=attribute('pe','vec4'),tam=attribute('tam','vec3'),m=new THREE.MeshBasicNodeMaterial({side:THREE.DoubleSide});
  const d=cameraPosition.xz.sub(pe.xz),r=d.normalize(),lado=vec3(r.y,0,r.x.negate());                       // d.x=leste, d.y=sul(three z)
  m.positionNode=pe.xyz.add(lado.mul(positionGeometry.x).mul(tam.x)).add(vec3(0,1,0).mul(positionGeometry.y).mul(tam.y));
  // a câmera i ficou em (sin a, -cos a) no Blender: x=sin a, z(three)=+cos a
  const f=T.varying(fract(atan(r.x,r.y).div(Math.PI*2).add(1)).mul(N)),v=T.varying(pe.w),i0=floor(f.add(.0001)),k=f.sub(i0),L=J.length;
  const pega=i=>texture(t,vec2(i.mod(N).add(uv().x.mul(.984).add(.008)).div(N),float(1).sub(v.add(.5).floor().add(float(1).sub(uv().y).mul(.99).add(.006)).div(L))));
  const c=mix(pega(i0),pega(i0.add(1)),k.smoothstep(.35,.65)); m.colorNode=vec4(c.rgb.mul(c.rgb).mul(ESC),1); m.opacityNode=c.a; m.alphaTestNode=float(.42); m.fog=false;
  const o=new THREE.Mesh(g,m); o.frustumCulled=false; return {o,n} }
const ESC=T.uniform(4);
