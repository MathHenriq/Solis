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

A equipe (31/12/2026): cada agente responde a alguém, ao Solis, à Eva, ao Ed ou ao
Assessor (`equipe`). Quando o Ed responde numa conversa, ele sabe quem é da equipe
dele, passa o trabalho e é ele quem conta o resultado. Um agente criado enquanto o Ed
fala nasce na equipe do Ed. A PSIA não tem equipe: o que ele conta a ela não é passado
adiante, e um agente chamado de uma fala selada só trabalha no cérebro do PC.

O estado que a tela mostra é o de verdade: `trabalhando` só com a conversa
rodando agora neste servidor, `esperando` só com um cartão aberto. Se o servidor
caiu no meio, a vez aparece como interrompida.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time
import unicodedata
from typing import AsyncIterator, Awaitable, Callable

from . import avisos, banco, licoes, limites, personalidades

log = logging.getLogger('solis.agentes')

CHAMADAS_MAX = 6
EQUIPES = ('solis', 'eva', 'ed', 'assessor')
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
respondendo: Callable[[int], bool] = lambda conversa: False
# Os que trabalham no fundo pra uma conversa (a conversa deles → quem pediu, desde quando).
_fundo: dict[int, dict] = {}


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


def da_equipe(quem: str) -> list[dict]:
    return [a for a in banco.agentes() if a['equipe'] == quem]


def tem_equipe(conversa: int | None) -> bool:
    """Quem está respondendo aqui (o Ed, a Eva, o Assessor) tem gente: a resposta vai com as ferramentas."""
    quem = personalidades.da_conversa(conversa)
    return quem != 'solis' and bool(da_equipe(quem))


def _na_equipe(quem: str) -> str:
    """'na equipe do Ed' (o Solis não precisa dizer: é o de sempre)."""
    p = personalidades.de(quem)
    return '' if p.id == 'solis' else f'na equipe d{p.chamado}'


def quem_ha() -> str:
    return ', '.join(rotulo(a) + (f' ({e})' if (e := _na_equipe(a['equipe'])) else '') for a in banco.agentes()) or 'nenhum ainda'


# "Pesquisa isso enquanto eu vejo aquilo" (pedido dele em 11/11): vai pro fundo e volta sozinho.
_FUNDO = r'(?:enquanto (?:isso|eu|a gente)|em paralelo|(?:no|em segundo) (?:fundo|plano)|ao fundo)'
AO_FUNDO = re.compile(rf'\bpesquis\w*\b.{{0,120}}\b{_FUNDO}\b|\b{_FUNDO}\b.{{0,120}}\bpesquis', re.S)


def chamado(texto: str) -> dict | None:
    """O agente com quem ele está falando: "Atlas, compara X e Y", "pede pro Atlas comparar". "O que o Atlas faz?" é
    pergunta sobre ele, e não conta."""
    t = _simples(texto).strip()
    for a in banco.agentes():
        nome = re.escape(_simples(a['nome']))
        if re.match(rf'(?:(?:solis|ei|oi|ok)[\s,]+)*{nome}(?:\s*[,:]\s*\S|\s+(?!e\b|eh\b|foi\b|esta\b|faz\b)\w{{3,}})', t) \
                or re.search(rf'\b(?:pede|peca|pedir|manda|mande|fala|fale|diz|diga|chama|chame|passa|passe)\b.{{0,40}}\b(?:o|a|pro|pra|ao|com o|com a|para o|para a) {nome}\b', t):
            return a
    return None


def nota_dos_citados(texto: str) -> str:
    """"O Atlas é bom em quê?": quem responde precisa saber quem ele é (a Groq dizia que não conhecia nenhum Atlas, 01/01/2027)."""
    t = _simples(texto)
    quais = [a for a in banco.agentes() if re.search(rf'\b{re.escape(_simples(a["nome"]))}\b', t)]
    return f'\n\n[Agentes dele com um nome citado nesta mensagem (pode ser outra pessoa com o mesmo nome: veja pelo assunto):\n{_um_por_linha(quais[:4])}]' if quais else ''


def citado(texto: str) -> bool:
    """O pedido fala de um agente (pelo nome, ou a palavra): vai com as
    ferramentas, senão o cérebro responde "não tenho agentes"."""
    t = _simples(texto)
    if re.search(r'\bagentes?\b', t) or AO_FUNDO.search(t) or chamado(texto):
        return True
    return any(re.search(rf'\b(o|a|pro|pra|ao|do|da|com o|com a) {re.escape(_simples(a["nome"]))}\b', t)
               for a in banco.agentes())


def validar(nome: str, cargo: str, instrucoes: str, cerebro: str | None, id_: int | None = None,
            equipe: str | None = None, so_olha: bool = False) -> dict:
    from . import cerebros
    nome, cargo, instrucoes = ' '.join(nome.split()), ' '.join(cargo.split()), instrucoes.strip()
    if not nome or len(nome) > NOME_MAX:
        raise Invalido('nome')
    if not instrucoes:
        raise Invalido('instruções')
    if cerebro and cerebro not in cerebros.NOMES:
        raise Invalido('cérebro')
    if equipe and equipe not in EQUIPES:
        raise Invalido('equipe')
    if any(_simples(a['nome']) == _simples(nome) and a['id'] != id_ for a in banco.agentes()):
        raise Invalido('nome repetido')
    return {'nome': nome, 'cargo': cargo[:CARGO_MAX], 'instrucoes': instrucoes[:INSTRUCOES_MAX],
            'cerebro': cerebro or None, 'equipe': equipe or 'solis', 'so_olha': bool(so_olha)}


# O que as instruções do agente dizem que ele faz → os assuntos que vão com ele (assuntos.py). O resto ele abre com o
# mais_ferramentas. Com o corpo inteiro, o Atlas pesava 6.500 tokens antes de ler uma página, e a Groq grátis só aceita
# 8.000 por pedido: qualquer leitura o derrubava (medido em 31/12/2026).
_FAZ = {
    'internet': re.compile(r'\b(?:internet|pesquis\w*|fontes?|sites?|noticias?|navegador)\b'),
    'arquivos': re.compile(r'\b(?:arquivos?|projeto|codigo|documentos?|planilhas?|pastas?|pdfs?)\b'),
    'terminal': re.compile(r'\b(?:codigo|programa|testes|terminal|comandos?|scripts?)\b'),
}
_DA_EQUIPE = {'ed': {'treino'}, 'eva': {'planos', 'agenda'}, 'assessor': {'dinheiro', 'agenda'}}


def assuntos_de(a: dict, pedido: str, conversa: int | None = None) -> set[str]:
    """Os assuntos com que o agente começa: os do ofício dele e os do pedido."""
    from . import assuntos, bases, oficina
    pasta = banco.projeto_da_conversa(conversa)['pasta'] if conversa is not None else None
    if oficina.na_bancada(pasta):
        return {'nenhum'}
    oficio, junto = _simples(f'{a["cargo"]} {a["instrucoes"]}'), assuntos.do_pedido(pedido) - {'agentes'}
    junto |= {nome for nome, r in _FAZ.items() if r.search(oficio)} | _DA_EQUIPE.get(a['equipe'], set())
    if a['chefe']:
        junto |= {'agentes'}
    if bases.tem(bases.de_quem_responde(None, a)):
        junto |= {'fontes'}
    if pasta:
        junto |= {'projeto', 'arquivos'}
    return junto or {'memoria'}


def de_quem_e(conversa: int) -> dict | None:
    """O agente dono da conversa, quando o usuário volta a escrever nela: é com ele que se continua falando, a não ser que o
    usuário tenha chamado o Ed, a Eva ou outro ali. None numa conversa comum."""
    vez = banco.vez_da_conversa(conversa)
    return banco.agente(vez['agente']) if vez and personalidades.da_conversa(conversa) == 'solis' else None


def nota(a: dict, conversando: bool = False) -> str:
    """Quem o cérebro é nesta resposta. `conversando`: o usuário voltou à conversa do agente e está falando com ele agora."""
    equipe = ''
    if a['chefe']:
        outros = _um_por_linha(x for x in banco.agentes() if not x['chefe'])
        equipe = (f'\nA sua equipe (chame com mcp__solis__chamar_agente, no máximo {CHAMADAS_MAX} chamadas; quem é '
                  f'chamado não vê esta conversa, então o pedido leva tudo o que ele precisa saber):\n{outros}\nNuma pasta de projeto com '
                  'mais de uma parte: escreva o plano com mcp__solis__anotar_no_caderno, separe as pastas com '
                  'mcp__solis__dividir_projeto, e no fim confira você mesmo o todo funcionando (rode os testes, abra o que '
                  'foi feito): partes prontas não garantem que juntas funcionam.')
    elif a['equipe'] != 'solis':
        p = personalidades.de(a['equipe'])
        equipe = f'\nVocê é da equipe d{p.chamado}, que cuida de {p.nicho}: quem lê o seu resultado primeiro é {p.artigo} {p.nome}.'
    aprendeu = licoes.em_texto('agente', a['id'])
    aprendeu = f'\nO que o usuário já corrigiu em você, e vale sempre:\n{aprendeu}' if aprendeu else ''
    olha = f'\n{limites.TEXTO}' if a['so_olha'] else ''
    fim = ('O trabalho desta conversa você já fez, e o usuário está falando com você agora sobre ele: responda ao que ele disse e refaça o '
           'que ele pedir. Nunca invente um resultado.' if conversando else
           'Você trabalha sozinho: o usuário pode não estar olhando agora. Faça o trabalho inteiro com as '
           'suas ferramentas, sem perguntar, e termine com o resultado pronto pra ler. Diga o que não conseguiu fazer '
           'ou confirmar; nunca invente um resultado. O que precisa da aprovação do usuário mostra um cartão pra ele.')
    return (f'\n\n[Nesta conversa você é {rotulo(a)}, um agente do Solis. As suas instruções:\n{a["instrucoes"]}'
            f'{aprendeu}{equipe}{olha}\n{fim}]')


def _um_por_linha(quais) -> str:
    return '\n'.join(f'- {rotulo(x)}: {x["instrucoes"][:200]}' for x in quais)


def nota_da_equipe(quem: str) -> str:
    """Pra quem responde na conversa: a equipe dele, e que ele responde por ela. Sem equipe, nada
    (o Solis já vê todos na própria ferramenta)."""
    dele = da_equipe(quem) if quem != 'solis' else []
    if not dele:
        return ''
    return (f'\n\n[A sua equipe:\n{_um_por_linha(dele)}\nQuando o pedido é da especialidade de um deles, ou dá trabalho '
            'que ele faz melhor, passe com mcp__solis__chamar_agente (ele não vê esta conversa: o pedido leva tudo o que '
            'precisa saber). Depois responda você, no seu jeito, com o resultado, e diga quem fez. O que é uma conversa ou '
            'uma pergunta rápida, responda você mesmo, sem chamar ninguém.]')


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
                    cerebro: str | None = None, modelo: str | None = None, onde: tuple[str, str] | None = None, no_fim: Callable[[str], None] | None = None,
                    conversa: int | None = None, entrega: bool = False, so_ele: bool = False) -> dict:
    """Uma vez do agente, do começo ao fim: {'conversa', 'estado', 'texto'}.
    `de`: a conversa que chamou; os cartões dele aparecem também nela (`marcar`).
    `onde`: (a pasta, o modo) dele, em vez da de quem chamou. `no_fim`: recebe a resposta pronta, antes de quem chamou.
    `conversa`, `entrega`, `so_ele`: a entrega de um projeto (entregas.py), que volta à mesma conversa a cada tentativa."""
    nova = conversa is None
    if nova:
        conversa = banco.nova_conversa()
        banco.guardar_titulo(conversa, titulo or a['nome'])
    vez = banco.abrir_vez(a['id'], conversa, de)
    # Quem chamou trabalha numa pasta de projeto: o agente trabalha na mesma, no mesmo modo.
    if not nova:
        pass
    elif onde:
        banco.guardar_projeto(conversa, *onde)
    elif de is not None and (la := banco.projeto_da_conversa(de))['pasta']:
        banco.guardar_projeto(conversa, la['pasta'], la['modo'], (la['projeto'] or {}).get('id'))
    _vivas[vez] = False
    if ao_abrir:
        ao_abrir(conversa)
    como, abertos, motivo, no_meio = 'falhou', set(), '', False
    try:
        from . import roteador
        quem = {**a, 'cerebro': cerebro or (a['cerebro'] if roteador.ligado(a['cerebro']) else None), 'modelo': modelo, 'entrega': entrega, 'so_ele': so_ele}
        async for e in await enviar(conversa, pedido if entrega or not nova else pedido[:PEDIDO_MAX], quem, privada):
            etapa = e.get('etapa')
            if e.get('erro'):
                motivo = f'{e["cerebro"]}: {e["motivo"]}' if e.get('motivo') else 'nenhum cérebro respondeu'
            if etapa == 'aprovacao':
                abertos.add(e.get('id'))
                if marcar is None:  # no fundo: ninguém está vendo o cartão
                    await avisos.esperando(rotulo(a), e.get('resumo') or '', conversa)
            elif etapa == 'aprovacao_resposta':
                abertos.discard(e.get('id'))
            elif etapa == 'interrompida':  # a cota acabou no meio: o que ele escreveu é uma parte, não o resultado
                motivo, no_meio = e.get('motivo') or 'parou no meio', True
            elif etapa == 'fim':
                como = 'parou' if e.get('parada') else 'falhou' if e.get('cortada') or no_meio else 'feito'
            if etapa in ('aprovacao', 'aprovacao_resposta'):
                _vivas[vez] = bool(abertos)
                if marcar:
                    marcar(etapa, **{**{k: v for k, v in e.items() if k not in ('etapa', 't')}, 'agente': a['nome']})
        ultima = banco.mensagens(conversa)[-1:]
        texto = ultima[0]['texto'].strip() if ultima and ultima[0]['papel'] == 'solis' else ''
        if como == 'feito' and not texto:
            como = 'falhou'
        if no_fim and como == 'feito':
            no_fim(texto)
        return {'conversa': conversa, 'estado': como, 'texto': texto, 'motivo': motivo, 'no_meio': no_meio}
    except asyncio.CancelledError:
        # Pararam quem chamou: o agente para junto, senão seguiria gastando.
        como = 'parou'
        parar(conversa)
        raise
    finally:
        _vivas.pop(vez, None)
        banco.fechar_vez(vez, como)


async def _entregar(de: int, a: dict, r: dict, privada: bool) -> None:
    """O resultado do que rodou no fundo entra na conversa que pediu, quando ela estiver quieta: no
    meio de uma resposta, entraria entre a pergunta e a resposta dela."""
    for _ in range(600):
        if not respondendo(de):
            break
        await asyncio.sleep(1)
    if not banco.existe(de):
        return
    ultima = banco.mensagens(r['conversa'])[-1:] if r['conversa'] else []
    texto = (f'**{rotulo(a)} terminou.**\n\n{r["texto"]}' if r['estado'] == 'feito'
             else f'**{rotulo(a)} não conseguiu terminar.** O que ele fez está na tela Agentes.')
    banco.adicionar(de, 'solis', texto, privada=privada, cerebro=(ultima[0]['cerebro'] if ultima else None) or 'solis',
                    personalidade=personalidades.da_conversa(de))  # quem responde pela equipe


def no_fundo_de(conversa: int) -> list[dict]:
    """Pra tela da conversa (GET /conversas/{id}/fundo), no formato dos ajudantes do Claude."""
    return [{'id': f'agente-{c}', 'tipo': 'ajudante', 'comando': '', 'descricao': f['descricao'], 'segundos': int(time.time() - f['inicio']), 'saida': ''}
            for c, f in list(_fundo.items()) if f['de'] == conversa]


async def _no_fundo(a: dict, pedido: str, trazer: bool = False, **extra) -> None:
    abrir, minha = extra.pop('ao_abrir'), []

    def ao_abrir(conversa: int) -> None:
        if trazer and extra.get('de') is not None:
            minha.append(conversa)
            _fundo[conversa] = {'de': extra['de'], 'inicio': time.time(), 'descricao': f'{rotulo(a)}: {" ".join((extra.get("titulo") or pedido).split())[:80]}'}
        abrir(conversa)
    try:
        await _no_fundo_ate_o_fim(a, pedido, trazer, ao_abrir, extra)
    finally:
        for c in minha:
            _fundo.pop(c, None)


async def _no_fundo_ate_o_fim(a: dict, pedido: str, trazer: bool, ao_abrir, extra: dict) -> None:
    from . import missoes
    minha = 0

    def abriu(conversa: int) -> None:
        nonlocal minha
        minha = conversa
        if not extra.get('no_fim'):  # o protótipo da oficina: quem espera o fim dele é o código que chamou, e não sobrevive a uma queda
            missoes.comecou(conversa, pedido, {**extra, 'trazer': trazer})
        ao_abrir(conversa)
    try:
        r = await trabalhar(a, pedido, ao_abrir=abriu, **extra)
    except Exception:
        log.exception('o agente %s falhou', a['nome'])
        r = {'conversa': 0, 'estado': 'falhou', 'texto': ''}
    if r['estado'] == 'falhou' and await missoes.adiar(a, minha, r.get('motivo') or ''):
        return  # parou no meio, e volta sozinho de onde estava
    missoes.acabou(minha)
    if r['estado'] == 'parou':
        return  # foi ele que parou: não precisa contar
    if trazer and extra.get('de') is not None:
        await _entregar(extra['de'], a, r, bool(extra.get('privada')))
    # A resposta privada não aparece no aviso (a tela bloqueada mostra).
    o_que = '' if extra.get('privada') else f'"{" ".join((extra.get("titulo") or pedido).split())[:90]}"'
    feito = r['estado'] == 'feito'
    texto = ('Terminou. O resultado está na conversa.' if extra.get('privada') and r['texto'] else r['texto']) if feito else \
        f'Não consegui terminar{" " + o_que if o_que else ""}.' + (f' {r["motivo"]}.' if r.get('motivo') and o_que else '')
    # Na mensagem ele diz de qual pedido fala: no celular, a conversa não está à vista.
    await avisos.mostrar(rotulo(a), ' '.join(texto.split())[:160], f'agente-{a["id"]}-{r["conversa"]}',
                         inteiro=f'Terminei {o_que}. {texto}' if feito and o_que else texto, conversa=r['conversa'],
                         **({} if feito else {'tipo': 'falha', 'liga': ('falhou', f'agente-{a["id"]}')}))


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
    cerebro = cerebros.achar(quer) if (quer := str(args.get('cerebro') or '')).strip() else None
    from . import psia
    # Privada: quem chama leu coisa privada daqui (o PC, ou quem ele liberou), ou a fala de agora é selada (a da PSIA também: quem
    # ele liberou pra pensar com ela foi um cérebro, e não os outros da ordem).
    privada = bool((ctx.privado or psia.le_privado(getattr(ctx, 'cerebro', ''))) and ctx.conversa is not None and banco.tem_privada(ctx.conversa)) \
        or banco.ultima_fala_selada(ctx.conversa)
    if ctx.conversa in pela_voz or (args.get('ao_fundo') is True and not vez):
        await mandar(a, pedido, de=ctx.conversa, privada=privada, cerebro=cerebro, trazer=True)
        return (f'{rotulo(a)} começou a trabalhar nisso agora, no fundo. Diga ao usuário, em uma frase, que ele recebe '
                'um aviso quando acabar e que o resultado chega nesta conversa. Você ainda não tem o resultado.')
    r = await trabalhar(a, pedido, de=ctx.conversa, privada=privada, marcar=ctx.marcar, cerebro=cerebro)
    if r['estado'] == 'feito':
        return f'{rotulo(a)} terminou. O resultado:\n\n{r["texto"]}'
    ate = f' O que ficou pronto antes disso:\n\n{r["texto"]}' if r['texto'] else ''
    por = 'foi parado' if r['estado'] == 'parou' else r.get('motivo') or 'falhou no meio'
    return f'Não terminou: {rotulo(a)} ({por}). Diga isso ao usuário, com o motivo.{ate}'


def equipe_pedida(args: dict, conversa: int | None, antes: dict | None = None) -> str:
    """A dita no pedido; senão a que o agente já tem; senão a de quem está respondendo."""
    dita = re.sub(r'^(o|a) ', '', _simples(str(args.get('equipe') or '')))
    quem = personalidades.da_conversa(conversa)
    if dita == 'solis' and not antes and quem in EQUIPES and conversa is not None:
        # A Groq preenche "solis" sozinha em "Ed, cria um agente" (medido em 01/01/2027): só vale se ele falou do Solis.
        fala = next((m['texto'] for m in reversed(banco.mensagens(conversa)) if m['papel'] == 'pessoa'), '')
        dita = 'solis' if re.search(r'\bsolis\b', _simples(fala)) else ''
    if dita in EQUIPES:
        return dita
    if antes:
        return antes['equipe']
    return quem if quem in EQUIPES else 'solis'


def olha_pedido(args: dict, antes: dict | None) -> bool:
    return (antes or {}).get('so_olha', False) if args.get('so_olha') is None else str(args['so_olha']).lower() in ('true', 'sim', '1')


async def criar(args: dict, conversa: int | None = None) -> str:
    """Cria, ou muda o que já existe com o mesmo nome (o cartão diz qual dos dois)."""
    antes = achar(str(args.get('nome') or ''))
    try:
        campos = validar(antes['nome'] if antes else str(args.get('nome') or ''),
                         str(args.get('cargo') or (antes or {}).get('cargo') or ''), str(args.get('instrucoes') or ''),
                         (antes or {}).get('cerebro'), (antes or {}).get('id'), equipe_pedida(args, conversa, antes), olha_pedido(args, antes))
    except Invalido as e:
        return f'Não deu pra criar: confira {e}.'
    if antes:
        banco.mudar_agente(antes['id'], **campos)
        return f'Mudei as instruções de {rotulo({**antes, **campos})}.'
    a = banco.criar_agente(**campos)
    onde = f', {e}' if (e := _na_equipe(a['equipe'])) else ''
    return (f'Criado: {rotulo(a)}{onde}. Está na tela Agentes. Pra ele trabalhar agora, mcp__solis__chamar_agente; num '
            'horário, mcp__solis__agendar_tarefa com agente.')


def resumo_criar(entrada: dict, conversa: int | None = None) -> str:
    antes = achar(str(entrada.get('nome') or ''))
    r = rotulo({'nome': str(entrada.get('nome') or ''), 'cargo': str(entrada.get('cargo') or '')})
    equipe = equipe_pedida(entrada, conversa, antes)
    if antes:
        muda = f', que passa pra equipe d{personalidades.de(equipe).chamado}' if equipe != antes['equipe'] else ''
        olha = olha_pedido(entrada, antes)
        muda += '' if olha == antes['so_olha'] else ', que passa a só olhar, sem mudar nada' if olha else ', que passa a poder mudar coisas'
        return f'Mudar o agente {rotulo(antes)}{muda}'
    return f'Criar o agente {r}' + (f', {e}' if (e := _na_equipe(equipe)) else '') + (', que só olha, sem mudar nada' if olha_pedido(entrada, None) else '')


def eventos(linhas: AsyncIterator[str]) -> AsyncIterator[dict]:
    async def ler():
        async for linha in linhas:
            yield json.loads(linha)
    return ler()
