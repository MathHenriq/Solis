"""O aviso que vem de fora quando a nuvem cai (01/01/2027).

O Solis caído não avisa ninguém: o quedas.py só conta depois que ele volta. Quem percebe o silêncio tem que estar fora:

- **Um vigia de fora**, no servidor: a cada CADA segundos o Solis abre um endereço que é só dele. Se as batidas param, quem
  hospeda o endereço avisa por e-mail ou Telegram. Serve qualquer serviço de "heartbeat" (o Healthchecks é grátis e de código
  aberto); aqui só existe um endereço, e trocar de serviço é trocar o endereço.
- **O app do PC**, quando ele está ligado: bate na porta da nuvem e mostra um aviso do Windows se ela some (e quando volta). Antes de
  reclamar, confere se a internet do PC está de pé.

Nada do Solis vai nesse pedido: nem nome, nem dado, só a batida.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging

import httpx

from . import banco, cofre

log = logging.getLogger('solis.batimento')

AJUSTE = 'batimento'
CADA = 300       # s, entre uma batida e outra
OLHA = 60        # s, entre uma olhada do PC e outra
FALTAS = 4       # olhadas seguidas sem resposta até o PC avisar: uma atualização reinicia o servidor em menos disto
CABECALHOS = {'User-Agent': 'heartbeat/1.0'}
INTERNET = ('https://www.gstatic.com/generate_204', 'https://api.github.com/zen')

_transporte: httpx.AsyncBaseTransport | None = None  # os testes trocam


class NaoDeu(Exception):
    """Em palavras, pra tela."""


def _cliente() -> httpx.AsyncClient:
    return httpx.AsyncClient(timeout=httpx.Timeout(15.0), transport=_transporte, headers=CABECALHOS, follow_redirects=True)


def pra_tela() -> dict:
    """`vale`: só no servidor. No PC, desligar o computador soaria como queda todo dia."""
    from . import nuvem
    a = banco.ajuste(AJUSTE) or {}
    return {'vale': nuvem.ligado(), 'ligado': bool(a.get('endereco')), 'bateu': a.get('bateu'), 'erro': a.get('erro')}


async def ligar(endereco: str) -> dict:
    endereco = endereco.strip()
    if not endereco.startswith('https://') or ' ' in endereco or len(endereco) > 500:
        raise NaoDeu('o endereço precisa começar com https://')
    banco.guardar_ajuste(AJUSTE, {'endereco': cofre.selar(endereco)})
    if not await bater():
        erro = pra_tela()['erro']
        banco.apagar_ajuste(AJUSTE)
        raise NaoDeu(f'a primeira batida não chegou: {erro}')
    return pra_tela()


def desligar() -> dict:
    banco.apagar_ajuste(AJUSTE)
    return pra_tela()


async def bater(agora: dt.datetime | None = None) -> bool:
    a = banco.ajuste(AJUSTE) or {}
    endereco = cofre.abrir(a.get('endereco'))
    if not endereco or endereco == cofre.ILEGIVEL:
        return False
    try:
        async with _cliente() as c:
            r = await c.get(endereco)
        erro = None if r.status_code < 400 else f'o serviço respondeu {r.status_code}'
    except httpx.HTTPError as e:
        erro = f'o serviço não respondeu ({type(e).__name__})'
    if (banco.ajuste(AJUSTE) or {}).get('endereco') == a['endereco']:  # ele pode ter trocado no meio
        quando = (agora or dt.datetime.now()).isoformat(timespec='seconds')
        banco.guardar_ajuste(AJUSTE, {**a, 'erro': erro, **({} if erro else {'bateu': quando})})
    return erro is None


async def vigiar() -> None:
    while True:
        try:
            await bater()
        except Exception:
            log.exception('a batida falhou')
        await asyncio.sleep(CADA)


# — No PC ————————————————————————————————————————————————————————————————————————————————————————————

async def _tem_internet() -> bool:
    async with _cliente() as c:
        for onde in INTERNET:
            try:
                await c.get(onde)
                return True
            except httpx.HTTPError:
                continue
    return False


async def _responde() -> bool:
    from . import casa
    try:
        endereco, _ = casa.alvo()
        async with httpx.AsyncClient(timeout=httpx.Timeout(10.0), transport=_transporte) as c:
            return (await c.get(f'{endereco}/saude')).status_code == 200
    except (casa.NaoMudou, httpx.HTTPError):
        return False


_la = {'faltas': 0, 'desde': None, 'avisou': False}


async def olhar(agora: dt.datetime | None = None) -> str | None:
    """Uma olhada do PC na nuvem. Devolve o que avisou, se avisou."""
    from . import avisos
    agora = agora or dt.datetime.now()
    if await _responde():
        desde, avisou = _la['desde'], _la['avisou']
        _la.update(faltas=0, desde=None, avisou=False)
        if not avisou:
            return None
        texto = f'A nuvem voltou. Ficou sem responder desde as {desde:%H:%M}.'
    else:
        _la['faltas'] += 1
        _la['desde'] = _la['desde'] or agora
        if _la['avisou'] or _la['faltas'] < FALTAS:
            return None
        if not await _tem_internet():
            return None  # é a internet daqui: a nuvem pode estar bem
        _la['avisou'] = True
        texto = f'A nuvem não responde desde as {_la["desde"]:%H:%M}. O que você pedir agora não chega nela.'
    if avisos.ligados() and avisos.NO_WINDOWS:
        await avisos._windows('Solis', texto, 'nuvem-fora')
    return texto


async def olhar_sempre() -> None:
    from . import casa
    while True:
        await asyncio.sleep(OLHA)
        try:
            if casa.na_nuvem():
                await olhar()
            else:
                _la.update(faltas=0, desde=None, avisou=False)
        except Exception:
            log.exception('a olhada na nuvem falhou')
