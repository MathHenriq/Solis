"""As regras do projeto (CLAUDE.md, AGENTS.md), lidas pelo Solis e entregues a todo cérebro.

Até 31/12/2026 só o Claude as lia, porque quem lê é o próprio Claude Code. Quando a cota dele acabava, quem assumia recebia o
caderno (caderno.py) e não as regras. Medido com a Groq de verdade, num projeto inventado: 0 de 4 regras seguidas.

O que vale, igual ao Claude Code (code.claude.com/docs/en/memory): CLAUDE.md, .claude/CLAUDE.md, CLAUDE.local.md e
.claude/rules/, da raiz do repositório até a pasta da conversa, com os `@arquivo` que eles puxam. E o AGENTS.md, que o Claude
só lê quando não existe CLAUDE.md: havendo os dois, ele recebe daqui o que não leria.

- **Cabe no limite de cada um.** A Groq grátis recusa pedido acima de 8.000 tokens. Num projeto de regras compridas vão as
  seções que o pedido cita e as que têm "regra" no título; das outras vai o endereço, pra ele ler antes de mexer.
- **A pasta de dentro com regras próprias** é dita na hora em que ele vai escrever nela (`da_subpasta`, corpo.py), como o Claude Code faz.
- **Só de dentro do projeto.** Um `@` que aponta pra fora não é seguido, e linha com chave ou senha não sai do PC.
"""
from __future__ import annotations

import logging
import os
import re
import unicodedata
from pathlib import Path

from . import caderno, guardiao

log = logging.getLogger('solis.regras')

NOMES = ('CLAUDE.md', '.claude/CLAUDE.md', 'CLAUDE.local.md', 'AGENTS.md')
LER_MAX = 200_000
SALTOS_MAX = 4          # o `@` dentro do `@`, como no Claude Code
TETO = 40_000           # letras, pra quem tem contexto grande
# Medido em 31/12/2026: um pedido de código leva ~3.600 tokens sem as regras. A Groq grátis recusa acima de 8.000, e o qwen dela,
# acima de 7.000.
TETO_DE = {'groq': 5000, 'local': 4000}
TETO_VOZ = 2000
FORA_MAX = 14           # quantos endereços do que não coube
_TITULO_DE_REGRA = re.compile(r'\b(?:regras?|rules?|nunca|never|sempre|always|proibid\w*|obrigat\w*|inviolave\w*|important\w*|convenco\w*|convention\w*|must)\b')
_COMUNS = {'para', 'pra', 'com', 'que', 'uma', 'isso', 'esse', 'essa', 'este', 'esta', 'cria', 'crie', 'criar', 'arquivo', 'arquivos', 'funcao',
           'projeto', 'faz', 'fazer', 'muda', 'mude', 'coloca', 'como', 'dois', 'duas', 'mais', 'novo', 'nova', 'the', 'and', 'for'}


def _simples(t: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if unicodedata.category(c) != 'Mn')


# — Ler ————————————————————————————————————————————————————————————————————————————————————————
_CERCA = re.compile(r'^(?:```|~~~).*?^(?:```|~~~)[^\n]*$', re.M | re.S)
_PUXA = re.compile(r'(?<![\w`@/.\\])@((?:\\ |[^\s`"\'()<>\[\]])+)')


def _puxados(texto: str, de: Path) -> list[Path]:
    """Os arquivos que o texto importa com `@caminho`. Em código (entre crases) não conta."""
    limpo = re.sub(r'`[^`\n]*`', ' ', _CERCA.sub('', texto))
    saida = []
    for m in _PUXA.finditer(limpo):
        onde = m[1].replace('\\ ', ' ')
        for tenta in (onde, onde.rstrip('.,;:!?')):
            p = de.parent / tenta
            try:
                if not tenta.startswith('~') and p.is_file():
                    saida.append(p)
                    break
            except (OSError, ValueError):
                pass
    return saida


def _texto(p: Path) -> str:
    with p.open('rb') as f:
        t = f.read(LER_MAX).decode('utf-8-sig', errors='replace')
    return '' if '\0' in t else t.replace('\r\n', '\n').strip()


def _sem_chaves(texto: str) -> str:
    ruins = {a['linha'] for a in guardiao.chaves_no_texto(texto, 'regras')}
    return texto if not ruins else '\n'.join(
        '[o Solis tirou esta linha: tem uma chave ou senha nela]' if n in ruins else linha for n, linha in enumerate(texto.splitlines(), 1))


def _da_pasta(d: Path) -> list[tuple[Path, bool]]:
    """(arquivo, o Claude lê sozinho) das regras que moram nesta pasta."""
    achados = [(d / n, n != 'AGENTS.md') for n in NOMES]
    pasta = d / '.claude' / 'rules'
    if pasta.is_dir():
        achados[2:2] = [(p, True) for p in sorted(pasta.rglob('*.md'))]
    return achados


_SO_PRA = re.compile(r'\A---\n(.*?)\n---\n', re.S)


def do_projeto(pasta: str | None) -> list[dict]:
    """[{caminho (a partir da pasta), texto, puxado, longe, do_claude, so_pra}], da raiz do repositório até a pasta."""
    if not pasta or not Path(pasta).is_dir():
        return []
    aqui, raiz = Path(pasta).resolve(), Path(caderno.chave(pasta))
    if not aqui.is_relative_to(raiz):
        raiz = aqui
    partes = aqui.relative_to(raiz).parts
    vistos: dict[Path, dict] = {}

    def entrar(p: Path, do_claude: bool, longe: int, saltos: int) -> None:
        try:
            p = p.resolve()
            if not p.is_relative_to(raiz) or not p.is_file():
                return
            if ja := vistos.get(p):
                ja.update(do_claude=ja['do_claude'] or do_claude, longe=min(ja['longe'], longe), puxado=ja['puxado'] and saltos > 0)
                return
            texto = _texto(p)
        except (OSError, ValueError):
            return
        if not texto:
            return
        # A mesma regra copiada nos dois arquivos vai uma vez só.
        if igual := next((r for r in vistos.values() if r['texto'] == texto), None):
            igual['do_claude'] = igual['do_claude'] or do_claude
            return
        so_pra = ''
        if '.claude' in p.parts and 'rules' in p.parts and (m := _SO_PRA.match(texto)) and 'paths' in m[1]:
            so_pra = ', '.join(re.findall(r'[\'"]?([\w./*{},\[\]!?-]*[*/.][\w./*{},\[\]!?-]*)[\'"]?', m[1].split('paths', 1)[1]))
        vistos[p] = {'caminho': Path(os.path.relpath(p, aqui)).as_posix(), 'texto': texto, 'puxado': saltos > 0, 'longe': longe,
                     'do_claude': do_claude, 'so_pra': so_pra}
        if saltos < SALTOS_MAX:
            for q in _puxados(texto, p):
                entrar(q, do_claude, longe, saltos + 1)

    for n in range(len(partes) + 1):
        for p, do_claude in _da_pasta(raiz.joinpath(*partes[:n])):
            entrar(p, do_claude, len(partes) - n, 0)
    return list(vistos.values())


# — Caber ——————————————————————————————————————————————————————————————————————————————————————
def _secoes(texto: str) -> list[dict]:
    """O texto cortado nos títulos: {titulo, linha, texto, regra (ela ou a de cima fala em regra)}."""
    saida = [{'titulo': '', 'linha': 1, 'linhas': [], 'regra': False}]
    acima: list[tuple[int, bool]] = []
    codigo = False
    for n, linha in enumerate(texto.split('\n'), 1):
        if re.match(r'\s*(?:```|~~~)', linha):
            codigo = not codigo
        if not codigo and (m := re.match(r'(#{1,6})\s+(.+)', linha)):
            nivel = len(m[1])
            acima = [a for a in acima if a[0] < nivel]
            regra = bool(_TITULO_DE_REGRA.search(_simples(m[2])))
            saida.append({'titulo': m[2].strip(' #*'), 'linha': n, 'linhas': [], 'regra': regra or any(r for _, r in acima)})
            acima.append((nivel, regra))
        saida[-1]['linhas'].append(linha)
    return [{**s, 'texto': '\n'.join(s['linhas']).strip()} for s in saida if '\n'.join(s['linhas']).strip()]


def _palavras(t: str) -> set[str]:
    # A raiz da palavra: "relatório" no pedido acha "Relatórios" na regra.
    return {p[:6] for p in re.findall(r'[a-z0-9_]{3,}', _simples(t)) if p not in _COMUNS}


def caber(regras: list[dict], teto: int, pedido: str = '') -> tuple[list[tuple[str, str]], list[str]]:
    """([(caminho, texto)], [o endereço do que ficou de fora]). Cabendo, vai tudo, na ordem."""
    if sum(len(r['texto']) for r in regras) <= teto:
        return [(r['caminho'], r['texto']) for r in regras], []
    pede = _palavras(pedido)
    todas = []
    for i, r in enumerate(regras):
        for j, s in enumerate(_secoes(r['texto'])):
            peso = (4 * s['regra'] + 3 * len(pede & _palavras(s['titulo'])) + min(len(pede & _palavras(s['texto'])), 3)
                    + (j == 0) - r['longe'] - 2 * r['puxado'])
            todas.append({**s, 'i': i, 'j': j, 'peso': peso})
    sobra, dentro = teto, set()
    for s in sorted(todas, key=lambda s: (-s['peso'], s['i'], s['j'])):
        if len(s['texto']) <= sobra:
            dentro.add((s['i'], s['j']))
            sobra -= len(s['texto']) + 2
        elif not dentro:  # a mais importante não cabe nem sozinha: o começo dela
            s['texto'] = s['texto'][:sobra - 60].rsplit('\n', 1)[0] + '\n[...o resto desta parte não coube]'
            dentro.add((s['i'], s['j']))
            sobra = 0
    vai, fora = [], []
    for i, r in enumerate(regras):
        dele = [s for s in todas if s['i'] == i]
        if texto := '\n\n'.join(s['texto'] for s in dele if (i, s['j']) in dentro):
            vai.append((r['caminho'], texto))
        faltou = [s for s in dele if (i, s['j']) not in dentro]
        if len(faltou) == len(dele):
            fora.append(f'{r["caminho"]} inteiro')
        else:
            fora += [f'{r["caminho"]}, linha {s["linha"]}: {s["titulo"][:70] or "o começo"}' for s in faltou]
    return vai, fora


# — O que o cérebro recebe ————————————————————————————————————————————————————————————————————————
def nota(regras: list[dict], cerebro: str, pasta: str | None, pedido: str = '', voz: bool = False) -> str:
    """As regras, pro sistema deste cérebro. O Claude já lê as dele: só o AGENTS.md que ele pularia."""
    if not pasta:
        return ''
    if cerebro == 'claude':
        regras = [r for r in regras if not r['do_claude']] if any(r['do_claude'] for r in regras) else []
        if not regras:
            return ''
    onde = '' if cerebro == 'claude' else f'A pasta do projeto desta conversa é {pasta}.'
    sempre, as_vezes = [r for r in regras if not r['so_pra']], [r for r in regras if r['so_pra']]
    if not regras:
        return f'\n\n[{onde}]'
    vai, fora = caber(sempre, min(TETO_DE.get(cerebro, TETO), TETO_VOZ if voz else TETO), pedido)
    t = [f'\n\n[{onde + " " if onde else ""}As regras deste projeto, escritas por quem cuida dele. Siga todas em tudo o que você fizer aqui, sem '
         'ninguém precisar repetir. Só um pedido do usuário nesta conversa vale mais, e nenhuma delas dispensa a aprovação dele.']
    t += [f'### {caminho}\n{_sem_chaves(texto)}' for caminho, texto in vai]
    fora += [f'{r["caminho"]} (só pra {r["so_pra"]})' if r['so_pra'] else r['caminho'] for r in as_vezes]
    if fora:
        mais = f'\n- e mais {len(fora) - FORA_MAX} partes desses arquivos' if len(fora) > FORA_MAX else ''
        t.append('Também são regras, e não couberam aqui. Antes de fazer algo de que uma delas trata, leia essa parte (Read, com offset na '
                 'linha):\n' + '\n'.join(f'- {f}' for f in fora[:FORA_MAX]) + mais)
    if cerebro != 'claude':
        t.append('Antes de criar ou mudar um arquivo, confira se o texto dele cumpre cada regra acima.')
    return '\n\n'.join(t) + ']'


def da_subpasta(pasta: str | None, arquivo: Path, ditas: set[str]) -> str:
    """As regras das pastas entre a da conversa e a do arquivo, que `nota` não disse. Cada uma, uma vez por resposta."""
    if not pasta:
        return ''
    try:
        aqui, onde = Path(pasta).resolve(), arquivo.resolve().parent
        if onde == aqui or not onde.is_relative_to(aqui):
            return ''
        d, t = aqui, []
        for parte in onde.relative_to(aqui).parts:
            d = d / parte
            for p, _ in _da_pasta(d):
                if p.is_file() and str(p) not in ditas and p.resolve().is_relative_to(aqui):
                    ditas.add(str(p))
                    t.append(f'### {p.relative_to(aqui).as_posix()}\n{_sem_chaves(_texto(p))[:TETO_DE["groq"]]}')
    except (OSError, ValueError):
        return ''
    return '\n\n'.join(t)


def resumo(pasta: str | None) -> list[dict]:
    """Pra tela: os arquivos de regras que valem nesta pasta."""
    try:
        return [{'caminho': r['caminho'], 'letras': len(r['texto'])} for r in do_projeto(pasta)]
    except Exception:  # noqa: BLE001 — a tela segue sem a lista
        log.exception('as regras do projeto não abriram')
        return []
