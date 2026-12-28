// Um material por superfície, do jeito que o Blender monta: cor × variação × manchas, aspereza e relevo escaneados.
import * as THREE from 'three/webgpu';
import {abs,vec2,vec3,vec4,float,attribute,varying,uv,texture,normalMap,mix,clamp,positionWorld,normalWorldGeometry,normalWorld,cameraPosition,normalize,reflect,dot,smoothstep,step,pow,uniform,mx_noise_float,frontFacing,select,triNoise3D,time} from 'three/tsl';
import {LUZ,U,Assada,paraB} from './luz.js';
let RUIDO;
export function ruido(){ // fbm que se repete, pra manchas largas
  const n=256,a=new Float32Array(n*n); let s=7; const rnd=()=>(s=(s*16807)%2147483647)/2147483647; let mn=9,mx=-9;
  for(let o=0,f=4,p=1;o<6;o++,f*=2,p*=.55){ const g=Float32Array.from({length:f*f},rnd); for(let y=0;y<n;y++) for(let x=0;x<n;x++){ const u=x/n*f,v=y/n*f,i=u|0,j=v|0,k=t=>t*t*(3-2*t),fu=k(u-i),fv=k(v-j),G=(a,b)=>g[(b%f)*f+a%f]; a[y*n+x]+=p*((G(i,j)*(1-fu)+G(i+1,j)*fu)*(1-fv)+(G(i,j+1)*(1-fu)+G(i+1,j+1)*fu)*fv) } }
  for(const v of a){mn=Math.min(mn,v);mx=Math.max(mx,v)} const d=new Uint8Array(n*n*4); for(let i=0;i<n*n;i++){ d[i*4]=d[i*4+1]=d[i*4+2]=(a[i]-mn)/(mx-mn)*255; d[i*4+3]=255 }
  const t=new THREE.DataTexture(d,n,n); t.wrapS=t.wrapT=THREE.RepeatWrapping; t.minFilter=THREE.LinearMipmapLinearFilter; t.magFilter=THREE.LinearFilter; t.generateMipmaps=true; t.needsUpdate=true; RUIDO=t;
}
const fresnel=(n,v,f0=.04)=>pow(clamp(dot(n,v),0,1).oneMinus(),5).mul(1-f0).add(f0);
export function material(j,tex,lmax,telas){
  const m=j.m,nome=j.n,fora=nome.includes('~fora'),a=attribute('luz','vec4'),luz=varying(a.xyz.mul(a.xyz).mul(lmax)),sorte=varying(a.w),t=uv(),T=vec2(t.x,t.y.oneMinus()); let r;
  const amostra=(n)=>texture(tex(n),T);
  if(m.vidro||m.alfa==='vidro'){                                       // vidro: só o reflexo e uma sujeira leve
    r=new THREE.MeshBasicNodeMaterial({transparent:true,depthWrite:false,side:THREE.DoubleSide}); const v=normalize(cameraPosition.sub(positionWorld)),n0=select(dot(normalWorldGeometry,v).lessThan(0),normalWorldGeometry.negate(),normalWorldGeometry),o=texture(RUIDO,positionWorld.xy.add(positionWorld.zx).mul(.55)).r.sub(.5),n=normalize(n0.add(vec3(o,o.mul(.7),o.mul(-.8)).mul(.05))),f=fresnel(n,v);
    if(m.vidro){ const z=texture(RUIDO,positionWorld.xy.mul(.4).add(positionWorld.zz.mul(vec2(.4,.13)))).r,s=clamp(z.mul(.85).sub(.34).div(.38),0,1).mul(.09),E=vec3(1,.4072,.1119).mul(20/Math.PI).mul(LUZ.solVolta(positionWorld.add(vec3(-.808,.268,-.525).mul(.05)))).mul(abs(dot(normalWorldGeometry,vec3(.808,-.268,.525)))).add(LUZ.media(paraB(positionWorld))); r.colorNode=LUZ.reflexo(positionWorld,reflect(v.negate(),n),float(.02)).rgb.mul(f).add(E.mul(vec3(.7,.66,.56)).mul(s)).div(f.add(s).add(.05)); r.opacityNode=f.add(s).add(.05) }
    else{ const suj=float(.05); r.colorNode=LUZ.reflexo(positionWorld,reflect(v.negate(),n),float(.02)).rgb.mul(f).add(LUZ.media(paraB(positionWorld)).mul(suj)).div(f.add(suj)); r.opacityNode=f.add(suj) } return {r,sombra:null} }
  if(m.emite&&!m.map&&!m.rough||m.emite&&m.cor&&m.cor[0]===0){ r=new THREE.MeshBasicNodeMaterial(); r.colorNode=vec3(...m.emite); return {r,sombra:'x'} }
  let cor=m.cor?vec3(...m.cor):vec3(1),alfa=null;
  if(m.map){ const c=amostra(m.map); cor=cor.mul(c.rgb); if(m.dupla){ const z=texture(RUIDO,t.mul(.33)).r,c2=texture(tex(m.map),T.add(vec2(.37,10/18))).rgb; cor=vec3(...(m.cor||[1,1,1])).mul(mix(c.rgb,c2,smoothstep(.49,.51,z))) } if(m.alfa) alfa=c.a }
  let man=null; if(m.liso){ man=texture(RUIDO,t.mul(.37)).r; cor=cor.mul(mix(float(.55),float(1.35),clamp(man.sub(.2).div(.6),0,1))) }
  if(m.mac){ const z=texture(RUIDO,paraB(positionWorld).xz.add(paraB(positionWorld).yy.mul(.61)).mul(.045)).r; cor=cor.mul(mix(float(1-m.mac),float(1+m.mac),clamp(z.sub(.25).div(.5),0,1))) }
  if(m.var) cor=cor.mul(mix(float(1-m.var*.7),float(1+m.var*.5),sorte));
  if(fora){ r=new THREE.MeshBasicNodeMaterial(); r.colorNode=cor.mul(luz); if(m.alfa==='corte'){r.opacityNode=alfa;r.alphaTest=.5} return {r,sombra:'x'} }
  r=new THREE.MeshStandardNodeMaterial(); r.colorNode=cor; const amb=m.arm?amostra(m.arm):null;
  r.roughnessNode=clamp(amb?amb.g:man?float(m.rough??.8).add(man.sub(.5).mul(.3)):float(m.rough??1),.045,1); r.metalnessNode=amb?amb.b:float(m.metal??0);
  if(m.nor) r.normalNode=normalMap(amostra(m.nor));
  if(m.tela){ r.emissiveNode=texture(telas(m.tela),T).rgb.mul(telas.forca) } else if(m.emite&&m.emite[0]) r.emissiveNode=vec3(...m.emite);
  if(m.alfa==='corte'){ r.opacityNode=alfa; r.alphaTest=.42; r.side=THREE.DoubleSide }
  if(m.alfa==='mistura'){ r.opacityNode=alfa; r.transparent=true; r.depthWrite=false; r.polygonOffset=true; r.polygonOffsetFactor=-2; r.polygonOffsetUnits=-2 }
  if(m.folha) r.side=THREE.DoubleSide;
  const no=new Assada(luz); r.setupEnvironment=()=>no; let s='x'; if(m.alfa==='mistura') s=null; if(m.alfa==='corte'){ s=new THREE.MeshBasicNodeMaterial({side:THREE.DoubleSide}); s.opacityNode=amostra(m.map).a; s.alphaTest=.42 }
  return {r,sombra:s};
}
