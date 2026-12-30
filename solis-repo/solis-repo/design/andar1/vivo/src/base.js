// O chão do andar em números: altura, o que cobre cada pedaço, quanta luz chega. Aqui x é leste e y é norte (o eixo do Blender);
// na página, a altura é y e o norte é -z. Tudo que anda no mundo pergunta daqui.
import * as THREE from 'three/webgpu'; import {Fn,ivec2,vec2,float,textureLoad,texture,clamp,mix,floor,fract} from 'three/tsl';
export const T={}; export const D='andar1/';
const pega=async(u,t)=>{ const r=await fetch(D+u); if(!r.ok) throw new Error(u+' '+r.status); return t==='j'?r.json():r.arrayBuffer() };
export async function carregaTerra(){
  const [J,a,t,l,ar,pe]=await Promise.all([pega('terra/terra.json','j'),pega('terra/alt.bin'),pega('terra/tipo.bin'),pega('terra/luz.bin'),pega('terra/arvores.bin'),pega('terra/pedras.bin')]); Object.assign(T,J); T.p=J.tam/(J.n-1);
  const q=new Uint16Array(a),h=T.h=new Float32Array(q.length),k=(J.hi-J.lo)/65535; for(let i=0;i<h.length;i++) h[i]=J.lo+q[i]*k; T.tipo=new Uint8Array(t); T.luz=new Uint8Array(l); T.arv=new Float32Array(ar); T.ped=new Float32Array(pe);
  const N=J.n; T.tAlt=new THREE.DataTexture(h,N,N,THREE.RedFormat,THREE.FloatType); T.tAlt.minFilter=T.tAlt.magFilter=THREE.NearestFilter; T.tAlt.needsUpdate=true;
  for(const [n,d] of [['tTipo',T.tipo],['tLuz',T.luz]]){ const x=T[n]=new THREE.DataTexture(d,N,N); x.minFilter=THREE.LinearMipmapLinearFilter; x.magFilter=THREE.LinearFilter; x.generateMipmaps=true; x.anisotropy=8; x.needsUpdate=true } }
export const alt=(x,y)=>{ const n=T.n,u=(x-T.x0)/T.p,v=(y-T.y0)/T.p,i=Math.min(n-2,Math.max(0,u|0)),j=Math.min(n-2,Math.max(0,v|0)),f=u-i,g=v-j,h=T.h,k=j*n+i; return (h[k]*(1-f)+h[k+1]*f)*(1-g)+(h[k+n]*(1-f)+h[k+n+1]*f)*g };
export const canal=(M,c,x,y)=>{ const n=T.n,i=Math.round((x-T.x0)/T.p),j=Math.round((y-T.y0)/T.p); return i<0||j<0||i>=n||j>=n?0:M[(j*n+i)*4+c]/255 };
export const relva=(x,y)=>canal(T.tipo,1,x,y),rocha=(x,y)=>canal(T.tipo,2,x,y),fecho=(x,y)=>canal(T.tipo,3,x,y),trilha=(x,y)=>canal(T.tipo,0,x,y);
export const normal=(x,y,e=1.2)=>{ const a=(alt(x+e,y)-alt(x-e,y))/(2*e),b=(alt(x,y+e)-alt(x,y-e))/(2*e),l=Math.hypot(a,b,1); return [-a/l,-b/l,1/l] };
export const beira=(x,y)=>T.raio-Math.hypot(x-T.c[0],y-T.c[1]);
export const dentroVila=(x,y)=>Math.abs(x)<196&&y>-166&&y<30;
// na placa de vídeo: a mesma altura, misturada à mão (textura de altura não se mistura sozinha), e o lugar nas outras duas
export const uvT=p=>vec2(p.x.sub(T.x0),p.z.negate().sub(T.y0)).div(T.p).add(.5).div(T.n);
export const altN=Fn(([p])=>{ const q=clamp(p.sub(vec2(T.x0,T.y0)).div(T.p),0,T.n-1.01).toVar(),i=floor(q).toVar(),f=fract(q).toVar(),L=(a,b)=>textureLoad(T.tAlt,ivec2(i.add(vec2(a,b)))).r; return mix(mix(L(0,0),L(1,0),f.x),mix(L(0,1),L(1,1),f.x),f.y) });
export const tipoN=(p,l)=>l==null?texture(T.tTipo,uvT(p)):texture(T.tTipo,uvT(p)).level(l),luzN=(p,l)=>l==null?texture(T.tLuz,uvT(p)):texture(T.tLuz,uvT(p)).level(l);
export const sorte=s=>{ let a=s>>>0; return ()=>{ a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296 } };
