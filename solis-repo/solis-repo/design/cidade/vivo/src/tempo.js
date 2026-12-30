// O ciclo da vila: sol, chuva, noite. É dela, não do céu de verdade lá fora, e segue andando com a página fechada (sai do relógio).
// Cada coisa muda no seu tempo: o sol some antes de chover, a rua molha depois, e demora mais pra secar.
import {U,CHAVE} from './luz.js';
export const DUR=480,ORD=['sol','chuva','noite'],NOME={sol:'Sol',chuva:'Chuva',noite:'Noite'}; const PASSA=40,RAPIDO=14;
// em que pedaço da virada cada coisa anda (0 a 1), pra cada chegada
const HORA={sol:{ceu:[0,.7],sol:[.5,1],lamp:[.35,.75],aceso:[.35,.6],nevoa:[.1,.8],pinga:[0,.1],molha:[.4,1],poca:[.3,1],expo:[.05,.7]},chuva:{ceu:[0,.6],sol:[0,.3],lamp:[.3,.7],aceso:[.3,.55],nevoa:[.25,.9],pinga:[.45,.75],molha:[.55,.9],poca:[.6,1],expo:[.1,.65]},noite:{ceu:[.1,.9],sol:[0,.3],lamp:[0,.6],aceso:[0,.3],nevoa:[.2,1],pinga:[0,.3],molha:[.3,1],poca:[.3,1],expo:[.2,.95]}};
export function tempo(F){
  const alvo={}; for(const n of ORD){ const f=F[n]; alvo[n]={ceu:ORD.map(q=>+(q===n)),sol:[f.sol?1:0],lamp:[f.lamp],aceso:[n==='sol'?0:1],nevoa:[f.nevoa],pinga:[f.chuva],molha:[n==='sol'?0:n==='chuva'?1:.86],poca:f.poca,expo:[f.expo]} }
  const copia=o=>Object.fromEntries(Object.entries(o).map(([k,v])=>[k,[...v]])),sua=(x,a,b)=>{ x=Math.min(1,Math.max(0,(x-a)/(b-a))); return x*x*(3-2*x) }; let de=null,v=null,fase=null,k=1,dura=PASSA,fixo=null;
  const agora=()=>{ const t=(Date.now()/1000)%(DUR*3); return {n:ORD[Math.floor(t/DUR)],falta:DUR-t%DUR} };
  const aplica=()=>{ U.dia.value=v.ceu[0]; U.chuva.value=v.ceu[1]; U.noite.value=v.ceu[2]; U.sol.value=v.sol[0]; U.rua.value=U.casa.value=v.lamp[0]; U.aceso.value=v.aceso[0]; U.nevoa.value=v.nevoa[0]; U.pinga.value=v.pinga[0]; U.molha.value=v.molha[0]; U.lo.value=v.poca[0]; U.hi.value=v.poca[1] };
  const vai=(n,s)=>{ if(n===fase&&(s||k===1)) return; fase=n; if(!s||!v){ v=copia(alvo[n]); k=1; aplica(); return } de=copia(v); k=0; dura=s };
  const T={get fase(){ return fase },get v(){ return v },get mudando(){ return k<1 },fixo:()=>fixo,
    diz(){ const a=agora(),m=Math.max(1,Math.round(a.falta/60)),p=NOME[ORD[(ORD.indexOf(a.n)+1)%3]].toLowerCase(); return fixo?NOME[fixo]+', parado aqui':`${NOME[a.n]}. ${p==='sol'?'O sol volta':p==='chuva'?'A chuva chega':'A noite chega'} em ${m} min` },
    escolhe(n){ fixo=n; vai(n||agora().n,RAPIDO) },poe(n){ fixo=n; vai(n,0) },
    passo(dt){ vai(fixo||agora().n,v?PASSA:0); if(k<1){ k=Math.min(1,k+dt/dura); const b=alvo[fase]; for(const q in b){ const w=sua(k,...HORA[fase][q]); b[q].forEach((x,i)=>v[q][i]=de[q][i]+(x-de[q][i])*w) } aplica(); return true } return false } };
  return T }
/** as janelas: acesas de exemplo, ou a verdade, que por enquanto é ninguém */
export function janelas(){ const alvo=Array(13).fill(1); let mexe=false; return {exemplo:true,poe(L){ L.forEach((x,i)=>alvo[i]=x); mexe=true },passo(dt){ if(!mexe) return false; mexe=false; CHAVE.n=CHAVE.n.map((x,i)=>{ const d=alvo[i]-x; if(Math.abs(d)<.004) return alvo[i]; mexe=true; return x+d*(1-Math.exp(-dt*(1.6+i%4*.5))) }); CHAVE.refaz(); return true }} }
