// O que só a vila tem de vivo: o relógio da rua, na hora de quem olha, e o Solis andando junto. Dentro do andar 1 o solzinho é o de lá, que também luta.
import {relogio} from './relogio.js'; import {solzinho,estado} from './solzinho.js'; import {U} from './luz.js'; import {RUIDO} from './materiais.js';
export function extra(x){
  const r=relogio(x.cena); if(x.Mu) return r;
  const est=estado(),ele=solzinho(x.cena,{ruido:RUIDO,tempo:U.tempo,naFoto:x.Q.has('solzinho'),claro:()=>[.10+1.7*U.noite.value+.40*U.chuva.value,.55+.45*U.noite.value],livre:(a,b,c)=>c.cabe(a,b,c.z)!==null});
  return {...r,extras:[...(r.extras||[]),ele.o],semFoto(){ ele.o.visible=false },passo(t,dt,corpo,cam){ r.passo(t,dt); ele.passo(dt,corpo,cam,est()) } } }
