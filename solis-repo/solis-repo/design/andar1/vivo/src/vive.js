// O andar vivo: junta a vida (vida.js) com os corpos, quem anda, a luta, a conversa e o Cardinal.
import * as THREE from 'three/webgpu'; import {T,alt,normal,fecho,relva,beira,dentroVila,canal} from './base.js'; import {U,F} from './luzfora.js'; import * as V from './vida.js'; import {pouso,materiais,SOLIDO,barraCoisa} from './pouso.js'; import {CORPO,Corpo,carregaCorpos,animaBicho} from './corpos.js'; import {FOGOS} from './lugares.js';
export const ESPADA=[-24,118];
export async function vive(X){
  const {cena,cam,extras,corpo,Q}=X,mat=materiais(X.TX); mat.toco=(()=>{ return null })()||mat.madeira;
  const [casao,cabana,trastes]=await Promise.all(['corpos/casao.glb','corpos/cabana.glb','trastes.glb'].map(u=>X.abre(u)));
  const L=X.lugares(cena,X.TX,X.tex,{P:X.P,mat,malhas:X.malhas,extras}); X.modelos=[casao,cabana,trastes]; X.ESPADA=ESPADA; const PO=pouso(X,L,mat); await carregaCorpos(X.abre);
  // ---- o que o mundo deixa pisar
  const ingreme=(x,y)=>{ const e=.6; return Math.hypot(alt(x+e,y)-alt(x-e,y),alt(x,y+e)-alt(x,y-e))/(2*e) };
  const TV={alt,fecho,relva,anda:(x,y,r=.45)=>beira(x,y)>4&&!dentroVila(x,y-4)&&ingreme(x,y)<1.05&&X.Av.tronco(x,y,r)<0&&!barraCoisa(x,y,r)};
  const m=V.novoMundo(+(Q.get('semente')||1),TV); const eu=V.entra(m,'matheus',corpo.x,corpo.y); m.ligado={};
  const CO=new Map(),corpoDe=(b,tipo)=>{ let c=CO.get(b.id); if(!c) CO.set(b.id,c=new Corpo(cena,extras,tipo,{esp:b.especial})); return c };
  const desenha=(dt)=>{ const vivos=new Set(); for(const b of m.bichos){ vivos.add(b.id); const c=corpoDe(b,b.tipo),n=TV.alt(b.x,b.y); if(!c.poe(cam,b.x,b.y,n,b.dir,b.porte)) continue; const g=animaBicho(c,b,m,dt,c.d<45); if(g) c.usa(g.G,g.dt,g.ritmo) }
    for(const g of m.gente){ vivos.add(g.id); if(g.dentro){ const c=CO.get(g.id); if(c) c.fora.visible=false; continue } const c=corpoDe(g,g.corpo); if(!c.poe(cam,g.x,g.y,alt(g.x,g.y),g.dir)) continue; const w=Math.min(1,Math.max(0,(g.vel-.1)/.5)); c.usa(c.c.clip.passeia?[['passeia',w,Math.max(.5,g.vel/2.05*1.15)],['fala',1-w,g.falando>m.t?1:.35]]:[['para',1]],dt,5) }
    for(const [id,c] of CO) if(!vivos.has(id)){ c.tira(); CO.delete(id) } };
  const W={m,eu,V,CO,T:TV,PO,barra:(x,y,r)=>X.Av.tronco(x,y,r)>=0||barraCoisa(x,y,r),passo(dt){ m.noite=U.noite.value; m.chuva=U.chuva.value; Object.assign(eu,{x:corpo.x,y:corpo.y,vx:corpo.vx,vy:corpo.vy,dir:corpo.g-Math.PI*1.5}); let r=Math.min(dt,.1); while(r>0){ const k=Math.min(.05,r); V.passo(m,k); r-=k } if((W.nh=(W.nh||0)+dt)>3){ W.nh=0; X.horta(m.horta) } desenha(dt) },antes(c,foto){ if(foto) desenha(.04) },desenha };
  // antes de alguém entrar, o mundo já viveu um pouco
  if(!Q.has('zero')){ eu.some=true; for(let i=0;i<1200;i++) V.passo(m,.1); eu.some=false } return W }
