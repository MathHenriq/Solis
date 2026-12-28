// A luz do galpão: o que foi calculado no Blender (por vértice, em sondas e em reflexos) + o sol ao vivo.
import * as THREE from 'three/webgpu';
import {Fn,vec2,vec3,vec4,float,int,uniform,texture,texture3D,attribute,varying,positionWorld,normalWorld,normalWorldGeometry,cameraPosition,roughness,mix,clamp,max,min,dot,normalize,reflect,select,abs,sqrt,smoothstep,interleavedGradientNoise,screenCoordinate,Loop,step,atan,asin,sin,cos,pow,isolate} from 'three/tsl';
export const LUZ={};
export const U={quadro:uniform(0),tempo:uniform(0),solE:uniform(1),amb:uniform(1),refl:uniform(1)};
export const cinza=c=>dot(c,vec3(.2126,.7152,.0722));
export const paraB=p=>vec3(p.x,p.z.negate(),p.y);                      // coordenada do Blender (z pra cima)
export function preparaSondas(j,dados){
  const [nx,ny,nz]=j.n,t=new THREE.Data3DTexture(new Uint16Array(dados),nx,ny,nz*7); t.format=THREE.RGBAFormat; t.type=THREE.HalfFloatType; t.minFilter=t.magFilter=THREE.LinearFilter; t.needsUpdate=true;
  const lo=vec3(...j.lo),hi=vec3(...j.hi),n=vec3(nx,ny,nz);
  LUZ.sonda=(pB,k)=>{ const g=clamp(pB.sub(lo).div(hi.sub(lo)),0,1).mul(n.sub(1)).add(.5); return texture3D(t,vec3(g.x.div(nx),g.y.div(ny),g.z.add(float(k).mul(nz)).div(nz*7)),int(0)).rgb };
  LUZ.cubo=(pB,nB)=>{ const q=nB.mul(nB); return LUZ.sonda(pB,select(nB.x.greaterThan(0),0,1)).mul(q.x).add(LUZ.sonda(pB,select(nB.y.greaterThan(0),2,3)).mul(q.y)).add(LUZ.sonda(pB,select(nB.z.greaterThan(0),4,5)).mul(q.z)) };
  LUZ.media=pB=>LUZ.sonda(pB,6);
}
const RUG=[.13,.26,.42,.62,.82,1.0];
export function preparaReflexos(b0,b1){
  const faz=(b,w,h,d)=>{ const t=new THREE.Data3DTexture(new Uint16Array(b),w,h,d); t.format=THREE.RGBAFormat; t.type=THREE.HalfFloatType; t.minFilter=t.magFilter=THREE.LinearFilter; t.wrapS=THREE.RepeatWrapping; t.needsUpdate=true; return t };
  const T0=faz(b0,1024,512,3),T1=faz(b1,256,128,18);
  const lat=d=>vec2(atan(d.z,d.x).div(Math.PI*2).add(.5),float(.5).sub(asin(clamp(d.y,-1,1)).div(Math.PI)));
  // três salas de espelho: a grande, a de baixo do mezanino e a de cima (caixa em metros do three, e onde o panorama foi tirado)
  const C=[[[-5.5,0,-17],[5.5,7.2,1.0],[-1.2,1.9,-6.6]],[[1.95,0,-17],[5.5,2.7,-7.3],[3.0,1.55,-12.9]],[[-5.5,2.78,-17],[5.5,7.4,-3],[3.2,4.4,-11.4]]].map(x=>x.map(v=>vec3(...v)));
  LUZ.reflexo=Fn(([p,r,rug])=>{
    const ig=interleavedGradientNoise(screenCoordinate.xy.add(U.quadro.mul(5.588))).sub(.5).mul(.5).toVar();
    const dentro=p.x.greaterThan(ig.add(2.0)).and(p.z.lessThan(ig.sub(7.2))),baixo=dentro.and(p.y.lessThan(2.74)),cima=p.y.greaterThan(ig.add(2.85)).and(p.x.greaterThan(ig.mul(3)));
    const s=select(baixo,1,select(cima,2,0)).toFloat().toVar(),pega=k=>select(baixo,C[1][k],select(cima,C[2][k],C[0][k])),lo=pega(0),hi=pega(1),c=pega(2);
    const d=normalize(r).toVar(),dd=select(abs(d).lessThan(1e-4),vec3(1e-4),d),q=max(hi.sub(p).div(dd),lo.sub(p).div(dd)),t=max(min(q.x,min(q.y,q.z)),.05); const v=normalize(p.add(d.mul(t)).sub(c)).toVar(); const w=normalize(mix(v,d,rug.mul(rug).mul(.5)));
    const u=lat(w).toVar(); let k=float(0); for(let i=0;i<5;i++) k=k.add(clamp(rug.sub(RUG[i]).div(RUG[i+1]-RUG[i]),0,1)); const m=texture3D(T1,vec3(u,s.mul(6).add(k).add(.5).div(18)),int(0)).rgb,n=texture3D(T0,vec3(u,s.add(.5).div(3)),int(0)).rgb;
    return vec4(mix(n,m,smoothstep(.03,.14,rug)),texture3D(T1,vec3(lat(d),s.mul(6).add(5.5).div(18)),int(0)).rgb.dot(vec3(.2126,.7152,.0722)));
  });
}
// ---- sol: um mapa de sombra feito uma vez (nada que faz sombra de sol se mexe)
export function preparaSol(renderer,cena,dir,malhas){
  const c=new THREE.OrthographicCamera(-1,1,1,-1,.1,140),alvo=new THREE.Vector3(0,2.6,-8); c.position.copy(alvo).addScaledVector(dir,-90); c.lookAt(alvo); c.updateMatrixWorld();
  const B=new THREE.Box3(); for(const x of [-5.7,5.7]) for(const y of [-.1,8]) for(const z of [-17.4,1.2]) B.expandByPoint(new THREE.Vector3(x,y,z).applyMatrix4(c.matrixWorldInverse)); c.left=B.min.x;c.right=B.max.x;c.bottom=B.min.y;c.top=B.max.y;c.far=-B.min.z+.5; c.updateProjectionMatrix();
  const N=4096,rt=new THREE.RenderTarget(N,N,{depthBuffer:true}); const d=new THREE.DepthTexture(N,N); d.type=THREE.FloatType; d.compareFunction=THREE.LessEqualCompare; d.minFilter=d.magFilter=THREE.LinearFilter; rt.depthTexture=d;
  const M=uniform(new THREE.Matrix4()),gl=renderer.coordinateSystem===THREE.WebGLCoordinateSystem,tex=(B.max.x-B.min.x)/N;
  LUZ.desenhaSol=async()=>{ const vis=[]; cena.traverse(o=>{ if(o.isMesh){ vis.push([o,o.visible,o.material]); const s=o.userData.sombra; o.visible=o.visible&&!!s; if(s) o.material=s } }); renderer.setRenderTarget(rt); renderer.render(cena,c); renderer.setRenderTarget(null); vis.forEach(([o,v,m])=>{o.visible=v;o.material=m}); M.value.multiplyMatrices(c.projectionMatrix,c.matrixWorldInverse) };
  const coord=p=>{ const q=M.mul(vec4(p,1)).xyz; return vec3(q.x.mul(.5).add(.5),q.y.mul(-.5).add(.5),gl?q.z.mul(.5).add(.5):q.z) };
  const cmp=(q,o)=>texture(d,o?q.xy.add(o):q.xy).compare(q.z);
  LUZ.solVolta=p=>{const q=coord(p); return cmp(vec3(q.xy,q.z.sub(.0002)))};
  LUZ.solPe=Fn(([p])=>{ const q=coord(p.add(normalWorldGeometry.mul(.012))).toVar(); q.z.subAssign(.00012); const g=interleavedGradientNoise(screenCoordinate.xy.add(U.quadro.mul(5.588))).mul(6.2832).toVar(),raio=.024/(tex*N); let s=float(0); for(let i=0;i<8;i++){ const r=Math.sqrt((i+.5)/8)*raio,a=g.add(i*2.39996); s=s.add(cmp(q,vec2(cos(a).mul(r),sin(a).mul(r)))) } const f=q.xy.sub(.5).abs(),ok=max(f.x,f.y).lessThan(.5); return select(ok,s.div(8),1) });
}
export class Assada extends THREE.LightingNode{
  static get type(){return 'Assada'}
  constructor(luz){super(); this.luz=luz}
  setup(b){
    const x=b.context,p=positionWorld,pB=paraB(p).add(paraB(normalWorldGeometry).mul(.14));
    const g=cinza(LUZ.cubo(pB,paraB(normalWorldGeometry))),n=cinza(LUZ.cubo(pB,paraB(normalWorld))),mod=clamp(n.add(.004).div(g.add(.004)),.35,2.2);
    const E=this.luz.mul(mod).mul(U.amb).toVar(); x.iblIrradiance.addAssign(E.mul(Math.PI));
    const v=normalize(cameraPosition.sub(p)),r=reflect(v.negate(),normalWorld),rr=normalize(mix(r,normalWorld,pow(roughness,4))); const q=LUZ.reflexo(p,rr,roughness).toVar();
    const oc=clamp(cinza(this.luz).add(.01).div(q.w.add(.01)),0,1.35),forca=mix(float(1),oc,smoothstep(.0,.55,roughness).mul(.75).add(.25)); x.radiance.addAssign(q.rgb.mul(forca).mul(U.refl));
  }
}
