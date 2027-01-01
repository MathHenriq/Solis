"""O GitHub do Solis (01/01/2027), com um token dele, guardado selado.

Serve pra quatro coisas, as mesmas no PC e na nuvem:
- trazer um projeto (clonar) e mandar (push), sem o git do computador precisar estar logado;
- abrir um pull request e criar um repositório, pela API (o `gh` deixa de ser preciso);
- ser o ponto de encontro: o Solis da nuvem trabalha no projeto que também está no PC;
- guardar a segunda cópia do Solis, fora do servidor e fora do PC: um arquivo trancado por dia, num repositório privado.

O token nunca vai numa linha de comando nem num endereço (os dois aparecem em registro): vai pelo ambiente, só nos comandos
do git que falam com a rede, e só pro github.com.
"""
from __future__ import annotations

import asyncio
import base64
import contextlib
import logging
import os
import re
import tempfile
from datetime import date, datetime
from pathlib import Path

import httpx

from . import banco, cofre

log = logging.getLogger('solis.github')

API, SOBE = 'https://api.github.com', 'https://uploads.github.com'
PRAZO = httpx.Timeout(30.0, connect=10.0)
CHAVE, COPIA = 'chave:github', 'github_copia'
GUARDAR = 7          # quantas cópias ficam lá
SENHA_MIN = 12
ARQUIVO_MAX = 2 * 1024 ** 3 - 1  # o GitHub não aceita maior num lançamento
_transporte: httpx.AsyncBaseTransport | None = None  # os testes trocam


class NaoDeu(Exception):
    """O motivo, dito pra ele."""


# — O token ————————————————————————————————————————————————————————————————————————————————————————
def token() -> str | None:
    selado = (banco.ajuste(CHAVE) or {}).get('token')
    aberto = cofre.abrir(selado) if selado else None
    return None if aberto in (None, cofre.ILEGIVEL) else aberto


def quem() -> str | None:
    return (banco.ajuste(CHAVE) or {}).get('quem') if token() else None


def _cliente(t: str | None = None, base: str = API, prazo: httpx.Timeout = PRAZO) -> httpx.AsyncClient:
    t = t or token()
    if not t:
        raise NaoDeu('o GitHub não está ligado')
    return httpx.AsyncClient(base_url=base, timeout=prazo, transport=_transporte, headers={
        'Authorization': f'Bearer {t}', 'Accept': 'application/vnd.github+json', 'X-GitHub-Api-Version': '2022-11-28', 'User-Agent': 'solis'})


async def _pedir(metodo: str, caminho: str, *, aceita: tuple[int, ...] = (), t: str | None = None, **k) -> httpx.Response:
    try:
        async with _cliente(t) as c:
            r = await c.request(metodo, caminho, **k)
    except httpx.HTTPError as e:
        raise NaoDeu('sem conexão com o GitHub') from e
    if r.status_code < 300 or r.status_code in aceita:
        return r
    raise NaoDeu(_motivo(r))


def _motivo(r: httpx.Response) -> str:
    try:
        d = r.json()
        dito = '; '.join([str(d.get('message') or ''), *(str(e.get('message') or '') for e in d.get('errors') or [] if isinstance(e, dict))]).strip('; ')
    except ValueError:
        dito = ''
    if r.status_code == 401:
        return 'o GitHub não aceitou o token (venceu ou foi apagado)'
    if r.status_code in (403, 404):
        return 'o token não tem permissão pra isso, ou o repositório não existe' + (f' ({dito})' if dito and r.status_code == 403 else '')
    return f'o GitHub respondeu {r.status_code}' + (f': {dito[:200]}' if dito else '')


async def ligar(t: str) -> str:
    """Confere no próprio GitHub e guarda. Devolve o nome de usuário."""
    t = t.strip()
    if not re.fullmatch(r'[A-Za-z0-9_]{20,255}', t):
        raise NaoDeu('isso não parece um token do GitHub')
    nome = str((await _pedir('GET', '/user', t=t)).json().get('login') or '')
    banco.guardar_ajuste(CHAVE, {'token': cofre.selar(t), 'quem': nome})
    return nome


def desligar() -> None:
    banco.apagar_ajuste(CHAVE)


def ambiente() -> dict[str, str]:
    """Pro git que fala com a rede: o token num cabeçalho, só pro github.com."""
    t = token()
    if not t:
        return {}
    n = int(os.environ.get('GIT_CONFIG_COUNT') or 0)
    return {'GIT_CONFIG_COUNT': str(n + 1), f'GIT_CONFIG_KEY_{n}': 'http.https://github.com/.extraheader',
            f'GIT_CONFIG_VALUE_{n}': 'AUTHORIZATION: basic ' + base64.b64encode(f'x-access-token:{t}'.encode()).decode()}


# — Os repositórios ————————————————————————————————————————————————————————————————————————————————
def do_endereco(url: str) -> str | None:
    """'dono/nome' de um endereço do GitHub, em qualquer das formas (https, ssh, ou só dono/nome)."""
    m = re.fullmatch(r'(?:(?:https?://)?(?:[^@/\s]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/)?([\w.-]+)/([\w.-]+?)(?:\.git)?/?', url.strip())
    return f'{m.group(1)}/{m.group(2)}' if m and '..' not in url else None


async def repositorios() -> list[dict]:
    """Os que o token alcança, o mais mexido primeiro."""
    lista = (await _pedir('GET', '/user/repos', params={'sort': 'pushed', 'per_page': 100})).json()
    return [{'nome': r['full_name'], 'privado': bool(r['private']), 'descricao': r.get('description') or '', 'mexido': r.get('pushed_at'),
             'escreve': bool((r.get('permissions') or {}).get('push'))} for r in lista]


async def criar_repositorio(nome: str, descricao: str = '') -> str:
    """Um repositório privado e vazio na conta dele. Devolve 'dono/nome'."""
    limpo = re.sub(r'[^\w.-]+', '-', nome.strip()).strip('-.')[:90]
    if not limpo:
        raise NaoDeu('o repositório precisa de um nome')
    return (await _pedir('POST', '/user/repos', json={'name': limpo, 'private': True, 'description': descricao[:300]})).json()['full_name']


def remoto(pasta: str) -> str | None:
    """'dono/nome' do origin da pasta, se é do GitHub."""
    from . import git
    with contextlib.suppress(git.GitFalhou):
        return do_endereco(git._git(pasta, 'config', '--get', 'remote.origin.url').strip())
    return None


async def abrir_pr(pasta: str) -> dict:
    """O pull request do ramo atual, contra o ramo principal do repositório."""
    from . import git
    e = await asyncio.to_thread(git.estado, pasta)
    repo = remoto(pasta) if e.get('repo') else None
    if not repo:
        raise NaoDeu('o projeto não está no GitHub')
    principal = (await _pedir('GET', f'/repos/{repo}')).json()['default_branch']
    if e['ramo'] == principal:
        raise NaoDeu(f'você está no {principal}: crie um ramo antes de abrir um pull request')
    try:
        linhas = (await asyncio.to_thread(git._git, e['raiz'], 'log', '--format=%s', f'origin/{principal}..HEAD')).splitlines()
    except git.GitFalhou:
        linhas = []
    r = await _pedir('POST', f'/repos/{repo}/pulls', json={'title': (linhas[-1] if linhas else e['ramo'])[:200], 'head': e['ramo'], 'base': principal,
                                                           'body': '\n'.join(f'- {x}' for x in reversed(linhas))[:8000]})
    return {'url': r.json()['html_url']}


# — A segunda cópia ————————————————————————————————————————————————————————————————————————————————
def copia() -> dict | None:
    """{'repo', 'quando', 'dia', 'tamanho', 'erro', 'senha' (selada)}, ou None se desligada."""
    return banco.ajuste(COPIA)


def pra_tela() -> dict:
    from . import nuvem
    c = copia()
    return {'quem': quem(), 'copia': {k: v for k, v in c.items() if k != 'senha'} if c else None, 'pede_senha': not nuvem.ligado()}


async def ligar_copia(repo: str, senha: str = '') -> dict:
    """Só num repositório privado: o arquivo vai trancado, mas o lugar dele também é. A senha é a do servidor; no PC, ele escolhe uma."""
    from . import nuvem
    qual = do_endereco(repo)
    if not qual:
        raise NaoDeu('escreva o repositório como dono/nome')
    novo = {'repo': qual}
    if not nuvem.ligado():
        if len(senha.strip()) < SENHA_MIN:
            raise NaoDeu(f'escolha uma senha de pelo menos {SENHA_MIN} letras pra trancar a cópia, e guarde: sem ela, a cópia não abre')
        novo['senha'] = cofre.selar(senha.strip())
    await _conferir_repo(qual)
    banco.guardar_ajuste(COPIA, novo)
    return copia()


def _senha_da_copia(ajuste: dict) -> str:
    from . import nuvem
    senha = nuvem.token() if nuvem.ligado() else (cofre.abrir(ajuste['senha']) if ajuste.get('senha') else None)
    if not senha or senha == cofre.ILEGIVEL:
        raise NaoDeu('a cópia está sem senha: desligue e ligue de novo')
    return senha


def desligar_copia() -> None:
    banco.apagar_ajuste(COPIA)


async def _conferir_repo(repo: str) -> None:
    d = (await _pedir('GET', f'/repos/{repo}')).json()
    if not d.get('private'):
        raise NaoDeu(f'{repo} é público: a cópia do Solis só vai pra um repositório privado')
    if not (d.get('permissions') or {}).get('push'):
        raise NaoDeu(f'o token só lê {repo}: ele precisa poder escrever')


async def mandar_copia(agora: datetime | None = None) -> dict:
    """Faz a cópia trancada, manda, confere que chegou inteira e só então apaga as velhas."""
    from . import mala
    ajuste = copia()
    if not ajuste:
        raise NaoDeu('a cópia no GitHub está desligada')
    repo, agora = ajuste['repo'], agora or datetime.now()
    try:
        await _conferir_repo(repo)
        fd, nome = tempfile.mkstemp(prefix='copia-', suffix='.mala', dir=banco.pasta())
        os.close(fd)
        arquivo = Path(nome)
        try:
            feita = await asyncio.to_thread(mala.fazer, arquivo, _senha_da_copia(ajuste))
            tamanho = arquivo.stat().st_size
            if tamanho > ARQUIVO_MAX:
                raise NaoDeu('a cópia passou de 2 GB, o máximo do GitHub')
            await _lancar(repo, arquivo, tamanho, agora, feita['linhas'])
        finally:
            arquivo.unlink(missing_ok=True)
        novo = {**{k: ajuste[k] for k in ('repo', 'senha') if k in ajuste}, 'quando': agora.isoformat(timespec='seconds'), 'dia': agora.date().isoformat(), 'tamanho': tamanho}
    except (NaoDeu, mala.MalaRuim, OSError) as e:
        banco.guardar_ajuste(COPIA, {**ajuste, 'erro': str(e), 'tentou': agora.isoformat(timespec='seconds')})
        raise NaoDeu(str(e)) from e
    banco.guardar_ajuste(COPIA, novo)
    return novo


async def _lancar(repo: str, arquivo: Path, tamanho: int, agora: datetime, linhas: dict) -> None:
    marca = f'copia-{agora:%Y-%m-%d-%H%M%S}'
    corpo = {'tag_name': marca, 'name': f'Cópia de {agora:%d/%m/%Y %H:%M}', 'body': (
        'Cópia trancada do Solis. Abre com a senha do servidor de onde ela saiu.\n\n' + ', '.join(f'{v} {k}' for k, v in linhas.items() if v))}
    r = await _pedir('POST', f'/repos/{repo}/releases', json=corpo, aceita=(422,))
    if r.status_code == 422:  # um repositório sem nenhum arquivo não aceita lançamento
        leia = 'Cópias trancadas do Solis. Cada uma está em Releases.\n'
        await _pedir('PUT', f'/repos/{repo}/contents/LEIAME.md', json={'message': 'o repositório das cópias', 'content': base64.b64encode(leia.encode()).decode()})
        r = await _pedir('POST', f'/repos/{repo}/releases', json=corpo)
    lancamento = r.json()['id']

    async def pedacos():
        with open(arquivo, 'rb') as f:
            while p := await asyncio.to_thread(f.read, 1024 * 1024):
                yield p
    try:
        async with _cliente(base=SOBE, prazo=httpx.Timeout(600.0, connect=15.0)) as c:
            r = await c.post(f'/repos/{repo}/releases/{lancamento}/assets', params={'name': f'solis-{agora:%Y-%m-%d}.mala'}, content=pedacos(),
                             headers={'Content-Type': 'application/octet-stream', 'Content-Length': str(tamanho)})
        if r.status_code >= 300:
            raise NaoDeu(_motivo(r))
        if r.json().get('size') != tamanho:
            raise NaoDeu('a cópia chegou cortada no GitHub')
    except (httpx.HTTPError, NaoDeu) as e:
        with contextlib.suppress(NaoDeu):
            await _apagar_lancamento(repo, lancamento, marca)
        raise e if isinstance(e, NaoDeu) else NaoDeu('a conexão com o GitHub caiu no meio da cópia') from e
    for velha in (await _lancamentos(repo))[GUARDAR:]:
        with contextlib.suppress(NaoDeu):
            await _apagar_lancamento(repo, velha['id'], velha['tag_name'])


async def _lancamentos(repo: str) -> list[dict]:
    """Só os que o Solis fez, o mais novo primeiro."""
    todos = (await _pedir('GET', f'/repos/{repo}/releases', params={'per_page': 100})).json()
    return sorted((x for x in todos if re.fullmatch(r'copia-\d{4}-\d{2}-\d{2}-\d{6}', x.get('tag_name') or '')), key=lambda x: x['tag_name'], reverse=True)


async def _apagar_lancamento(repo: str, id_: int, marca: str) -> None:
    await _pedir('DELETE', f'/repos/{repo}/releases/{id_}', aceita=(404,))
    await _pedir('DELETE', f'/repos/{repo}/git/refs/tags/{marca}', aceita=(404, 422))


async def buscar_copia(repo: str, senha: str) -> dict:
    """A cópia mais nova que está lá, baixada e conferida: vira a última deste PC, e "Restaurar" usa ela."""
    from . import casa, mala
    qual = do_endereco(repo) or (copia() or {}).get('repo')
    if not qual:
        raise NaoDeu('escreva o repositório como dono/nome')
    peca = next(((x, a) for x in await _lancamentos(qual) for a in x.get('assets') or [] if str(a.get('name') or '').endswith('.mala')), None)
    if peca is None:
        raise NaoDeu(f'não há nenhuma cópia do Solis em {qual}')
    lancamento, a = peca
    pasta = casa.pasta_das_copias()
    pasta.mkdir(parents=True, exist_ok=True)
    dia = lancamento['tag_name'][6:16]
    destino, parcial = pasta / f'solis-{dia}.mala', pasta / f'do-github-{dia}.parcial'
    try:
        async with _cliente(prazo=httpx.Timeout(600.0, connect=15.0)) as c:
            async with c.stream('GET', f'/repos/{qual}/releases/assets/{a["id"]}', headers={'Accept': 'application/octet-stream'}, follow_redirects=True) as r:
                if r.status_code != 200:
                    raise NaoDeu('o GitHub não deu o arquivo')
                with open(parcial, 'wb') as f:
                    async for p in r.aiter_bytes(1024 * 1024):
                        await asyncio.to_thread(f.write, p)
        dentro = await asyncio.to_thread(mala.conferir, parcial, senha)
        os.replace(parcial, destino)
    except httpx.HTTPError as e:
        raise NaoDeu('a conexão com o GitHub caiu no meio') from e
    except mala.MalaRuim as e:
        raise NaoDeu(str(e)) from e
    finally:
        parcial.unlink(missing_ok=True)
    ultima = {'quando': datetime.now().isoformat(timespec='seconds'), 'dia': dia, 'tamanho': destino.stat().st_size, 'arquivo': str(destino), 'linhas': dentro['linhas'],
              'senha': cofre.selar(senha)}
    banco.guardar_ajuste('copia_ultima', ultima)
    return {k: ultima[k] for k in ('dia', 'tamanho', 'linhas')}


async def vigiar() -> None:
    """Uma cópia por dia. Se falhar, tenta de novo de hora em hora, e avisa uma vez por dia."""
    from . import avisos
    while True:
        await asyncio.sleep(90)
        c = copia()
        if c and c.get('dia') != date.today().isoformat() and token():
            try:
                await mandar_copia()
            except NaoDeu as e:
                log.warning('a cópia no GitHub falhou: %s', e)
                if c.get('avisou') != date.today().isoformat():
                    banco.guardar_ajuste(COPIA, {**(copia() or c), 'avisou': date.today().isoformat()})
                    await avisos.mostrar('A cópia do Solis no GitHub falhou', str(e)[:160], f'github-copia-{date.today()}', tipo='falha')
            except Exception:
                log.exception('a cópia no GitHub quebrou')
            await asyncio.sleep(3600)
