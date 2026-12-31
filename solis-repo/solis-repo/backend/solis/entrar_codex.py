"""Entrar na conta do ChatGPT no servidor, sem terminal (31/12/2026): o Codex responde com a cota do plano dele, como no PC.

`codex login --device-auth` mostra um link e um código de 15 minutos e fica esperando. O Solis mostra os dois na tela, ele
autoriza pelo navegador de qualquer aparelho, e o login fica em ~/.codex/auth.json, do usuário do servidor
(https://developers.openai.com/codex/auth). É um login novo, não uma cópia do PC: os dois valem ao mesmo tempo.

O texto que se lê é o do código-fonte deles (codex-rs/login/src/device_code_auth.rs, visto em 31/12/2026).
"""
import logging
import os
import re
import subprocess
import threading
import time
from pathlib import Path

from . import cerebros

log = logging.getLogger('solis.entrar_codex')

ESPERA_O_CODIGO = 30  # s
_CORES = re.compile(r'\x1b\[[0-9;]*m')
_LINK = re.compile(r'https://\S+')
_CODIGO = re.compile(r'^\s*([A-Z0-9]{4,}(?:-[A-Z0-9]{4,})+)\s*$', re.M)
_agora: dict = {'estado': 'parado'}
_proc: subprocess.Popen | None = None
_trava = threading.Lock()


def login() -> Path:
    return Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex') / 'auth.json'


def ler(texto: str) -> tuple[str, str] | None:
    """(link, código) do que o Codex escreveu, ou None se ainda não vieram os dois."""
    limpo = _CORES.sub('', texto)
    link, codigo = _LINK.search(limpo), _CODIGO.search(limpo)
    return (link[0], codigo[1]) if link and codigo else None


def estado() -> dict:
    return {k: v for k, v in _agora.items() if k != 'saida'}


def comecar() -> dict:
    """Bloqueia até o código aparecer. {estado: esperando, link, codigo}, ou falhou com o motivo."""
    global _proc
    with _trava:
        if _proc and _proc.poll() is None and _agora['estado'] == 'esperando':
            return estado()
        _agora.clear()
        _agora.update(estado='pedindo', saida='')
        try:
            _proc = subprocess.Popen(cerebros._comando('codex', 'login', '--device-auth'), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', cwd=cerebros._pasta())
        except (OSError, cerebros.CerebroFalhou) as e:
            _agora.update(estado='falhou', motivo=str(e))
            return estado()
        threading.Thread(target=_ouvir, args=(_proc,), daemon=True, name='solis-codex-login').start()
        fim = time.monotonic() + ESPERA_O_CODIGO
        while _agora['estado'] == 'pedindo' and time.monotonic() < fim:
            time.sleep(0.05)
        if _agora['estado'] == 'pedindo':
            _proc.kill()
            _agora.update(estado='falhou', motivo='O Codex não deu o código em 30 segundos.')
        return estado()


def _ouvir(proc: subprocess.Popen) -> None:
    for linha in proc.stdout:
        _agora['saida'] = (_agora.get('saida', '') + linha)[-4000:]
        if _agora['estado'] == 'pedindo' and (achou := ler(_agora['saida'])):
            _agora.update(link=achou[0], codigo=achou[1], estado='esperando')
    saiu = proc.wait()
    if proc is not _proc:
        return
    if saiu == 0 and login().is_file():
        _agora.update(estado='entrou')
        cerebros.retomar('codex')
        log.info('o Codex entrou na conta')
    elif _agora['estado'] != 'falhou':
        linhas = [l for l in _CORES.sub('', _agora.get('saida', '')).splitlines() if l.strip()]
        _agora.update(estado='falhou', motivo=(linhas[-1].strip()[:300] if linhas else f'O Codex saiu com {saiu}.'))
        log.warning('o login do Codex não foi: %s', _agora['motivo'])


def sair() -> None:
    global _proc
    if _proc and _proc.poll() is None:
        _proc.kill()
    _proc = None
    _agora.clear()
    _agora.update(estado='parado')
    login().unlink(missing_ok=True)
