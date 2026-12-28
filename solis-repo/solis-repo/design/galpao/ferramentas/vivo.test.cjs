// o galpão ligado no servidor de verdade: cada etapa do Atlas muda o que se vê (e a esfera, com a voz). uso: node vivo.test.cjs <backend> <galpao>
const {chromium}=require('playwright'),{spawn}=require('child_process'),path=require('path'); const [,,BK,GP]=process.argv,PO=8791,B=`http://127.0.0.1:${PO}`; let ruim=0;
(async()=>{ const sv=spawn(path.join(BK,'.venv/bin/python'),[path.join(__dirname,'servidor_falso.py'),BK,GP,PO],{stdio:['ignore','inherit','inherit']}),post=(u,b)=>fetch(B+u,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(b||{})}); for(let i=0;i<60;i++){ try{ await fetch(B+'/saude'); break }catch{ await new Promise(r=>setTimeout(r,250)) } }
 const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']}),p=await b.newPage({viewport:{width:320,height:180}}); p.on('pageerror',e=>{ruim++;console.log('PAGEERR',e.message)}); p.on('console',m=>{ if(m.type()==='error'){ if(/ERR_CONNECTION_REFUSED/.test(m.text())&&caiu) return; ruim++; console.log('ERRO',m.text().slice(0,200)) } }); let caiu=false;
 await p.goto(B+'/galpao/?gl&leve&e=.3'); await p.waitForFunction(()=>window.G?.pronto,null,{timeout:60000});
 const ve=()=>p.evaluate(()=>({est:G.vida.d.estado,gesto:G.vida.d.gesto,quer:G.vida.quer(),lugar:G.vida.lugar,sol:G.solis.estado,txt:G.vida.texto(),aviso:document.getElementById('aviso').textContent})),espera=async(n,f)=>{ let e; for(let i=0;i<50;i++){ e=await ve(); if(f(e)){ console.log('ok  ',n,'|',e.txt.est,'|',e.txt.faz,'|',e.txt.passo,'|',e.txt.quem,'| solis',e.sol); return } await p.waitForTimeout(200) } ruim++; console.log('NAO ',n,JSON.stringify(e)) };
 await espera('ligou, ninguem trabalha',e=>e.est==='parado'&&e.quer==='descansa'&&e.sol==='parado'&&!e.aviso);
 await post('/teste/comeca'); await espera('comecou: pensa',e=>e.quer==='pensar'&&e.txt.faz==='Comparar duas vozes');
 await post('/teste/pesquisa'); await espera('pesquisa',e=>e.quer==='pesquisar'); await post('/teste/escreve'); await espera('escreve',e=>e.quer==='escrever');
 await post('/teste/aprova'); await espera('pede aprovacao: vem ate voce',e=>e.quer==='espera'&&e.est==='esperando');
 await post('/lugar/voz',{estado:'falando'}); await espera('a voz fala: a esfera fala',e=>e.sol==='falando'); await post('/lugar/voz',{estado:null});
 await post('/teste/fim'); await espera('terminou: entrega',e=>e.est==='feito'&&e.quer==='entrega');
 caiu=true; sv.kill('SIGKILL'); await espera('servidor caiu: a esfera apaga',e=>e.sol==='fora'&&/parou/.test(e.aviso)); await p.waitForTimeout(2500); const l=await p.evaluate(()=>G.U.esfera.value); console.log('luz da esfera',l.toFixed(2)); if(l>.9) ruim++;
 console.log(ruim?ruim+' problema(s)':'tudo certo'); await b.close(); process.exit(ruim?1:0) })();
