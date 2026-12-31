"""O PC como corpo do servidor (26/11/2026): o cérebro na nuvem usa o PC ligado.

O Solis do celular pensa no servidor, mas a tela, os arquivos e o terminal são
do PC. Quando o PC está ligado (e o Matheus deixou, em Configurações → Servidor),
ele mesmo liga pro servidor — por um WebSocket de saída, com a senha do servidor:
nada no PC fica aberto pra internet. Daí o cérebro do servidor ganha as
ferramentas do PC, com os mesmos nomes de sempre, e quem executa é o PC.

A aprovação acontece onde o Matheus está: o cartão aparece na conversa do
servidor (no celular), como qualquer outro; o PC executa o que já veio aprovado,
e anota no registro de ações dele, como sempre. O próprio PC ainda manda no que
oferece: só as pastas autorizadas, a tela só com o Controle da tela ligado, e
nada disso sem a chave "Deixar o servidor usar este PC".

Vão o terminal, os arquivos das pastas autorizadas e a tela inteira: ler, e
clicar, digitar, teclas, rolar e mover (26/11/2026). Pras ações na tela, o cartão
mostra o print do lugar e o programa, como no PC: o servidor pede a prévia ao PC
(PREVIA) antes de mostrar o cartão, e só depois do sim o PC faz.

Protocolo (JSON):
  PC → servidor  {"tipo": "ola", "pc": nome, "terminal": bool, "tela": bool, "arquivos": bool}
  servidor → PC  {"tipo": "pedido", "id", "ferramenta", "entrada"}
  PC → servidor  {"tipo": "resposta", "id", "saida", "ok"}
  servidor → PC  {"tipo": "aviso", "titulo", "texto", "tag"}  (com a casa na nuvem, casa.py)
  os dois        {"tipo": "pulso"}  (a cada PULSO s, pra o túnel não derrubar a ligação parada)
"""
import asyncio
import json
import logging
import os
import platform
import time
import uuid

from . import banco, cofre

log = logging.getLogger('solis.corpo_remoto')

PULSO = 25            # segundos entre um pulso e outro
PRAZO_PADRAO = 60.0   # segundos esperando o PC responder um pedido
# Sem nada do PC por isso, ele foi embora (dormiu sem fechar a ligação): o
# servidor só via a queda quando a rede desistia, e achava o PC dormindo ligado.
SILENCIO_MAX = PULSO * 2 + 10
# No PC: o relógio pulou mais que isso entre duas olhadas = o PC dormiu e acordou;
# religa na hora em vez de esperar o próximo pulso falhar.
OLHADA = 2.0
DORMIU_S = 10.0
TELA_LER = 'mcp__solis__tela_ler'
# Só estas viajam (o PC recusa o resto, mesmo que o servidor peça).
TERMINAL = 'PowerShell'
ARQUIVOS = {'mcp__solis__listar_pasta', 'mcp__solis__buscar_arquivos', 'mcp__solis__ler_arquivo'}
# Agir na tela: o cartão (no celular) mostra antes o print e o programa, que vêm
# do PC por PREVIA; aprovado, o PC faz e devolve a tela de depois.
TELA_ACOES = {f'mcp__solis__tela_{a}' for a in ('clicar', 'digitar', 'tecla', 'rolar', 'mover')}
PREVIA = 'tela_previa'
DE_LONGE = {TERMINAL, TELA_LER, PREVIA} | ARQUIVOS | TELA_ACOES


class PcFora(Exception):
    """O PC não está ligado no servidor (ou caiu no meio do pedido)."""


# — No servidor ———————————————————————————————————————————————————————————————

class _Ligacao:
    def __init__(self, ws, capacidades: dict):
        self.ws, self.capacidades = ws, capacidades
        self.pendentes: dict[str, asyncio.Future] = {}


_pc: _Ligacao | None = None


def conectado() -> dict | None:
    """As capacidades do PC ligado agora, ou None. Ligado só pra receber os avisos (_liga) não conta: ele não deixou usar o PC."""
    if _pc is None or not any(_pc.capacidades.get(k) for k in ('terminal', 'tela', 'arquivos')):
        return None
    return {k: v for k, v in _pc.capacidades.items() if k != 'avisos'}


async def acordar_se_dormindo() -> None:
    """O PC dormindo e o servidor sabendo acordá-lo (acordar.py): liga e espera
    ele voltar. PcFora com o motivo se não deu; nada se ele já está ligado."""
    if _pc is not None:
        return
    from . import acordar
    if not acordar.do_pc():
        raise PcFora('o PC não está ligado no servidor')
    try:
        await acordar.ligar()
    except acordar.NaoAcorda as e:
        raise PcFora(str(e)) from e


async def chamar(ferramenta: str, entrada: dict, prazo: float = PRAZO_PADRAO) -> tuple[str, bool]:
    """Pede ao PC; (saida, ok). PcFora se ele não está (e não deu pra acordá-lo),
    não responde ou caiu."""
    await acordar_se_dormindo()
    ligacao = _pc
    if ligacao is None:
        raise PcFora('o PC não está ligado no servidor')
    id_ = uuid.uuid4().hex[:12]
    futuro = asyncio.get_running_loop().create_future()
    ligacao.pendentes[id_] = futuro
    try:
        await ligacao.ws.send_json({'tipo': 'pedido', 'id': id_, 'ferramenta': ferramenta, 'entrada': entrada})
        resposta = await asyncio.wait_for(futuro, prazo)
    except asyncio.TimeoutError as e:
        raise PcFora(f'o PC não respondeu em {prazo:.0f} s') from e
    finally:
        ligacao.pendentes.pop(id_, None)
    return str(resposta.get('saida') or ''), bool(resposta.get('ok'))


async def avisar_no_pc(titulo: str, texto: str, tag: str) -> bool:
    """O aviso da nuvem aparece no Windows, se o PC está ligado e mora nela."""
    ligacao = _pc
    if ligacao is None or not ligacao.capacidades.get('avisos'):
        return False
    try:
        await ligacao.ws.send_json({'tipo': 'aviso', 'titulo': titulo, 'texto': texto, 'tag': tag})
    except Exception:  # noqa: BLE001 — caiu agora: os outros caminhos seguem
        return False
    return True


async def _avisar_aqui(msg: dict) -> None:
    from . import avisos
    if avisos.NO_WINDOWS:
        await avisos._windows(str(msg.get('titulo') or 'Solis'), str(msg.get('texto') or ''), str(msg.get('tag') or 'nuvem'))


async def previa(acao: str, entrada: dict) -> dict:
    """Pro cartão de uma ação na tela do PC: {programa: [processo, janela], imagem}."""
    saida, ok = await chamar(PREVIA, {'acao': acao, 'entrada': entrada}, prazo=20)
    if not ok:
        raise PcFora(saida)
    return json.loads(saida)


async def atender(ws) -> None:
    """A rota /corpo do servidor: o PC liga aqui (já passou pela senha, nuvem.Porteiro)."""
    global _pc
    await ws.accept()
    try:
        ola = await asyncio.wait_for(ws.receive_json(), 15)
    except Exception:  # noqa: BLE001 — não se apresentou: fora
        await ws.close(code=1008)
        return
    if ola.get('tipo') != 'ola':
        await ws.close(code=1008)
        return
    capacidades = {k: bool(ola.get(k)) for k in ('terminal', 'tela', 'arquivos')}
    capacidades['pc'] = str(ola.get('pc') or 'PC')[:60]
    capacidades['avisos'] = bool(ola.get('avisos'))
    if isinstance(ola.get('acordar'), dict):  # a placa que acorda (acordar.py): vale quando ele dormir
        from . import acordar
        acordar.guardar_pc(capacidades['pc'], ola['acordar'], capacidades)
    anterior, _pc = _pc, _Ligacao(ws, capacidades)
    minha = _pc
    if anterior is not None:
        _falhar_pendentes(anterior, 'o PC ligou de novo')
        try:
            await anterior.ws.close()
        except Exception:  # noqa: BLE001
            pass
    log.info('corpo: %s ligado (%s)', capacidades['pc'], ', '.join(k for k, v in capacidades.items() if v is True) or 'nada')
    try:
        while True:
            msg = await asyncio.wait_for(ws.receive_json(), SILENCIO_MAX)
            if msg.get('tipo') == 'resposta':
                futuro = minha.pendentes.get(str(msg.get('id')))
                if futuro:
                    _entregar(futuro, resultado=msg)
            elif msg.get('tipo') == 'pulso':
                await ws.send_json({'tipo': 'pulso'})
            elif msg.get('tipo') == 'ola':  # o PC mudou o que oferece (ligou a tela...)
                minha.capacidades.update({k: bool(msg.get(k)) for k in ('terminal', 'tela', 'arquivos')})
    except Exception:  # noqa: BLE001 — caiu (WebSocketDisconnect e afins), ou calou (dormiu)
        pass
    finally:
        if _pc is minha:
            _pc = None
            log.info('corpo: %s desligou', capacidades['pc'])
        _falhar_pendentes(minha, 'o PC desligou no meio')


def _entregar(futuro: asyncio.Future, resultado=None, erro: Exception | None = None) -> None:
    """Resolve o pedido no laço de quem esperou (seguro mesmo vindo de outro laço)."""
    def agora():
        if not futuro.done():
            futuro.set_exception(erro) if erro else futuro.set_result(resultado)
    futuro.get_loop().call_soon_threadsafe(agora)


def _falhar_pendentes(ligacao: _Ligacao, motivo: str) -> None:
    for futuro in list(ligacao.pendentes.values()):
        _entregar(futuro, erro=PcFora(motivo))


# — No PC ——————————————————————————————————————————————————————————————————————

def deixa() -> bool:
    """O Matheus deixou o servidor usar este PC (Configurações → Servidor)."""
    return bool(banco.ajuste('servidor_usa_pc'))


def _liga() -> bool:
    """O PC fica ligado no servidor se ele deixou usar este PC, ou com a casa na nuvem: aí é por onde os avisos chegam."""
    from . import casa
    return deixa() or casa.na_nuvem()


def capacidades() -> dict:
    from . import pc, tela
    if not deixa():  # só pra receber os avisos
        return {'tipo': 'ola', 'pc': platform.node() or 'PC', 'terminal': False, 'tela': False, 'arquivos': False}
    return {'tipo': 'ola', 'pc': platform.node() or 'PC',
            'terminal': os.name == 'nt' and os.environ.get('SOLIS_CORPO_TERMINAL', '1') != '0',
            'tela': os.name == 'nt' and tela.ligada(), 'arquivos': pc.disponivel()}


async def ola() -> dict:
    """O que o PC diz ao ligar no servidor: o que oferece e a placa que acorda
    (acordar.py; lida pelo PowerShell, fora do laço)."""
    from . import acordar
    from . import avisos, casa
    placa = await asyncio.to_thread(acordar.minha_placa)
    return {**capacidades(), 'avisos': avisos.NO_WINDOWS and casa.na_nuvem(), **({'acordar': placa} if placa else {})}


async def executar(ferramenta: str, entrada: dict) -> tuple[str, bool]:
    """O que o servidor pediu (já aprovado lá), aqui no PC, com as regras do PC."""
    from . import agente, corpo, pc, tela
    if not deixa():
        return 'O usuário não deixou o servidor usar este PC.', False
    if ferramenta not in DE_LONGE:
        return f'O PC não faz isso pelo servidor: {ferramenta}.', False
    cap = capacidades()
    if ferramenta == TERMINAL:
        if not cap['terminal']:
            return 'O terminal está desligado neste PC.', False
        comando = str(entrada.get('command') or '').strip()
        if not comando:
            return 'Faltou o comando.', False
        saida, ok = await corpo._rodar_comando(comando, str(agente._pasta_trabalho()))
        banco.registrar_acao(None, ferramenta, entrada, ('pelo servidor: ' + saida)[:500], ok)
        return saida, ok
    if ferramenta == PREVIA or ferramenta in TELA_ACOES:
        if not cap['tela']:
            return 'O Controle da tela está desligado neste PC.', False
        if ferramenta == PREVIA:
            acao, e = str(entrada.get('acao') or ''), entrada.get('entrada') or {}
            programa = await asyncio.to_thread(tela.programa_alvo, acao, e)
            imagem = await asyncio.to_thread(tela.imagem_do_cartao, acao, e)
            return json.dumps({'programa': list(programa), 'imagem': imagem}), True
        # A ação, já aprovada no celular: faz, espera a tela assentar e devolve a de depois.
        acao = ferramenta.removeprefix('mcp__solis__')
        try:
            await asyncio.to_thread(corpo._agir_na_tela, acao, entrada)
        except tela.TelaRecusada as e:
            banco.registrar_acao(None, ferramenta, entrada, f'pelo servidor: recusado ({e})', False)
            return f'Não fiz: {e}.', False
        banco.registrar_acao(None, ferramenta, entrada, 'pelo servidor: ' + tela.resumo(acao, entrada), True)
        await asyncio.sleep(tela.DEPOIS_S)
        try:
            return await corpo.texto_da_tela(), True
        except Exception as e:  # noqa: BLE001 — fez, mas não leu a tela de depois
            return f'Feito, mas não consegui ler a tela de depois: {e}', True
    if ferramenta == TELA_LER:
        if not cap['tela']:
            return 'O Controle da tela está desligado neste PC.', False
        try:
            tela.escolher_tela(entrada.get('tela'))
            return await corpo.texto_da_tela(), True
        except Exception as e:  # noqa: BLE001 — o OCR não leu: o cérebro fica sabendo
            return f'Não consegui ler a tela do PC: {e}', False
    if not cap['arquivos']:
        return 'Nenhuma pasta do PC está liberada pro Solis.', False
    # pc.rodar recusa o que está fora das pastas autorizadas e registra a ação.
    return await asyncio.to_thread(pc.rodar, ferramenta.removeprefix('mcp__solis__'), entrada, None)


def _endereco_ws() -> tuple[str, str] | None:
    s = banco.ajuste('servidor') or {}
    endereco, token = s.get('endereco') or '', cofre.abrir(s.get('token'))
    if not endereco or not token or token == cofre.ILEGIVEL:
        return None
    return endereco.replace('https://', 'wss://', 1).replace('http://', 'ws://', 1) + '/corpo', token


estado = {'ligado': False, 'erro': None}  # o que a tela do PC mostra


async def manter() -> None:
    """O laço do PC: enquanto o Matheus deixar e houver servidor, fica ligado nele;
    caiu, liga de novo (esperando mais a cada falha, até um minuto)."""
    import websockets
    espera = 2.0
    while True:
        alvo = _endereco_ws() if _liga() else None
        if alvo is None:
            estado.update(ligado=False, erro=None)
            await asyncio.sleep(10)
            continue
        url, token = alvo
        try:
            async with websockets.connect(url, additional_headers={'Authorization': f'Bearer {token}'},
                                          open_timeout=15, ping_interval=None, max_size=8 * 2**20) as ws:
                await ws.send(json.dumps(await ola()))
                estado.update(ligado=True, erro=None)
                espera = 2.0
                log.info('corpo: ligado no servidor %s', url)
                await _servir(ws)
        except asyncio.CancelledError:
            raise
        except Exception as e:  # noqa: BLE001 — rede, senha, servidor fora: tenta de novo
            erro = getattr(e, 'status_code', None) or getattr(getattr(e, 'response', None), 'status_code', None)
            estado.update(ligado=False, erro='o servidor não aceitou a senha' if erro in (401, 403) else type(e).__name__)
            log.info('corpo: sem o servidor (%s); de novo em %.0f s', estado['erro'], espera)
        await asyncio.sleep(espera)
        espera = min(60.0, espera * 2)


async def _servir(ws) -> None:
    """Atende os pedidos até a ligação cair (ou o Matheus tirar a chave)."""
    async def pulsar():
        ultimo = ultimo_pulso = time.time()
        while True:
            await asyncio.sleep(OLHADA)
            agora = time.time()
            if agora - ultimo > DORMIU_S:
                # O PC dormiu e acordou: a ligação de antes morreu (o servidor já
                # desistiu dela). Religa já: quem acordou o PC está esperando.
                log.info('corpo: o PC acordou (%.0f s parado); religando', agora - ultimo)
                await ws.close()
                return
            ultimo = agora
            if agora - ultimo_pulso < PULSO:
                continue
            ultimo_pulso = agora
            if not _liga():
                await ws.close()
                return
            await ws.send(json.dumps({'tipo': 'pulso'}))

    async def atender_um(msg: dict):
        try:
            saida, ok = await executar(str(msg.get('ferramenta')), msg.get('entrada') or {})
        except Exception as e:  # noqa: BLE001 — nunca derruba a ligação
            log.exception('corpo: o pedido do servidor falhou')
            saida, ok = f'O PC não conseguiu: {e}', False
        await ws.send(json.dumps({'tipo': 'resposta', 'id': msg.get('id'), 'saida': saida, 'ok': ok}))

    batimento = asyncio.create_task(pulsar())
    tarefas: set[asyncio.Task] = set()
    try:
        async for bruto in ws:
            msg = json.loads(bruto)
            if msg.get('tipo') == 'aviso':
                t = asyncio.create_task(_avisar_aqui(msg))
                tarefas.add(t)
                t.add_done_callback(tarefas.discard)
            elif msg.get('tipo') == 'pedido':
                t = asyncio.create_task(atender_um(msg))
                tarefas.add(t)
                t.add_done_callback(tarefas.discard)
    finally:
        batimento.cancel()
        estado['ligado'] = False
