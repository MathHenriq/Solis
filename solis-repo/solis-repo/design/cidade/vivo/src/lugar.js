// O que é só da vila: a rua, as casas dela, por onde se entra e em que hora. O motor (luz, água, espelho, plantas, clima) não sabe nada
// disto, e outro lugar o usa trocando este arquivo e o extra.js pelos dele (../../../lago/vivo/src/).
import * as THREE from 'three/webgpu';
import {vec2,vec3,float,texture,mix,clamp,max,min,select,abs,normalize} from 'three/tsl';
export const RUA={x0:-103.4,x1:-46.6,y0:12.95,y1:19.05,yc:16,face:4.39,z:.2};
export const VISTA={longe:420,ceu:300,agua:[380,264,0,112],primeira:[-75,1.8,-16],arvore:0},COMECO={x:-52.5,y:15.2,z:.2,g:Math.PI/2+.03,i:.03},NEVOA=[[-104,0,-29],[-14,15,-3]];
export const NOME={sol:'Sol',chuva:'Chuva',noite:'Noite'},CHEGA={sol:'O sol volta',chuva:'A chuva chega',noite:'A noite chega'},ACESO={sol:0,chuva:1,noite:1},EXEMPLO='Janelas acesas de exemplo: ninguém mora aqui ainda';
export const piso=c=>c.x>-46.5||c.y<11?Math.abs(c.x+75.8)<.9&&c.y>4?'pedra':'terra':'pedra';
export const espelha=p=>p.x<-45.8&&p.z<-11.4,perto=p=>p.x<-30,veAgua=p=>p.x>-60||p.z>-14.2&&Math.abs(p.x+75.8)<11||p.z>-11.4;       // de onde o espelho do chão e o do lago valem a pena
export const portas=casa=>[{x:-101.2,y:16,r:3.4,t:'O galpão',l:'Enter abre a porta',u:casa?'/galpao/':'https://claude.ai/artifact/XZHoQnjB2foavJ5nYSjVpC'},{x:-7.2,y:-4.0,r:4.2,t:'A casa do lago',l:'Enter entra na casa da PSIA',u:casa?'/casa/':'https://claude.ai/artifact/QuRGQM4wzsmd1t2uXhsNKj'}];
// o escuro de dentro das casas, uma caixa por casa
export const caixas=casas=>casas.map(([s,a,b])=>new THREE.BoxGeometry(b-a-.06,6.8,8.4).translate((a+b)/2,3.5,-(16+s*(4.39+.1+4.2))));
// a chuva só cai onde é aberto: a rua, o jardim e a trilha
export const aberto=p=>abs(p.z.add(16)).lessThan(4.2).or(p.x.greaterThan(-46.4)).or(p.x.greaterThan(-80.4).and(p.x.lessThan(-71.2)).and(p.z.greaterThan(-11.6)));
// a rua que se acende enquanto carrega: uma janela por pedaço que chega
export const arte=()=>[[54,'#8d4034',3],[40,'#b98a78',2],[58,'#7a3a2f',3],[38,'#b9a888',2],[52,'#93483a',3],[40,'#55626e',2],[56,'#84402f',3]].map(([w,c,n],k)=>`<b style="width:${w}px;height:${78+((k*37)%31)}px;--c:${c}">${'<i></i>'.repeat(n*2)}</b>`).join('');
// ---- cada casa tem a sua chave de luz: nítida lá dentro, misturada na rua. 0 a 6 na fileira de cima, 7 a 11 na de baixo, 12 é o galpão
export const QUANTAS=13; const KN=1024,KX0=-127,KX1=-45;
export function chaves(casas,CHAVE){ const kd=new Uint8Array(KN*4),kt=new THREE.DataTexture(kd,KN,1); kt.minFilter=kt.magFilter=THREE.LinearFilter; kt.generateMipmaps=false;
  const de=(s,x)=>x<-103.9?12:casas.findIndex(([q,a,b])=>q===s&&x>=a&&x<b); CHAVE.refaz=()=>{ const F=[new Float32Array(KN),new Float32Array(KN)]; for(let i=0;i<KN;i++){ const x=KX0+(i+.5)/KN*(KX1-KX0); [1,-1].forEach((s,q)=>{ const c=de(s,x); F[q][i]=c<0?-1:CHAVE.n[c] }) } for(const f of F){ let l=0; for(let i=0;i<KN;i++){ if(f[i]<0) f[i]=l; else l=f[i] } }
    const r=Math.round(3.2/(KX1-KX0)*KN); F.forEach((f,q)=>{ let s=0,n=0; for(let i=-r;i<KN;i++){ if(i+r<KN){ s+=f[i+r]; n++ } if(i-r-1>=0){ s-=f[i-r-1]; n-- } if(i>=0){ kd[i*4+q]=Math.round(f[i]*255); kd[i*4+2+q]=Math.round(s/n*255) } } }); kt.needsUpdate=true }; CHAVE.refaz();
  return pB=>{ const t=texture(kt,vec2(clamp(pB.x.sub(KX0).div(KX1-KX0),.001,.999),.5),0),d=pB.y.sub(RUA.yc),norte=d.greaterThan(0),dentro=abs(d).greaterThan(RUA.face+.05).or(pB.x.lessThan(-103.9)); return select(dentro,select(norte,t.x,t.y),mix(t.w,t.z,clamp(d.div(RUA.face*2).add(.5),0,1))) } }
// ---- reflexos: três fotos em volta (rua de lá, rua de cá, jardim). Na rua, a foto se ajeita ao tamanho dela
export const FOTOS=[[-88,2.1,-16],[-63,2.1,-16],[-75.8,2.0,-6.6]];
export function reflete(Z,{p,d,al,g},pega,l,meio){ const lo=vec3(-101.2,.2,-20.4),hi=vec3(-46.2,13.5,-11.6),na=p.z.greaterThan(-20.6).and(p.z.lessThan(-11.4)).and(p.x.lessThan(-46)),leste=p.x.add(g.sub(.5).mul(6)).greaterThan(-75.5),dd=select(abs(d).lessThan(1e-4),vec3(1e-4),d),q=max(hi.sub(p).div(dd),lo.sub(p).div(dd)),t=max(min(q.x,min(q.y,q.z)),.05),c=select(leste,vec3(...FOTOS[1]),vec3(...FOTOS[0])),v=select(na,normalize(mix(normalize(p.add(d.mul(t)).sub(c)),d,al.mul(.5))),d).toVar();
  return [select(na,select(leste,pega(Z[1],v,l),pega(Z[0],v,l)),pega(Z[2],v,l)),select(na,select(leste,pega(Z[1],d,meio),pega(Z[0],d,meio)),pega(Z[2],d,meio))] }
// ---- o sol: um mapa fino pra rua e um largo pro jardim e a trilha. Cada um: x, altura, z e o raio da penumbra
export const MAPAS=[[[-104.5,-45.5],[-.2,15.5],[-24.5,-3.8],.022],[[-104,14],[-1.6,22],[-30,22],.05]],noFino=p=>p.x.lessThan(-45.9).and(p.x.greaterThan(-104.2)).and(p.z.greaterThan(-24.2)).and(p.z.lessThan(-4.2)).and(p.y.lessThan(15));
