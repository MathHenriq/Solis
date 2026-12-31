// O que só a vila tem de vivo: o relógio da rua, na hora de quem olha, e o Solis andando junto.
import {relogio} from './relogio.js'; import {solzinho} from './solzinho.js'; import {U} from './luz.js'; import {RUIDO} from './materiais.js';
export function extra(x){
  const r=relogio(x.cena),ele=solzinho(x.cena,{ruido:RUIDO,tempo:U.tempo,naFoto:x.Q.has('solzinho'),claro:()=>[.10+1.7*U.noite.value+.40*U.chuva.value,.55+.45*U.noite.value],livre:(a,b,c)=>c.cabe(a,b,c.z)!==null}); let est='parado';
  if(/^(localhost|127\.|\[::1\]|tauri)/.test(location.hostname)) setInterval(async()=>{ if(document.hidden) return; try{ const j=await (await fetch('/lugar')).json(); est=j.solis?.estado||'parado' }catch{ est='parado' } },1000);
  return {...r,extras:[...(r.extras||[]),ele.o],semFoto(){ ele.o.visible=false },passo(t,dt,corpo,cam){ r.passo(t,dt); ele.passo(dt,corpo,cam,est) } } }
