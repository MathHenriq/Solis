"""A prova em foto (01/01/2027): a entrega de uma página chega com o print dela antes e depois, tirado pelo Solis.

A ideia é do Cursor e do Symphony (docs/HARNESS.md): quem revê bate o olho, também pelo celular. Quem tira é o navegador que já está
na máquina (o Edge vem com o Windows), sem janela e num perfil vazio que some depois. Sem navegador, não há foto, e o resto segue igual.

A página foi escrita por uma IA. Ela abre num endereço só dela, por uma porta que vive o tempo da foto e só entrega os arquivos da
própria página (previa.arquivo), com a mesma trava de não falar com o Solis.
"""
from __future__ import annotations

import contextlib
import http.server
import logging
import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import banco, previa

log = logging.getLogger('solis.retrato')
LARGURA, ALTURA = 1280, 900
PRAZO_S = 25.0
DESENHAR_MS = 4000  # o tempo, na conta da página, pra ela se montar antes da foto
MAX = 8 * 1024 * 1024
QUAIS = ('antes', 'depois')


def navegador() -> str | None:
    """O programa que tira a foto: o que ele escolheu (SOLIS_NAVEGADOR), o Edge ou o Chrome."""
    if dito := os.environ.get('SOLIS_NAVEGADOR'):
        return dito if Path(dito).is_file() else None
    if os.name == 'nt':
        pastas = [os.environ.get(v) for v in ('ProgramFiles(x86)', 'ProgramFiles', 'LOCALAPPDATA')]
        for resto in (r'Microsoft\Edge\Application\msedge.exe', r'Google\Chrome\Application\chrome.exe'):
            for p in pastas:
                if p and (Path(p) / resto).is_file():
                    return str(Path(p) / resto)
        return None
    return next((a for n in ('chromium', 'chromium-browser', 'google-chrome', 'google-chrome-stable') if (a := shutil.which(n))), None)


def caminho(entrega: int, qual: str) -> Path:
    return banco.pasta() / 'retratos' / f'{entrega}-{qual}.png'


def quais(entrega: int) -> list[str]:
    return [q for q in QUAIS if caminho(entrega, q).is_file()]


def apagar(entrega: int) -> None:
    for q in QUAIS:
        with contextlib.suppress(OSError):
            caminho(entrega, q).unlink(missing_ok=True)


@contextlib.contextmanager
def _servindo(alvo: str):
    """A página num endereço só dela. Como a origem não é a do Solis, ela pode usar a própria memória do navegador (localStorage)."""
    cabecalhos = {**previa.CABECALHOS, 'Content-Security-Policy':
                  previa.CABECALHOS['Content-Security-Policy'].replace('sandbox allow-scripts', 'sandbox allow-same-origin allow-scripts')}

    class Pede(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            r = previa.arquivo(alvo, unquote(urlsplit(self.path).path).lstrip('/'))
            self.send_response(200 if r else 404)
            for k, v in cabecalhos.items():
                self.send_header(k, v)
            self.send_header('Content-Type', r[1] if r else 'text/plain')
            self.send_header('Content-Length', str(len(r[0]) if r else 0))
            self.end_headers()
            if r:
                with contextlib.suppress(OSError):
                    self.wfile.write(r[0])

        def log_message(self, *_):
            pass
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Pede)
    s.daemon_threads = True
    threading.Thread(target=s.serve_forever, daemon=True, name='solis-retrato').start()
    try:
        yield f'http://127.0.0.1:{s.server_address[1]}/'
    finally:
        s.shutdown()
        s.server_close()


def tirar(alvo: str, destino: Path) -> bool:
    """A foto da página de 'e12' (a cópia da entrega) ou 'p3' (o projeto). Falso: não há página, navegador, ou não deu. Nunca levanta."""
    from .entregas import _matar
    programa = navegador()
    if not programa or previa.raiz(alvo) is None:
        return False
    try:
        destino.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='solis-foto-', ignore_cleanup_errors=True) as tmp, _servindo(alvo) as url:
            foto = Path(tmp) / 'foto.png'
            p = subprocess.Popen(
                [programa, '--headless=new', '--disable-gpu', '--hide-scrollbars', '--mute-audio', '--no-first-run', '--no-default-browser-check',
                 '--disable-extensions', '--disable-sync', '--disable-background-networking', *os.environ.get('SOLIS_NAVEGADOR_OPCOES', '').split(),
                 f'--user-data-dir={Path(tmp) / "perfil"}', f'--window-size={LARGURA},{ALTURA}', f'--virtual-time-budget={DESENHAR_MS}', f'--screenshot={foto}', url],
                stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=os.name != 'nt',
                creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            try:
                p.wait(PRAZO_S)
            except subprocess.TimeoutExpired:
                log.info('a foto de %s passou de %.0f s', alvo, PRAZO_S)
            finally:
                _matar(p)
            if not foto.is_file() or not 0 < foto.stat().st_size <= MAX:
                return False
            destino.write_bytes(foto.read_bytes())
        return True
    except Exception as e:  # noqa: BLE001 — a foto é um extra: sem ela, a entrega segue
        log.info('a foto de %s não saiu (%s)', alvo, type(e).__name__)
        return False


def da_entrega(e: dict) -> list[str]:
    """Antes (o projeto como está) e depois (a cópia). Sem página na cópia, nada."""
    if previa.raiz(f'e{e["id"]}') is None:
        return []
    apagar(e['id'])
    if tirar(f'e{e["id"]}', caminho(e['id'], 'depois')):
        tirar(f'p{e["projeto"]}', caminho(e['id'], 'antes'))
    return quais(e['id'])
