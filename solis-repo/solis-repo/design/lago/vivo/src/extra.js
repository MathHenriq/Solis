// O que só o lago tem de vivo: o castelo no céu, as nuvens que passam por ele, os dois sóis (o do topo e o da empena do prédio) e quem está trabalhando.
import * as THREE from 'three/webgpu';
import {Fn,uv,vec2,vec3,vec4,float,texture,uniform,positionGeometry,cameraPosition,mix,clamp,smoothstep,exp,length} from 'three/tsl';
import {U} from './luz.js'; import {RUIDO} from './materiais.js';
// quem mora em cada andar (o mesmo da lista do prédio, em docs/ESCRITORIO.md) e quanto acende o andar de quem não está trabalhando
const ANDAR={gerente:0,manager:0,vigia:0,ed:1,assessor:2,eva:3,atlas:4,athena:4,nexus:5,sentinel:5},BAIXA=.14,PULSO={parado:[.22,.05],pensando:[1.3,.22],trabalhando:[.8,.16],ouvindo:[.5,.30],falando:[2.6,.26],esperando:[.35,.35]};
export async function extra({cena,A,baixa}){
  const C=A.castelo,q2=x=>x.mul(x),casa=/^(localhost|127\.|\[::1\]|tauri)/.test(location.hostname),pulso=uniform(1),grupo=[]; let est='parado',V=null,som=1,fase=0;
  // as fotos do castelo, uma por hora, tiradas do meio do lago (o castelo está em fonte/castelo/, no link do andar 1). A cor vem em raiz quadrada; o contorno é o mesmo nas três
  const fotos=await Promise.all(['sol','chuva','noite'].map(async n=>{ const b=await createImageBitmap(new Blob([await baixa(`castelo_${n}.webp`,2)],{type:'image/webp'}),{premultiplyAlpha:'none',colorSpaceConversion:'none',imageOrientation:'none'}),t=new THREE.Texture(b); t.colorSpace=THREE.NoColorSpace; t.flipY=false; t.generateMipmaps=true; t.minFilter=THREE.LinearMipmapLinearFilter; t.magFilter=THREE.LinearFilter; t.anisotropy=4; t.needsUpdate=true; return t }));
  // a placa é maior que a foto, pra sobrar nuvem em volta. Ela anda com quem olha, na proporção da distância: de perto ou no reflexo, fica no lugar certo
  const LX=2.1,LY=1.30,g=new THREE.PlaneGeometry(C.larg*LX,C.alt*LY),m=new THREE.MeshBasicNodeMaterial({transparent:true,depthWrite:false,side:THREE.DoubleSide}),K=.118,O=vec3(...C.onde),dir=vec3(...C.lado),cima=vec3(...C.cima);
  m.positionNode=cameraPosition.add(O.add(dir.mul(positionGeometry.x)).add(cima.mul(positionGeometry.y)).sub(cameraPosition).mul(K));
  const w=[U.dia,U.chuva,U.noite],cor=L=>L.reduce((s,c,i)=>s.add(vec3(...c).mul(w[i])),vec3(0)),ar=C.alt/C.larg,brilho=C.brilho.reduce((s,b,i)=>s.add(w[i].mul(b)),float(0));
  const no=Fn(()=>{ const q=uv().sub(.5).mul(vec2(LX,LY)).toVar(),u=vec2(q.x.add(.5),float(.5).sub(q.y)),den=smoothstep(.5,.496,q.x.abs()).mul(smoothstep(.5,.497,q.y.abs())).toVar(),c=vec3(0).toVar(),al=float(0).toVar(); fotos.forEach((t,i)=>{ const x=texture(t,u); c.addAssign(x.rgb.mul(x.rgb).mul(C.max[i]).mul(w[i])); al.addAssign(x.a.mul(w[i])) }); c.mulAssign(den); al.mulAssign(den);
    const s=length(q.sub(vec2(C.sol[0]-.5,.5-C.sol[1])).mul(vec2(1,ar))).toVar(),aura=exp(s.mul(-150)).mul(.75).add(exp(s.mul(-38)).mul(.16)).mul(pulso).mul(U.chuva.mul(-.93).add(1)).toVar();
    // nuvem: duas camadas de ruído que andam em passos diferentes, cheias no pé da pedra, ralas na cintura, e a luz vem do lado do sol
    const p=vec2(q.x,q.y.mul(ar)).toVar(),t=U.tempo,cam=(e,v,o,dx)=>{ const z=p.mul(vec2(.62,1.5)).mul(e).add(vec2(t.mul(v).add(o).add(dx),o*1.7+dx*.6)); return texture(RUIDO,z).r.mul(.62).add(texture(RUIDO,z.mul(2.7).add(.31)).g.mul(.26)).add(texture(RUIDO,z.mul(6.3).add(t.mul(v*.7))).r.mul(.12)) },
      pe=exp(q2(p.y.add(.60).div(.15)).negate()).mul(1).add(exp(q2(p.y.add(.33).div(.05)).negate()).mul(.52).mul(smoothstep(.12,.42,p.x.abs()))).add(exp(q2(p.y.sub(.14).div(.035)).negate()).mul(.36)),lat=smoothstep(1.02,.45,p.x.abs()),dens=(a)=>smoothstep(.62,1.05,a.mul(.95).add(pe.mul(lat).mul(.62))),
      a1=cam(1.05,.00042,.13,0).toVar(),a2=cam(1.75,.00078,.71,0).toVar(),luz=n=>clamp(n.mul(7).add(.52),0,1),l1=luz(a1.sub(cam(1.05,.00042,.13,C.solx*.035))),l2=luz(a2.sub(cam(1.75,.00078,.71,C.solx*.03))),nl=cor(C.nuvem.map(x=>x[0])),ns=cor(C.nuvem.map(x=>x[1]));
    // quem está na beira da placa tem de acabar em nada
    const bei=smoothstep(LX/2,LX/2-.16,q.x.abs()).mul(smoothstep(LY/2,LY/2-.06,q.y.abs())),n1=dens(a1).mul(.86).mul(bei).toVar(),n2=dens(a2).mul(.62).mul(bei).toVar();
    // de trás pra frente: nuvem de trás, castelo, auréola do sol, nuvem da frente (que cobre só o pé)
    const fr=smoothstep(.02,-.30,p.y),r=vec4(mix(ns,nl,l2),1).mul(n2).toVar(); r.assign(vec4(c.mul(al),al).add(r.mul(al.oneMinus()))); r.addAssign(vec4(vec3(1,.62,.27).mul(aura).mul(brilho),0)); const k=n1.mul(fr); r.assign(vec4(mix(ns,nl,l1),1).mul(k).add(r.mul(k.oneMinus()))); return r })();
  // a cor já vem multiplicada pelo quanto cobre: a auréola soma sem tapar
  m.fragmentNode=no; m.blending=THREE.CustomBlending; m.blendSrc=THREE.OneFactor; m.blendDst=THREE.OneMinusSrcAlphaFactor; m.blendSrcAlpha=THREE.ZeroFactor; m.blendDstAlpha=THREE.OneFactor;
  const o=new THREE.Mesh(g,m); o.name='castelo'; o.frustumCulled=false; o.renderOrder=-8; o.userData={reflete:1}; cena.add(o); grupo.push(o);
  // no Solis dele, o servidor diz quem está trabalhando; no link não há servidor, e a verdade é ninguém
  const pergunta=async()=>{ try{ const r=await fetch('/lugar'); if(!r.ok) return; const j=await r.json(); est=j.solis?.estado||'parado'; const L=Array(13).fill(0); for(let i=0;i<7;i++) L[i]=BAIXA; if(est!=='parado') L[6]=1; for(const a of j.agentes||[]){ const k=ANDAR[(a.nome||'').toLowerCase()]; if(k!=null&&a.estado&&a.estado!=='parado'&&['trabalhando','esperando'].includes(a.estado)) L[k]=1 } L[12]=BAIXA; V=L }catch{} };
  if(casa){ await pergunta(); setInterval(pergunta,3000) }
  return {extras:grupo,verdade:()=>V||Array(13).fill(0),temVerdade:()=>!!V,passo(t,dt){ const [v,a]=PULSO[est]||PULSO.parado; fase+=dt*v; som+=(a-som)*(1-Math.exp(-dt*1.5)); const k=1+Math.sin(fase*Math.PI*2)*som; pulso.value=k; U.astro.value=k } } }
