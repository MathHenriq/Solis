// usa.cjs: abre a casa, entra, anda, abre o exemplo e lê a placa, com teclado e mouse de verdade
const {chromium}=require('playwright'),http=require('http'),fs=require('fs'),path=require('path'); const W=320,H=180,G=path.join(__dirname,'..');
const T={'.html':'text/html','.js':'text/javascript','.json':'application/json','.wasm':'application/wasm','.png':'image/png'};
const s=http.createServer((q,r)=>{ const f=path.join(process.env.PASTA||path.join(G,'vivo'),decodeURIComponent(q.url.split('?')[0])); fs.readFile(f,(e,b)=>{ if(e){r.writeHead(404);r.end();return} r.writeHead(200,{'content-type':T[path.extname(f)]||'application/octet-stream'}); r.end(b) }) }).listen(0,async()=>{
 const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']}),p=await b.newPage({viewport:{width:W,height:H}}); let ruim=0;
 const est=()=>p.evaluate(()=>({x:+G.corpo.x.toFixed(2),y:+G.corpo.y.toFixed(2),z:+G.corpo.z.toFixed(2),trava:G.corpo.trava,classe:document.body.className,fogo:G.lar.estado,luz:+G.U.fogo.value.toFixed(2),expo:+G.expo_.value.toFixed(2),n:[...G.cad.n],regua:G.cad.regua,placa:document.getElementById('placa').textContent,vista:document.getElementById('placa').classList.contains('vista'),aviso:document.getElementById('aviso').textContent,exemplo:document.getElementById('exemplo').textContent}));
 const diz=async(n,f,ms=25000)=>{ let e,ok; const t=Date.now(); do{ e=await est(); ok=!f||f(e); if(!ok) await p.waitForTimeout(250) }while(!ok&&Date.now()-t<ms); if(!ok) ruim++; console.log(ok?'ok  ':'NAO ',n,ok?'':JSON.stringify(e)); return e };
 const vai=(x,y,g,inc)=>p.evaluate(([x,y,g,i])=>{ const c=G.corpo; c.x=x;c.y=y;c.g=g;if(i!==undefined)c.i=i; c.z=null; c.passo(0) },[x,y,g,inc]);
 p.on('pageerror',e=>{ruim++;console.log('PAGEERR',e.message.slice(0,300))}); p.on('console',m=>{ if(m.type()==='error'){ruim++;console.log('ERRO',m.text().slice(0,300))} }); p.on('requestfailed',r=>console.log('FALHOU',r.url().slice(-60),r.failure()?.errorText));
 await p.goto(`http://localhost:${s.address().port}/index.html?gl&leve&e=.3&semsol&so=24`); await p.waitForFunction(()=>window.G?.pronto,null,{timeout:60000}); await p.evaluate(()=>{ G.V8.esc=.05; G.M8.o.visible=false });                              // o teste é do que a página faz: sem placa de vídeo, leva pouca malha
 const a=await diz('abriu, sem servidor: estante vazia e avisa',e=>e.n.every(v=>v===0)&&/não fala com o seu Solis/.test(e.aviso)&&!e.exemplo);
 await p.keyboard.down('w'); await p.waitForTimeout(1200); await p.keyboard.up('w'); await diz('antes de clicar nao anda',e=>e.trava&&e.x===a.x&&e.y===a.y);
 await p.mouse.click(W/2,H/2); await p.waitForFunction(()=>!G.corpo.trava,null,{timeout:30000}).catch(()=>{}); await diz('clicou: pode andar',e=>!e.trava&&e.classe.includes('dentro'));
 await p.keyboard.down('w'); await diz('andou',e=>Math.hypot(e.x-a.x,e.y-a.y)>.5); await p.keyboard.up('w');
 await p.keyboard.press('e'); await diz('E: o exemplo se diz exemplo e enche a estante',e=>e.classe.includes('mostra')&&/de mentira/.test(e.exemplo)&&e.regua===2&&e.n[0]===29&&e.n[11]===1);
 await p.keyboard.press('2'); await diz('2: o fogo de quem ouve',e=>e.fogo==='ouvindo'); await p.keyboard.press('7'); await diz('7: servidor caiu, o fogo baixa',e=>e.fogo==='fora'&&e.luz<.7);
 await p.keyboard.press('e'); await diz('E de novo: volta ao vazio, sem exemplo',e=>!e.classe.includes('mostra')&&!e.exemplo&&e.n.every(v=>v===0)&&e.fogo==='parado');
 console.log(ruim?ruim+' problema(s)':'tudo certo'); await b.close(); s.close(); process.exit(ruim?1:0) });
