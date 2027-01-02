"""O trabalho que um agente faz no fundo e para no meio, pela cota ou porque o Solis desligou, volta sozinho de onde parou (02/01/2027; pedido do Matheus em 30/12).

As entregas de um projeto já faziam isso (entregas.py). Aqui é a missão do Gerente e o agente chamado pela tela ou "no fundo": antes, a cota acabava no meio e ela
recomeçava do zero, pedindo de novo aos outros agentes o que eles já tinham entregado.

Volta na mesma conversa, com o que a equipe já entregou e o que ele já fez, pra não repetir (um e-mail mandado não se manda de novo). Para de tentar depois de
VOLTAS_MAX. O que roda na frente dele, respondendo a conversa, não entra: ali ele está vendo."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import time

from . import agentes, avisos, banco, entregas

log = logging.getLogger('solis.missoes')

VOLTAS_MAX = 6          # PROVISÓRIO
VOLTA_S = 20            # de quanto em quanto tempo o relógio olha
DEPOIS_DE_SUBIR_S = 15
ENTREGUE_MAX = 3000     # do que cada agente entregou, quanto vai junto
PASSOS_MAX = 20


def comecou(conversa: int, pedido: str, extra: dict) -> None:
    """O título vai junto: na volta, o aviso do fim fala do pedido dele, e não do recado. O do privado não se guarda às claras."""
    titulo = '' if extra.get('privada') else extra.get('titulo') or ' '.join(pedido.split())[:90]
    banco.abrir_missao(conversa, {**{k: extra.get(k) for k in ('trazer', 'de', 'privada', 'cerebro', 'modelo')}, 'titulo': titulo})


def acabou(conversa: int) -> None:
    banco.fechar_missao(conversa)


async def adiar(a: dict, conversa: int, motivo: str) -> bool:
    """Falhou no meio: marca a volta. False: já tentou demais, e aí é falha mesmo."""
    m = banco.missao(conversa)
    if not m or m['voltas'] >= VOLTAS_MAX:
        return False
    volta, cota = entregas._espera({'cerebro': m['extra'].get('cerebro'), 'so_ele': False, 'quedas': m['voltas'] + 1})
    banco.adiar_missao(conversa, volta, cota or motivo)
    if cota and volta - time.time() > entregas.AVISAR_ESPERA_S and m['motivo'] != cota:
        oque = '' if m['extra'].get('privada') else f' de "{_pedido(conversa)[:90]}"'
        await avisos.mostrar(agentes.rotulo(a), f'Parei no meio{oque}: {cota}. Volto sozinho: {entregas._hora(volta)}.', f'agente-{a["id"]}-{conversa}-volta', conversa=conversa)
    return True


def _pedido(conversa: int) -> str:
    return ' '.join(next((m['texto'] for m in banco.mensagens(conversa) if m['papel'] == 'pessoa'), '').split())


def recado(conversa: int, motivo: str) -> str:
    """O que ele recebe na volta: o pedido, o que a equipe já entregou e o que ele já fez."""
    falas = banco.mensagens(conversa)
    pedido = next((m['texto'] for m in falas if m['papel'] == 'pessoa'), '')
    partes = [f'Você parou no meio deste trabalho ({motivo or "caiu"}). Continue de onde parou: não recomece, e não repita o que já está feito.\n\nO pedido:\n{pedido[:entregas.PEDIDO_MAX]}']
    entregue = []
    for v in banco.vezes_de(conversa):
        fim = next((m['texto'] for m in reversed(banco.mensagens(v['conversa'])) if m['papel'] == 'solis'), '')
        if v['estado'] == 'feito' and fim:
            entregue.append(f'{agentes.rotulo(v)}, pra "{_pedido(v["conversa"])[:160]}":\n{fim[:ENTREGUE_MAX]}')
    if entregue:
        partes.append('O que a equipe já te entregou (não peça de novo):\n\n' + '\n\n'.join(entregue))
    passos = [f'{str(e["ferramenta"]).rsplit("__", 1)[-1]}{": " + str(e["alvo"])[:120] if e.get("alvo") else ""}' for m in falas for e in m.get('etapas') or []
              if e.get('etapa') == 'ferramenta' and e.get('ok') and not str(e.get('ferramenta')).endswith('chamar_agente')]
    if passos:
        partes.append('O que você já fez, e vale:\n' + '\n'.join(f'- {p}' for p in dict.fromkeys(passos[-PASSOS_MAX:])))
    return '\n\n'.join(partes)


def ao_subir() -> int:
    """Na subida nada está rodando: o que estava no meio volta daqui a pouco."""
    n = 0
    for m in banco.missoes():
        if m['volta'] is None:
            if m['voltas'] >= VOLTAS_MAX:
                banco.fechar_missao(m['conversa'])
                continue
            banco.adiar_missao(m['conversa'], time.time() + DEPOIS_DE_SUBIR_S, 'o Solis desligou no meio')
            n += 1
    return n


async def andar(agora: float | None = None) -> None:
    for m in banco.missoes():
        if m['volta'] is None or m['volta'] > (agora or time.time()):
            continue
        vez = banco.vez_da_conversa(m['conversa'])
        a = banco.agente(vez['agente']) if vez else None
        if not a:
            banco.fechar_missao(m['conversa'])
            continue
        texto = recado(m['conversa'], m['motivo'])
        banco.soltar_missao(m['conversa'])
        await agentes.mandar(a, texto, conversa=m['conversa'], **{k: v for k, v in m['extra'].items() if v is not None})


async def vigiar() -> None:
    if n := ao_subir():
        log.info('%s trabalho(s) de agente pararam no meio: voltam sozinhos', n)
    while True:
        with contextlib.suppress(asyncio.TimeoutError):
            await asyncio.sleep(VOLTA_S)
        try:
            await andar()
        except Exception:  # noqa: BLE001
            log.exception('o relógio das missões falhou')
