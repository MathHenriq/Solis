// Um material por superfície, com as mesmas contas do Blender: cor × variação × manchas, aspereza e relevo escaneados. A chuva só mexe
// na aspereza e na poça.
import * as THREE from 'three/webgpu';
import {Fn,attribute,varying,uv,vec2,vec3,vec4,float,int,texture,normalMap,mix,clamp,max,min,abs,positionWorld,normalWorldGeometry,normalWorld,normalGeometry,cameraPosition,normalize,reflect,dot,smoothstep,pow,sin,cos,exp,fract,floor,length,select,faceDirection,cross,positionGeometry,transformNormalToView} from 'three/tsl';
import {LUZ,U,RUA,Assada,luzDele,paraB,corSol,dirSol,cinza,soma} from './luz.js';
export let RUIDO;
export function ruido(){ // fbm que se repete, pra manchas largas
  const n=256,a=new Float32Array(n*n); let s=7; const rnd=()=>(s=(s*16807)%2147483647)/2147483647; let mn=9,mx=-9;
  for(let o=0,f=4,p=1;o<6;o++,f*=2,p*=.55){ const g=Float32Array.from({length:f*f},rnd); for(let y=0;y<n;y++) for(let x=0;x<n;x++){ const u=x/n*f,v=y/n*f,i=u|0,j=v|0,k=t=>t*t*(3-2*t),fu=k(u-i),fv=k(v-j),G=(a,b)=>g[(b%f)*f+a%f]; a[y*n+x]+=p*((G(i,j)*(1-fu)+G(i+1,j)*fu)*(1-fv)+(G(i,j+1)*(1-fu)+G(i+1,j+1)*fu)*fv) } }
  for(const v of a){mn=Math.min(mn,v);mx=Math.max(mx,v)} const d=new Uint8Array(n*n*4); for(let i=0;i<n*n;i++){ const v=(a[i]-mn)/(mx-mn)*255,w=(a[((i/n|0)*n+(i%n+97)%n+n*61)%(n*n)]-mn)/(mx-mn)*255; d[i*4]=v; d[i*4+1]=w; d[i*4+2]=v; d[i*4+3]=255 }
  const t=new THREE.DataTexture(d,n,n); t.wrapS=t.wrapT=THREE.RepeatWrapping; t.minFilter=THREE.LinearMipmapLinearFilter; t.magFilter=THREE.LinearFilter; t.generateMipmaps=true; t.needsUpdate=true; RUIDO=t }
const fresnel=(n,v,f0=.04)=>pow(clamp(dot(n,v),0,1).oneMinus(),5).mul(1-f0).add(f0),q2=x=>x.mul(x);
// quem deixa a luz passar: o céu e o sol que batem do outro lado
const passa=(cor,k)=>{ const n=normalWorld,p=positionWorld; return cor.mul(k).mul(LUZ.cubo(paraB(p).sub(paraB(n).mul(.10)),paraB(n).negate()).add(corSol.div(Math.PI).mul(LUZ.solPe(p,n.negate())).mul(max(dot(n,dirSol),0)))) };
// a gota que bate na água: em cada quadradinho um anel cresce, some e renasce em outro lugar. Devolve quanto ele inclina o reflexo
const sorteia=c=>fract(sin(vec2(dot(c,vec2(127.1,311.7)),dot(c,vec2(269.5,183.3)))).mul(43758.5453));
const aneis=Fn(([p])=>{ let s=vec2(0); for(const [e,v,o] of [[4.2,1.15,0],[6.7,1.5,17.3]]){ const q=p.mul(e).add(o),c=floor(q),h=sorteia(c),t=U.tempo.mul(v).add(h.x.mul(7)),k=fract(t),lu=sorteia(c.add(floor(t).mul(3.7))).mul(.5).add(.25),d=fract(q).sub(lu).toVar(),r=length(d).toVar(),a=r.sub(k.mul(.24)).div(.030),f=sin(a.mul(2.6)).mul(exp(a.mul(a).mul(-.55))).mul(k.oneMinus().mul(k.oneMinus())); s=s.add(d.div(r.add(.001)).mul(f)) } return s.mul(.17) });
// dentro de cada lampião o Blender tem uma lâmpada bem mais forte que o vidro que se vê: ela só aparece no que reflete. Aqui quem reflete enxerga
// o vidro com a força da lâmpada (watts/4π, dividido pelo brilho e pela área do que está desenhado)
const REFORCO={lamp3:11,lamp2:7,bulbo:2.4};
export function material(j,tex,G){
  const m=j.m,nome=j.n,fora=nome.includes('~fora'),M=G.max,a=attribute('luz','vec4'),b=attribute('luz2','vec4'),h=attribute('luz3','vec4'),lr=h.x.mul(3),lb=h.y,cl=vec3(lr,max(float(1).sub(lr.mul(.2126)).sub(lb.mul(.0722)).div(.7152),0),lb),chave=varying(LUZ.chave(paraB(positionWorld))),luz=varying(soma(a.xyz.mul(a.xyz).mul(M.dia),a.w.mul(a.w).mul(M.chuva),b.x.mul(b.x).mul(M.noite),b.y.mul(b.y).mul(M.lamp),b.z.mul(b.z).mul(M.lamp).mul(LUZ.chave(paraB(positionWorld))),cl)),sorte=varying(h.z),t=uv(),T=vec2(t.x,t.y.oneMinus()),amostra=n=>texture(tex(n),T); let r;
  if(m.emite&&(m.cor&&m.cor[0]===0||nome.includes('flame'))){                    // o que acende: de dia as lâmpadas da rua descansam; as da casa seguem a chave dela
    r=new THREE.MeshBasicNodeMaterial(); const casa=m.parte==='casa',cort=nome.startsWith('janacesa'),on=mix(float(m.dia??.02),float(1),U.aceso),k=nome.includes('flame')?on.mul(texture(RUIDO,vec2(U.tempo.mul(.17),positionWorld.x.mul(3).add(positionWorld.z))).r.mul(.5).add(.7)):cort?on.mul(chave).mul(mix(float(1),float(.36),U.sol)).mul(texture(RUIDO,vec2(positionWorld.x.add(positionWorld.z).mul(.21),positionWorld.y.mul(.13))).r.mul(.8).add(.62)):casa?on.mul(chave):on;       // janela com cortina: no sol, o lado de dentro perde pra parede
    r.colorNode=vec3(...m.emite).mul(k).mul(U.brilho).mul(nome.startsWith('solzinho')?U.astro:1).mul(REFORCO[nome.split('~')[0]]?mix(float(1),float(REFORCO[nome.split('~')[0]]),U.reforco):1).add(nome.startsWith('street')?cinza(LUZ.media(paraB(positionWorld),chave)).mul(vec3(.92,1.02,1.08)):LUZ.media(paraB(positionWorld),chave).mul(cort?.14:casa?.5:.3)); return {r,sombra:null} }
  if(m.vidro||m.alfa==='vidro'){                                       // vidro: o reflexo e uma sujeira leve; na chuva, gotas paradas
    r=new THREE.MeshBasicNodeMaterial({transparent:true,depthWrite:false,side:nome.startsWith('vidro')?THREE.FrontSide:THREE.DoubleSide}); const v=normalize(cameraPosition.sub(positionWorld)),n0=select(dot(normalWorldGeometry,v).lessThan(0),normalWorldGeometry.negate(),normalWorldGeometry),o=texture(RUIDO,positionWorld.xy.add(positionWorld.zx).mul(.42)).r.sub(.5),n=normalize(n0.add(vec3(o,o.mul(.7),o.mul(-.8)).mul(.002))),f=fresnel(n,v),s=nome.startsWith('vidro')?clamp(texture(RUIDO,positionWorld.xy.mul(.4)).r.mul(.85).sub(.38).div(.38),0,1).mul(.03).add(.006):float(.04),E=LUZ.media(paraB(positionWorld.add(v.mul(.12)))); r.colorNode=LUZ.reflexo(positionWorld.add(v.mul(.10)),reflect(v.negate(),n),float(.03)).rgb.mul(f).add(E.mul(s)).div(f.add(s)); r.opacityNode=f.add(s); return {r,sombra:null} }
  if(m.terreno) return chao(j,tex,luz,fora);
  if(m.rua) return rua(m,tex,luz,amostra);
  let cor=m.cor?vec3(...m.cor):vec3(1),alfa=null,emi=null; const pB=paraB(positionWorld); if(m.pinta){ const e=varying(attribute('ext','vec4').xyz); cor=e.mul(e).mul(m.pinta) }
  if(m.map){ const c=amostra(m.map); cor=cor.mul(c.rgb); if(m.alfa) alfa=c.a }
  if(m.musgo){ const e=attribute('ext','vec4').x,z=texture(RUIDO,pB.xy.mul(.27).add(pB.zz.mul(.19))).r.mul(.62).add(texture(RUIDO,pB.xy.mul(1.3).add(pB.zz.mul(.7))).r.mul(.38)); cor=mix(cor,texture(tex(m.musgo),t.mul(.8)).rgb,smoothstep(.55,.72,varying(e).mul(.20).add(z)).mul(.92)) }
  if(m.anel){ const q=t.sub(1),d=texture(RUIDO,q.mul(1.9)).r.sub(.5),w=sin(length(q).mul(26*20).add(d.mul(5))).mul(.5).add(.5); cor=mix(vec3(...m.cor),vec3(...m.cor2),w).mul(texture(RUIDO,q.mul(2.3)).r.mul(.85).add(.40)) }
  let man=null; if(m.liso){ man=texture(RUIDO,t.mul(.37)).r; cor=cor.mul(mix(float(.72),float(1.2),clamp(man.sub(.2).div(.6),0,1))) }
  if(m.mac){ const z=texture(RUIDO,pB.xz.add(pB.yy.mul(.61)).mul(.045)).r; cor=cor.mul(mix(float(1-m.mac),float(1+m.mac),clamp(z.sub(.25).div(.5),0,1))) }
  if(m.var) cor=cor.mul(mix(float(1-m.var*.7),float(1+m.var*.5),sorte));
  if(fora){ r=new THREE.MeshBasicNodeMaterial(); r.colorNode=cor.mul(luz); return {r,sombra:null} }
  r=new THREE.MeshStandardNodeMaterial(); const amb=m.arm?amostra(m.arm):null; let ru=amb?amb.g:m.pinta===1?varying(attribute('ext','vec4').w).add(man.sub(.5).mul(.22)):man?float(m.rough??.8).add(man.sub(.5).mul(.3)):float(m.rough??1);
  if(m.molha) ru=ru.mul(mix(float(1),float(.45),U.molha)); r.roughnessNode=clamp(ru,.045,1); r.metalnessNode=amb&&!m.pinta?amb.b:float(m.metal??0); if(m.nor) r.normalNode=normalMap(amostra(m.nor));
  if(m.passa){ emi=passa(vec3(...m.passa),m.k); r.side=THREE.DoubleSide; cor=cor.mul(1-m.k) } if(m.cort||nome.startsWith('listra')) r.side=THREE.DoubleSide;
  if(m.folha){ emi=passa(cor.mul(vec3(1.5,1.6,.8)),m.k); r.side=THREE.DoubleSide; cor=cor.mul(1-m.k) }
  r.colorNode=cor; if(emi) r.emissiveNode=emi; if(m.alfa==='corte'){ r.opacityNode=alfa; r.alphaTest=.42; r.side=THREE.DoubleSide }
  const no=new Assada(luz,{liso:!m.nor,fosco:!!m.cort,espelho:/^(laje|meiofio)/.test(nome)}); r.setupEnvironment=()=>no; return {r,sombra:'x'} }
// a rua: tijolo, e água onde o chão afunda. O mesmo ruído dos quadros, com a altura de cada tijolo decidindo por onde a água entra
export const POCA={t:null};
function rua(m,tex,luz,amostra){
  const p=paraB(positionWorld),c=amostra(m.map).rgb,a=amostra(m.arm),q=texture(POCA.t,vec2(p.x.sub(RUA.x0).div(RUA.x1-RUA.x0),p.y.sub(RUA.y0).div(RUA.y1-RUA.y0))).r.mul(.6).add(.2),P=clamp(q.sub(a.r.mul(.22)).add(.012).sub(U.lo).div(U.hi.sub(U.lo)),0,1).toVar(),mol=mix(float(1),float(.22),U.molha),an=aneis(p.xy).mul(U.pinga),r=new THREE.MeshStandardNodeMaterial();
  r.colorNode=mix(c,vec3(.030,.018,.012),P); r.roughnessNode=clamp(mix(a.g.mul(mol),float(.035),P),.035,1); r.metalnessNode=float(0); const n=normalMap(amostra(m.nor),vec2(P.oneMinus())),v=transformNormalToView(normalize(vec3(an.x,1,an.y.negate()))).sub(transformNormalToView(vec3(0,1,0))); r.normalNode=normalize(n.add(v.mul(mix(float(.35),float(1),P))));
  const no=new Assada(luz,{espelho:1}); r.setupEnvironment=()=>no; return {r,sombra:'x'} }
// a luz foi calculada sem o lago: no que está embaixo dele falta descontar o que a água reflete e engole, na ida e na volta
const fundo=c=>c.mul(mix(vec3(1),vec3(.34,.47,.42),smoothstep(0,.05,float(-.95).sub(positionWorld.y))));
// o terreno mistura quatro chãos: mata, trilha, seixo da beira e folha seca; debaixo d'água a cor some com a fundura
function chao(j,tex,luz,fora){
  const m=j.m,x=varying(attribute('ext','vec4')),p=paraB(positionWorld),nz=texture(RUIDO,p.xy.mul(.8)).r.mul(.7).add(texture(RUIDO,p.xy.mul(3.1)).g.mul(.3)),T=i=>{ const q=p.xy.div(m.uvs[i]); return vec2(q.x,q.y.oneMinus()) }; let c=null,n=null; for(let i=0;i<4;i++){ const d=texture(tex(m.t[i][0]),T(i)).rgb,q=fora?null:texture(tex(m.t[i][1]),T(i)).rgb; if(!i){ c=d; n=q; continue } const k=smoothstep(.15,.45,x[['','x','y','z'][i]].mul(1.7).add(nz.sub(.85))); c=mix(c,d,k); if(q) n=mix(n,q,k) }
  // de longe o capim rareia: o chão da mata puxa pro verde dele, e a trilha continua terra
  if(!fora) c=c.mul(mix(vec3(1),vec3(.42,.70,.30),smoothstep(14,38,length(cameraPosition.sub(positionWorld))).mul(smoothstep(.35,.0,x.y))));
  c=mix(vec3(.010,.017,.013),c,x.w).mul(mix(float(1),float(.72),U.molha)); if(fora){ const r=new THREE.MeshBasicNodeMaterial(),g=texture(RUIDO,p.xy.mul(vec2(.085,.085))).r.mul(.6).add(texture(RUIDO,p.xy.mul(.31)).g.mul(.4)); r.colorNode=c.mul(luz).mul(mix(vec3(1),mix(vec3(.46,.50,.56),vec3(1.12,1.10,1.04),smoothstep(.40,.68,g)),U.dia)); return {r,sombra:null} }
  const r=new THREE.MeshStandardNodeMaterial(); r.colorNode=fundo(c); r.roughnessNode=float(.92); r.normalNode=normalMap(n); const no=new Assada(luz,{fosco:1}); r.setupEnvironment=()=>no; return {r,sombra:'x'} }
export const giraQ=(q,v)=>v.add(cross(q.xyz,cross(q.xyz,v).add(v.mul(q.w))).mul(2));
/** planta em muitas cópias. iA = lugar e tamanho, iQ = giro, iE = dia (rgb) e chuva de cima, iF = noite, rua, casa e a razão do lado; na árvore, em três alturas */
export function planta(j,tex,a,{arvore,altura,vento}){
  const m=j.m,A=a.iA,Q=a.iQ,t=uv(),T=vec2(t.x,t.y.oneMinus()),alt=positionGeometry.y.div(altura),L=giraQ(Q,positionGeometry.mul(A.w)),fase=A.x.mul(.55).add(A.z.mul(.38)),s=U.tempo,forte=mix(float(1),float(1.9),U.pinga);
  const b=arvore?sin(s.mul(.8).add(fase)).mul(.0016*altura).mul(alt.mul(alt)).add(m.folha?sin(s.mul(2.3).add(L.x.mul(3)).add(L.y.mul(2))).mul(.008):0).mul(forte):vento?sin(s.mul(1.25).add(fase)).add(sin(s.mul(2.9).add(fase.mul(3.1))).mul(.35)).mul(vento).mul(alt.mul(alt)).mul(A.w).mul(forte):float(0);
  const lugar=A.xyz.add(L).add(vec3(b,0,b.mul(.6))),r=new THREE.MeshBasicNodeMaterial({side:m.folha?THREE.DoubleSide:THREE.FrontSide}); r.positionNode=lugar;
  const luz=(e,f)=>soma(e.rgb,e.w,f.x,f.y,f.z); let Et,Er; if(arvore){ const k=clamp(alt.sub(.22).div(.33),0,1),q=clamp(alt.sub(.55).div(.37),0,1),e=mix(mix(a.iE,a.iE1,k),a.iE2,q),f=mix(mix(a.iF,a.iF1,k),a.iF2,q); Et=varying(luz(e,f)); Er=varying(f.w) } else { Et=varying(luz(a.iE,a.iF).add(luzDele(A.xyz.add(vec3(0,A.w.mul(altura*.5),0)),vec3(0,1,0)).div(Math.PI))); Er=varying(a.iF.w) }
  const n=normalize(varying(giraQ(Q,normalGeometry))).mul(faceDirection).toVar(),ao=arvore?(m.folha?varying(smoothstep(.0,.22,length(positionGeometry.xz).div(altura)).mul(.52).add(.26)):float(.5)):vento?varying(smoothstep(-.05,.95,alt).mul(.70).add(.14)):float(1),solE=vento&&!arvore?varying(smoothstep(.02,.70,alt).mul(.85).add(.10)):float(1),sorte=varying(fract(A.x.mul(7.13).add(A.z.mul(3.71))).mul(.36).add(.82));
  const foto=m.map?texture(tex(m.map),T):null; let cor=foto?foto.rgb:vec3(.5); if(m.pinta){ const e=varying(attribute('ext','vec4').xyz); cor=e.mul(e) } if(!m.folha&&!arvore) cor=fundo(cor); if(m.cor) cor=cor.mul(vec3(...m.cor)); if(/grass/.test(m.map||'')){ const y=cinza(cor); cor=cor.mul(min(float(1),float(+j.n.split('|')[2]?.13:.24).div(y.add(.001)))) }     // a espiga clara, alargada no peso leve, viraria um risco branco
  if(m.folha&&!m.pinta) cor=cor.mul(sorte); if(m.folha&&!arvore&&!m.pinta) cor=cor.mul(varying(texture(RUIDO,A.xz.mul(.07),0).r.mul(.7).add(.65))); cor=cor.toVar();
  const k=m.k||0,up=n.y.mul(.5).add(.5),ee=Et.toVar(),ef=Et.mul(Er).toVar(),E=mix(ef,ee,up).mul(ao),S=corSol.div(Math.PI).mul(LUZ.solVolta(positionWorld)).mul(solE).toVar(),nl=dot(n,dirSol).toVar(),v=normalize(cameraPosition.sub(positionWorld)),h=normalize(v.sub(dirSol));
  let c=cor.mul(1-k).mul(E.add(S.mul(max(nl.negate(),0)))).add(S.mul(pow(clamp(dot(n,h),0,1),m.folha?22:40)).mul(m.folha?.055:.04)).add(E.mul(mix(float(.012),float(.03),U.molha))); if(k) c=c.add(cor.mul(vec3(1.5,1.6,.8)).mul(k).mul(mix(ee,ef,up).mul(ao).add(S.mul(max(nl,0)))));
  r.colorNode=c; if(m.alfa==='corte'){ r.opacityNode=foto.a; r.alphaTest=.45 } const s_=new THREE.MeshBasicNodeMaterial({side:THREE.DoubleSide}); s_.positionNode=lugar; const pre=new THREE.MeshBasicNodeMaterial({side:r.side,colorWrite:false,polygonOffset:true,polygonOffsetFactor:0,polygonOffsetUnits:2}); pre.positionNode=lugar; return {r,sombra:s_,pre} }
