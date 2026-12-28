// usa.cjs: entra, anda, vê de cima e clica no chão, com teclado e mouse de verdade
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path'); const G=path.join(__dirname,'..');
const W=320,H=180; 
const T={'.html':'text/html','.js':'text/javascript','.json':'application/json','.wasm':'application/wasm','.png':'image/png'};
const s=http.createServer((q,r)=>{ const f=path.join(G,'vivo',decodeURIComponent(q.url.split('?')[0])); fs.readFile(f,(e,b)=>{ if(e){r.writeHead(404);r.end();return} r.writeHead(200,{'content-type':T[path.extname(f)]||'application/octet-stream'}); r.end(b) }) }).listen(0,async()=>{
 const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']}); const p=await b.newPage({viewport:{width:W,height:H}}); let ruim=0; const est=()=>p.evaluate(()=>({x:+G.corpo.x.toFixed(2),y:+G.corpo.y.toFixed(2),z:+G.corpo.z.toFixed(2),trava:!!G.corpo.trava,fora:!!G.corpo.fora,classe:document.body.className,cam:[G.cam.position.x,G.cam.position.y,G.cam.position.z].map(v=>+v.toFixed(1)),alto:+G.alto.t.toFixed(2),fps:document.getElementById('fps').textContent})),diz=async(n,ok)=>{ const e=await est(),v=ok(e); if(!v) ruim++; console.log(v?'ok  ':'NAO ',n,JSON.stringify(e)); return e };
 p.on('pageerror',e=>{ruim++;console.log('PAGEERR',e.message.slice(0,300))}); p.on('console',m=>{ if(m.type()==='error'){ruim++;console.log('ERRO',m.text().slice(0,300))} });
 await p.goto(`http://localhost:${s.address().port}/index.html?gl&leve&e=.4`); await p.waitForFunction(()=>window.G?.pronto,null,{timeout:60000}); await diz('carregou, porta fechada',e=>e.trava&&!e.classe.includes('dentro'));
 await p.keyboard.down('w'); await p.waitForTimeout(1500); await p.keyboard.up('w'); const a=await diz('sem entrar nao anda',e=>e.trava);
 await p.mouse.click(W/2,H/2); await p.waitForFunction(()=>!G.corpo.trava,null,{timeout:30000}).catch(()=>{}); await diz('clicou: a grade abriu',e=>!e.trava&&e.classe.includes('dentro'));
 await p.keyboard.down('w'); await p.waitForTimeout(6000); await p.keyboard.up('w'); const c=await diz('andou',e=>Math.hypot(e.x-a.x,e.y-a.y)>.5);
 await p.keyboard.press('v'); await p.waitForFunction(()=>G.alto.t===1,null,{timeout:30000}).catch(()=>{}); await diz('V: camera la em cima, corpo no lugar',e=>e.alto===1&&e.cam[1]>10&&e.fora&&e.x===c.x);
 await p.mouse.click(W/2+8,H/2+10); await p.waitForFunction(()=>G.alto.t===0,null,{timeout:30000}).catch(()=>{}); await diz('clicou no chao: desceu ali',e=>e.alto===0&&!e.fora&&Math.hypot(e.x-c.x,e.y-c.y)>.3&&e.cam[1]<5);
 console.log(ruim?ruim+' problema(s)':'tudo certo'); await b.close(); s.close(); process.exit(ruim?1:0) });
