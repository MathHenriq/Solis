// Um material por superfície, com as mesmas contas do Blender: cor × variação × manchas, aspereza e relevo escaneados.
import * as THREE from 'three/webgpu';
import {Fn,attribute,varying,uv,uniform,uniformArray,vec2,vec3,vec4,float,int,texture,normalMap,mix,clamp,max,min,abs,positionWorld,positionLocal,normalWorldGeometry,normalWorld,normalLocal,normalGeometry,cameraPosition,normalize,reflect,dot,smoothstep,step,pow,sin,cos,fract,length,select,faceDirection,transformNormalToView,cross,positionGeometry} from 'three/tsl';
import {LUZ,U,Assada,paraB,corSol,dirSol,COR_FOGO,cinza} from './luz.js';
export let RUIDO; export const CAD={n:uniformArray(Array(12).fill(0),'float')};
export function ruido(){ // fbm que se repete, pra manchas largas
  const n=256,a=new Float32Array(n*n); let s=7; const rnd=()=>(s=(s*16807)%2147483647)/2147483647; let mn=9,mx=-9;
  for(let o=0,f=4,p=1;o<6;o++,f*=2,p*=.55){ const g=Float32Array.from({length:f*f},rnd); for(let y=0;y<n;y++) for(let x=0;x<n;x++){ const u=x/n*f,v=y/n*f,i=u|0,j=v|0,k=t=>t*t*(3-2*t),fu=k(u-i),fv=k(v-j),G=(a,b)=>g[(b%f)*f+a%f]; a[y*n+x]+=p*((G(i,j)*(1-fu)+G(i+1,j)*fu)*(1-fv)+(G(i,j+1)*(1-fu)+G(i+1,j+1)*fu)*fv) } }
  for(const v of a){mn=Math.min(mn,v);mx=Math.max(mx,v)} const d=new Uint8Array(n*n*4); for(let i=0;i<n*n;i++){ const v=(a[i]-mn)/(mx-mn)*255,w=(a[((i/n|0)*n+(i%n+97)%n+n*61)%(n*n)]-mn)/(mx-mn)*255; d[i*4]=v; d[i*4+1]=w; d[i*4+2]=v; d[i*4+3]=255 }
  const t=new THREE.DataTexture(d,n,n); t.wrapS=t.wrapT=THREE.RepeatWrapping; t.minFilter=THREE.LinearMipmapLinearFilter; t.magFilter=THREE.LinearFilter; t.generateMipmaps=true; t.needsUpdate=true; RUIDO=t }
const fresnel=(n,v,f0=.04)=>pow(clamp(dot(n,v),0,1).oneMinus(),5).mul(1-f0).add(f0);
// quem deixa a luz passar: o céu e o sol que batem do outro lado
const passa=(cor,k)=>{ const n=normalWorld,p=positionWorld; return cor.mul(k).mul(LUZ.cubo(paraB(p).sub(paraB(n).mul(.10)),paraB(n).negate()).add(corSol.div(Math.PI).mul(LUZ.solPe(p,n.negate())).mul(max(dot(n,dirSol),0)))) };
export function material(j,tex,A,papel){
  const m=j.m,nome=j.n,fora=nome.includes('~fora'),a=attribute('luz','vec4'),h=attribute('luz2','vec4'),y=a.w.mul(a.w).mul(A.lmax),lr=h.x.mul(3),lb=h.y,lampC=vec3(lr,max(float(1).sub(lr.mul(.2126)).sub(lb.mul(.0722)).div(.7152),0),lb).mul(y),luz=varying(a.xyz.mul(a.xyz).mul(A.dmax).mul(U.dia).add(lampC.mul(U.lamp)).add(COR_FOGO.mul(brasido(pow(h.z,4).mul(A.fmax))).mul(U.fogo))),sorte=varying(h.w),t=uv(),T=vec2(t.x,t.y.oneMinus()),amostra=n=>texture(tex(n),T); let r;
  const cad=nome.includes('~cad'),some=()=>{ const e=attribute('ext','vec4'),q=e.x.mul(255).add(.5).floor().sub(1),i=e.y.mul(255).add(.5).floor(),n=CAD.n.element(int(q)); return select(i.lessThan(n),positionLocal,vec3(-1.72,.3,-6.95)) };
  if(m.emite&&m.cor&&m.cor[0]===0||m.emite&&!m.map&&!m.rough||nome.includes('flame')){ r=new THREE.MeshBasicNodeMaterial(); const q=texture(RUIDO,vec2(U.tempo.mul(.17),positionWorld.x.mul(3).add(positionWorld.z))).r; r.colorNode=vec3(...m.emite).mul(nome.startsWith('lampada')?U.lamp:q.mul(.5).add(.7)); return {r,sombra:'x'} }
  if(m.vidro||m.alfa==='vidro'){                                       // vidro: o reflexo e uma sujeira leve
    r=new THREE.MeshBasicNodeMaterial({transparent:true,depthWrite:false,side:THREE.DoubleSide}); const v=normalize(cameraPosition.sub(positionWorld)),n0=select(dot(normalWorldGeometry,v).lessThan(0),normalWorldGeometry.negate(),normalWorldGeometry),o=texture(RUIDO,positionWorld.xy.add(positionWorld.zx).mul(.42)).r.sub(.5),n=normalize(n0.add(vec3(o,o.mul(.7),o.mul(-.8)).mul(.035))),f=fresnel(n,v),jan=nome.startsWith('vidro'),s=jan?clamp(texture(RUIDO,positionWorld.xy.mul(.4)).r.mul(.85).sub(.38).div(.38),0,1).mul(.045):float(.04),E=LUZ.media(paraB(positionWorld.add(v.mul(.12)))); r.colorNode=LUZ.reflexo(positionWorld.add(v.mul(.10)),reflect(v.negate(),n),float(.02)).rgb.mul(f).add(E.mul(s)).div(f.add(s)); r.opacityNode=f.add(s); return {r,sombra:null} }
  if(m.terreno) return chao(j,tex,luz,fora);
  let cor=m.cor?vec3(...m.cor):vec3(1),alfa=null,emi=null; const pB=paraB(positionWorld);
  if(m.papel!==undefined){ const c=papel[m.papel]; cor=texture(c,T).rgb }
  if(m.map){ const c=amostra(m.map); cor=cor.mul(c.rgb); if(m.alfa) alfa=c.a }
  if(m.musgo){ const e=attribute('ext','vec4').x,z=texture(RUIDO,pB.xy.mul(.27).add(pB.zz.mul(.19))).r.mul(.62).add(texture(RUIDO,pB.xy.mul(1.3).add(pB.zz.mul(.7))).r.mul(.38)); cor=mix(cor,texture(tex(m.musgo),t.mul(.8)).rgb,smoothstep(.55,.72,varying(e).mul(.20).add(z)).mul(.92)) }
  if(m.anel){ const q=t.sub(1),d=texture(RUIDO,q.mul(1.9)).r.sub(.5),w=sin(length(q).mul(26*20).add(d.mul(5))).mul(.5).add(.5); cor=mix(vec3(...m.cor),vec3(...m.cor2),w).mul(texture(RUIDO,q.mul(2.3)).r.mul(.85).add(.40)) }
  let man=null; if(m.liso){ man=texture(RUIDO,t.mul(.37)).r; cor=cor.mul(mix(float(.55),float(1.35),clamp(man.sub(.2).div(.6),0,1))) }
  if(m.mac){ const z=texture(RUIDO,pB.xz.add(pB.yy.mul(.61)).mul(.045)).r; cor=cor.mul(mix(float(1-m.mac),float(1+m.mac),clamp(z.sub(.25).div(.5),0,1))) }
  if(m.var) cor=cor.mul(mix(float(1-m.var*.7),float(1+m.var*.5),sorte));
  if(fora){ r=new THREE.MeshBasicNodeMaterial(); r.colorNode=cor.mul(luz); return {r,sombra:null} }
  r=new THREE.MeshStandardNodeMaterial(); const amb=m.arm?amostra(m.arm):null;
  r.roughnessNode=clamp(amb?amb.g:man?float(m.rough??.8).add(man.sub(.5).mul(.3)):float(m.rough??1),.045,1); r.metalnessNode=amb?amb.b:float(m.metal??0); if(m.nor) r.normalNode=normalMap(amostra(m.nor));
  if(m.passa){ emi=passa(vec3(...m.passa),m.k); r.side=THREE.DoubleSide; cor=cor.mul(1-m.k); if(m.dentro) emi=emi.add(vec3(...m.dentro).mul(U.lamp)) }
  if(m.folha){ emi=passa(cor.mul(vec3(1.5,1.6,.8)),m.k); r.side=THREE.DoubleSide; cor=cor.mul(1-m.k) }
  if(m.brasa){ const q=pB.mul(9/4),z=texture(RUIDO,q.xy.add(q.zz.mul(.73))).r.add(texture(RUIDO,q.yz.mul(2.7).add(U.tempo.mul(.02))).r.sub(.5).mul(.3)); emi=vec3(1,.13,.012).mul(smoothstep(.50,.72,z).mul(14)).mul(pow(texture(RUIDO,q.xy.mul(4.3).add(q.zz.mul(2.1))).r.mul(1.75),3).add(.06)).mul(U.fogo).mul(U.lar.mul(.93).oneMinus()) }
  r.colorNode=cor; if(emi) r.emissiveNode=emi; if(cad) r.positionNode=some(); if(m.alfa==='corte'){ r.opacityNode=alfa; r.alphaTest=.42; r.side=THREE.DoubleSide }
  const no=new Assada(luz,{liso:!m.nor}); r.setupEnvironment=()=>no; let s='x'; if(cad){ s=new THREE.MeshBasicNodeMaterial(); s.positionNode=some() } return {r,sombra:s};
}
// de cara com o fogo o olho fecha: o que está mais claro cede, em vez de virar uma mancha branca (U.lar: 0 longe, 1 em frente)
const brasido=f=>f.div(f.mul(U.lar.mul(.45)).add(1));
// a luz foi calculada sem o lago: no que está embaixo dele falta descontar o que a água reflete e engole, na ida e na volta
const fundo=c=>c.mul(mix(vec3(1),vec3(.34,.47,.42),smoothstep(0,.05,float(-.95).sub(positionWorld.y))));
// o terreno mistura quatro chãos: mata, trilha, seixo da beira e folha seca; debaixo d'água a cor some com a fundura
function chao(j,tex,luz,fora){
  const m=j.m,x=varying(attribute('ext','vec4')),p=paraB(positionWorld),nz=texture(RUIDO,p.xy.mul(.8)).r.mul(.7).add(texture(RUIDO,p.xy.mul(3.1)).g.mul(.3)),T=i=>{ const q=p.xy.div(m.uvs[i]); return vec2(q.x,q.y.oneMinus()) }; let c=null,n=null; for(let i=0;i<4;i++){ const d=texture(tex(m.t[i][0]),T(i)).rgb,q=fora?null:texture(tex(m.t[i][1]),T(i)).rgb; if(!i){ c=d; n=q; continue } const k=smoothstep(.15,.45,x[['','x','y','z'][i]].mul(1.7).add(nz.sub(.85))); c=mix(c,d,k); if(q) n=mix(n,q,k) }
  c=mix(vec3(.010,.017,.013),c,x.w); if(fora){ const r=new THREE.MeshBasicNodeMaterial(),g=texture(RUIDO,p.xy.mul(vec2(.085,.085))).r.mul(.6).add(texture(RUIDO,p.xy.mul(.31)).g.mul(.4)); r.colorNode=c.mul(luz).mul(mix(vec3(.46,.50,.56),vec3(1.12,1.10,1.04),smoothstep(.40,.68,g))); return {r,sombra:null} }                                             // de longe, o sol entre os troncos em manchas
  const r=new THREE.MeshStandardNodeMaterial(); r.colorNode=fundo(c); r.roughnessNode=float(.92); r.normalNode=normalMap(n); const no=new Assada(luz,{fosco:1}); r.setupEnvironment=()=>no; return {r,sombra:'x'} }
export const giraQ=(q,v)=>v.add(cross(q.xyz,cross(q.xyz,v).add(v.mul(q.w))).mul(2));
/** planta em muitas cópias. a: iA = lugar e tamanho, iQ = giro, iE/iF = luz de cima e de lado (na árvore, em três alturas) */
export function planta(j,tex,a,{arvore,altura,vento}){
  const m=j.m,A=a.iA,Q=a.iQ,t=uv(),T=vec2(t.x,t.y.oneMinus()),alt=positionGeometry.y.div(altura),L=giraQ(Q,positionGeometry.mul(A.w)),fase=A.x.mul(.55).add(A.z.mul(.38)),s=U.tempo;
  const b=arvore?sin(s.mul(.8).add(fase)).mul(.0016*altura).mul(alt.mul(alt)).add(m.folha?sin(s.mul(2.3).add(L.x.mul(3)).add(L.y.mul(2))).mul(.008):0):vento?sin(s.mul(1.25).add(fase)).add(sin(s.mul(2.9).add(fase.mul(3.1))).mul(.35)).mul(vento).mul(alt.mul(alt)).mul(A.w):float(0);
  const lugar=A.xyz.add(L).add(vec3(b,0,b.mul(.6))),r=new THREE.MeshBasicNodeMaterial({side:m.folha?THREE.DoubleSide:THREE.FrontSide}); r.positionNode=lugar;
  let Et,Ef; if(arvore){ const k=clamp(alt.sub(.22).div(.33),0,1),q=clamp(alt.sub(.55).div(.37),0,1); Et=varying(mix(mix(a.iE,a.iE1,k),a.iE2,q)); Ef=varying(mix(mix(a.iF,a.iF1,k),a.iF2,q)) } else { Et=varying(a.iE); Ef=varying(a.iF) }
  const luz=e=>e.rgb.mul(U.dia).add(vec3(1.6,.9,.35).mul(e.w.mul(U.lamp))),n=normalize(varying(giraQ(Q,normalGeometry))).mul(faceDirection).toVar(),ao=arvore?(m.folha?varying(smoothstep(.0,.22,length(positionGeometry.xz).div(altura)).mul(.52).add(.26)):float(.5)):vento?varying(smoothstep(-.05,.95,alt).mul(.70).add(.14)):float(1),solE=vento&&!arvore?varying(smoothstep(.02,.70,alt).mul(.85).add(.10)):float(1),sorte=varying(fract(A.x.mul(7.13).add(A.z.mul(3.71))).mul(.36).add(.82));
  const foto=m.map?texture(tex(m.map),T):null; let cor=foto?foto.rgb:vec3(.5); if(!m.folha&&!arvore) cor=fundo(cor); if(m.cor) cor=cor.mul(vec3(...m.cor)); if(/grass/.test(m.map)){ const y=cinza(cor); cor=cor.mul(min(float(1),float(+j.n.split('|')[2]?.13:.24).div(y.add(.001)))) }                                      // a espiga clara, alargada no peso leve, viraria um risco branco
  if(m.folha) cor=cor.mul(sorte); if(m.folha&&!arvore) cor=cor.mul(varying(texture(RUIDO,A.xz.mul(.07)).r.mul(.7).add(.65))); cor=cor.toVar();
  const k=m.k||0,up=n.y.mul(.5).add(.5),ee=luz(Et).toVar(),ef=luz(Ef).toVar(),E=mix(ef,ee,up).mul(ao),S=corSol.div(Math.PI).mul(LUZ.solVolta(positionWorld)).mul(solE).toVar(),nl=dot(n,dirSol).toVar(),v=normalize(cameraPosition.sub(positionWorld)),h=normalize(v.sub(dirSol));
  let c=cor.mul(1-k).mul(E.add(S.mul(max(nl.negate(),0)))).add(S.mul(pow(clamp(dot(n,h),0,1),m.folha?22:40)).mul(m.folha?.055:.04)).add(E.mul(.012)); if(k) c=c.add(cor.mul(vec3(1.5,1.6,.8)).mul(k).mul(mix(ee,ef,up).mul(ao).add(S.mul(max(nl,0)))));
  r.colorNode=c; if(m.alfa==='corte'){ r.opacityNode=foto.a; r.alphaTest=.45 } const s_=new THREE.MeshBasicNodeMaterial({side:THREE.DoubleSide}); s_.positionNode=lugar; const pre=new THREE.MeshBasicNodeMaterial({side:r.side,colorWrite:false,polygonOffset:true,polygonOffsetFactor:0,polygonOffsetUnits:2}); pre.positionNode=lugar; return {r,sombra:s_,pre} }
