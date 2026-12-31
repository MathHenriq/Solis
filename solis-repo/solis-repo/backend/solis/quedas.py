"""O Solis conta quando ele mesmo caiu (31/12/2026: "caiu o sistema").

De minuto em minuto fica anotado que ele está vivo; ao desligar com calma, isso também se anota. Se ele sobe e a última vez
não foi com calma, e faz pouco tempo, ele caiu: o app religa o servidor em segundos. Um intervalo longo não conta: pode ter sido
o PC desligado, e o Windows não dá a ele a chance de sair com calma.

O limite: com o PC desligado ou sem internet, ninguém avisa. Isso só um vigia de fora resolve, e faz sentido quando houver o
servidor na nuvem.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import os

from . import banco

log = logging.getLogger('solis.quedas')

VIVO, QUEDAS = 'vivo', 'quedas_do_solis'
BATIDA = 60          # s
CAIU_ATE = 10 * 60   # mais que isto sem sinal: pode ter sido o PC desligado
GUARDADAS = 30


def vale() -> bool:
    """Só no app instalado e no servidor: no `npm run backend`, cada arquivo mudado religa tudo."""
    from . import nuvem
    return os.environ.get('SOLIS_NO_APP') == '1' or nuvem.ligado()


def _anotar(limpo: bool, agora: dt.datetime | None = None) -> None:
    banco.guardar_ajuste(VIVO, {'em': (agora or dt.datetime.now()).isoformat(timespec='seconds'), 'limpo': limpo})


def ao_subir(agora: dt.datetime | None = None) -> dict | None:
    """Fecha o que ficou pela metade e diz se houve queda: {'de', 'ate', 'parados': [quem estava trabalhando]}."""
    agora = agora or dt.datetime.now()
    antes = banco.ajuste(VIVO)
    parados = banco.fechar_vezes_abertas()
    _anotar(False, agora)
    if not vale() or not antes or antes['limpo']:
        return None
    de = dt.datetime.fromisoformat(antes['em'])
    if not 0 <= (agora - de).total_seconds() <= CAIU_ATE:
        return None
    q = {'de': antes['em'], 'ate': agora.isoformat(timespec='seconds'), 'parados': parados}
    banco.guardar_ajuste(QUEDAS, [*(banco.ajuste(QUEDAS) or []), q][-GUARDADAS:])
    return q


def _hora(quando: str) -> str:
    d = dt.datetime.fromisoformat(quando)
    return f'{d.hour}h{d.minute:02d}'


def em_texto(q: dict) -> str:
    texto = f'Caí por volta das {_hora(q["de"])} e voltei às {_hora(q["ate"])}.'
    if q['parados']:
        texto += f' {" e ".join(q["parados"])} {"parou" if len(q["parados"]) == 1 else "pararam"} no meio: peça de novo se ainda precisar.'
    return texto


async def vigiar() -> None:
    from . import avisos
    try:
        if q := ao_subir():
            log.warning('o servidor caiu e voltou: %s', q)
            if avisos.ligados():
                await avisos.mostrar('Solis', em_texto(q), f'queda-{q["ate"]}', tipo='falha', liga=('caiu', 'solis'))
    except Exception:
        log.exception('a conferida da queda falhou')
    while True:
        await asyncio.sleep(BATIDA)
        try:
            _anotar(False)
        except Exception:
            log.exception('o sinal de vida não foi guardado')


def desligando() -> None:
    _anotar(True)
