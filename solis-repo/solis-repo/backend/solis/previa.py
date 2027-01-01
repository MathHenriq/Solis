"""Ver um site do projeto dentro do Solis (01/01/2027), antes de aceitar a entrega ou como ele está hoje.

Só página pronta: o `index.html` da pasta, ou o que a construção deixou em `dist/`, `build/` ou `out/`. Nenhum programa
do projeto fica ligado.

O que aparece ali foi escrito por uma IA, e sai do mesmo endereço do Solis. Por isso a página abre fechada numa caixa
(CSP `sandbox`, sem a origem do Solis): ela não lê as respostas do servidor, não manda formulário e não fala com ele. O
endereço leva uma assinatura que vale um dia, porque uma página fechada assim não carrega o cookie.
"""
from __future__ import annotations

import hashlib
import hmac
import mimetypes
import re
import secrets
import time
from pathlib import Path

from . import banco

ONDE = ('dist', 'build', 'out', '_site', '')
ARQUIVO_MAX = 30 * 1024 * 1024
CABECALHOS = {
    'Content-Security-Policy': ("sandbox allow-scripts allow-popups allow-popups-to-escape-sandbox; default-src 'self' https: data: blob: 'unsafe-inline' 'unsafe-eval'; "
                                "connect-src https: data: blob:; form-action 'none'; base-uri 'self'; object-src 'none'"),
    'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer',
}
# Os tipos que o registro do Windows às vezes troca (o .js como text/plain não roda).
TIPOS = {'.js': 'text/javascript', '.mjs': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.html': 'text/html', '.json': 'application/json',
         '.woff2': 'font/woff2', '.webp': 'image/webp', '.wasm': 'application/wasm'}


# Ele aponta um elemento da página e diz o que mudar nele (o Design Mode do Cursor). A página não enxerga o Solis: o pedaço
# abaixo só conta qual elemento foi, e fica parado até a tela pedir.
APONTAR = b"""<script>(()=>{if(parent===window)return;let on=false,el=null;const q=document.createElement('div');
q.style.cssText='position:fixed;z-index:2147483647;pointer-events:none;border:2px solid #f2b544;background:rgba(242,181,68,.16);border-radius:4px;display:none';
const um=e=>{let s=e.tagName.toLowerCase();if(e.id)return s+'#'+e.id;s+=[...e.classList].slice(0,2).map(c=>'.'+c).join('');
const i=e.parentElement?[...e.parentElement.children].filter(x=>x.tagName===e.tagName):[];return i.length>1?s+':nth-of-type('+(i.indexOf(e)+1)+')':s};
const onde=e=>{const p=[];for(let x=e;x&&x!==document.documentElement&&p.length<4;x=x.parentElement){p.unshift(um(x));if(x.id)break}return p.join(' > ')};
const larga=()=>{on=false;el=null;q.remove();document.documentElement.style.cursor=''};
const marca=e=>{el=e;const r=e.getBoundingClientRect();Object.assign(q.style,{display:'block',left:r.left-2+'px',top:r.top-2+'px',width:r.width+'px',height:r.height+'px'})};
addEventListener('message',e=>{if(e.source!==parent||!e.data||e.data.solis!=='apontar')return;if(!e.data.ligado)return larga();on=true;
document.documentElement.append(q);q.style.display='none';document.documentElement.style.cursor='crosshair';parent.postMessage({solis:'apontando'},'*')});
addEventListener('mousemove',e=>{if(on&&e.target instanceof Element&&e.target!==el)marca(e.target)},true);
for(const t of ['pointerdown','mousedown','mouseup','pointerup','submit'])addEventListener(t,e=>{if(on){e.preventDefault();e.stopImmediatePropagation()}},true);
addEventListener('keydown',e=>{if(on&&e.key==='Escape'){larga();parent.postMessage({solis:'desistiu'},'*')}},true);
addEventListener('click',e=>{if(!on)return;e.preventDefault();e.stopImmediatePropagation();const x=e.target instanceof Element?e.target:el;if(!x)return;marca(x);on=false;
document.documentElement.style.cursor='';parent.postMessage({solis:'apontado',marca:x.tagName.toLowerCase(),seletor:onde(x).slice(0,300),
texto:(x.innerText||x.getAttribute('alt')||x.getAttribute('aria-label')||x.getAttribute('placeholder')||'').trim().replace(/\\s+/g,' ').slice(0,80),
pagina:location.pathname.split('/').slice(4).join('/')||'index.html'},'*')},true)})()</script>"""


def _segredo() -> bytes:
    """Próprio, e não o token do servidor: no PC não há token."""
    s = banco.ajuste('previa_segredo')
    if not isinstance(s, str):
        s = secrets.token_hex(32)
        banco.guardar_ajuste('previa_segredo', s)
    return s.encode()


def _assina(alvo: str, dia: int) -> str:
    return hmac.new(_segredo(), f'{alvo}:{dia}'.encode(), hashlib.sha256).hexdigest()[:32]


def confere(alvo: str, assinatura: str) -> bool:
    hoje = int(time.time() // 86400)
    return any(hmac.compare_digest(assinatura.encode(), _assina(alvo, d).encode()) for d in (hoje, hoje - 1))


def _pasta(alvo: str) -> Path | None:
    """'e12': a cópia da entrega 12. 'p3': a pasta do projeto 3."""
    if not (m := re.fullmatch(r'([ep])(\d{1,9})', alvo)):
        return None
    if m.group(1) == 'e':
        e = banco.entrega(int(m.group(2)))
        return banco.pasta_da_copia(e['id']) / e['sub'] if e else None
    p = banco.projeto(int(m.group(2)))
    return Path(p['pasta']) if p and p['pasta'] else None


def raiz(alvo: str) -> Path | None:
    p = _pasta(alvo)
    return next((p / x for x in ONDE if (p / x / 'index.html').is_file()), None) if p else None


def endereco(alvo: str) -> str | None:
    """O caminho da prévia, ou None se não há página pra ver."""
    return f'/previa/{alvo}/{_assina(alvo, int(time.time() // 86400))}/' if raiz(alvo) else None


def arquivo(alvo: str, caminho: str) -> tuple[bytes, str] | None:
    """(o conteúdo, o tipo). Só de dentro da raiz da página, e nunca um arquivo escondido (.env, .git)."""
    base = raiz(alvo)
    if base is None:
        return None
    base = base.resolve()
    if any(p.startswith('.') for p in Path(caminho).parts):
        return None
    p = (base / caminho).resolve()
    if p.is_dir():
        p = p / 'index.html'
    elif not p.suffix and not p.exists():
        p = p.with_suffix('.html') if p.with_suffix('.html').is_file() else base / 'index.html'  # a rota de um site de uma página só
    if not p.resolve().is_relative_to(base) or not p.is_file() or p.stat().st_size > ARQUIVO_MAX:
        return None
    tipo = TIPOS.get(p.suffix.lower()) or mimetypes.guess_type(p.name)[0] or 'application/octet-stream'
    dados = p.read_bytes()
    if tipo == 'text/html':
        # "/assets/x.js" seria da raiz do Solis: aqui a raiz é a da página.
        volta = '../' * len(p.relative_to(base).parts[:-1]) or './'
        dados = re.sub(rb'(?i)(\b(?:src|href|poster)\s*=\s*["\'])/(?!/)', rb'\1' + volta.encode(), dados) + APONTAR
    elif tipo == 'text/css':
        volta = '../' * len(p.relative_to(base).parts[:-1]) or './'
        dados = re.sub(rb'(?i)(url\(\s*["\']?)/(?!/)', rb'\1' + volta.encode(), dados)
    return dados, tipo
