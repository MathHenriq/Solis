// A luz da casa: o dia, as lâmpadas e o fogo calculados no Blender, cada um com o seu volume, e o sol ao vivo passando pela mata.
import * as THREE from 'three/webgpu';
import {Fn,uniformArray,vec2,vec3,vec4,float,int,uniform,texture,texture3D,positionWorld,normalWorld,normalWorldGeometry,cameraPosition,roughness,mix,clamp,max,min,dot,normalize,reflect,select,abs,smoothstep,interleavedGradientNoise,screenCoordinate,atan,asin,sin,cos,pow} from 'three/tsl';
import {luzDele} from '../../../cidade/vivo/src/solzinho.js';
export const LUZ={},P0=.46,MEZ=2.88;
export const U={quadro:uniform(0),tempo:uniform(0),dia:uniform(1),lamp:uniform(1),fogo:uniform(1),lar:uniform(0),refl:uniform(1),dentro:uniform(1)};
export const DIR=new THREE.Vector3(.5565,-.2419,-.7948).normalize(),SOLC=[1,.5271,.2195],SOLF=11;            // pra onde a luz do sol anda (y pra cima)
export const dirSol=vec3(DIR.x,DIR.y,DIR.z),corSol=vec3(...SOLC).mul(SOLF);
export const COR_LAMP=vec3(1.60,.90,.35); export let COR_FOGO=vec3(2.1,.74,.15); export const poeFogo=c=>{ COR_FOGO=vec3(...c) };
export const cinza=c=>dot(c,vec3(.2126,.7152,.0722)),paraB=p=>vec3(p.x,p.z.negate(),p.y);
export function preparaSondas(G,dados){
  const faz=(a,w,h,d,f)=>{ const t=new THREE.Data3DTexture(a,w,h,d); t.format=f; t.type=THREE.HalfFloatType; t.minFilter=t.magFilter=THREE.LinearFilter; t.needsUpdate=true; return t }; let o=0; const T=G.map((g,i)=>{ const [x,y,z]=g.n,n=x*y*z*7,a=faz(new Uint16Array(dados,o,n*4),x,y,z*7,THREE.RGBAFormat); o+=n*8; let f=null; if(!i){ f=faz(new Uint16Array(dados,o,n),x,y,z*7,THREE.RedFormat); o+=n*2 } return {a,f,g,lo:vec3(...g.lo),hi:vec3(...g.hi),n:vec3(x,y,z)} });
  const lugar=(s,p,k)=>{ const g=clamp(p.sub(s.lo).div(s.hi.sub(s.lo)),0,1).mul(s.n.sub(1)).add(.5); return vec3(g.x.div(s.n.x),g.y.div(s.n.y),g.z.add(float(k).mul(s.n.z)).div(s.n.z.mul(7))) };
  const [A,B]=T,perto=p=>{ const d=max(A.lo.sub(p),p.sub(A.hi)); return smoothstep(.7,.05,max(d.x,max(d.y,d.z))) };
  // xyz: dia; w: lâmpadas (sem cor); o fogo só alcança a casa
  LUZ.sonda=(p,k)=>{ const w=perto(p),v=mix(texture3D(B.a,lugar(B,p,k),int(0)),texture3D(A.a,lugar(A,p,k),int(0)),w),f=texture3D(A.f,lugar(A,p,k),int(0)).r.mul(w); return max(v.rgb.mul(U.dia).add(COR_LAMP.mul(v.w.mul(U.lamp))).add(COR_FOGO.mul(f.mul(U.fogo))),0) };
  LUZ.cubo=(p,n)=>{ const q=n.mul(n); return LUZ.sonda(p,select(n.x.greaterThan(0),0,1)).mul(q.x).add(LUZ.sonda(p,select(n.y.greaterThan(0),2,3)).mul(q.y)).add(LUZ.sonda(p,select(n.z.greaterThan(0),4,5)).mul(q.z)) };
  LUZ.media=p=>LUZ.sonda(p,6);
}
const RUG=[.13,.26,.42,.62,.82,1.0];
export const lat=d=>vec2(atan(d.z,d.x).div(Math.PI*2).add(.5),float(.5).sub(asin(clamp(d.y,-1,1)).div(Math.PI)));
export function preparaReflexos(b0,b1){
  const faz=(b,w,h,d)=>{ const t=new THREE.Data3DTexture(new Uint16Array(b),w,h,d); t.format=THREE.RGBAFormat; t.type=THREE.HalfFloatType; t.minFilter=t.magFilter=THREE.LinearFilter; t.wrapS=THREE.RepeatWrapping; t.needsUpdate=true; return t };
  const T0=faz(b0,1024,512,3),T1=faz(b1,256,128,18);
  // a sala, o jirau e o lado de fora (que não tem parede: a caixa é enorme)
  const C=[[[-4.1,P0,-6.9],[4.1,5.7,-.1],[.2,1.95,-2.9]],[[-4.1,MEZ,-6.9],[4.1,5.9,-3.2],[-1.4,4.05,-5.8]],[[-90,-1.2,-90],[90,60,90],[-1.6,1.05,5.6]]].map(x=>x.map(v=>vec3(...v)));
  LUZ.reflexo=Fn(([p,r,rug])=>{
    const ig=interleavedGradientNoise(screenCoordinate.xy.add(U.quadro.mul(5.588))).sub(.5).mul(.4).toVar(),den=abs(p.x).lessThan(4.22).and(p.z.lessThan(.02)).and(p.z.greaterThan(-7.02)).and(p.y.greaterThan(P0-.12)),alto=den.and(p.y.greaterThan(ig.add(MEZ+.1))).and(p.z.lessThan(ig.sub(4.4)));
    const s=select(den,select(alto,1,0),2).toFloat().toVar(),pega=k=>select(den,select(alto,C[1][k],C[0][k]),C[2][k]),lo=pega(0),hi=pega(1),c=pega(2),d=normalize(r).toVar(),dd=select(abs(d).lessThan(1e-4),vec3(1e-4),d),q=max(hi.sub(p).div(dd),lo.sub(p).div(dd)),t=max(min(q.x,min(q.y,q.z)),.05),v=normalize(p.add(d.mul(t)).sub(c)).toVar(),w=normalize(mix(v,d,rug.mul(rug).mul(.5)));
    const u=lat(w).toVar(); let k=float(0); for(let i=0;i<5;i++) k=k.add(clamp(rug.sub(RUG[i]).div(RUG[i+1]-RUG[i]),0,1)); const m=texture3D(T1,vec3(u,s.mul(6).add(k).add(.5).div(18)),int(0)).rgb,n=texture3D(T0,vec3(u,s.add(.5).div(3)),int(0)).rgb;
    return vec4(mix(n,m,smoothstep(.03,.14,rug)),cinza(texture3D(T1,vec3(lat(d),s.mul(6).add(5.5).div(18)),int(0)).rgb));
  });
}
// ---- o sol: um mapa fino pra casa, um largo pro terreiro, feitos uma vez; e a sombra da mata de longe, que já vem pronta e macia
export function preparaSol(renderer,cena,M,mascara){
  const gl=renderer.coordinateSystem===THREE.WebGLCoordinateSystem,mapas=[[[-5.7,5.7],[-1,8.6],[-8.2,4.2],4096,.020],[[-23,23],[-1.6,21],[-23,21],4096,.075]].map(([X,Y,Z,N,raio])=>{
    const c=new THREE.OrthographicCamera(-1,1,1,-1,.1,200),a=new THREE.Vector3((X[0]+X[1])/2,2,(Z[0]+Z[1])/2); c.position.copy(a).addScaledVector(DIR,-90); c.lookAt(a); c.updateMatrixWorld(); const B=new THREE.Box3(); for(const x of X) for(const y of Y) for(const z of Z) B.expandByPoint(new THREE.Vector3(x,y,z).applyMatrix4(c.matrixWorldInverse)); c.left=B.min.x;c.right=B.max.x;c.bottom=B.min.y;c.top=B.max.y;c.near=30;c.far=-B.min.z+.5;c.coordinateSystem=renderer.coordinateSystem;c.updateProjectionMatrix();
    const rt=new THREE.RenderTarget(N,N,{depthBuffer:true}),d=new THREE.DepthTexture(N,N); d.type=THREE.FloatType; d.compareFunction=THREE.LessEqualCompare; d.minFilter=d.magFilter=THREE.LinearFilter; rt.depthTexture=d; return {c,rt,d,m:uniform(new THREE.Matrix4()),tex:(B.max.x-B.min.x)/N,lar:B.max.x-B.min.x,raio,far:c.far-c.near} });
  LUZ.desenhaSol=async()=>{ const vis=[]; cena.traverse(o=>{ if(o.isMesh){ vis.push([o,o.visible,o.material]); const s=o.userData.sombra; o.visible=!!s; if(s) o.material=s } }); for(const q of mapas){ q.m.value.multiplyMatrices(q.c.projectionMatrix,q.c.matrixWorldInverse); renderer.setRenderTarget(q.rt); renderer.render(cena,q.c) } renderer.setRenderTarget(null); vis.forEach(([o,v,m])=>{o.visible=v;o.material=m}) };
  const coord=(q,p)=>{ const v=q.m.mul(vec4(p,1)).xyz; return vec3(v.x.mul(.5).add(.5),v.y.mul(-.5).add(.5),gl?v.z.mul(.5).add(.5):v.z) },cmp=(q,xy,z)=>texture(q.d,xy).compare(z),K=vec3(...M.c),Vu=vec3(...M.u),Vv=vec3(...M.v);
  const mata=p=>{ const w=p.sub(K); return texture(mascara,clamp(vec2(dot(w,Vu).div(M.larg).add(.5),dot(w,Vv).div(M.alt).add(.5)),.002,.998)).r };
  const casa=p=>abs(p.x).lessThan(5.6).and(p.z.greaterThan(-8.1)).and(p.z.lessThan(4.1));
  LUZ.solVolta=p=>{ const a=coord(mapas[0],p),b=coord(mapas[1],p); return select(casa(p),cmp(mapas[0],a.xy,a.z.sub(.0002)),cmp(mapas[1],b.xy,b.z.sub(.0004))).mul(mata(p)) };
  LUZ.solPe=Fn(([p,n])=>{ const den=casa(p),a=coord(mapas[0],p.add(n.mul(.014))).toVar(),b=coord(mapas[1],p.add(n.mul(.05))).toVar(); a.z.subAssign(.00010); b.z.subAssign(.00018); const g=interleavedGradientNoise(screenCoordinate.xy.add(U.quadro.mul(5.588))).mul(6.2832).toVar(); let s=float(0); const R0=mapas[0].raio/mapas[0].lar,R1=mapas[1].raio/mapas[1].lar; for(let i=0;i<8;i++){ const r=Math.sqrt((i+.5)/8),w=g.add(i*2.39996),o=vec2(cos(w),sin(w)).mul(r); s=s.add(select(den,cmp(mapas[0],a.xy.add(o.mul(R0)),a.z),cmp(mapas[1],b.xy.add(o.mul(R1)),b.z))) } const f=b.xy.sub(.5).abs(); return select(max(f.x,f.y).lessThan(.499),s.div(8),1).mul(mata(p)) });
}
// ---- superfície da casa: a luz calculada em cada ponto, modulada pelo relevo, mais o reflexo da sala
export class Assada extends THREE.LightingNode{
  static get type(){return 'Assada'}
  constructor(luz,op={}){super(); this.luz=luz; this.op=op}
  setup(b){
    const x=b.context,p=positionWorld,ng=normalWorldGeometry,pB=paraB(p).add(paraB(ng).mul(.14)); let mod=float(1);
    if(!this.op.liso){ const g=cinza(LUZ.cubo(pB,paraB(ng))),n=cinza(LUZ.cubo(pB,paraB(normalWorld))); mod=clamp(n.add(.004).div(g.add(.004)),.35,2.2) }
    const E=max(this.luz,0).mul(mod).toVar(); x.iblIrradiance.addAssign(E.mul(Math.PI).add(luzDele(p,normalWorld))); if(this.op.fosco) return;
    const v=normalize(cameraPosition.sub(p)),r=reflect(v.negate(),normalWorld),rr=normalize(mix(r,normalWorld,pow(roughness,4))),q=LUZ.reflexo(p.add(ng.mul(.03)),rr,roughness).toVar(),oc=clamp(cinza(this.luz).add(.01).div(q.w.add(.01)),0,1.35); x.radiance.addAssign(q.rgb.mul(mix(float(1),oc,smoothstep(.0,.55,roughness).mul(.75).add(.25))).mul(U.refl));
  }
}
