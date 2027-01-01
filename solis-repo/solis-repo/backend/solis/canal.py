"""Por onde o pedido de agora chegou (01/01/2027).

A tela do Solis é o lugar de sempre, e tudo aparece nela. O Telegram passa pelos servidores de outra empresa: lá o que é
privado não entra nem sai, mesmo com um cérebro que pode lê-lo. Em vez de cada ferramenta lembrar disso, a porta é uma só
(psia.pode_ler e psia.le_privado) e olha aqui. Vale pra tudo que o pedido fizer: as tarefas e ferramentas herdam o contexto."""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar

_agora: ContextVar[str] = ContextVar('solis_canal', default='')

NOTAS = {
    'telegram': ('\n\n[Ele mandou isto pelo Telegram, do celular. Responda curto, em texto corrido ou lista; sem tabela. Ele não abre daí um arquivo do '
                 'computador: diga o que tem dentro. O que é privado dele não aparece pra você neste canal: se fizer falta, diga que está no Solis.]'),
}


@contextmanager
def por(qual: str):
    marca = _agora.set(qual)
    try:
        yield
    finally:
        _agora.reset(marca)


def qual() -> str:
    return _agora.get()


def de_fora() -> bool:
    """O que for dito aqui passa por uma empresa de mensagem."""
    return _agora.get() in NOTAS


def nota() -> str:
    return NOTAS.get(_agora.get(), '')
