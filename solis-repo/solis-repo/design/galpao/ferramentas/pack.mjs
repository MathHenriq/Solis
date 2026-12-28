// comprime a malha (meshoptimizer): ordem boa pro cache da placa e arquivo pequeno
import {MeshoptEncoder as E} from 'meshoptimizer/encoder'; import fs from 'fs'; await E.ready;
const [,,V,D]=process.argv, J=JSON.parse(fs.readFileSync(V+'/bruto.json')), B=fs.readFileSync(V+'/bruto.bin'), ab=B.buffer.slice(B.byteOffset,B.byteOffset+B.length); let o=0,p=0; const out=[];
const mapa=(a,s,r,n)=>{const d=new Uint8Array(n*s); for(let i=0;i<r.length;i++){const k=r[i]; if(k!==0xffffffff) for(let j=0;j<s;j++) d[k*s+j]=a[i*s+j]} return d};
for(const m of J){ const S=[8,4,4,8], A=S.map(s=>{const a=new Uint8Array(ab,o,m.v*s); o+=m.v*s; return a}); const I=new Uint32Array(ab.slice(o,o+m.t*12)); o+=m.t*12;
 const [r,n]=E.reorderMesh(I,true,false); m.v=n; m.b=[]; A.forEach((a,i)=>{const e=E.encodeVertexBuffer(mapa(a,S[i],r,n),n,S[i]); m.b.push([p,e.length]); out.push(e); p+=e.length});
 const e=E.encodeIndexBuffer(new Uint8Array(I.buffer),m.t*3,4); m.b.push([p,e.length]); out.push(e); p+=e.length }
const f=Buffer.concat(out.map(x=>Buffer.from(x))); const T=30e6; let k=0; for(let i=0;i<f.length;i+=T) fs.writeFileSync(`${D}/malha${k++}.bin`,f.subarray(i,i+T)); fs.writeFileSync(D+'/malha.json',JSON.stringify({partes:k,total:f.length,m:J,...(fs.existsSync(V+'/eixos.json')?{eixos:Object.fromEntries(Object.entries(JSON.parse(fs.readFileSync(V+'/eixos.json'))).map(([n,v])=>[n,v.map(([x,y,z])=>[x,z,-y])]))}:{})})); console.log('malha',(f.length/1e6).toFixed(1),'MB em',k);
