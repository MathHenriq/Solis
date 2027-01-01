// Onde a página está, e a porta de volta pra comunidade do lago (o galpão e a casa da PSIA usam).
// Servida pelo Solis (no PC ou na nuvem, sempre em /galpao/, /casa/...), a página fala com ele e as portas abrem aqui mesmo; no link, não há servidor e cada lugar é outra página.
export const aqui=/^(localhost|127\.|\[::1\]|tauri)/.test(location.hostname)||/^\/(galpao|casa|vila|lago|andar1)\//.test(location.pathname);
export const vai=(u,fora=!aqui)=>{ document.exitPointerLock?.(); const a=document.createElement('a'); a.href=u; if(fora){ a.target='_blank'; a.rel='noopener' } a.click() };
const LAGO='https://claude.ai/artifact/P3jcWL8qSVvYi9zNtdJB9e';
// a porta é o ponto por onde se entrou: aparece quando se volta até ele, e não logo na chegada. de: o que o lago lê pra saber de que porta se saiu
export function volta(corpo,pronto,texto,de){ const x=corpo.x,y=corpo.y,z=corpo.z||0,t=document.createElement('button'); let saiu=false,perto=false; t.id='volta'; t.type='button'; t.textContent=texto; t.hidden=true;
  t.style.cssText='position:fixed;left:50%;bottom:54px;transform:translateX(-50%);z-index:2;margin:0;min-height:0;padding:10px 16px;border:0;border-radius:6px;font-size:15px;line-height:1.4;color:#f6eddb;background:#14100bd9;cursor:pointer'; document.body.append(t);
  const passa=()=>{ if(perto) vai(aqui?'/lago/?de='+de:LAGO) }; t.addEventListener('click',passa); addEventListener('keydown',e=>{ if(e.code==='Enter'&&!e.repeat) passa() });
  setInterval(()=>{ const d=Math.hypot(corpo.x-x,corpo.y-y); if(d>3) saiu=true; perto=saiu&&d<1.7&&Math.abs((corpo.z||0)-z)<1&&pronto(); t.hidden=!perto },250); return ()=>perto }
