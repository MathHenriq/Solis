"""O que está sendo feito agora no Solis (docs/IDEIAS.md: o Solis "comanda o Claude Code e o Codex e explica o
que eles estão fazendo"; 28/12/2026): as respostas em andamento nas outras conversas, com os passos de cada uma,
e o que roda no fundo. Os fatos saem daqui; quem explica é o cérebro que perguntou."""
from __future__ import annotations

import re
import time

from . import banco

PASSOS = 12
_agora: dict[int, dict] = {}  # conversa → {etapas, parar, desde, pedido, privada, agente}

_VERBOS = {'Bash': 'rodou', 'PowerShell': 'rodou', 'Edit': 'editou', 'Write': 'escreveu', 'Read': 'leu', 'Grep': 'procurou', 'Glob': 'procurou arquivos',
           'WebSearch': 'pesquisou', 'WebFetch': 'abriu a página', 'Task': 'chamou um ajudante', 'Agent': 'chamou um ajudante'}


def comecou(conversa: int, **dados) -> None:
    _agora[conversa] = {'desde': time.time(), **dados}


def acabou(conversa: int, etapas) -> None:
    if (t := _agora.get(conversa)) and t['etapas'] is etapas:
        _agora.pop(conversa)


def _ha(segundos: float) -> str:
    s = int(segundos)
    return f'{s} s' if s < 90 else f'{s // 60} min'


def _passos(lista: list[dict]) -> list[str]:
    from .aprovacoes import resumo
    linhas = []
    respondidas = {e.get('id') for e in lista if e['etapa'] == 'aprovacao_resposta'}
    for e in lista:
        if e.get('etapa') == 'cerebro':
            linhas.append(f'passou pro {e.get("cerebro")}')
        elif e.get('etapa') == 'queda':
            linhas.append(f'o {e.get("cerebro")} parou: {e.get("motivo")}')
        elif e.get('etapa') == 'ferramenta':
            nome = str(e.get('ferramenta') or '')
            linhas.append(f'{_VERBOS.get(nome, "usou " + re.sub(r"^mcp__[a-z0-9_-]+?__", "", nome).replace("_", " "))} {str(e.get("alvo") or "")[:160]}'.strip()
                          + ('' if e.get('ok', True) else ' (deu erro)'))
        elif e.get('etapa') == 'aprovacao' and e.get('id') not in respondidas:
            linhas.append(f'está esperando a aprovação do usuário: {e.get("resumo") or resumo(str(e.get("ferramenta") or ""), {})}')
    return linhas


def ver(menos: int | None = None) -> str:
    """O texto pro cérebro. `menos`: a conversa que perguntou."""
    from . import agentes
    partes = []
    for conversa, t in sorted(_agora.items()):
        if conversa == menos:
            continue
        if t.get('privada'):
            partes.append(f'Conversa {conversa}: uma resposta privada, há {_ha(time.time() - t["desde"])}.')
            continue
        lista = list(t['etapas'].lista)
        quem = f'{t["agente"]}, pelo ' if t.get('agente') else ''
        cerebro = next((e.get('cerebro') for e in reversed(lista) if e.get('etapa') == 'cerebro'), None) or 'cérebro ainda não escolhido'
        passos = _passos(lista)
        partes.append(f'Conversa {conversa} ({quem}{cerebro}), há {_ha(time.time() - t["desde"])}. O pedido: "{t["pedido"][:300]}"\n'
                      + (f'(os últimos {PASSOS} de {len(passos)} passos)\n' if len(passos) > PASSOS else '')
                      + ('\n'.join(f'- {p}' for p in passos[-PASSOS:]) or '- ainda não fez nada além de pensar'))
    try:
        from . import agente
        vivas = list(agente._vivas.items())
    except ImportError:
        vivas = []
    for conversa, viva in vivas:
        if banco.tem_privada(conversa):
            continue
        for c in list(viva.fundo.values()):
            partes.append(f'Conversa {conversa}, no fundo pelo Claude, há {_ha(time.time() - c["inicio"])}: {c.get("comando") or c.get("descricao")}')
    esperando = [f['descricao'] for f in agentes._fundo.values()]
    if not partes and not esperando:
        return 'Nada rodando agora nas outras conversas nem no fundo.'
    return '\n\n'.join(partes) or 'No fundo: ' + '; '.join(esperando)


def parar(conversa) -> str:
    n = re.sub(r'\D', '', str(conversa or ''))
    t = _agora.get(int(n)) if n else None
    if t is None:
        return 'Não há nada rodando nessa conversa. Rodando agora: ' + (', '.join(str(c) for c in _agora) or 'nada') + '.'
    laco = t.get('laco')
    laco.call_soon_threadsafe(t['parar'].set) if laco else t['parar'].set()
    return f'Mandei parar a conversa {n}. O que já foi feito fica; dá pra voltar atrás em Agentes → O que mudou.'


async def ferramenta(args: dict, ctx) -> str:
    if args.get('parar'):
        return parar(args['parar'])
    return ver(ctx.conversa)


QUANDO = re.compile(r'(?i)\b(?:o que|como|quem|qual|j[áa]|ainda|p[áa]ra|parar|cancela|status)\b.{0,60}\b(?:claude|codex|gpt|nexus|atlas|sentinel|gerente|agentes?|ajudantes?|eles?|todos|trabalh\w+|rodando|fazendo)\b')
_PEDE = re.compile(r'(?i)\b(?:claude|codex|gpt|nexus|agentes?|voc[êe]s|eles|algu[ée]m)\b.{0,30}\b(?:t[áa]|est[áa]|est[ãa]o|t[ãa]o|anda\w*)\b.{0,20}\b(?:fazendo|trabalhando|rodando|terminando|parad\w+)\b'
                   r'|\b(?:p[áa]ra|parar|cancela|interrompe)\b (?:o|a|os) (?:claude|codex|gpt|nexus|agentes?)\b|\bo que (?:t[áa]|est[áa]) rodando\b|\bo que (?:[ée] que )?(?:voc[êe]|o solis|tu) (?:t[áa]|est[áa]) fazendo\b')


def pede(mensagem: str) -> bool:
    return bool(_PEDE.search(mensagem))


FERRAMENTA = ('ver_trabalhos', 'O que o Claude, o Codex e os agentes estão fazendo agora nas outras conversas e no fundo: o pedido, os passos e há quanto '
              'tempo. Explique ao usuário em palavras simples, dizendo o que cada passo quer dizer e se algo espera por ele.',
              {'type': 'object', 'properties': {'parar': {'type': 'string', 'description': 'Só se ele mandar parar: o número da conversa.'}}, 'required': []}, ferramenta)
