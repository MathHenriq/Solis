// O que é só da comunidade do lago, no lugar do lugar.js da vila (../../../cidade/vivo/src/, que é o motor dos dois).
// Casa nova ou andar novo não mexe aqui: as casas vêm de A.casas (../../leva.py, CASAS). Só a chave de luz a mais entra em QUANTAS.
import * as THREE from 'three/webgpu';
import {vec2,vec3,float,texture,mix,min,select,length,If} from 'three/tsl';
export const RUA={x0:0,x1:1,y0:0,y1:1,yc:0,face:1,z:.16};                                              // só a altura do largo de pedra, onde o chão molhado espelha
// quem desce do galpão chega no largo do prédio, de frente pro lago; o resto, na varanda da PSIA
export const VISTA={longe:1000,ceu:900,agua:[134,98,6,50],primeira:[-1.2,1.9,3.2],arvore:32,perto:.11,risco:.030},COMECO=/[?&]de=galpao/.test(location.search)?{x:12.3,y:-101.6,z:.2,g:Math.PI,i:.05}:{x:-1.9,y:-2.1,z:.5,g:0,i:.17},NEVOA=[[-75,-1,-9],[90,16,128]];
export const NOME={sol:'Fim de tarde',chuva:'Chuva',noite:'Hora azul'},CHEGA={sol:'O sol volta',chuva:'A chuva chega',noite:'A hora azul chega'},ACESO={sol:1,chuva:1,noite:1},EXEMPLO='Janelas acesas de exemplo. Aperte E pra ver a verdade';
const LARGO=[12.3,102],noLargo=(p,r)=>Math.hypot(p.x-LARGO[0],p.z-LARGO[1])<r;
export const espelha=p=>noLargo(p,30),perto=espelha,veAgua=()=>true;
// tábua: a varanda da PSIA e os dois píeres
export const piso=c=>noLargo({x:c.x,z:-c.y},13.6)&&c.y<-97.2&&c.y>-107?'pedra':c.y>-4&&Math.abs(c.x)<5.4&&c.z>.3||c.z>-.58&&c.z<-.4&&(Math.hypot(c.x+3.9,c.y+11.6)<3.9||Math.hypot(c.x-10.5,c.y+89)<3.9)?'madeira':'terra';
// quem abre porta: o prédio leva pra cobertura, que é o galpão; a casa da PSIA, pra dentro dela. As cinco soltas ainda não têm dono
let CS=[]; const naFrente=([x,y,a],v)=>({x:x+v*Math.cos(a),y:y+v*Math.sin(a)});
export const portas=casa=>[{...naFrente(CS[0],-1.4),r:3.2,t:'O prédio da equipe',l:'Enter sobe até a cobertura, o galpão',u:casa?'/galpao/':'https://claude.ai/artifact/XZHoQnjB2foavJ5nYSjVpC'},{x:0,y:-1.4,r:2.6,t:'A casa da PSIA',l:'Enter entra',u:casa?'/casa/':'https://claude.ai/artifact/QuRGQM4wzsmd1t2uXhsNKj'},...CS.slice(1,-1).map(c=>({...naFrente(c,-1.2),r:2.6,t:'Sem morador ainda',l:'Quem vai morar aqui, você decide'}))];
// o escuro de dentro: uma caixa por casa, até o beiral. A do prédio para entre o teto do 5º andar (21,38) e a laje (21,70)
export const caixas=casas=>casas.slice(0,-1).map(([x,y,a,w,p],i)=>{ const h=i?5.2:21.4; return new THREE.BoxGeometry(w-.5,h,p-.5).rotateY(a+Math.PI/2).translate(x+p/2*Math.cos(a),h/2+.15,-(y+p/2*Math.sin(a))) });
// a comunidade que se acende enquanto carrega: uma janela por pedaço que chega
const casinha=(n,c)=>`<b class="casa" style="--c:${c}">${'<i></i>'.repeat(n)}</b>`;
export const arte=()=>casinha(4,'#6d6a62')+casinha(6,'#7a4436')+`<b class="predio">${'<i></i>'.repeat(30)}</b>`+casinha(6,'#7f4133')+casinha(4,'#a9a496');
// ---- a chave de luz de cada casa e de cada andar do prédio: 0 a 6 são os andares (térreo a cobertura), 7 a 11 as cinco casas, 12 a da PSIA
export const QUANTAS=13; const PISO=[.2,4.7,8.1,11.5,14.9,18.3,21.7,31],NX=512,NY=432,X0=-86,X1=96,Y0=-128,Y1=26,NZ=256,ZA=0,ZB=32; let onde;
export function chaves(casas,CHAVE){ CS=casas; const d=new Uint8Array(NX*NY*4),t=new THREE.DataTexture(d,NX,NY),z=new Uint8Array(NZ*4),tz=new THREE.DataTexture(z,NZ,1),n=casas.length,W=new Float32Array(NX*NY*n); for(const q of [t,tz]){ q.minFilter=q.magFilter=THREE.LinearFilter; q.generateMipmaps=false }
  // no mapa: r = a chave das casas, g = quanto manda o prédio, b = do lado de dentro, a = debaixo de telhado (onde não chove)
  for(let j=0;j<NY;j++) for(let i=0;i<NX;i++){ const x=X0+(i+.5)/NX*(X1-X0),y=Y0+(j+.5)/NY*(Y1-Y0),k=j*NX+i; let den=-1,s=0,teto=0; casas.forEach(([bx,by,a,w,p],c)=>{ const dx=x-bx,dy=y-by,u=dx*Math.sin(a)-dy*Math.cos(a),v=dx*Math.cos(a)+dy*Math.sin(a),f=Math.min(w/2-Math.abs(u),v,p-v); if(f>.12) den=c; if(f>-.35||c===n-1&&Math.abs(u)<w/2+.6&&v>-3.4&&v<p) teto=1; const D=Math.max(0,-f),q=(c?1:6)/(D*D+1.5); W[k*n+c]=q; s+=q });
    for(let c=0;c<n;c++) W[k*n+c]=den>=0?+(c===den):W[k*n+c]/s; d[k*4+1]=Math.round(W[k*n]*255); d[k*4+2]=den>=0?255:0; d[k*4+3]=teto*255 }
  CHAVE.refaz=()=>{ const K=CHAVE.n; for(let k=0;k<NX*NY;k++){ let s=0,q=0; for(let c=1;c<n;c++){ const w=W[k*n+c]; s+=w; q+=w*K[6+c] } d[k*4]=Math.round((s>1e-6?q/s:0)*255) } const an=h=>{ let a=0; while(a<6&&h>=PISO[a+1]) a++; return a };
    for(let i=0;i<NZ;i++){ const h=ZA+(i+.5)/NZ*(ZB-ZA); let s=0; for(let q=-8;q<=8;q++) s+=K[an(h+q*.42)]; z[i*4]=Math.round(K[an(h)]*255); z[i*4+1]=Math.round(s/17*255) } t.needsUpdate=tz.needsUpdate=true }; CHAVE.refaz();
  const uv=p=>vec2(p.x.sub(X0).div(X1-X0),p.y.sub(Y0).div(Y1-Y0)); onde=p=>texture(t,uv(p),0); return pB=>{ const a=onde(pB),h=texture(tz,vec2(pB.z.sub(ZA).div(ZB-ZA),.5),0); return mix(a.r,mix(h.g,h.r,a.b),a.g) } }
export const aberto=p=>onde(vec3(p.x,p.z.negate(),p.y)).a.lessThan(.5);
// ---- reflexos: quatro fotos, uma por margem. Vale a mais perto, com a divisa sorteada pra não aparecer
export const FOTOS=[[2,2.3,10],[12.2,2.4,101.6],[-47.5,2.6,60],[54.5,2.6,74]];
export function reflete(Z,{p,d,g},pega,l,meio){ const D=FOTOS.map(f=>length(p.xz.sub(vec2(f[0],f[2])))).map((x,i)=>x.add(g.mul(i%2?7:-7)).toVar()),m=min(min(D[0],D[1]),min(D[2],D[3])).toVar(),a=vec3(0).toVar(),b=vec3(0).toVar(),tira=z=>()=>{ a.assign(pega(z,d,l)); b.assign(pega(z,d,meio)) }; If(D[0].lessThanEqual(m),tira(Z[0])).ElseIf(D[1].lessThanEqual(m),tira(Z[1])).ElseIf(D[2].lessThanEqual(m),tira(Z[2])).Else(tira(Z[3])); return [a,b] }
// ---- o sol: um mapa fino pro largo e a fachada do prédio, e um que cobre a volta inteira
export const MAPAS=[[[-6,31],[-.3,29.6],[88,125.5],.024],[[-84,92],[-1.6,32],[-22,126],.06]],noFino=p=>p.x.greaterThan(-5).and(p.x.lessThan(30)).and(p.z.greaterThan(89)).and(p.z.lessThan(125)).and(p.y.lessThan(29.4));
