"""Os agentes do Solis (docs/AGENTES.md, 28/12/2026): alguém com nome, cargo e
instruções, que faz um trabalho por inteiro e deixa o histórico.

Cada vez que um agente trabalha é uma conversa, pelo mesmo caminho de uma
mensagem (main.enviar): qualquer cérebro serve, as ferramentas são as do corpo do
Solis, e o que pede aprovação pede o mesmo cartão. O que muda é só a nota com
quem ele é. Parado, um agente não gasta nada.

Quem chama:
- ele, pela conversa ou pela voz ("pede pro Atlas ver isso"): a ferramenta
  chamar_agente. Na conversa, quem chamou espera e segue com o resultado; pela
  voz, o agente trabalha no fundo e o Solis avisa quando acabar;
- ele, pela tela Agentes: no fundo, com o aviso no fim;
- o relógio: uma tarefa agendada com agente (agendadas.py);
- o Gerente (`chefe`): é o único agente que chama outros, até CHAMADAS_MAX por
  missão, e nunca outro chefe. Sem isso, um agente chamando outro não teria fim.

O estado que a tela mostra é o de verdade: `trabalhando` só com a conversa
rodando agora neste servidor, `esperando` só com um cartão aberto. Se o servidor
caiu no meio, a vez aparece como interrompida.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import unicodedata
from typing import AsyncIterator, Awaitable, Callable

from . import avisos, banco

log = logging.getLogger('solis.agentes')

CHAMADAS_MAX = 6
NOME_MAX, CARGO_MAX, INSTRUCOES_MAX, PEDIDO_MAX = 40, 60, 6000, 4000

# As vezes rodando agora (vez → tem cartão esperando), e as conversas onde ele
# está falando pela voz (main._responder põe e tira).
_vivas: dict[int, bool] = {}
pela_voz: set[int] = set()
_tarefas: set[asyncio.Task] = set()
# O laço do servidor (main._responder põe). O Claude chama as ferramentas do laço da
# thread dele, e a conversa do agente tem que nascer no do servidor: o Parar é de lá.
laco: asyncio.AbstractEventLoop | None = None

# (conversa, pedido, agente, privada) → os eventos da resposta. O main põe aqui
# (ele importa este módulo, e não o contrário).
enviar: Callable[[int, str, dict, bool], Awaitable[AsyncIterator[dict]]] | None = None
parar: Callable[[int], None] = lambda conversa: None


class Invalido(ValueError):
    pass


def _simples(texto: str) -> str:
    sem = unicodedata.normalize('NFD', texto or '')
    return ' '.join(''.join(c for c in sem if not unicodedata.combining(c)).lower().split())


def rotulo(a: dict) -> str:
    return f'{a["nome"]} · {a["cargo"]}' if a['cargo'] else a['nome']


def achar(nome: str) -> dict | None:
    """Pelo nome ou pelo cargo, sem acento nem maiúscula ("Atlas", "o pesquisador",
    "Atlas · Pesquisador")."""
    n = re.sub(r'^(o|a) ', '', _simples(nome))
    todos = banco.agentes()
    for chave in (lambda a: a['nome'], lambda a: a['cargo'], rotulo):
        for a in todos:
            if n and _simples(chave(a)) == n:
                return a
    return None


def quem_ha() -> str:
    return ', '.join(rotulo(a) for a in banco.agentes()) or 'nenhum ainda'


def citado(texto: str) -> bool:
    """O pedido fala de um agente (pelo nome, ou a palavra): vai com as
    ferramentas, senão o cérebro responde "não tenho agentes"."""
    t = _simples(texto)
    if re.search(r'\bagentes?\b', t):
        return True
    return any(re.search(rf'\b(o|a|pro|pra|ao|do|da|com o|com a) {re.escape(_simples(a["nome"]))}\b', t)
               for a in banco.agentes())


def validar(nome: str, cargo: str, instrucoes: str, cerebro: str | None, id_: int | None = None) -> dict:
    from . import cerebros
    nome, cargo, instrucoes = ' '.join(nome.split()), ' '.join(cargo.split()), instrucoes.strip()
    if not nome or len(nome) > NOME_MAX:
        raise Invalido('nome')
    if not instrucoes:
        raise Invalido('instruções')
    if cerebro and cerebro not in cerebros.NOMES:
        raise Invalido('cérebro')
    if any(_simples(a['nome']) == _simples(nome) and a['id'] != id_ for a in banco.agentes()):
        raise Invalido('nome repetido')
    return {'nome': nome, 'cargo': cargo[:CARGO_MAX], 'instrucoes': instrucoes[:INSTRUCOES_MAX],
            'cerebro': cerebro or None}


def nota(a: dict) -> str:
    """Quem o cérebro é nesta resposta."""
    equipe = ''
    if a['chefe']:
        outros = '\n'.join(f'- {rotulo(x)}: {x["instrucoes"][:200]}' for x in banco.agentes() if not x['chefe'])
        equipe = (f'\nA sua equipe (chame com mcp__solis__chamar_agente, no máximo {CHAMADAS_MAX} chamadas; quem é '
                  f'chamado não vê esta conversa, então o pedido leva tudo o que ele precisa saber):\n{outros}\nNuma pasta de projeto com '
                  'mais de uma parte: escreva o plano com mcp__solis__anotar_no_caderno, separe as pastas com '
                  'mcp__solis__dividir_projeto, e no fim confira você mesmo o todo funcionando (rode os testes, abra o que '
                  'foi feito): partes prontas não garantem que juntas funcionam.')
    return (f'\n\n[Nesta conversa você é {rotulo(a)}, um agente do Solis. As suas instruções:\n{a["instrucoes"]}'
            f'{equipe}\nVocê trabalha sozinho: o usuário pode não estar olhando agora. Faça o trabalho inteiro com as '
            'suas ferramentas, sem perguntar, e termine com o resultado pronto pra ler. Diga o que não conseguiu fazer '
            'ou confirmar; nunca invente um resultado. O que precisa da aprovação do usuário mostra um cartão pra '
            'ele.]')


def estado(vez: dict | None) -> str:
    if vez is None:
        return 'parado'
    if vez['id'] in _vivas:
        return 'esperando' if _vivas[vez['id']] else 'trabalhando'
    return vez['estado'] or 'interrompida'


def vez_de_agora(agente: int) -> dict | None:
    """A que está rodando (ele pode ter mais de uma), ou a última."""
    vezes = banco.vezes(agente)
    return next((v for v in vezes if v['id'] in _vivas), vezes[0] if vezes else None)


async def trabalhar(a: dict, pedido: str, *, de: int | None = None, privada: bool = False, titulo: str = '',
                    marcar: Callable[..., None] | None = None, ao_abrir: Callable[[int], None] | None = None,
                    cerebro: str | None = None) -> dict:
    """Uma vez do agente, do começo ao fim: {'conversa', 'estado', 'texto'}.
    `de`: a conversa que chamou; os cartões dele aparecem também nela (`marcar`)."""
    conversa = banco.nova_conversa()
    banco.guardar_titulo(conversa, titulo or a['nome'])
    vez = banco.abrir_vez(a['id'], conversa, de)
    # Quem chamou trabalha numa pasta de projeto: o agente trabalha na mesma, no mesmo modo.
    if de is not None and (onde := banco.projeto_da_conversa(de))['pasta']:
        banco.guardar_projeto(conversa, onde['pasta'], onde['modo'], (onde['projeto'] or {}).get('id'))
    _vivas[vez] = False
    if ao_abrir:
        ao_abrir(conversa)
    como, abertos = 'falhou', set()
    try:
        async for e in await enviar(conversa, pedido[:PEDIDO_MAX], {**a, 'cerebro': cerebro or a['cerebro']}, privada):
            etapa = e.get('etapa')
            if etapa == 'aprovacao':
                abertos.add(e.get('id'))
                if marcar is None:  # no fundo: ninguém está vendo o cartão
                    await avisos.esperando(rotulo(a), e.get('resumo') or '', conversa)
            elif etapa == 'aprovacao_resposta':
                abertos.discard(e.get('id'))
            elif etapa == 'fim':
                como = 'parou' if e.get('parada') else 'falhou' if e.get('cortada') else 'feito'
            if etapa in ('aprovacao', 'aprovacao_resposta'):
                _vivas[vez] = bool(abertos)
                if marcar:
                    marcar(etapa, **{**{k: v for k, v in e.items() if k not in ('etapa', 't')}, 'agente': a['nome']})
        ultima = banco.mensagens(conversa)[-1:]
        texto = ultima[0]['texto'].strip() if ultima and ultima[0]['papel'] == 'solis' else ''
        if como == 'feito' and not texto:
            como = 'falhou'
        return {'conversa': conversa, 'estado': como, 'texto': texto}
    except asyncio.CancelledError:
        # Pararam quem chamou: o agente para junto, senão seguiria gastando.
        como = 'parou'
        parar(conversa)
        raise
    finally:
        _vivas.pop(vez, None)
        banco.fechar_vez(vez, como)


async def _no_fundo(a: dict, pedido: str, **extra) -> None:
    try:
        r = await trabalhar(a, pedido, **extra)
    except Exception:
        log.exception('o agente %s falhou', a['nome'])
        r = {'conversa': 0, 'estado': 'falhou', 'texto': ''}
    if r['estado'] == 'parou':
        return  # foi ele que parou: não precisa contar
    # A resposta privada não aparece no aviso (a tela bloqueada mostra).
    texto = ('Terminou. O resultado está na conversa.' if extra.get('privada') and r['texto'] else r['texto']) \
        if r['estado'] == 'feito' else 'Não consegui terminar.'
    await avisos.mostrar(rotulo(a), ' '.join(texto.split())[:160], f'agente-{a["id"]}-{r["conversa"]}')


async def mandar(a: dict, pedido: str, **extra) -> int:
    """Põe pra trabalhar no fundo e devolve a conversa, que já existe."""
    aberta: asyncio.Future = asyncio.get_running_loop().create_future()
    t = asyncio.create_task(_no_fundo(a, pedido, ao_abrir=aberta.set_result, **extra))
    _tarefas.add(t)
    t.add_done_callback(_tarefas.discard)
    return await aberta


# — As ferramentas (corpo.py) ————————————————————————————————————————————————————
async def chamar(args: dict, ctx) -> str:
    if laco is not None and laco.is_running() and laco is not asyncio.get_running_loop():
        return await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(_chamar(args, ctx), laco))
    return await _chamar(args, ctx)


async def _chamar(args: dict, ctx) -> str:
    pedido = str(args.get('pedido') or '').strip()
    a = achar(str(args.get('agente') or ''))
    if a is None:
        return f'Não há esse agente. Os que existem: {quem_ha()}.'
    if not pedido:
        return 'Faltou o pedido: escreva o que o agente deve fazer, com tudo o que ele precisa saber.'
    vez = banco.vez_da_conversa(ctx.conversa) if ctx.conversa is not None else None
    if vez:
        eu = banco.agente(vez['agente'])
        if not eu or not eu['chefe']:
            return 'Só o Gerente chama outros agentes. Faça você mesmo, com as suas ferramentas.'
        if a['chefe']:
            return 'Um gerente não chama outro: passe a parte pra um agente da equipe, ou faça você.'
        if banco.chamadas_de(ctx.conversa) >= CHAMADAS_MAX:
            return f'Já foram {CHAMADAS_MAX} chamadas nesta missão: termine com o que você já tem.'
    from . import cerebros
    quer = str(args.get('cerebro') or '').strip().lower()
    cerebro = next((c for c, r in cerebros.NOMES.items() if quer in (c, r.lower())), None) if quer else None
    privada = bool(ctx.privado and ctx.conversa is not None and banco.tem_privada(ctx.conversa))
    if ctx.conversa in pela_voz:
        await mandar(a, pedido, de=ctx.conversa, privada=privada, cerebro=cerebro)
        return (f'{rotulo(a)} começou a trabalhar nisso agora, no fundo. Diga ao usuário, em uma frase, que ele recebe '
                'um aviso quando acabar e que o resultado fica na tela Agentes. Você ainda não tem o resultado.')
    r = await trabalhar(a, pedido, de=ctx.conversa, privada=privada, marcar=ctx.marcar, cerebro=cerebro)
    if r['estado'] == 'feito':
        return f'{rotulo(a)} terminou. O resultado:\n\n{r["texto"]}'
    ate = f' O que ficou pronto antes disso:\n\n{r["texto"]}' if r['texto'] else ''
    return f'{rotulo(a)} não terminou ({"foi parado" if r["estado"] == "parou" else "falhou no meio"}).{ate}'


async def criar(args: dict) -> str:
    """Cria, ou muda o que já existe com o mesmo nome (o cartão diz qual dos dois)."""
    antes = achar(str(args.get('nome') or ''))
    try:
        campos = validar(antes['nome'] if antes else str(args.get('nome') or ''),
                         str(args.get('cargo') or (antes or {}).get('cargo') or ''), str(args.get('instrucoes') or ''),
                         (antes or {}).get('cerebro'), (antes or {}).get('id'))
    except Invalido as e:
        return f'Não deu pra criar: confira {e}.'
    if antes:
        banco.mudar_agente(antes['id'], **campos)
        return f'Mudei as instruções de {rotulo({**antes, **campos})}.'
    a = banco.criar_agente(**campos)
    return (f'Criado: {rotulo(a)}. Está na tela Agentes. Pra ele trabalhar agora, mcp__solis__chamar_agente; num '
            'horário, mcp__solis__agendar_tarefa com agente.')


def resumo_criar(entrada: dict) -> str:
    antes = achar(str(entrada.get('nome') or ''))
    r = rotulo({'nome': str(entrada.get('nome') or ''), 'cargo': str(entrada.get('cargo') or '')})
    return f'Mudar o agente {rotulo(antes)}' if antes else f'Criar o agente {r}'


def eventos(linhas: AsyncIterator[str]) -> AsyncIterator[dict]:
    async def ler():
        async for linha in linhas:
            yield json.loads(linha)
    return ler()
