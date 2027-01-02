"""Servidor local do Solis.

Roda em 127.0.0.1 e só ali — é local-first, nada escuta na rede. O front fala
com ele por HTTP tanto no `npm run dev` quanto dentro do Tauri.

    npm run backend        # a partir da raiz do app
"""
import asyncio
import contextlib
import json
import logging
import os
import mimetypes
import re
import subprocess
import time
import uuid
from urllib.parse import parse_qs
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Literal
from contextlib import asynccontextmanager
from logging.handlers import RotatingFileHandler

import httpx
from fastapi import BackgroundTasks, FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from starlette.background import BackgroundTask
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from collections import deque

import numpy as np

from . import agentes, apis, assuntos, ativacao, automacoes, avisos, bases, diario, ligacao, quedas, banco, busca, caderno, canal, casa, catalogo, cerebros, cofre, conhecimento, consumo, corpo_remoto, estilos, fala, jeito, juntar, licoes, lugar, mesa, mala, memoria, microfone, notas, nuvem, ocr, oficina, ollama, palavra, pc, personalidades, pessoa, planos, psia, push, raiox, rapidas, registro_voz, regras, repeticao, repetidos, resumo, roteador, selos, telegram, trabalhando, transcricao, treino, voz, whatsapp
from .etapas import Etapas

log = logging.getLogger('solis.main')


def _ligar_log() -> None:
    """O log do Solis no terminal do servidor e num arquivo ao lado do banco
    (solis.log): as etapas de cada resposta, com os tempos, ficam guardadas pra
    flagrar a próxima demora mesmo com o terminal fechado. Sem isto o uvicorn
    só mostra os avisos — os INFO do Solis sumiam."""
    raiz = logging.getLogger('solis')
    if raiz.handlers:
        return
    formato = logging.Formatter('%(asctime)s %(name)s %(message)s', '%H:%M:%S')
    arquivo = banco.caminho_padrao().parent / 'solis.log'
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    saidas: list[logging.Handler] = [
        RotatingFileHandler(arquivo, maxBytes=1_000_000, backupCount=3, encoding='utf-8')]
    # No app instalado (SOLIS_APP=1, src-tauri/src/lib.rs) não há terminal: a
    # saída do servidor vai pro servidor.log, que guarda só os erros de subida.
    if os.environ.get('SOLIS_APP') != '1':
        saidas.insert(0, logging.StreamHandler())
    for saida in saidas:
        saida.setFormatter(formato)
        raiz.addHandler(saida)
    raiz.setLevel(logging.INFO)
    raiz.propagate = False


async def _nada() -> None:
    return None


@asynccontextmanager
async def _vida(_app):
    # Na subida do servidor, e não na importação: os testes importam o app sem
    # subir, e não podem escrever log no %APPDATA% de verdade.
    _ligar_log()
    # Como servidor, sem token forte não sobe (nuvem.py).
    nuvem.conferir_na_subida()
    servidor = nuvem.ligado()
    # Começa a indexar o que estiver pendente — inclusive refazer todos os
    # vetores, se o modelo de embeddings mudou (busca.conferir_modelo).
    # Com a casa na nuvem (casa.py), os vigias param aqui e rodam lá: senão tudo sairia em dobro.
    aqui = casa.enquanto_aqui
    indexacao = asyncio.create_task(aqui(busca.indexar_se_livre))
    # E a ler as páginas escaneadas que ficaram na fila quando o servidor caiu
    # (o OCR é o do Windows: como servidor, no Linux, não tem).
    leitura = asyncio.create_task(_nada() if servidor else aqui(ocr.ler_se_livre))
    # E a vigiar a Agenda e as Tarefas: o aviso do Windows na hora.
    vigia = asyncio.create_task(aqui(avisos.vigiar))
    # E a contar se ele mesmo caiu (quedas.py), e o resumo do dia (diario.py).
    sinal = asyncio.create_task(aqui(quedas.vigiar))
    do_dia = asyncio.create_task(aqui(diario.vigiar))
    # E os sites do Matheus (vigia.py): avisa quando um cai.
    from . import vigia as vigia_sites
    sites = asyncio.create_task(aqui(vigia_sites.vigiar))
    # As notas laterais (notas.py): o checador em código.
    observacoes = asyncio.create_task(aqui(notas.vigiar))
    # E o Atlas (pesquisador.py): as novidades de IA, toda segunda.
    from . import pesquisador
    atlas = asyncio.create_task(aqui(pesquisador.vigiar))
    # O que a PSIA nota (padroes.py): lê uma vez por dia, com o modelo do PC ou uma IA em que ele confia, quando ele está quieto.
    from . import padroes
    leitura_dela = asyncio.create_task(aqui(padroes.vigiar))
    # E a aprender o que ficou sem cérebro na hora (memoria.FILA).
    fila_dela = asyncio.create_task(aqui(lambda: memoria.vigiar_fila(_modelo_de_fundo)))
    # O Ollama, se estiver instalado e parado: o local responde a voz primeiro.
    # Como servidor, não: o cérebro na nuvem não roda modelo local.
    ligando = asyncio.create_task(_nada() if servidor else aqui(ollama.ligar_se_parado))
    # No PC: ligado no servidor como corpo dele, se o Matheus deixou (corpo_remoto.py).
    corpo_de_longe = asyncio.create_task(_nada() if servidor else corpo_remoto.manter())
    # E as tarefas agendadas: o pedido ao Claude na hora marcada.
    relogio = asyncio.create_task(aqui(_vigiar_agendadas))
    automacoes.pedir = _pedir_da_automacao
    das_automacoes = asyncio.create_task(aqui(automacoes.vigiar))
    # As entregas dos projetos (entregas.py): o que parou no meio volta sozinho. E a cópia de fora, no GitHub (github.py).
    from . import entregas, github
    das_entregas = asyncio.create_task(aqui(entregas.vigiar))
    # E o trabalho de um agente no fundo que parou no meio (missoes.py).
    from . import missoes
    das_missoes = asyncio.create_task(aqui(missoes.vigiar))
    # O Argos (provas.py): a fila das provas dos modelos, só quando nenhuma resposta dele está saindo.
    from . import provas
    provas.ocupado = lambda: bool(_tarefas)
    das_provas = asyncio.create_task(aqui(provas.vigiar))
    # O Telegram (telegram.py): o que ele manda do celular. Só onde o Solis mora: dois perguntando ao mesmo robô, o Telegram recusa.
    telegram.conversar, telegram.guardar_arquivo, telegram.parar = _pelo_telegram, _guardar_anexo, _parar_daqui
    telegram.transcrever = transcricao.apertar_pra_falar
    do_telegram = asyncio.create_task(aqui(telegram.vigiar))
    de_fora = asyncio.create_task(aqui(github.vigiar))
    # A nuvem caiu: no servidor, a batida pra fora; no PC, a olhada nela (batimento.py). E os servidores MCP que vieram na mudança.
    from . import batimento, servidores_mcp
    pulso = asyncio.create_task(batimento.vigiar() if servidor else batimento.olhar_sempre())
    dos_mcp = asyncio.create_task(asyncio.to_thread(servidores_mcp.chegar))
    # E a tirar o Whisper da memória quando ninguém fala há um tempo.
    ouvido = asyncio.create_task(voz.vigiar())
    boca = asyncio.create_task(fala.vigiar())
    # As frases da narração, gravadas já: a primeira vez não espera a voz gerar.
    frases = asyncio.create_task(fala.gravar_frases())
    # No PC com a casa na nuvem: a cópia de todo dia. No servidor, o ouvido sempre pronto (se a máquina tem folga).
    copias = asyncio.create_task(_nada() if servidor else casa.copiar_todo_dia())
    casa.limpar()
    ouvido_pronto = asyncio.create_task(asyncio.to_thread(transcricao.ficar_pronto) if servidor else _nada())
    # A memória da tela (memoria_tela.py): o último minuto, só na RAM, se ligada.
    from . import memoria_tela
    olhos_tela = asyncio.create_task(_nada() if servidor else memoria_tela.vigiar())
    yield
    if not casa.na_nuvem():
        quedas.desligando()
    copias.cancel()
    ouvido_pronto.cancel()
    sinal.cancel()
    do_dia.cancel()
    olhos_tela.cancel()
    boca.cancel()
    frases.cancel()
    indexacao.cancel()
    leitura.cancel()
    vigia.cancel()
    sites.cancel()
    observacoes.cancel()
    atlas.cancel()
    leitura_dela.cancel()
    fila_dela.cancel()
    relogio.cancel()
    das_automacoes.cancel()
    das_entregas.cancel()
    das_missoes.cancel()
    das_provas.cancel()
    do_telegram.cancel()
    de_fora.cancel()
    pulso.cancel()
    dos_mcp.cancel()
    ligando.cancel()
    corpo_de_longe.cancel()
    ouvido.cancel()
    # As sessões prontas da leitora ao vivo (leitora.py) fecham junto.
    from . import leitora
    await leitora.fechar_tudo()
    # O navegador do Claude (e a janela dele) fecha junto com o servidor.
    from . import navegador
    await asyncio.to_thread(navegador.parar)


app = FastAPI(title='Solis', lifespan=_vida)

# Com a casa na nuvem, o pedido da tela segue pra lá (casa.py). Primeiro = por dentro: o CORS responde a tela do PC.
app.add_middleware(casa.Ponte)
# As origens de onde o front é servido: o Vite em dev, e o WebView do Tauri
# (tauri://localhost no macOS/Linux, http://tauri.localhost no Windows).
app.add_middleware(
    CORSMiddleware,
    allow_origins=['http://localhost:1420', 'tauri://localhost', 'http://tauri.localhost'],
    allow_methods=['GET', 'POST', 'PUT', 'PATCH', 'DELETE'],
    allow_headers=['*'],
    expose_headers=['X-Solis-Nuvem'],  # é como a tela sabe que quem não respondeu foi a nuvem
)
# Como servidor (SOLIS_SERVIDOR=1, nuvem.py), todo pedido precisa do token. No PC
# não faz nada. Por último = por fora: confere antes de tudo.
app.add_middleware(nuvem.Porteiro)


@app.get('/saude')
async def saude():
    return {'ok': True}


# — Como servidor: entrar pelo navegador (o celular) — nuvem.py ———————————————————

def _so_servidor() -> JSONResponse | None:
    return None if nuvem.ligado() else JSONResponse({'detail': 'Not Found'}, status_code=404)


@app.get('/entrar', include_in_schema=False)
async def pagina_entrar():
    return _so_servidor() or HTMLResponse(nuvem.pagina_entrar())


@app.post('/entrar', include_in_schema=False)
async def entrar(request: Request):
    if fora := _so_servidor():
        return fora
    dado = parse_qs((await request.body()).decode('utf-8', 'replace')).get('token', [''])[0].strip()
    if not nuvem.confere(dado):
        log.warning('entrar: senha errada')
        return HTMLResponse(nuvem.pagina_entrar(errou=True), status_code=401)
    resposta = RedirectResponse('/', status_code=303)
    resposta.set_cookie(nuvem.COOKIE, dado, max_age=nuvem.COOKIE_DURA, httponly=True, samesite='lax',
                        secure=nuvem.https(request.headers, request.url.scheme))
    return resposta


@app.post('/sair', include_in_schema=False)
async def sair():
    if fora := _so_servidor():
        return fora
    resposta = RedirectResponse('/entrar', status_code=303)
    resposta.delete_cookie(nuvem.COOKIE)
    return resposta


# — Avisos no celular: o Web Push do navegador (push.py) ————————————————————————

@app.get('/avisos/push')
async def push_estado():
    """A chave pública do servidor (pro navegador se inscrever) e os aparelhos ligados."""
    return {'chave': push.chave_publica(), 'aparelhos': [push.publica(i) for i in push.inscricoes()]}


class InscricaoPush(BaseModel):
    endpoint: str
    keys: dict[str, str]


@app.post('/avisos/push')
async def push_inscrever(corpo: InscricaoPush, request: Request):
    try:
        aparelho = push.inscrever(corpo.model_dump(), request.headers.get('user-agent', ''))
    except push.InscricaoInvalida as e:
        return JSONResponse({'erro': 'inscricao_invalida', 'motivo': str(e)}, status_code=400)
    return {'aparelho': aparelho}


class QualAparelho(BaseModel):
    quem: str  # o id da lista, ou o endpoint (o próprio aparelho se desligando)


@app.post('/avisos/push/remover')
async def push_remover(corpo: QualAparelho):
    if not push.remover(corpo.quem):
        return JSONResponse({'erro': 'aparelho_inexistente'}, status_code=404)
    return {'ok': True}


# — Juntar o PC e o servidor (juntar.py) ————————————————————————————————————————

@app.get('/juntar')
async def juntar_exportar(privado: int = 1):
    """O que pode viajar deste Solis. Como servidor, com a senha. `?privado=0`: quem pede não está numa conexão cifrada."""
    return await asyncio.to_thread(juntar.exportar, bool(privado))


@app.post('/juntar')
async def juntar_importar(request: Request):
    try:
        return await asyncio.to_thread(juntar.importar, await request.json())
    except (juntar.PacoteInvalido, ValueError, KeyError, TypeError) as e:
        return JSONResponse({'erro': 'pacote_invalido', 'motivo': str(e)}, status_code=400)


@app.get('/juntar/aqui/{tabela}/{uid}')
async def juntar_aqui(tabela: str, uid: str):
    """O número que uma linha que veio do PC ganhou aqui."""
    with banco._con() as c:
        local = juntar._local_de(c, tabela, uid)
    return {'id': local} if local else JSONResponse({'erro': 'nao_achado'}, status_code=404)


# — Morar na nuvem (casa.py, mala.py) ———————————————————————————————————————————————

@app.get('/mudanca')
async def antes_da_mudanca():
    return _so_servidor() or await asyncio.to_thread(casa.situacao)


@app.post('/mudanca')
async def receber_a_mudanca(request: Request):
    """A mala inteira no corpo. Este Solis passa a ser o dela e reinicia. `X-Senha-Da-Copia`: a de antes, se a cópia é de
    um servidor com outra senha."""
    return _so_servidor() or await casa.receber(request, request.headers.get('x-senha-da-copia'))


class Descanso(BaseModel):
    sim: bool


@app.put('/mudanca/descanso')
async def descanso(corpo: Descanso):
    """A casa voltou pro PC (ou voltou pra cá): os vigias daqui param (ou voltam)."""
    if fora := _so_servidor():
        return fora
    casa.descansar(corpo.sim)
    return {'ok': True}


@app.get('/copia')
async def dar_a_copia():
    """O Solis inteiro, trancado com a senha do servidor."""
    if fora := _so_servidor():
        return fora
    try:
        return await casa.dar_copia()
    except OSError as e:
        return JSONResponse({'erro': 'sem_espaco', 'motivo': f'O servidor não conseguiu fazer a cópia ({e.strerror}).'}, status_code=507)


class Mudar(BaseModel):
    de_novo: bool = False


async def _da_casa(fazer):
    """Uma ação da casa, com o motivo em palavras se não deu."""
    try:
        await fazer
    except casa.JaTem as e:
        return JSONResponse({'erro': 'ja_tem', 'motivo': str(e)}, status_code=409)
    except (casa.NaoMudou, juntar.NaoJuntou) as e:
        return JSONResponse({'erro': 'nao_deu', 'motivo': str(e)}, status_code=409)
    except httpx.HTTPError as e:
        return JSONResponse({'erro': 'nao_deu', 'motivo': casa._motivo(e)}, status_code=503)
    return await _com_o_acordar(_servidor_com_o_pc())


@app.post('/servidor/mudar')
async def mudar_pra_nuvem(corpo: Mudar):
    return _so_no_pc() or await _da_casa(casa.mudar(corpo.de_novo))


@app.post('/servidor/morar-la')
async def voltar_pra_nuvem():
    return _so_no_pc() or await _da_casa(casa.morar_la())


@app.post('/servidor/voltar')
async def voltar_pro_pc():
    """A casa volta pro PC. Deu certo: o servidor do PC reinicia (o app liga ele de novo)."""
    r = _so_no_pc() or await _da_casa(casa.voltar())
    if r.__class__ is dict:
        return JSONResponse(r, background=BackgroundTask(casa._recomecar))
    return r


@app.post('/servidor/restaurar')
async def restaurar_na_nuvem(corpo: Mudar):
    return _so_no_pc() or await _da_casa(casa.restaurar(corpo.de_novo))


@app.post('/servidor/copiar')
async def copiar_a_nuvem():
    return _so_no_pc() or await _da_casa(casa.copiar())


def _so_no_pc() -> JSONResponse | None:
    return JSONResponse({'detail': 'Not Found'}, status_code=404) if nuvem.ligado() else None


class ServidorDoPC(BaseModel):
    endereco: str
    token: str | None = None  # vazio: mantém a senha guardada
    # Deixar o servidor usar este PC (corpo_remoto.py): None mantém como estava.
    usa_pc: bool | None = None


def _servidor_com_o_pc() -> dict:
    return {**juntar.servidor(), 'usa_pc': corpo_remoto.deixa(), 'pc_ligado': corpo_remoto.estado['ligado'],
            'pc_erro': corpo_remoto.estado['erro'], **casa.pra_tela()}


async def _com_o_acordar(dados: dict) -> dict:
    """No PC: a placa que acorda (acordar.py) e a senha do despertador (só abre a
    rota dele; sai da senha do servidor guardada aqui)."""
    from . import acordar
    placa = await asyncio.to_thread(acordar.minha_placa)
    dados['acordar'] = ({k: placa.get(k) for k in ('placa', 'cabo', 'magico')} if placa else None)
    s = banco.ajuste('servidor') or {}
    token = cofre.abrir(s.get('token')) if s.get('token') else None
    dados['despertador'] = ({'endereco': s.get('endereco'), 'token': nuvem.token_do_despertador(token)}
                           if s.get('endereco') and token and token != cofre.ILEGIVEL else None)
    return dados


@app.get('/servidor')
async def servidor_do_pc():
    """No PC: o servidor (o cérebro na nuvem) com que este Solis se junta, e se
    ele pode usar este PC (o corpo de longe), e como o servidor o liga pela rede."""
    return await _com_o_acordar(_servidor_com_o_pc())


@app.put('/servidor')
async def guardar_servidor_do_pc(corpo: ServidorDoPC):
    juntar.guardar_servidor(corpo.endereco, corpo.token)
    if corpo.usa_pc is not None:
        banco.guardar_ajuste('servidor_usa_pc', corpo.usa_pc)
    return await _com_o_acordar(_servidor_com_o_pc())


# — Ligar o PC pela rede (acordar.py) ——————————————————————————————————————————

@app.get('/despertador/espera')
async def despertador_espera(nome: str = 'despertador', feito: str | None = None):
    """Como servidor: o despertador da rede de casa (despertador.py) pergunta e
    espera até 25 s; volta o pedido de acordar o PC ({id, mac, broadcast}) ou nada.
    Abre com a senha do despertador (nuvem.token_do_despertador)."""
    if not nuvem.ligado():
        return JSONResponse({'detail': 'Not Found'}, status_code=404)
    from . import acordar
    return {'acordar': await acordar.esperar_pedido(nome, feito)}


@app.post('/corpo/ligar')
async def ligar_o_pc():
    """Como servidor: liga o PC pela rede e espera ele voltar (o botão, e os testes)."""
    if not nuvem.ligado():
        return JSONResponse({'detail': 'Not Found'}, status_code=404)
    from . import acordar
    try:
        return {'ok': True, 'texto': await acordar.ligar(forcar=True)}
    except acordar.NaoAcorda as e:
        return JSONResponse({'ok': False, 'erro': 'nao_acordou', 'motivo': str(e)}, status_code=503)


# — O PC como corpo do servidor (corpo_remoto.py) ——————————————————————————————

@app.websocket('/corpo')
async def corpo_do_pc(ws: WebSocket):
    """Como servidor: o PC liga aqui (com a senha) e vira o corpo."""
    if not nuvem.ligado():
        await ws.close(code=1008)
        return
    await corpo_remoto.atender(ws)


@app.get('/corpo/pc')
async def pc_do_servidor():
    """Como servidor: o PC está ligado aqui? E o que ele oferece, e se dá pra
    ligá-lo pela rede (acordar.py: a placa dele e os despertadores de pé)."""
    from . import acordar
    info = acordar.do_pc()
    return {'ligado': corpo_remoto.conectado() is not None, **(corpo_remoto.conectado() or {}),
            'acordar': ({k: info.get(k) for k in ('pc', 'placa', 'cabo', 'magico', 'visto')} if info else None),
            'despertadores': acordar.despertadores()}


class LerNoPc(BaseModel):
    ferramenta: str
    entrada: dict = {}


@app.post('/corpo/ler')
async def ler_no_pc(corpo: LerNoPc):
    """Como servidor: ler do PC sem cérebro no meio — a tela, uma pasta, um
    arquivo (só o que não pede aprovação; o terminal vai pelo cérebro, com o cartão)."""
    if not nuvem.ligado():
        return JSONResponse({'detail': 'Not Found'}, status_code=404)
    if corpo.ferramenta not in corpo_remoto.ARQUIVOS | {corpo_remoto.TELA_LER}:
        return JSONResponse({'erro': 'nao_e_leitura'}, status_code=400)
    try:
        saida, ok = await corpo_remoto.chamar(corpo.ferramenta, corpo.entrada)
    except corpo_remoto.PcFora as e:
        return JSONResponse({'erro': 'pc_fora', 'motivo': str(e)}, status_code=503)
    return {'saida': saida, 'ok': ok}


@app.post('/servidor/juntar')
async def juntar_agora():
    try:
        return await juntar.juntar_com_servidor()
    except juntar.NaoJuntou as e:
        return JSONResponse({'erro': 'nao_juntou', 'motivo': str(e)}, status_code=502)


# — O WhatsApp dele (whatsapp.py) ————————————————————————————————————————————————

class LigarWhatsapp(BaseModel):
    chave: str = ''
    telefone: str = ''
    conta: str = ''
    numero: str = ''


class QuaisWhatsapp(BaseModel):
    escolhidos: list[str]


async def _whatsapp(faz):
    try:
        return await faz
    except whatsapp.NaoFoi as e:
        return JSONResponse({'erro': 'whatsapp', 'motivo': str(e), 'estado': whatsapp.estado()}, status_code=400)


@app.get('/avisos/whatsapp')
async def whatsapp_estado():
    return whatsapp.estado()


@app.post('/avisos/whatsapp')
async def whatsapp_ligar(corpo: LigarWhatsapp):
    return await _whatsapp(whatsapp.ligar(corpo.chave, corpo.telefone, corpo.conta, corpo.numero))


@app.put('/avisos/whatsapp')
async def whatsapp_escolher(corpo: QuaisWhatsapp):
    whatsapp.escolher(corpo.escolhidos)
    return whatsapp.estado()


@app.delete('/avisos/whatsapp')
async def whatsapp_desligar():
    whatsapp.desligar()
    return whatsapp.estado()


@app.post('/avisos/whatsapp/testar')
async def whatsapp_testar(outra: bool = False):
    """`outra`: a de antes não chegou; tenta o número com ou sem o nono dígito."""
    return await _whatsapp(whatsapp.testar(outra))


# — O Telegram dele (telegram.py) ————————————————————————————————————————————————
class LigarTelegram(BaseModel):
    chave: str = ''


class MudarTelegram(BaseModel):
    escolhidos: list[str] | None = None
    aprova: bool | None = None


async def _pelo_telegram(conversa: int, pedido: str, anexos: list[str]):
    from . import psia as dela
    r = await enviar(conversa, Envio(texto=pedido, anexos=anexos, canal='telegram', privada=dela.credencial(pedido)))
    return r.body_iterator if isinstance(r, StreamingResponse) else None


def _parar_daqui(conversa: int) -> bool:
    if p := _paradas.get(conversa):
        p.set()
    return p is not None


async def _telegram(faz):
    try:
        return await faz
    except telegram.NaoFoi as e:
        return JSONResponse({'erro': 'telegram', 'motivo': str(e), 'estado': telegram.estado()}, status_code=400)


@app.get('/avisos/telegram')
async def telegram_estado():
    return telegram.estado()


@app.post('/avisos/telegram')
async def telegram_ligar(corpo: LigarTelegram):
    return await _telegram(telegram.ligar(corpo.chave))


@app.put('/avisos/telegram')
async def telegram_mudar(corpo: MudarTelegram):
    telegram.escolher(corpo.escolhidos, corpo.aprova)
    return telegram.estado()


@app.delete('/avisos/telegram')
async def telegram_desligar():
    telegram.desligar()
    return telegram.estado()


# — O resumo do dia (diario.py) ——————————————————————————————————————————————————
class MudarDiario(BaseModel):
    ligado: bool | None = None
    hora: str | None = None


def _estado_do_diario() -> dict:
    a = diario.ajuste()
    return {'ligado': a['ligado'], 'hora': a['hora'], 'whatsapp': whatsapp.ligado(), 'telegram': telegram.ligado()}


@app.get('/avisos/diario')
async def ler_diario():
    return _estado_do_diario()


@app.put('/avisos/diario')
async def mudar_diario(corpo: MudarDiario):
    try:
        diario.mudar(corpo.ligado, corpo.hora)
    except ValueError:
        return JSONResponse({'erro': 'hora', 'motivo': 'Essa hora não existe.', 'estado': _estado_do_diario()}, status_code=400)
    return _estado_do_diario()


@app.post('/avisos/diario/agora')
async def mandar_diario_agora():
    """As últimas 24 horas, na hora em que ele pede, sem mudar o próximo."""
    try:
        return {**_estado_do_diario(), 'mensagens': await diario.mandar()}
    except whatsapp.NaoFoi as e:
        return JSONResponse({'erro': 'whatsapp', 'motivo': str(e), 'estado': _estado_do_diario()}, status_code=400)


# — A ligação (ligacao.py) ———————————————————————————————————————————————————————
class LigarOperadora(BaseModel):
    operadora: str
    campos: dict[str, str] = {}


class MudarLigacao(BaseModel):
    operadora: str | None = None
    escolhidos: list[str] | None = None
    de_noite: bool | None = None


async def _ligacao(faz):
    try:
        return await faz
    except ligacao.NaoLigou as e:
        return JSONResponse({'erro': 'ligacao', 'motivo': str(e), 'estado': ligacao.estado()}, status_code=400)


@app.get('/avisos/ligacao')
async def ler_ligacao():
    return ligacao.estado()


@app.post('/avisos/ligacao')
async def ligar_a_operadora(corpo: LigarOperadora):
    return await _ligacao(ligacao.ligar_operadora(corpo.operadora, corpo.campos))


@app.put('/avisos/ligacao')
async def mudar_ligacao(corpo: MudarLigacao):
    ligacao.escolher(corpo.operadora, corpo.escolhidos, corpo.de_noite)
    return ligacao.estado()


@app.delete('/avisos/ligacao/{operadora}')
async def desligar_operadora(operadora: str):
    ligacao.desligar(operadora)
    return ligacao.estado()


@app.post('/avisos/ligacao/testar')
async def testar_ligacao():
    return await _ligacao(ligacao.testar())


@app.post('/avisos/push/testar')
async def push_testar():
    entregues = await push.enviar('Solis', 'Os avisos chegam aqui: compromisso, tarefa, site fora do ar.', 'solis-teste')
    return {'entregues': entregues, 'aparelhos': len(push.inscricoes())}


@app.get('/modelos')
async def modelos():
    try:
        return {'modelos': await ollama.listar_modelos()}
    except ollama.OllamaIndisponivel:
        # 503 e não 500: o servidor do Solis está bem, quem falta é a dependência.
        # O front usa essa diferença pra dizer QUEM está fora do ar.
        return JSONResponse({'erro': 'ollama_indisponivel'}, status_code=503)


# — Quem usa este Solis e a primeira abertura (pessoa.py) —————————————————————————

class NomeDaPessoa(BaseModel):
    nome: str


def _pessoa() -> dict:
    return {'nome': pessoa.nome(), 'primeira_abertura': pessoa.primeira_abertura()}


@app.get('/pessoa')
async def ler_pessoa():
    return _pessoa()


@app.put('/pessoa')
async def guardar_pessoa(corpo: NomeDaPessoa):
    try:
        pessoa.guardar(corpo.nome)
    except ValueError:
        return JSONResponse({'erro': 'nome_invalido'}, status_code=400)
    return _pessoa()


@app.post('/pessoa/pronta')
async def terminar_primeira_abertura():
    """A tela da primeira abertura acabou (com ou sem cérebro ligado): não volta."""
    pessoa.terminar_abertura()
    return _pessoa()


def _cerebros() -> dict:
    """A lista de Configurações → Cérebros: a ordem, quem está ligado, e o que
    impede cada um de responder agora (CLI ausente, pausa depois de falhar)."""
    def um(p: dict) -> dict:
        nome = p['nome']
        tipo = 'local' if nome == 'local' else 'cli' if nome in cerebros.CLIS else 'api'
        item = {
            **p,
            'rotulo': cerebros.NOMES[nome],
            'tipo': tipo,
            # O local depende do Ollama, que a tela de Modelos já mostra. Pra
            # API, "instalado" é ter uma chave guardada.
            'instalado': tipo == 'local' or cerebros.instalado(nome),
            'pausa': None if tipo == 'local' else cerebros.pausa(nome),
        }
        if nome == 'claude' and nuvem.ligado():
            item['token'] = cerebros.token_do_claude() or {'vale_ate': None}
        if nome == 'codex' and nuvem.ligado():
            item['entra'] = cerebros._executavel('codex') is not None  # dá pra entrar na conta por aqui
        if tipo == 'api':
            # A chave nunca sai daqui: a tela só sabe que ela existe.
            item.update(modelo=apis.modelo(nome), site=apis.PROVEDORES[nome]['site'], nota=apis.PROVEDORES[nome]['nota'])
        return item

    return {'cerebros': [um(p) for p in roteador.preferencia()]}


@app.get('/cerebros')
async def listar_cerebros():
    return _cerebros()


class Preferencia(BaseModel):
    nome: str
    ligado: bool


class Ordem(BaseModel):
    ordem: list[Preferencia]


@app.put('/cerebros')
async def ordenar_cerebros(ordem: Ordem):
    try:
        roteador.guardar_preferencia([p.model_dump() for p in ordem.ordem])
    except ValueError:
        return JSONResponse({'erro': 'ordem_invalida'}, status_code=400)
    return _cerebros()


class AjustesClaude(BaseModel):
    modelo: str | None = None
    esforco: str | None = None


@app.get('/cerebros/claude/ajustes')
async def ler_ajustes_claude():
    """O modelo do Claude e o quanto ele pensa (None = o padrão da conta)."""
    from . import agente
    return {**agente.ajustes(), 'modelos': list(agente.MODELOS), 'esforcos': list(agente.ESFORCOS),
            'instalado': cerebros.instalado('claude')}


@app.put('/cerebros/claude/ajustes')
async def guardar_ajustes_claude(corpo: AjustesClaude):
    from . import agente
    try:
        agente.guardar_ajustes(corpo.modelo, corpo.esforco)
    except ValueError as e:
        return JSONResponse({'erro': f'{e}_invalido'}, status_code=400)
    return await ler_ajustes_claude()


@app.get('/cerebros/{nome}/modelos')
async def ler_modelos_do_cerebro(nome: str):
    """Os modelos dele pra escolher (catalogo.py), e o de sempre."""
    if nome not in cerebros.NOMES:
        return JSONResponse({'erro': 'cerebro_inexistente'}, status_code=404)
    return {'padrao': catalogo.padrao(nome), 'modelos': await catalogo.de(nome)}


@app.post('/cerebros/{nome}/retomar')
async def retomar_cerebro(nome: str):
    if nome not in cerebros.NOMES:
        return JSONResponse({'erro': 'cerebro_inexistente'}, status_code=404)
    cerebros.retomar(nome)
    return _cerebros()


class Chave(BaseModel):
    chave: str


@app.put('/cerebros/{nome}/chave')
async def guardar_chave(nome: str, corpo: Chave):
    """Confere a chave no serviço, escolhe o modelo, guarda selado e liga o
    cérebro — quem colou uma chave quer usar."""
    if nome not in apis.PROVEDORES and not (nome == 'claude' and nuvem.ligado()):
        return JSONResponse({'erro': 'cerebro_inexistente'}, status_code=404)
    chave = corpo.chave.strip()
    if not chave:
        return JSONResponse({'erro': 'chave_vazia'}, status_code=400)
    if nome == 'claude':
        return await _guardar_token_do_claude(''.join(chave.split()))  # o terminal quebra a linha no meio dele
    try:
        await apis.guardar_chave(nome, chave)
    except apis.ChaveRecusada:
        return JSONResponse({'erro': 'chave_recusada'}, status_code=400)
    except apis.ProvedorFora as e:
        return JSONResponse({'erro': 'provedor_fora', 'detalhe': str(e)}, status_code=502)
    cerebros.retomar(nome)
    roteador.ligar_online(nome)
    return _cerebros()


async def _guardar_token_do_claude(token: str):
    """O da assinatura (`claude setup-token`), pro Claude responder no servidor. Uma chave da API não serve: cobraria à parte."""
    if not token.startswith('sk-ant-oat'):
        return JSONResponse({'erro': 'chave_recusada', 'detalhe': 'Este não é o token do comando claude setup-token.'}, status_code=400)
    try:
        await cerebros.conferir_token_do_claude(token)
    except cerebros.CerebroFalhou as e:
        log.warning('o token do Claude não entrou: %s', e)
        return JSONResponse({'erro': 'chave_recusada', 'detalhe': str(e)}, status_code=400)
    except subprocess.TimeoutExpired:
        return JSONResponse({'erro': 'provedor_fora', 'detalhe': 'o Claude não respondeu em 90 s'}, status_code=502)
    cerebros.guardar_token_do_claude(token)
    return _cerebros()


@app.post('/cerebros/codex/entrar')
async def entrar_no_codex():
    """No servidor: pede o código pra ele autorizar o Codex na conta do ChatGPT (entrar_codex.py)."""
    from . import entrar_codex
    return _so_servidor() or await asyncio.to_thread(entrar_codex.comecar)


@app.get('/cerebros/codex/entrar')
async def como_vai_a_entrada_do_codex():
    from . import entrar_codex
    return _so_servidor() or {**entrar_codex.estado(), **_cerebros()}


@app.delete('/cerebros/codex/entrar')
async def sair_do_codex():
    from . import entrar_codex
    if fora := _so_servidor():
        return fora
    await asyncio.to_thread(entrar_codex.sair)
    return _cerebros()


@app.delete('/cerebros/{nome}/chave')
async def apagar_chave(nome: str):
    if nome == 'claude' and nuvem.ligado():
        cerebros.esquecer_token_do_claude()
        return _cerebros()
    if nome not in apis.PROVEDORES:
        return JSONResponse({'erro': 'cerebro_inexistente'}, status_code=404)
    apis.apagar_chave(nome)
    roteador.ligar(nome, False)
    return _cerebros()


def _agente_da(conversa: int | None) -> str | None:
    vez = banco.vez_da_conversa(conversa) if conversa else None
    a = banco.agente(vez['agente']) if vez else None
    return agentes.rotulo(a) if a else None


@app.get('/conversas/atual')
async def conversa_atual():
    """A conversa mais recente, pra o app reabrir onde parou. Sem nenhuma ainda,
    id null — a primeira só é criada quando houver o que guardar."""
    conversa = banco.ultima_conversa()
    return {'id': conversa, 'mensagens': banco.mensagens(conversa) if conversa else [], 'agente': _agente_da(conversa)}


@app.get('/conversas')
async def listar_conversas(q: str = ''):
    """A lista do painel de conversas; `q` filtra pelo título e pelo texto."""
    return {'conversas': banco.conversas(q)}


class NovoTitulo(BaseModel):
    titulo: str


@app.patch('/conversas/{conversa}')
async def renomear_conversa(conversa: int, corpo: NovoTitulo):
    """O Matheus deu outro nome à conversa (o título automático não troca mais:
    ele só vem quando ainda não há título)."""
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    titulo = ' '.join(corpo.titulo.split())[:120]
    if not titulo:
        return JSONResponse({'erro': 'titulo_vazio'}, status_code=400)
    banco.guardar_titulo(conversa, titulo)
    return {'id': conversa, 'titulo': titulo}


@app.delete('/conversas/{conversa}')
async def apagar_conversa(conversa: int):
    """Apaga a conversa e os anexos dela (as memórias ficam). Respondendo,
    espera acabar; com comando em segundo plano, a sessão do Claude para ele."""
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    if conversa in _paradas:
        return JSONResponse({'erro': 'respondendo'}, status_code=409)
    try:
        from . import agente
        viva = agente._vivas.get(conversa)
        if viva is not None and viva.laco is not None:
            asyncio.run_coroutine_threadsafe(viva.fechar(), viva.laco)
    except ImportError:
        pass
    for caminho in banco.apagar_conversa(conversa):
        with contextlib.suppress(OSError):
            Path(caminho).unlink()
    banco.registrar_acao(None, 'apagar_conversa', {'conversa': conversa}, 'apagada pela pessoa', True)
    return {'ok': True}


@app.get('/conversas/{conversa}')
async def abrir_conversa(conversa: int):
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    return {'id': conversa, 'mensagens': banco.mensagens(conversa), 'agente': _agente_da(conversa)}


@app.post('/conversas')
async def criar_conversa():
    return {'id': banco.nova_conversa(), 'mensagens': []}


# O modelo local da última mensagem: é o que a escuta aquece quando ouve "Solis".
_ultimo_modelo: str | None = None


class Envio(BaseModel):
    # O modelo local escolhido em Modelos locais. Vazio quando o Ollama está fora
    # — a conversa ainda pode ir pra um cérebro de nuvem.
    modelo: str = ''
    texto: str
    # Veio pela voz e a resposta vai ser falada: resposta curta (ollama.VOZ).
    voz: bool = False
    # Editar uma mensagem ou refazer a resposta: a conversa volta a antes da
    # mensagem `desde` (da pessoa), e esta vai no lugar dela.
    desde: int | None = None
    # Os caminhos devolvidos por POST /anexos.
    anexos: list[str] = []
    # O botão Pesquisa: vai pro Claude, com a orientação de pesquisa longa
    # (várias fontes, citações, as fontes no fim) — roteador.NOTA_PESQUISA.
    pesquisa: bool = False
    # Interno (o relógio das agendadas, não a tela): o nome da tarefa agendada
    # que mandou esta mensagem — vai uma nota pro cérebro, não pra conversa.
    agendada: str = ''
    # Interno: o passo de uma automação (automacoes.py): segue a ordem dele, sem o Claude na frente.
    automacao: bool = False
    # Interno (agentes.py): o id do agente que faz este pedido.
    agente: int | None = None
    # Interno: o cérebro escolhido pra esta vez (a tarefa agendada, ou o agente: senão, o preferido dele), e o modelo dele.
    cerebro: str | None = None
    modelo_dele: str | None = None
    # Interno (entregas.py): um trabalho de projeto, e se só o cérebro escolhido pode fazer (ele espera a cota voltar).
    entrega: bool = False
    so_ele: bool = False
    # Interno (telegram.py): a resposta sai por uma empresa de mensagem, então o privado não entra nela (canal.py).
    canal: str = ''
    # O cadeado da caixa de escrever (26/11/2026, decisão do Matheus pra voz do
    # celular): esta mensagem é privada — guardada selada, respondida só por quem
    # ele liberou (psia.liberados), e o que ela ensinar vira memória privada. Sem ele, o privado
    # continua valendo pelas palavras ("isso é privado...").
    privada: bool = False
# Referência forte às respostas em andamento: sem ela o coletor de lixo pode
# levar uma tarefa no meio.
_tarefas: set[asyncio.Task] = set()

# A resposta em andamento de cada conversa, pra o Matheus poder parar no meio.
_paradas: dict[int, asyncio.Event] = {}


@app.post('/conversas/{conversa}/mensagens')
async def enviar(conversa: int, envio: Envio):
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)

    if envio.desde is not None:
        if conversa in _paradas:
            return JSONResponse({'erro': 'respondendo'}, status_code=409)
        if not banco.mensagem_da_pessoa(conversa, envio.desde):
            return JSONResponse({'erro': 'mensagem_inexistente'}, status_code=404)
        banco.apagar_desde(conversa, envio.desde)
        # A sessão do Claude viu o que foi apagado: a próxima começa outra,
        # com o histórico de agora.
        banco.esquecer_sessao_claude(conversa)

    anexos = []
    for caminho in envio.anexos:
        anexo = _anexo(caminho)
        if anexo is None:
            return JSONResponse({'erro': 'anexo_inexistente'}, status_code=400)
        anexos.append(anexo)

    # "/claude ..." escolhe quem responde; o comando não faz parte do que foi dito.
    # Num projeto, "método privado" e "repositório privado" são código, e não um segredo dele.
    texto, ordem, forcado = (roteador._escolher if envio.entrega else roteador.escolher)(envio.texto, voz=envio.voz)
    comando = forcado
    trancada = envio.privada or not envio.entrega and memoria.eh_privado(texto)
    # O íntimo (psia.py): antes de qualquer cérebro ver a mensagem.
    intima = not trancada and envio.agente is None and await psia.eh_intimo(texto, conversa)
    if envio.privada:
        # Com o cadeado, nem com comando na frente: o que sai em código (hora, gasto) continua valendo, e a ordem é
        # filtrada no fim, como a do "isso é privado...". O comando que chama quem não pode ler vira a ordem de sempre.
        if forcado and not psia.le_privado(ordem[0]):
            ordem = roteador.escolher(texto, voz=envio.voz)[1]
        comando = forcado = False
    if envio.pesquisa and not forcado:
        # Pesquisa longa: o Claude primeiro (ele busca, lê, usa ajudantes e
        # cita); sem ele (a cota acabou), os de API pelo corpo do Solis — o
        # navegador pra buscar e o WebFetch pra ler (19/11/2026: as funções são
        # do Solis). Antes era só o Claude, e sem ele a pesquisa falhava.
        ordem = (['claude'] if roteador.ligado('claude') and cerebros.disponivel('claude') else []) + [
            c for c in ordem if c != 'claude' and roteador.com_corpo(c)]
        # Sem nenhum: o Claude mesmo assim, pra falhar com a mensagem certa.
        ordem, forcado = ordem or ['claude'], True
    if envio.agendada and not envio.automacao and not forcado:
        # Quem ele escolheu pra esta tarefa (agendadas.py). Sem escolha, o Claude;
        # sem ele (a cota acabou), segue nos outros, que fazem pelo corpo do Solis.
        ordem = roteador.com_a_escolha(ordem, envio.cerebro) if envio.cerebro else \
            (['claude'] if roteador.ligado('claude') and cerebros.disponivel('claude') else []) + [c for c in ordem if c != 'claude']
    agente_ = banco.agente(envio.agente) if envio.agente is not None else None
    if agente_:
        agente_ = {**agente_, 'cerebro': envio.cerebro or (agente_['cerebro'] if roteador.ligado(agente_['cerebro']) else None)}
    if agente_ and agente_['cerebro']:
        # O cérebro preferido do agente na frente; sem ele, a ordem de sempre.
        ordem = [agente_['cerebro']] if envio.so_ele else roteador.com_a_escolha(ordem, agente_['cerebro'])
    elif not (forcado or envio.cerebro or envio.agendada or envio.automacao) and (dono := agentes.de_quem_e(conversa)) and roteador.ligado(dono['cerebro']):
        ordem = roteador.com_a_escolha(ordem, dono['cerebro'])  # ele voltou à conversa do agente
    if anexos and not forcado:
        # Com anexo, o Claude primeiro: ele lê texto, PDF e imagem; o modelo
        # local não enxerga imagem nem tem a pasta de trabalho.
        ordem = sorted(ordem, key=lambda c: c != 'claude')
    if intima and not comando:
        # Só quem ele liberou, e o PC. Com um comando na frente ("/groq ..."), quem mandou foi ele.
        ordem, forcado = psia.ordem(), False
    if trancada and not comando:
        # Por último, depois de a pesquisa, a tarefa agendada, o agente e o anexo escolherem quem vai na frente: aqui só
        # passa quem ele liberou pro privado, e o PC.
        ordem = psia.so_liberados(ordem, texto)
        forcado = forcado and ordem != ['local']
    global _ultimo_modelo
    if envio.modelo and envio.modelo != _ultimo_modelo:
        _ultimo_modelo = envio.modelo
        banco.guardar_ajuste('modelo_local', envio.modelo)
    # A tela manda vazio quando leu os modelos com o Ollama fora; ligado depois
    # (o Solis liga sozinho), o local usa o último escolhido, e não cai como
    # "Ollama fora do ar" (visto em 16/11/2026).
    if not envio.modelo:
        envio.modelo = _ultimo_modelo or banco.ajuste('modelo_local') or ''
    so_agora = {envio.cerebro: envio.modelo_dele} if envio.cerebro and envio.modelo_dele else None
    if so_agora and envio.cerebro == 'local':
        envio.modelo, so_agora = envio.modelo_dele, None  # sem mudar o modelo de sempre

    # A mensagem da pessoa é guardada antes de perguntar ao modelo: o que ela
    # disse aconteceu, mesmo que nenhum modelo responda. O aviso de erro não é
    # guardado — é estado do sistema naquele momento, não fala de ninguém.
    mensagem_id = banco.adicionar(conversa, 'pessoa', texto, privada=trancada, intima=intima)
    if anexos:
        banco.guardar_anexos(mensagem_id, anexos)

    # O trabalho roda numa tarefa própria e o stream só repassa as etapas que
    # ela marca. Duas razões: a tela vê cada etapa ENQUANTO acontece (a busca,
    # o CLI subindo), e não só quando chega a primeira palavra; e fechar a
    # janela não corta nada — a resposta termina e é guardada inteira, e o
    # aprendizado roda do mesmo jeito.
    etapas = Etapas(conversa)
    # O id da mensagem guardada: é por ele que a tela edita ou refaz depois.
    etapas.marcar('guardada', pessoa=mensagem_id)
    if envio.pesquisa:
        etapas.marcar('pesquisa')
    parar = _paradas[conversa] = asyncio.Event()
    # A tarefa leva o contexto daqui: o consumo de tudo o que ela pedir sai com esta função.
    funcao = 'agente' if agente_ else 'voz' if envio.voz else 'automacao' if envio.automacao else 'agendada' if envio.agendada else 'conversa'
    trabalhando.comecou(conversa, etapas=etapas, parar=parar, laco=asyncio.get_running_loop(), pedido=texto,
                        privada=banco.tem_privada(conversa), agente=agentes.rotulo(agente_) if agente_ else None)
    # Mensagem privada ou íntima: a resposta fica no Solis, então nela o privado continua valendo.
    with consumo.como(funcao, conversa, agente_['id'] if agente_ else None), canal.por('' if trancada or intima else envio.canal or canal.qual()):
        tarefa = asyncio.create_task(
            _responder(etapas, envio.modelo, conversa, texto, ordem, forcado, mensagem_id, envio.voz, anexos,
                       envio.pesquisa, envio.agendada, agente_, so_agora)
        )
    _tarefas.add(tarefa)
    tarefa.add_done_callback(_tarefas.discard)
    tarefa.add_done_callback(lambda _: _paradas.pop(conversa, None) if _paradas.get(conversa) is parar else None)
    tarefa.add_done_callback(lambda _: trabalhando.acabou(conversa, etapas))

    async def ndjson():
        async for evento in etapas.eventos():
            yield json.dumps(evento, ensure_ascii=False) + '\n'

    # NDJSON e não texto puro: junto do texto vão as etapas e o erro — que agora
    # chega com o stream já aberto, quando não dá mais pra mudar o status HTTP.
    return StreamingResponse(ndjson(), media_type='application/x-ndjson')


# — Anexos ————————————————————————————————————————————————————————————————————————

ANEXO_MAX = 50 * 1024 * 1024


def _pasta_anexos() -> Path:
    from . import agente
    return agente._pasta_trabalho().resolve() / 'anexos'


def _anexo(caminho: str) -> dict | None:
    """O anexo que POST /anexos guardou — só dentro da pasta de anexos."""
    try:
        p = Path(mala.aqui(caminho)).resolve()
    except OSError:
        return None
    if not p.is_file() or not p.is_relative_to(_pasta_anexos()):
        return None
    nome = p.name.split('-', 1)[1] if '-' in p.name else p.name
    return {'nome': nome, 'caminho': str(p), 'tipo': mimetypes.guess_type(nome)[0] or 'application/octet-stream',
            'tamanho': p.stat().st_size}


@app.post('/anexos')
async def anexar(request: Request, nome: str):
    """O arquivo cru no corpo (como em /conhecimento), o nome na query. Vai pra
    pasta de trabalho, em anexos/AAAA-MM-DD/, e o caminho volta pra tela, que o
    manda com a mensagem."""
    dados = await request.body()
    if not dados:
        return JSONResponse({'erro': 'vazio'}, status_code=400)
    if len(dados) > ANEXO_MAX:
        return JSONResponse({'erro': 'grande_demais', 'max': ANEXO_MAX}, status_code=413)
    return await _guardar_anexo(dados, nome)


async def _guardar_anexo(dados: bytes, nome: str) -> dict:
    seguro = re.sub(r'[^\w.\- ]', '_', Path(nome).name).strip()[:120] or 'arquivo'
    pasta = _pasta_anexos() / date.today().isoformat()
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f'{uuid.uuid4().hex[:8]}-{seguro}'
    await asyncio.to_thread(caminho.write_bytes, dados)
    return _anexo(str(caminho))


@app.get('/anexos/arquivo')
async def imagem_do_anexo(caminho: str):
    """A imagem de um anexo, pra miniatura na fala do Matheus. Só imagem, e só
    de dentro da pasta de anexos (o mesmo _anexo do POST): nada mais do disco
    sai por aqui."""
    a = _anexo(caminho)
    if a is None or not a['tipo'].startswith('image/'):
        return JSONResponse({'erro': 'nao_achado'}, status_code=404)
    dados = await asyncio.to_thread(Path(a['caminho']).read_bytes)
    return Response(dados, media_type=a['tipo'], headers={'Cache-Control': 'private, max-age=86400'})


class Projeto(BaseModel):
    pasta: str | None = None
    modo: str = 'pedir'
    # O projeto da conversa (id); null tira dela. Sem o campo, fica o que era.
    projeto: int | None = None


def _pasta_valida(texto: str | None) -> str | None | JSONResponse:
    if not texto or not texto.strip():
        return None
    p = Path(texto.strip().strip('"')).expanduser()
    if not p.is_dir():
        return JSONResponse({'erro': 'pasta_inexistente'}, status_code=400)
    return str(p.resolve())


@app.get('/conversas/{conversa}/projeto')
async def ler_projeto(conversa: int):
    """Onde o Claude trabalha nesta conversa: o projeto (`projeto`: id e nome,
    ou null), a pasta (a do projeto, se houver) e o modo."""
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    return {**banco.projeto_da_conversa(conversa), 'recentes': banco.projetos_recentes()}


@app.put('/conversas/{conversa}/projeto')
async def guardar_projeto(conversa: int, corpo: Projeto):
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    pasta = _pasta_valida(corpo.pasta)
    if isinstance(pasta, JSONResponse):
        return pasta
    if corpo.modo not in banco.MODOS:
        return JSONResponse({'erro': 'modo_invalido'}, status_code=400)
    antes = banco.projeto_da_conversa(conversa)
    if 'projeto' in corpo.model_fields_set:
        if corpo.projeto is not None and not banco.projeto(corpo.projeto):
            return JSONResponse({'erro': 'projeto_inexistente'}, status_code=404)
        depois = banco.guardar_projeto(conversa, pasta, corpo.modo, corpo.projeto)
    else:
        depois = banco.guardar_projeto(conversa, pasta, corpo.modo)
    if depois['pasta'] != antes['pasta'] or (depois['projeto'] or {}).get('id') != (antes['projeto'] or {}).get('id'):
        # A sessão do Claude mora com a pasta e as instruções com que começou:
        # outra pasta ou outro projeto, outra sessão (o histórico vai no pedido).
        banco.esquecer_sessao_claude(conversa)
    return await ler_projeto(conversa)


# — Projetos: instruções e arquivos fixos, e a pasta de código ————————————————————
class NovoProjeto(BaseModel):
    nome: str
    instrucoes: str = ''
    pasta: str | None = None


def _pasta_projetos() -> Path:
    from . import agente
    return agente._pasta_trabalho().resolve() / 'projetos'


from .rotas_projetos import rotas as _rotas_projetos  # noqa: E402 — antes de /projetos/{projeto}: "resumo" não é um número

app.include_router(_rotas_projetos)


@app.get('/projetos')
async def listar_projetos():
    """Os projetos, o mais mexido primeiro (com quantos arquivos e conversas)."""
    return {'projetos': banco.projetos()}


@app.post('/projetos')
async def criar_projeto(corpo: NovoProjeto):
    if not corpo.nome.strip():
        return JSONResponse({'erro': 'sem_nome'}, status_code=400)
    pasta = _pasta_valida(corpo.pasta)
    if isinstance(pasta, JSONResponse):
        return pasta
    return banco.criar_projeto(corpo.nome[:120], corpo.instrucoes[:20_000], pasta)


@app.get('/projetos/{projeto}')
async def ler_projeto_inteiro(projeto: int):
    p = banco.projeto(projeto)
    return p if p else JSONResponse({'erro': 'projeto_inexistente'}, status_code=404)


@app.put('/projetos/{projeto}')
async def editar_projeto(projeto: int, corpo: NovoProjeto):
    if not corpo.nome.strip():
        return JSONResponse({'erro': 'sem_nome'}, status_code=400)
    pasta = _pasta_valida(corpo.pasta)
    if isinstance(pasta, JSONResponse):
        return pasta
    antes = banco.projeto(projeto)
    if not antes:
        return JSONResponse({'erro': 'projeto_inexistente'}, status_code=404)
    p = banco.editar_projeto(projeto, corpo.nome[:120], corpo.instrucoes[:20_000], pasta)
    if (antes['instrucoes'], antes['pasta']) != (p['instrucoes'], p['pasta']):
        # As conversas dele começam sessão nova do Claude: instruções e pasta
        # entram quando a sessão nasce.
        for c in banco.conversas_do_projeto(projeto):
            banco.esquecer_sessao_claude(c)
    return p


@app.delete('/projetos/{projeto}')
async def apagar_projeto(projeto: int):
    """Apaga o projeto e os arquivos fixos dele (da pasta do Solis). As
    conversas ficam, sem projeto."""
    if not banco.projeto(projeto):
        return JSONResponse({'erro': 'projeto_inexistente'}, status_code=404)
    from . import entregas
    await entregas.apagar_do_projeto(projeto)
    for c in banco.conversas_do_projeto(projeto):
        banco.esquecer_sessao_claude(c)
    for caminho in banco.apagar_projeto(projeto):
        with contextlib.suppress(OSError):
            Path(caminho).unlink()
    return {'ok': True}


@app.post('/projetos/{projeto}/arquivos')
async def adicionar_arquivo_projeto(projeto: int, request: Request, nome: str):
    """O arquivo cru no corpo, o nome na query (como em /anexos). Fica na pasta
    de trabalho, em projetos/<id>/, enquanto o projeto existir."""
    if not banco.projeto(projeto):
        return JSONResponse({'erro': 'projeto_inexistente'}, status_code=404)
    dados = await request.body()
    if not dados:
        return JSONResponse({'erro': 'vazio'}, status_code=400)
    if len(dados) > ANEXO_MAX:
        return JSONResponse({'erro': 'grande_demais', 'max': ANEXO_MAX}, status_code=413)
    seguro = re.sub(r'[^\w.\- ]', '_', Path(nome).name).strip()[:120] or 'arquivo'
    pasta = _pasta_projetos() / str(projeto)
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / f'{uuid.uuid4().hex[:8]}-{seguro}'
    await asyncio.to_thread(caminho.write_bytes, dados)
    for c in banco.conversas_do_projeto(projeto):
        banco.esquecer_sessao_claude(c)
    return banco.adicionar_arquivo_projeto(projeto, seguro, str(caminho),
                                           mimetypes.guess_type(seguro)[0] or 'application/octet-stream', len(dados))


@app.delete('/projetos/{projeto}/arquivos/{arquivo}')
async def remover_arquivo_projeto(projeto: int, arquivo: int):
    caminho = banco.remover_arquivo_projeto(projeto, arquivo)
    if caminho is None:
        return JSONResponse({'erro': 'arquivo_inexistente'}, status_code=404)
    with contextlib.suppress(OSError):
        Path(caminho).unlink()
    for c in banco.conversas_do_projeto(projeto):
        banco.esquecer_sessao_claude(c)
    return {'ok': True}


@app.post('/conversas/{conversa}/parar')
async def parar_resposta(conversa: int):
    """O Matheus parou a resposta no meio. O que já chegou fica guardado."""
    parar = _paradas.get(conversa)
    if parar is None:
        return JSONResponse({'erro': 'nada_respondendo'}, status_code=404)
    parar.set()
    return {'ok': True}


# — Tarefas agendadas ——————————————————————————————————————————————————————————
class Agendada(BaseModel):
    nome: str
    pedido: str
    frequencia: str
    hora: str
    dia_semana: int | None = None
    data: str | None = None
    ativa: bool = True
    # O agente que faz (agentes.py); null: o Solis de sempre. Sem o campo, fica o que era.
    agente: int | None = None
    # O cérebro e o modelo desta tarefa; null: o Solis escolhe. Sem o campo, fica o que era.
    cerebro: str | None = None
    modelo: str | None = None
    # De um projeto, ela vira uma entrega dele (ordens.py); null: uma conversa. Sem o campo, fica o que era.
    projeto: int | None = None
    pronta_quando: str = ''
    so_em: str = ''
    sozinha: bool = False


def _com_descricao(a: dict) -> dict:
    from . import agendadas, ordens
    quem = banco.agente_da_agendada(a['id'])
    fez = banco.quem_respondeu(a['ultima_conversa']) if a['ultima_conversa'] else None
    ordem = ordens.pra_tela(a['id'])
    if ordem and ordem['ultima']:
        fez = banco.entrega(ordem['ultima']['id'])['feita_por']
    return {**a, 'ordem': ordem, 'descricao': agendadas.descrever(a), 'escolha': agendadas.escolha_em_texto(a['cerebro'], a['modelo']) or None,
            # Quem fez da última vez: nem sempre é quem ele escolheu (a cota, a internet).
            'fez': cerebros.NOMES.get(fez),
            'agente': {'id': quem['id'], 'nome': quem['nome']} if quem else None}


def _validar_agendada(corpo: Agendada) -> JSONResponse | None:
    from . import agendadas, ordens
    if not corpo.nome.strip() or not corpo.pedido.strip():
        return JSONResponse({'erro': 'sem_nome_ou_pedido'}, status_code=400)
    try:
        agendadas.validar(corpo.frequencia, corpo.hora, corpo.dia_semana, corpo.data)
    except agendadas.AgendaInvalida as e:
        return JSONResponse({'erro': 'agenda_invalida', 'motivo': str(e)}, status_code=400)
    if corpo.agente is not None and not banco.agente(corpo.agente):
        return JSONResponse({'erro': 'agente_inexistente'}, status_code=404)
    if corpo.cerebro and corpo.cerebro not in cerebros.NOMES:
        return JSONResponse({'erro': 'cerebro_inexistente'}, status_code=404)
    if corpo.modelo and not catalogo.nome_valido(corpo.modelo):
        return JSONResponse({'erro': 'agenda_invalida', 'motivo': 'nome do modelo'}, status_code=400)
    try:
        ordens.validar(corpo.projeto, corpo.so_em, corpo.sozinha)
    except ordens.NaoDeu as e:
        return JSONResponse({'erro': 'ordem', 'motivo': str(e)}, status_code=400)
    return None


@app.get('/agendadas')
async def listar_agendadas():
    """As tarefas agendadas, com a frase de quando ("Todo dia às 8:00") e a
    próxima vez."""
    return {'agendadas': [_com_descricao(a) for a in banco.agendadas()]}


@app.post('/agendadas')
async def criar_agendada(corpo: Agendada):
    from . import agendadas, ordens
    if erro := _validar_agendada(corpo):
        return erro
    prox = agendadas.proxima(corpo.frequencia, corpo.hora, datetime.now(), corpo.dia_semana, corpo.data)
    if prox is None:
        return JSONResponse({'erro': 'agenda_invalida', 'motivo': 'essa data já passou'}, status_code=400)
    a = banco.criar_agendada(corpo.nome.strip()[:120], corpo.pedido.strip()[:4000], corpo.frequencia, corpo.hora,
                             corpo.dia_semana, corpo.data, prox.isoformat(timespec='minutes'))
    banco.dar_agendada(a['id'], corpo.agente)
    banco.quem_faz_a_agendada(a['id'], corpo.cerebro, corpo.modelo)
    ordens.guardar(a['id'], corpo.projeto, corpo.pronta_quando, corpo.so_em, corpo.sozinha)
    a = banco.agendada(a['id'])
    banco.registrar_acao(None, 'agendar_tarefa', {'nome': a['nome']}, agendadas.descrever(a), True)
    return _com_descricao(a)


@app.put('/agendadas/{id_}')
async def editar_agendada(id_: int, corpo: Agendada):
    from . import agendadas, ordens
    if not banco.agendada(id_):
        return JSONResponse({'erro': 'agendada_inexistente'}, status_code=404)
    if erro := _validar_agendada(corpo):
        return erro
    prox = agendadas.proxima(corpo.frequencia, corpo.hora, datetime.now(), corpo.dia_semana, corpo.data)
    a = banco.editar_agendada(id_, corpo.nome.strip()[:120], corpo.pedido.strip()[:4000], corpo.frequencia,
                              corpo.hora, corpo.dia_semana, corpo.data, corpo.ativa and prox is not None,
                              prox.isoformat(timespec='minutes') if prox else None)
    if 'agente' in corpo.model_fields_set:
        banco.dar_agendada(id_, corpo.agente)
    if 'cerebro' in corpo.model_fields_set:
        banco.quem_faz_a_agendada(id_, corpo.cerebro, corpo.modelo)
    if 'projeto' in corpo.model_fields_set:
        ordens.guardar(id_, corpo.projeto, corpo.pronta_quando, corpo.so_em, corpo.sozinha)
    return _com_descricao(banco.agendada(id_))


@app.delete('/agendadas/{id_}')
async def apagar_agendada(id_: int):
    if not banco.apagar_agendada(id_):
        return JSONResponse({'erro': 'agendada_inexistente'}, status_code=404)
    return {'ok': True}


@app.post('/agendadas/{id_}/rodar')
async def rodar_agendada_agora(id_: int):
    """Roda agora (sem mudar a próxima vez): a conversa nasce já, e o Claude
    responde nela em segundo plano."""
    a = banco.agendada(id_)
    if not a:
        return JSONResponse({'erro': 'agendada_inexistente'}, status_code=404)
    if ordem := banco.ordem(id_):
        e = _agendada_do_projeto(a, ordem)
        return {'conversa': None, 'entrega': e['id']} if e else JSONResponse({'erro': 'ja_aberta', 'entrega': ordem['ultima']}, status_code=409)
    if quem := banco.agente_da_agendada(id_):
        return {'conversa': await _agendada_do_agente(a, quem)}
    conversa = _conversa_da_agendada(a)
    tarefa = asyncio.create_task(_executar_agendada(a, conversa))
    _tarefas.add(tarefa)
    tarefa.add_done_callback(_tarefas.discard)
    return {'conversa': conversa}


async def _agendada_do_agente(a: dict, quem: dict) -> int:
    """A tarefa de um agente: ele trabalha no fundo, com o histórico dele e o aviso no fim."""
    conversa = await agentes.mandar(quem, a['pedido'], titulo=a['nome'], cerebro=a['cerebro'], modelo=a['modelo'])
    banco.marcar_agendada(a['id'], **_proxima_de(a), ultima=datetime.now().isoformat(timespec='minutes'),
                          ultima_conversa=conversa)
    return conversa


def _agendada_do_projeto(a: dict, ordem: dict) -> dict | None:
    """A ordem permanente: vira uma entrega, e o relógio das entregas a faz. None: a da vez passada ainda está aberta."""
    from . import ordens
    e = ordens.disparar(a, ordem)
    if e:
        banco.marcar_agendada(a['id'], **_proxima_de(a), ultima=datetime.now().isoformat(timespec='minutes'), ultima_conversa=None)
    return e


def _conversa_da_agendada(a: dict) -> int:
    conversa = banco.nova_conversa()
    banco.guardar_titulo(conversa, a['nome'])
    return conversa


async def _ate_o_fim(resposta, nome: str, conversa: int) -> str:
    """Uma resposta que roda sem ninguém olhando. Se ela parar num cartão, ele fica sabendo:
    antes, esperava calada até ele abrir a conversa por acaso. Devolve o erro, se houve."""
    erro = ''
    if not isinstance(resposta, StreamingResponse):
        return erro
    async for linha in resposta.body_iterator:
        if '"aprovacao"' in linha and (e := json.loads(linha)).get('etapa') == 'aprovacao':
            await avisos.esperando(nome, e.get('resumo') or '', conversa)
        elif '"erro"' in linha:
            erro = json.loads(linha).get('erro') or erro
    return erro


async def _executar_agendada(a: dict, conversa: int) -> None:
    """O pedido da tarefa, como uma mensagem na conversa dela, pra quem ele
    escolheu; no fim, o aviso do Windows com o começo da resposta."""
    try:
        resposta = await enviar(conversa, Envio(texto=a['pedido'], agendada=a['nome'], cerebro=a['cerebro'], modelo_dele=a['modelo']))
        erro = await _ate_o_fim(resposta, a['nome'], conversa)
        ultima = next((m for m in reversed(banco.mensagens(conversa)) if m['papel'] == 'solis'), None)
        falhou = not (ultima or {}).get('texto')
        texto = (ultima or {}).get('texto') or (
            'O pedido é privado, e nenhum cérebro que pode ler o privado respondeu.' if erro == 'privado_sem_local' else
            'Nenhum cérebro respondeu. Dá pra mandar rodar de novo em Configurações → Tarefas agendadas.')
        fez = (ultima or {}).get('cerebro')
        if a['cerebro'] and fez in cerebros.NOMES and fez != a['cerebro']:
            texto = f'(feita com {cerebros.NOMES[fez]}: {cerebros.NOMES[a["cerebro"]]} não respondeu) {texto}'
        banco.marcar_agendada(a['id'], **_proxima_de(a), ultima=datetime.now().isoformat(timespec='minutes'),
                              ultima_conversa=conversa)
        if banco.tem_privada(conversa) and ultima:  # a tela bloqueada mostra, e o WhatsApp passa pela Meta
            texto = 'Terminou. O resultado está no Solis.'
        await avisos.mostrar(f'Tarefa agendada: {a["nome"]}', ' '.join(texto.split())[:160], f'agendada-{a["id"]}-{conversa}',
                             inteiro=texto, conversa=conversa, **({'tipo': 'falha', 'liga': ('falhou', f'agendada-{a["id"]}')} if falhou else {}))
        log.info('agendada %s rodou na conversa %s', a['id'], conversa)
    except Exception:
        log.exception('a tarefa agendada %s falhou', a['id'])


def _proxima_de(a: dict) -> dict:
    """O que a tarefa tem agora no banco (rodar agora não mexe na próxima)."""
    atual = banco.agendada(a['id']) or a
    return {'proxima': atual['proxima'], 'ativa': atual['ativa']}


async def _vigiar_agendadas() -> None:
    """O relógio das agendadas: confere a cada 30 s, como o dos avisos."""
    from . import agendadas
    while True:
        try:
            for a in agendadas.vencidas(datetime.now()):
                # Marca a próxima vez antes de rodar: a conferida seguinte não
                # pode rodar a mesma de novo enquanto o Claude responde.
                agendadas.avancar(a, datetime.now())
                if ordem := banco.ordem(a['id']):
                    _agendada_do_projeto(a, ordem)
                    continue
                if quem := banco.agente_da_agendada(a['id']):
                    await _agendada_do_agente(a, quem)
                    continue
                conversa = _conversa_da_agendada(a)
                tarefa = asyncio.create_task(_executar_agendada(a, conversa))
                _tarefas.add(tarefa)
                tarefa.add_done_callback(_tarefas.discard)
        except Exception:
            log.exception('a conferida das agendadas falhou')
        await asyncio.sleep(30)


# — A oficina (oficina.py) ——————————————————————————————————————————————————————————
@app.get('/pecas')
async def ler_pecas():
    return {'pecas': [{'nome': n, **{k: p[k] for k in ('descricao', 'dados', 'mexe', 'quando')}} for n, p in oficina.instaladas().items()]}


@app.delete('/pecas/{nome}')
async def tirar_peca(nome: str):
    if not oficina.tirar(nome):
        return JSONResponse({'erro': 'inexistente'}, status_code=404)
    banco.registrar_acao(None, 'tirar_peca', {'nome': nome}, 'desinstalada', True)
    return await ler_pecas()


# — A linha do tempo (linha.py) ————————————————————————————————————————————————————
@app.get('/linha-do-tempo')
async def linha_do_tempo(dias: int = 14, agente: int | None = None):
    from . import linha
    return {'linhas': await asyncio.to_thread(linha.juntar, max(1, min(90, dias)), agente)}


# — Automações (automacoes.py) —————————————————————————————————————————————————————
async def _pedir_da_automacao(nome: str, pedido: str) -> tuple[int, str]:
    """O passo de IA: o pedido numa conversa nova, como a tarefa agendada."""
    conversa = _conversa_da_agendada({'nome': nome})
    await _ate_o_fim(await enviar(conversa, Envio(texto=pedido, agendada=nome, automacao=True)), nome, conversa)
    ultima = banco.mensagens(conversa)[-1:]
    return conversa, ultima[0]['texto'].strip() if ultima and ultima[0]['papel'] == 'solis' else ''


@app.get('/automacoes')
async def ler_automacoes():
    return {'automacoes': automacoes.listar()}


@app.put('/automacoes/{id_}')
async def ligar_automacao(id_: int, corpo: dict):
    try:
        a = await automacoes.ligar(id_, bool(corpo.get('ativa')))
    except automacoes.Invalida as e:
        return JSONResponse({'erro': 'nao_deu', 'motivo': str(e)}, status_code=400)
    return {'automacoes': automacoes.listar()} if a else JSONResponse({'erro': 'inexistente', 'motivo': 'Ela já não existe.'}, status_code=404)


@app.delete('/automacoes/{id_}')
async def apagar_automacao(id_: int):
    banco.apagar_automacao(id_)
    return {'automacoes': automacoes.listar()}


# — Agentes (agentes.py) ——————————————————————————————————————————————————————————
async def _enviar_do_agente(conversa: int, pedido: str, agente: dict, privada: bool):
    r = await enviar(conversa, Envio(texto=pedido, agente=agente['id'], privada=privada, cerebro=agente['cerebro'],
                                      modelo_dele=agente.get('modelo'), entrega=bool(agente.get('entrega')), so_ele=bool(agente.get('so_ele'))))
    if not isinstance(r, StreamingResponse):
        raise RuntimeError('a conversa do agente não abriu')
    return agentes.eventos(r.body_iterator)


def _parar_conversa(conversa: int) -> None:
    if parada := _paradas.get(conversa):
        parada.set()


agentes.enviar, agentes.parar = _enviar_do_agente, _parar_conversa
agentes.respondendo = lambda conversa: conversa in _paradas


# — O Raio-X (raiox.py) e os selos (selos.py) ————————————————————————————————————————
@app.get('/ferramentas')
async def ler_ferramentas():
    return {'ferramentas': await selos.catalogo()}


@app.get('/conversas/{conversa}/raiox')
async def ler_raiox(conversa: int):
    pasta = banco.projeto_da_conversa(conversa)['pasta']
    if not pasta or not Path(pasta).is_dir():
        return JSONResponse({'erro': 'sem_pasta', 'motivo': 'Esta conversa não tem uma pasta de projeto.'}, status_code=400)
    r = await asyncio.to_thread(raiox.olhar, pasta)
    return {**r, 'explicacao': raiox.guardada(r['raiz'])}


@app.post('/conversas/{conversa}/raiox/explicar')
async def explicar_raiox(conversa: int):
    r = await ler_raiox(conversa)
    if isinstance(r, JSONResponse):
        return r
    try:
        return await raiox.explicar(r)
    except mesa.Nao as e:
        return _nao(e)


# — O caderno do projeto (caderno.py) ——————————————————————————————————————————————
class CadernoDoProjeto(BaseModel):
    plano: str | None = None
    partes: list[dict] | None = None


async def _caderno(conversa: int) -> dict:
    pasta = banco.projeto_da_conversa(conversa)['pasta']
    if not pasta:
        return {'pasta': None}
    raiz = await asyncio.to_thread(caderno.chave, pasta)
    p = banco.caderno_do_projeto(raiz)
    nome = {**cerebros.NOMES}
    return {'pasta': raiz, 'regras': await asyncio.to_thread(regras.resumo, pasta), 'plano': p['plano'], 'partes': p['partes'], 'entradas': banco.caderno(raiz, 30),
            'quem': [{'nome': c, 'rotulo': r} for c, r in nome.items()] + [{'nome': a['nome'], 'rotulo': a['nome']} for a in banco.agentes()]}


@app.get('/conversas/{conversa}/caderno')
async def ler_caderno(conversa: int):
    return await _caderno(conversa)


@app.put('/conversas/{conversa}/caderno')
async def guardar_caderno(conversa: int, corpo: CadernoDoProjeto):
    c = await _caderno(conversa)
    if not c['pasta']:
        return JSONResponse({'erro': 'sem_pasta'}, status_code=400)
    banco.guardar_caderno_do_projeto(c['pasta'], None if corpo.plano is None else corpo.plano.strip()[:caderno.PLANO_MAX],
                                     None if corpo.partes is None else caderno.limpar_partes(corpo.partes))
    return await _caderno(conversa)


@app.delete('/caderno/{id_}')
async def apagar_do_caderno(id_: int):
    return {'ok': banco.apagar_do_caderno(id_)}


# — A mesa: o Conselho e a Arena (mesa.py) ————————————————————————————————————————
async def _local_da_mesa() -> str:
    return await _modelo_de_fundo('')


mesa.modelo_local = _local_da_mesa


class Mesa(BaseModel):
    tipo: Literal['conselho', 'arena']
    pedido: str
    quem: list[str] | None = None
    rodadas: int = 1


class Voto(BaseModel):
    voto: str


class PedidoDePlano(BaseModel):
    escolhas: list[str] = []
    nota: str = ''


def _nao(e: mesa.Nao) -> JSONResponse:
    return JSONResponse({'erro': 'mesa', 'motivo': str(e)}, status_code=400)


@app.get('/mesas')
async def ler_mesas(tipo: Literal['conselho', 'arena']):
    return {'mesas': [mesa.na_tela(m) for m in banco.mesas(tipo, 30)], 'lugares': mesa.cadeiras(),
            'placar': mesa.placar() if tipo == 'arena' else []}


@app.get('/mesas/previsao')
async def prever_mesa(tipo: Literal['conselho', 'arena'], quantas: int = 3, rodadas: int = 1, letras: int = 0):
    return mesa.previsao(tipo, max(2, min(mesa.LUGARES, quantas)), max(0, min(mesa.RODADAS_MAX, rodadas)), max(0, letras))


@app.post('/mesas')
async def abrir_mesa(corpo: Mesa):
    try:
        return mesa.na_tela(mesa.abrir(corpo.tipo, corpo.pedido, corpo.quem, corpo.rodadas))
    except mesa.Nao as e:
        return _nao(e)


@app.post('/mesas/{id_}/parar')
async def parar_mesa(id_: int):
    return {'parou': mesa.parar(id_)}


@app.post('/mesas/{id_}/voto')
async def votar_na_mesa(id_: int, corpo: Voto):
    try:
        return mesa.votar(id_, corpo.voto)
    except mesa.Nao as e:
        return _nao(e)


@app.post('/mesas/{id_}/plano')
async def plano_da_mesa(id_: int, corpo: PedidoDePlano):
    try:
        return await mesa.plano(id_, corpo.escolhas, corpo.nota)
    except mesa.Nao as e:
        return _nao(e)


@app.delete('/mesas/{id_}')
async def apagar_mesa(id_: int):
    mesa.parar(id_)
    return {'ok': banco.apagar_mesa(id_)}


# As provas do Argos (provas.py): qual modelo acerta mais, em quanto tempo e por quanto.
class ModeloMedido(BaseModel):
    cerebro: str
    modelo: str = ''


class PedidoDeMedida(BaseModel):
    modelos: list[ModeloMedido] | None = None
    tipos: list[str] | None = None
    vezes: int = 2


class Entendeu(BaseModel):
    conceito: str
    sim: bool = True


@app.get('/provas')
async def ler_provas():
    from . import boletim, provas
    return {**provas.relatorio(), 'trabalho': boletim.das_ias()}


@app.get('/provas/modelos')
async def modelos_pra_medir():
    from . import provas
    return {'cerebros': await provas.quem_da(), 'sugeridos': await provas.sugeridos(), 'espaco': provas.ESPACO, 'por_dia': provas.POR_DIA,
            'tipos': [{'id': t.id, 'nome': t.nome, 'mede': t.mede} for t in provas.TIPOS.values()], 'maximo': provas.MODELOS_MAX, 'vezes_max': provas.VEZES_MAX}


@app.post('/provas')
async def medir_modelos(corpo: PedidoDeMedida):
    from . import provas
    try:
        return await provas.medir([m.model_dump() for m in corpo.modelos] if corpo.modelos else None, corpo.tipos, corpo.vezes)
    except provas.Nao as e:
        return JSONResponse({'erro': 'provas', 'motivo': str(e)}, status_code=400)


@app.delete('/provas/fila')
async def parar_as_provas():
    return {'tirei': banco.limpar_fila_de_provas()}


@app.post('/provas/entendeu')
async def entendeu_o_conceito(corpo: Entendeu):
    from . import provas
    try:
        provas.entendeu(corpo.conceito, corpo.sim)
    except provas.Nao as e:
        return JSONResponse({'erro': 'provas', 'motivo': str(e)}, status_code=400)
    return provas.relatorio()


class Agente(BaseModel):
    nome: str
    cargo: str = ''
    instrucoes: str
    cerebro: str | None = None
    # A quem ele responde (agentes.EQUIPES). Sem dizer: o Solis, ou a que ele já tem.
    equipe: str | None = None
    # Só olha e conta, sem mudar nada (limites.py). Sem dizer: como já era.
    so_olha: bool | None = None


class PedidoAoAgente(BaseModel):
    pedido: str
    privada: bool = False


def _agente_na_tela(a: dict) -> dict:
    from . import agendadas, boletim
    ultima = agentes.vez_de_agora(a['id'])
    horarios = [x for x in banco.agendadas() if (banco.agente_da_agendada(x['id']) or {}).get('id') == a['id']]
    de = banco.bases()
    return {**a, 'estado': agentes.estado(ultima), 'ultima': ultima, 'previsao': consumo.previsao(a['id']),
            'base': [{'id': d['id'], 'nome': d['nome']} for d in banco.documentos_curtos() if f'a{a["id"]}' in de.get(d['id'], ())],
            'licoes': banco.licoes('agente', a['id']), 'boletim': boletim.do_agente(a['id']),
            'horarios': [{'id': x['id'], 'nome': x['nome'], 'quando': agendadas.descrever(x), 'ativa': x['ativa']}
                         for x in horarios]}


def _agente_invalido(e: Exception) -> JSONResponse:
    return JSONResponse({'erro': 'agente_invalido', 'motivo': str(e)}, status_code=400)


# — O lugar do Solis, em 3D (lugar.py, docs/ESCRITORIO.md) —————————————————————————
class VozNoLugar(BaseModel):
    estado: str | None = None


@app.get('/lugar')
async def ver_lugar():
    """O que o Solis e os agentes fazem agora. O galpão pergunta uma vez por segundo."""
    return lugar.agora()


@app.get('/lugar/casa')
async def ver_casa():
    """Quanto o Solis sabe de cada assunto da vida dele, pra casa do lago. O privado só é contado."""
    return lugar.casa()


@app.post('/lugar/voz')
async def voz_no_lugar(corpo: VozNoLugar):
    """A tela avisa que está ouvindo ou falando: só ela sabe."""
    lugar.voz(corpo.estado)
    return {'ok': True}


def _abrir_predio(predio: str, caminho: str, tenho: str | None):
    """Um prédio em 3D, servido daqui: assim ele alcança o /lugar e mostra o que é de verdade. `tenho`: a marca do arquivo
    que o navegador já guardou. Igual, vai só um 304: um lugar pesa mais de 130 MB, e na nuvem cada visita baixaria tudo de novo."""
    arquivo = lugar.arquivo_do_predio(predio, caminho)
    if arquivo is None:
        pasta = lugar.pasta_do_predio(predio)
        return JSONResponse({'detail': 'Not Found'} if (pasta / 'index.html').is_file()
                            else {'erro': 'predio_nao_instalado', 'predio': predio, 'pasta': str(pasta)}, status_code=404)
    resposta = FileResponse(arquivo, media_type=nuvem.tipo_do_arquivo(arquivo) or 'application/octet-stream',
                            headers={'Cache-Control': 'no-cache'}, stat_result=arquivo.stat())
    marca = resposta.headers['etag']
    if tenho and marca in tenho:
        return Response(status_code=304, headers={'ETag': marca, 'Cache-Control': 'no-cache'})
    return resposta


def _porta_do_predio(predio: str) -> None:
    @app.get(f'/{predio}', include_in_schema=False)
    async def porta():
        return RedirectResponse(f'/{predio}/')

    @app.get(f'/{predio}/{{caminho:path}}', include_in_schema=False)
    async def abrir(caminho: str, request: Request):
        return _abrir_predio(predio, caminho, request.headers.get('if-none-match'))


for _predio in lugar.PREDIOS:
    _porta_do_predio(_predio)


@app.get('/predios')
async def ver_predios():
    """Os lugares em 3D e quais estão neste computador. Fica no PC (casa.FICA), como eles."""
    return lugar.predios()


# — O mundo em andares: quem inventa e quem fala por lá (docs/ESCRITORIO.md) ——————————
class PedidoDoMundo(BaseModel):
    pedido: str = Field(min_length=1, max_length=lugar.MUNDO_MAX)


@app.get('/mundo/cerebro')
async def cerebro_do_mundo():
    """Quem vai pensar pelo mundo: o primeiro cérebro da ordem dele que está no ar. None: ele improvisa."""
    return {'nome': next((l['rotulo'] for l in mesa.lugares()), None)}


@app.post('/mundo/pensa')
async def pensar_pelo_mundo(corpo: PedidoDoMundo):
    """Um pedido do mundo, em JSON. Vale qualquer cérebro: se um não responde, o próximo da ordem tenta."""
    try:
        texto, quem = await mesa.alguem('mundo', lugar.MUNDO, corpo.pedido)
    except mesa.Nao as e:
        return JSONResponse({'detail': str(e)}, status_code=503)
    resposta = mesa.so_o_json(texto)
    if resposta is None:
        return JSONResponse({'detail': f'{cerebros.NOMES[quem]} respondeu fora do formato'}, status_code=502)
    return {'resposta': resposta, 'quem': cerebros.NOMES[quem]}


@app.get('/agentes')
async def listar_agentes():
    return {'agentes': [_agente_na_tela(a) for a in banco.agentes()]}


@app.post('/agentes')
async def criar_agente(corpo: Agente):
    try:
        campos = agentes.validar(corpo.nome, corpo.cargo, corpo.instrucoes, corpo.cerebro, equipe=corpo.equipe, so_olha=bool(corpo.so_olha))
    except agentes.Invalido as e:
        return _agente_invalido(e)
    return _agente_na_tela(banco.criar_agente(**campos))


@app.put('/agentes/{id_}')
async def mudar_agente(id_: int, corpo: Agente):
    if not (antes := banco.agente(id_)):
        return JSONResponse({'erro': 'agente_inexistente'}, status_code=404)
    try:
        campos = agentes.validar(corpo.nome, corpo.cargo, corpo.instrucoes, corpo.cerebro, id_, corpo.equipe or antes['equipe'],
                                 antes['so_olha'] if corpo.so_olha is None else corpo.so_olha)
    except agentes.Invalido as e:
        return _agente_invalido(e)
    return _agente_na_tela(banco.mudar_agente(id_, **campos))


@app.delete('/agentes/{id_}/licoes/{licao}')
async def tirar_licao_do_agente(id_: int, licao: int):
    return {'ok': banco.tirar_licao('agente', id_, licao)}


@app.delete('/agentes/{id_}')
async def apagar_agente(id_: int):
    if agentes.estado(agentes.vez_de_agora(id_)) in ('trabalhando', 'esperando'):
        return JSONResponse({'erro': 'agente_trabalhando'}, status_code=409)
    if not banco.apagar_agente(id_):
        return JSONResponse({'erro': 'agente_inexistente'}, status_code=404)
    return {'ok': True}


@app.get('/agentes/{id_}/vezes')
async def vezes_do_agente(id_: int):
    volta = {m['conversa']: m for m in banco.missoes() if m['volta'] is not None}
    return {'vezes': [{**v, 'estado': agentes.estado(v), 'volta': (m := volta.get(v['conversa'])) and m['volta'], 'motivo': m and m['motivo']} for v in banco.vezes(id_)]}


@app.delete('/agentes/vezes/{conversa}/volta')
async def nao_voltar(conversa: int):
    """Ele desistiu do trabalho que ia voltar sozinho (missoes.py)."""
    m = banco.missao(conversa)
    if not m or m['volta'] is None:
        return JSONResponse({'erro': 'nao_existe'}, status_code=404)
    return {'ok': banco.fechar_missao(conversa, 'parou')}


@app.post('/agentes/{id_}/chamar')
async def chamar_agente(id_: int, corpo: PedidoAoAgente):
    """Põe o agente pra trabalhar no fundo; a conversa volta na hora."""
    a = banco.agente(id_)
    if not a:
        return JSONResponse({'erro': 'agente_inexistente'}, status_code=404)
    if not corpo.pedido.strip():
        return JSONResponse({'erro': 'sem_pedido'}, status_code=400)
    return {'conversa': await agentes.mandar(a, corpo.pedido.strip(), privada=corpo.privada)}


# — Documentos (.docx, .xlsx, .pptx, .pdf) ————————————————————————————————————
@app.get('/documentos')
async def ler_documentos():
    """As bibliotecas que as skills de documento usam estão prontas? (documentos.py)
    E o LibreOffice (escritorio.py): pronto, baixando (fase e bytes) ou o erro."""
    from . import documentos, escritorio
    return {**documentos.estado(), 'libreoffice': escritorio.estado()}


@app.post('/documentos/libreoffice')
async def preparar_libreoffice():
    """Adianta o download do LibreOffice (senão, vem sozinho no primeiro pedido).
    Volta na hora; a tela acompanha pelo GET /documentos."""
    from . import escritorio
    if not escritorio.pode_preparar():
        return JSONResponse({'erro': 'nao_da', 'motivo': 'aqui o Solis não baixa o LibreOffice sozinho'},
                            status_code=400)
    escritorio.preparar_no_fundo()
    await asyncio.sleep(0.05)
    return escritorio.estado()


@app.post('/documentos/preparar')
async def preparar_documentos():
    """Baixa e instala as bibliotecas numa pasta do Solis (npm e PyPI). O
    Matheus clicou em Configurações; demora um ou dois minutos."""
    from . import documentos
    try:
        r = await asyncio.to_thread(documentos.preparar)
    except documentos.PrepararFalhou as e:
        banco.registrar_acao(None, 'preparar_documentos', {}, f'não deu: {e}', False)
        return JSONResponse({'erro': 'nao_deu', 'motivo': str(e)}, status_code=502)
    banco.registrar_acao(None, 'preparar_documentos', {}, 'bibliotecas instaladas em ' + r['pasta'], True)
    return r


class Abrir(BaseModel):
    caminho: str
    # Mostrar na pasta (o Explorer com o arquivo selecionado), em vez de abrir.
    pasta: bool = False


def _onde_o_solis_trabalha(p: Path) -> bool:
    """A pasta de trabalho, as pastas autorizadas e as de projeto já abertas."""
    from . import agente
    return agente._dentro(str(p)) or any(
        p.resolve().is_relative_to(Path(r).resolve()) for r in banco.projetos_recentes(50) if Path(r).is_dir())


ARTEFATO_MAX = 5_000_000


@app.get('/arquivos/conteudo')
async def conteudo_artefato(caminho: str):
    """O conteúdo de um artefato (página .html, imagem .svg) que o Claude
    criou, pro painel ao lado da conversa — que roda num iframe isolado, sem
    acesso ao Solis. Só .html e .svg, e só de onde o Solis trabalha."""
    p = Path(mala.aqui(caminho))
    if p.suffix.lower() not in ('.html', '.htm', '.svg') or not p.is_file():
        return JSONResponse({'erro': 'nao_e_artefato'}, status_code=400)
    if not _onde_o_solis_trabalha(p):
        return JSONResponse({'erro': 'fora_das_pastas'}, status_code=403)
    if p.stat().st_size > ARTEFATO_MAX:
        return JSONResponse({'erro': 'grande_demais'}, status_code=413)
    return {'tipo': 'svg' if p.suffix.lower() == '.svg' else 'html',
            'texto': p.read_text(encoding='utf-8', errors='replace')}


@app.get('/arquivos/baixar')
async def baixar_arquivo(caminho: str):
    """Um documento que o Solis criou aqui no servidor, pro celular ou pro PC. As mesmas regras do abrir."""
    from . import documentos
    p = Path(mala.aqui(caminho))
    if _so_servidor() or p.suffix.lower() not in documentos.EXTENSOES or not p.is_file() or not _onde_o_solis_trabalha(p):
        return JSONResponse({'erro': 'nao_achado'}, status_code=404)
    return FileResponse(p, filename=p.name, headers={'Cache-Control': 'private, no-store'})


@app.post('/arquivos/abrir')
async def abrir_arquivo(corpo: Abrir):
    """Abre um documento que o Claude criou no programa do Windows (ou mostra
    na pasta). Só documento, e só de onde o Solis trabalha: a pasta de
    trabalho, as pastas autorizadas e as de projeto já abertas."""
    from . import documentos
    p = Path(corpo.caminho)
    if casa.na_nuvem() and not p.is_file():  # o Solis criou lá: vem pra cá e abre no programa do PC
        try:
            p = await casa.trazer_arquivo(corpo.caminho) or p
        except (httpx.HTTPError, casa.NaoMudou) as e:
            return JSONResponse({'erro': 'nao_abre', 'motivo': casa._motivo(e)}, status_code=503)
    if not _onde_o_solis_trabalha(p):
        return JSONResponse({'erro': 'fora_das_pastas'}, status_code=403)
    try:
        documentos.abrir(str(p), corpo.pasta)
    except documentos.PrepararFalhou as e:
        return JSONResponse({'erro': 'nao_abre', 'motivo': str(e)}, status_code=400)
    return {'ok': True}


class Link(BaseModel):
    url: str


def link_valido(url: str) -> bool:
    """Só página da web (http ou https, com endereço), sem espaço nem
    caractere de controle: nunca arquivo, programa ou outro protocolo."""
    from urllib.parse import urlparse
    if len(url) > 4000 or any(c.isspace() or ord(c) < 32 for c in url):
        return False
    u = urlparse(url)
    return u.scheme in ('http', 'https') and bool(u.hostname)


@app.post('/link/abrir')
async def abrir_link(corpo: Link):
    """Abre um link no navegador padrão do Windows. A janela do app (Tauri)
    não abre link em nova janela: a tela manda os links por aqui."""
    import webbrowser
    if not link_valido(corpo.url):
        return JSONResponse({'erro': 'link_invalido'}, status_code=400)
    ok = await asyncio.to_thread(webbrowser.open, corpo.url, 2)
    return {'ok': bool(ok)}


# — Conectores da conta do claude.ai ——————————————————————————————————————————
@app.get('/conectores')
async def ler_conectores(atualizar: bool = False):
    """Os conectores da conta do claude.ai que o Claude do Solis usa (Agenda,
    Drive, Canva...): `nome`, `estado` (conectado, precisa_entrar, conectando,
    falhou), quantas `ferramentas` e quantas só leem. Ler sobe um CLI (alguns
    segundos); fica guardado 5 minutos, `atualizar` lê de novo."""
    try:
        from . import agente
    except ImportError:
        return JSONResponse({'erro': 'sem_sdk'}, status_code=503)
    try:
        return {'conectores': await agente.conectores(atualizar)}
    except agente.AgenteFalhou as e:
        return JSONResponse({'erro': 'nao_deu', 'motivo': str(e)}, status_code=502)


# — Skills ————————————————————————————————————————————————————————————————————
class SkillCorpo(BaseModel):
    nome: str
    descricao: str
    instrucoes: str
    para: list[str]


class SkillLigada(BaseModel):
    ligada: bool


@app.get('/skills')
async def listar_skills():
    """As skills: as suas (escritas no Solis ou à mão, pro Claude, pro Codex ou
    pros dois) e as da conta do claude.ai (`origem` conta ou anthropic), com
    `ligada` (desligar é só do Claude)."""
    from . import skills
    return {'skills': await asyncio.to_thread(skills.listar)}


@app.get('/skills/{nome}')
async def ler_skill(nome: str):
    from . import skills
    s = await asyncio.to_thread(skills.ler, nome)
    return s if s else JSONResponse({'erro': 'skill_inexistente'}, status_code=404)


async def _salvar_skill(corpo: SkillCorpo, antigo: str | None):
    from . import skills
    try:
        s = await asyncio.to_thread(skills.salvar, corpo.nome.strip(), corpo.descricao.strip(), corpo.instrucoes,
                                    corpo.para, antigo)
    except skills.SkillInvalida as e:
        return JSONResponse({'erro': 'skill_invalida', 'motivo': str(e)}, status_code=400)
    banco.registrar_acao(None, 'salvar_skill', {'nome': s['nome'], 'para': s['para'], 'antigo': antigo},
                         s['descricao'][:200], True)
    return s


@app.post('/skills')
async def criar_skill(corpo: SkillCorpo):
    return await _salvar_skill(corpo, None)


@app.put('/skills/{nome}')
async def editar_skill(nome: str, corpo: SkillCorpo):
    return await _salvar_skill(corpo, nome)


@app.delete('/skills/{nome}')
async def apagar_skill(nome: str):
    """Tira uma das suas do Claude e do Codex: a pasta vai pra lixeira do Solis."""
    from . import skills
    if not await asyncio.to_thread(skills.apagar, nome):
        return JSONResponse({'erro': 'skill_inexistente'}, status_code=404)
    banco.registrar_acao(None, 'apagar_skill', {'nome': nome}, 'pra lixeira do Solis', True)
    return {'ok': True}


@app.put('/skills/{nome}/ligada')
async def ligar_skill(nome: str, corpo: SkillLigada):
    from . import skills
    if nome not in {s['nome'] for s in await asyncio.to_thread(skills.listar)}:
        return JSONResponse({'erro': 'skill_inexistente'}, status_code=404)
    skills.ligar(nome, corpo.ligada)
    return {'ok': True}


# — Controle da tela ——————————————————————————————————————————————————————————
class TelaLigada(BaseModel):
    ligada: bool


@app.get('/tela')
async def ler_tela():
    """Se o Claude pode ver e controlar a tela (desligado até o Matheus ligar)."""
    from . import tela
    return {'ligada': tela.ligada(), 'disponivel': os.name == 'nt'}


@app.put('/tela')
async def ligar_tela(corpo: TelaLigada):
    from . import tela
    ligada = tela.ligar(corpo.ligada)
    banco.registrar_acao(None, 'controle_da_tela', {'ligada': corpo.ligada}, 'ligado' if ligada else 'desligado', True)
    return {'ligada': ligada, 'disponivel': os.name == 'nt'}


# — Os olhos: a câmera sob demanda e a memória da tela ———————————————————————
class Olhos(BaseModel):
    camera: bool | None = None
    memoria_tela: bool | None = None


def _olhos() -> dict:
    from . import camera, memoria_tela
    return {'camera': {'ligada': camera.ligada(), 'aberta': camera.aberta(), 'disponivel': os.name == 'nt'},
            'memoria_tela': {**memoria_tela.estado(), 'disponivel': os.name == 'nt'}}


@app.get('/olhos')
async def ler_olhos():
    """A câmera (ligada = pode abrir quando ele pede; aberta = agora) e a
    memória da tela (ligada, quantos segundos guarda, quantos quadros tem)."""
    return _olhos()


@app.put('/olhos')
async def mudar_olhos(corpo: Olhos):
    from . import camera, memoria_tela
    if corpo.camera is not None:
        camera.ligar(corpo.camera)
        banco.registrar_acao(None, 'camera', {'ligada': corpo.camera}, 'ligada' if corpo.camera else 'desligada', True)
    if corpo.memoria_tela is not None:
        memoria_tela.ligar(corpo.memoria_tela)
        banco.registrar_acao(None, 'memoria_tela', {'ligada': corpo.memoria_tela},
                             'ligada' if corpo.memoria_tela else 'desligada (o que estava guardado foi apagado)', True)
    return _olhos()


# — A lista "proibido" ——————————————————————————————————————————————————————————
class ProibidoMuda(BaseModel):
    categoria: str
    ligado: bool | None = None
    itens: list[dict] | None = None
    restaurar: bool = False


@app.get('/proibido')
async def ler_proibido():
    """Os grupos da lista "proibido" (senhas, banco, cartão e CPF, os seus): o
    que nenhum cérebro faz, nem com o ok do Matheus (proibido.py)."""
    from . import proibido
    return {'grupos': proibido.grupos()}


@app.put('/proibido')
async def mudar_proibido(corpo: ProibidoMuda):
    """Liga ou desliga um grupo, troca os itens ou volta ao padrão. Só pela tela:
    o terminal de um cérebro não chega aqui (proibido.conferir recusa)."""
    from . import proibido
    try:
        grupos = proibido.mudar(corpo.categoria, corpo.ligado, corpo.itens, corpo.restaurar)
    except ValueError as e:
        return JSONResponse({'erro': 'invalido', 'motivo': str(e)}, status_code=400)
    g = next(x for x in grupos if x['id'] == corpo.categoria)
    o_que = ('voltou ao padrão' if corpo.restaurar else
             f'{len(g["itens"])} itens' if corpo.itens is not None else 'ligado' if g['ligado'] else 'desligado')
    banco.registrar_acao(None, 'proibido', {'categoria': corpo.categoria}, f'{g["nome"]}: {o_que}', True)
    return {'grupos': grupos}


# — Agendas de fora (Google, Outlook) pelo link iCal ————————————————————————————
class NovaAgendaDeFora(BaseModel):
    nome: str = ''
    url: str


@app.get('/agendas-de-fora')
async def ler_agendas_de_fora():
    """As agendas de fora: o nome, o site e quantos compromissos (o link não sai)."""
    from . import agendas_de_fora
    return {'agendas': await asyncio.to_thread(agendas_de_fora.lista, True)}


@app.post('/agendas-de-fora')
async def por_agenda_de_fora(corpo: NovaAgendaDeFora):
    """Lê a agenda uma vez (confere o link) e guarda o link no cofre."""
    from . import agendas_de_fora
    try:
        nova = await asyncio.to_thread(agendas_de_fora.adicionar, corpo.nome, corpo.url)
    except agendas_de_fora.LinkInvalido as e:
        return JSONResponse({'erro': 'link_invalido', 'motivo': str(e)}, status_code=400)
    banco.registrar_acao(None, 'agenda_de_fora', {'nome': nova['nome']}, f'pôs a agenda {nova["nome"]} ({nova["site"]})', True)
    return {'agenda': nova, 'agendas': agendas_de_fora.lista()}


@app.delete('/agendas-de-fora/{id_}')
async def tirar_agenda_de_fora(id_: str):
    from . import agendas_de_fora
    if not agendas_de_fora.remover(id_):
        return JSONResponse({'erro': 'nao_existe'}, status_code=404)
    banco.registrar_acao(None, 'agenda_de_fora', {'id': id_}, 'tirou uma agenda de fora', True)
    return {'agendas': agendas_de_fora.lista()}


# — Uso da cota do Claude ————————————————————————————————————————————————————
@app.get('/uso')
async def ler_uso(atualizar: bool = False):
    """Quanto da cota do Claude já foi (a sessão de 5 horas, a semana) e quando
    volta, pelo /usage do CLI (não gasta cota). Guardado um minuto."""
    from . import uso
    if not cerebros.instalado('claude'):
        return JSONResponse({'erro': 'sem_claude'}, status_code=404)
    try:
        return await uso.ler(atualizar)
    except uso.UsoIndisponivel as e:
        return JSONResponse({'erro': 'nao_deu', 'motivo': str(e)}, status_code=502)


# — Estilos de resposta ———————————————————————————————————————————————————————
class EstiloEscolha(BaseModel):
    id: str


class EstiloCorpo(BaseModel):
    nome: str
    instrucoes: str


@app.get('/estilos')
async def listar_estilos():
    """O estilo de resposta escolhido (`atual`) e os estilos: os prontos (Normal,
    Conciso, Explicativo, Formal) e os do Matheus (`seu`)."""
    return estilos.listar()


@app.put('/estilos/atual')
async def escolher_estilo(corpo: EstiloEscolha):
    try:
        return estilos.escolher(corpo.id)
    except estilos.EstiloInvalido:
        return JSONResponse({'erro': 'estilo_inexistente'}, status_code=404)


@app.post('/estilos')
async def criar_estilo(corpo: EstiloCorpo):
    try:
        return estilos.salvar(corpo.nome, corpo.instrucoes)
    except estilos.EstiloInvalido as e:
        return JSONResponse({'erro': 'estilo_invalido', 'motivo': str(e)}, status_code=400)


@app.put('/estilos/{id_}')
async def editar_estilo(id_: str, corpo: EstiloCorpo):
    try:
        return estilos.salvar(corpo.nome, corpo.instrucoes, id_)
    except estilos.EstiloInvalido as e:
        return JSONResponse({'erro': 'estilo_invalido', 'motivo': str(e)}, status_code=400)


@app.delete('/estilos/{id_}')
async def apagar_estilo(id_: str):
    if not estilos.apagar(id_):
        return JSONResponse({'erro': 'estilo_inexistente'}, status_code=404)
    return {'ok': True}


# — Servidores MCP ———————————————————————————————————————————————————————————
class ServidorCorpo(BaseModel):
    nome: str
    tipo: str
    comando: str = ''
    url: str = ''
    variaveis: str = ''
    para: list[str]


@app.get('/mcp')
async def listar_servidores_mcp():
    """Os servidores MCP do Claude (configuração de usuário do Claude Code) e do
    GPT (Codex): os seus, o da memória do Solis e os internos do Codex, com
    `para` e as `ferramentas` da última conferida."""
    from . import servidores_mcp
    return {'servidores': await asyncio.to_thread(servidores_mcp.listar), 'ficaram': banco.ajuste(servidores_mcp.FICARAM) or []}


@app.delete('/mcp/ficaram')
async def esquecer_os_que_ficaram():
    """O aviso dos que não vieram na mudança some da tela."""
    from . import servidores_mcp
    banco.apagar_ajuste(servidores_mcp.FICARAM)
    return {'ok': True}


@app.get('/batimento')
async def ver_batimento():
    from . import batimento
    return batimento.pra_tela()


@app.put('/batimento')
async def ligar_batimento(corpo: dict):
    """{"endereco": "https://..."}: o servidor bate nele a cada 5 minutos, e quem hospeda avisa quando as batidas param."""
    from . import batimento
    try:
        return await batimento.ligar(str(corpo.get('endereco') or ''))
    except batimento.NaoDeu as e:
        return JSONResponse({'erro': 'nao_deu', 'motivo': f'Não liguei: {e}.'}, status_code=400)


@app.delete('/batimento')
async def desligar_batimento():
    from . import batimento
    return batimento.desligar()


@app.get('/mcp/{nome}')
async def ler_servidor_mcp(nome: str):
    from . import servidores_mcp
    s = await asyncio.to_thread(servidores_mcp.ler, nome)
    return s if s else JSONResponse({'erro': 'servidor_inexistente'}, status_code=404)


async def _salvar_servidor(corpo: ServidorCorpo, antigo: str | None):
    from . import servidores_mcp
    try:
        s = await asyncio.to_thread(servidores_mcp.salvar, corpo.nome.strip(), corpo.tipo, corpo.comando,
                                    corpo.url.strip(), corpo.variaveis, corpo.para, antigo)
    except servidores_mcp.ServidorInvalido as e:
        return JSONResponse({'erro': 'servidor_invalido', 'motivo': str(e)}, status_code=400)
    # O registro de ações guarda sem os valores das variáveis (chave de API).
    banco.registrar_acao(None, 'salvar_servidor_mcp', {'nome': s['nome'], 'para': s['para'], 'antigo': antigo},
                         s['comando'] or s['url'], True)
    return s


@app.post('/mcp')
async def criar_servidor_mcp(corpo: ServidorCorpo):
    return await _salvar_servidor(corpo, None)


@app.put('/mcp/{nome}')
async def editar_servidor_mcp(nome: str, corpo: ServidorCorpo):
    return await _salvar_servidor(corpo, nome)


@app.delete('/mcp/{nome}')
async def remover_servidor_mcp(nome: str):
    from . import servidores_mcp
    try:
        ok = await asyncio.to_thread(servidores_mcp.remover, nome)
    except servidores_mcp.ServidorInvalido as e:
        return JSONResponse({'erro': 'servidor_invalido', 'motivo': str(e)}, status_code=400)
    if not ok:
        return JSONResponse({'erro': 'servidor_inexistente'}, status_code=404)
    banco.registrar_acao(None, 'remover_servidor_mcp', {'nome': nome}, 'removido', True)
    return {'ok': True}


@app.post('/mcp/{nome}/conferir')
async def conferir_servidor_mcp(nome: str):
    """Conecta no servidor e lista as ferramentas (quantas, quantas só leem, ou o erro)."""
    from . import servidores_mcp
    try:
        return await servidores_mcp.conferir(nome)
    except servidores_mcp.ServidorInvalido:
        return JSONResponse({'erro': 'servidor_inexistente'}, status_code=404)


@app.post('/mcp/{nome}/entrar')
async def entrar_servidor_mcp(nome: str, request: Request):
    """Começa o login (OAuth) num servidor por endereço: devolve `url`, a
    página de login, pra tela abrir no navegador. O serviço volta pra
    /mcp/oauth/volta; a tela acompanha por GET /mcp/{nome}/entrar."""
    from . import mcp_oauth, servidores_mcp
    s = await asyncio.to_thread(servidores_mcp.ler, nome)
    if not s or s['tipo'] != 'endereco':
        return JSONResponse({'erro': 'servidor_inexistente'}, status_code=404)
    volta = str(request.base_url).rstrip('/') + mcp_oauth.VOLTA
    try:
        url = await mcp_oauth.comecar(nome, s['url'], volta, ao_terminar=servidores_mcp.depois_de_entrar)
    except mcp_oauth.PrecisaEntrar as e:
        return JSONResponse({'erro': 'login', 'motivo': str(e)}, status_code=400)
    banco.registrar_acao(None, 'entrar_servidor_mcp', {'nome': nome}, s['url'], True)
    # O navegador padrão do Windows, aberto pelo servidor do Solis (a janela do
    # app não abre página de fora). A tela também recebe o endereço.
    await asyncio.to_thread(_abrir_no_navegador, url)
    return {'url': url}


def _abrir_no_navegador(url: str) -> None:
    import webbrowser
    webbrowser.open(url)


@app.get('/mcp/{nome}/entrar')
async def situacao_do_login_mcp(nome: str):
    from . import mcp_oauth
    return mcp_oauth.situacao(nome)


@app.get('/mcp/oauth/volta')
async def volta_do_login_mcp(code: str | None = None, state: str | None = None, error: str | None = None):
    """Pra onde o serviço manda o navegador depois do login: entrega o código
    pro Solis terminar e diz ao Matheus que pode voltar."""
    from html import escape

    from fastapi.responses import HTMLResponse

    from . import mcp_oauth
    nome = mcp_oauth.voltou(state, code, error)
    if nome is None:
        texto = 'Esse login não estava sendo esperado pelo Solis (ou já terminou). Tente "Entrar" de novo.'
    elif error:
        texto = f'O serviço recusou o login em "{nome}". Pode fechar esta aba e tentar de novo no Solis.'
    else:
        texto = f'Pronto: o Solis entrou em "{nome}". Pode fechar esta aba e voltar pro Solis.'
    return HTMLResponse('<!doctype html><meta charset="utf-8"><title>Solis</title>'
                        '<body style="font-family:system-ui,sans-serif;margin:15vh auto;max-width:32rem;'
                        f'padding:0 1rem;line-height:1.5">{escape(texto)}</body>')


# — Hooks do Claude (hooks.py) —————————————————————————————————————————————————
class HookCorpo(BaseModel):
    evento: str
    ferramenta: str = ''
    comando: str
    tempo: float | None = None


@app.get('/hooks')
async def listar_hooks():
    """Os hooks do Claude (~/.claude/settings.json) e os eventos que a tela oferece."""
    from . import hooks
    try:
        lista = await asyncio.to_thread(hooks.listar)
    except hooks.HookInvalido as e:
        return JSONResponse({'erro': 'hook_invalido', 'motivo': str(e)}, status_code=409)
    return {'hooks': lista, 'eventos': [{'id': k, 'rotulo': v, 'ferramenta': k in hooks.COM_FERRAMENTA}
                                        for k, v in hooks.EVENTOS.items()]}


async def _salvar_hook(corpo: HookCorpo, antigo: str | None):
    from . import hooks
    try:
        h = await asyncio.to_thread(hooks.salvar, corpo.evento, corpo.ferramenta, corpo.comando, corpo.tempo, antigo)
    except hooks.HookInvalido as e:
        return JSONResponse({'erro': 'hook_invalido', 'motivo': str(e)}, status_code=400)
    banco.registrar_acao(None, 'salvar_hook', {'evento': h['evento'], 'ferramenta': h['ferramenta'], 'antigo': antigo},
                         h['comando'], True)
    return h


@app.post('/hooks')
async def criar_hook(corpo: HookCorpo):
    return await _salvar_hook(corpo, None)


@app.post('/hooks/testar')
async def testar_hook(corpo: HookCorpo):
    """Roda o comando do hook uma vez, como o Claude Code rodaria (o Git Bash,
    o exemplo do evento na entrada), sem salvar: o código de saída e o que ele
    escreveu, com o efeito em português. O Matheus clicou em Testar: roda de
    verdade, então fica no registro de ações."""
    from . import hooks
    try:
        r = await asyncio.to_thread(hooks.testar, corpo.evento, corpo.ferramenta, corpo.comando, corpo.tempo)
    except hooks.HookInvalido as e:
        return JSONResponse({'erro': 'hook_invalido', 'motivo': str(e)}, status_code=400)
    banco.registrar_acao(None, 'testar_hook', {'evento': corpo.evento, 'ferramenta': corpo.ferramenta},
                         corpo.comando, r['codigo'] == 0)
    return r


@app.put('/hooks/{id_}')
async def editar_hook(id_: str, corpo: HookCorpo):
    return await _salvar_hook(corpo, id_)


@app.delete('/hooks/{id_}')
async def remover_hook(id_: str):
    from . import hooks
    try:
        h = await asyncio.to_thread(hooks.remover, id_)
    except hooks.HookInvalido as e:
        return JSONResponse({'erro': 'hook_invalido', 'motivo': str(e)}, status_code=404)
    banco.registrar_acao(None, 'remover_hook', {'evento': h['evento'], 'ferramenta': h['ferramenta']}, h['comando'], True)
    return {'ok': True}


# — Navegador do Claude ————————————————————————————————————————————————————————
class EscolhaNavegador(BaseModel):
    navegador: str


@app.get('/navegador')
async def ler_navegador():
    """Qual navegador o Claude usa (`escolhido`: chrome, msedge ou None), os
    que estão no PC, se está `desligado` e se a janela está `aberto`."""
    from . import navegador
    return navegador.estado()


@app.put('/navegador')
async def escolher_navegador(corpo: EscolhaNavegador):
    """chrome, msedge ou desligado. Trocar fecha a janela do outro."""
    from . import navegador
    try:
        r = await asyncio.to_thread(navegador.escolher, corpo.navegador)
    except ValueError:
        return JSONResponse({'erro': 'navegador_invalido'}, status_code=400)
    banco.registrar_acao(None, 'escolher_navegador', {'navegador': corpo.navegador}, corpo.navegador, True)
    return r


class ChaveNavegador(BaseModel):
    chave: str = ''


@app.put('/navegador/chave')
async def guardar_chave_navegador(corpo: ChaveNavegador):
    """A chave da extensão do Playwright (o Matheus cola): com ela, o navegador
    de sempre liga sem pedir. Vazia apaga. Vai pro cofre; nunca volta pela API."""
    from . import navegador
    r = await asyncio.to_thread(navegador.guardar_chave, corpo.chave)
    banco.registrar_acao(None, 'chave_navegador', {}, 'guardada' if corpo.chave.strip() else 'apagada', True)
    return r


@app.post('/navegador/abrir')
async def abrir_navegador():
    """Abre a janela do navegador do Solis — pra entrar nas contas que o Claude
    vai usar (os logins ficam no perfil do Solis)."""
    from . import navegador
    try:
        await asyncio.to_thread(navegador.abrir)
    except navegador.NavegadorFalhou as e:
        return JSONResponse({'erro': 'nao_abriu', 'motivo': str(e)}, status_code=503)
    return navegador.estado()


# — Git da pasta de projeto ————————————————————————————————————————————————————
def _pasta_git(conversa: int) -> str | None:
    return banco.projeto_da_conversa(conversa)['pasta']


async def _git_acao(conversa: int, nome: str, funcao, *args):
    """Commit, push e PR: o Matheus clicou; vai pro registro de ações."""
    from . import git
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    pasta = _pasta_git(conversa)
    if not pasta:
        return JSONResponse({'erro': 'sem_projeto'}, status_code=400)
    try:
        r = await asyncio.to_thread(funcao, pasta, *args)
    except git.GitFalhou as e:
        banco.registrar_acao(conversa, f'git_{nome}', {'pasta': pasta}, f'não deu: {e}', False)
        return JSONResponse({'erro': 'git', 'motivo': str(e)}, status_code=400)
    banco.registrar_acao(conversa, f'git_{nome}', {'pasta': pasta, **({'mensagem': args[0]} if args else {})},
                         json.dumps(r, ensure_ascii=False), True)
    return r


@app.get('/conversas/{conversa}/git')
async def ler_git(conversa: int):
    """O git da pasta de projeto: ramo, upstream, à frente/atrás e os arquivos
    mudados com as linhas. `repo: false` sem projeto ou fora de um repositório."""
    from . import git
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    pasta = _pasta_git(conversa)
    if not pasta:
        return {'repo': False}
    try:
        return await asyncio.to_thread(git.estado, pasta)
    except git.GitFalhou as e:
        return JSONResponse({'erro': 'git', 'motivo': str(e)}, status_code=400)


@app.get('/conversas/{conversa}/git/diff')
async def ler_git_diff(conversa: int, arquivo: str):
    from . import git
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    pasta = _pasta_git(conversa)
    if not pasta:
        return JSONResponse({'erro': 'sem_projeto'}, status_code=400)
    try:
        return {'diff': await asyncio.to_thread(git.diff, pasta, arquivo)}
    except git.GitFalhou as e:
        return JSONResponse({'erro': 'git', 'motivo': str(e)}, status_code=400)


class Commit(BaseModel):
    mensagem: str


@app.post('/conversas/{conversa}/git/commit')
async def git_commit(conversa: int, corpo: Commit):
    """Tudo que mudou num commit, com a mensagem. Os hooks do projeto rodam."""
    from . import git
    return await _git_acao(conversa, 'commit', git.commit, corpo.mensagem)


@app.post('/conversas/{conversa}/git/push')
async def git_push(conversa: int, mesmo_assim: bool = False):
    """Antes de enviar, o Guardião (guardiao.py): com algo grave, para e devolve o que
    achou; `mesmo_assim` é ele tendo lido e escolhido enviar."""
    from . import git, guardiao
    pasta = _pasta_git(conversa) if banco.existe(conversa) else None
    if pasta and not mesmo_assim:
        r = await asyncio.to_thread(guardiao.conferir, pasta)
        if r['graves']:
            return JSONResponse({'erro': 'guardiao', 'motivo': 'O Guardião achou algo grave.', 'guardiao': r}, status_code=409)
    return await _git_acao(conversa, 'push', git.push)


@app.post('/conversas/{conversa}/git/pr')
async def git_pr(conversa: int):
    """O PR do ramo atual: pela API, com o GitHub ligado no Solis; sem ele, pelo gh do computador (instalado e logado)."""
    from . import git, github
    if github.token() and (pasta := _pasta_git(conversa) if banco.existe(conversa) else None) and github.remoto(pasta):
        try:
            return await github.abrir_pr(pasta)
        except (github.NaoDeu, git.GitFalhou) as e:
            return JSONResponse({'erro': 'git', 'motivo': str(e)}, status_code=400)
    return await _git_acao(conversa, 'pr', git.pr)


# — Segundo plano ——————————————————————————————————————————————————————————————
@app.get('/conversas/{conversa}/fundo')
async def ler_fundo(conversa: int):
    """Os comandos que o Claude deixou rodando em segundo plano nesta conversa,
    com o fim da saída, e a resposta que ele começou sozinho quando um acabou
    (`resposta`: texto e etapas até agora; null se não há). A tela lê isto a
    cada 1,5 s enquanto houver algo — não há stream aberto pra isso."""
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    try:
        from . import agente
    except ImportError:
        return {'comandos': agentes.no_fundo_de(conversa), 'resposta': None, 'aprovacoes': []}
    f = await asyncio.to_thread(agente.fundo, conversa)
    return {**f, 'comandos': f['comandos'] + agentes.no_fundo_de(conversa)}


@app.post('/conversas/{conversa}/fundo/{tarefa}/parar')
async def parar_fundo(conversa: int, tarefa: str):
    from . import agente
    if tarefa.startswith('agente-') and any(f['id'] == tarefa for f in agentes.no_fundo_de(conversa)):
        agentes.parar(int(tarefa.removeprefix('agente-')))
        return {'ok': True}
    if not await agente.parar_fundo(conversa, tarefa):
        return JSONResponse({'erro': 'nada_rodando'}, status_code=404)
    return {'ok': True}


# — Voltar atrás ———————————————————————————————————————————————————————————————
class Volta(BaseModel):
    # A fala da pessoa: os arquivos voltam a como estavam antes dela.
    desde: int
    # Só dizer o que voltaria (a tela mostra antes de confirmar).
    simular: bool = False
    # A conversa volta junto: a fala `desde` e o que veio depois saem.
    conversa: bool = False


@app.get('/conversas/{conversa}/voltar')
async def ler_volta(conversa: int):
    """A última fala depois da qual o Claude mudou arquivo: dela pra trás, toda
    fala da pessoa tem o "voltar atrás" (null: nada pra voltar)."""
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    # A do Claude (o checkpoint do CLI) ou a dos outros cérebros (as cópias do corpo).
    ultimas = [u for u in (banco.ultimo_ponto_mudado(conversa), banco.ultima_copia(conversa),
                           banco.ultima_operacao(conversa)) if u is not None]
    return {'ultima': max(ultimas) if ultimas else None}


@app.post('/conversas/{conversa}/voltar')
async def voltar_atras(conversa: int, corpo: Volta):
    """O que o Claude mudou nos arquivos da fala `desde` em diante volta — pelo
    próprio CLI (agente.voltar). Comandos que ele rodou não voltam."""
    if not banco.existe(conversa):
        return JSONResponse({'erro': 'conversa_inexistente'}, status_code=404)
    if conversa in _paradas:
        return JSONResponse({'erro': 'respondendo'}, status_code=409)
    if corpo.conversa and not banco.mensagem_da_pessoa(conversa, corpo.desde):
        return JSONResponse({'erro': 'mensagem_inexistente'}, status_code=404)
    pontos = banco.pontos_desde(conversa, corpo.desde)
    copias = banco.copias_desde(conversa, corpo.desde)
    operacoes = banco.operacoes_desde(conversa, corpo.desde)
    r = {'arquivos': [], 'mais': 0, 'menos': 0, 'erros': []}

    async def do_claude():
        from . import agente
        return await agente.voltar(pontos, simular=corpo.simular)

    async def dos_outros():
        # As edições da Groq, do Gemini... pelo corpo (editar.py): as cópias do Solis.
        from . import editar
        return await asyncio.to_thread(editar.voltar, copias, corpo.simular)

    async def movidos():
        # Mover, copiar e apagar (organizar.py), de qualquer cérebro.
        from . import organizar
        return await asyncio.to_thread(organizar.voltar, operacoes, corpo.simular)

    # Um arquivo que o Claude e outro cérebro mudaram tem que terminar como
    # estava antes da PRIMEIRA mudança: volta antes quem começou depois. Na
    # mesma fala, o mover desfaz antes das edições (editar e depois renomear é o
    # mais comum: o arquivo volta pro nome de antes, e aí o texto de antes).
    partes = [(min(p['mensagem'] for p in pontos), 0, do_claude)] if pontos else []
    if copias:
        partes.append((banco.primeira_copia(conversa, corpo.desde), 0, dos_outros))
    if operacoes:
        partes.append((banco.primeira_operacao(conversa, corpo.desde), 1, movidos))
    for _, _, parte in sorted(partes, key=lambda x: (x[0], x[1]), reverse=True):
        try:
            uma = await parte()
        except Exception as e:  # noqa: BLE001 — o CLI do Claude falhou: vira 502, como antes
            return JSONResponse({'erro': 'nao_deu', 'motivo': str(e)[:300]}, status_code=502)
        r['arquivos'] += [a for a in uma['arquivos'] if a not in r['arquivos']]
        r['mais'] += uma['mais']
        r['menos'] += uma['menos']
        r['erros'] += uma['erros']
    if corpo.simular:
        return r
    if (pontos or copias or operacoes) and not r['erros']:
        banco.limpar_pontos(conversa, corpo.desde)
    if r['arquivos']:
        automacoes.nao_e_novo(r['arquivos'])
        banco.registrar_acao(conversa, 'voltar_atras', {'desde': corpo.desde, 'arquivos': r['arquivos']},
                             f'voltaram {len(r["arquivos"])} arquivo(s)', not r['erros'])
    if corpo.conversa and not r['erros']:
        # Com erro, a conversa fica: é nela que se vê o que não voltou.
        banco.apagar_desde(conversa, corpo.desde)
        banco.esquecer_sessao_claude(conversa)
    return r


async def _ate_parar(aguardavel, parar: asyncio.Event | None):
    """(resultado, False) — ou (None, True) se o Matheus parou antes. Parar
    cancela o que estava esperando: o modelo, o CLI ou a sessão do Claude, que
    é interrompida (agente._interromper)."""
    tarefa = asyncio.ensure_future(aguardavel)
    if parar is None:
        return await tarefa, False
    espera = asyncio.ensure_future(parar.wait())
    try:
        await asyncio.wait({tarefa, espera}, return_when=asyncio.FIRST_COMPLETED)
    finally:
        espera.cancel()
    if tarefa.done():
        return tarefa.result(), False
    tarefa.cancel()
    with contextlib.suppress(BaseException):
        await tarefa
    return None, True


# "Arruma o teste e me liga quando terminar": no recado, só "Arruma o teste".
_ME_AVISA = re.compile(r'(?i)[\s,;.]*(?:\be )?(?:\bdepois )?\b(?:me (?:lig|telefon|mand|avis|envi|cham)\w*|(?:lig|mand|envi)\w* (?:pra|para) mim)\b[^.!?\n]*?'
                       r'\b(?:quando|assim que|depois que|logo que|ao) [^.!?\n]*[.!]?')
LONGA = 3 * 60  # s; PROVISÓRIO. Uma resposta que levou isto: ele já saiu da frente
# "Quando terminar", "assim que ele acabar", "quando ficar pronto"; e não "quando o jogo terminar".
_NO_FIM = re.compile(r'(?i)\b(?:quando|assim que|depois que|logo que|ao)\b(?: (?:voc[êe]s?|vc|tu|isso|isto|tudo|ele|ela|eles|j[áa]|o trabalho|a tarefa|a pesquisa|o c[óo]digo)){0,2} '
                     r'(?:termin\w+|acab\w+|conclu\w+|(?:fic\w+|estiver) pront\w*)')


def avisa_no_fim(pedido: str, segundos: float) -> tuple[bool, bool]:
    """(manda mensagem, liga): ele pediu "me manda no zap quando terminar" ou "me liga quando acabar", ou a resposta demorou."""
    pediu = bool(_NO_FIM.search(pedido))
    liga = pediu and bool(ligacao.QUANDO.search(pedido))
    return segundos >= LONGA or liga or pediu and bool(whatsapp.QUANDO.search(pedido) or telegram.QUANDO.search(pedido)), liga


def _nao_foi(pedido: str, resposta: str, feitas: set[str]) -> str:
    """O que o Solis acrescenta quando a resposta prometeu uma mensagem ou uma ligação que não vai sair. Vazio: está tudo certo."""
    manda, liga = avisa_no_fim(pedido, 0)
    if manda:  # no fim quem manda é o Solis, e não o cérebro: só falha se o caminho estiver desligado
        falta = 'A ligação ainda não está ativada. Ative' if liga and not ligacao.ligado() else \
            'Nem o WhatsApp nem o Telegram estão ligados. Ligue um deles' if not liga and not whatsapp.ligado() and not telegram.ligado() else ''
        return f'\n\n{falta} em Configurações → Celular e servidor.' if falta and 'Configurações' not in resposta else ''
    if assuntos.fingiu_mandar(pedido, resposta, feitas):
        return '\n\nConferi aqui, e nada foi mandado. Peça de novo, que eu mando.'
    if assuntos.fingiu_ligar(pedido, resposta, feitas):
        return '\n\nConferi aqui, e a ligação não saiu. Peça de novo, que eu ligo.'
    return ''


async def _contar_o_fim(conversa: int, pedido: str, dados: dict, manda: bool, liga: bool) -> None:
    if agentes.no_fundo_de(conversa):
        return  # quem está trabalhando é um agente: ele avisa quando terminar
    privada, falhou = banco.tem_privada(conversa), bool(dados.get('cortada'))
    limpo = ' '.join((_ME_AVISA.sub('', pedido, count=1).strip() or pedido).split())
    nome = 'uma resposta' if privada else f'"{limpo if len(limpo) <= 60 else limpo[:59].rstrip() + "…"}"'
    ultima = banco.mensagens(conversa)[-1:]
    texto = ultima[0]['texto'] if ultima and ultima[0]['papel'] == 'solis' and not privada else ''
    if manda:
        curto = f'{"Parei no meio de" if falhou else "Terminei"} {nome}.'
        await avisos.mostrar('Solis', curto, f'fim-{conversa}-{dados.get("mensagem")}', tipo='falha' if falhou else 'trabalho',
                             inteiro=f'{curto} {texto}'.strip(), conversa=conversa, so_longe=True)
    if liga and ligacao.ligado():
        ligacao.no_fundo(f'{"Parei no meio de" if falhou else "Terminei"} {nome}.')


async def _responder(
    etapas: Etapas,
    modelo: str,
    conversa: int,
    texto: str,
    ordem: list[str],
    forcado: bool,
    mensagem_id: int,
    voz: bool = False,
    anexos: list[dict] | None = None,
    pesquisa: bool = False,
    agendada: str = '',
    agente_: dict | None = None,
    so_agora: dict[str, str] | None = None,
) -> None:
    resposta_id = antes_de_mexer = None
    parar = _paradas.get(conversa)
    comecou = time.monotonic()
    whatsapp._da_conversa.discard(conversa)

    def fim(**dados):
        # A resposta acabou: a tela libera o campo aqui, e o servidor também —
        # editar e refazer não esperam o título e o aprendizado, que seguem.
        etapas.marcar('fim', **dados)
        trabalhando.acabou(conversa, etapas)
        if not (agente_ or agendada or voz or dados.get('parada')):
            manda, liga = avisa_no_fim(texto, time.monotonic() - comecou)
            manda = manda and not canal.qual()  # ele recebe a resposta inteira no lugar de onde pediu
            if (manda or liga) and avisos.ligados():
                # As ferramentas que ele já usou nesta resposta não se repetem no fim.
                usadas = assuntos.feitas(etapas.lista)
                t = asyncio.create_task(_contar_o_fim(conversa, texto, dados, manda, liga and 'me_ligar' not in usadas))
                _tarefas.add(t)
                t.add_done_callback(_tarefas.discard)
        if _paradas.get(conversa) is parar:
            _paradas.pop(conversa, None)

    agentes.laco = asyncio.get_running_loop()
    if voz:
        agentes.pela_voz.add(conversa)
    try:
        # Quem responde (personalidades.py): o chamado pelo nome, o dono do
        # assunto ou quem já estava falando. A tela e a voz sabem por esta etapa.
        intima = memoria._mensagem_intima(mensagem_id)
        quem, entrou = personalidades.escolher(conversa, texto, intima,
                                               'trabalhando' if agente_ else 'falando' if agentes.de_quem_e(conversa) else '')
        dono = None if agente_ else agentes.de_quem_e(conversa)
        etapas.marcar('personalidade', quem=quem.id, nome=quem.nome, entrou=entrou, **({'agente': agentes.rotulo(agente_ or dono)} if agente_ or dono else {}))
        crise = agente_ is None and psia.crise(texto)
        # O básico (hora, data, lembrete, agenda, tarefas) sai em código, antes
        # de tudo: sem busca na memória e sem modelo (rapidas.py). Comando na
        # frente ("/claude que horas são") manda no lugar disso.
        # O pedido a um agente é trabalho dele, com as instruções dele.
        rapida = None if forcado or anexos or agente_ else rapidas.responder(texto, datetime.now())
        if rapida:
            # A mensagem com o cadeado (Envio.privada): a resposta e a tarefa também.
            rapida['privada'] = rapida['privada'] or memoria._mensagem_privada(mensagem_id)
            cada = rapida.get('varios') or [rapida]  # dois pedidos na mesma frase: um de cada
            for r in cada:
                if t := r['tarefa']:
                    banco.adicionar_tarefa(t['texto'], t['prazo'], t['hora'], conversa, privada=rapida['privada'])
                if l := r.get('lancamento'):
                    from . import financas
                    lid = banco.adicionar_lancamento(l['dia'], l['centavos'], l['tipo'], l['categoria'], l['descricao'],
                                                     l['forma'], conversa)
                    r['texto'] = financas.confirmacao(l, lid)
                if r.get('faz'):
                    r['faz'](conversa)
                if r.get('peso'):
                    r['texto'] = treino.peso_em_texto(treino.pesar(r['peso']['kg'], r['peso']['dia']))
            rapida['texto'] = ' '.join(r['texto'] for r in cada)
            etapas.marcar('rapida', tipo=rapida['tipo'])
            etapas.texto(rapida['texto'])
            resposta_id = banco.adicionar(conversa, 'solis', rapida['texto'], privada=rapida['privada'], cerebro='solis',
                                          personalidade=quem.id, intima=intima)
            fim(cerebro='solis', mensagem=resposta_id)
            if anotadas := [r['tarefa'] for r in cada if r['tarefa']]:
                # A mesma etapa do aprendizado: a tela mostra "Tarefa anotada".
                etapas.marcar('aprendizado', novas=0, textos=[], tarefas=anotadas, compromissos=[])
            return

        # Só o fim da conversa vai inteiro; o começo vai como resumo. O que ficou
        # de fora não se perde: está no banco, e a busca traz de volta o trecho.
        resumido, historico, desde = resumo.para_o_modelo(conversa)
        quais_bases = bases.de_quem_responde(conversa, agente_)
        memorias, trechos = await busca.contexto(texto, conversa, desde, area=quem.id, quem=quais_bases)
        if intima:
            from . import padroes
            memorias = memorias + padroes.na_conversa()
        arquivos = sum(1 for t in trechos if t.get('arquivo'))
        etapas.marcar('memoria', memorias=len(memorias), trechos=len(trechos) - arquivos, arquivos=arquivos)
        # As tarefas abertas vão no pedido, na mesma lista dos trechos (o filtro
        # do que é privado antes da nuvem é o mesmo): "o que eu tenho pra hoje?"
        trechos = trechos + _tarefas_no_pedido() + _agenda_no_pedido()
        pedida = memoria.hora_pedida(texto, datetime.now())
        if pedida:
            trechos.append({'lembrete': True, 'dia': pedida[0], 'hora': pedida[1], 'relativa': pedida[2], 'privada': False})

        # As correções dele (jeito.py): o que é pra sempre já vale nesta resposta.
        # Na conversa de um agente, o que ele corrige é do agente (licoes.py), e quem responde é o agente.
        aberta = not agente_ and not memoria._mensagem_privada(mensagem_id) and not memoria.eh_privado(texto)
        if dono and aberta and not intima:
            if aprendido := licoes.na_hora(dono, texto):
                etapas.marcar('jeito', textos=aprendido)
            elif licoes.parece_regra(texto):
                licoes.no_fundo(licoes.aprender('agente', dono['id'], texto, next((m['texto'] for m in historico if m['papel'] == 'pessoa'), '')))
        elif not dono and aberta:
            if aprendido := jeito.aprender(texto, conversa, any(m['papel'] == 'solis' for m in historico)):
                etapas.marcar('jeito', textos=aprendido)
        # A foto da pasta do projeto, pro caderno (caderno.py) saber o que esta resposta mudou.
        if pasta := banco.projeto_da_conversa(conversa)['pasta']:
            try:
                antes_de_mexer = await asyncio.to_thread(caderno.foto, pasta)
            except Exception:
                log.exception('a foto do projeto falhou')
        try:
            aberto, parada = await _ate_parar(
                roteador.responder(ordem, modelo, conversa, historico, memorias, trechos, resumido,
                                   texto + roteador.nota_anexos(anexos) + (roteador.NOTA_PESQUISA if pesquisa else '')
                                   + roteador.nota_agendada(agendada) + canal.nota(),
                                   etapas, **({'anexos': anexos} if anexos else {}), voz=voz, notas=(agentes.nota(agente_) if agente_ else agentes.nota(dono, conversando=True) + jeito.nota() if dono else estilos.nota() + jeito.nota() + personalidades.nota(quem, entrou, texto) + agentes.nota_da_equipe(quem.id) + agentes.nota_dos_citados(texto)) + bases.nota(quais_bases),
                                   agente=agentes.assuntos_de(agente_, texto, conversa) if agente_ else False, **({'intima': True} if intima else {}),
                                   **({'modelos': so_agora} if so_agora else {})),
                parar,
            )
            if parada:
                fim(parada=True)
                return
            fluxo, cerebro = aberto
        except roteador.NinguemRespondeu as e:
            # Sem modelo nenhum não há extração — mas um pedido de guardar não
            # pode se perder por isso. Guarda a mensagem como veio.
            if memoria.eh_pedido(texto):
                memoria.guardar_pedido_cru(texto, conversa, intima=intima)
            if crise:
                # Sem cérebro nenhum, isto ainda tem que chegar.
                etapas.texto(psia.AJUDA)
                resposta_id = banco.adicionar(conversa, 'solis', psia.AJUDA, cerebro='solis', personalidade=quem.id, intima=True)
                fim(cerebro='solis', mensagem=resposta_id)
                return
            if intima and not forcado:
                etapas.erro('psia_sem_cerebro')
                return
            selada = intima or memoria._mensagem_privada(mensagem_id)
            etapas.erro(**_ninguem_respondeu(e, forcado, aberta=not selada or len(e.ordem) > 1, letras=len(texto),
                                             **({'so': e.ordem} if selada else {})))
            return

        resposta = []
        cortada = parada = False
        try:
            while True:
                pedaco, parada = await _ate_parar(anext(fluxo, None), parar)
                if parada or pedaco is None:
                    break
                resposta.append(pedaco)
                etapas.texto(pedaco)
        except Exception:
            log.exception('a resposta da conversa %s caiu no meio', conversa)
            cortada = True
        else:
            if crise and '188' not in ''.join(resposta):
                # O cérebro não passou a ajuda: o Solis passa, em código.
                extra = ('\n\n' if resposta else '') + psia.AJUDA
                resposta.append(extra)
                etapas.texto(extra)
        finally:
            if parada:
                with contextlib.suppress(Exception):
                    await fluxo.aclose()
            # finally: nem o servidor desligando no meio perde o que já chegou.
            if resposta:
                # A resposta a algo selado já nasce selada (antes, só depois do aprendizado, que
                # nem sempre roda).
                resposta_id = banco.adicionar(conversa, 'solis', ''.join(resposta), cerebro=cerebro, personalidade=quem.id,
                                              privada=memoria._mensagem_privada(mensagem_id), intima=intima)
        fim(cerebro=cerebro, **({'mensagem': resposta_id} if resposta_id else {}),
            **({'cortada': True} if cortada else {}), **({'parada': True} if parada else {}))
        if antes_de_mexer:
            try:
                anotado = await asyncio.to_thread(caderno.fechar, antes_de_mexer, conversa, cerebro,
                                                  'parou' if parada else 'caiu' if cortada else 'feito', texto, ''.join(resposta))
                if anotado:
                    etapas.marcar('caderno', **anotado)
            except Exception:
                log.exception('conversa %s: o caderno falhou', conversa)

        if agente_:
            # O pedido pode ter sido escrito por um cérebro (o Gerente): não é fala
            # do usuário, e nada dele vira memória, tarefa ou compromisso.
            return
        try:
            await _depois(etapas, modelo, conversa, texto, historico, mensagem_id, ''.join(resposta), area=quem.id, resposta_id=resposta_id)
        except Exception:
            # Sem evento de erro: a resposta já está na tela, inteira, e um
            # aviso agora a trocaria pelo erro de uma etapa de fundo.
            log.exception('conversa %s: etapa depois da resposta falhou', conversa)
    except Exception:
        log.exception('conversa %s: erro no servidor', conversa)
        etapas.erro('servidor')
    finally:
        agentes.pela_voz.discard(conversa)
        # As etapas vão pro banco com as de depois da resposta: a tela recolhida
        # conta todas, inclusive "memória guardada".
        if resposta_id is not None:
            banco.guardar_etapas(resposta_id, etapas.lista)
        # O registro de uso conta até a tentativa sem resposta (as quedas).
        try:
            banco.registrar_usos(resposta_id, etapas.lista)
        except Exception:
            log.exception('conversa %s: o registro de uso falhou', conversa)
        etapas.encerrar()


async def _depois(etapas: Etapas, modelo: str, conversa: int, texto: str, historico: list[dict], mensagem_id: int,
                  resposta: str = '', area: str | None = None, resposta_id: int | None = None):
    """Depois que a resposta terminou de chegar, nesta ordem: dar título (se a
    conversa ainda não tem — é rápido, e a lista do painel troca a primeira
    fala por ele), aprender (extrair memórias da mensagem), indexar (vetorizar
    o que entrou, inclusive a memória que acabou de nascer) e resumir (se a
    conversa passou do lote). A tela já
    liberou a conversa no `fim`; estas etapas chegam pelo mesmo stream, que só
    fecha depois delas. O contexto do aprendizado são as duas falas antes da
    mensagem nova (a pergunta do Solis que ela talvez responda), não o histórico
    inteiro.

    Rodam no modelo local, qualquer que seja o cérebro que respondeu: não gastam cota. E no modelo de fundo
    (MODELO_FUNDO), não no da conversa. A exceção (16/11/2026, decisão do
    Matheus): com o Ollama fora, o aprendizado vai pra Groq (memoria.aprender) —
    senão nada era guardado. O privado, se ele a liberou pra isso (psia.liberados).

    Quando o Solis respondeu que não entendeu, não aprende (a não ser que
    seja um pedido de guardar): a mensagem não era pra ele ou chegou errada."""
    modelo = await _modelo_de_fundo(modelo)
    if titulo := await resumo.titular(modelo, conversa):
        etapas.marcar('titulo', titulo=titulo)
    criadas: list[dict] = list(etapas.anotadas)
    marcados: list[dict] = []
    feitas = assuntos.feitas(etapas.lista)
    if not memoria.eh_pedido(texto) and (memoria.nao_entendeu(resposta) or memoria.so_ordem(texto) or assuntos.so_dado(texto, feitas)):
        novas = []
    else:
        novas = await memoria.aprender(
            modelo, conversa, texto, historico[-3:-1], mensagem_id, tarefas=criadas, compromissos=marcados, area=area,
            **({'so_memorias': True} if feitas & assuntos.DA_AGENDA else {}),
        )
    if titulo and titulo != banco.CONVERSA_INTIMA and banco.tem_intima(conversa):
        # Foi o aprendizado que percebeu que era íntimo: o título de agora há pouco resumia o que foi dito.
        banco.guardar_titulo(conversa, banco.CONVERSA_INTIMA)
        etapas.marcar('titulo', titulo=banco.CONVERSA_INTIMA)
    # A trava contra a confirmação falsa: a resposta disse que anotou (ou cancelou), nenhuma ferramenta fez, e o
    # aprendizado também não achou o que guardar. O Solis conta, em código, e a correção fica na conversa.
    fingiu = _nao_foi(texto, resposta, feitas)
    if fingiu or not (criadas or marcados or feitas & assuntos.GUARDAM) and assuntos.prometeu(texto, resposta):
        extra = fingiu or assuntos.correcao(texto)
        etapas.marcar('correcao')
        etapas.texto(extra)
        if resposta_id is not None:
            banco.completar_mensagem(resposta_id, extra)
    etapas.marcar(
        'aprendizado', novas=len(novas or []), textos=novas or [], tarefas=criadas, compromissos=marcados, modelo=modelo
    )
    etapas.marcar('indexacao', vetores=await busca.indexar_pendentes())
    etapas.marcar('resumo', resumiu=bool(await resumo.resumir(modelo, conversa)))


# O modelo das tarefas de fundo: título, aprendizado e resumo. Fixo, e não o da
# conversa, porque elas pedem um modelo que siga instrução — medido em
# 08/11/2026: no aprendizado o qwen3:8b acertou 12 de 12 casos e o
# llama3.2:3b, 6; no resumo o llama copiou a conversa em vez de resumir (ver
# backend/README.md → Raciocínio). Trocar não precisa de código:
# SOLIS_MODELO_FUNDO=outro:modelo.
#
# PROVISÓRIO: o qwen3:8b ocupa 5,2 GB dos 8 da placa, e sobe pra GPU a cada
# mensagem — com um jogo aberto, estoura a VRAM. Questão em aberto em
# docs/ESCOPO.md → "Questões pra depois do Solis completo".
MODELO_FUNDO = os.environ.get('SOLIS_MODELO_FUNDO', 'qwen3:8b')


async def _modelo_de_fundo(modelo_da_conversa: str) -> str:
    """O MODELO_FUNDO se estiver instalado; senão o da conversa, que é o que
    havia antes — melhor uma tarefa de fundo fraca que nenhuma."""
    try:
        instalados = await ollama.instalados()
    except ollama.OllamaIndisponivel:
        return modelo_da_conversa
    return MODELO_FUNDO if MODELO_FUNDO in instalados else modelo_da_conversa


def _sem_tecnico(motivo: str) -> str:
    """"respondeu 500: {json}" e "ConnectError: ..." não dizem nada a quem lê."""
    if re.match(r'Connect|\w*Timeout|ReadError|RemoteProtocol', motivo):
        return 'sem conexão com ele'
    return re.split(r'[:{\n]', motivo)[0].strip()[:120]


def _ninguem_respondeu(e: roteador.NinguemRespondeu, forcado: bool, aberta: bool = False, letras: int = 0,
                       so: list[str] | None = None) -> dict:
    """O erro diz QUEM falhou, porque o conserto muda: ligar o Ollama, instalar
    um modelo, ou olhar o login e a cota de um CLI. `so`: quem podia ler a mensagem (a privada)."""
    for nome, erro in e.erros.items():
        if grande := getattr(erro, 'grande', None):
            pede, cabe = grande
            return {'erro': 'grande_demais', 'cerebro': cerebros.NOMES[nome], 'letras': letras,
                    'cabem': max(0, int(letras - (pede - 0.9 * cabe) * 3.5) // 500 * 500)}
    if forcado and e.ordem != ['local']:
        nome = e.ordem[0]  # a pesquisa tem mais de um: o primeiro é o que ele esperava
        return {'erro': 'cerebro_indisponivel', 'cerebro': cerebros.NOMES[nome]}
    if isinstance(e.erros.get('local'), ollama.ModeloInexistente):
        return {'erro': 'modelo_inexistente'}
    if e.ordem == ['local'] and nuvem.ligado():
        # Como servidor não há modelo local: o privado sem ninguém liberado (ou
        # uma senha) não tem quem responda aqui — e "o Ollama está fora" não
        # faria sentido no celular.
        return {'erro': 'privado_sem_local'}
    if e.ordem == ['local'] and not aberta and not forcado:
        return {'erro': 'privado_sem_local', 'no_pc': True}  # o cadeado, com o Ollama desligado: dizer que nada saiu daqui
    # Quem ele escolheu está no limite grátis: dizer isso, e quando volta. "O Ollama está fora" mandaria ele
    # consertar a coisa errada (31/12/2026). `aberta`: a mensagem podia ir pra nuvem; o privado segue com o erro de sempre.
    da_vez = [n for n in roteador._ordem() if so is None or n in so] if aberta else []
    for nome in da_vez:
        if nome in apis.PROVEDORES and (p := cerebros.pausa(nome)):
            return {'erro': 'cerebro_de_lado', 'cerebro': cerebros.NOMES[nome], 'motivo': _sem_tecnico(p['motivo']),
                    'volta': max(1, round(p['ate'] - time.time()))}
    for nome in da_vez:
        if nome != 'local' and isinstance(erro := e.erros.get(nome), cerebros.CerebroFalhou):
            return {'erro': 'cerebro_falhou', 'cerebro': cerebros.NOMES[nome], 'motivo': _sem_tecnico(str(erro))}
    if aberta and not any(cerebros.instalado(n) for n in (*cerebros.CLIS, *apis.PROVEDORES)):
        return {'erro': 'nenhum_cerebro'}  # num PC sem placa de vídeo, ligar o Ollama não é a saída
    return {'erro': 'ollama_indisponivel'}


@app.get('/memorias')
async def listar_memorias(q: str = ''):
    """Todas as que valem, ou as que batem com a busca `q` (texto e tema)."""
    return {'memorias': banco.buscar_memorias(q) if q.strip() else banco.memorias()}


class Correcao(BaseModel):
    texto: str


@app.patch('/memorias/{id_}')
async def corrigir(id_: int, correcao: Correcao, fundo: BackgroundTasks):
    texto = ' '.join(correcao.texto.split())
    if not texto:
        return JSONResponse({'erro': 'texto_vazio'}, status_code=400)
    memoria = banco.corrigir_memoria(id_, texto)
    if memoria is None:
        return JSONResponse({'erro': 'memoria_inexistente'}, status_code=404)
    # O vetor novo, pra busca por significado achar o texto corrigido.
    fundo.add_task(busca.indexar_se_livre)
    return {'memoria': memoria}


@app.delete('/memorias/{id_}')
async def esquecer(id_: int):
    if not banco.apagar_memoria(id_):
        return JSONResponse({'erro': 'memoria_inexistente'}, status_code=404)
    return {'ok': True}


# — Tarefas ———————————————————————————————————————————————————————————————————————

# As abertas mais próximas do prazo que vão em cada pedido. Mais que isso é
# pedido longo pra pouca chance de a mensagem ser sobre a 21ª.
TAREFAS_NO_PEDIDO = 20


def _tarefas_no_pedido() -> list[dict]:
    return [
        {'tarefa': True, 'texto': t['texto'], 'prazo': t['prazo'], 'hora': t['hora'], 'privada': t['privada']}
        for t in banco.tarefas_abertas(TAREFAS_NO_PEDIDO)
    ]


# Os compromissos de hoje aos próximos dias que vão em cada pedido.
AGENDA_DIAS = ollama.AGENDA_DIAS
AGENDA_NO_PEDIDO = 20


def _agenda_no_pedido() -> list[dict]:
    from . import agendas_de_fora
    hoje = date.today()
    ate = hoje + timedelta(days=AGENDA_DIAS)
    itens = [
        {
            'compromisso': True,
            'texto': c['titulo'] + (f' ({c["onde"]})' if c['onde'] else ''),
            'dia': c['dia'], 'hora': c['hora'], 'privada': c['privado'],
        }
        for c in banco.compromissos(hoje.isoformat(), ate.isoformat(), AGENDA_NO_PEDIDO)
    ]
    # As agendas de fora (Google, Outlook): a guardada, sem esperar a rede (a
    # voz não espera); lê de novo no fundo quando passou da hora.
    try:
        itens += [{'compromisso': True, 'texto': f'{e["titulo"]}' + (f' ({e["onde"]})' if e['onde'] else '')
                   + f' [{e["fonte"]}]', 'dia': e['dia'], 'hora': e['hora'], 'privada': False}
                  for e in agendas_de_fora.eventos(hoje, ate, esperar=False)]
    except Exception:  # noqa: BLE001 — a agenda de fora não derruba o pedido
        log.warning('agenda de fora no pedido', exc_info=True)
    itens.sort(key=lambda c: (c['dia'], c['hora'] is not None, c['hora'] or ''))
    return itens[:AGENDA_NO_PEDIDO]


def _meia_noite_utc() -> str:
    """O começo do dia de hoje, na hora local, em UTC (como o banco guarda)."""
    hoje = datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    return hoje.astimezone(timezone.utc).isoformat(timespec='seconds')


class NovaTarefa(BaseModel):
    texto: str
    prazo: str | None = None
    hora: str | None = None
    privada: bool = False


class MudancaTarefa(BaseModel):
    texto: str | None = None
    prazo: str | None = None
    hora: str | None = None
    feita: bool | None = None


def _prazo_valido(prazo: str | None, hora: str | None) -> str | None:
    """O erro, ou None se prazo e hora estão no formato (AAAA-MM-DD, HH:MM)."""
    if prazo:
        try:
            date.fromisoformat(prazo)
        except ValueError:
            return 'prazo_invalido'
    if hora and not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', hora):
        return 'hora_invalida'
    return None


@app.get('/tarefas')
async def listar_tarefas():
    """As abertas e as feitas hoje, da mais perto do prazo pra mais longe (sem
    prazo por último). Cada uma com `origem`: o título da conversa de onde veio."""
    return {'tarefas': banco.tarefas(_meia_noite_utc())}


@app.post('/tarefas')
async def criar_tarefa(corpo: NovaTarefa):
    texto = corpo.texto.strip()
    if not texto:
        return JSONResponse({'erro': 'texto_vazio'}, status_code=400)
    if erro := _prazo_valido(corpo.prazo, corpo.hora):
        return JSONResponse({'erro': erro}, status_code=400)
    id_ = banco.adicionar_tarefa(texto, corpo.prazo or None, corpo.hora or None, privada=corpo.privada)
    return {'tarefa': banco.tarefa(id_)}


@app.patch('/tarefas/{id_}')
async def mudar_tarefa(id_: int, corpo: MudancaTarefa):
    """Só o que veio no corpo muda: `{"feita": true}` marca, `{"prazo": ""}` tira
    o prazo (e a hora junto)."""
    campos = {k: getattr(corpo, k) for k in corpo.model_fields_set}
    if 'texto' in campos:
        campos['texto'] = (campos['texto'] or '').strip()
        if not campos['texto']:
            return JSONResponse({'erro': 'texto_vazio'}, status_code=400)
    if erro := _prazo_valido(campos.get('prazo'), campos.get('hora')):
        return JSONResponse({'erro': erro}, status_code=400)
    tarefa = banco.mudar_tarefa(id_, **campos)
    if tarefa is None:
        return JSONResponse({'erro': 'tarefa_inexistente'}, status_code=404)
    return {'tarefa': tarefa}


@app.delete('/tarefas/{id_}')
async def apagar_tarefa(id_: int):
    if not banco.apagar_tarefa(id_):
        return JSONResponse({'erro': 'tarefa_inexistente'}, status_code=404)
    return {'ok': True}


# — O Conhecimento em rede e o bibliotecário (rede.py) ————————————————————————————
@app.get('/rede')
def ver_rede():
    """Sem async: com centenas de memórias a conta leva um instante, e o servidor não espera por ela."""
    from . import rede
    return {**rede.montar(), 'propostas': rede.propostas()}


class Arrumacao(BaseModel):
    id: str
    arrumar: bool


@app.post('/rede/arrumar')
def arrumar_rede(a: Arrumacao):
    from . import rede
    try:
        (rede.arrumar if a.arrumar else rede.deixar)(a.id)
    except rede.Nao as e:
        return JSONResponse({'erro': str(e)}, status_code=409)
    return {'propostas': rede.propostas()}


# — Os planos (planos.py) ————————————————————————————————————————————————————————
@app.get('/planos')
async def listar_planos():
    """Os abertos, com os passos (tarefas) e as contas: `feitos`, `atrasados`, `proximo`."""
    return {'planos': planos.listar()}


@app.post('/planos/{id_}/fechar')
async def fechar_plano(id_: int):
    try:
        planos.fechar(id_)
    except planos.Nao as e:
        return JSONResponse({'erro': str(e)}, status_code=404)
    return {'ok': True}


# — Finanças (a tela) ————————————————————————————————————————————————————————————
# Os lançamentos chegam pela voz e pela conversa (rapidas, corpo.lancar); a tela
# mostra o mês, lança pela mesma frase ("gastei 50 no mercado", financas.interpretar,
# sem IA), corrige e apaga.

class NovoLancamento(BaseModel):
    frase: str


class MudancaLancamento(BaseModel):
    valor: str | None = None
    descricao: str | None = None
    # A categoria diz o tipo: uma das de gasto (financas.CATEGORIAS) ou das de entrada.
    categoria: str | None = None
    dia: str | None = None
    forma: str | None = None


@app.get('/financas')
async def financas_do_mes(mes: str | None = None):
    """Os lançamentos de um mês (AAAA-MM; sem ele, o de hoje) e, pra comparar, o
    mês anterior: no mês de hoje, só do dia 1 até o mesmo dia (o mês corrente
    contra o anterior inteiro diria que ele gastou menos só porque o mês não acabou)."""
    from . import financas
    hoje = date.today()
    try:
        inicio = date.fromisoformat(f'{mes}-01') if mes else hoje.replace(day=1)
    except ValueError:
        return JSONResponse({'erro': 'mes_invalido'}, status_code=400)
    fim = inicio.replace(day=28) + timedelta(days=4)
    fim -= timedelta(days=fim.day)
    fim_anterior = inicio - timedelta(days=1)
    inicio_anterior = fim_anterior.replace(day=1)
    ate_anterior = (fim_anterior.replace(day=min(hoje.day, fim_anterior.day)) if inicio <= hoje <= fim
                    else fim_anterior)
    anterior = financas.resumo(inicio_anterior, ate_anterior)
    return {
        'mes': inicio.isoformat()[:7], 'de': inicio.isoformat(), 'ate': fim.isoformat(), 'hoje': hoje.isoformat(),
        'lancamentos': banco.lancamentos(inicio.isoformat(), fim.isoformat()),
        'anterior': {k: anterior[k] for k in ('de', 'ate', 'gastos', 'entradas', 'lancamentos')},
        'categorias': {'gasto': financas.CATEGORIAS, 'entrada': financas.CATEGORIAS_ENTRADA},
    }


@app.post('/financas/lancamentos')
async def lancar_pela_tela(corpo: NovoLancamento):
    """A frase como ele falaria ("paguei 120 de luz no pix"): o mesmo leitor da voz."""
    from . import financas
    l = financas.interpretar(corpo.frase)
    if l is None:
        return JSONResponse({'erro': 'sem_valor'}, status_code=400)
    id_ = banco.adicionar_lancamento(l['dia'], l['centavos'], l['tipo'], l['categoria'], l['descricao'], l['forma'])
    return {'lancamento': banco.lancamento(id_)}


@app.patch('/financas/lancamentos/{id_}')
async def mudar_lancamento(id_: int, corpo: MudancaLancamento):
    """Só o que veio no corpo muda. O valor vem como ele escreve ("12,90", "2 mil")."""
    from . import financas
    campos = {k: getattr(corpo, k) for k in corpo.model_fields_set}
    novos: dict = {}
    if 'valor' in campos:
        centavos = financas.valor_de(campos['valor'] or '')
        if not centavos:
            return JSONResponse({'erro': 'valor_invalido'}, status_code=400)
        novos['centavos'] = centavos
    if 'descricao' in campos:
        novos['descricao'] = ' '.join((campos['descricao'] or '').split())
        if not novos['descricao']:
            return JSONResponse({'erro': 'descricao_vazia'}, status_code=400)
    if 'categoria' in campos:
        categoria = campos['categoria'] or ''
        if categoria in financas.CATEGORIAS:
            novos.update(categoria=categoria, tipo='gasto')
        elif categoria in financas.CATEGORIAS_ENTRADA:
            novos.update(categoria=categoria, tipo='entrada')
        else:
            return JSONResponse({'erro': 'categoria_invalida'}, status_code=400)
    if 'dia' in campos:
        try:
            novos['dia'] = date.fromisoformat(campos['dia'] or '').isoformat()
        except ValueError:
            return JSONResponse({'erro': 'dia_invalido'}, status_code=400)
    if 'forma' in campos:
        novos['forma'] = ' '.join((campos['forma'] or '').split()) or None
    lancamento = banco.mudar_lancamento(id_, **novos)
    if lancamento is None:
        return JSONResponse({'erro': 'lancamento_inexistente'}, status_code=404)
    return {'lancamento': lancamento}


@app.delete('/financas/lancamentos/{id_}')
async def apagar_lancamento(id_: int):
    """Marca como apagado (o banco guarda): a tela só chama quando o Desfazer sai."""
    if not banco.apagar_lancamento(id_):
        return JSONResponse({'erro': 'lancamento_inexistente'}, status_code=404)
    return {'ok': True}


# — O treino (treino.py): peso, treinos, fichas, alimentação e metas ———————————————————
class NovoTreino(BaseModel):
    exercicios: list[dict] = []
    ficha: str = ''
    dia: str = ''
    obs: str = ''


class NovaFicha(BaseModel):
    nome: str
    foco: str = ''
    exercicios: str  # uma linha por exercício


def _do_treino(fazer):
    try:
        fazer()
    except treino.Nao as e:
        return JSONResponse({'erro': 'nao_deu', 'motivo': str(e)}, status_code=400)
    return treino.painel()


@app.get('/treino')
async def ler_treino():
    return treino.painel()


@app.post('/treino/peso')
async def anotar_peso(corpo: dict):
    return _do_treino(lambda: treino.pesar(corpo.get('kg'), corpo.get('dia')))


@app.post('/treino/treinos')
async def anotar_treino(corpo: NovoTreino):
    return _do_treino(lambda: treino.treinar(corpo.exercicios, corpo.ficha, corpo.dia, corpo.obs))


@app.post('/treino/fichas')
async def guardar_ficha(corpo: NovaFicha):
    return _do_treino(lambda: treino.guardar_ficha(corpo.nome, corpo.exercicios, corpo.foco))


@app.put('/treino/metas')
async def guardar_metas(corpo: dict):
    return _do_treino(lambda: treino.guardar_metas(corpo))


@app.post('/treino/comida')
async def anotar_comida(corpo: dict):
    """Sem os números, uma IA estima; se nenhuma responder, anota assim mesmo, sem número."""
    o_que, numeros = str(corpo.get('o_que') or ''), {k: corpo.get(k) for k in ('kcal', 'proteina')}
    dele = numeros['kcal'] not in (None, '')
    if o_que.strip() and not dele:
        try:
            numeros, _ = await treino.estimar(o_que)
        except mesa.Nao:
            pass
    return _do_treino(lambda: treino.comer(o_que, **numeros, dia=corpo.get('dia'), estimado=not dele))


@app.delete('/treino/{id_}')
async def apagar_do_treino(id_: int):
    if not banco.apagar_registro_de_treino(id_):
        return JSONResponse({'erro': 'nao_deu', 'motivo': 'Esse registro já não existe.'}, status_code=404)
    return treino.painel()


# — Voz ————————————————————————————————————————————————————————————————————————————

@app.get('/voz')
async def estado_voz():
    """Se dá pra falar: o faster-whisper instalado e o modelo na pasta."""
    return {'disponivel': voz.disponivel(), 'modelo': voz.modelo_em_uso() or voz.MODELO}


@app.post('/voz')
async def transcrever_voz(request: Request):
    """O áudio cru no corpo (o que o MediaRecorder do navegador grava: webm com
    opus; mp4 no iPhone), e o texto de volta, online primeiro
    (transcricao.apertar_pra_falar). Nada é guardado: o áudio só vive neste pedido."""
    # A resposta vai ser falada: a leitora abre enquanto o texto sai (com o
    # cadeado, a fala não é dela, que é do Gemini).
    if request.query_params.get('privado') != '1':
        _aquecer_leitora()
    try:
        # ?privado=1: o cadeado da tela ligado — a fala só sai se ele liberou a Groq pro privado.
        return await transcricao.apertar_pra_falar(await request.body(),
                                                   privado=request.query_params.get('privado') == '1')
    except voz.SemModelo as e:
        return JSONResponse({'erro': 'sem_modelo', 'motivo': str(e)}, status_code=503)
    except voz.AudioRuim as e:
        return JSONResponse({'erro': 'audio_ruim', 'motivo': str(e)}, status_code=400)


@app.get('/voz/chamadas')
async def chamadas_pela_voz(horas: float = 24):
    """O resumo do registro da voz (registro_voz.py): quantas chamadas, quem
    ouviu, os disparos do detector sem chamada, os caminhos e os tempos."""
    return registro_voz.resumo(horas)


# O ditado (o microfone da caixa de texto) pelo microfone direto do Windows
# (22/11/2026), como a escuta: aberto na janela, o microfone estragava o som do
# Discord. E online primeiro (transcricao.escuta): o privado conferido aqui pelo
# Whisper pequeno, o resto pelo Whisper da Groq, e o turbo daqui sem internet —
# antes o ditado ia sempre pelo turbo daqui.
DITADO_MAX_S = 120.0
DITADO_MIN_S = 0.3


@app.websocket('/voz/ditado')
async def ditado(ws: WebSocket):
    """{"tipo": "ouvindo"} quando o microfone abriu (ou {"tipo": "sem_nativo"}: a
    tela grava pela dela). A tela manda {"parar": true} (ou {"cancelar": true}, ou
    fecha) e recebe {"tipo": "texto", "texto"} ou {"tipo": "erro", "estado"}."""
    import array
    await ws.accept()
    if not microfone.NATIVO:
        await ws.send_json({'tipo': 'sem_nativo'})
        await ws.close()
        return
    from . import microfone_nativo
    fila: asyncio.Queue = asyncio.Queue()
    gravador = microfone_nativo.Gravador()
    try:
        await asyncio.to_thread(gravador.abrir, asyncio.get_running_loop(), fila)
    except Exception as e:  # noqa: BLE001 — sem o nativo, a tela grava pela dela
        log.warning('ditado: o microfone do Windows não abriu (%s); vai pela tela', e)
        await ws.send_json({'tipo': 'sem_nativo'})
        await ws.close()
        return
    partes: list[bytes] = []
    pedido = None
    try:
        await ws.send_json({'tipo': 'ouvindo'})
        # A resposta do ditado é falada: a leitora abre enquanto ele fala.
        _aquecer_leitora()
        laco = asyncio.get_running_loop()
        ate = laco.time() + DITADO_MAX_S
        receber = asyncio.ensure_future(ws.receive_json())
        while pedido is None and laco.time() < ate:
            pegar = asyncio.ensure_future(fila.get())
            prontos, _ = await asyncio.wait({receber, pegar}, timeout=ate - laco.time(),
                                            return_when=asyncio.FIRST_COMPLETED)
            if pegar in prontos:
                partes.append(pegar.result())
            else:
                pegar.cancel()
            if receber in prontos:
                pedido = receber.result()  # WebSocketDisconnect: desistiu
        if pedido is None:
            receber.cancel()
            pedido = {'parar': True}  # passou do tempo: para sozinho, como na tela
    except (WebSocketDisconnect, RuntimeError):
        return
    finally:
        # Protegido (28/12/2026): se esta conexão é cancelada com o servidor ocupado,
        # o fechar era cancelado junto, ainda na fila, e o microfone ficava aberto.
        await asyncio.shield(asyncio.get_running_loop().run_in_executor(None, gravador.fechar))
    if not pedido.get('parar'):
        await ws.close()
        return
    while not fila.empty():
        partes.append(fila.get_nowait())
    pcm = b''.join(partes)
    if len(pcm) / 2 / ativacao.TAXA < DITADO_MIN_S:
        await ws.send_json({'tipo': 'erro', 'estado': 'vazio'})
        await ws.close()
        return
    amostras = array.array('h')
    amostras.frombytes(pcm[:len(pcm) // 2 * 2])
    try:
        if ws.query_params.get('privado') == '1' and not psia.le_privado('groq'):
            # O cadeado da tela ligado, e a Groq (quem transcreve) fora dos liberados: a fala não sai daqui.
            texto = (await voz.transcrever(ativacao._wav(amostras)))['texto']
        else:
            texto = await transcricao.escuta('comando', ativacao._wav(amostras))
    except voz.SemModelo:
        await ws.send_json({'tipo': 'erro', 'estado': 'sem-modelo'})
        await ws.close()
        return
    except voz.AudioRuim:
        texto = ''
    await ws.send_json({'tipo': 'texto', 'texto': texto.strip()} if texto.strip() else {'tipo': 'erro', 'estado': 'vazio'})
    await ws.close()


# — Fala ———————————————————————————————————————————————————————————————————————————

class TextoFala(BaseModel):
    texto: str
    conversa: int | None = None
    # Uma voz do Gemini pra ouvir antes de escolher; sem ela, a escolhida.
    voz: str | None = None
    # A personalidade que fala (personalidades.py); sem ela, quem está falando na conversa.
    quem: str | None = None


class AjustesFala(BaseModel):
    voz: str | None = None
    modelo: str | None = None


@app.get('/fala/ajustes')
async def ajustes_da_fala():
    """A voz e o modelo do Gemini escolhidos, e as opções."""
    return {'voz': fala.voz_gemini(), 'modelo': fala.modelo_gemini(),
            'vozes': fala.VOZES_GEMINI, 'modelos': fala.MODELOS_GEMINI}


@app.put('/fala/ajustes')
async def ajustar_fala(corpo: AjustesFala):
    try:
        fala.ajustar(corpo.voz, corpo.modelo)
    except ValueError as e:
        return JSONResponse({'erro': 'ajuste_invalido', 'motivo': str(e)}, status_code=400)
    return await ajustes_da_fala()


@app.post('/fala/partes')
async def partes_da_fala(corpo: TextoFala):
    """A resposta em pedaços pra falar um de cada vez: o primeiro áudio chega
    rápido e o resto é gerado enquanto ele toca."""
    return {'partes': fala.partes(corpo.texto), 'lingua': fala.lingua(corpo.texto)}


@app.post('/fala')
async def falar(corpo: TextoFala):
    """Um pedaço de texto em áudio, pela cadeia de vozes (fala.py). Quem falou
    vem no cabeçalho X-Solis-Voz. A conversa decide se pode ir pra nuvem: com
    algo privado nela, só a voz local."""
    try:
        audio, tipo, quem = await fala.falar(corpo.texto, corpo.conversa, corpo.voz, corpo.quem)
    except fala.SemVoz as e:
        return JSONResponse({'erro': 'sem_voz', 'motivo': str(e)}, status_code=503)
    cabecalhos = {'X-Solis-Voz': quem, 'Access-Control-Expose-Headers': 'X-Solis-Voz, X-Solis-Antes'}
    if fala.ultimos_motivos:
        # Cabeçalho HTTP é ASCII: os motivos vão sem acento.
        import unicodedata
        # Uma linha só: erro do Google vem com quebra de linha, e cabeçalho com
        # quebra derruba a resposta inteira (visto com uma chave inválida).
        motivos = ' '.join('; '.join(fala.ultimos_motivos).split())
        cabecalhos['X-Solis-Antes'] = unicodedata.normalize('NFKD', motivos).encode('ascii', 'ignore').decode()[:500]
    return Response(audio, media_type=tipo, headers=cabecalhos)


# — Fala aos pedaços ——————————————————————————————————————————————————————————————
# O <audio> do navegador toca enquanto o áudio chega, mas só por GET: a tela
# guarda o pedido aqui (POST, o texto no corpo — nunca na URL, que vai pro log)
# e o <audio> busca pelo id.

_fluxos: dict[str, tuple[str, int | None, float, str | None]] = {}


@app.post('/fala/fluxo')
async def preparar_fluxo(corpo: TextoFala):
    import time
    agora = time.time()
    for id_, (_, _, quando, _) in list(_fluxos.items()):
        if agora - quando > 120:
            _fluxos.pop(id_, None)
    id_ = uuid.uuid4().hex
    # Quem fala é decidido agora (a personalidade da conversa), não quando o
    # áudio for buscado: no meio, outra pode ter entrado.
    _fluxos[id_] = (corpo.texto, corpo.conversa, agora, corpo.quem or personalidades.da_conversa(corpo.conversa))
    return {'id': id_}


@app.get('/fala/frase/{nome}')
async def falar_frase(nome: str, conversa: int | None = None):
    """Uma frase fixa do Solis (fala.FRASES): gravada uma vez com a voz
    escolhida, depois sai do disco. É o que a tela fala enquanto o Claude
    trabalha num pedido de voz. Na voz de quem está falando na `conversa`."""
    if nome not in fala.FRASES:
        return JSONResponse({'erro': 'frase_inexistente'}, status_code=404)
    try:
        audio, tipo, quem = await fala.frase(nome, personalidades.da_conversa(conversa))
    except fala.SemVoz as e:
        return JSONResponse({'erro': 'sem_voz', 'motivo': str(e)}, status_code=503)
    return Response(audio, media_type=tipo, headers={'X-Solis-Voz': quem, 'Cache-Control': 'no-store'})


@app.get('/fala/fluxo/{id_}')
async def tocar_fluxo(id_: str):
    pedido = _fluxos.pop(id_, None)
    if pedido is None:
        return JSONResponse({'erro': 'fluxo_inexistente'}, status_code=404)
    texto, conversa, _, personalidade = pedido
    try:
        pedacos, tipo, quem = await fala.falar_aos_pedacos(texto, conversa, personalidade)
    except fala.SemVoz as e:
        return JSONResponse({'erro': 'sem_voz', 'motivo': str(e)}, status_code=503)
    return StreamingResponse(pedacos, media_type=tipo, headers={'X-Solis-Voz': quem, 'Cache-Control': 'no-store'})


# — Voz da Fish Audio (em teste, fala.py) —————————————————————————————————————————

class ChaveFish(BaseModel):
    chave: str


class VozFish(BaseModel):
    voz: str | None = None
    nome: str | None = None


class AmostraFish(BaseModel):
    texto: str = 'Oi! Eu sou o Solis. Anotei o seu lembrete pra amanhã às nove da manhã.'
    voz: str | None = None


@app.get('/fala/fish')
async def estado_fish():
    return {'chave': fala.chave_fish() is not None, 'voz': fala.voz_fish(), 'nome': fala.nome_voz_fish(),
            'modelo': fala.FISH_MODELO}


@app.put('/fala/fish/chave')
async def guardar_chave_fish(corpo: ChaveFish):
    """Confere a chave na Fish antes de guardar (selada, como as dos cérebros)."""
    try:
        await fala.guardar_chave_fish(corpo.chave)
    except fala.SemVoz as e:
        return JSONResponse({'erro': 'chave_recusada', 'motivo': str(e)}, status_code=400)
    except httpx.HTTPError:
        return JSONResponse({'erro': 'fish_fora'}, status_code=503)
    return await estado_fish()


@app.delete('/fala/fish/chave')
async def esquecer_chave_fish():
    fala.esquecer_chave_fish()
    return await estado_fish()


@app.get('/fala/fish/vozes')
async def vozes_fish(q: str = '', pagina: int = 1, ordem: str = 'score', lingua: str = 'pt', etiqueta: str = ''):
    """A biblioteca de vozes da Fish, por página. lingua vazia = todas."""
    try:
        return await fala.vozes_fish(busca=q, pagina=pagina, ordem=ordem, lingua_=lingua or None,
                                     etiqueta=etiqueta or None)
    except (fala.SemVoz, httpx.HTTPError) as e:
        return JSONResponse({'erro': 'sem_vozes', 'motivo': str(e)}, status_code=503)


@app.put('/fala/fish/voz')
async def escolher_voz_fish(corpo: VozFish):
    fala.escolher_voz_fish(corpo.voz, corpo.nome)
    return await estado_fish()


@app.post('/fala/fish/amostra')
async def amostra_fish(corpo: AmostraFish):
    """A Fish falando direto, sem a cadeia — pra ouvir uma voz antes de
    escolher. O tempo até o áudio vem no cabeçalho X-Solis-Tempo (segundos)."""
    import time
    t = time.perf_counter()
    try:
        audio = await fala.fish(fala.limpar(corpo.texto), fala.lingua(corpo.texto), voz=corpo.voz)
    except (fala.SemVoz, httpx.HTTPError) as e:
        return JSONResponse({'erro': 'sem_voz', 'motivo': str(e)}, status_code=503)
    return Response(audio, media_type='audio/mpeg', headers={
        'X-Solis-Tempo': f'{time.perf_counter() - t:.2f}', 'Access-Control-Expose-Headers': 'X-Solis-Tempo'})


# — Palavra de ativação ———————————————————————————————————————————————————————————

@app.get('/ativacao')
async def estado_ativacao():
    """O que falta pra escuta da palavra funcionar: chave, palavra, idioma."""
    return ativacao.estado()


class ChavePicovoice(BaseModel):
    chave: str


@app.put('/ativacao/chave')
async def guardar_chave_ativacao(corpo: ChavePicovoice):
    """A AccessKey do Picovoice, colada pelo Matheus na tela. Conferida com o
    modelo da palavra (se já houver) e guardada selada. Nunca volta."""
    try:
        await asyncio.to_thread(ativacao.guardar_chave, corpo.chave)
    except ativacao.ChaveRecusada as e:
        return JSONResponse({'erro': 'chave_recusada', 'motivo': str(e)[:300]}, status_code=400)
    except (ativacao.ModeloRecusado, ativacao.SemConfiguracao) as e:
        return JSONResponse({'erro': 'modelo_recusado', 'motivo': str(e)[:300]}, status_code=400)
    return ativacao.estado()


@app.put('/ativacao/palavra')
async def guardar_palavra_ativacao(request: Request):
    """O arquivo .ppn da palavra, cru no corpo."""
    try:
        await asyncio.to_thread(ativacao.guardar_palavra, await request.body())
    except ativacao.ChaveRecusada as e:
        return JSONResponse({'erro': 'chave_recusada', 'motivo': str(e)[:300]}, status_code=400)
    except (ativacao.ModeloRecusado, ativacao.SemConfiguracao) as e:
        return JSONResponse({'erro': 'modelo_recusado', 'motivo': str(e)[:300]}, status_code=400)
    return ativacao.estado()


@app.delete('/ativacao')
async def apagar_ativacao():
    ativacao.apagar()
    return ativacao.estado()


# SOLIS_ESCUTA_LOG=1 mostra no log o que o Whisper ouviu em cada trecho da
# escuta — só pra diagnosticar. Desligado por padrão: o microfone aberto pega
# conversa do cômodo, e isso não deve ir parar num log.
ESCUTA_LOG = os.environ.get('SOLIS_ESCUTA_LOG') == '1'


def _aquecer(quem: str | None = None) -> None:
    """Ouviu "Solis": carrega o modelo local enquanto a pessoa ainda fala o
    pedido — a resposta não espera o modelo subir na GPU. `quem`: a resposta vai
    ser falada, na voz dessa personalidade (a leitora abre a sessão dela)."""
    if quem is not None:
        _aquecer_leitora(quem)
    # A conexão com a Groq e com a Fish abre agora, enquanto a pessoa fala:
    # a resposta não paga o TLS (conexoes.py). E as fontes do corpo (a busca, a
    # ESPN, o clima, 01/12/2026): o pedido de pesquisa, de jogo ou de clima não
    # paga a conexão (nada do pedido vai nelas).
    from . import apis, conexoes
    conexoes.aquecer(*[n for n, tem in (('groq', apis._chave_de('groq')), ('fish', fala.chave_fish())) if tem],
                     'busca', 'dados')
    # Depois de o servidor reiniciar, o da última vez (guardado).
    modelo = _ultimo_modelo or banco.ajuste('modelo_local')
    if modelo:
        tarefa = asyncio.create_task(ollama.aquecer(modelo))
        _tarefas.add(tarefa)
        tarefa.add_done_callback(_tarefas.discard)


def _aquecer_leitora(quem: str | None = None) -> None:
    """A leitora ao vivo (leitora.py) abre a sessão da voz de `quem` agora, e a
    resposta falada não paga a abertura (0,45 a 1,66 s). Nada do pedido vai nela."""
    from . import leitora
    try:
        leitora.aquecer(personalidades.voz_gemini(quem))
    except Exception:  # noqa: BLE001 — sem a pronta, ela abre na hora
        log.debug('a leitora não aqueceu', exc_info=True)


def _palavra_sombra():
    """O ouvido da palavra treinada pra escuta em modo sombra, ou None (sem o
    modelo, ou SOLIS_PALAVRA_SOMBRA=0)."""
    if os.environ.get('SOLIS_PALAVRA_SOMBRA', '1') == '0':
        return None
    try:
        return palavra.Ouvido(palavra.MODELO_SOLIS)
    except palavra.SemModelo as e:
        log.info('escuta: sem a palavra treinada (%s)', e)
    except Exception:  # noqa: BLE001 — a sombra nunca impede a escuta
        log.exception('escuta: a palavra treinada não abriu')
    return None


# As amostras ao vivo (21/11/2026, autorizado pelo Matheus): o detector treinado
# acertou 32/32 nas gravações e só 1 de 6 chamadas de verdade no modo sombra.
# Pra saber o que muda no áudio ao vivo (e treinar com ele), a escuta guarda no
# PC dele — nunca manda pra lugar nenhum — o trecho que o Whisper ouviu com o
# "Solis" ('whisper') e os 3 s de quando o detector acordaria sozinho
# ('palavra': os alarmes falsos). No máximo AMOSTRAS_VIVAS_MAX de cada.
AMOSTRAS_VIVAS = palavra.PASTA.parent / 'amostras-solis'
AMOSTRAS_VIVAS_MAX = 400


def _guardar_amostra_viva(tipo: str, pcm: 'np.ndarray', nota: float) -> None:
    if os.environ.get('SOLIS_AMOSTRAS_VIVAS', '1') == '0' or not len(pcm):
        return
    import wave
    try:
        pasta = AMOSTRAS_VIVAS / f'vivo-{tipo}'
        pasta.mkdir(parents=True, exist_ok=True)
        existentes = sorted(pasta.glob('*.wav'))
        for velho in existentes[:max(0, len(existentes) - AMOSTRAS_VIVAS_MAX + 1)]:
            velho.unlink(missing_ok=True)
        nome = time.strftime('%Y%m%d-%H%M%S') + f'-{int(nota * 100):03d}.wav'
        with wave.open(str(pasta / nome), 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(ativacao.TAXA)
            w.writeframes(pcm.astype(np.int16).tobytes())
    except OSError:
        log.warning('escuta: não guardei a amostra ao vivo', exc_info=True)


def _aquecer_whisper(pequeno: bool = False) -> None:
    """Sobe (em segundo plano) quem vai conferir a palavra: o Whisper pequeno
    com a Groq transcrevendo o pedido (transcricao.py), ou o turbo daqui (offline)."""
    async def aquecer():
        try:
            await asyncio.to_thread(transcricao.aquecer_pequeno if pequeno else voz.aquecer)
        except voz.SemModelo:
            pass
        except Exception:
            log.exception('o whisper não aqueceu')
    tarefa = asyncio.create_task(aquecer())
    _tarefas.add(tarefa)
    tarefa.add_done_callback(_tarefas.discard)


async def _transcrever_escuta(tipo: str, audio: bytes) -> str:
    """Online primeiro (transcricao.py): o "Solis" conferido aqui pelo Whisper
    pequeno, o pedido no Whisper da Groq; sem a Groq, o turbo daqui."""
    try:
        texto = await transcricao.escuta(tipo, audio)
    except (voz.SemModelo, voz.AudioRuim):
        texto = ''
    if ESCUTA_LOG:
        log.info('escuta: %.1f s -> %r', (len(audio) - 44) / 2 / ativacao.TAXA, texto)
    return texto


# — Teste da escuta (voz_teste.py) ——————————————————————————————————————————————
_medindo: dict[str, asyncio.Task] = {}


@app.post('/aprendizado/teste')
async def testar_aprendizado(onde: str = 'groq', modelo: str = '', pausa: float = 0.0):
    """O teste do aprendizado (aprendizado_teste.py): casos inventados pela
    extração, sem guardar nada. `onde`: 'local' ou 'groq'. `pausa`: segundos
    entre um caso e outro (o limite grátis da Groq é por minuto)."""
    from . import aprendizado_teste
    if onde not in ('local', 'groq'):
        return JSONResponse({'erro': 'onde_invalido'}, status_code=400)
    modelo = modelo or (MODELO_FUNDO if onde == 'local' else memoria.MODELO_NUVEM)
    r = await aprendizado_teste.medir(onde, modelo, pausa)
    from . import qualidade
    qualidade.guardar_teste_aprendizado(r['resumo'])
    return r


# — Qualidade (qualidade.py): a taxa de acerto por função ———————————————————————
class Voto(BaseModel):
    voto: Literal[1, -1] | None = None


@app.get('/jeito')
async def ler_jeito():
    """O que o Solis aprendeu das correções dele (jeito.py)."""
    return {'itens': [{k: i[k] for k in ('id', 'texto', 'por_que', 'quando')} for i in jeito.listar()]}


@app.delete('/jeito/{id_}')
async def esquecer_jeito(id_: int):
    if not jeito.apagar(id_):
        return JSONResponse({'erro': 'nao_existe'}, status_code=404)
    return {'ok': True}


@app.get('/personalidades')
async def ler_personalidades():
    """As personalidades, cada uma com o `tom` que ele ajustou (personalidades.py)."""
    return {'personalidades': [p for p in personalidades.lista() if p['id'] != 'solis']}


@app.get('/psia')
async def ler_psia():
    """Os cérebros de fora em que ele confia pra falar com a PSIA (psia.py). O do PC sempre vale."""
    confia = psia.confianca()
    return {'cerebros': [{'id': n, 'nome': cerebros.NOMES[n], 'confia': n in confia, 'disponivel': cerebros.disponivel(n)}
                         for n in [*confia, *(c for c in cerebros.NOMES if c not in confia)] if n in cerebros.NOMES and n != 'local']}


@app.put('/psia')
async def guardar_psia(corpo: dict):
    """{"cerebros": ["claude"]}, na ordem dele. Vazio: ela só fala pelo PC."""
    if not isinstance(corpo.get('cerebros'), list):
        return JSONResponse({'erro': 'cerebros_invalidos'}, status_code=400)
    psia.guardar_confianca([str(c) for c in corpo['cerebros']])
    return await ler_psia()


@app.get('/privado')
async def ler_privado():
    """Quem pode ler o que é privado, fora o modelo do PC (psia.liberados). `aviso`: o que ele precisa saber daquele serviço."""
    libera = psia.liberados()
    return {'cerebros': [{'id': n, 'nome': cerebros.NOMES[n], 'confia': n in libera, 'disponivel': cerebros.disponivel(n),
                          'aviso': psia.AVISOS.get(n, '')}
                         for n in [*libera, *(c for c in cerebros.NOMES if c not in libera)] if n in cerebros.NOMES and n != 'local']}


@app.put('/privado')
async def guardar_privado(corpo: dict):
    """{"cerebros": ["claude", "groq"]}. Vazio: o privado só sai do banco pro modelo do PC."""
    if not isinstance(corpo.get('cerebros'), list):
        return JSONResponse({'erro': 'cerebros_invalidos'}, status_code=400)
    psia.guardar_liberados([str(c) for c in corpo['cerebros']])
    return await ler_privado()


@app.get('/psia/notou')
async def ler_o_que_ela_notou():
    """As observações da PSIA, com as falas de onde cada uma saiu (padroes.py). `falas`: quantas ela tem pra ler."""
    from . import padroes
    return {'observacoes': padroes.listar(), 'falas': banco.quantas_intimas(0)}


@app.post('/psia/notou')
async def ela_le_agora():
    """Lê já, sem esperar a leitura do dia."""
    from . import padroes
    try:
        r = await padroes.ler()
    except (ollama.OllamaIndisponivel, ollama.ModeloInexistente, cerebros.CerebroFalhou):
        return JSONResponse({'erro': 'sem_modelo', 'motivo': 'Nenhuma IA em que você confia pra isso respondeu agora.'}, status_code=503)
    return {**await ler_o_que_ela_notou(), 'novas': len(r['novas'])}


@app.put('/psia/notou/{id_}')
async def responder_ao_que_ela_notou(id_: int, corpo: dict):
    """{} confirma; {"texto"} corrige: as palavras dele passam a valer."""
    texto = ' '.join(str(corpo.get('texto') or '').split())[:600]
    if not banco.mudar_observacao(id_, 'corrigido' if texto else 'certo', texto or None):
        return JSONResponse({'erro': 'inexistente'}, status_code=404)
    return await ler_o_que_ela_notou()


@app.delete('/psia/notou/{id_}')
async def arrancar_a_pagina(id_: int):
    if not banco.arrancar_observacao(id_):
        return JSONResponse({'erro': 'inexistente'}, status_code=404)
    return await ler_o_que_ela_notou()


@app.put('/personalidades/{id_}/tom')
async def ajustar_tom(id_: str, corpo: dict):
    """{"tom": "menos formal"}; vazio volta ao de sempre."""
    try:
        return {'tom': personalidades.ajustar_tom(id_, corpo.get('tom'))}
    except KeyError:
        return JSONResponse({'erro': 'nao_existe'}, status_code=404)


@app.post('/avisos/resposta')
async def avisar_resposta(corpo: dict):
    """A última resposta da conversa num aviso do Windows (avisos.resposta)."""
    return {'ok': await avisos.resposta(int(corpo.get('conversa') or 0))}


@app.get('/notas')
async def ler_notas():
    """As observações que ele ainda não viu, e o urgente que espera uma voz."""
    return {'notas': [{**n, 'nome': personalidades.de(n['quem']).nome} for x in banco.notas_novas() if (n := repetidos.na_tela(x))],
            'falar': notas.pra_falar(), 'falando': notas.falando()}


@app.post('/notas/vistas')
async def ver_todas_as_notas():
    return {'vistas': banco.ver_nota()}


@app.post('/notas/{id_}/vista')
async def ver_uma_nota(id_: int):
    return {'vistas': banco.ver_nota(id_)}


@app.get('/notas/{id_}/pedido')
async def pedido_da_nota(id_: int):
    """O que o botão da observação manda numa conversa nova (repetidos.py). A nota é vista por quem clicou, na tela."""
    n = banco.nota(id_)
    texto = repetidos.pedido(n['chave']) if n else None
    return {'texto': texto} if texto else JSONResponse({'erro': 'nao_existe'}, status_code=404)


class PegarFala(BaseModel):
    chave: str


@app.post('/notas/falar')
async def pegar_fala(corpo: PegarFala):
    """Uma tela vai falar o urgente: só a primeira que pedir recebe True."""
    return {'pode': notas.pegar(corpo.chave)}


class FalarUrgente(BaseModel):
    ligado: bool


@app.put('/notas/ajustes')
async def ajustar_notas(corpo: FalarUrgente):
    banco.guardar_ajuste('falar_urgente', corpo.ligado)
    return {'falando': notas.falando()}


@app.get('/consumo')
async def ver_consumo(dias: int = 7):
    """O que cada cérebro, função e agente gastou, por dia, e o que cada serviço
    disse que resta (consumo.py)."""
    return await asyncio.to_thread(consumo.relatorio, max(1, min(dias, 365)))


@app.get('/qualidade')
async def ver_qualidade(dias: int = 30):
    """Por função: quantas vezes rodou e deu certo, os votos, as últimas falhas;
    e os testes de qualidade com meta."""
    from . import qualidade
    return await asyncio.to_thread(qualidade.relatorio, max(1, min(dias, 3650)))


@app.put('/mensagens/{mensagem}/voto')
async def votar(mensagem: int, corpo: Voto):
    """O 👍/👎 numa resposta (null tira). 404 se não é resposta de um cérebro."""
    if not banco.votar(mensagem, corpo.voto):
        return JSONResponse({'erro': 'resposta_inexistente'}, status_code=404)
    return {'ok': True, 'voto': corpo.voto}


@app.get('/voz/teste/roteiro')
async def roteiro_do_teste():
    """O roteiro do teste da escuta: cada frase, o tipo (chamada ou sem "Solis")
    e a janela em segundos da gravação."""
    from . import voz_teste
    return voz_teste.roteiro()


@app.get('/voz/teste')
async def listar_testes():
    from . import voz_teste
    return {'testes': await asyncio.to_thread(voz_teste.listar),
            'medindo': [i for i, t in _medindo.items() if not t.done()]}


@app.post('/voz/teste')
async def guardar_teste(request: Request):
    """A gravação (WAV 16 kHz mono no corpo) e, no cabeçalho X-Solis-Roteiro, os
    tempos de verdade de cada frase. Já começa a medir com a escuta de hoje."""
    from urllib.parse import unquote

    from . import voz_teste
    try:
        passos = json.loads(unquote(request.headers.get('x-solis-roteiro', ''))) or None
    except ValueError:
        passos = None
    try:
        r = await asyncio.to_thread(voz_teste.guardar, await request.body(), passos)
    except voz_teste.TesteInvalido as e:
        return JSONResponse({'erro': 'teste_invalido', 'motivo': str(e)}, status_code=400)
    # A escuta como está, e a com o Silero VAD: a decisão sai da voz dele.
    _comecar_medida(r['id'], 'atual', 'silero')
    return r


def _comecar_medida(id_: str, *motores: str) -> None:
    from . import voz_teste

    async def medir():
        for motor in motores:  # uma de cada vez: o Whisper é um só
            try:
                await voz_teste.medir(id_, motor)
            except Exception:
                log.exception('a medida %s do teste da escuta %s falhou', motor, id_)
    _medindo[id_] = asyncio.create_task(medir())


@app.post('/voz/teste/{id_}/medir')
async def medir_teste(id_: str, motor: str = 'atual'):
    from . import voz_teste
    if not (voz_teste.pasta() / id_ / 'gravacao.wav').is_file():
        return JSONResponse({'erro': 'teste_inexistente'}, status_code=404)
    if id_ in _medindo and not _medindo[id_].done():
        return {'medindo': True}
    _comecar_medida(id_, motor)
    return {'medindo': True}


@app.get('/voz/teste/{id_}/medida/{motor}')
async def ler_medida(id_: str, motor: str):
    from . import voz_teste
    arquivo = voz_teste.pasta() / id_ / f'medida-{motor}.json'
    if not re.match(r'^[0-9-]+$', id_) or not re.match(r'^[a-z0-9-]+$', motor) or not arquivo.is_file():
        return JSONResponse({'erro': 'medida_inexistente'}, status_code=404)
    return json.loads(arquivo.read_text(encoding='utf-8'))


@app.websocket('/escuta')
async def escuta(ws: WebSocket):
    """O microfone aberto do navegador: áudio PCM 16 bits, 16 kHz, mono, em
    pedaços binários. Primeiro {"tipo": "pronta"} (ou {"tipo": "erro"} e fecha);
    a tela só abre o microfone depois. Volta {"tipo": "ativou"} ao ouvir a palavra e, quando a
    pessoa para de falar, {"tipo": "texto", "texto"} (ou {"tipo": "nada"}).
    Texto {"pausa": true} do navegador suspende a escuta — enquanto o Solis
    fala, a voz dele não pode acordar ele mesmo. {"pausa": false, "seguir": true}
    quando a fala dele acabou numa pergunta: o pedido abre sem o "Solis" (volta
    {"tipo": "ativou"}, e o resto como depois da palavra). {"chamar": true} é o
    atalho do teclado: abre o pedido do mesmo jeito.

    O pedido ao vivo (pedido_ao_vivo.py, 22/11/2026): com {"conversa": id,
    "falar": true} da tela, o pedido que não é privado vai fala pra fala pro
    Gemini Live — {"tipo": "ao_vivo", "pedido"}, a voz dele (PCM 16 bits, 24 kHz,
    binário) e {"tipo": "ao_vivo_fim", "conversa", "pedido", "disse"}. O privado,
    a falha e o que precisa de cartão voltam como sempre: {"tipo": "texto"}."""
    await ws.accept()
    try:
        escutando = await asyncio.to_thread(ativacao.Escuta)
    except Exception as e:
        await ws.send_json({'tipo': 'erro', 'motivo': str(e)[:300]})
        await ws.close()
        return
    # Quem confere a palavra já sobe agora: frio, o primeiro "Solis" esperava
    # ~7 s pela decisão (16/11/2026). Online (a Groq transcreve o pedido), é o
    # Whisper pequeno (453 MB da placa); offline, o turbo (1,2 GB). Com a escuta
    # rápida ligada (?segurar=1, o padrão; Configurações → Voz), ele fica
    # carregado enquanto a escuta estiver aberta (17/11/2026: a opção é do Matheus).
    pequeno = transcricao.online() and transcricao.pequeno_disponivel()
    segurado = (transcricao if pequeno else voz) if ws.query_params.get('segurar', '1') != '0' else None
    if segurado:
        segurado.segurar()
    _aquecer_whisper(pequeno)
    pausada = cedida = False
    pausou_em = 0.0
    # O pedido ao vivo (pedido_ao_vivo.py): a conversa aberta na tela e se a
    # resposta é falada (a tela manda); a sessão do Gemini, já aberta e quente
    # enquanto a escuta está ligada (pedido_ao_vivo.QUENTE_S: trocada depois de
    # cada uso e antes de envelhecer); e a resposta, em segundo plano.
    ao_vivo = {'conversa': None, 'falar': False}
    sessao_viva = None
    tarefa_viva: asyncio.Task | None = None

    def preparar_ao_vivo() -> None:
        """Deixa uma sessão quente pronta (a que está aberta, se ainda serve)."""
        nonlocal sessao_viva
        from . import pedido_ao_vivo
        # Com a casa na nuvem, a conversa mora lá: o ouvido do PC só entrega o texto, e a tela manda.
        if not ao_vivo['falar'] or casa.na_nuvem() or not pedido_ao_vivo.disponivel():
            largar_ao_vivo()
            return
        # Na voz de quem está falando na conversa (personalidades.py): se o
        # pedido chamar outra, a sessão é aberta de novo com a voz dela.
        atual = personalidades.da_conversa(ao_vivo['conversa'])
        if atual == 'psia':
            largar_ao_vivo()  # a conversa com ela não passa pelo Google
            return
        if pedido_ao_vivo.quente(sessao_viva, ao_vivo['conversa'], atual):
            return
        largar_ao_vivo()
        sessao_viva = pedido_ao_vivo.Sessao(ao_vivo['conversa'], personalidades.voz_gemini(atual), quem=atual)
        sessao_viva.abrir()

    async def manter_quente() -> None:
        """Troca a sessão parada antes de o Google encerrá-la."""
        while True:
            await asyncio.sleep(60)
            try:
                preparar_ao_vivo()
            except Exception:  # noqa: BLE001 — a sessão quente nunca derruba a escuta
                log.exception('pedido ao vivo: a sessão quente não abriu')

    def largar_ao_vivo() -> None:
        nonlocal sessao_viva
        if sessao_viva is not None:
            asyncio.ensure_future(sessao_viva.fechar())
            sessao_viva = None

    async def responder_ao_vivo(texto: str, texto_s: float | None = None) -> bool:
        """O pedido vai ao vivo (True) ou pelo caminho de hoje (False: privado, sem
        fala, sem o Gemini, ou a resposta não é falada). Anota o caminho no
        registro da voz (registro_voz.py), com quanto o texto levou."""
        nonlocal sessao_viva, tarefa_viva, pausada
        from . import pedido_ao_vivo
        # Os pedidos rápidos (hora, agenda, lembrete, lançamento: rapidas.py) saem em
        # código, na hora, pelo caminho de hoje — sem gastar o Gemini.
        caminho = ('nada' if not ativacao.tem_fala(texto) else 'privado' if pedido_ao_vivo.privado(texto)
                   else 'rapida' if rapidas.responder(texto, datetime.now()) is not None
                   else 'conversa' if pedido_ao_vivo.pede_conversa(texto)
                   else 'texto' if not ao_vivo['falar'] or casa.na_nuvem() else 'texto_sem_gemini' if not pedido_ao_vivo.disponivel()
                   else 'intimo' if await psia.eh_intimo(texto, ao_vivo['conversa'])
                   else None)
        if caminho is not None:
            # A sessão quente fica pro próximo pedido; sem a resposta falada ou
            # sem o Gemini, não serve.
            if caminho in ('texto', 'texto_sem_gemini'):
                largar_ao_vivo()
            registro_voz.anotar('pedido', caminho=caminho, texto_s=texto_s)
            return False
        atual = personalidades.da_conversa(ao_vivo['conversa'])
        agora = personalidades.quem(texto, atual)
        sessao = sessao_viva
        if not pedido_ao_vivo.quente(sessao, ao_vivo['conversa'], agora):
            # Outra personalidade: a voz é da sessão, então abre outra (medido: ~0,3 s).
            if sessao is not None:
                asyncio.ensure_future(sessao.fechar())
            sessao = pedido_ao_vivo.Sessao(ao_vivo['conversa'], personalidades.voz_gemini(agora), quem=agora,
                                           entrou=agora != atual)
        sessao_viva = None
        # Enquanto o Solis responde, a escuta não ouve (senão a voz dele nas caixas
        # entraria na fila do microfone); a tela tira a pausa quando a voz acabar.
        pausada = True
        tarefa_viva = asyncio.ensure_future(_ao_vivo(sessao, texto, texto_s))
        return True

    async def _ao_vivo(sessao, texto: str, texto_s: float | None = None) -> None:
        nonlocal pausada
        from . import conversa_voz, pedido_ao_vivo
        enviou = False
        try:
            await ws.send_json({'tipo': 'ao_vivo', 'pedido': texto, 'quem': sessao.quem})

            async def enviar_audio(pedaco: bytes) -> None:
                nonlocal enviou
                enviou = True
                await ws.send_bytes(pedaco)
            async def enviar_texto(disse: str) -> None:
                await ws.send_json({'tipo': 'ao_vivo_texto', 'disse': disse})
            try:
                r = await sessao.responder(texto, enviar_audio, enviar_texto)
            except pedido_ao_vivo.Falhou as e:
                log.info('pedido ao vivo: %s; segue pelo caminho de hoje', e)
                registro_voz.anotar('pedido', caminho='falhou', motivo=registro_voz.motivo_da_falha(str(e)),
                                    texto_s=texto_s)
                if any(x in str(e) for x in ('429', 'quota', 'RESOURCE_EXHAUSTED', 'chave', '403')):
                    conversa_voz.deixar_gemini(str(e))
                pausada = False
                await ws.send_json({'tipo': 'texto', 'texto': texto})
                return
            if r.passar is not None:
                # Precisa de cartão (abrir programa, arquivo, skill...): o caminho de hoje.
                log.info('pedido ao vivo: passou pro caminho completo')
                registro_voz.anotar('pedido', caminho='passou', texto_s=texto_s)
                pausada = False
                await ws.send_json({'tipo': 'texto', 'texto': texto})
                return
            conversa = ao_vivo['conversa'] or banco.nova_conversa()
            banco.guardar_personalidade(conversa, sessao.quem)
            conversa_voz.salvar_turno(conversa, texto, r.disse, personalidade=sessao.quem)
            log.info('pedido ao vivo: primeiro som em %s s (%s)%s', r.primeiro_som,
                     ', '.join(r.ferramentas) or 'sem ferramenta',
                     f'; o "Deixa eu ver." em {r.aviso} s' if r.aviso is not None else '')
            registro_voz.anotar('pedido', caminho='ao_vivo', texto_s=texto_s, primeiro_som_s=r.primeiro_som,
                                aviso_s=r.aviso, ferramentas=r.ferramentas or None)
            await ws.send_json({'tipo': 'ao_vivo_fim', 'conversa': conversa, 'pedido': texto, 'disse': r.disse,
                                'quem': sessao.quem})
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            if not enviou:
                pausada = False
            await sessao.fechar()
            # A próxima já começa a abrir: o próximo "Solis" não espera a conexão.
            with contextlib.suppress(Exception):
                preparar_ao_vivo()
    log.info('escuta: conectada')
    # A palavra treinada em modo sombra (21/11/2026): ouve junto com o Whisper e
    # só anota no log quando acordaria — e, a cada ativação do Whisper, se ela
    # também ouviu. Um dia de uso em casa mede as duas lado a lado antes de ela
    # decidir sozinha. SOLIS_PALAVRA_SOMBRA=0 tira.
    sombra = await asyncio.to_thread(_palavra_sombra)
    sombra_ultimo = sombra_disparo = -99.0
    sombra_seguidas, sombra_pico = 0, 0.0
    recente: deque = deque(maxlen=ativacao.TAXA * 3)  # os últimos 3 s, pras amostras ao vivo
    # Outro programa no microfone (o Discord numa chamada): a tela solta o
    # microfone e o som da escuta, e volta quando ele soltar (microfone.py).
    fila = microfone.vigia.entrar()
    vigiando = None

    # O microfone direto do Windows (microfone_nativo.py, 21/11/2026): o servidor
    # grava e a tela não abre o dela — aberto na janela, ele estragava o som do
    # Discord. Nesse modo a escuta não sai do caminho de ninguém.
    nativo = None
    audio_nativo: asyncio.Queue = asyncio.Queue()
    if microfone.NATIVO:
        from . import microfone_nativo
        nativo = microfone_nativo.Gravador()
        try:
            await asyncio.to_thread(nativo.abrir, asyncio.get_running_loop(), audio_nativo)
        except Exception as e:  # noqa: BLE001 — sem o nativo, a escuta segue pela tela
            log.warning('escuta: o microfone do Windows não abriu (%s); segue pela tela', e)
            nativo = None

    async def vigiar():
        nonlocal cedida
        while True:
            outros = await fila.get()
            if not microfone.CEDER or nativo is not None:
                continue  # a escuta continua junto (microfone.CEDER, ou o microfone nativo)
            if outros and not cedida:
                cedida = True
                await ws.send_json({'tipo': 'ceder', 'por': outros})
            elif not outros and cedida:
                cedida = False
                await ws.send_json({'tipo': 'retomar'})
    t_ws = t_audio = None
    quente = None
    try:
        # Quem está no microfone agora, antes da tela abrir o dela.
        await microfone.vigia.primeira_leitura()
        if microfone.vigia.outros and microfone.CEDER and nativo is None:
            cedida = True
            await ws.send_json({'tipo': 'ceder', 'por': microfone.vigia.outros})
        vigiando = asyncio.create_task(vigiar())
        quente = asyncio.create_task(manter_quente())
        # A tela só abre o microfone depois disto: escuta que não funciona (falta o
        # modelo, por exemplo) não pode deixar o microfone do PC aberto à toa.
        # Com o microfone nativo, a tela não abre o dela ("microfone": "servidor").
        await ws.send_json({'tipo': 'pronta', **({'microfone': 'servidor'} if nativo is not None else {})})
        while True:
            if nativo is None:
                msg = await ws.receive()
            else:
                # O que chegar primeiro: um pedido da tela (pausa) ou um pedaço do microfone.
                t_ws = t_ws or asyncio.ensure_future(ws.receive())
                t_audio = t_audio or asyncio.ensure_future(audio_nativo.get())
                feitos, _ = await asyncio.wait({t_ws, t_audio}, return_when=asyncio.FIRST_COMPLETED)
                if t_ws in feitos:
                    msg, t_ws = t_ws.result(), None
                else:
                    msg, t_audio = {'bytes': t_audio.result()}, None
            if msg.get('type') == 'websocket.disconnect':
                break
            if msg.get('text'):
                try:
                    pedido = json.loads(msg['text'])
                except ValueError:
                    continue
                if 'conversa' in pedido or 'falar' in pedido:
                    # A conversa aberta na tela e se a resposta é falada: o pedido ao
                    # vivo. A sessão quente já abre (ou troca, se a conversa mudou).
                    ao_vivo['conversa'] = pedido.get('conversa', ao_vivo['conversa'])
                    ao_vivo['falar'] = bool(pedido.get('falar', ao_vivo['falar']))
                    preparar_ao_vivo()
                    if 'pausa' not in pedido:
                        continue
                if pedido.get('chamar'):
                    # O atalho do teclado: abre o pedido sem a palavra. Com o Solis
                    # falando não, como o "Solis" dito: a voz dele entraria no pedido.
                    if not pausada and not cedida and escutando.chamar():
                        registro_voz.anotar('acordou', por='atalho')
                        await ws.send_json({'tipo': 'ativou'})
                        _aquecer(personalidades.da_conversa(ao_vivo['conversa']) if ao_vivo['falar'] else None)
                        preparar_ao_vivo()
                    continue
                agora_pausada = bool(pedido.get('pausa'))
                # Relato do Matheus (20/11/2026): chamou, o Solis respondeu, e na
                # vez seguinte o "Solis" não acordou mais — e o log não dizia se
                # a escuta estava pausada (o Solis falando) ou se ouviu e não
                # reconheceu. Agora diz quando pausa e quanto tempo ficou.
                if agora_pausada and not pausada:
                    pausou_em = time.monotonic()
                    log.info('escuta: pausada (o Solis falando)')
                elif pausada and not agora_pausada:
                    log.info('escuta: voltou a ouvir depois de %.1f s pausada', time.monotonic() - pausou_em)
                pausada = agora_pausada
                # A fala dele acabou numa pergunta: ouve a resposta sem o "Solis".
                if pedido.get('seguir') and not pausada and escutando.seguir():
                    registro_voz.anotar('acordou', por='seguir')
                    await ws.send_json({'tipo': 'ativou'})
                    _aquecer(personalidades.da_conversa(ao_vivo['conversa']) if ao_vivo['falar'] else None)
                    preparar_ao_vivo()
                continue
            if pausada or cedida or not msg.get('bytes'):
                continue
            if sombra is not None:
                pcm = np.frombuffer(msg['bytes'][:len(msg['bytes']) // 2 * 2], dtype=np.int16)
                recente.extend(pcm.tolist())
                try:
                    notas = await asyncio.to_thread(sombra.alimentar, pcm)
                except Exception:  # noqa: BLE001 — a sombra nunca derruba a escuta
                    log.exception('escuta: a palavra treinada falhou; segue sem ela')
                    notas, sombra = [], None
                for nota in notas:
                    sombra_ultimo += 0.08
                    sombra_seguidas = sombra_seguidas + 1 if nota >= palavra.LIMIAR_SOLIS else 0
                    sombra_pico = max(sombra_pico, nota) if sombra_seguidas else 0.0
                    if sombra_seguidas >= palavra.PACIENCIA and sombra_ultimo - sombra_disparo > 1.5:
                        sombra_disparo = sombra_ultimo
                        log.info('escuta: a palavra treinada acordaria (nota %.2f)', sombra_pico)
                        registro_voz.anotar('sombra', nota=round(float(sombra_pico), 2))
                        # Os últimos 3 s (o que ela achou que era "Solis"): pros alarmes falsos.
                        _guardar_amostra_viva('palavra', np.array(recente, dtype=np.int16), sombra_pico)
            # Gerador: cada decisão (confirmar/descartar) vale já pro quadro seguinte.
            for tipo, audio in escutando.alimentar(msg['bytes']):
                if tipo == 'ativou':
                    registro_voz.anotar('acordou', por='motor')
                    await ws.send_json({'tipo': 'ativou'})
                    _aquecer(personalidades.da_conversa(ao_vivo['conversa']) if ao_vivo['falar'] else None)
                    preparar_ao_vivo()
                elif tipo in ('previa', 'frase'):
                    # Whisper: o começo de um trecho de fala tem "Solis"?
                    t0 = time.monotonic()
                    ouvido = await _transcrever_escuta(tipo, audio)
                    achou, resto = ativacao.palavra_no_inicio(ouvido)
                    demora = time.monotonic() - t0
                    if demora > 1.5:
                        # Sem o que foi dito: só quanto demorou (pra achar chamada perdida).
                        log.info('escuta: a decisão do trecho demorou %.1f s', demora)
                    if not achou:
                        # Só a palavra mais parecida com "Solis" (quando parece), nunca
                        # o resto do que foi dito: pra ver o "Solis" que não acordou.
                        perto = ativacao.mais_perto(ouvido)
                        log.info('escuta: %.1f s de fala sem "Solis"%s', (len(audio) - 44) / 2 / ativacao.TAXA,
                                 f' (o mais parecido: {perto!r})' if perto else '')
                        escutando.descartar()
                        continue
                    # Só o pedaço que valeu como "Solis", nunca o resto do que foi
                    # dito: pra achar a próxima ativação sem chamada (19/11/2026).
                    log.info('escuta: ativou com %r', ativacao.como_chamou(ouvido))
                    ouviu = None
                    if sombra is not None:
                        ouviu = sombra_ultimo - sombra_disparo < 4
                        log.info('escuta: a palavra treinada %s', 'também ouviu' if ouviu else 'NÃO ouviu')
                        # O trecho que o Whisper ouviu (com o "Solis"): o positivo ao vivo.
                        _guardar_amostra_viva('whisper', np.frombuffer(audio[44:], dtype=np.int16),
                                              1.0 if ouviu else 0.0)
                    registro_voz.anotar('acordou', por='whisper', sombra=ouviu, decisao_s=round(demora, 2))
                    # "Solis, ." (o ruído virou ponto): vale como só "Solis".
                    resto = resto if ativacao.tem_fala(resto) else ''
                    await ws.send_json({'tipo': 'ativou'})
                    _aquecer(personalidades.da_conversa(ao_vivo['conversa']) if ao_vivo['falar'] else None)
                    preparar_ao_vivo()
                    pronto = escutando.confirmar(atraso=demora, resto=resto if tipo == 'frase' else '')
                    if pronto:
                        # "Solis, que horas são?" de uma vez, e acabou: já é o comando.
                        if not await responder_ao_vivo(pronto, round(demora, 2)):
                            await ws.send_json({'tipo': 'texto', 'texto': pronto})
                elif tipo == 'rascunho':
                    # A cascata: calado há pouco, o texto adianta; vale se ele não voltar a falar.
                    _, texto = ativacao.palavra_no_inicio(await _transcrever_escuta(tipo, audio))
                    escutando.guardar_rascunho(texto)
                elif audio is None:
                    largar_ao_vivo()
                    registro_voz.anotar('pedido', caminho='nada')
                    await ws.send_json({'tipo': 'nada'})
                else:
                    # Com o rascunho valendo, o texto já está pronto; senão, o Whisper agora.
                    # O comando pode trazer a própria palavra no começo (veio do trecho).
                    t_fim = time.monotonic()  # o fim da fala, confirmado pelo silêncio
                    texto = escutando.pronto
                    if texto is None:
                        _, texto = ativacao.palavra_no_inicio(await _transcrever_escuta(tipo, audio))
                    # O texto conferido vai ao vivo (pedido_ao_vivo.py), ou como sempre.
                    if await responder_ao_vivo(texto, round(time.monotonic() - t_fim, 2)):
                        continue
                    # Sem palavra nenhuma (o "." do ruído), não vira mensagem.
                    await ws.send_json({'tipo': 'texto', 'texto': texto} if ativacao.tem_fala(texto) else {'tipo': 'nada'})
    except WebSocketDisconnect:
        pass
    finally:
        if vigiando is not None:
            vigiando.cancel()
        if quente is not None:
            quente.cancel()
        for t in (t_ws, t_audio):
            if t is not None:
                t.cancel()
        if nativo is not None:
            # Direto, sem esperar uma thread: com a conexão cancelada (o servidor
            # reiniciando), um await aqui não roda, e o microfone ficaria aberto.
            nativo.fechar()
        microfone.vigia.sair(fila)
        largar_ao_vivo()
        if tarefa_viva is not None and not tarefa_viva.done():
            tarefa_viva.cancel()
        log.info('escuta: desconectada' + (' (estava pausada)' if pausada else ''))
        escutando.fechar()
        if segurado:
            segurado.soltar()


# — O modo Conversa (conversa_voz.py) ——————————————————————————————————————————————

SEM_CAMINHO_INTIMO = 'Isso eu prefiro ouvir sem passar pelo Google. Me chama com "Solis", ou escreve.'


@app.websocket('/conversa-voz')
async def conversa_por_voz(ws: WebSocket):
    """O bate-papo por voz em tempo real (Gemini Live). A tela manda o microfone
    (PCM 16 bits, 16 kHz) em pedaços binários e {"fim": true} pra sair; recebe
    {"tipo": "pronta", "conversa"}, a voz dele (PCM 16 bits, 24 kHz, binário),
    {"tipo": "ouviu"|"disse", "texto"}, {"tipo": "interrompido"}, {"tipo":
    "turno"} (uma troca salva na conversa) e {"tipo": "fim", "motivo"}.

    Sem o Gemini (sem chave, a faixa grátis acabou, caiu no meio), segue pela
    reserva da Groq (conversa_voz.conduzir_reserva), com {"tipo": "reserva"}
    avisando a tela; o resto da conversa é igual."""
    from . import conversa_voz
    await ws.accept()
    q = ws.query_params.get('conversa', '')
    conversa = int(q) if q.isdigit() else banco.nova_conversa()
    reserva = conversa_voz.reserva_disponivel()
    sessao_cm = None
    # Com a PSIA, o microfone não vai direto pro Google: a reserva transcreve no PC.
    com_ela = personalidades.da_conversa(conversa) == 'psia'
    if com_ela and not reserva:
        await ws.send_json({'tipo': 'erro', 'motivo': SEM_CAMINHO_INTIMO})
        await ws.close()
        return
    if not com_ela and not conversa_voz.gemini_descansando():
        try:
            sessao_cm = conversa_voz.abrir(conversa, personalidades.voz_gemini(personalidades.da_conversa(conversa)))
        except conversa_voz.SemChave as e:
            if not reserva:
                await ws.send_json({'tipo': 'erro', 'motivo': str(e)})
                await ws.close()
                return
    elif not com_ela and not reserva:
        await ws.send_json({'tipo': 'erro', 'motivo': 'o Gemini falhou há pouco e a Groq não está disponível'})
        await ws.close()
        return
    pronta = False

    async def avisar_pronta() -> None:
        nonlocal pronta
        if not pronta:
            pronta = True
            await ws.send_json({'tipo': 'pronta', 'conversa': conversa})

    async def receber() -> dict:
        msg = await ws.receive()
        if msg.get('type') == 'websocket.disconnect':
            return {'saiu': True}
        if msg.get('bytes'):
            return {'audio': msg['bytes']}
        if msg.get('text'):
            try:
                return {'fim': True} if json.loads(msg['text']).get('fim') else {}
            except ValueError:
                return {}
        return {}

    async def ao_turno(fala_dele: str, resposta: str, cerebro: str = 'gemini-live') -> None:
        id_pessoa, _ = conversa_voz.salvar_turno(conversa, fala_dele, resposta, cerebro)
        if fala_dele and id_pessoa and not memoria.so_ordem(fala_dele):
            # O aprendizado, como no modo Pedido: o que ele disse pode virar memória.
            async def aprender():
                modelo = await _modelo_de_fundo(MODELO_FUNDO)
                await memoria.aprender(modelo, conversa, fala_dele, [], id_pessoa)
            tarefa = asyncio.create_task(aprender())
            _tarefas.add(tarefa)
            tarefa.add_done_callback(_tarefas.discard)

    async def local(instrucao: str, texto: str) -> str:
        # O privado, pela reserva, quando a Groq não está entre os liberados: o modelo daqui.
        return await ollama.responder_texto(await _modelo_de_fundo(MODELO_FUNDO), instrucao, texto, pensar=False)

    motivo = 'erro' if sessao_cm is None else ''
    if sessao_cm is not None:
        try:
            async with sessao_cm as sessao:
                await avisar_pronta()
                motivo = await conversa_voz.conduzir(sessao, receber, ws.send_bytes, ws.send_json, ao_turno)
        except WebSocketDisconnect:
            motivo = 'saiu'
        except Exception as e:  # noqa: BLE001 — a conexão com o Gemini caiu ou recusou
            log.warning('o modo conversa não abriu ou caiu: %s', e)
            motivo = 'erro'
            if not reserva:
                with contextlib.suppress(Exception):
                    await ws.send_json({'tipo': 'erro', 'motivo': f'{type(e).__name__}: {e}'[:200]})
        if motivo == 'erro':
            conversa_voz.deixar_gemini('não abriu ou caiu')
    if motivo == 'intimo' and not reserva:
        with contextlib.suppress(Exception):
            await ws.send_json({'tipo': 'erro', 'motivo': SEM_CAMINHO_INTIMO})
    if motivo in ('erro', 'intimo') and reserva:
        # Quem transcreve na reserva (o pequeno confere o privado antes da Groq)
        # fica carregado enquanto ela durar: frio, o primeiro pedido esperava ele subir.
        pequeno = transcricao.online() and transcricao.pequeno_disponivel()
        segurado = transcricao if pequeno else voz
        segurado.segurar()
        _aquecer_whisper(pequeno)
        try:
            await avisar_pronta()
            await ws.send_json({'tipo': 'reserva'})
            motivo = await conversa_voz.conduzir_reserva(conversa, receber, ws.send_bytes, ws.send_json, ao_turno,
                                                         local=local)
        except WebSocketDisconnect:
            motivo = 'saiu'
        except Exception as e:  # noqa: BLE001 — a reserva também caiu: avisa e fecha
            log.warning('o modo conversa caiu na reserva: %r', e)
            motivo = 'erro'
            with contextlib.suppress(Exception):
                await ws.send_json({'tipo': 'erro', 'motivo': f'{type(e).__name__}: {e}'[:200]})
        finally:
            segurado.soltar()
    with contextlib.suppress(Exception):
        await ws.send_json({'tipo': 'fim', 'motivo': motivo})
        await ws.close()


# — A legenda ao vivo do que toca no PC (legenda.py, som_do_pc.py) ————————————————————

@app.websocket('/legenda')
async def legenda_ao_vivo(ws: WebSocket):
    """O som que sai do PC (a reunião do Teams, do Meet, um vídeo, um jogo), em
    português enquanto a pessoa fala, de qualquer língua. `?privado=1`: o
    cadeado, nada sai do PC. `?tela=1` (ou {"tela": true|false} no meio): o
    texto em outra língua que aparece na janela da frente também
    (legenda_tela.py), em {"tipo": "legenda_tela", ...}; {"tipo": "tela",
    "ligada"} confirma. `?mic=1` (ou {"mic": true|false}): o microfone dele
    também, só pra ata (legenda_voz.py); {"tipo": "microfone", "ligado"}
    confirma.
    A tela recebe {"tipo": "pronta"|"legenda"|"aviso", ...} e, depois de mandar
    {"fim": true} (ou fechar), {"tipo": "fim", "ata", "minutos", ...}: a ata fica
    no servidor até ele guardar (POST /legenda/ata/{ata}) ou descartar."""
    from . import legenda, legenda_tela, legenda_voz, microfone_nativo, som_do_pc
    await ws.accept()
    privado = ws.query_params.get('privado') == '1'
    trava = asyncio.Lock()  # o som, a tela e o microfone mandam ao mesmo tempo

    async def mandar(evento: dict) -> None:
        async with trava:
            await ws.send_json(evento)
    fila: asyncio.Queue = asyncio.Queue()
    # Pra testar a tela sem pegar o que ele está ouvindo de verdade: um WAV no lugar.
    teste = os.environ.get('SOLIS_LEGENDA_TESTE')
    gravador = som_do_pc.Arquivo(teste) if teste else som_do_pc.Gravador()
    try:
        await asyncio.to_thread(gravador.abrir, asyncio.get_running_loop(), fila)
    except som_do_pc.SemSom as e:
        with contextlib.suppress(Exception):
            await ws.send_json({'tipo': 'erro', 'motivo': f'não consegui ouvir o som do PC ({e})'})
            await ws.close()
        return
    inicio = datetime.now()
    motor = legenda.Legenda(mandar, privado=privado)
    voz: legenda_voz.SuaVoz | None = None  # o microfone dele, pra ata
    mic: microfone_nativo.Gravador | None = None
    fila_mic: asyncio.Queue | None = None
    ouvindo_mic: asyncio.Task | None = None

    async def fonte():
        while (pcm := await fila.get()) is not None:
            if voz is not None:
                voz.som_do_pc(pcm)  # o eco é previsto pelo som do PC
            yield pcm

    async def fonte_mic(q: asyncio.Queue):
        while (pcm := await q.get()) is not None:
            yield pcm

    async def ligar_mic(valor: bool) -> None:
        nonlocal voz, mic, fila_mic, ouvindo_mic
        if valor and mic is None:
            gravador = microfone_nativo.Gravador()
            q: asyncio.Queue = asyncio.Queue()
            try:
                await asyncio.to_thread(gravador.abrir, asyncio.get_running_loop(), q)
            except Exception as e:  # noqa: BLE001 — sem microfone: a ata fica só com o som do PC
                log.info('legenda: o microfone não abriu (%s)', e)
                await mandar({'tipo': 'microfone', 'ligado': False,
                              'motivo': 'Não consegui abrir o seu microfone: a ata fica só com o som do PC.'})
                return
            if ouvindo_mic is not None:  # o de antes ainda terminando as falas dele
                with contextlib.suppress(BaseException):
                    await ouvindo_mic
            voz = voz or legenda_voz.SuaVoz(motor)
            mic, fila_mic = gravador, q
            ouvindo_mic = asyncio.create_task(voz.rodar(fonte_mic(q)))
        elif not valor and mic is not None:
            mic.fechar()
            fila_mic.put_nowait(None)  # as falas que faltam terminam sozinhas
            mic, fila_mic = None, None
        await mandar({'tipo': 'microfone', 'ligado': mic is not None})

    rodando = asyncio.create_task(motor.rodar(fonte()))
    na_tela: legenda_tela.LegendaDaTela | None = None
    lendo_tela: asyncio.Task | None = None

    async def ligar_tela(valor: bool) -> None:
        nonlocal na_tela, lendo_tela
        if valor and not legenda_tela.disponivel():
            await mandar({'tipo': 'tela', 'ligada': False, 'motivo': 'A legenda da tela só funciona no Windows.'})
            return
        if valor and (lendo_tela is None or lendo_tela.done()):
            na_tela = na_tela or legenda_tela.LegendaDaTela(mandar, privado=privado)
            lendo_tela = asyncio.create_task(na_tela.rodar())
        elif not valor and lendo_tela is not None:
            lendo_tela.cancel()
            with contextlib.suppress(BaseException):
                await lendo_tela
            lendo_tela = None
        await mandar({'tipo': 'tela', 'ligada': valor})

    if ws.query_params.get('tela') == '1':
        await ligar_tela(True)
    if ws.query_params.get('mic') == '1':
        await ligar_mic(True)

    async def esperar_fim() -> None:
        while True:
            msg = await ws.receive()
            if msg.get('type') == 'websocket.disconnect':
                return
            with contextlib.suppress(ValueError):
                dados = json.loads(msg['text']) if msg.get('text') else None
                if not isinstance(dados, dict):
                    continue
                if dados.get('fim'):
                    return
                if 'tela' in dados:
                    await ligar_tela(bool(dados['tela']))
                if 'mic' in dados:
                    await ligar_mic(bool(dados['mic']))

    ouvindo = asyncio.create_task(esperar_fim())
    try:
        await asyncio.wait([rodando, ouvindo], return_when=asyncio.FIRST_COMPLETED)
    finally:
        ouvindo.cancel()
        if lendo_tela is not None:
            lendo_tela.cancel()
            with contextlib.suppress(BaseException):
                await lendo_tela
        gravador.fechar()
        fila.put_nowait(None)
        if mic is not None:
            mic.fechar()
            fila_mic.put_nowait(None)
        try:
            uso = await asyncio.wait_for(rodando, legenda.ATRASO_S + 15)
        except Exception as e:  # noqa: BLE001 — o motor caiu: o que ele ouviu ainda vale
            log.warning('legenda: o motor terminou com erro: %r', e)
            uso = motor.resumo_do_uso()
        if ouvindo_mic is not None:
            with contextlib.suppress(BaseException):
                await asyncio.wait_for(ouvindo_mic, 15)
        ata = legenda.guardar_na_memoria(motor, inicio, voz)
        if na_tela is not None:
            uso['tela'] = na_tela.resumo_do_uso()
        if voz is not None:
            uso['voce'] = voz.resumo_do_uso()
        log.info('legenda: fim (%s)', uso)
        falas = len(motor.original.frases) + (len(voz.frases) if voz is not None else 0)
        with contextlib.suppress(Exception):
            await mandar({'tipo': 'fim', 'ata': ata, 'falas': falas, **uso})
            await ws.close()


@app.post('/legenda/ata/{senha}')
async def guardar_ata_da_legenda(senha: str):
    """Ele pediu: a reunião vira uma conversa (resumo, decisões, transcrição) e
    as tarefas dele entram na lista."""
    from . import legenda
    try:
        ata = await legenda.guardar(senha)
    except KeyError:
        return JSONResponse({'erro': 'essa reunião não está mais guardada (passou de 30 min)'}, status_code=404)
    if not casa.na_nuvem():
        return ata
    # A legenda ouve o PC, então a ata nasce aqui e segue pra nuvem, que é onde a tela vai abrir a conversa.
    try:
        await juntar.levar()
        la = await casa.id_de_la('conversas', ata['conversa'])
    except (juntar.NaoJuntou, casa.NaoMudou, httpx.HTTPError):
        la = None
    if la is None:
        return JSONResponse({'erro': 'guardei neste PC, mas a nuvem não recebeu. Vou tentar de novo com a próxima.'}, status_code=503)
    return {**ata, 'conversa': la}


@app.delete('/legenda/ata/{senha}')
async def descartar_ata_da_legenda(senha: str):
    from . import legenda
    return {'descartada': legenda.descartar(senha)}


# — Aprovações do agente (agente.py) ——————————————————————————————————————————————

class Aprovacao(BaseModel):
    aprovar: bool
    # Aprovar e não perguntar de novo nesta conversa (o comando exato, ou as edições).
    sempre: bool = False


@app.post('/aprovacoes/{id_}')
async def responder_aprovacao(id_: str, corpo: Aprovacao):
    """O Matheus respondeu o cartão de aprovação na conversa."""
    from . import agente
    if not agente.responder_aprovacao(id_, corpo.aprovar, corpo.sempre):
        return JSONResponse({'erro': 'aprovacao_inexistente'}, status_code=404)
    return {'ok': True}


# — Controle do PC (pc.py) ————————————————————————————————————————————————————————

def _estado_pc() -> dict:
    return {'ligada': pc.ligada(), 'pastas': pc.pastas(), 'disponivel': pc.disponivel()}


@app.get('/pc')
async def estado_pc():
    """A ferramenta Arquivos: ligada, as pastas autorizadas, e se está valendo."""
    return _estado_pc()


class PastasPc(BaseModel):
    pastas: list[str]


@app.put('/pc/pastas')
async def guardar_pastas_pc(corpo: PastasPc):
    try:
        pc.guardar_pastas(corpo.pastas)
    except ValueError as e:
        return JSONResponse({'erro': 'pasta_invalida', 'motivo': str(e)}, status_code=400)
    return _estado_pc()


class LigadaPc(BaseModel):
    ligada: bool


@app.put('/pc/ligada')
async def ligar_pc(corpo: LigadaPc):
    pc.ligar(corpo.ligada)
    return _estado_pc()


@app.get('/pc/registro')
async def registro_pc(limite: int = 50):
    """O que o Solis fez no computador, do mais novo pro mais antigo."""
    return banco.acoes(max(1, min(limite, 500)))


# — Agenda ————————————————————————————————————————————————————————————————————————

class NovoCompromisso(BaseModel):
    titulo: str
    dia: str
    hora: str | None = None
    duracao: int | None = None
    onde: str | None = None
    privado: bool = False
    # Como se diz: "toda terça e quinta", "dias úteis", "todo mês" (repeticao.py). Vazio: uma vez.
    repete: str | None = None


class MudancaCompromisso(BaseModel):
    titulo: str | None = None
    dia: str | None = None
    hora: str | None = None
    duracao: int | None = None
    onde: str | None = None
    repete: str | None = None
    # Num que se repete: o dia em que ele mexeu, e se é só aquele. Sem `so_este`, dali em diante.
    ocorrencia: str | None = None
    so_este: bool = False


def _regra(texto: str | None, dia: str | None) -> dict | None:
    if not (texto or '').strip():
        return None
    regra = repeticao.ler(texto, dia)
    if not regra:
        raise ValueError(texto)
    return regra


def _erro_compromisso(campos: dict) -> str | None:
    if 'titulo' in campos and not (campos['titulo'] or '').strip():
        return 'titulo_vazio'
    if 'dia' in campos and not campos['dia']:
        return 'dia_vazio'
    if erro := _prazo_valido(campos.get('dia'), campos.get('hora')):
        return 'dia_invalido' if erro == 'prazo_invalido' else erro
    duracao = campos.get('duracao')
    if duracao is not None and not 0 <= duracao <= 24 * 60:
        return 'duracao_invalida'
    return None


@app.get('/agenda')
async def listar_agenda(de: str, ate: str | None = None):
    """Os compromissos de `de` a `ate` (AAAA-MM-DD; sem `ate`, só o dia `de`),
    do dia inteiro pro mais tarde. Cada um com `origem`: a conversa de onde veio."""
    if _prazo_valido(de, None) or (ate and _prazo_valido(ate, None)):
        return JSONResponse({'erro': 'dia_invalido'}, status_code=400)
    from . import agendas_de_fora
    itens = banco.compromissos(de, ate or de)
    # As de fora (Google, Outlook) só se leem: id negativo (a tela não oferece
    # editar nem apagar) e `fonte` ("agenda Trabalho").
    try:
        fora = await asyncio.to_thread(agendas_de_fora.eventos, date.fromisoformat(de), date.fromisoformat(ate or de))
    except Exception:  # noqa: BLE001
        log.warning('agenda de fora na tela', exc_info=True)
        fora = []
    for i, e in enumerate(fora, 1):
        itens.append({'id': -i, 'titulo': e['titulo'], 'dia': e['dia'], 'hora': e['hora'], 'duracao': e['duracao'],
                      'onde': e['onde'] or None, 'conversa': None, 'origem': None, 'privado': False, 'criado': '',
                      'fonte': e['fonte']})
    itens.sort(key=lambda c: (c['dia'], c['hora'] is not None, c['hora'] or ''))
    return {'compromissos': itens}


@app.post('/agenda')
async def criar_compromisso(corpo: NovoCompromisso):
    campos = corpo.model_dump()
    if erro := _erro_compromisso(campos):
        return JSONResponse({'erro': erro}, status_code=400)
    try:
        regra = _regra(corpo.repete, corpo.dia)
    except ValueError:
        return JSONResponse({'erro': 'repeticao_invalida'}, status_code=400)
    id_ = banco.adicionar_compromisso(
        corpo.titulo.strip(), corpo.dia, corpo.hora or None, corpo.duracao, (corpo.onde or '').strip() or None,
        privado=corpo.privado, repete=regra,
    )
    return {'compromisso': banco.compromisso(id_)}


@app.patch('/agenda/{id_}')
async def mudar_compromisso(id_: int, corpo: MudancaCompromisso):
    campos = {k: getattr(corpo, k) for k in corpo.model_fields_set}
    if erro := _erro_compromisso(campos):
        return JSONResponse({'erro': erro}, status_code=400)
    if 'titulo' in campos:
        campos['titulo'] = campos['titulo'].strip()
    if 'onde' in campos:
        campos['onde'] = (campos['onde'] or '').strip()
    if _prazo_valido(campos.get('ocorrencia'), None):
        return JSONResponse({'erro': 'dia_invalido'}, status_code=400)
    if 'repete' in campos:
        atual = banco.compromisso(id_)
        dia = campos.get('dia') or campos.get('ocorrencia') or (atual and atual['dia'])
        # A tela manda a que já estava junto com o resto: igual, não é mudança (e a
        # data nova leva a repetição com ela: "toda terça" vira "toda quarta").
        if atual and (campos['repete'] or None) == atual['repete']:
            del campos['repete']
        else:
            try:
                campos['repete'] = _regra(campos['repete'], dia)
            except ValueError:
                return JSONResponse({'erro': 'repeticao_invalida'}, status_code=400)
    compromisso = banco.mudar_compromisso(id_, **campos)
    if compromisso is None:
        return JSONResponse({'erro': 'compromisso_inexistente'}, status_code=404)
    return {'compromisso': compromisso}


@app.delete('/agenda/{id_}')
async def apagar_compromisso(id_: int, ocorrencia: str | None = None, so_este: bool = False):
    if _prazo_valido(ocorrencia, None):
        return JSONResponse({'erro': 'dia_invalido'}, status_code=400)
    if not banco.apagar_compromisso(id_, ocorrencia, so_este):
        return JSONResponse({'erro': 'compromisso_inexistente'}, status_code=404)
    return {'ok': True}


# — Conhecimento ——————————————————————————————————————————————————————————————————

@app.get('/conhecimento')
async def listar_conhecimento(fundo: BackgroundTasks, q: str = ''):
    """Os arquivos, do mais novo pro mais antigo. `q` filtra pelo nome e pelo
    texto (o texto das fontes privadas não é buscado, só o nome).

    Se ainda falta trecho sem vetor, tenta indexar de novo: a tela pergunta a
    cada 1,5 s enquanto falta, e sem isto um Ollama que volta depois de fora
    deixava a indexação parada até o próximo upload ou mensagem."""
    documentos = banco.documentos()
    if any(d['indexados'] < d['trechos'] for d in documentos):
        fundo.add_task(busca.indexar_se_livre)
    # O mesmo pras páginas escaneadas: a fila volta a andar quando o Ollama volta.
    if any(d['lidas'] < d['escaneadas'] for d in documentos):
        fundo.add_task(ocr.ler_se_livre)
    lista = banco.buscar_documentos(q) if q.strip() else documentos
    for d in lista:
        # Por que a leitura não anda: 'ollama' (fora) ou 'ocr' (nada lê aqui).
        d['leitura_parada'] = ocr.parado if d['lidas'] < d['escaneadas'] else None
    return {'documentos': lista}


def no_fundo(tarefa) -> None:
    """Uma corrotina que roda sozinha (a lista segura a referência: sem ela o Python pode jogar a tarefa fora no meio)."""
    t = asyncio.ensure_future(tarefa)
    _soltas.add(t)
    t.add_done_callback(_soltas.discard)


_soltas: set = set()


@app.get('/conhecimento/donos')
async def donos_das_bases():
    """Quem pode ter a própria base (bases.py)."""
    return {'donos': bases.donos()}


def _dono(id_: str | None) -> bool:
    return id_ is None or any(d['id'] == id_ for d in bases.donos())


@app.post('/conhecimento')
async def adicionar_conhecimento(request: Request, nome: str, fundo: BackgroundTasks, privado: bool = False, dono: str | None = None):
    """O arquivo vem cru no corpo (não multipart): o front manda o File como
    está, e o nome vai na query. Lê, corta em trechos e guarda; os vetores
    saem em segundo plano — a tela acompanha pelo `indexados`. `dono`: entra na
    base dele (bases.py); se a fonte já existia, só passa a ser dele também."""
    if not _dono(dono):
        return JSONResponse({'erro': 'dono_desconhecido'}, status_code=400)
    dados = await request.body()
    try:
        # Ler um PDF grande leva segundos: fora do laço de eventos. Guardar,
        # não — o banco só é escrito desta thread (ver conhecimento.preparar).
        lido = await asyncio.to_thread(conhecimento.preparar, nome, dados)
        documento = conhecimento.guardar(nome, lido, privado)
    except conhecimento.NaoLeu as e:
        return JSONResponse({'erro': 'nao_leu', 'motivo': str(e)}, status_code=400)
    except banco.Duplicado as e:
        if not dono:
            return JSONResponse({'erro': 'ja_existe', 'documento': e.documento}, status_code=409)
        documento = e.documento
    if dono:
        banco.guardar_bases(documento, banco.bases().get(documento, set()) | {dono})
    fundo.add_task(busca.indexar_se_livre)
    if lido['escaneadas']:
        fundo.add_task(ocr.ler_se_livre)
    return {'documento': next(d for d in banco.documentos() if d['id'] == documento)}


class Pagina(BaseModel):
    url: str
    privado: bool = False


@app.post('/conhecimento/pagina')
async def adicionar_pagina(corpo: Pagina, fundo: BackgroundTasks):
    """Baixa a página (ou o PDF do endereço), tira o conteúdo principal e guarda
    como os arquivos. Os mesmos erros do POST /conhecimento."""
    try:
        url, tipo, dados = await conhecimento.baixar(corpo.url)
        nome, lido = await asyncio.to_thread(conhecimento.preparar_pagina, url, tipo, dados)
        documento = conhecimento.guardar(nome, lido, corpo.privado)
    except conhecimento.NaoLeu as e:
        return JSONResponse({'erro': 'nao_leu', 'motivo': str(e)}, status_code=400)
    except banco.Duplicado as e:
        return JSONResponse({'erro': 'ja_existe', 'documento': e.documento}, status_code=409)
    fundo.add_task(busca.indexar_se_livre)
    if lido.get('escaneadas'):
        fundo.add_task(ocr.ler_se_livre)
    return {'documento': next(d for d in banco.documentos() if d['id'] == documento)}


class Privacidade(BaseModel):
    privado: bool


@app.patch('/conhecimento/{id_}')
async def mudar_conhecimento(id_: int, corpo: Privacidade):
    if not banco.marcar_documento_privado(id_, corpo.privado):
        return JSONResponse({'erro': 'documento_inexistente'}, status_code=404)
    return {'documento': next(d for d in banco.documentos() if d['id'] == id_)}


class Donos(BaseModel):
    donos: list[str]


@app.put('/conhecimento/{id_}/donos')
async def mudar_donos(id_: int, corpo: Donos):
    """De quem é a fonte. Lista vazia: de todos."""
    if not all(_dono(d) for d in corpo.donos):
        return JSONResponse({'erro': 'dono_desconhecido'}, status_code=400)
    if not any(d['id'] == id_ for d in banco.documentos_curtos()):
        return JSONResponse({'erro': 'documento_inexistente'}, status_code=404)
    banco.guardar_bases(id_, set(corpo.donos))
    return {'documento': next(d for d in banco.documentos() if d['id'] == id_)}


@app.delete('/conhecimento/{id_}')
async def apagar_conhecimento(id_: int):
    if not banco.apagar_documento(id_):
        return JSONResponse({'erro': 'documento_inexistente'}, status_code=404)
    return {'ok': True}


# — Como servidor: a tela do Solis no mesmo endereço (o celular) — nuvem.py ——————
# POR ÚLTIMO de propósito: só pega o GET que nenhuma rota acima pegou. No PC (sem
# SOLIS_SERVIDOR) continua 404, como antes: quem mostra a tela é o app.

@app.get('/{caminho:path}', include_in_schema=False)
async def tela_do_solis(caminho: str):
    if fora := _so_servidor():
        return fora
    arquivo = nuvem.arquivo_do_front(caminho)
    if arquivo is None:
        if not (nuvem.pasta_do_front() / 'index.html').is_file():
            return JSONResponse({'erro': 'tela_nao_construida', 'pasta': str(nuvem.pasta_do_front())}, status_code=404)
        return JSONResponse({'detail': 'Not Found'}, status_code=404)
    # O index.html nunca fica guardado no aparelho (aponta pros arquivos da
    # versão nova); os de assets/ têm o nome com o hash: podem ficar.
    guardar = 'public, max-age=31536000, immutable' if '/assets/' in arquivo.as_posix() else 'no-cache'
    return FileResponse(arquivo, media_type=nuvem.tipo_do_arquivo(arquivo), headers={'Cache-Control': guardar})
