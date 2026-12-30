// O corpo: anda pela rua, pelas calçadas, pelo jardim e pela trilha, e desvia do que está no chão. Metros, no eixo do Blender (y = norte).
import * as THREE from 'three/webgpu';
export function andar(cam,A,H,tela){
  const c={x:-52.5,y:15.2,z:.2,olho:1.68,g:Math.PI/2+.03,i:.03,vx:0,vy:0,passo:0,preso:false},K={},cel=(x,y)=>{ const i=Math.floor((x-A.x0)/A.p),j=Math.floor((y-A.y0)/A.p); return i>=0&&j>=0&&i<A.nx&&j<A.ny?j*A.nx+i:-1 },RO=[[1,0],[-1,0],[0,1],[0,-1],[.7,.7],[-.7,.7],[.7,-.7],[-.7,-.7]];
  // o corpo cabe aqui? em volta do pé não pode ter parede nem degrau alto demais
  const chao=(x,y,z,r=.21)=>{ const k=cel(x,y); if(k<0||H[k]===-32768) return null; const h=H[k]/1000; if(Math.abs(h-z)>.30) return null; for(const [a,b] of RO){ const q=cel(x+a*r,y+b*r); if(q<0||H[q]===-32768) return null } let s=h*2,n=2; for(const [a,b] of RO.slice(0,4)){ const v=H[cel(x+a*.1,y+b*.1)]; if(v!==-32768&&Math.abs(v/1000-h)<.06){ s+=v/1000;n++ } } return s/n };
  c.piso=()=>c.x>-46.5||c.y<11?Math.abs(c.x+75.8)<.9&&c.y>4?'pedra':'terra':'pedra';
  addEventListener('keydown',e=>{ K[e.code]=1; if(['Space','ArrowUp','ArrowDown'].includes(e.code)) e.preventDefault() }); addEventListener('keyup',e=>K[e.code]=0); addEventListener('blur',()=>{for(const k in K)K[k]=0});
  const gira=(dx,dy,s=.0021)=>{ c.g-=dx*s; c.i=Math.max(-1.45,Math.min(1.45,c.i-dy*s)) };
  document.addEventListener('pointerlockchange',()=>{ c.preso=document.pointerLockElement===tela; document.body.classList.toggle('dentro',c.preso||!!c.toque) });
  addEventListener('mousemove',e=>{ if(c.preso) gira(e.movementX,e.movementY); else if(c.arrasta) gira(e.movementX,e.movementY,.003) });
  c.entra=()=>{ c.aoEntrar?.(); document.body.classList.add('dentro'); try{ const r=tela.requestPointerLock(); r?.catch?.(()=>{c.toque=true}) }catch{ c.toque=true } }; tela.addEventListener('pointerdown',e=>{ if(e.pointerType==='touch') return; if(!c.preso){ c.arrasta=true; c.entra() } }); addEventListener('pointerup',()=>c.arrasta=false);
  const dedos={}; let anda=[0,0]; tela.addEventListener('touchstart',e=>{ if(!c.toque){ c.toque=true; c.aoEntrar?.(); document.body.classList.add('dentro') } for(const t of e.changedTouches) dedos[t.identifier]={x:t.clientX,y:t.clientY,x0:t.clientX,y0:t.clientY,esq:t.clientX<innerWidth*.42}; e.preventDefault() },{passive:false}); tela.addEventListener('touchmove',e=>{ for(const t of e.changedTouches){ const d=dedos[t.identifier]; if(!d) continue; if(d.esq) anda=[Math.max(-1,Math.min(1,(t.clientX-d.x0)/60)),Math.max(-1,Math.min(1,(d.y0-t.clientY)/60))]; else gira(t.clientX-d.x,t.clientY-d.y,.005); d.x=t.clientX; d.y=t.clientY } e.preventDefault() },{passive:false}); const solta=e=>{ for(const t of e.changedTouches){ if(dedos[t.identifier]?.esq) anda=[0,0]; delete dedos[t.identifier] } }; tela.addEventListener('touchend',solta); tela.addEventListener('touchcancel',solta);
  c.poe=(x,y,g)=>{ const k=cel(x,y); c.x=x;c.y=y;c.z=c.alvo=k<0||H[k]===-32768?.2:H[k]/1000;c.vx=c.vy=0; if(g!=null) c.g=g }; c.cabe=(x,y,z)=>chao(x,y,z);
  c.passo=dt=>{ let f=(K.KeyW||K.ArrowUp?1:0)-(K.KeyS||K.ArrowDown?1:0)+anda[1],l=(K.KeyD||K.ArrowRight?1:0)-(K.KeyA||K.ArrowLeft?1:0)+anda[0]; const n=Math.hypot(f,l); if(n>1){f/=n;l/=n} const v=K.ShiftLeft?4.2:1.75;
    // olhar: g=π olha pro norte (+y do Blender), g=π/2 pro oeste... o mesmo da casa
    const tx=(Math.cos(c.g)*-l-Math.sin(c.g)*-f)*v,ty=(-Math.cos(c.g)*f-Math.sin(c.g)*l)*v; const a=1-Math.exp(-dt*(n>.01?9:12)); c.vx+=(tx-c.vx)*a; c.vy+=(ty-c.vy)*a;
    const tenta=(x,y)=>{ const h=chao(x,y,c.z); if(h===null) return false; c.x=x;c.y=y;c.alvo=h; return true }; if(c.trava){c.vx=0;c.vy=0} const dx=c.vx*dt,dy=c.vy*dt; if(!tenta(c.x+dx,c.y+dy)){ if(!tenta(c.x+dx,c.y)) c.vx*=.2; if(!tenta(c.x,c.y+dy)) c.vy*=.2 }
    c.z+=((c.alvo??c.z)-c.z)*(1-Math.exp(-dt*14)); const vel=Math.hypot(c.vx,c.vy),ant=c.anda||0; c.anda=ant+vel*dt*(K.ShiftLeft?.72:1.02); if(Math.floor(c.anda/.78)>Math.floor(ant/.78)&&vel>.4) c.som?.(c.piso(),vel);
    const b=Math.min(1,vel/1.7),q=c.anda/.78*Math.PI; cam.position.set(c.x+Math.cos(c.g)*Math.sin(q)*.008*b,c.z+c.olho+Math.abs(Math.sin(q))*-.016*b,-c.y); cam.rotation.set(c.i,c.g-Math.PI,Math.sin(q)*.0016*b,'YXZ') };
  return c;
}
