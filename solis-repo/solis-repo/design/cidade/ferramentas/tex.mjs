// junta as texturas .ktx2 em poucos arquivos de até 30 MB, com um índice: node tex.mjs out/vivo/ktx vivo/dados
import fs from 'fs'; const [,,E,D]=process.argv,I={},T=30e6; let k=0,p=0,b=[],tot=0; const fecha=()=>{ if(b.length) fs.writeFileSync(`${D}/tex${k++}.bin`,Buffer.concat(b)); b=[];p=0 };
for(const f of fs.readdirSync(D)) if(/^tex\d+\.bin$/.test(f)) fs.rmSync(D+'/'+f);
const J=JSON.parse(fs.readFileSync(D+'/malha.json')),usa=new Set([...J.m.flatMap(m=>[m.m.map,m.m.arm,m.m.nor,m.m.musgo,...(m.m.t||[]).flat()]),...J.v.map(m=>m.m.map),...Array.from({length:12},(_,i)=>i).filter(i=>fs.existsSync(`${E}/placa_sol${i}.ktx2`)).flatMap(i=>['placa_sol'+i,'placa_chuva'+i])].filter(Boolean));
for(const n of [...usa].sort()){ const f=E+'/'+n+'.ktx2'; if(!fs.existsSync(f)){ console.log('falta',n); continue } const x=fs.readFileSync(f); if(p+x.length>T) fecha(); I[n]=[k,p,x.length]; b.push(x); p+=x.length; const r=(8-p%8)%8; if(r){ b.push(Buffer.alloc(r)); p+=r } tot+=x.length } fecha();
fs.writeFileSync(D+'/tex.json',JSON.stringify({partes:k,i:I})); console.log(Object.keys(I).length,'texturas',(tot/1e6).toFixed(1),'MB em',k);
