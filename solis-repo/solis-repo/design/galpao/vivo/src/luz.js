// A luz do galpão: o que foi calculado no Blender (por vértice, em sondas e em reflexos) + o sol ao vivo.
import * as THREE from 'three/webgpu';
import {Fn,If,uniformArray,vec2,vec3,vec4,float,int,uniform,texture,texture3D,attribute,varying,positionWorld,normalWorld,normalWorldGeometry,cameraPosition,roughness,mix,clamp,max,min,dot,normalize,reflect,select,abs,sqrt,smoothstep,interleavedGradientNoise,screenCoordinate,Loop,step,atan,asin,sin,cos,pow,isolate} from 'three/tsl';
export const LUZ={};
export const U={quadro:uniform(0),tempo:uniform(0),solE:uniform(1),amb:uniform(1),refl:uniform(1),esfera:uniform(1),nucleo:uniform(1)};              // esfera: quanto a luz do Solis está acima (ou abaixo) da calculada, que é 1
export const COR_ESFERA=vec3(1.90,.817,.158);
export const cinza=c=>dot(c,vec3(.2126,.7152,.0722));
export const paraB=p=>vec3(p.x,p.z.negate(),p.y);                      // coordenada do Blender (z pra cima)
export function preparaSondas(j,dados){
  const [nx,ny,nz]=j.n,t=new THREE.Data3DTexture(new Uint16Array(dados),nx,ny,nz*7); t.format=THREE.RGBAFormat; t.type=THREE.HalfFloatType; t.minFilter=t.magFilter=THREE.LinearFilter; t.needsUpdate=true;
  const lo=vec3(...j.lo),hi=vec3(...j.hi),n=vec3(nx,ny,nz);
  LUZ.sonda=(pB,k)=>{ const g=clamp(pB.sub(lo).div(hi.sub(lo)),0,1).mul(n.sub(1)).add(.5); const x=texture3D(t,vec3(g.x.div(nx),g.y.div(ny),g.z.add(float(k).mul(nz)).div(nz*7)),int(0)); return max(x.rgb.add(COR_ESFERA.mul(x.a.mul(U.esfera.sub(1)))),0) };
  LUZ.cubo=(pB,nB)=>{ const q=nB.mul(nB); return LUZ.sonda(pB,select(nB.x.greaterThan(0),0,1)).mul(q.x).add(LUZ.sonda(pB,select(nB.y.greaterThan(0),2,3)).mul(q.y)).add(LUZ.sonda(pB,select(nB.z.greaterThan(0),4,5)).mul(q.z)) };
  LUZ.media=pB=>LUZ.sonda(pB,6);
  // de onde vem mais luz num ponto (conta na CPU, uma vez por corpo por quadro)
  const D=new Uint16Array(dados),h=THREE.DataUtils.fromHalfFloat,lum=(i,j,k,f)=>{ const o=(((f*nz+k)*ny+j)*nx+i)*4; return h(D[o])*.2126+h(D[o+1])*.7152+h(D[o+2])*.0722 };
  LUZ.lado=(p,o)=>{ const q=[p.x,-p.z,p.y].map((v,a)=>Math.max(0,Math.min(j.n[a]-1,Math.round((v-j.lo[a])/(j.hi[a]-j.lo[a])*(j.n[a]-1))))),L=[0,1,2,3,4,5].map(f=>lum(...q,f)),x=L[0]-L[1],y=L[2]-L[3],z=L[4]-L[5],m=Math.hypot(x,y,z)||1,t=L.reduce((a,b)=>a+b)||1; o.set(x/m,z/m,-y/m,Math.min(.62,m/t*1.15)) };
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
// ---- sol: um mapa de sombra feito uma vez pro prédio, e outro, refeito a cada quadro, só com quem se mexe
export function preparaSol(renderer,cena,dir,malhas){
  const c=new THREE.OrthographicCamera(-1,1,1,-1,.1,140),alvo=new THREE.Vector3(0,2.6,-8); c.position.copy(alvo).addScaledVector(dir,-90); c.lookAt(alvo); c.updateMatrixWorld();
  const B=new THREE.Box3(); for(const x of [-5.7,5.7]) for(const y of [-.1,8]) for(const z of [-17.4,1.2]) B.expandByPoint(new THREE.Vector3(x,y,z).applyMatrix4(c.matrixWorldInverse)); c.left=B.min.x;c.right=B.max.x;c.bottom=B.min.y;c.top=B.max.y;c.far=-B.min.z+.5; c.updateProjectionMatrix();
  const N=4096,rt=new THREE.RenderTarget(N,N,{depthBuffer:true}); const d=new THREE.DepthTexture(N,N); d.type=THREE.FloatType; d.compareFunction=THREE.LessEqualCompare; d.minFilter=d.magFilter=THREE.LinearFilter; rt.depthTexture=d; const N2=2048,rt2=new THREE.RenderTarget(N2,N2,{depthBuffer:true}),dv=d.clone(); dv.image={width:N2,height:N2}; rt2.depthTexture=dv; LUZ.vultos=new THREE.Scene(); LUZ.vultos.matrixWorldAutoUpdate=false; LUZ.desenhaVultos=()=>{ renderer.setRenderTarget(rt2); renderer.render(LUZ.vultos,c); renderer.setRenderTarget(null) };
  const M=uniform(new THREE.Matrix4()),gl=renderer.coordinateSystem===THREE.WebGLCoordinateSystem,tex=(B.max.x-B.min.x)/N;
  LUZ.desenhaSol=async()=>{ const vis=[]; cena.traverse(o=>{ if(o.isMesh){ vis.push([o,o.visible,o.material]); const s=o.userData.sombra; o.visible=o.visible&&!!s; if(s) o.material=s } }); renderer.setRenderTarget(rt); renderer.render(cena,c); renderer.setRenderTarget(null); vis.forEach(([o,v,m])=>{o.visible=v;o.material=m}); M.value.multiplyMatrices(c.projectionMatrix,c.matrixWorldInverse) };
  const coord=p=>{ const q=M.mul(vec4(p,1)).xyz; return vec3(q.x.mul(.5).add(.5),q.y.mul(-.5).add(.5),gl?q.z.mul(.5).add(.5):q.z) };
  const cmp=(q,o)=>texture(d,o?q.xy.add(o):q.xy).compare(q.z),viv=(q,o)=>texture(dv,o?q.xy.add(o):q.xy).compare(q.z);
  LUZ.solVolta=p=>{const q=coord(p); return cmp(vec3(q.xy,q.z.sub(.0002))).mul(viv(q))};
  LUZ.solPe=Fn(([p])=>{ const q=coord(p.add(normalWorldGeometry.mul(.012))).toVar(); q.z.subAssign(.00012); const g=interleavedGradientNoise(screenCoordinate.xy.add(U.quadro.mul(5.588))).mul(6.2832).toVar(),raio=.024/(tex*N); let s=float(0); for(let i=0;i<8;i++){ const r=Math.sqrt((i+.5)/8)*raio,a=g.add(i*2.39996); const o=vec2(cos(a).mul(r),sin(a).mul(r)); s=s.add(cmp(q,o).mul(viv(q,o))) } const f=q.xy.sub(.5).abs(),ok=max(f.x,f.y).lessThan(.5); return select(ok,s.div(8),1) });
}
// ---- quem está de pé tapa a luz em volta: oito esferas por corpo, com sombra macia do lado de onde vem mais luz
export function preparaVultos(n){
  const B=Array.from({length:n*8},()=>new THREE.Vector4(0,-9,0,.01)),C=Array.from({length:n},()=>new THREE.Vector4(0,-9,0,0)),bo=uniformArray(B,'vec4'),ce=uniformArray(C,'vec4'),dm=uniformArray(Array.from({length:n},()=>new THREE.Vector4(0,1,0,0)),'vec4'); LUZ.bolas=B; LUZ.centros=C; LUZ.lados=dm.array;
  LUZ.tapa=Fn(([p_,n_,r_,g_])=>{ const p=vec3(0).toVar(),nn=vec3(0).toVar(),r=vec3(0).toVar(),rug=float(0).toVar(); p.assign(p_); nn.assign(n_); r.assign(r_); rug.assign(g_); /* fora do If: o que nasce dentro dele não vale do lado de fora */ const a=float(1).toVar(),f=float(1).toVar(); a.assign(1); f.assign(1); for(let k=0;k<n;k++){ const c=ce.element(k),d0=p.sub(c.xyz); If(dot(d0,d0).lessThan(5.8),()=>{ const L=dm.element(k),abre=rug.mul(.85).add(.05),dir=float(0).toVar(),es=float(0).toVar(); for(let i=0;i<8;i++){ const s=bo.element(k*8+i),v=s.xyz.sub(p).toVar(),d2=max(dot(v,v),1e-4).toVar(),R=s.w; const cs=dot(nn,v).div(sqrt(d2)),so=clamp(R.mul(R).div(d2),0,1); a.mulAssign(float(1).sub(clamp(cs.mul(.8).add(.2),0,1).mul(so).mul(.62)));
      const t=max(dot(v,L.xyz),0),h=sqrt(max(d2.sub(t.mul(t)),1e-6)),pe=t.mul(.46).add(R.mul(.45)); dir.assign(max(dir,smoothstep(R.sub(pe),R.add(pe),h).oneMinus().mul(smoothstep(0,.04,t)).mul(clamp(R.mul(1.7).div(t.mul(.46).add(R)),0,1)))); const tr=max(dot(v,r),0),hr=sqrt(max(d2.sub(tr.mul(tr)),1e-6)),pr=tr.mul(abre).add(.012); es.assign(max(es,smoothstep(R.sub(pr),R.add(pr),hr).oneMinus().mul(step(.01,tr)).mul(clamp(R.mul(1.6).div(tr.mul(abre).add(R)),0,1)))) }
      a.mulAssign(float(1).sub(dir.mul(L.w))); f.mulAssign(float(1).sub(es.mul(.86))) }) } return vec2(a,f) }) }
// quem se mexe não tem luz calculada em cada ponto: pega das sondas da sala, no lugar onde está
export class Viva extends THREE.LightingNode{
  static get type(){return 'Viva'}
  constructor(ao){super(); this.ao=ao}
  setup(b){ const x=b.context,p=positionWorld,n=normalWorld,ao=clamp(this.ao,0,1),pB=paraB(p).add(paraB(n).mul(.10)); const E=LUZ.cubo(pB,paraB(n)).mul(ao.mul(ao.mul(.25).add(.75))).mul(U.amb).toVar(); x.iblIrradiance.addAssign(E.mul(Math.PI));
    const v=normalize(cameraPosition.sub(p)),r=reflect(v.negate(),n),rr=normalize(mix(r,n,pow(roughness,4))),q=LUZ.reflexo(p,rr,roughness).toVar(),oc=clamp(cinza(E).add(.01).div(q.w.add(.01)),0,1.35); x.radiance.addAssign(q.rgb.mul(mix(float(1),oc,smoothstep(.0,.55,roughness).mul(.7).add(.3))).mul(smoothstep(.0,.55,ao)).mul(U.refl)) }
}
export class Assada extends THREE.LightingNode{
  static get type(){return 'Assada'}
  constructor(luz,esf){super(); this.luz=luz; this.esf=esf}
  setup(b){
    const x=b.context,p=positionWorld,pB=paraB(p).add(paraB(normalWorldGeometry).mul(.14));
    const g=cinza(LUZ.cubo(pB,paraB(normalWorldGeometry))),n=cinza(LUZ.cubo(pB,paraB(normalWorld))),mod=clamp(n.add(.004).div(g.add(.004)),.35,2.2);
    const v=normalize(cameraPosition.sub(p)),r=reflect(v.negate(),normalWorld),rr=normalize(mix(r,normalWorld,pow(roughness,4))),tp=LUZ.tapa(p,normalWorldGeometry,rr,roughness).toVar(),luz=max(this.luz.add(COR_ESFERA.mul(this.esf.mul(U.esfera.sub(1)))),0).toVar(); const E=luz.mul(mod).mul(U.amb).mul(tp.x).toVar(); x.iblIrradiance.addAssign(E.mul(Math.PI));
    const q=LUZ.reflexo(p,rr,roughness).toVar();
    const oc=clamp(cinza(luz).add(.01).div(q.w.add(.01)),0,1.35),forca=mix(float(1),oc,smoothstep(.0,.55,roughness).mul(.75).add(.25)); x.radiance.addAssign(q.rgb.mul(forca).mul(tp.y).mul(U.refl));
  }
}
