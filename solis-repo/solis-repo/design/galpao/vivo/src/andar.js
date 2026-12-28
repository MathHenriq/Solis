// O corpo: anda, desvia do que está no chão, sobe a escada caracol. Medidas em metros, no eixo do Blender (y = fundo).
import * as THREE from 'three/webgpu';
export function andar(cam,A,tela){
  const c={x:0,y:-2.25,z:0,olho:1.68,g:Math.PI,i:-.02,vx:0,vy:0,passo:0,preso:false,ao:null},K={},ESC={x:2.57,y:6.63,r:.86,n:14,a0:-200,d:23,h:2.78/14};
  const cel=(m,x,y)=>{ const i=Math.floor((x-A.x0)/A.p),j=Math.floor((y-A.y0)/A.p); return i>=0&&j>=0&&i<A.nx&&j<A.ny&&A[m][j*A.nx+i]==='1' };
  const livre=(m,x,y,r=.2)=>{ for(const [a,b] of [[0,0],[1,0],[-1,0],[0,1],[0,-1],[.7,.7],[-.7,.7],[.7,-.7],[-.7,-.7]]) if(!cel(m,x+a*r,y+b*r)) return false; return true };
  // escada: dentro do corrimão vale a rampa dos degraus; por fora, só a boca de baixo (primeiros degraus) e a de cima (último)
  const degrau=(x,y)=>{ const dx=x-ESC.x,dy=y-ESC.y,d=Math.hypot(dx,dy); if(d<.24||d>1.16) return null; let g=(Math.atan2(dy,dx)*180/Math.PI-ESC.a0+ESC.d/2)%360; if(g<0) g+=360; let k=g/ESC.d; if(k>14.9) k-=360/ESC.d; const fora=d>.80,p=Math.max(0,1-(d-.80)/.36); if(fora&&k>2.2&&k<12.9) return null; return Math.max(0,Math.min(ESC.n,k+.5))*ESC.h*(fora&&k<=2.2?p:1) };
  // em que altura o pé pode ficar em (x,y), partindo da altura z
  const chao=(x,y,z)=>{ const op=[]; const e=degrau(x,y); if(e!==null&&Math.abs(e-z)<.5) op.push(e); if(z<.6&&livre('chao',x,y)) op.push(0); if(z>2.2&&livre('mez',x,y,.12)) op.push(2.78); if(!op.length) return null; return op.reduce((a,b)=>Math.abs(b-z)<Math.abs(a-z)?b:a) };
  addEventListener('keydown',e=>{ K[e.code]=1; if(['Space','ArrowUp','ArrowDown'].includes(e.code)) e.preventDefault() }); addEventListener('keyup',e=>K[e.code]=0); addEventListener('blur',()=>{for(const k in K)K[k]=0});
  const gira=(dx,dy,s=.0021)=>{ c.g-=dx*s; c.i=Math.max(-1.45,Math.min(1.45,c.i-dy*s)) };
  document.addEventListener('pointerlockchange',()=>{ c.preso=document.pointerLockElement===tela; document.body.classList.toggle('dentro',c.preso||c.toque) });
  addEventListener('mousemove',e=>{ if(c.preso) gira(e.movementX,e.movementY); else if(c.arrasta) gira(e.movementX,e.movementY,.003) });
  c.entra=()=>{ c.aoEntrar?.(); document.body.classList.add('dentro'); try{ const r=tela.requestPointerLock(); r?.catch?.(()=>{c.toque=true}) }catch{ c.toque=true } }; tela.addEventListener('pointerdown',e=>{ if(e.pointerType==='touch'||c.fora) return; if(!c.preso){ c.arrasta=true; c.entra() } }); addEventListener('pointerup',()=>c.arrasta=false);
  const dedos={}; let anda=[0,0]; tela.addEventListener('touchstart',e=>{ if(!c.toque){ c.toque=true; c.aoEntrar?.(); document.body.classList.add('dentro') } for(const t of e.changedTouches) dedos[t.identifier]={x:t.clientX,y:t.clientY,x0:t.clientX,y0:t.clientY,esq:t.clientX<innerWidth*.42}; e.preventDefault() },{passive:false}); tela.addEventListener('touchmove',e=>{ for(const t of e.changedTouches){ const d=dedos[t.identifier]; if(!d) continue; if(d.esq) anda=[Math.max(-1,Math.min(1,(t.clientX-d.x0)/60)),Math.max(-1,Math.min(1,(d.y0-t.clientY)/60))]; else gira(t.clientX-d.x,t.clientY-d.y,.005); d.x=t.clientX; d.y=t.clientY } e.preventDefault() },{passive:false}); const solta=e=>{ for(const t of e.changedTouches){ if(dedos[t.identifier]?.esq) anda=[0,0]; delete dedos[t.identifier] } }; tela.addEventListener('touchend',solta); tela.addEventListener('touchcancel',solta);
  c.poe=(m,x,y,z)=>{ for(let r=0;r<.7;r+=.08) for(let a=0;a<6.3;a+=.7){ const X=x+Math.cos(a)*r,Y=y+Math.sin(a)*r; if(livre(m,X,Y,m==='mez'?.12:.2)){ c.x=X;c.y=Y;c.z=c.alvo=z;c.vx=c.vy=0; return true } } return false };
  c.passo=dt=>{ let f=(K.KeyW||K.ArrowUp?1:0)-(K.KeyS||K.ArrowDown?1:0)+anda[1],l=(K.KeyD||K.ArrowRight?1:0)-(K.KeyA||K.ArrowLeft?1:0)+anda[0]; const n=Math.hypot(f,l); if(n>1){f/=n;l/=n} const v=(K.ShiftLeft?3.6:1.75);
    // olhar: g=π olha pro fundo (+y do Blender)
    const tx=(Math.cos(c.g)*-l-Math.sin(c.g)*-f)*v,ty=(-Math.cos(c.g)*f-Math.sin(c.g)*l)*v; const a=1-Math.exp(-dt*(n>.01?9:12)); c.vx+=(tx-c.vx)*a; c.vy+=(ty-c.vy)*a;
    const tenta=(x,y)=>{ const h=chao(x,y,c.z); if(h===null) return false; c.x=x;c.y=y;c.alvo=h; return true }; if(c.trava||c.fora){c.vx=0;c.vy=0} const dx=c.vx*dt,dy=c.vy*dt; if(!tenta(c.x+dx,c.y+dy)){ if(!tenta(c.x+dx,c.y)) c.vx*=.2; if(!tenta(c.x,c.y+dy)) c.vy*=.2 }
    c.z+=((c.alvo??c.z)-c.z)*(1-Math.exp(-dt*14)); const vel=Math.hypot(c.vx,c.vy),ant=c.anda||0; c.anda=ant+vel*dt*(K.ShiftLeft?.8:1.05); if(Math.floor(c.anda/.78)>Math.floor(ant/.78)&&vel>.4) c.som?.(c.z>.05&&c.z<2.7?'metal':'madeira',vel);
    const b=Math.min(1,vel/1.7),q=c.anda/.78*Math.PI; cam.position.set(c.x+Math.cos(c.g)*Math.sin(q)*.008*b,c.z+c.olho+Math.abs(Math.sin(q))*-.016*b,-c.y); cam.rotation.set(c.i,c.g-Math.PI,Math.sin(q)*.0016*b,'YXZ') };
  return c;
}
