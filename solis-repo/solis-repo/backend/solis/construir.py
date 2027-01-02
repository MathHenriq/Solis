"""Construir pela conversa (01/01/2027): "cria um projeto pra…", "na loja, faz a página inicial", "como estão as entregas?".

Os projetos e as entregas moram em codigo.py e entregas.py; aqui estão só as ferramentas que qualquer cérebro usa, na
conversa e pela voz. Pedir uma entrega não mostra cartão: ela trabalha numa cópia, e nada entra no projeto sem o aceite
dele, que é na tela Projetos."""
from __future__ import annotations

import re
import unicodedata

from . import banco, codigo, entregas, historico, modelos_projeto

QUANDO = re.compile(r'(?i)\bentregas?\b|\b(?:cri|come[cç]|mont|abr|inici)\w*\b.{0,25}\bprojeto\b|\b(?:n[oa]s?|d[oa]s?|pr[oa]s?) (?:meus? )?projetos?\b'
                    r'|\bdivid\w+\b.{0,40}\b(?:partes|etapas|entregas)\b')
_PEDE = re.compile(r'(?i)\b(?:cri|come[cç]|mont|inici|abr)\w*\b.{0,25}\b(?:um|novo|outro) (?:novo )?projeto\b|\b(?:cri|ped|faz|fa[cç]|mont|abr|mand|ver|mostr|divid|avis|fal|diz|diga)\w*\b.{0,60}\bentregas?\b'
                   r'|\b(?:como|quais|quantas|que|cad[eê]|minhas|as) (?:est[aã]o |v[aã]o |andam |s[aã]o )?(?:as )?entregas?\b(?! d[oa] (?:correio|mercado|ifood))'
                   r'|\b(?:como|o que) (?:est[áa]|t[áa]|anda|vai|falta|tem)\b.{0,30}\b(?:no|do|o) projeto\b|\bno projeto\b.{0,80}\b(?:faz|fa[cç]a|cri[ae]|conserta|corrig|adiciona|coloca|p[õo]e|muda)\w*\b'
                   r'|\b(?:faz|fa[cç]a|cri[ae]|conserta|corrig\w+|adiciona|coloca|p[õo]e|muda)\b.{0,80}\bno projeto\b'
                   # Por que a entrega tal fez assim; o que ela mudou.
                   r'|\b(?:por ?qu[eê]|o que|quem)\b.{0,50}\bentregas?\b.{0,80}\b(?:mud|fez|fiz|feit|mex|us[oa]|escolh|tir|apag|cri)\w*'
                   r'|\b(?:por ?qu[eê]|o que)\b.{0,30}\b(?:fez|mudou|mexeu|usou|escolheu|tirou)\b.{0,60}\b(?:n[ao]|d[ao]|aquela) entrega\b')
_DO_CORREIO = re.compile(r'(?i)\b(?:correios?|mercado livre|ifood|encomenda|motoboy|amazon|shopee)\b')


def pede(mensagem: str) -> bool:
    return bool(_PEDE.search(mensagem)) and not _DO_CORREIO.search(mensagem)


def fora_de_entrega(conversa: int | None) -> bool:
    """Quem já está fazendo uma entrega não abre outra: ela seria um trabalho dentro do outro, sem fim."""
    return conversa is None or banco.entrega_da_conversa(conversa) is None


def _simples(t: str) -> str:
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if unicodedata.category(c) != 'Mn')).split())


class Qual(Exception):
    """Não dá pra saber de que projeto ele fala, em português."""


def achar(nome: str, conversa: int | None) -> dict:
    """O projeto pelo nome (inteiro ou parte), senão o da conversa, senão o único que existe."""
    todos = banco.projetos()
    if not todos:
        raise Qual('não há nenhum projeto ainda. Crie um com criar_projeto')
    lista = ', '.join(f'"{p["nome"]}"' for p in todos[:12])
    if alvo := _simples(nome or ''):
        for combina in (lambda n: n == alvo, lambda n: alvo in n or n in alvo, lambda n: set(alvo.split()) & {p for p in n.split() if len(p) > 3}):
            if len(achados := [p for p in todos if _simples(p['nome']) and combina(_simples(p['nome']))]) == 1:
                return achados[0]
        raise Qual(f'não sei qual projeto é "{nome}". Os que existem: {lista}')
    do_chat = banco.projeto_da_conversa(conversa).get('projeto') if conversa is not None else None
    if do_chat and (p := banco.projeto(do_chat['id'])):
        return p
    if len(todos) == 1:
        return todos[0]
    raise Qual(f'diga em qual projeto. Os que existem: {lista}')


def _linha(e: dict) -> str:
    como = {'proposta': 'proposta, não começou', 'fila': 'na fila', 'fazendo': entregas.fase(e['id']) or 'trabalhando',
            'esperando': f'em espera ({e["motivo"]})' if e['motivo'] else 'em espera, volta sozinha', 'revisao': 'pronta pra ele rever',
            'parada': f'parada: {e["motivo"]}' if e['motivo'] else 'parada', 'pronta': 'já entrou no projeto'}.get(e['estado'], e['estado'])
    c = e['conferida'] or {}
    extra = f' {c["resumo"]}' if e['estado'] == 'revisao' and c.get('resumo') else ''
    falta = f' Ainda falta: {"; ".join(c["falta"][:3])}.' if e['estado'] in ('revisao', 'parada') and c.get('falta') else ''
    return f'- {e["titulo"]}: {como}.{extra}{falta}'


async def _criar_projeto(args: dict, ctx) -> str:
    try:
        p = await _fora(modelos_projeto.comecar, str(args.get('nome') or ''), str(args.get('objetivo') or ''), str(args.get('modelo') or ''))
    except (codigo.NaoDeu, entregas.NaoDeu) as e:
        return f'Não criei: {e}.'
    if feitas := sorted(banco.entregas(p['id']), key=lambda e: e['id']):
        return (f'Criei o projeto "{p["nome"]}", já dividido em {len(feitas)} entregas. Nenhuma começou: ele escolhe na tela Projetos.\n'
                + '\n'.join(f'{i}. {e["titulo"]}' for i, e in enumerate(feitas, 1)))
    return f'Criei o projeto "{p["nome"]}", com a pasta e o git prontos. Ele abre na tela Projetos. Pra construir nele, use pedir_entrega.'


async def _fora(f, *args):
    import asyncio
    return await asyncio.to_thread(f, *args)


async def _pedir(args: dict, ctx) -> str:
    pedido = str(args.get('pedido') or '').strip()
    try:
        p = achar(str(args.get('projeto') or ''), ctx.conversa)
        await _fora(entregas._pasta_do_projeto, banco.projeto(p['id']))  # sem git ou sem pasta, ele sabe agora
        if str(args.get('dividir') or '').lower() in ('true', 'sim', '1'):
            feitas = await entregas.planejar(p['id'], pedido)
            return (f'Dividi em {len(feitas)} entregas no projeto "{p["nome"]}". Nenhuma começou: ele escolhe na tela Projetos quais começar.\n'
                    + '\n'.join(f'{i}. {e["titulo"]}' for i, e in enumerate(feitas, 1)))
        e = entregas.criar(p['id'], pedido, str(args.get('titulo') or ''), str(args.get('pronta_quando') or ''))[0]
    except Qual as erro:
        return f'Não pedi: {erro}.'
    except entregas.NaoDeu as erro:
        return f'Não pedi: {erro}.'
    return (f'Pedi no projeto "{p["nome"]}": {e["titulo"]}. Uma IA faz numa cópia separada e outra confere; ele é avisado quando estiver pra rever, e só entra '
            'no projeto quando ele aceitar. Diga isso em uma frase e não faça o trabalho aqui.')


async def _ver(args: dict, ctx) -> str:
    nome = str(args.get('projeto') or '')
    try:
        quais = [achar(nome, ctx.conversa)] if nome.strip() else banco.projetos()
    except Qual as e:
        return f'{str(e)[0].upper()}{str(e)[1:]}.'
    partes = []
    for p in quais:
        lista = banco.entregas(p['id'])
        vivas = [e for e in lista if e['estado'] not in entregas.FECHADAS]
        prontas = [e for e in lista if e['estado'] == 'pronta']
        if vivas or (nome.strip() and lista):
            partes.append(f'Projeto "{p["nome"]}". Abertas agora: ' + ('\n' + '\n'.join(_linha(e) for e in vivas[:15]) if vivas else 'nenhuma.')
                          + (f'\nJá terminadas e dentro do projeto: {len(prontas)}' + (' (as últimas: ' + '; '.join(f'"{e["titulo"]}"' for e in prontas[-3:]) + ')' if nome.strip() else '') + '.'
                             if prontas else ''))
        elif nome.strip():
            partes.append(f'O projeto "{p["nome"]}" não tem nenhuma entrega.')
    return '\n\n'.join(partes) or ('Nenhuma entrega aberta. Projetos: ' + (', '.join(f'"{p["nome"]}"' for p in quais[:12]) or 'nenhum') + '.')


def _as_mais_parecidas(qual: str, lista: list[dict]) -> list[dict]:
    """As de título mais parecido: "a da página inicial" acha "Fazer a página inicial da loja"."""
    alvo = {p for p in _simples(qual).split() if len(p) > 2}
    notas = [(len(alvo & set(_simples(e['titulo']).split())), e) for e in lista]
    melhor = max((n for n, _ in notas), default=0)
    return [e for n, e in notas if n == melhor] if melhor else lista if len(lista) == 1 else []


async def _por_que(args: dict, ctx) -> str:
    qual, nome = str(args.get('entrega') or '').strip(), str(args.get('projeto') or '').strip()
    try:
        dele = achar(nome, ctx.conversa)['id'] if nome else None
    except Qual as e:
        return f'{str(e)[0].upper()}{str(e)[1:]}.'
    todas = [e for e in banco.entregas(dele) if e['estado'] != 'proposta']
    numero = re.fullmatch(r'\D*(\d+)\D*', qual)
    achadas = [e for e in todas if numero and e['id'] == int(numero[1])] or _as_mais_parecidas(qual, todas)
    if len(achadas) != 1:
        lista = achadas or todas[-12:]
        return 'Não há nenhuma entrega.' if not todas else 'Não sei qual. As que podem ser:\n' + '\n'.join(f'- {e["id"]}: {e["titulo"]}' for e in lista[:12])
    return ('O registro dela. Responda só pelo que está aqui; se o porquê não está escrito, diga que não ficou registrado:\n\n' + await historico.registro(achadas[0], 9000))


async def _recado(args: dict, ctx) -> str:
    texto, qual, nome = (str(args.get(k) or '').strip() for k in ('texto', 'entrega', 'projeto'))
    try:
        dele = achar(nome, ctx.conversa)['id'] if nome else None
    except Qual as e:
        return f'{str(e)[0].upper()}{str(e)[1:]}.'
    abertas = [e for e in banco.entregas(dele) if e['estado'] in (*entregas.VIVAS, 'revisao', 'parada')]
    if qual:
        abertas = _as_mais_parecidas(qual, abertas)
    if len(abertas) > 1 and not qual:
        abertas = [e for e in abertas if e['estado'] == 'fazendo'] or abertas
    if len({e['corrida'] or e['id'] for e in abertas}) != 1:
        lista = [e for e in banco.entregas(dele) if e['estado'] in (*entregas.VIVAS, 'revisao', 'parada')]
        return 'Não mandei: ' + ('não há nenhuma entrega aberta.' if not lista else 'não sei pra qual entrega. As abertas:\n' + '\n'.join(_linha(e) for e in lista[:12]))
    e = abertas[0]
    try:
        if e['estado'] in entregas.VIVAS:
            entregas.recado(e['id'], texto)
            return f'O recado chegou em "{e["titulo"]}": quem está fazendo leva em conta daqui pra frente.'
        entregas.devolver(e['id'], texto)
    except entregas.NaoDeu as erro:
        return f'Não mandei: {erro}.'
    return f'"{e["titulo"]}" estava {"pra rever" if e["estado"] == "revisao" else "parada"}: devolvi com esse pedido, e ela voltou a andar.'


_T = {'type': 'string'}
_PROJETO = {'type': 'string', 'description': 'O nome do projeto. Sem ele, vale o desta conversa.'}
FERRAMENTAS = [
    ('pedir_entrega', 'Manda construir ou consertar algo num projeto de código do usuário, no fundo: uma IA faz numa cópia separada, outra confere, e ele revê '
     'antes de entrar. Use quando ele pedir um trabalho num projeto e não quiser esperar aqui, ou falar em entrega.',
     {'type': 'object', 'properties': {
         'pedido': {'type': 'string', 'description': 'O trabalho inteiro, com tudo que ele disse: quem faz não viu esta conversa.'}, 'projeto': _PROJETO,
         'pronta_quando': {'type': 'string', 'description': 'Como saber que ficou pronto, se ele disse.'},
         'dividir': {'type': 'boolean', 'description': 'true se ele quer o pedido dividido em partes pra escolher.'}}, 'required': ['pedido']}, _pedir),
    ('ver_entregas', 'O que está sendo construído nos projetos do usuário: o que anda, o que espera ele, o que parou e por quê.',
     {'type': 'object', 'properties': {'projeto': _PROJETO}, 'required': []}, _ver),
    ('recado_na_entrega', 'Manda um recado pra quem está fazendo uma entrega que já existe ("avisa que o botão é verde"). Se ela já esperava a revisão, volta com o pedido.',
     {'type': 'object', 'properties': {'texto': {'type': 'string', 'description': 'O recado inteiro, com tudo que ele disse.'},
                                       'entrega': {'type': 'string', 'description': 'O título dela, ou parte.'}, 'projeto': _PROJETO}, 'required': ['texto']}, _recado),
    ('por_que_da_entrega', 'O registro de uma entrega, de agora ou antiga: o pedido, o que quem fez contou, o que mudou. Use quando o usuário perguntar por que ela foi feita assim ou o que ela mudou.',
     {'type': 'object', 'properties': {'entrega': {'type': 'string', 'description': 'O título dela, ou parte, ou o número.'}, 'projeto': _PROJETO}, 'required': ['entrega']}, _por_que),
    ('criar_projeto', 'Cria um projeto de código novo, do zero, com a pasta e o git.',
     {'type': 'object', 'properties': {'nome': _T, 'objetivo': {'type': 'string', 'description': 'Pra que ele existe, nas palavras do usuário.'},
                                       'modelo': {'type': 'string', 'enum': list(modelos_projeto.MODELOS),
                                                  'description': 'Só se for claramente um destes: já nasce com as entregas divididas.'}}, 'required': ['nome']}, _criar_projeto),
]
