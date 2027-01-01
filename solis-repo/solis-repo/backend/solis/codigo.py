"""A pasta de código de um projeto (01/01/2027): de onde ela vem e como vai e volta.

Um projeto nasce do zero aqui, de uma pasta que já existe ou do GitHub. A pasta dos que nascem no Solis é
`trabalho/codigo/<nome>`: ela vai junto na mudança pra nuvem e na cópia de todo dia, com o histórico do git.

O GitHub é o ponto de encontro quando o projeto mora em dois lugares: o Solis da nuvem clona, faz e manda; no PC, "Trazer"
busca. Sem o GitHub, um projeto do PC não é alcançado da nuvem.
"""
from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import shutil
import unicodedata
from collections import Counter
from pathlib import Path

from . import banco, git, github

log = logging.getLogger('solis.codigo')

# O que não entra no git de ninguém. O .env é onde moram as chaves.
IGNORA = ('# O que não vai pro git\n.env\n.env.*\n!.env.example\n!.env.exemplo\nnode_modules/\n.venv/\nvenv/\n__pycache__/\n*.pyc\ndist/\nbuild/\n'
          'target/\n.next/\n.cache/\n.DS_Store\nThumbs.db\n')
ARQUIVO_GRANDE = 50 * 1024 * 1024
ARQUIVOS_MAX = 20_000


class NaoDeu(Exception):
    """O motivo, dito pra ele."""


def pasta() -> Path:
    return banco.pasta() / 'trabalho' / 'codigo'


def _nome_livre(nome: str) -> Path:
    sem = ''.join(c for c in unicodedata.normalize('NFD', nome.lower()) if unicodedata.category(c) != 'Mn')
    base = re.sub(r'[^a-z0-9]+', '-', sem).strip('-')[:50].strip('-') or 'projeto'
    for n in range(1, 1000):
        p = pasta() / (base if n == 1 else f'{base}-{n}')
        if not p.exists():
            return p
    raise NaoDeu('já há projetos demais com esse nome')


def _commit(raiz: Path, mensagem: str) -> None:
    from . import entregas
    git._git(str(raiz), 'add', '-A')
    git._git(str(raiz), *entregas._quem(raiz), 'commit', '-q', '-m', mensagem)


# — De onde vem —————————————————————————————————————————————————————————————————————————————————————
def do_zero(nome: str, objetivo: str = '') -> dict:
    """Uma pasta nova, com o git ligado e a primeira versão guardada. Devolve o projeto."""
    nome = ' '.join(nome.split())[:120]
    if not nome:
        raise NaoDeu('o projeto precisa de um nome')
    p = _nome_livre(nome)
    p.mkdir(parents=True)
    try:
        (p / 'README.md').write_text(f'# {nome}\n' + (f'\n{objetivo.strip()}\n' if objetivo.strip() else ''), encoding='utf-8')
        (p / '.gitignore').write_text(IGNORA, encoding='utf-8')
        git._git(str(p), 'init', '-q', '-b', 'main')
        _commit(p, 'Começo do projeto')
    except (git.GitFalhou, OSError) as e:
        shutil.rmtree(p, ignore_errors=True)
        raise NaoDeu(f'não consegui criar a pasta: {e}') from e
    projeto = banco.criar_projeto(nome, '', str(p))
    if objetivo.strip():
        banco.guardar_combinado(projeto['id'], objetivo.strip()[:4000], '', '')
    return projeto


def ligar_git(projeto: dict) -> None:
    """Uma pasta que não usa o git passa a usar: o que há hoje vira a primeira versão."""
    if not projeto['pasta'] or not (p := Path(projeto['pasta'])).is_dir():
        raise NaoDeu('a pasta do projeto não está nesta máquina')
    if git.repositorio(str(p)):
        with contextlib.suppress(git.GitFalhou):
            git._git(str(p), 'rev-parse', 'HEAD')
            raise NaoDeu('a pasta já usa o git')
    if p == Path.home() or p == Path(p.anchor):
        raise NaoDeu('essa pasta é grande demais pra ser um projeto: escolha a pasta só dele')
    novo_ignora = not (p / '.gitignore').exists()
    nasceu = not (p / '.git').exists()
    if novo_ignora:
        (p / '.gitignore').write_text(IGNORA, encoding='utf-8')
    try:
        if nasceu:
            git._git(str(p), 'init', '-q', '-b', 'main')
        arquivos = [x for x in git._git(str(p), 'ls-files', '-o', '-c', '--exclude-standard', '-z', tempo=120).split('\0') if x]
        if len(arquivos) > ARQUIVOS_MAX:
            raise NaoDeu(f'a pasta tem {len(arquivos)} arquivos: ponha no .gitignore o que não é do projeto')
        if grandes := [x for x in arquivos if (f := p / x).is_file() and f.stat().st_size > ARQUIVO_GRANDE]:
            raise NaoDeu(f'há arquivo de mais de 50 MB ({", ".join(grandes[:3])}): ponha no .gitignore antes')
        _commit(p, 'A primeira versão no git')
    except (git.GitFalhou, NaoDeu, OSError) as e:
        # Volta a ser a pasta que era: o .git vazio e o .gitignore fui eu que fiz.
        if nasceu:
            shutil.rmtree(p / '.git', ignore_errors=True)
        if novo_ignora:
            (p / '.gitignore').unlink(missing_ok=True)
        raise e if isinstance(e, NaoDeu) else NaoDeu(f'o git não deixou: {e}') from e


async def do_github(repo: str, projeto: dict | None = None) -> dict:
    """Clona pra pasta do Solis. Com `projeto`, é o código dele que chega (ele veio do PC sem a pasta). Devolve o projeto."""
    qual = github.do_endereco(repo)
    if not qual:
        raise NaoDeu('escreva o endereço do GitHub, ou dono/nome')
    p = _nome_livre(qual.split('/')[1])
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        await asyncio.to_thread(git._git, str(p.parent), 'clone', '-q', '--', f'https://github.com/{qual}.git', str(p), tempo=600)
    except git.GitFalhou as e:
        shutil.rmtree(p, ignore_errors=True)
        dito = str(e).lower()
        if any(x in dito for x in ('not found', 'authentication', 'could not read username', '403', 'repository exists')):
            raise NaoDeu(f'não achei {qual}, ou ele é privado' + ('' if github.token() else ': ligue o GitHub nas configurações')) from e
        raise NaoDeu(f'o git não conseguiu clonar: {e}') from e
    try:
        git._git(str(p), 'rev-parse', 'HEAD')
    except git.GitFalhou:  # um repositório vazio
        (p / 'README.md').write_text(f'# {qual.split("/")[1]}\n', encoding='utf-8')
        (p / '.gitignore').write_text(IGNORA, encoding='utf-8')
        git._git(str(p), 'checkout', '-q', '-B', 'main')
        _commit(p, 'Começo do projeto')
    if projeto is None:
        projeto = banco.criar_projeto(qual.split('/')[1], '', str(p))
    else:
        projeto = banco.editar_projeto(projeto['id'], projeto['nome'], projeto['instrucoes'], str(p))
        for c in banco.conversas_do_projeto(projeto['id']):
            banco.esquecer_sessao_claude(c)
    banco.guardar_ajuste(f'remoto:{projeto["id"]}', qual)
    return projeto


# — Ir e voltar —————————————————————————————————————————————————————————————————————————————————————
def _raiz(projeto: dict) -> str:
    from . import entregas
    try:
        return entregas._pasta_do_projeto(projeto)
    except entregas.NaoDeu as e:
        raise NaoDeu(str(e)) from e


async def mandar(projeto: dict, mesmo_assim: bool = False) -> dict:
    """Manda pro GitHub o que já entrou no projeto. Antes, o Guardião: algo grave para, e volta o que ele achou."""
    from . import guardiao
    raiz = await asyncio.to_thread(_raiz, projeto)
    if not mesmo_assim:
        r = await asyncio.to_thread(guardiao.conferir, raiz)
        if r['graves']:
            return {'guardiao': r}
    try:
        feito = await asyncio.to_thread(git.push, raiz)
    except git.GitFalhou as e:
        if 'rejected' in str(e) or 'fetch first' in str(e):
            raise NaoDeu('o GitHub tem coisa que não está aqui: clique em Trazer antes de mandar') from e
        raise NaoDeu(f'não mandou: {e}') from e
    banco.registrar_acao(None, 'git_push', {'pasta': raiz}, f'mandou o ramo {feito["ramo"]}', True)
    return feito


async def trazer(projeto: dict) -> dict:
    """Busca o que há de novo no GitHub. Só quando dá pra seguir em linha reta: nunca mistura sozinho."""
    raiz = await asyncio.to_thread(_raiz, projeto)
    try:
        await asyncio.to_thread(git._git, raiz, 'fetch', '-q', '--prune', tempo=git.REDE_S)
        e = await asyncio.to_thread(git.estado, raiz)
        if not e.get('upstream'):
            raise NaoDeu('este projeto ainda não está no GitHub')
        if not e['atras']:
            return {'trouxe': 0}
        if e['frente']:
            raise NaoDeu('há mudança nova aqui e no GitHub. Peça numa entrega: "junta o que está no origin"')
        await asyncio.to_thread(git._git, raiz, 'merge', '--ff-only', '-q', '@{u}')
    except git.GitFalhou as erro:
        if 'overwritten' in str(erro):
            raise NaoDeu('você tem mudanças sem guardar nos mesmos arquivos: guarde antes de trazer') from erro
        raise NaoDeu(f'não trouxe: {erro}') from erro
    return {'trouxe': e['atras']}


async def por_no_github(projeto: dict, nome: str = '', mesmo_assim: bool = False) -> dict:
    """Um repositório privado na conta dele, com o que já está guardado."""
    from . import guardiao
    raiz = await asyncio.to_thread(_raiz, projeto)
    if 'origin' in git._git(raiz, 'remote').split():
        raise NaoDeu('o projeto já tem um repositório de fora')
    if not mesmo_assim:
        r = await asyncio.to_thread(guardiao.conferir, raiz)
        if r['graves']:
            return {'guardiao': r}
    try:
        repo = await github.criar_repositorio(nome or Path(raiz).name, banco.combinado(projeto['id'])['objetivo'])
    except github.NaoDeu as e:
        raise NaoDeu(str(e)) from e
    git._git(raiz, 'remote', 'add', 'origin', f'https://github.com/{repo}.git')
    banco.guardar_ajuste(f'remoto:{projeto["id"]}', repo)
    try:
        await asyncio.to_thread(git._git, raiz, 'push', '-q', '-u', 'origin', 'HEAD', tempo=git.REDE_S)
    except git.GitFalhou as e:
        raise NaoDeu(f'o repositório {repo} foi criado, mas o código não subiu: {e}') from e
    banco.registrar_acao(None, 'git_push', {'pasta': raiz}, f'criou {repo} e mandou', True)
    return {'repo': repo}


def estado(projeto: dict) -> dict:
    """Onde está o código e como ele anda, pra tela."""
    from . import entregas, nuvem
    p = projeto['pasta']
    fora = {'pasta': p, 'aqui': bool(p) and Path(p).is_dir(), 'servidor': nuvem.ligado(), 'git': False, 'repo': banco.ajuste(f'remoto:{projeto["id"]}'),
            'do_pc': ((banco.ajuste('pastas_do_pc') or {}).get('projetos') or {}).get(str(projeto['id'])), 'github': github.quem()}
    if not fora['aqui']:
        return fora
    with contextlib.suppress(git.GitFalhou):
        e = git.estado(p)
        if e.get('repo'):
            try:
                ultimo = git._git(p, 'log', '-1', '--format=%s%x00%cI').strip().split('\0')
            except git.GitFalhou:
                ultimo = None  # sem nenhum commit ainda
            tem_origin = 'origin' in git._git(p, 'remote').split()
            remoto = github.remoto(p)
            if remoto and remoto != fora['repo']:
                banco.guardar_ajuste(f'remoto:{projeto["id"]}', remoto)
            fora.update(git=True, guardado=bool(ultimo), ramo=e['ramo'], sem_guardar=len(e['arquivos']), a_frente=e['frente'], atras=e['atras'],
                        upstream=e['upstream'], repo=remoto, origin=tem_origin, ultimo={'titulo': ultimo[0], 'quando': ultimo[1]} if ultimo else None)
    fora['sugere'] = entregas.sugerir(p)
    return fora


# — Ver os arquivos sem abrir outro programa ——————————————————————————————————————————————————————————————
TEXTO_MAX, LINHAS_MAX, ACHADOS_MAX = 300_000, 4000, 80
_PESADAS = {'.git', 'node_modules', '.venv', '__pycache__', 'target', 'dist', 'build'}


def _todos(p: str) -> list[str] | None:
    """Os arquivos que são do projeto, com o que ele ainda não guardou e sem o que o .gitignore tira. None: a pasta não tem git."""
    try:
        return sorted({x for x in git._git(p, 'ls-files', '-co', '--exclude-standard', '-z').split('\0') if x and (Path(p) / x).is_file()})
    except git.GitFalhou:
        return None


def _a_pasta(projeto: dict) -> Path:
    if not projeto['pasta'] or not Path(projeto['pasta']).is_dir():
        raise NaoDeu('a pasta do projeto não está nesta máquina')
    return Path(projeto['pasta']).resolve()


def _dentro(raiz: Path, caminho: str) -> Path:
    p = (raiz / caminho).resolve()
    if not p.is_relative_to(raiz) or '.git' in p.relative_to(raiz).parts:
        raise NaoDeu('isso não é do projeto')
    return p


def arquivos(projeto: dict, pasta_: str = '', busca: str = '') -> dict:
    """O que há numa pasta do projeto, ou os arquivos com `busca` no nome: {'pastas': [{'nome', 'quantos'}], 'arquivos': [{'nome', 'caminho', 'tamanho'}]}."""
    raiz = _a_pasta(projeto)
    aqui = _dentro(raiz, pasta_)
    todos = _todos(str(raiz))
    if todos is None:
        todos = []
        for onde, pastas, nomes in os.walk(raiz):
            pastas[:] = [x for x in pastas if x not in _PESADAS]
            todos += [(Path(onde) / n).relative_to(raiz).as_posix() for n in nomes]
            if len(todos) > 20_000:
                break
        todos.sort()

    def um(c: str) -> dict:
        return {'nome': c.rsplit('/', 1)[-1], 'caminho': c, 'tamanho': (raiz / c).stat().st_size}
    if q := busca.strip().lower():
        return {'pastas': [], 'arquivos': [um(c) for c in [c for c in todos if q in c.lower()][:ACHADOS_MAX]]}
    antes = '' if aqui == raiz else aqui.relative_to(raiz).as_posix() + '/'
    nela = [c[len(antes):] for c in todos if c.startswith(antes)]
    quantos = Counter(c.split('/', 1)[0] for c in nela if '/' in c)
    return {'pastas': [{'nome': n, 'quantos': q} for n, q in sorted(quantos.items(), key=lambda x: x[0].lower())],
            'arquivos': [um(antes + c) for c in sorted((c for c in nela if '/' not in c), key=str.lower)]}


def ler(projeto: dict, caminho: str) -> dict:
    """Um arquivo de texto: {'texto', 'tamanho', 'cortado'}; 'texto' é None se for binário."""
    p = _dentro(_a_pasta(projeto), caminho)
    if not p.is_file():
        raise NaoDeu('esse arquivo não existe mais')
    tamanho = p.stat().st_size
    with p.open('rb') as f:
        dados = f.read(TEXTO_MAX)
    if b'\0' in dados[:8000]:
        return {'texto': None, 'tamanho': tamanho, 'cortado': False}
    linhas = dados.decode('utf-8', errors='replace').split('\n')
    return {'texto': '\n'.join(linhas[:LINHAS_MAX]), 'tamanho': tamanho, 'cortado': tamanho > TEXTO_MAX or len(linhas) > LINHAS_MAX}


def anotar_remotos() -> None:
    """Antes da mudança: de onde cada projeto do PC pode ser clonado, pra nuvem poder trabalhar nele."""
    for p in banco.projetos():
        if p['pasta'] and Path(p['pasta']).is_dir() and (r := github.remoto(p['pasta'])):
            banco.guardar_ajuste(f'remoto:{p["id"]}', r)
