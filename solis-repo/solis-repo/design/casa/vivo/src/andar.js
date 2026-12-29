// O corpo: anda pela casa, pela varanda, pelo terreiro e pelo píer, desvia do que está no chão e sobe a escada de mão do jirau.
// Medidas em metros, no eixo do Blender (y = fundo).
import * as THREE from 'three/webgpu';
export function andar(cam,A,tela){
  const c={x:-3.55,y:-9.0,z:-.51,olho:1.66,g:Math.PI-.36,i:.06,vx:0,vy:0,passo:0,preso:false,ao:null},K={};
  const N=A.nx*A.ny,H=new Int16Array(Uint8Array.from(atob(A.alt),q=>q.charCodeAt(0)).buffer),EX=A.esc[0],E0=A.esc[1]-.22,E1=A.esc[2]+.10,cel=(x,y)=>{ const i=Math.floor((x-A.x0)/A.p),j=Math.floor((y-A.y0)/A.p); return i>=0&&j>=0&&i<A.nx&&j<A.ny?j*A.nx+i:-1 };
  const RO=[[1,0],[-1,0],[0,1],[0,-1],[.7,.7],[-.7,.7],[.7,-.7],[-.7,-.7]];
  // o corpo cabe aqui? em volta do pé não pode ter parede nem degrau alto demais
  const chaoEm=(x,y,z,r=.19)=>{ const k=cel(x,y); if(k<0||H[k]===-32768) return null; const h=H[k]/1000; if(Math.abs(h-z)>.30) return null; for(const [a,b] of RO){ const q=cel(x+a*r,y+b*r); if(q<0||H[q]===-32768) return null } let s=h*2,n=2; for(const [a,b] of RO.slice(0,4)){ const v=H[cel(x+a*.08,y+b*.08)]; if(v!==-32768&&Math.abs(v/1000-h)<.06){ s+=v/1000;n++ } } return s/n };
  const jirau=(x,y)=>{ for(const [a,b] of [[0,0],...RO]){ const q=cel(x+a*.15,y+b*.15); if(q<0||A.jir[q]!=='1') return false } return true };
  // a escada de mão: dentro dela só vale o degrau; sobe-se andando devagar pra frente
  const naEscada=(x,y)=>Math.abs(x-EX)<.27&&y>E0&&y<E1,degrau=y=>A.p0+(A.mez-A.p0)*Math.max(0,Math.min(1,(y-A.esc[1])/(A.esc[2]-A.esc[1])));
  const chao=(x,y,z)=>{ if(naEscada(x,y)){ const e=degrau(y); if(Math.abs(e-z)<.62) return e; if(z>A.p0+.3) return null } if(z>A.mez-.35){ if(jirau(x,y)) return A.mez; if(Math.abs(x-EX)<.27&&y>=E1-.02&&y<A.esc[2]+.55) return A.mez; return null } return z>A.p0+.35?null:chaoEm(x,y,z) };
  c.madeira=(x,y)=>{ const k=cel(x,y); return c.z>A.p0+.3||k>=0&&A.mad[k]==='1' };
  addEventListener('keydown',e=>{ K[e.code]=1; if(['Space','ArrowUp','ArrowDown'].includes(e.code)) e.preventDefault() }); addEventListener('keyup',e=>K[e.code]=0); addEventListener('blur',()=>{for(const k in K)K[k]=0});
  const gira=(dx,dy,s=.0021)=>{ c.g-=dx*s; c.i=Math.max(-1.45,Math.min(1.45,c.i-dy*s)) };
  document.addEventListener('pointerlockchange',()=>{ c.preso=document.pointerLockElement===tela; document.body.classList.toggle('dentro',c.preso||c.toque) });
  addEventListener('mousemove',e=>{ if(c.preso) gira(e.movementX,e.movementY); else if(c.arrasta) gira(e.movementX,e.movementY,.003) });
  c.entra=()=>{ c.aoEntrar?.(); document.body.classList.add('dentro'); try{ const r=tela.requestPointerLock(); r?.catch?.(()=>{c.toque=true}) }catch{ c.toque=true } }; tela.addEventListener('pointerdown',e=>{ if(e.pointerType==='touch'||c.fora) return; if(!c.preso){ c.arrasta=true; c.entra() } }); addEventListener('pointerup',()=>c.arrasta=false);
  const dedos={}; let anda=[0,0]; tela.addEventListener('touchstart',e=>{ if(!c.toque){ c.toque=true; c.aoEntrar?.(); document.body.classList.add('dentro') } for(const t of e.changedTouches) dedos[t.identifier]={x:t.clientX,y:t.clientY,x0:t.clientX,y0:t.clientY,esq:t.clientX<innerWidth*.42}; e.preventDefault() },{passive:false}); tela.addEventListener('touchmove',e=>{ for(const t of e.changedTouches){ const d=dedos[t.identifier]; if(!d) continue; if(d.esq) anda=[Math.max(-1,Math.min(1,(t.clientX-d.x0)/60)),Math.max(-1,Math.min(1,(d.y0-t.clientY)/60))]; else gira(t.clientX-d.x,t.clientY-d.y,.005); d.x=t.clientX; d.y=t.clientY } e.preventDefault() },{passive:false}); const solta=e=>{ for(const t of e.changedTouches){ if(dedos[t.identifier]?.esq) anda=[0,0]; delete dedos[t.identifier] } }; tela.addEventListener('touchend',solta); tela.addEventListener('touchcancel',solta);
  c.poe=(x,y,z)=>{ c.x=x;c.y=y;c.z=c.alvo=z;c.vx=c.vy=0 };
  c.passo=dt=>{ let f=(K.KeyW||K.ArrowUp?1:0)-(K.KeyS||K.ArrowDown?1:0)+anda[1],l=(K.KeyD||K.ArrowRight?1:0)-(K.KeyA||K.ArrowLeft?1:0)+anda[0]; const n=Math.hypot(f,l); if(n>1){f/=n;l/=n} const v=(K.ShiftLeft?3.4:1.65)*(naEscada(c.x,c.y)&&c.alvo>A.p0+.02&&c.alvo<A.mez-.02?.30:1);
    // olhar: g=π olha pro fundo (+y do Blender)
    const tx=(Math.cos(c.g)*-l-Math.sin(c.g)*-f)*v,ty=(-Math.cos(c.g)*f-Math.sin(c.g)*l)*v; const a=1-Math.exp(-dt*(n>.01?9:12)); c.vx+=(tx-c.vx)*a; c.vy+=(ty-c.vy)*a;
    const tenta=(x,y)=>{ const h=chao(x,y,c.z); if(h===null) return false; c.x=x;c.y=y;c.alvo=h; return true }; if(c.trava||c.fora){c.vx=0;c.vy=0} const dx=c.vx*dt,dy=c.vy*dt; if(!tenta(c.x+dx,c.y+dy)){ if(!tenta(c.x+dx,c.y)) c.vx*=.2; if(!tenta(c.x,c.y+dy)) c.vy*=.2 }
    c.z+=((c.alvo??c.z)-c.z)*(1-Math.exp(-dt*14)); const vel=Math.hypot(c.vx,c.vy),ant=c.anda||0; c.anda=ant+vel*dt*(K.ShiftLeft?.8:1.05); if(Math.floor(c.anda/.78)>Math.floor(ant/.78)&&vel>.4) c.som?.(c.madeira(c.x,c.y)?'madeira':'grama',vel);
    const b=Math.min(1,vel/1.7),q=c.anda/.78*Math.PI; cam.position.set(c.x+Math.cos(c.g)*Math.sin(q)*.008*b,c.z+c.olho+Math.abs(Math.sin(q))*-.016*b,-c.y); cam.rotation.set(c.i,c.g-Math.PI,Math.sin(q)*.0016*b,'YXZ') };
  return c;
}
