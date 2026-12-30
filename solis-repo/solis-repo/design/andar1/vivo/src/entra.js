// O andar 1. A vila continua a página dela; este arquivo a abraça: prepara o chão e a luz de fora, entrega os ganchos e só então a liga.
import * as THREE from 'three/webgpu'; import {T,alt,carregaTerra,dentroVila,beira,rocha,trilha,relva,D} from './base.js'; import {F,U,LUZ,preparaSombra,preparaAr} from './luzfora.js'; import {chao,tapete,PISA} from './chao.js'; import {arvores,filtraVila} from './arvores.js'; import {lugares,abre,lumes,PECA} from './lugares.js'; import {vive} from './vive.js';
const Q=new URLSearchParams(location.search),TN=['relva_c','relva_n','rocha_c','rocha_n','musgo_c','musgo_n','muro_c','muro_n','pedra_a_c','pedra_a_n','pedra_b_c','pedra_b_n','pedra_d_c','pedra_d_n','toco_c','toco_n'];
const Mu=globalThis.MUNDO={T,alt}; let M=null;
Mu.longe=cam=>-cam.position.z>48||cam.position.x>30&&-cam.position.z>34;
Mu.sol=({R,cena,gl})=>preparaSombra(R,cena,gl); Mu.mata=filtraVila;
// onde se pisa: na vila vale a máscara dela; no fim da rua, o campo assume
const NOVO=(x,y)=>!(x<-46.4&&y<24)&&!(y<11.2&&x<-20)&&!dentroVila(x,y-(x<-31?19:14)+(x<-31?0:0));
Mu.chao=(x,y,z,r)=>{ if(!M||!NOVO(x,y)) return undefined; const h=alt(x,y); if(beira(x,y)<2.2) return null; const e=.55,gx=(alt(x+e,y)-alt(x-e,y))/(2*e),gy=(alt(x,y+e)-alt(x,y-e))/(2*e); if(z!=null&&Math.hypot(gx,gy)>1.25&&h>z-.02) return null; if(M.barra(x,y,r)) return null; return h };
Mu.piso=(x,y)=>NOVO(x,y)&&M?(rocha(x,y)>.5?'pedra':'terra'):null;
Mu.ritmo=(corre,c)=>M?.ritmo?M.ritmo(corre,c):corre?(dentroVila(c.x,c.y-14)?4.4:6.4):1.9;
Mu.monta=async X=>{ const {R,cena,cam,tex,A,VJ,malhas,extras,V8,V,k2:_,corpo,T:tempo}=X; const {KTX2Loader}=await import('three/addons/loaders/KTX2Loader.js'),k2=new KTX2Loader().setTranscoderPath(new URL('lib/',location.href).href).setWorkerLimit(4); k2.detectSupport(R); const TX={};
  await Promise.all([preparaAr(A.fases,['sol','chuva','noite']),...TN.map(async n=>{ const t=await k2.loadAsync(`${D}tex/${n}.ktx2`); t.wrapS=t.wrapT=THREE.RepeatWrapping; t.anisotropy=8; t.colorSpace=/_n$/.test(n)?THREE.NoColorSpace:THREE.SRGBColorSpace; t.needsUpdate=true; TX[n]=t })]);
  // o terreno da vila acaba onde o novo começa; as plantas dela que sobraram na serra sobem com o chão
  const dela=[...malhas]; for(const o of dela) if(/^terreno/.test(o.name)){ const g=o.geometry,p=g.attributes.position.array,I=g.index.array,O=[]; for(let i=0;i<I.length;i+=3){ let f=true; for(let k=0;k<3;k++){ const x=p[I[i+k]*3],y=-p[I[i+k]*3+2]; if(dentroVila(x,y)) f=false } if(!f) O.push(I[i],I[i+1],I[i+2]) } g.setIndex(new THREE.BufferAttribute(new Uint32Array(O),1)) }
  for(const s of V8.S) for(let i=0;i<s.n;i++){ const p=i*s.str,x=s.P[p],y=-s.P[p+2]; if(y>29) s.P[p+1]=alt(x,y)-.02; if(y>15&&Math.hypot(x+41,y-19)<4.2) s.P[p+3]=0 }
  const C=chao(cena,tex,TX); for(const o of C.L) malhas.push(o); const forte=Q.has('leve')?.62:1,G=tapete(cena,forte); extras.push(...G.L); const Av=arvores(cena,{tex,VJ,V8}); extras.push(Av.o); for(const l of Av.L) for(const m of l.ms) if(!m.userData.gemeo) extras.push(m);
  const gl=await abre(k2,'coisas.glb'),P={}; gl.scene.updateMatrixWorld(true); gl.scene.traverse(o=>{ if(!o.isMesh) return; const junto=o.parent&&o.parent!==gl.scene&&o.parent.isGroup,n=junto?o.parent.name+':'+o.material.name:o.name,q=new THREE.Mesh(o.geometry); o.matrixWorld.decompose(q.position,q.quaternion,q.scale); let k=n; while(P[k]) k+='_'; q.name=k; q.material=o.material; P[k]=q }); Object.assign(PECA,P);
  M=await vive({...X,TX,P,k2,C,G,Av,lugares,Q,abre:u=>abre(k2,u)}); Mu.M=M; k2.dispose?.();
  const ceu=cena.userData.ceu,F0=V.F,passo0=F0.passo.bind(F0); F0.passo=(a,b)=>{ const p=ceu.position.clone(),e=ceu.scale.x; ceu.position.set(0,0,0); ceu.scale.setScalar(1); ceu.updateMatrixWorld(); const r=passo0(a,b); ceu.position.copy(p); ceu.scale.setScalar(e); ceu.updateMatrixWorld(); return r };
  let some=null; Mu.antes=(cam,foto)=>{ F.olho.value.copy(cam.position); cam.getWorldDirection(F.frente.value); ceu.position.copy(cam.position); ceu.scale.setScalar(4.6); ceu.updateMatrixWorld(); const x=cam.position.x,y=-cam.position.z,l=y>118||x>230; if(l!==some){ some=l; for(const o of dela) if(!o.userData.verde) o.userData.vis=!l; X.M8&&(X.M8.o.visible=!l) } PISA.value.set(foto?0:cam.position.x,foto?-999:cam.position.y-1.68,foto?0:cam.position.z); C.passo(cam); Av.passo(cam,foto); const campo=y>12||x>-20; G.L.forEach(o=>o.visible=campo); lumes(cam,U.tempo.value); M.antes?.(cam,foto); F.sombra(cam,foto) };
  Mu.passo=(dt,t)=>M.passo(dt,t); V.Mu=Mu; V.T1=T; V.alt=alt };
await carregaTerra(); await import('../../../cidade/vivo/src/main.js');
