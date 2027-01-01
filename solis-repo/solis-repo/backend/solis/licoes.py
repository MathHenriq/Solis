"""O que fica das correções dele (01/01/2027): "o botão é sempre verde", "só ferramenta grátis".

Duas portas, a mesma conta. Num projeto, sai das revisões das entregas aceitas (entregas.py). Num agente, sai do que ele responde
na conversa dele depois do primeiro pedido: é a memória própria do agente, e só ele a recebe. A ideia é dos harnesses que melhoram
com o uso (Hermes, OpenClaw, Letta: docs/HARNESS.md).

Uma IA separa o que vale pra sempre do que era só daquela vez, e o código confere: metade das palavras da regra tem que ter saído da
boca dele, e a que já existe não entra de novo. Ele vê a lista e tira o que não servir. Nada privado passa por aqui.
"""
from __future__ import annotations

import asyncio
import logging
import re
import unicodedata

from . import banco, jeito

log = logging.getLogger('solis.licoes')

MAX = 25          # por projeto ou agente: vão em toda conversa dele
SISTEMA = (
    'Você lê o que o usuário disse pra corrigir {quem} e separa só o que vale pra TODO trabalho futuro {onde}: um padrão, uma preferência, uma regra. O que era '
    'só daquela tarefa (trocar este título, consertar este erro, um pedido novo, uma pergunta) não conta. Na dúvida, não conta: o normal é não haver nenhuma. '
    'Cada regra é uma frase curta, que se entende sozinha, com as palavras dele. Não invente nem generalize além do que ele disse. Responda só um JSON: '
    '{{"regras": ["..."]}}, com no máximo 2, ou a lista vazia.')
_QUEM = {'projeto': ('um trabalho de um projeto', 'nesse projeto'), 'agente': ('um agente que trabalha pra ele', 'desse agente')}
tarefas: set[asyncio.Task] = set()


def no_fundo(coro) -> None:
    t = asyncio.get_running_loop().create_task(coro)
    tarefas.add(t)
    t.add_done_callback(tarefas.discard)


def _simples(t: str) -> str:
    return ' '.join(re.findall(r'\w+', ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if unicodedata.category(c) != 'Mn')))


def _palavras(t: str) -> set[str]:
    return {p[:5] for p in re.findall(r'[a-z0-9]{4,}', _simples(t))}


async def aprender(de: str, dono: int, disse: str, trabalho: str, entrega: int | None = None) -> int:
    """`de`: 'projeto' ou 'agente'. Devolve quantas entraram."""
    from . import mesa
    ja = banco.licoes(de, dono)
    if not disse.strip() or len(ja) >= MAX:
        return 0
    quem, onde = _QUEM[de]
    prompt = (f'O trabalho: {trabalho[:400]}\n\nO que ele disse:\n{disse[:4000]}\n\nAs regras que já existem (não repita):\n'
              + ('\n'.join(f'- {x["texto"]}' for x in ja) or '(nenhuma)'))
    try:
        d = mesa.so_o_json((await mesa.alguem('memoria', SISTEMA.format(quem=quem, onde=onde), prompt))[0]) or {}
    except Exception as erro:  # noqa: BLE001 — sem resposta, só não aprende desta vez
        log.info('%s %s: não deu pra aprender com a correção (%s)', de, dono, erro)
        return 0
    n = 0
    for x in (d.get('regras') if isinstance(d.get('regras'), list) else [])[:2]:
        t = ' '.join(str(x).split())
        minhas = _palavras(t)
        if not 8 <= len(t) <= 220 or len(minhas & _palavras(disse)) * 2 < len(minhas) or any(len(minhas & _palavras(y['texto'])) * 4 >= len(minhas) * 3 for y in ja):
            continue
        banco.nova_licao(de, dono, t, entrega)
        ja = banco.licoes(de, dono)
        n += 1
    return n


# Sem uma destas, o que ele disse ao agente é sobre aquele trabalho: nenhuma IA é chamada (a Groq grátis tem 100 pedidos por dia).
_GERAL = re.compile(r'\b(?:sempre|nunca|jamais|(?:da|na) proxima|proximas vezes|toda vez|todas? as? vez(?:es)?|cada vez|daqui pra frente|(?:de|a partir de) agora|'
                    r'nao quero (?:que|mais)|prefiro|todo relatorio|qualquer|em geral|para de|pare de)\b')


def na_hora(a: dict, texto: str) -> list[str]:
    """O que ele disse na conversa do agente e já é uma regra ("da próxima vez, traga o preço em reais"): entra em código, e vale já."""
    sempre, _ = jeito.do_texto(texto, False)
    ja = {_simples(x['texto']) for x in banco.licoes('agente', a['id'])}
    novas = [t for c in sempre if _simples(t := jeito.texto_de(c)) not in ja][:max(0, MAX - len(ja))]
    for t in novas:
        banco.nova_licao('agente', a['id'], t)
    return novas


def parece_regra(texto: str) -> bool:
    """Ele falou de um jeito que pode valer pra sempre, e não em código: aí uma IA lê (`aprender`)."""
    return not jeito.do_texto(texto, False)[0] and bool(_GERAL.search(_simples(texto)))


def em_texto(de: str, dono: int) -> str:
    return '\n'.join(f'- {x["texto"]}' for x in banco.licoes(de, dono))
