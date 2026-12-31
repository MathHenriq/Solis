// O solzinho: o Solis andando junto. Flutua do lado de quem anda e ilumina o que está perto. O jeito dele é o estado de verdade do Solis (GET /lugar): chamado,
// chega perto e escuta; pensando, gira devagar; falando, os raios batem. A voz é a do app, no mesmo PC. Sem servidor ele só acompanha.
// Serve a qualquer lugar em three.js: nada aqui depende do motor da vila (a casa da PSIA usa este mesmo arquivo).
import * as THREE from 'three/webgpu'; import {Fn,uv,uniform,length,smoothstep,atan,texture,vec2,vec3,vec4,mix,max,dot} from 'three/tsl';
// a luz que ele joga em volta. Quem desenha a superfície soma luzDele(ponto, normal) na luz que chega; sem ele a força é zero e nada muda
export const SOLZ={p:uniform(new THREE.Vector3()),f:uniform(0)}; export const luzDele=(p,n)=>{ const d=SOLZ.p.sub(p).toVar(),q=dot(d,d).toVar(); return vec3(1,.60,.25).mul(SOLZ.f).mul(max(dot(n,d.div(q.sqrt().add(.001))).mul(.85).add(.15),0)).mul(smoothstep(64,16,q)).div(q.add(.12)) };
//          quão longe, quanto pro lado, quanto cresce, raios, giro
export const JEITO={parado:[1.60,.90,1,.25,1],ouvindo:[1.15,.34,1.22,.10,.5],pensando:[1.45,.70,1.05,.45,2.6],trabalhando:[1.60,.90,1,.40,1.8],falando:[1.25,.42,1.15,1,1.2],esperando:[1.20,.40,1.10,.30,1]};
/** o que o Solis está fazendo agora, perguntado ao servidor uma vez por segundo. Fora do PC dele (no link) não há a quem perguntar, e ele descansa; se ninguém responde, pergunta de novo só dali a 15 segundos */
export function estado(){ let est='parado',falta=0; if(/^(localhost|127\.|\[::1\]|tauri)/.test(location.hostname)) setInterval(async()=>{ if(document.hidden||falta&&falta--) return; try{ est=(await (await fetch('/lugar')).json()).solis?.estado||'parado' }catch{ est='parado'; falta=15 } },1000); return ()=>est }
/** ruido: a textura de manchas do lugar; tempo: o relógio; claro(): [quanto ilumina, quanto brilha] nesta hora; livre(x,y,corpo): se cabe ali (parede não); naFoto: posa nas fotos */
export function solzinho(cena,{ruido,tempo,claro,livre,naFoto}){
  const forca=uniform(1),raios=uniform(.25),giro=uniform(0),m=new THREE.MeshBasicNodeMaterial({transparent:true,depthWrite:false}); m.blending=THREE.CustomBlending; m.blendSrc=THREE.OneFactor; m.blendDst=THREE.OneFactor; m.blendSrcAlpha=THREE.ZeroFactor; m.blendDstAlpha=THREE.OneFactor;
  m.fragmentNode=Fn(()=>{ const p=uv().sub(.5).mul(2),d=length(p),a=atan(p.y,p.x),r=texture(ruido,vec2(a.div(6.2832).mul(2).add(giro),d.mul(.35).sub(tempo.mul(.10)))).r,nucleo=smoothstep(.17,.11,d),halo=smoothstep(1,.10,d),raio=smoothstep(.30,.85,r).mul(smoothstep(.62,.16,d)).mul(raios.mul(1.7).add(.25));
    return vec4(mix(vec3(1,.55,.16),vec3(1,.90,.62),nucleo.max(raio.mul(.6))).mul(nucleo.mul(5.5).add(halo.mul(halo).mul(halo).mul(.85)).add(raio.mul(.9))).mul(forca),1) })();
  const o=new THREE.Mesh(new THREE.PlaneGeometry(.46,.46),m); o.frustumCulled=false; o.renderOrder=8; o.name='solzinho'; o.userData={sombra:null,reflete:1}; o.visible=false; cena.add(o);
  const p=o.position,v=new THREE.Vector3(),q=new THREE.Vector3(),J=[...JEITO.parado]; let t=0,novo=true,bate=1;
  const poe=(cam,k)=>{ const [luz,br]=claro(); o.visible=true; o.quaternion.copy(cam.quaternion); o.scale.setScalar(J[2]*k); forca.value=br; raios.value=J[3]*k; SOLZ.p.value.copy(p); SOLZ.f.value=luz*J[2]*k };
  return {o,passo(dt,corpo,cam,est){
    // foto pra conferir contra os quadros sai sem ele; com ?solzinho, ele posa
    if(!corpo){ if(!naFoto){ o.visible=false; SOLZ.f.value=0; return } cam.getWorldDirection(q); p.copy(cam.position).addScaledVector(q,1.6).add(v.set(-q.z,0,q.x).multiplyScalar(-.55)); p.y-=.12; poe(cam,1); return }
    t+=dt; const A=JEITO[est]||JEITO.parado,s=1-Math.exp(-dt*3); for(let i=0;i<5;i++) J[i]+=(A[i]-J[i])*s; giro.value=(giro.value+dt*.045*J[4])%1; bate=est==='falando'?1+.10*Math.sin(t*9)*Math.sin(t*2.3):1;
    const g=corpo.g,fx=Math.sin(g),fy=-Math.cos(g),dx=fx*J[0]-fy*J[1]+Math.sin(t*.7)*.10,dy=fy*J[0]+fx*J[1]+Math.cos(t*.9)*.10; let k=1; if(livre) while(k>.25&&!livre(corpo.x+dx*k,corpo.y+dy*k,corpo)) k-=.15;      // de cara pra parede, ele encosta em você em vez de entrar nela
    q.set(corpo.x+dx*k,corpo.z+1.84+Math.sin(t*1.3)*.06,-(corpo.y+dy*k));
    // uma mola: atrasa um pouco, passa um pouco do ponto e volta. Longe demais (uma porta, um pulo de lugar), ele já aparece do lado
    if(novo||p.distanceTo(q)>14){ p.copy(q); v.set(0,0,0); novo=false } else { const h=Math.min(dt,.05); v.addScaledVector(q.sub(p),h*26); v.multiplyScalar(Math.exp(-h*7.5)); p.addScaledVector(v,h) }
    poe(cam,bate) } } }
