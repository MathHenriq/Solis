// O Solis: a esfera armilar e o sol dentro dela. O que ele faz muda os anéis e a luz da sala inteira.
import {U} from './luz.js'; import * as THREE from 'three/webgpu';
const TAM={ouvindo:1.12,falando:1.18,esperando:1.06,fora:.86};
const E={ // giro dos anéis, luz na sala, brilho do núcleo, quanto os anéis param na posição de repouso
parado:[1,1,1,0],ouvindo:[0,4.2,1.6,1],pensando:[6.5,2.6,1.3,0],trabalhando:[3.2,3.0,1.35,0],falando:[1.7,5.6,1.9,0],esperando:[.35,3.2,1.3,.35],fora:[0,0,.0004,0] };
export function esfera(grupo,giros){
  const ang=Object.fromEntries(Object.keys(giros).map(k=>[k,Math.random()*6])),V={estado:'parado',vel:1,luz:1,nuc:1,ali:0,t:0},q=new THREE.Quaternion(),I=new THREE.Quaternion(),n=x=>Math.sin(x)*.5+Math.sin(x*2.31+1.3)*.3+Math.sin(x*4.7+.4)*.2;
  V.passo=dt=>{ V.t+=dt; const t=V.t,[ve,lu,nu,al]=E[V.estado]||E.parado,k=(r)=>1-Math.exp(-r*dt); let l=lu,c=nu;
    if(V.estado==='parado') l*=1+.05*Math.sin(t*.7); if(V.estado==='pensando') l*=1+.16*n(t*5); if(V.estado==='trabalhando') l*=1+.06*n(t*2.2); if(V.estado==='esperando'){ const p=.5+.5*Math.sin(t*2.4); l*=.45+1.05*p; c*=.6+.6*p }
    if(V.estado==='falando'){ const s=Math.max(0,.55+.6*n(t*6.1)+.25*Math.sin(t*17))*(.55+.45*Math.sin(t*1.3+Math.sin(t*.7))); l*=.50+.85*s; c*=.62+.75*s }
    V.vel+=(ve-V.vel)*k(V.estado==='fora'?.7:2.2); V.luz+=(l-V.luz)*k(V.estado==='falando'?16:V.estado==='fora'?1.1:5); V.nuc+=(c-V.nuc)*k(V.estado==='falando'?16:V.estado==='fora'?1.1:5); V.ali+=(al-V.ali)*k(2.6); U.esfera.value=V.luz; U.nucleo.value=V.nuc; { const b=(TAM[V.estado]||1)*(V.estado==='falando'||V.estado==='esperando'?.90+.16*V.luz/lu:1); V.tam=(V.tam||1)+(b-(V.tam||1))*k(9); grupo.sol?.scale.setScalar(V.tam) }
    for(const a in giros){ ang[a]+=giros[a][1]*V.vel*dt; if(grupo[a]){ q.setFromAxisAngle(giros[a][0],ang[a]); grupo[a].quaternion.copy(q).slerp(I,V.ali*V.ali*(3-2*V.ali)) } } };
  return V }
