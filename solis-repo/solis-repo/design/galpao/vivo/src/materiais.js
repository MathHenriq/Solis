// Um material por superfície, do jeito que o Blender monta: cor × variação × manchas, aspereza e relevo escaneados.
import * as THREE from 'three/webgpu';
import {output,Fn,atan,sin,cos,sqrt,sign,fract,length,cross,dFdx,dFdy,positionView,normalView,positionGeometry,normalGeometry,max,abs,vec2,vec3,vec4,float,attribute,varying,uv,texture,normalMap,mix,clamp,positionWorld,normalWorldGeometry,normalWorld,cameraPosition,normalize,reflect,dot,smoothstep,step,pow,uniform,mx_noise_float,frontFacing,select,triNoise3D,time} from 'three/tsl';
import {LUZ,U,Assada,Viva,paraB} from './luz.js';
let RUIDO;
export function ruido(){ // fbm que se repete, pra manchas largas
  const n=256,a=new Float32Array(n*n); let s=7; const rnd=()=>(s=(s*16807)%2147483647)/2147483647; let mn=9,mx=-9;
  for(let o=0,f=4,p=1;o<6;o++,f*=2,p*=.55){ const g=Float32Array.from({length:f*f},rnd); for(let y=0;y<n;y++) for(let x=0;x<n;x++){ const u=x/n*f,v=y/n*f,i=u|0,j=v|0,k=t=>t*t*(3-2*t),fu=k(u-i),fv=k(v-j),G=(a,b)=>g[(b%f)*f+a%f]; a[y*n+x]+=p*((G(i,j)*(1-fu)+G(i+1,j)*fu)*(1-fv)+(G(i,j+1)*(1-fu)+G(i+1,j+1)*fu)*fv) } }
  for(const v of a){mn=Math.min(mn,v);mx=Math.max(mx,v)} const d=new Uint8Array(n*n*4); for(let i=0;i<n*n;i++){ d[i*4]=d[i*4+1]=d[i*4+2]=(a[i]-mn)/(mx-mn)*255; d[i*4+3]=255 }
  const t=new THREE.DataTexture(d,n,n); t.wrapS=t.wrapT=THREE.RepeatWrapping; t.minFilter=THREE.LinearMipmapLinearFilter; t.magFilter=THREE.LinearFilter; t.generateMipmaps=true; t.needsUpdate=true; RUIDO=t;
}
const fresnel=(n,v,f0=.04)=>pow(clamp(dot(n,v),0,1).oneMinus(),5).mul(1-f0).add(f0);
export function material(j,tex,lmax,telas,emax=24){
  const m=j.m,nome=j.n,fora=nome.includes('~fora'),a=attribute('luz','vec4'),luz=varying(a.xyz.mul(a.xyz).mul(lmax)),w16=a.w.mul(65535).add(.5).floor(),alto8=w16.div(256).floor(),sorte=varying(alto8.div(255)),esf=varying(pow(w16.sub(alto8.mul(256)).div(255),4).mul(emax)),t=uv(),T=vec2(t.x,t.y.oneMinus()); let r;
  const amostra=(n)=>texture(tex(n),T);
  if(m.vidro||m.alfa==='vidro'){                                       // vidro: só o reflexo e uma sujeira leve
    r=new THREE.MeshBasicNodeMaterial({transparent:true,depthWrite:false,side:THREE.DoubleSide}); const v=normalize(cameraPosition.sub(positionWorld)),n0=select(dot(normalWorldGeometry,v).lessThan(0),normalWorldGeometry.negate(),normalWorldGeometry),o=texture(RUIDO,positionWorld.xy.add(positionWorld.zx).mul(.55)).r.sub(.5),n=normalize(n0.add(vec3(o,o.mul(.7),o.mul(-.8)).mul(.05))),f=fresnel(n,v);
    if(m.vidro){ const z=texture(RUIDO,positionWorld.xy.mul(.4).add(positionWorld.zz.mul(vec2(.4,.13)))).r,s=clamp(z.mul(.85).sub(.34).div(.38),0,1).mul(.09),E=vec3(1,.4072,.1119).mul(20/Math.PI).mul(LUZ.solVolta(positionWorld.add(vec3(-.808,.268,-.525).mul(.05)))).mul(abs(dot(normalWorldGeometry,vec3(.808,-.268,.525)))).add(LUZ.media(paraB(positionWorld))); r.colorNode=LUZ.reflexo(positionWorld,reflect(v.negate(),n),float(.02)).rgb.mul(f).add(E.mul(vec3(.7,.66,.56)).mul(s)).div(f.add(s).add(.05)); r.opacityNode=f.add(s).add(.05) }
    else{ const suj=float(nome.startsWith('fume')?.006:.05); r.colorNode=LUZ.reflexo(positionWorld,reflect(v.negate(),n),float(.02)).rgb.mul(f).add(LUZ.media(paraB(positionWorld)).mul(suj)).div(f.add(suj)); r.opacityNode=f.add(suj) } return {r,sombra:null} }
  if(m.emite&&!m.map&&!m.rough||m.emite&&m.cor&&m.cor[0]===0){ r=new THREE.MeshBasicNodeMaterial(); r.colorNode=nome.includes('~d:sol')?vec3(...m.emite).mul(U.nucleo):vec3(...m.emite); return {r,sombra:'x'} }
  let cor=m.cor?vec3(...m.cor):vec3(1),alfa=null;
  if(m.map&&!m.tela){ const c=amostra(m.map); cor=cor.mul(c.rgb); if(m.dupla){ const z=texture(RUIDO,t.mul(.33)).r,c2=texture(tex(m.map),T.add(vec2(.37,10/18))).rgb; cor=vec3(...(m.cor||[1,1,1])).mul(mix(c.rgb,c2,smoothstep(.49,.51,z))) } if(m.alfa) alfa=c.a }
  let man=null; if(m.liso){ man=texture(RUIDO,t.mul(.37)).r; cor=cor.mul(mix(float(.55),float(1.35),clamp(man.sub(.2).div(.6),0,1))) }
  if(m.mac){ const z=texture(RUIDO,paraB(positionWorld).xz.add(paraB(positionWorld).yy.mul(.61)).mul(.045)).r; cor=cor.mul(mix(float(1-m.mac),float(1+m.mac),clamp(z.sub(.25).div(.5),0,1))) }
  if(m.var) cor=cor.mul(mix(float(1-m.var*.7),float(1+m.var*.5),sorte));
  if(fora){ r=new THREE.MeshBasicNodeMaterial(); r.colorNode=cor.mul(luz); if(m.alfa==='corte'){r.opacityNode=alfa;r.alphaTest=.5} return {r,sombra:'x'} }
  r=new THREE.MeshStandardNodeMaterial(); r.colorNode=cor; const amb=m.arm?amostra(m.arm):null;
  r.roughnessNode=clamp(amb?amb.g:man?float(m.rough??.8).add(man.sub(.5).mul(.3)):float(m.rough??1),.045,1); r.metalnessNode=amb?amb.b:float(m.metal??0);
  if(m.nor) r.normalNode=normalMap(amostra(m.nor));
  if(m.tela){ let c=(m.map?amostra(m.map):texture(telas(m.tela),T)).rgb; const v=telas.sobre?.[m.tela]; if(v){ const [n,x,y,l,h]=v,q=T.sub(vec2(x,y)).div(vec2(l,h)),d=step(0,q.x).mul(step(q.x,1)).mul(step(0,q.y)).mul(step(q.y,1)); c=mix(c,texture(telas(n),q).rgb,d) } r.emissiveNode=c.mul(m.map?1.7:2) } else if(m.emite&&m.emite[0]) r.emissiveNode=vec3(...m.emite);
  if(m.alfa==='corte'){ r.opacityNode=alfa; r.alphaTest=.42; r.side=THREE.DoubleSide }
  if(m.alfa==='mistura'){ r.opacityNode=alfa; r.transparent=true; r.depthWrite=false; r.polygonOffset=true; r.polygonOffsetFactor=-2; r.polygonOffsetUnits=-2 }
  if(m.opaco){ r.opacityNode=float(m.opaco); r.transparent=true; r.depthWrite=false; r.side=THREE.DoubleSide }
  if(m.folha) r.side=THREE.DoubleSide;
  const no=new Assada(luz,esf); r.setupEnvironment=()=>no; let s='x'; if(m.alfa==='mistura') s=null; if(m.opaco) return {r,sombra:null}; if(m.alfa==='corte'){ s=new THREE.MeshBasicNodeMaterial({side:THREE.DoubleSide}); s.opacityNode=amostra(m.map).a; s.alphaTest=.42 }
  return {r,sombra:s};
}

// ---- o corpo dos agentes: um material só, com o tipo de superfície em cada ponto
export function materialVivo(centros,olhos){
  const c=attribute('cor','vec4'),q=attribute('prop','vec4'),p=positionGeometry,r=new THREE.MeshStandardNodeMaterial(),K=varying(q.x.mul(255)),tp=k=>K.sub(k).abs().lessThan(.5),ao=varying(c.w),base=varying(pow(c.rgb,vec3(2.2))),sorte=varying(q.w);
  const lado=pow(abs(normalGeometry),vec3(4)),pe=varying(lado.div(lado.x.add(lado.y).add(lado.z))),tri=(e,d=0)=>{ const x=p.mul(e).add(d); return texture(RUIDO,x.zy).r.mul(pe.x).add(texture(RUIDO,x.xz).r.mul(pe.y)).add(texture(RUIDO,x.xy).r.mul(pe.z)) };
  const obj=(n,v)=>uniform(v).onObjectUpdate(({object},u)=>{ const x=object.userData[n]; if(x!==undefined) u.value.isColor||u.value.isVector3?u.value.copy(x):u.value=x }); const corLuz=obj('corLuz',new THREE.Vector3(1,.42,.10)),fOlho=obj('fOlho',1),fLuz=obj('fLuz',1);
  const grosso=tri(1.7).toVar(),fino=tri(9,.37).toVar(),pele=tri(34,.71).toVar();
  const pano=tp(5),la=tp(9),couro=tp(3),metal=tp(2).or(tp(6)),cabelo=tp(7),marfim=tp(1),papel=tp(10);
  const veio=texture(RUIDO,vec2(p.x.add(p.z).mul(9),p.y.mul(1.4))).r;
  let cor=base.mul(select(pano,fino.mul(.55).add(grosso.mul(.35)).add(.52),select(la,fino.mul(.7).add(.62),select(couro,grosso.mul(.9).add(fino.mul(.5)).add(.30),select(cabelo,veio.mul(1.5).add(.25),select(metal,fino.mul(.5).add(.72),select(papel,fino.mul(.3).add(.82),float(1)))))))); 
  cor=cor.mul(mix(select(metal,vec3(.30,.20,.13),select(marfim,vec3(.62,.44,.30),vec3(.72))),vec3(1),smoothstep(.02,.55,ao)));
  // página: linhas escritas; mapa: curvas de nível, costa e grade
  const pg=p.sub(vec3(...centros.livro)),lx=abs(pg.x),lin=fract(pg.z.div(.0088)),palavra=texture(RUIDO,vec2(pg.x.mul(5.3),pg.z.div(.0088).floor().mul(.137))).r,margem=smoothstep(.018,.020,lx).mul(smoothstep(.134,.131,lx)).mul(smoothstep(.090,.087,abs(pg.z))),tinta=smoothstep(.30,.38,lin).mul(smoothstep(.72,.64,lin)).mul(smoothstep(.40,.46,palavra)).mul(margem).mul(step(0,normalGeometry.y));
  const mp=p.sub(vec3(...centros.mapa)).toVar(),alt=texture(RUIDO,mp.xz.mul(.95).add(vec2(.18,.41))).r.mul(.8).add(texture(RUIDO,mp.xz.mul(3.1)).r.mul(.2)).toVar(),cur=abs(fract(alt.mul(13)).sub(.5)),terra=smoothstep(.485,.495,alt),nivel=smoothstep(.10,.03,cur).mul(terra).mul(.55),costa=smoothstep(.013,.004,abs(alt.sub(.49))),gr=max(smoothstep(.0012,.0004,abs(fract(mp.x.div(.08)).sub(.5)).mul(.08)),smoothstep(.0012,.0004,abs(fract(mp.z.div(.08)).sub(.5)).mul(.08))).mul(.22),bor=smoothstep(.0022,.0010,abs(max(abs(mp.x).sub(.285),abs(mp.z).sub(.185)))),dentro=step(max(abs(mp.x).sub(.285),abs(mp.z).sub(.185)),0).mul(step(0,normalGeometry.y)),mar=mix(vec3(.40,.55,.52),vec3(1.0,.93,.78),terra); const corM=base.mul(mix(vec3(1),mar,dentro.mul(.75))).mul(float(1).sub(max(max(nivel,costa.mul(.85)),gr).mul(dentro).add(bor.mul(.7)).clamp(0,.9))).mul(fino.mul(.25).add(.86));
  cor=select(tp(12),mix(base.mul(fino.mul(.2).add(.9)),vec3(.05,.035,.03),tinta.mul(.72)),select(tp(13),corM,cor));
  // olho: vidro claro com uma íris grande de luz, escura em cima e acesa embaixo, pupila, contorno e dois reflexos
  const lE=vec3(...olhos.e),lD=vec3(...olhos.d),v=normalize(p.sub(select(p.x.greaterThan(0),lE,lD))),an=pow(max(v.z.oneMinus(),0),.5).mul(81.03),raio=an.div(41),gi=atan(v.y,v.x),fib=sin(gi.mul(29).add(sin(gi.mul(7)).mul(2))).mul(.5).add(.5),iris=smoothstep(1.0,.94,raio),pupila=smoothstep(.43,.36,raio),limbo=smoothstep(.74,.97,raio),br=smoothstep(.17,.11,length(vec2(v.x.add(.20),v.y.sub(.27)))).add(smoothstep(.085,.05,length(vec2(v.x.sub(.22),v.y.add(.25)))).mul(.45)),olho=tp(8);
  const luzI=corLuz.mul(smoothstep(.42,-.52,v.y).mul(.95).add(.05)).mul(fib.mul(.40).add(.72)).mul(pupila.mul(.96).oneMinus()).mul(limbo.mul(.88).oneMinus()).mul(iris).mul(fOlho).add(vec3(.85,.80,.70).mul(br));
  cor=select(olho,mix(vec3(.62,.56,.47),vec3(.03,.016,.008),iris),cor);
  const E=LUZ.cubo(paraB(positionWorld).add(paraB(normalWorld).mul(.1)),paraB(normalWorld)),vv=normalize(cameraPosition.sub(positionWorld)),beira=pow(clamp(dot(normalWorld,vv),0,1).oneMinus(),3.2),pelo=select(pano,float(.42),select(la,float(.6),float(0)));
  r.colorNode=cor; r.roughnessNode=clamp(varying(q.y).add(select(metal,fino.sub(.5).mul(.30).add(ao.oneMinus().mul(.22)),select(couro,fino.sub(.5).mul(.35),float(0)))),.045,1); r.metalnessNode=varying(q.z);
  r.emissiveNode=E.mul(cor.mul(1.6).add(.02)).mul(beira).mul(pelo).mul(ao).add(select(olho,luzI,vec3(0))).add(select(tp(11),corLuz.mul(fLuz).mul(2.4),vec3(0)));
  const h=select(pano,pele.mul(.0011).add(fino.mul(.0010)),select(la,pele.mul(.0030),select(couro,pele.mul(.0011),select(cabelo,veio.mul(.0012),float(0))))),px=dFdx(positionView),py=dFdy(positionView),N=normalView,r1=cross(py,N),r2=cross(N,px),dt=dot(px,r1); r.normalNode=normalize(abs(dt).mul(N).sub(sign(dt).mul(dFdx(h).mul(r1).add(dFdy(h).mul(r2)))));
  { const D=new URLSearchParams(location.search).get('dbg'); r.outputNode=vec4(D==='n'?normalWorld.mul(.5).add(.5):D==='ao'?vec3(ao):D==='e'?E:D==='c'?cor:D==='k'?vec3(K.div(13)):D==='m'?vec3(q.y,q.z,0):output.rgb,.5) } const no=new Viva(ao); r.setupEnvironment=()=>no; return r }
