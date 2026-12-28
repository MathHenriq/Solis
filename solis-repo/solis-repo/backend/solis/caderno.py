"""O caderno do projeto (docs/IDEIAS.md, "O orquestrador de IAs no código"; 28/12/2026).

O problema, nas palavras dele: a cota do Claude acaba no meio, entra outra IA, e ela "mexe em
tudo que é código desnecessariamente, porque não sabe no que está mexendo".

Um caderno por pasta de projeto, que qualquer IA lê antes de mexer:
- **o que cada uma fez** entra sozinho: o Solis fotografa a pasta antes e depois da resposta e
  anota os arquivos que mudaram, quem estava trabalhando, o pedido e se terminou. Não depende
  da IA lembrar de anotar, e não gasta token;
- **o porquê e o que falta**, a IA anota pela ferramenta (só ela sabe);
- **o plano e a parte de cada uma**, que ele escreve ou aprova. Editar fora da parte pede o
  cartão mesmo no modo que aceita edições; o que passou por um comando aparece depois.

Quem mexeu é uma dedução (mudou enquanto ela trabalhava): se ele editar um arquivo no mesmo
minuto, entra na conta dela.
"""
from __future__ import annotations

import fnmatch
import logging
import os
from datetime import datetime
from pathlib import Path

from . import banco, git

log = logging.getLogger('solis.caderno')

PLANO_MAX = 6000
NOTA_MAX = 600
NO_PEDIDO = 5          # quantas entradas a IA recebe
ARQUIVOS_NO_PEDIDO = 12
FORA_DO_GIT_MAX = 4000
PULA = {'node_modules', '.git', '.venv', 'venv', 'dist', 'build', 'target', '__pycache__', '.next', '.cache'}
ESTADOS = {'feito': '', 'parou': 'parado no meio pelo usuário', 'caiu': 'caiu no meio'}
_visto: dict[int, tuple] = {}  # conversa → o que a sessão do Claude já leu do caderno


def chave(pasta: str) -> str:
    """A raiz do repositório: duas conversas em subpastas do mesmo projeto dividem o caderno."""
    try:
        if git.repositorio(pasta):
            return str(Path(git._git(pasta, 'rev-parse', '--show-toplevel').strip()).resolve())
    except git.GitFalhou:
        pass
    return str(Path(pasta).resolve())


# — A foto da pasta —————————————————————————————————————————————————————————————————
def _marca(p: Path) -> tuple | None:
    try:
        s = p.stat()
        return s.st_mtime_ns, s.st_size
    except OSError:
        return None


def foto(pasta: str) -> dict:
    raiz = Path(chave(pasta))
    base = {'raiz': str(raiz), 'ultima': banco.ultima_do_caderno(str(raiz)), 'git': False}
    if git.repositorio(str(raiz)):
        e = git.estado(str(raiz))
        try:
            cabeca = git._git(str(raiz), 'rev-parse', 'HEAD').strip()
        except git.GitFalhou:
            cabeca = ''  # repositório sem commit
        return {**base, 'git': True, 'cabeca': cabeca,
                'arquivos': {a['caminho']: (_marca(raiz / a['caminho']), a['mais'], a['menos']) for a in e['arquivos']}}
    vistos: dict = {}
    for onde, pastas, nomes in os.walk(raiz):
        pastas[:] = [p for p in pastas if p not in PULA]
        for n in nomes:
            p = Path(onde) / n
            vistos[p.relative_to(raiz).as_posix()] = (_marca(p), 0, 0)
            if len(vistos) >= FORA_DO_GIT_MAX:
                return {**base, 'arquivos': vistos, 'cheio': True}
    return {**base, 'arquivos': vistos}


def mudou(antes: dict, depois: dict) -> list[dict]:
    """[{caminho, mais, menos}]: o que mudou entre as duas fotos, inclusive o que já virou commit."""
    if antes.get('cheio') or depois.get('cheio'):
        return []  # pasta grande fora do git: uma foto pela metade inventaria mudança
    nomes = {n for n, v in depois['arquivos'].items() if antes['arquivos'].get(n) != v}
    # Sumiu da lista: fora do git, apagado; no git, voltou a ser como no último commit, ou entrou num.
    nomes |= {n for n in antes['arquivos'] if n not in depois['arquivos']}
    contas = {n: v[1:] for n, v in depois['arquivos'].items()}
    if depois['git'] and antes.get('cabeca') and antes['cabeca'] != depois['cabeca']:
        try:
            for linha in git._git(depois['raiz'], 'diff', '--numstat', '--no-renames', antes['cabeca'], depois['cabeca']).splitlines():
                mais, menos, n = linha.split('\t', 2)
                nomes.add(n)
                contas.setdefault(n, (int(mais) if mais.isdigit() else 0, int(menos) if menos.isdigit() else 0))
        except git.GitFalhou:
            pass  # o commit de antes sumiu (um reset): fica o que as fotos mostram
    return [{'caminho': n, 'mais': contas.get(n, (0, 0))[0], 'menos': contas.get(n, (0, 0))[1]} for n in sorted(nomes)]


# — A parte de cada uma ————————————————————————————————————————————————————————————
def _casa(parte: str, caminho: str) -> bool:
    parte = parte.strip().replace('\\', '/').removeprefix('./').rstrip('/')
    if os.name == 'nt':
        parte, caminho = parte.lower(), caminho.lower()
    return bool(parte) and (caminho == parte or caminho.startswith(parte + '/') or fnmatch.fnmatch(caminho, parte))


def _eu(cerebro: str, conversa: int | None) -> set[str]:
    """Os nomes por que esta IA pode ser dona: o cérebro e, se é um agente, o nome dele."""
    vez = banco.vez_da_conversa(conversa) if conversa is not None else None
    a = banco.agente(vez['agente']) if vez else None
    return {cerebro} | ({a['nome'].lower()} if a else set())


def dono_de(partes: list[dict], caminho: str, eu: set[str]) -> str | None:
    """De quem é o arquivo, se não é desta IA. Sem dono, é de qualquer uma."""
    donos = [p['quem'] for p in partes if any(_casa(c, caminho) for c in p['caminhos'])]
    return donos[0] if donos and not any(d.lower() in eu for d in donos) else None


def rotulo(quem: str) -> str:
    from . import cerebros
    return cerebros.NOMES.get(quem, quem)


def fora_da_parte(pasta: str | None, caminho: str | None, cerebro: str | None, conversa: int | None) -> dict | None:
    """Pro cartão de aprovação: {'dono', 'caminho'} se o arquivo é da parte de outra IA."""
    if not (pasta and caminho and cerebro):
        return None
    try:
        raiz = Path(chave(pasta))
        partes = banco.caderno_do_projeto(str(raiz))['partes']
        if not partes:
            return None
        p = Path(caminho)
        rel = (p if p.is_absolute() else Path(pasta) / p).resolve()
        if not rel.is_relative_to(raiz):
            return None
        rel = rel.relative_to(raiz).as_posix()
        dono = dono_de(partes, rel, _eu(cerebro, conversa))
        return {'dono': rotulo(dono), 'caminho': rel} if dono else None
    except Exception:  # noqa: BLE001 — sem saber a parte, segue a aprovação de sempre
        log.exception('não consegui ver de quem é %s', caminho)
        return None


def limpar_partes(partes: list) -> list[dict]:
    from . import cerebros
    saida = []
    for p in partes if isinstance(partes, list) else []:
        if not isinstance(p, dict):
            continue
        quem = str(p.get('quem') or '').strip()
        # "Claude", "a Groq", "Nexus": guarda o nome interno do cérebro, ou o do agente.
        quem = next((c for c, r in cerebros.NOMES.items() if quem.lower() in (c, r.lower())), quem)
        caminhos = p.get('caminhos')
        caminhos = [str(c).strip() for c in (caminhos if isinstance(caminhos, list) else str(caminhos or '').split(',')) if str(c).strip()]
        if quem and caminhos:
            saida.append({'quem': quem[:60], 'caminhos': caminhos[:20], 'papel': str(p.get('papel') or '').strip()[:200]})
    return saida[:10]


# — O fim de uma resposta ——————————————————————————————————————————————————————————
def fechar(antes: dict, conversa: int, cerebro: str, estado: str, pedido: str, resposta: str) -> dict | None:
    """Anota o que esta resposta fez na pasta. None se não mexeu em nada e não anotou nada."""
    agora = foto(antes['raiz'])
    # O que outra conversa já anotou enquanto esta corria (o agente que ela chamou) é da outra.
    de_outros = {a['caminho'] for e in banco.caderno(antes['raiz'], 50) if e['id'] > antes['ultima'] and e['conversa'] != conversa
                 for a in e['arquivos']}
    arquivos = [a for a in mudou(antes, agora) if a['caminho'] not in de_outros]
    aberta = banco.nota_aberta_do_caderno(antes['raiz'], conversa)
    if not arquivos and not aberta:
        return None
    partes, eu = banco.caderno_do_projeto(antes['raiz'])['partes'], _eu(cerebro, conversa)
    fora = [{'caminho': a['caminho'], 'dono': rotulo(d)} for a in arquivos if (d := dono_de(partes, a['caminho'], eu))]
    # Uma conversa com algo privado: ficam os arquivos, não o que foi dito.
    privada = banco.tem_privada(conversa)
    vez = banco.vez_da_conversa(conversa)
    agente = (banco.agente(vez['agente']) or {}).get('nome') if vez else None
    dados = {'cerebro': cerebro, 'agente': agente, 'estado': estado, 'arquivos': arquivos, 'fora': fora,
             'pedido': '' if privada else ' '.join(pedido.split())[:NOTA_MAX],
             'resumo': '' if privada else resposta.strip()[-NOTA_MAX:]}
    id_ = banco.fechar_no_caderno(antes['raiz'], conversa, aberta, dados)
    return {'id': id_, 'arquivos': len(arquivos), 'fora': fora}


# — O que a IA lê antes de mexer ————————————————————————————————————————————————————
def _entrada(e: dict) -> str:
    quem = (f'{e["agente"]} ({rotulo(e["cerebro"])})' if e['agente'] else rotulo(e['cerebro']))
    dia = datetime.fromisoformat(e['quando']).astimezone().strftime('%d/%m %H:%M')
    como = f', {ESTADOS[e["estado"]]}' if ESTADOS.get(e['estado']) else ''
    partes = [f'- {dia}, {quem}{como}.']
    if e['pedido']:
        partes.append(f'Pedido: "{e["pedido"][:240]}".')
    if e['arquivos']:
        lista = ', '.join(f'{a["caminho"]} (+{a["mais"]} −{a["menos"]})' for a in e['arquivos'][:ARQUIVOS_NO_PEDIDO])
        sobra = len(e['arquivos']) - ARQUIVOS_NO_PEDIDO
        partes.append(f'Mudou: {lista}' + (f' e mais {sobra}' if sobra > 0 else '') + '.')
    for rot, k in (('Fez', 'feito'), ('Por quê', 'por_que'), ('Falta', 'falta')):
        if e[k]:
            partes.append(f'{rot}: {e[k]}')
    if not e['feito'] and e['resumo']:
        partes.append(f'Terminou dizendo: {" ".join(e["resumo"][-300:].split())}')
    return ' '.join(partes)


def nota(conversa: int, cerebro: str) -> str:
    """O caderno, pro pedido desta IA. Vazio sem pasta ou sem nada anotado. O Claude guarda a
    conversa na sessão dele: só recebe de novo quando algo mudou que ele não viu."""
    pasta = banco.projeto_da_conversa(conversa)['pasta']
    if not pasta:
        return ''
    try:
        raiz = chave(pasta)
        proj, feitas = banco.caderno_do_projeto(raiz), banco.caderno(raiz, NO_PEDIDO)
    except Exception:  # noqa: BLE001 — sem o caderno, o trabalho segue
        log.exception('o caderno não abriu')
        return ''
    if cerebro == 'claude':
        dos_outros = [e['id'] for e in feitas if not (e['conversa'] == conversa and e['cerebro'] == 'claude')]
        agora = (max(dos_outros, default=0), proj['atualizado'])
        if banco.sessao_claude(conversa) and _visto.get(conversa) == agora:
            return ''
        _visto[conversa] = agora
    como_anotar = ('Quando mudar o código, anote no fim com mcp__solis__anotar_no_caderno: o que fez, por que assim e o que falta. '
                   'Os arquivos o Solis já anota.')
    if not (proj['plano'] or proj['partes'] or feitas):
        return f'\n\n[O caderno deste projeto está vazio. {como_anotar}]'
    t = ['\n\n[O caderno do projeto: o que cada IA fez nesta pasta. Leia antes de mexer.']
    if proj['plano']:
        t.append(f'O plano:\n{proj["plano"]}')
    if proj['partes']:
        eu = _eu(cerebro, conversa)
        t.append('A parte de cada uma:\n' + '\n'.join(
            f'- {rotulo(p["quem"])}{" (você)" if p["quem"].lower() in eu else ""}: {", ".join(p["caminhos"])}'
            + (f' — {p["papel"]}' if p['papel'] else '') for p in proj['partes'])
            + '\nNão mude arquivo da parte de outra: diga ao usuário o que precisa mudar lá.')
    if feitas:
        t.append('O que já foi feito, do mais novo pro mais velho:\n' + '\n'.join(_entrada(e) for e in feitas))
        ultima = feitas[0]
        if ultima['cerebro'] != cerebro or ultima['estado'] != 'feito':
            t.append(f'Você está pegando o trabalho de {rotulo(ultima["cerebro"])}'
                     + (', que não terminou' if ultima['estado'] != 'feito' else '')
                     + '. Continue de onde parou: leia os arquivos acima antes de mudar, não desfaça nem reescreva o que já '
                       'funciona, e mude só o que o pedido precisa.')
    t.append(como_anotar + ']')
    return '\n\n'.join(t)


def esquecer(conversa: int, cerebro: str) -> None:
    """O Claude caiu antes de ler: na próxima, o caderno vai de novo."""
    if cerebro == 'claude':
        _visto.pop(conversa, None)


def tem_trabalho(conversa: int) -> bool:
    """A pasta desta conversa tem trabalho que parou no meio: quem continuar já vai com as ferramentas."""
    pasta = banco.projeto_da_conversa(conversa)['pasta']
    try:
        ultima = banco.caderno(chave(pasta), 1) if pasta else []
    except Exception:  # noqa: BLE001
        return False
    return bool(ultima) and (ultima[0]['estado'] != 'feito' or bool(ultima[0]['falta']))


def tem_pasta(conversa: int | None) -> bool:
    return conversa is not None and bool(banco.projeto_da_conversa(conversa)['pasta'])


# — As ferramentas (corpo.py) ————————————————————————————————————————————————————
ANOTAR = ('Anota no caderno do projeto, que as outras IAs leem antes de mexer. Use depois de mudar código (feito, por_que, falta), ou pra '
          'escrever o plano (plano, que troca o que havia). Uma ou duas frases em cada campo.')
ANOTAR_P = {'type': 'object', 'required': [], 'properties': {
    'feito': {'type': 'string'}, 'por_que': {'type': 'string', 'description': 'A decisão que não dá pra ver no código.'},
    'falta': {'type': 'string'}, 'plano': {'type': 'string', 'description': 'As etapas do projeto, em ordem.'}}}
DIVIDIR = ('Divide o projeto entre IAs: a parte (pastas ou arquivos) de cada uma. Fora da parte dela, editar passa a pedir a aprovação do '
           'usuário. O usuário aprova a divisão antes.')
DIVIDIR_P = {'type': 'object', 'required': ['partes'], 'properties': {'partes': {'type': 'array', 'items': {
    'type': 'object', 'required': ['quem', 'caminhos'], 'properties': {
        'quem': {'type': 'string', 'description': 'Um cérebro (claude, codex, groq, gemini...) ou um agente pelo nome.'},
        'caminhos': {'type': 'array', 'items': {'type': 'string'}, 'description': 'Ex.: backend, src/telas, *.css'},
        'papel': {'type': 'string', 'description': 'O que ela faz nessa parte.'}}}}}}


def _raiz_de(ctx) -> str | None:
    pasta = banco.projeto_da_conversa(ctx.conversa)['pasta'] if ctx.conversa is not None else None
    return chave(pasta) if pasta else None


async def anotar(args: dict, ctx) -> str:
    raiz = _raiz_de(ctx)
    if not raiz:
        return 'Esta conversa não tem uma pasta de projeto: não há caderno.'
    campos = {k: str(args.get(k) or '').strip()[:NOTA_MAX] for k in ('feito', 'por_que', 'falta')}
    plano = str(args.get('plano') or '').strip()
    if not plano and not any(campos.values()):
        return 'Faltou o que anotar.'
    if banco.tem_privada(ctx.conversa):
        return 'Esta conversa tem algo privado, e o caderno é lido por todas as IAs: não anotei.'
    if plano:
        banco.guardar_caderno_do_projeto(raiz, plano=plano[:PLANO_MAX])
    if any(campos.values()):
        banco.anotar_no_caderno(raiz, ctx.conversa, campos)
    return 'Anotado no caderno do projeto.'


async def dividir(args: dict, ctx) -> str:
    raiz = _raiz_de(ctx)
    if not raiz:
        return 'Esta conversa não tem uma pasta de projeto: não há o que dividir.'
    partes = limpar_partes(args.get('partes'))
    if not partes:
        return 'Faltou dizer a parte de cada uma: quem e quais pastas.'
    banco.guardar_caderno_do_projeto(raiz, partes=partes)
    return 'Dividido:\n' + partes_em_texto(partes)


def partes_em_texto(partes: list) -> str:
    return '\n'.join(f'{rotulo(p["quem"])}: {", ".join(p["caminhos"])}' + (f' — {p["papel"]}' if p['papel'] else '')
                     for p in limpar_partes(partes))
