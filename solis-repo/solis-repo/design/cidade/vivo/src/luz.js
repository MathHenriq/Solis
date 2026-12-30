// A luz da vila. O que o Blender calculou vem em partes (o céu de cada clima, as lâmpadas da rua, as de dentro das casas) e aqui elas se
// somam com o peso da hora. O sol direto é ao vivo. Eixos: na página y é a altura; "B" quer dizer o eixo do Blender (z pra cima).
import * as THREE from 'three/webgpu';
import {Fn,vec2,vec3,vec4,float,int,uniform,texture,texture3D,cubeTexture,positionWorld,normalWorld,normalWorldGeometry,cameraPosition,roughness,mix,clamp,max,min,dot,normalize,reflect,select,abs,smoothstep,interleavedGradientNoise,screenCoordinate,sin,cos,pow,log2,cross,fract,length} from 'three/tsl';
export const LUZ={},V={},RUA={x0:-103.4,x1:-46.6,y0:12.95,y1:19.05,yc:16,face:4.39,z:.2};
const u=v=>uniform(v);
// peso de cada parte da luz, e o que a água faz com a rua. Quem mexe neles é o tempo.js
export const U={quadro:u(0),tempo:u(0),dia:u(1),chuva:u(0),noite:u(0),sol:u(1),rua:u(.13),casa:u(.13),aceso:u(0),nevoa:u(0),pinga:u(0),molha:u(0),brilho:u(1),lo:u(.52),hi:u(.60),refl:u(1),espelho:u(1),reforco:u(0)};
export let TC,TN,TL; export const tons=t=>{ TC=vec3(...t.chuva); TN=vec3(...t.noite); TL=vec3(...t.lamp) };
export const DIR=new THREE.Vector3(),corSol=uniform(new THREE.Vector3()),dirSol=uniform(new THREE.Vector3()); export const SOL={cor:[1,1,1],f:15};
export function poeSol(s){ const [az,el,f,c]=s,a=az*Math.PI/180,e=el*Math.PI/180; DIR.set(-Math.cos(a)*Math.cos(e),-Math.sin(e),Math.sin(a)*Math.cos(e)).normalize(); dirSol.value.copy(DIR); const k=new THREE.Color(c); SOL.cor=[k.r,k.g,k.b]; SOL.f=f; corSol.value.set(k.r*f,k.g*f,k.b*f) }
export const cinza=c=>dot(c,vec3(.2126,.7152,.0722)),paraB=p=>vec3(p.x,p.z.negate(),p.y),chia=()=>interleavedGradientNoise(screenCoordinate.xy.add(U.quadro.mul(5.588)));
// ---- cada casa tem a sua chave de luz: nítida lá dentro, misturada na rua. 0 a 6 na fileira de cima, 7 a 11 na de baixo, 12 é o galpão
export const CHAVE={n:Array(13).fill(1)}; const KN=1024,KX0=-127,KX1=-45; let kd,kt;
export function chaves(casas){ kd=new Uint8Array(KN*4); kt=new THREE.DataTexture(kd,KN,1); kt.minFilter=kt.magFilter=THREE.LinearFilter; kt.generateMipmaps=false;
  const de=(s,x)=>x<-103.9?12:casas.findIndex(([q,a,b])=>q===s&&x>=a&&x<b); CHAVE.refaz=()=>{ const F=[new Float32Array(KN),new Float32Array(KN)]; for(let i=0;i<KN;i++){ const x=KX0+(i+.5)/KN*(KX1-KX0); [1,-1].forEach((s,q)=>{ const c=de(s,x); F[q][i]=c<0?-1:CHAVE.n[c] }) } for(const f of F){ let l=0; for(let i=0;i<KN;i++){ if(f[i]<0) f[i]=l; else l=f[i] } }
    const r=Math.round(3.2/(KX1-KX0)*KN); F.forEach((f,q)=>{ let s=0,n=0; for(let i=-r;i<KN;i++){ if(i+r<KN){ s+=f[i+r]; n++ } if(i-r-1>=0){ s-=f[i-r-1]; n-- } if(i>=0){ kd[i*4+q]=Math.round(f[i]*255); kd[i*4+2+q]=Math.round(s/n*255) } } }); kt.needsUpdate=true }; CHAVE.refaz();
  LUZ.chave=pB=>{ const t=texture(kt,vec2(clamp(pB.x.sub(KX0).div(KX1-KX0),.001,.999),.5),0),d=pB.y.sub(RUA.yc),norte=d.greaterThan(0),dentro=abs(d).greaterThan(RUA.face+.05).or(pB.x.lessThan(-103.9)); return select(dentro,select(norte,t.x,t.y),mix(t.w,t.z,clamp(d.div(RUA.face*2).add(.5),0,1))) } }
export const soma=(dia,chuva,noite,rua,casa,cl)=>dia.mul(U.dia).add(TC.mul(chuva.mul(U.chuva))).add(TN.mul(noite.mul(U.noite))).add((cl||TL).mul(rua.mul(U.rua).add(casa.mul(U.casa))));
// ---- sondas: a luz que chega de cada um dos seis lados, numa grade fina na rua e numa larga em volta
export function preparaSondas(G,dados){
  const faz=(a,w,h,d)=>{ const t=new THREE.Data3DTexture(a,w,h,d); t.format=THREE.RGBAFormat; t.type=THREE.HalfFloatType; t.minFilter=t.magFilter=THREE.LinearFilter; t.needsUpdate=true; return t }; let o=0;
  const [A,B]=G.map(g=>{ const [x,y,z]=g.n,n=x*y*z*7,pega=()=>{ const a=faz(new Uint16Array(dados,o,n*4),x,y,z*7); o+=n*8; return a }; return {a:pega(),b:pega(),lo:vec3(...g.lo),hi:vec3(...g.hi),n:vec3(x,y,z)} });
  const lugar=(s,p,k)=>{ const g=clamp(p.sub(s.lo).div(s.hi.sub(s.lo)),0,1).mul(s.n.sub(1)).add(.5); return vec3(g.x.div(s.n.x),g.y.div(s.n.y),g.z.add(float(k).mul(s.n.z)).div(s.n.z.mul(7))) },perto=p=>{ const d=max(A.lo.sub(p),p.sub(A.hi)); return smoothstep(.7,.05,max(d.x,max(d.y,d.z))) };
  LUZ.sonda=(p,k,cl)=>{ const w=perto(p),la=lugar(A,p,k),lb=lugar(B,p,k),a=mix(texture3D(B.a,lb,int(0)),texture3D(A.a,la,int(0)),w),b=mix(texture3D(B.b,lb,int(0)),texture3D(A.b,la,int(0)),w); return max(soma(a.rgb,a.w,b.x,b.y,b.z.mul(cl||1)),0) };
  LUZ.cubo=(p,n,cl)=>{ const q=n.mul(n); return LUZ.sonda(p,select(n.x.greaterThan(0),0,1),cl).mul(q.x).add(LUZ.sonda(p,select(n.y.greaterThan(0),2,3),cl).mul(q.y)).add(LUZ.sonda(p,select(n.z.greaterThan(0),4,5),cl).mul(q.z)) };
  LUZ.media=(p,cl)=>LUZ.sonda(p,6,cl);
}
// ---- reflexos: três fotos em volta (rua de lá, rua de cá, jardim), tiradas pela própria página e refeitas quando o clima muda
const RC=512,NIV=Math.log2(RC);
export function preparaReflexos(R,cena){
  const novo=()=>{ const t=new THREE.WebGLCubeRenderTarget(RC,{type:THREE.HalfFloatType,generateMipmaps:true,minFilter:THREE.LinearMipmapLinearFilter,magFilter:THREE.LinearFilter,depthBuffer:true}); t.isCubeRenderTarget=true; return t },Z=[[-88,2.1,-16],[-63,2.1,-16],[-75.8,2.0,-6.6]].map(p=>({p,rt:novo(),c:null})); let sobra=novo();
  for(const z of Z){ z.c=new THREE.CubeCamera(.08,420,z.rt); z.c.position.set(...z.p); z.c.updateMatrixWorld(); z.no=cubeTexture(z.rt.texture,vec3(0,1,0),float(0)) }
  const lo=vec3(-101.2,.2,-20.4),hi=vec3(-46.2,13.5,-11.6),pega=(z,d,l)=>z.no.sample(d).level(l).rgb;
  LUZ.reflexo=Fn(([p,r,rug])=>{ const al=rug.mul(rug).toVar(),g=chia().toVar(),d0=normalize(r).toVar(),h=chia().mul(37.7).fract().sub(.5),tg=normalize(cross(d0,select(abs(d0.y).lessThan(.9),vec3(0,1,0),vec3(1,0,0)))),d=normalize(d0.add(tg.mul(g.sub(.5).mul(al).mul(.9))).add(cross(d0,tg).mul(h.mul(al).mul(.9)))).toVar();
    const na=p.z.greaterThan(-20.6).and(p.z.lessThan(-11.4)).and(p.x.lessThan(-46)),leste=p.x.add(g.sub(.5).mul(6)).greaterThan(-75.5),dd=select(abs(d).lessThan(1e-4),vec3(1e-4),d),q=max(hi.sub(p).div(dd),lo.sub(p).div(dd)),t=max(min(q.x,min(q.y,q.z)),.05),c=select(leste,vec3(...Z[1].p),vec3(...Z[0].p)),v=select(na,normalize(mix(normalize(p.add(d.mul(t)).sub(c)),d,al.mul(.5))),d).toVar(),l=clamp(log2(max(al.mul(2.2*RC/1.5708),1)).sub(1),0,NIV-1).toVar();
    const s=select(na,select(leste,pega(Z[1],v,l),pega(Z[0],v,l)),pega(Z[2],v,l)),m=select(na,select(leste,pega(Z[1],d,NIV-1.5),pega(Z[0],d,NIV-1.5)),pega(Z[2],d,NIV-1.5)); return vec4(s,cinza(m)) });
  let fila=[]; const F={pede(voltas=1){ fila=[]; for(let v=0;v<voltas;v++) for(let z=0;z<3;z++) for(let f=0;f<6;f++) fila.push([z,f]) },get falta(){ return fila.length },
    // uma face por vez, na folha reserva; quando as seis ficam prontas, troca
    passo(some,volta){ if(!fila.length) return false; const [z,f]=fila.shift(),Q=Z[z]; if(Q.c.coordinateSystem!==R.coordinateSystem){ Q.c.coordinateSystem=R.coordinateSystem; Q.c.updateCoordinateSystem(); Q.c.updateMatrixWorld() } some(); U.reforco.value=.2; sobra.texture.generateMipmaps=f===5; const cam=Q.c.children[f]; R.setRenderTarget(sobra,f); R.render(cena,cam); R.setRenderTarget(null); U.reforco.value=0; volta(); if(f===5){ const t=Q.rt; Q.rt=sobra; Q.no.value=sobra.texture; sobra=t } return true } }; return F }
// ---- o sol: um mapa pra rua e um largo pro jardim e a trilha, feitos uma vez
export function preparaSol(R,cena){
  const gl=R.coordinateSystem===THREE.WebGLCoordinateSystem,mapas=[[[-104.5,-45.5],[-.2,15.5],[-24.5,-3.8],.022],[[-104,14],[-1.6,22],[-30,22],.05]].map(([X,Y,Z,raio])=>{ const N=4096,c=new THREE.OrthographicCamera(-1,1,1,-1,.1,300),a=new THREE.Vector3((X[0]+X[1])/2,2,(Z[0]+Z[1])/2); c.position.copy(a).addScaledVector(DIR,-150); c.up.set(1,0,0); c.lookAt(a); c.updateMatrixWorld(); const B=new THREE.Box3(); for(const x of X) for(const y of Y) for(const z of Z) B.expandByPoint(new THREE.Vector3(x,y,z).applyMatrix4(c.matrixWorldInverse)); c.left=B.min.x;c.right=B.max.x;c.bottom=B.min.y;c.top=B.max.y;c.near=30;c.far=-B.min.z+.5;c.coordinateSystem=R.coordinateSystem;c.updateProjectionMatrix();
    const rt=new THREE.RenderTarget(N,N,{depthBuffer:true}),d=new THREE.DepthTexture(N,N); d.type=THREE.FloatType; d.compareFunction=THREE.LessEqualCompare; d.minFilter=d.magFilter=THREE.LinearFilter; rt.depthTexture=d; return {c,rt,d,m:uniform(new THREE.Matrix4()),raio:vec2(raio/(B.max.x-B.min.x),raio/(B.max.y-B.min.y)),tx:Math.max(B.max.x-B.min.x,B.max.y-B.min.y)/N,fundo:c.far-c.near} });
  LUZ.desenhaSol=()=>{ const vis=[]; cena.traverse(o=>{ if(o.isMesh){ vis.push([o,o.visible,o.material]); const s=o.userData.sombra; o.visible=!!s; if(s) o.material=s } }); for(const q of mapas){ q.m.value.multiplyMatrices(q.c.projectionMatrix,q.c.matrixWorldInverse); R.setRenderTarget(q.rt); R.render(cena,q.c) } R.setRenderTarget(null); vis.forEach(([o,v,m])=>{o.visible=v;o.material=m}) };
  const coord=(q,p)=>{ const v=q.m.mul(vec4(p,1)).xyz; return vec3(v.x.mul(.5).add(.5),v.y.mul(-.5).add(.5),gl?v.z.mul(.5).add(.5):v.z) },cmp=(q,xy,z)=>texture(q.d,xy).compare(z),[A,B]=mapas,rua=p=>p.x.lessThan(-45.9).and(p.x.greaterThan(-104.2)).and(p.z.greaterThan(-24.2)).and(p.z.lessThan(-4.2)).and(p.y.lessThan(15)),den=c=>max(c.x.sub(.5).abs(),c.y.sub(.5).abs()).lessThan(.499);
  LUZ.solVolta=p=>{ const a=coord(A,p),b=coord(B,p); return select(rua(p),cmp(A,a.xy,a.z.sub(.03/A.fundo)),select(den(b),cmp(B,b.xy,b.z.sub(.06/B.fundo)),1)).mul(U.sol) };
  LUZ.solPe=Fn(([p,n])=>{ const r0=rua(p),a=coord(A,p.add(n.mul(.052))).toVar(),b=coord(B,p.add(n.mul(.10))).toVar(); a.z.subAssign(.022/A.fundo); b.z.subAssign(.04/B.fundo); const g=chia().mul(6.2832).toVar(); let s=float(0); for(let i=0;i<8;i++){ const r=Math.sqrt((i+.5)/8),w=g.add(i*2.39996),o=vec2(cos(w),sin(w)).mul(r); s=s.add(select(r0,cmp(A,a.xy.add(o.mul(A.raio)),a.z),cmp(B,b.xy.add(o.mul(B.raio)),b.z))) } return select(r0.or(den(b)),s.div(8),1).mul(smoothstep(0,.06,dot(n,dirSol).negate())).mul(U.sol) });
}
// ---- superfície: a luz calculada em cada ponto, modulada pelo relevo, mais o reflexo em volta; no chão molhado, o espelho de verdade
export class Assada extends THREE.LightingNode{
  static get type(){return 'Assada'}
  constructor(luz,op={}){super(); this.luz=luz; this.op=op}
  setup(b){
    const x=b.context,p=positionWorld,ng=normalWorldGeometry,pB=paraB(p).add(paraB(ng).mul(.14)); let mod=float(1);
    if(!this.op.liso){ const g=cinza(LUZ.cubo(pB,paraB(ng))),n=cinza(LUZ.cubo(pB,paraB(normalWorld))); mod=clamp(n.add(.004).div(g.add(.004)),.35,2.2) }
    x.iblIrradiance.addAssign(max(this.luz,0).mul(mod).mul(Math.PI)); if(this.op.fosco) return;
    const v=normalize(cameraPosition.sub(p)),r=reflect(v.negate(),normalWorld),rr=normalize(mix(r,normalWorld,pow(roughness,4))),q=LUZ.reflexo(p.add(ng.mul(.03)),rr,roughness).toVar(),oc=clamp(cinza(this.luz).add(.01).div(q.w.add(.01)),0,1.35); let s=q.rgb.mul(mix(float(1),oc,smoothstep(.0,.55,roughness).mul(.75).add(.25)));
    // de raspão, o que sobra da própria parede (cano, toldo, vaso) tapa o reflexo: sem isso a peça escura fica branca de lado
    if(!this.op.espelho) s=s.mul(mix(float(.30),float(1),smoothstep(0,.5,dot(rr,ng)))); if(this.op.espelho) s=LUZ.espelho(p,rr,roughness,s); x.radiance.addAssign(s.mul(U.refl)) }
}
