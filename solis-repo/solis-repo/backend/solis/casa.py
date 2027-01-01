"""Onde o Solis mora: neste PC ou na nuvem (31/12/2026).

O Matheus: "quero jogar todas as memórias, e tudo, sendo em nuvem, nada máquina, dessa forma o Solis fica acessível por
qualquer lugar". Com a casa na nuvem existe um Solis só: o do servidor. O celular abre ele direto, e o app do PC vira uma
porta pra ele. As telas não mudam: elas seguem falando com o servidor do PC, e a Ponte passa cada pedido pra nuvem, com
a senha, que nunca chega na tela.

Fica no PC só o que é do computador (FICA): o microfone, a palavra "Solis", a legenda, a tela, as pastas liberadas e abrir
um arquivo no programa dele. Os vigias (agenda, resumo do dia, automações, Atlas) param aqui e rodam lá, senão tudo sairia
em dobro; o aviso da nuvem aparece no Windows pela ligação do corpo_remoto.py.

A mudança (mudar) leva a mala inteira (mala.py), espera o servidor voltar com ela, conta as linhas dos dois lados e só então
troca a casa. Enquanto isso ninguém escreve aqui. O banco do PC não é apagado: fica parado, como estava no dia.

A volta (voltar) traz a nuvem inteira do mesmo jeito; com a nuvem fora do ar, vale a cópia do dia que está no PC. E se a
máquina da nuvem sumir, a mesma cópia monta o Solis noutra (restaurar).
"""
import asyncio
import contextlib
import hashlib
import logging
import os
import secrets
import shutil
import signal
import tempfile
import threading
import time
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx
from starlette.background import BackgroundTask
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, StreamingResponse

from . import banco, cofre, juntar, mala, nuvem, quedas

log = logging.getLogger('solis.casa')

VEZ = secrets.token_hex(6)  # muda a cada subida: é como o PC sabe que o servidor reiniciou
FICA = ('/saude', '/servidor', '/pc', '/tela', '/olhos', '/ativacao', '/escuta', '/voz', '/legenda', '/modelos', '/arquivos/abrir',
        '/link', '/galpao', '/casa', '/vila', '/andar1', '/lago', '/predios', '/docs', '/openapi.json')
# A chave da Groq e quem lê o privado também decidem a voz, que é do PC: valem nos dois.
NOS_DOIS = ('/privado',)
# Um arquivo de antes da mudança pode ter ficado só no PC (grande demais pra mala, ou numa pasta de projeto).
# A cota do Claude é da conta, a mesma nos dois: se a nuvem não souber ler, o PC lê.
SE_FALTAR_LA = ('/anexos/arquivo', '/arquivos/conteudo', '/uso')
# De onde a tela do app pede. Uma página qualquer aberta no navegador deste PC não usa a ponte pra chegar na nuvem.
TELAS = {'http://localhost:1420', 'http://127.0.0.1:1420', 'tauri://localhost', 'http://tauri.localhost', 'http://127.0.0.1:8765', 'http://localhost:8765'}
# Do cabeçalho, o que é de cada ligação e não passa adiante.
_SO_DAQUI = {'host', 'origin', 'referer', 'cookie', 'authorization', 'connection', 'keep-alive', 'transfer-encoding', 'upgrade', 'te',
             'content-length', 'expect'}
_SO_DE_LA = {'connection', 'keep-alive', 'transfer-encoding', 'set-cookie', 'server', 'date'}
COPIAS = 7
SO_LA = ('lancamentos', 'treino', 'planos', 'automacoes', 'agendadas', 'documentos', 'projetos')
PRAZO = httpx.Timeout(None, connect=10.0, write=120.0, pool=10.0)  # sem prazo de leitura: uma resposta longa chega aos poucos

_transporte: httpx.AsyncBaseTransport | None = None  # os testes trocam
_clientes: dict[int, httpx.AsyncClient] = {}
estado = {'fora': None}  # por que a nuvem não respondeu da última vez, em palavras


class NaoMudou(Exception):
    """Em palavras, pra tela."""


class JaTem(NaoMudou):
    """Ia trocar um Solis que já está lá: só com ele confirmando."""


def na_nuvem() -> bool:
    return not nuvem.ligado() and banco.ajuste('casa') == 'nuvem'


def parado() -> bool:
    """Os vigias daqui não rodam: a casa é a nuvem, ou está de mudança; no servidor, a casa voltou pro PC."""
    return banco.ajuste('descansando') is True if nuvem.ligado() else na_nuvem() or mudanca['etapa'] is not None


def alvo() -> tuple[str, str]:
    s = banco.ajuste('servidor') or {}
    endereco, token = s.get('endereco'), cofre.abrir(s.get('token'))
    if not endereco or not token or token == cofre.ILEGIVEL:
        raise NaoMudou('Falta o endereço ou a senha do servidor.')
    if not juntar.cifrada(endereco):
        raise NaoMudou('O endereço precisa começar com https:// (ou ser da Tailscale): tudo seu passa por ele.')
    return endereco, token


def _cliente() -> httpx.AsyncClient:
    laco = id(asyncio.get_running_loop())
    if laco not in _clientes or _clientes[laco].is_closed:
        _clientes[laco] = httpx.AsyncClient(timeout=PRAZO, transport=_transporte, follow_redirects=False,
                                            limits=httpx.Limits(max_connections=60, keepalive_expiry=20.0))
    return _clientes[laco]


def _motivo(e: Exception) -> str:
    if isinstance(e, NaoMudou):
        return str(e)
    return 'A nuvem não respondeu. Pode ser a internet deste PC ou o servidor.'


# — A ponte ————————————————————————————————————————————————————————————————————————

def _fica(caminho: str) -> bool:
    return any(caminho == f or caminho.startswith(f + '/') for f in FICA)


def _nos_dois(caminho: str, metodo: str) -> bool:
    return metodo in ('PUT', 'DELETE', 'POST') and (caminho in NOS_DOIS or (caminho.startswith('/cerebros/') and caminho.endswith('/chave') and '/claude/' not in caminho))


class Ponte:
    """Middleware ASGI. Com a casa na nuvem, passa pra lá o que não é do PC. No servidor e com a casa no PC, não faz nada."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] not in ('http', 'websocket') or _fica(scope['path']):
            return await self.app(scope, receive, send)
        if mudanca['etapa'] and scope.get('method') not in ('GET', 'HEAD', 'OPTIONS'):
            return await _responder(scope, receive, send, JSONResponse(
                {'erro': 'mudando', 'motivo': 'O Solis está de mudança. Espere acabar pra nada ficar pra trás.'}, status_code=503))
        if not na_nuvem():
            return await self.app(scope, receive, send)
        origem = next((v.decode('latin-1') for k, v in scope['headers'] if k == b'origin'), None)
        if origem and origem not in TELAS and not (origem == 'null' and scope['path'].startswith('/previa/')):
            return await _responder(scope, receive, send, JSONResponse({'erro': 'origem'}, status_code=403))
        if scope['type'] == 'websocket':
            return await _passar_ws(scope, receive, send)
        pedido = Request(scope, receive)
        corpo = await pedido.body()
        resposta = await _passar(pedido, corpo)
        caminho, bom = scope['path'], resposta.status_code < 300
        if (caminho in SE_FALTAR_LA and not bom) or (bom and _nos_dois(caminho, scope['method'])):
            if caminho in SE_FALTAR_LA:
                return await self.app(scope, _de_novo(corpo), send)
            await self.app(scope, _de_novo(corpo), _calado)
        await resposta(scope, receive, send)


async def _responder(scope, receive, send, resposta) -> None:
    if scope['type'] == 'websocket':
        await receive()
        return await send({'type': 'websocket.close', 'code': 1008})
    await resposta(scope, receive, send)


def _de_novo(corpo: bytes):
    async def receive():
        return {'type': 'http.request', 'body': corpo, 'more_body': False}
    return receive


async def _calado(_mensagem):
    return None


async def _pedir(metodo: str, caminho: str, busca: bytes = b'', corpo: bytes = b'', cabecalhos: dict | None = None) -> httpx.Response:
    endereco, token = alvo()
    c = _cliente()
    url = endereco + quote(caminho, safe="/:@!$&'()*+,;=~") + (f'?{busca.decode("latin-1")}' if busca else '')
    for vez in (1, 2):
        try:
            r = await c.send(c.build_request(metodo, url, content=corpo or None,
                                             headers={**(cabecalhos or {}), 'Authorization': f'Bearer {token}'}), stream=True)
            estado['fora'] = None
            return r
        except httpx.TransportError:
            # A ligação guardada morreu (o PC dormiu): ler de novo não muda nada; escrever pode ter chegado, e não se repete.
            if vez == 2 or metodo != 'GET':
                raise
    raise AssertionError


async def _passar(pedido: Request, corpo: bytes):
    try:
        r = await _pedir(pedido.method, pedido.url.path, pedido.scope.get('query_string', b''), corpo,
                         {k: v for k, v in pedido.headers.items() if k not in _SO_DAQUI})
    except (httpx.HTTPError, NaoMudou) as e:
        estado['fora'] = _motivo(e)
        log.warning('a nuvem não respondeu: %s %s (%s)', pedido.method, pedido.url.path, type(e).__name__)
        return _fora()
    if r.status_code == 401:
        await r.aclose()
        estado['fora'] = 'A nuvem não aceitou a senha. Confira em Configurações → Celular e servidor.'
        return _fora()
    return StreamingResponse(r.aiter_raw(), r.status_code, {k: v for k, v in r.headers.items() if k not in _SO_DE_LA}, background=BackgroundTask(r.aclose))


def _fora() -> JSONResponse:
    return JSONResponse({'erro': 'nuvem_fora', 'motivo': estado['fora']}, status_code=503, headers={'X-Solis-Nuvem': 'fora'})


async def _passar_ws(scope, receive, send):
    import websockets
    await receive()  # websocket.connect
    try:
        endereco, token = alvo()
        busca = scope.get('query_string', b'').decode('latin-1')
        la = await websockets.connect(endereco.replace('http', 'ws', 1) + scope['path'] + (f'?{busca}' if busca else ''),
                                      additional_headers={'Authorization': f'Bearer {token}'}, open_timeout=15, max_size=None)
    except Exception as e:  # noqa: BLE001 — rede, senha, servidor fora
        estado['fora'] = _motivo(e)
        return await send({'type': 'websocket.close', 'code': 1013})
    await send({'type': 'websocket.accept'})

    async def ida():
        while (m := await receive())['type'] == 'websocket.receive':
            await la.send(m['text'] if m.get('text') is not None else m['bytes'])

    async def volta():
        async for m in la:
            await send({'type': 'websocket.send', **({'text': m} if isinstance(m, str) else {'bytes': m})})

    lados = [asyncio.create_task(ida()), asyncio.create_task(volta())]
    try:
        feitos, _ = await asyncio.wait(lados, return_when=asyncio.FIRST_COMPLETED)
        if lados[1] in feitos:
            with contextlib.suppress(Exception):
                await send({'type': 'websocket.close', 'code': la.close_code if la.close_code in (1000, 1008, 1011) else 1000})
    finally:
        for t in lados:
            t.cancel()
        await asyncio.gather(*lados, return_exceptions=True)
        await la.close()


_rodando: set[asyncio.Task] = set()


async def enquanto_aqui(laco) -> None:
    """Um vigia que só roda onde é a casa. Mudou, para; voltou, começa de novo."""
    tarefa: asyncio.Task | None = None
    try:
        while True:
            if parado():
                if tarefa:
                    tarefa.cancel()
                    await asyncio.gather(tarefa, return_exceptions=True)
                    _rodando.discard(tarefa)
                tarefa = None
            elif tarefa is None:
                tarefa = asyncio.create_task(laco())
                _rodando.add(tarefa)
            await asyncio.sleep(2)
    finally:
        if tarefa:
            tarefa.cancel()
            _rodando.discard(tarefa)


async def _esperar_os_vigias(prazo: float = 20.0) -> None:
    fim = time.monotonic() + prazo
    while _rodando and time.monotonic() < fim:
        await asyncio.sleep(0.2)


# — No servidor: receber a mala e dar a cópia ————————————————————————————————————————

_uma_por_vez = asyncio.Lock()


def situacao() -> dict:
    """O que o PC pergunta antes de mudar: o que já existe aqui, a versão do banco e se já chegou alguma mala."""
    return {'linhas': mala.contagem(), 'banco': len(banco.MIGRACOES), 'vez': VEZ, 'chegou': banco.ajuste('mala_chegou')}


def limpar() -> None:
    """Na subida: o que sobrou de uma mala interrompida no meio."""
    for p in (*banco.pasta().glob('mala-*'), *banco.pasta().glob('copia-*.mala*')):
        shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)


def descansar(sim: bool) -> None:
    """A casa voltou pro PC: os avisos, o resumo e as automações daqui param, senão sairiam em dobro."""
    if sim:
        banco.guardar_ajuste('descansando', True)
    else:
        banco.apagar_ajuste('descansando')


async def receber(pedido: Request, senha: str | None) -> JSONResponse:
    async with _uma_por_vez:
        with tempfile.TemporaryDirectory(prefix='mala-', dir=banco.pasta(), ignore_cleanup_errors=True) as tmp:
            arquivo = Path(tmp) / 'chegou.mala'
            try:
                with open(arquivo, 'wb') as f:
                    async for pedaco in pedido.stream():
                        await asyncio.to_thread(f.write, pedaco)
                r = await asyncio.to_thread(mala.instalar, arquivo, senha or nuvem.token())
            except mala.MalaRuim as e:
                return JSONResponse({'erro': 'mala_ruim', 'motivo': str(e)}, status_code=400)
            except OSError as e:
                log.exception('a mala não coube')
                return JSONResponse({'erro': 'sem_espaco', 'motivo': f'O servidor não conseguiu guardar ({e.strerror}).'}, status_code=507)
        banco.guardar_ajuste('mala_chegou', _agora())
    return JSONResponse(r, background=BackgroundTask(_recomecar))


def _recomecar() -> None:
    """Quem liga de novo é o serviço (systemd ou o Docker) ou, no PC, o app. O que está na memória era do banco antigo."""
    def sair():
        time.sleep(0.5)  # a resposta sai antes
        with contextlib.suppress(Exception):
            quedas.desligando()
        os.kill(os.getpid(), signal.SIGTERM)
        time.sleep(8)
        os._exit(0)  # uma ligação aberta não segura a volta
    threading.Thread(target=sair, daemon=True).start()


async def dar_copia():
    async with _uma_por_vez:
        fd, nome = tempfile.mkstemp(prefix='copia-', suffix='.mala', dir=banco.pasta())
        os.close(fd)
        try:
            await asyncio.to_thread(mala.fazer, Path(nome), nuvem.token())
        except BaseException:
            Path(nome).unlink(missing_ok=True)
            raise
    return FileResponse(nome, media_type='application/octet-stream', filename=f'solis-{date.today().isoformat()}.mala',
                        headers={'Cache-Control': 'no-store'}, background=BackgroundTask(Path(nome).unlink, missing_ok=True))


# — No PC: a mudança —————————————————————————————————————————————————————————————————

mudanca: dict = {'etapa': None, 'erro': None, 'feito': None}


@contextlib.contextmanager
def _andamento(etapa: str):
    """Uma coisa grande por vez, com o passo à vista na tela e o motivo se falhar."""
    if mudanca['etapa']:
        raise NaoMudou('Já tem uma mudança em andamento.')
    mudanca.update(etapa=etapa, erro=None, feito=None)
    try:
        yield
    except JaTem:
        raise
    except (NaoMudou, juntar.NaoJuntou, mala.MalaRuim) as e:
        mudanca['erro'] = str(e)
        raise NaoMudou(str(e)) from e
    except httpx.HTTPError as e:
        mudanca['erro'] = _motivo(e)
        raise NaoMudou(_motivo(e)) from e
    except Exception:
        mudanca['erro'] = 'Algo falhou aqui no PC (o motivo está no solis.log). Nada mudou.'
        raise
    finally:
        mudanca['etapa'] = None


def _agora() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


async def _situacao_de_la() -> dict:
    r = await _pedir('GET', '/mudanca')
    try:
        await r.aread()
    finally:
        await r.aclose()
    if r.status_code == 401:
        raise NaoMudou('O servidor não aceitou a senha.')
    if r.status_code != 200:
        raise NaoMudou('O Solis da nuvem é mais antigo do que este. Atualize ele primeiro (é o mesmo comando de instalar).')
    return r.json()


async def _descanso(sim: bool) -> None:
    r = await _pedir('PUT', '/mudanca/descanso', corpo=b'{"sim": true}' if sim else b'{"sim": false}', cabecalhos={'Content-Type': 'application/json'})
    await r.aclose()


async def _levar(arquivo: Path, senha: str | None = None) -> dict:
    endereco, token = alvo()

    async def pedacos():
        with open(arquivo, 'rb') as f:
            while p := await asyncio.to_thread(f.read, 512 * 1024):
                yield p

    r = await _cliente().post(f'{endereco}/mudanca', content=pedacos(), headers={
        'Authorization': f'Bearer {token}', 'Content-Length': str(arquivo.stat().st_size), **({'X-Senha-Da-Copia': senha} if senha else {})})
    if r.status_code != 200:
        with contextlib.suppress(ValueError, AttributeError):
            raise NaoMudou(r.json().get('motivo') or f'O servidor respondeu {r.status_code}.')
        raise NaoMudou(f'O servidor respondeu {r.status_code}.')
    return r.json()


async def _voltar_com(vez: str, prazo: float = 150.0) -> dict:
    """Espera o servidor subir de novo, já com o que chegou."""
    fim = time.monotonic() + prazo
    while time.monotonic() < fim:
        await asyncio.sleep(1.5)
        with contextlib.suppress(httpx.HTTPError, NaoMudou, ValueError):
            if (s := await _situacao_de_la())['vez'] != vez:
                return s
    raise NaoMudou('Tudo chegou, mas o servidor não voltou em 2 minutos. Nada mudou neste PC. Veja se ele está ligado e tente de novo.')


async def mudar(de_novo: bool = False) -> dict:
    """Leva tudo deste PC pra nuvem e passa a morar lá. Qualquer falha antes do fim deixa a casa aqui."""
    if na_nuvem():
        raise NaoMudou('O Solis já mora na nuvem.')
    with _andamento('Conferindo a nuvem'):
        _, token = alvo()
        la = await _situacao_de_la()
        if la['banco'] < len(banco.MIGRACOES):
            raise NaoMudou('O Solis da nuvem é mais antigo do que este. Atualize ele primeiro (é o mesmo comando de instalar).')
        if la.get('chegou') and not de_novo:
            raise JaTem('A nuvem já tem um Solis completo, que saiu deste PC. Levar de novo troca o que está lá pelo que está aqui; '
                        'as conversas, memórias, tarefas e compromissos de lá vêm pra cá antes.')
        # O juntar.py só traz estas quatro coisas. O resto que ele tenha criado pelo celular some na troca: só com ele sabendo.
        some = [f'{n} em {t}' for t in SO_LA if (n := la['linhas'].get(t))]
        if some and not de_novo:
            raise JaTem(f'A nuvem tem coisas que este PC não tem ({", ".join(some)}), e elas seriam trocadas pelas daqui.')
        await _esperar_os_vigias()
        if any(la['linhas'].get(t) for t in ('mensagens', 'memorias', 'tarefas', 'compromissos')):
            mudanca['etapa'] = 'Trazendo o que você já disse pelo celular'
            await juntar.juntar_com_servidor()
        with tempfile.TemporaryDirectory(prefix='mala-', dir=banco.pasta(), ignore_cleanup_errors=True) as tmp:
            mudanca['etapa'] = 'Juntando tudo num arquivo trancado'
            feita = await asyncio.to_thread(mala.fazer, Path(tmp) / 'tudo.mala', token, 'pc')
            mudanca['etapa'] = f'Levando {_tamanho(feita["tamanho"])} pra nuvem'
            await _levar(Path(tmp) / 'tudo.mala')
        mudanca['etapa'] = 'A nuvem está abrindo o que chegou'
        agora = await _voltar_com(la['vez'])
        _bater(feita['linhas'], agora['linhas'])
        # Uma resposta que estava saindo quando a mudança começou.
        with contextlib.suppress(juntar.NaoJuntou):
            await juntar.levar()
        banco.guardar_ajuste('casa', 'nuvem')
        mudanca['feito'] = {'quando': _agora(), **{k: feita[k] for k in ('linhas', 'arquivos', 'fora', 'tamanho', 'nao_abriram')}}
        banco.guardar_ajuste('mudou', mudanca['feito'])
        log.warning('a casa agora é a nuvem: %s', feita['linhas'])
        return mudanca['feito']


def _tamanho(n: int) -> str:
    return f'{max(1, round(n / 1048576))} MB'


def _bater(eram: dict, sao: dict) -> None:
    faltam = {k: n - sao.get(k, 0) for k, n in eram.items() if sao.get(k, 0) < n}
    if faltam:
        raise NaoMudou('A contagem não bateu (' + ', '.join(f'faltam {n} em {k}' for k, n in faltam.items()) + '). O Solis continua neste PC.')


async def morar_la() -> None:
    """Voltar pra nuvem sem levar tudo de novo: vai o que foi dito aqui nesse meio-tempo."""
    if na_nuvem():
        return
    with _andamento('Conferindo a nuvem'):
        if not (await _situacao_de_la()).get('chegou'):
            raise NaoMudou('A nuvem ainda não recebeu o que é deste PC. Use "Levar tudo pra nuvem".')
        await _esperar_os_vigias()
        await juntar.levar()
        await _descanso(False)
        banco.guardar_ajuste('casa', 'nuvem')


async def voltar() -> str:
    """A casa volta pro PC, com tudo que a nuvem tem. Sem a nuvem, com a última cópia que está aqui. Devolve o dia dela."""
    if not na_nuvem():
        raise NaoMudou('O Solis já mora neste PC.')
    with _andamento('Trazendo tudo da nuvem'):
        try:
            ultima = await copiar()
            with contextlib.suppress(httpx.HTTPError, NaoMudou):
                await _descanso(True)
        except (httpx.HTTPError, NaoMudou) as e:
            ultima = banco.ajuste('copia_ultima')
            if not ultima or not Path(ultima['arquivo']).is_file():
                raise NaoMudou(f'{_motivo(e)} E ainda não há uma cópia dela neste PC.') from e
            log.warning('a nuvem não respondeu; voltando com a cópia de %s', ultima['dia'])
        mudanca['etapa'] = 'Abrindo a cópia neste PC'
        await asyncio.to_thread(mala.instalar, Path(ultima['arquivo']), cofre.abrir(ultima['senha']), True)
        banco.apagar_ajuste('casa')
        return ultima['dia']


async def restaurar(de_novo: bool = False) -> dict:
    """A máquina da nuvem sumiu e há outra no lugar (o endereço e a senha dela já estão guardados): a última cópia vai pra ela."""
    with _andamento('Conferindo a nuvem'):
        ultima = banco.ajuste('copia_ultima')
        if not ultima or not Path(ultima['arquivo']).is_file():
            raise NaoMudou('Não há cópia da nuvem neste PC.')
        la = await _situacao_de_la()
        if (la['linhas'].get('mensagens') or la.get('chegou')) and not de_novo:
            raise JaTem('Este servidor já tem conversas. Restaurar troca o que está lá pela cópia.')
        mudanca['etapa'] = f'Levando a cópia de {date.fromisoformat(ultima["dia"]):%d/%m} pra nuvem'
        await _levar(Path(ultima['arquivo']), cofre.abrir(ultima['senha']))
        mudanca['etapa'] = 'A nuvem está abrindo o que chegou'
        _bater(ultima['linhas'], (await _voltar_com(la['vez']))['linhas'])
        banco.guardar_ajuste('casa', 'nuvem')
        mudanca['feito'] = {'quando': _agora(), 'linhas': ultima['linhas'], 'arquivos': 0, 'fora': [], 'tamanho': ultima['tamanho'], 'nao_abriram': 0}
        return mudanca['feito']


async def id_de_la(tabela: str, local: int) -> int | None:
    """O número, na nuvem, de algo que nasceu neste PC (a ata de uma reunião)."""
    l = banco._con().execute('SELECT uid FROM juntados WHERE tabela = ? AND local = ?', (tabela, local)).fetchone()
    r = await _pedir('GET', f'/juntar/aqui/{tabela}/{l[0]}') if l else None
    if r is None:
        return None
    try:
        await r.aread()
        return r.json().get('id') if r.status_code == 200 else None
    finally:
        await r.aclose()


# — No PC: a cópia de todo dia ————————————————————————————————————————————————————————

def pasta_das_copias() -> Path:
    return banco.pasta() / 'copias'


async def copiar() -> dict:
    """Baixa a cópia trancada da nuvem, confere que ela abre inteira e guarda as COPIAS últimas."""
    _, token = alvo()
    pasta = pasta_das_copias()
    pasta.mkdir(parents=True, exist_ok=True)
    arquivo = pasta / f'solis-{date.today().isoformat()}.mala'
    parcial = arquivo.with_suffix('.parcial')
    r = await _pedir('GET', '/copia')
    try:
        if r.status_code != 200:
            raise NaoMudou('O servidor não aceitou a senha.' if r.status_code == 401 else f'O servidor não deu a cópia ({r.status_code}).')
        with open(parcial, 'wb') as f:
            async for pedaco in r.aiter_bytes(512 * 1024):
                await asyncio.to_thread(f.write, pedaco)
        try:
            dentro = await asyncio.to_thread(mala.conferir, parcial, token)
        except mala.MalaRuim as e:
            raise NaoMudou(str(e)) from e
        os.replace(parcial, arquivo)
    finally:
        await r.aclose()
        parcial.unlink(missing_ok=True)
    for velha in sorted(pasta.glob('solis-*.mala'))[:-COPIAS]:
        velha.unlink(missing_ok=True)
    ultima = {'quando': _agora(), 'dia': date.today().isoformat(), 'tamanho': arquivo.stat().st_size, 'arquivo': str(arquivo), 'linhas': dentro['linhas'],
              'senha': cofre.selar(token)}  # a senha do servidor pode mudar; a desta cópia não muda mais
    banco.guardar_ajuste('copia_ultima', ultima)
    log.info('cópia da nuvem guardada: %s (%.1f MB)', arquivo.name, ultima['tamanho'] / 1048576)
    return ultima


async def copiar_todo_dia() -> None:
    while True:
        await asyncio.sleep(60)
        if na_nuvem() and (banco.ajuste('copia_ultima') or {}).get('dia') != date.today().isoformat():
            try:
                await copiar()
            except (NaoMudou, httpx.HTTPError, OSError) as e:
                log.warning('sem a cópia de hoje: %s', _motivo(e) if isinstance(e, httpx.HTTPError) else e)
                await asyncio.sleep(15 * 60)


async def trazer_arquivo(caminho: str) -> Path | None:
    """Um arquivo que o Solis criou na nuvem, baixado pra abrir no programa do PC."""
    r = await _pedir('GET', '/arquivos/baixar', f'caminho={quote(caminho, safe="")}'.encode())
    try:
        if r.status_code != 200:
            return None
        pasta = banco.pasta() / 'trabalho' / 'da-nuvem' / hashlib.sha256(caminho.encode()).hexdigest()[:10]
        pasta.mkdir(parents=True, exist_ok=True)
        destino = pasta / Path(caminho.replace('\\', '/')).name
        with open(destino, 'wb') as f:
            async for pedaco in r.aiter_bytes(512 * 1024):
                await asyncio.to_thread(f.write, pedaco)
        return destino
    finally:
        await r.aclose()


def pra_tela() -> dict:
    copia = banco.ajuste('copia_ultima')
    return {'casa': 'nuvem' if na_nuvem() else 'pc', 'nuvem_fora': estado['fora'] if na_nuvem() else None,
            'mudanca': {**mudanca, 'feito': mudanca['feito'] or banco.ajuste('mudou')},
            'copia': {k: v for k, v in copia.items() if k in ('quando', 'dia', 'tamanho')} if copia else None,
            'pasta_das_copias': str(pasta_das_copias())}
