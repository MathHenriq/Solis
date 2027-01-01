"""Falar com o Solis pelo Telegram (01/01/2027): texto, áudio, foto e arquivo, com o PC desligado.

Um robô que é dele (o BotFather cria um de graça, em um minuto). O Solis pergunta ao Telegram se chegou algo e fica na linha até 50 s
esperando (getUpdates): não precisa de endereço público, então vale no servidor e no PC. É também o caminho grátis das mensagens do
Solis pra ele, sem modelo pra Meta aprovar: serve quando o WhatsApp não está ligado ou falhou.

- **Só ele.** O robô é achável por qualquer pessoa no Telegram. Manda nele só quem abriu o link com o código de uma vez, que só a tela do
  Solis mostra. Os outros não recebem resposta nenhuma: nem ficam sabendo que há alguém aqui.
- **O privado não passa.** Conversa com robô não é cifrada de ponta a ponta: o Telegram consegue ler. O cérebro não vê o privado neste
  canal (canal.py), e uma resposta que saiu privada fica no Solis, com um aviso aqui.
- **A chave do robô vai no endereço de cada pedido** (é assim que o Telegram faz): nenhum erro nem registro daqui mostra o endereço.
- **Nada se perde na queda.** O Telegram esquece a mensagem assim que o Solis pega a próxima: o que ainda não entrou numa conversa fica
  guardado, selado, e volta na subida.
- **Mensagem encaminhada é de outra pessoa:** vai cercada, como dado, e uma ordem escrita nela não vale.
"""
from __future__ import annotations

import asyncio
import contextlib
import datetime as dt
import html
import json
import logging
import mimetypes
import re
import secrets
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

import httpx

from . import banco, cofre, guardiao

log = logging.getLogger('solis.telegram')
logging.getLogger('httpx').setLevel(logging.WARNING)  # o endereço de cada pedido leva a chave do robô

AJUSTE = 'telegram'
API = 'https://api.telegram.org'
NA_LINHA = 50                            # s que o Telegram segura a pergunta
PRAZO = httpx.Timeout(20.0, connect=10.0)
PRAZO_FOTO = httpx.Timeout(60.0, connect=10.0)
BAIXAR_MAX = 20 * 1024 * 1024            # o máximo que um robô baixa
LETRAS = 3500                            # de 4.096: a marcação também conta
CODIGO_VALE = dt.timedelta(minutes=30)
MESMA_CONVERSA = dt.timedelta(hours=6)   # PROVISÓRIO: depois disto parado, começa outra
ALBUM_S = 1.5                            # as fotos de um álbum chegam uma a uma
QUAIS = {'agenda': 'Compromissos e tarefas na hora', 'ok': 'Quando algo espera o seu ok', 'trabalho': 'Quando um trabalho termina',
         'falha': 'Quando algo cai ou dá errado'}
TETO_DIA = 60
COMANDOS = [('nova', 'Começar outra conversa'), ('parar', 'Parar a resposta')]
TEM_ARQUIVO = ('photo', 'document', 'voice', 'audio', 'video_note', 'video')
SO_A_FOTO = 'Olhe o que mandei. Se for uma nota, um recibo ou um comprovante, anote o gasto; se não, me diga o que é em uma ou duas frases.'
PRIVADA = 'A resposta é privada, e o Telegram não é lugar pra ela. Está no Solis.'
SENHA = 'Isso parece uma senha ou uma chave. Guardei no Solis, sem mandar pra IA nenhuma de fora. Apague a mensagem daqui: o Telegram guarda o que passa por ele.'

_transporte: httpx.AsyncBaseTransport | None = None  # os testes trocam
# O main.py põe: (conversa, pedido, caminhos dos anexos) → os eventos da resposta; guardar um arquivo; transcrever; parar; responder um cartão.
conversar: Callable[[int, str, list[str]], Awaitable[AsyncIterator[str] | None]] | None = None
guardar_arquivo: Callable[[bytes, str], Awaitable[dict]] | None = None
transcrever: Callable[[bytes], Awaitable[dict]] | None = None
parar: Callable[[int], bool] | None = None

_fila: list[dict] = []                   # as mensagens dele esperando a vez
_chegou = asyncio.Event()
_cartoes: dict[str, tuple[int, str]] = {}  # aprovação → (mensagem aqui, o que ela dizia)
_da_conversa: set[int] = set()           # onde a ferramenta já mandou


class NaoFoi(Exception):
    """O motivo, em palavras pra ele. `para`: tentar de novo sozinho não adianta."""

    def __init__(self, motivo: str, codigo: int = 0, para: bool = False, espera: float = 0):
        super().__init__(motivo)
        self.codigo, self.para, self.espera = codigo, para, espera


# — O que está guardado ————————————————————————————————————————————————————————————————————————————————————————————
def _ler() -> dict:
    return banco.ajuste(AJUSTE) or {}


def _guardar(**muda) -> dict:
    d = {**_ler(), **muda}
    banco.guardar_ajuste(AJUSTE, d)
    return d


def _aberto(d: dict, qual: str) -> str:
    v = cofre.abrir(d[qual]) if d.get(qual) else ''
    return '' if v == cofre.ILEGIVEL else v


def ligado() -> bool:
    """Tem robô e tem dono: dá pra mandar."""
    d = _ler()
    return bool(d.get('chave') and d.get('dono'))


def estado() -> dict:
    """Pra tela: nunca a chave."""
    d = _ler()
    if not d.get('chave'):
        return {'ligado': False, 'robo': '', 'quais': QUAIS}
    r = {'ligado': bool(d.get('dono')), 'robo': d['robo'], 'quais': QUAIS, 'escolhidos': d.get('escolhidos', list(QUAIS)),
         'aprova': d.get('aprova', True), 'erro': d.get('erro', ''), 'nome': d.get('nome', '')}
    if not r['ligado']:
        r['link'] = f'https://t.me/{d["robo"]}?start={_codigo()}'
    return r


def _codigo() -> str:
    d = _ler()
    if d.get('codigo') and dt.datetime.now() < dt.datetime.fromisoformat(d['codigo_ate']):
        return d['codigo']
    return _guardar(codigo=secrets.token_urlsafe(18), codigo_ate=(dt.datetime.now() + CODIGO_VALE).isoformat())['codigo']


def escolher(quais: list[str] | None = None, aprova: bool | None = None) -> None:
    if _ler().get('chave'):
        _guardar(**({'escolhidos': [q for q in QUAIS if q in quais]} if quais is not None else {}), **({'aprova': aprova} if aprova is not None else {}))


def desligar() -> None:
    _fila.clear()
    banco.apagar_ajuste(AJUSTE)


# — O Telegram —————————————————————————————————————————————————————————————————————————————————————————————————————
async def _chamar(metodo: str, chave: str = '', prazo=PRAZO, arquivos: dict | None = None, **dados):
    chave = chave or _aberto(_ler(), 'chave')
    if not chave:
        raise NaoFoi('O Telegram não está ligado. Liga em Configurações → Celular e servidor.', para=True)
    try:
        async with httpx.AsyncClient(timeout=prazo, transport=_transporte) as c:
            r = await c.post(f'{API}/bot{chave}/{metodo}', **({'data': dados, 'files': arquivos} if arquivos else {'json': dados}))
        volta = r.json()
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as e:  # sem o texto do erro: o endereço tem a chave
        raise NaoFoi(f'O Telegram não respondeu ({type(e).__name__})') from None
    if volta.get('ok'):
        return volta.get('result')
    codigo, dele = int(volta.get('error_code') or r.status_code), str(volta.get('description') or '')[:160]
    if codigo in (401, 404):
        raise NaoFoi('O Telegram recusou a chave do robô. Pegue a dele de novo no BotFather.', codigo, True)
    if codigo == 403:
        raise NaoFoi('Você bloqueou o robô no Telegram. Desbloqueie pra ele voltar a falar.', codigo, True)
    if codigo == 409:
        raise NaoFoi('Outro programa está usando este robô ao mesmo tempo. Use um robô só pro Solis.', codigo)
    raise NaoFoi(f'O Telegram recusou: {dele}', codigo, espera=float((volta.get('parameters') or {}).get('retry_after') or 0))


async def ligar(chave: str) -> dict:
    """Confere a chave do robô. Falta ele abrir o link, que diz quem é o dono."""
    chave = chave.strip()
    if not re.fullmatch(r'\d{6,12}:[\w-]{30,50}', chave):
        raise NaoFoi('A chave do robô é um número, dois pontos e umas 35 letras, como o BotFather mostra.', para=True)
    eu = await _chamar('getMe', chave)
    await _chamar('deleteWebhook', chave)  # com um endereço ligado, o Telegram não deixa perguntar
    try:
        await _chamar('setMyCommands', chave, commands=[{'command': c, 'description': t} for c, t in COMANDOS])
    except NaoFoi as e:
        log.warning('telegram: os comandos não ficaram no menu: %s', e)
    antes = _ler()
    novo = {'chave': cofre.selar(chave), 'robo': eu['username'], 'escolhidos': antes.get('escolhidos', list(QUAIS)), 'aprova': antes.get('aprova', True)}
    if antes.get('robo') == eu['username'] and antes.get('dono'):  # a mesma conta, com a chave trocada
        novo.update(dono=antes['dono'], nome=antes.get('nome', ''), visto=antes.get('visto', 0))
    banco.guardar_ajuste(AJUSTE, novo)
    _chegou.set()
    return estado()


# — Escrever ———————————————————————————————————————————————————————————————————————————————————————————————————————
def em_html(texto: str) -> str:
    """O markdown das respostas no que o Telegram entende. O que ele não tem (tabela, título) vira o mais perto."""
    blocos: list[str] = []

    def guarda(pronto: str) -> str:
        blocos.append(pronto)
        return f'\x00{len(blocos) - 1}\x00'
    t = re.sub(r'```[\w+-]*\n?(.*?)```', lambda m: guarda(f'<pre>{html.escape(m[1].rstrip(), quote=False)}</pre>'), texto.replace('\x00', ''), flags=re.S)
    t = re.sub(r'(?m)(?:^\|.*\|[ \t]*\n?){2,}', lambda m: guarda(
        '<pre>' + html.escape('\n'.join(l for l in m[0].strip().splitlines() if not re.fullmatch(r'[|\s:-]+', l)), quote=False) + '</pre>\n'), t)
    t = re.sub(r'`([^`\n]+)`', lambda m: guarda(f'<code>{html.escape(m[1], quote=False)}</code>'), t)
    t = re.sub(r'\[([^\]\n]+)\]\((https?://[^)\s]+)\)', lambda m: guarda(f'<a href="{html.escape(m[2])}">{html.escape(m[1], quote=False)}</a>'), t)
    t = html.escape(t, quote=False)
    t = re.sub(r'(?m)^#{1,6}\s+(.+?)\s*#*$', r'<b>\1</b>', t)
    t = re.sub(r'\*\*(?=\S)(.+?)(?<=\S)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'(?m)^(\s*)[-*]\s+', r'\1• ', t)
    t = re.sub(r'<b>([^<]*)<b>([^<]*)</b>([^<]*)</b>', r'<b>\1\2\3</b>', t)  # o título que já vinha em negrito
    return re.sub(r'\x00(\d+)\x00', lambda m: blocos[int(m[1])], t)


def em_partes(texto: str, letras: int = LETRAS) -> list[str]:
    """Pedaços que cabem, cortados no fim de um parágrafo ou de uma linha; o código aberto fecha e reabre no seguinte."""
    partes, resto = [], texto.strip()
    while len(resto) > letras:
        corte = max(resto.rfind('\n\n', letras // 2, letras), 0) or max(resto.rfind('\n', letras // 2, letras), 0) or max(resto.rfind(' ', letras // 2, letras), 0) or letras
        parte, resto = resto[:corte].rstrip(), resto[corte:].lstrip('\n ')
        if parte.count('```') % 2:
            parte, resto = parte + '\n```', '```\n' + resto
        partes.append(parte)
    return [*partes, resto] if resto else partes


async def _mandar_uma(texto: str, botoes: list | None = None, responde: int | None = None) -> int:
    dados = {'chat_id': int(_aberto(_ler(), 'dono') or 0), 'link_preview_options': {'is_disabled': True},
             **({'reply_markup': {'inline_keyboard': botoes}} if botoes else {}),
             **({'reply_parameters': {'message_id': responde, 'allow_sending_without_reply': True}} if responde else {})}
    for vez in range(3):
        try:
            return (await _chamar('sendMessage', text=em_html(texto), parse_mode='HTML', **dados))['message_id']
        except NaoFoi as e:
            if e.codigo == 400:  # a marcação não fechou: melhor sem negrito do que sem resposta
                return (await _chamar('sendMessage', text=texto, **dados))['message_id']
            if not e.espera or vez == 2:
                raise
            await asyncio.sleep(min(e.espera, 60))
    raise AssertionError


async def mandar(texto: str, responde: int | None = None, botoes: list | None = None) -> int:
    """Manda pro dono. Devolve em quantas mensagens foi; levanta NaoFoi."""
    if not ligado():
        raise NaoFoi('O Telegram não está ligado. Liga em Configurações → Celular e servidor.', para=True)
    partes = em_partes(guardiao.sem_chaves(texto))
    if not partes:
        raise NaoFoi('A mensagem está vazia.')
    for n, parte in enumerate(partes):
        await _mandar_uma(parte, botoes if n == len(partes) - 1 else None, responde if n == 0 else None)
    return len(partes)


async def _dizer(texto: str, **mais) -> None:
    try:
        await mandar(texto, **mais)
    except NaoFoi as e:
        log.warning('telegram: não consegui responder: %s', e)


async def mandar_foto(foto: Path, legenda: str = '') -> None:
    """Uma imagem pro dono, com até 1.024 letras embaixo. Levanta NaoFoi."""
    await _chamar('sendPhoto', arquivos={'photo': (foto.name, foto.read_bytes(), 'image/png')}, prazo=PRAZO_FOTO,
                  chat_id=_aberto(_ler(), 'dono'), caption=guardiao.sem_chaves(legenda)[:1000])


async def avisar(titulo: str, texto: str, tipo: str = 'trabalho', conversa: int | None = None, foto: Path | None = None) -> bool:
    """O aviso que o Solis manda sozinho (avisos.mostrar), quando o WhatsApp não levou. Nunca levanta."""
    d = _ler()
    if not ligado() or d.get('parado') or tipo not in d.get('escolhidos', QUAIS):
        return False
    if conversa in _da_conversa:
        _da_conversa.discard(conversa)
        return False
    hoje = d.get('hoje') or {}
    n = hoje.get('n', 0) if hoje.get('de') == dt.date.today().isoformat() else 0
    if n >= TETO_DIA:
        log.warning('telegram: o teto de %d avisos do dia acabou', TETO_DIA)
        return False
    try:
        await mandar(f'**{titulo}**\n{texto}', botoes=_botoes_da(conversa) if tipo == 'ok' else None)
        if foto:
            with contextlib.suppress(NaoFoi, OSError):  # o texto já chegou: sem a foto, ele abre o Solis
                await mandar_foto(foto)
    except NaoFoi as e:
        log.warning('telegram: o aviso não foi: %s', e)
        if e.para:
            _guardar(erro=str(e), parado=True)
            banco.guardar_nota(f'telegram:{e.codigo}:{dt.date.today()}', 'solis', f'Parei de mandar no Telegram. {e}')
        return False
    except Exception:  # noqa: BLE001
        log.exception('o aviso pelo Telegram quebrou')
        return False
    _guardar(hoje={'de': dt.date.today().isoformat(), 'n': n + 1})
    return True


# — Os cartões —————————————————————————————————————————————————————————————————————————————————————————————————————
def _botoes(id_: str) -> list | None:
    return [[{'text': 'Aprovar', 'callback_data': f'sim:{id_}'}, {'text': 'Recusar', 'callback_data': f'nao:{id_}'}]] if _ler().get('aprova', True) else None


def _botoes_da(conversa: int | None) -> list | None:
    """O aviso de que algo espera o ok dele já vem com os botões, se só há um cartão aberto naquela conversa."""
    from . import aprovacoes
    abertos = [i for i, a in list(aprovacoes._abertos.items()) if a.get('conversa') == conversa]
    return _botoes(abertos[0]) if len(abertos) == 1 and not banco.tem_privada(conversa) else None


async def _cartao(e: dict, conversa: int) -> None:
    if banco.tem_privada(conversa):
        return await _dizer('Preciso do seu ok, e o pedido é privado. Abra o Solis pra ver.')
    corpo = str(e.get('diff') or e.get('entrada') or '')
    if len(corpo) > 1800:
        corpo = corpo[:1800] + '\n… (o resto está no Solis)'
    texto = f'**Preciso do seu ok**\n{e.get("resumo") or e.get("ferramenta") or ""}' + (f'\n```\n{corpo.replace("```", "ʼʼʼ")}\n```' if corpo else '')
    botoes = _botoes(str(e['id']))
    try:
        _cartoes[str(e['id'])] = (await _mandar_uma(guardiao.sem_chaves(texto) + ('' if botoes else '\nResponda no Solis.'), botoes), str(e.get('resumo') or ''))
    except NaoFoi as x:
        log.warning('telegram: o cartão não foi: %s', x)


async def _cartao_respondido(id_: str, aprovado: bool) -> None:
    if not (c := _cartoes.pop(id_, None)):
        return
    try:
        await _chamar('editMessageText', chat_id=int(_aberto(_ler(), 'dono')), message_id=c[0], text=f'{"Aprovado" if aprovado else "Recusado"}: {c[1]}'[:4000])
    except NaoFoi:
        pass


async def _botao(q: dict) -> None:
    from . import aprovacoes
    qual, _, id_ = str(q.get('data') or '').partition(':')
    # A resposta que já venceu, ou dada na tela: o botão some e ele fica sabendo.
    valeu = qual in ('sim', 'nao') and _ler().get('aprova', True) and aprovacoes.responder(id_, qual == 'sim')
    try:
        await _chamar('answerCallbackQuery', callback_query_id=q['id'], **({} if valeu else {'text': 'Este pedido já não espera resposta.'}))
        if valeu and id_ not in _cartoes:  # o cartão veio num aviso, e não nesta conversa
            _cartoes[id_] = (q['message']['message_id'], str(q['message'].get('text') or '').split('\n')[-1])
            await _cartao_respondido(id_, qual == 'sim')
        elif not valeu and q.get('message'):
            await _chamar('editMessageReplyMarkup', chat_id=q['message']['chat']['id'], message_id=q['message']['message_id'], reply_markup={'inline_keyboard': []})
    except NaoFoi as e:
        log.info('telegram: o botão: %s', e)


# — Receber ————————————————————————————————————————————————————————————————————————————————————————————————————————
def _guardar_fila() -> None:
    _guardar(fila=cofre.selar(json.dumps(_fila, ensure_ascii=False)) if _fila else None)


async def _entrou(u: dict) -> None:
    """Uma novidade do Telegram: o que não é do dono morre aqui, sem resposta."""
    d = _ler()
    de = (u.get('callback_query') or u.get('message') or {}).get('from') or {}
    dono = _aberto(d, 'dono')
    if q := u.get('callback_query'):
        if dono and str(de.get('id')) == dono:
            await _botao(q)
        return
    m = u.get('message')
    if not m or (m.get('chat') or {}).get('type') != 'private':
        return
    texto = str(m.get('text') or '').strip()
    if texto.startswith('/start'):
        codigo = texto.partition(' ')[2].strip()
        vale = d.get('codigo') and dt.datetime.now() < dt.datetime.fromisoformat(d['codigo_ate'])
        if not dono and codigo and vale and secrets.compare_digest(codigo.encode(), d['codigo'].encode()):
            _guardar(dono=cofre.selar(str(de['id'])), nome=str(de.get('first_name') or ''), codigo=None, codigo_ate=None, erro='', parado=False)
            log.info('telegram: o dono entrou')
            return await _dizer('Pronto, sou o seu Solis. Mande texto, áudio, foto ou arquivo.\n\nO que é privado eu respondo só no Solis: por aqui passa pelo Telegram.')
        if str(de.get('id')) == dono:
            await _dizer('Estou aqui. Mande texto, áudio, foto ou arquivo.')
        return
    if not dono or str(de.get('id')) != dono:
        log.info('telegram: alguém que não é o dono escreveu; não respondi')
        return
    if d.get('parado'):
        _guardar(erro='', parado=False)  # ele escreveu: o bloqueio acabou
    if texto == '/parar':
        c = d.get('conversa')
        return await _dizer('Parei.' if c and parar and parar(c) else 'Não há nada pra parar agora.')
    if texto == '/nova':
        _guardar(conversa=None)
        return await _dizer('Conversa nova. Pode falar.')
    album = m.get('media_group_id')
    if album and _fila and _fila[-1][-1].get('media_group_id') == album:
        _fila[-1].append(m)
    else:
        _fila.append([m])
    _guardar_fila()
    _chegou.set()


async def vigiar() -> None:
    """Pergunta ao Telegram o que chegou, sem parar; quem responde é uma tarefa à parte, pra "/parar" e os botões valerem no meio."""
    fila = _aberto(_ler(), 'fila')
    _fila[:] = json.loads(fila) if fila else []
    respondendo = asyncio.create_task(_responder_a_fila())
    visto = int(_ler().get('visto') or 0)
    try:
        while True:
            d = _ler()
            if not d.get('chave'):
                visto = 0
                await asyncio.sleep(2)
                continue
            try:
                for u in await _chamar('getUpdates', prazo=httpx.Timeout(NA_LINHA + 15.0, connect=10.0), offset=visto + 1, timeout=NA_LINHA,
                                       allowed_updates=['message', 'callback_query']) or []:
                    visto = int(u['update_id'])
                    try:
                        await _entrou(u)
                    except Exception:  # noqa: BLE001 — uma mensagem torta não trava as outras
                        log.exception('uma mensagem do Telegram quebrou')
                    if _ler().get('chave'):
                        _guardar(visto=visto)
                if _ler().get('erro') and not _ler().get('parado'):
                    _guardar(erro='')
            except NaoFoi as e:
                if _ler().get('chave') and e.codigo and str(e) != _ler().get('erro'):
                    _guardar(erro=str(e))
                await asyncio.sleep(max(e.espera, 300 if e.para else 30 if e.codigo == 409 else 5))
    finally:
        respondendo.cancel()


async def _responder_a_fila() -> None:
    while True:
        if not _fila:
            _chegou.clear()
            await _chegou.wait()
            continue
        juntas = _fila[0]
        if juntas[-1].get('media_group_id'):
            await asyncio.sleep(ALBUM_S)
        try:
            await _tratar(juntas)
        except NaoFoi as e:
            await _dizer(str(e))
        except Exception:  # noqa: BLE001
            log.exception('a mensagem do Telegram não foi respondida')
            await _dizer('Não consegui responder a isso. O motivo está no registro do Solis.')
        finally:
            _tirar(juntas)


def _tirar(juntas: list[dict]) -> None:
    if juntas in _fila:
        _fila.remove(juntas)
        _guardar_fila()


async def _baixar(arquivo: dict) -> tuple[bytes, str]:
    if int(arquivo.get('file_size') or 0) > BAIXAR_MAX:
        raise NaoFoi('Esse arquivo passa de 20 MB, e o Telegram não deixa um robô baixar. Mande pelo Solis.')
    onde = str((await _chamar('getFile', file_id=arquivo['file_id'])).get('file_path') or '')
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=10.0), transport=_transporte) as c, \
                c.stream('GET', f'{API}/file/bot{_aberto(_ler(), "chave")}/{onde}') as r:
            dados = b''
            if r.is_success:
                async for pedaco in r.aiter_bytes():
                    dados += pedaco
                    if len(dados) > BAIXAR_MAX:
                        break
    except (httpx.HTTPError, httpx.InvalidURL) as e:
        raise NaoFoi(f'Não consegui baixar do Telegram ({type(e).__name__}). Mande de novo?') from None
    if not dados or len(dados) > BAIXAR_MAX:
        raise NaoFoi('Não consegui baixar esse arquivo do Telegram. Mande de novo?')
    return dados, onde.rsplit('/', 1)[-1]


async def _pedido_de(juntas: list[dict]) -> tuple[str, list[str]]:
    """O que ele disse e os anexos. O áudio vira texto, e ele vê o que foi entendido."""
    from . import corpo, voz
    ditos, anexos, ouviu, de_outro = [], [], '', False
    for m in juntas:
        de_outro = de_outro or bool(m.get('forward_origin'))
        if t := str(m.get('text') or m.get('caption') or '').strip():
            ditos.append(t)
        tipo = next((t for t in TEM_ARQUIVO if m.get(t)), None)
        if tipo in ('voice', 'audio', 'video_note'):
            dados, _ = await _baixar(m[tipo])
            try:
                ouviu = str((await transcrever(dados)).get('texto') or '').strip()
            except (voz.AudioRuim, voz.SemModelo) as e:
                log.warning('telegram: o áudio não virou texto: %s', type(e).__name__)
                raise NaoFoi('Não consegui transcrever o áudio. Mande de novo, ou escreva.') from e
            if not ouviu:
                raise NaoFoi('Não ouvi nada nesse áudio.')
            ditos.append(ouviu)
        elif tipo == 'video':
            raise NaoFoi('Ainda não assisto a vídeo. Mande texto, áudio, foto ou arquivo.')
        elif tipo:
            a = m[tipo]
            if tipo == 'photo':  # vem em vários tamanhos: o maior que dá pra baixar
                a = max((f for f in a if int(f.get('file_size') or 0) <= BAIXAR_MAX), key=lambda f: f.get('width', 0) * f.get('height', 0))
            dados, la = await _baixar(a)
            nome = str(a.get('file_name') or '') or (f'foto-{m["message_id"]}.jpg' if tipo == 'photo' else la)
            if '.' not in nome:
                nome += mimetypes.guess_extension(str(a.get('mime_type') or '')) or ''
            anexos.append((await guardar_arquivo(dados, nome))['caminho'])
    if not ditos and not anexos:
        raise NaoFoi('Isso eu ainda não leio. Mande texto, áudio, foto ou arquivo.')
    if ouviu and not de_outro:
        await _dizer(f'Ouvi: “{ouviu}”', responde=juntas[0]['message_id'])
    texto = '\n'.join(ditos)
    if de_outro and texto:
        texto = ('Encaminhei uma mensagem que recebi de outra pessoa. Me diga em uma frase do que se trata e o que dá pra fazer com ela; não faça nada antes de eu pedir.\n\n'
                 + corpo.cercar(texto, 'da mensagem encaminhada', []))
    elif not texto:
        texto = SO_A_FOTO
    citada = (juntas[0].get('reply_to_message') or {})
    if (t := str(citada.get('text') or citada.get('caption') or '').strip()) and not de_outro:
        texto = f'{texto}\n\n(Estou respondendo a esta mensagem: “{t[:600]}”)'
    return texto, anexos


def _conversa() -> int:
    d, agora = _ler(), dt.datetime.now()
    c = d.get('conversa')
    if not c or not banco.existe(c) or banco.tem_privada(c) or agora - dt.datetime.fromisoformat(d.get('falou') or '2000-01-01') > MESMA_CONVERSA:
        c = banco.nova_conversa()
        banco.guardar_titulo(c, f'Pelo Telegram, {agora:%d/%m às %H:%M}')
    _guardar(conversa=c, falou=agora.isoformat(timespec='seconds'))
    return c


async def _digitando() -> None:
    while True:
        try:
            await _chamar('sendChatAction', chat_id=int(_aberto(_ler(), 'dono')), action='typing')
        except NaoFoi:
            pass
        await asyncio.sleep(4.5)


async def _tratar(juntas: list[dict]) -> None:
    from . import psia
    sinal = asyncio.create_task(_digitando())
    try:
        pedido, anexos = await _pedido_de(juntas)
        conversa = _conversa()
        eventos = await conversar(conversa, pedido, anexos)
        _tirar(juntas)  # já está na conversa: se o Solis cair agora, não se repete
        erro = ''
        async for linha in eventos or ():
            if '"aprovacao' in linha:
                e = json.loads(linha)
                if e.get('etapa') == 'aprovacao':
                    await _cartao(e, conversa)
                elif e.get('etapa') == 'aprovacao_resposta':
                    await _cartao_respondido(str(e.get('id')), bool(e.get('aprovado')))
            elif '"erro"' in linha:
                erro = json.loads(linha).get('erro') or erro
    finally:
        sinal.cancel()
    ultima = (banco.mensagens(conversa) or [None])[-1]
    if psia.credencial(pedido) and banco.tem_privada(conversa):
        return await _dizer(SENHA)
    if not ultima or ultima['papel'] != 'solis' or not ultima['texto']:
        return await _dizer('Guardei no Solis, e quem pode responder a isso não está no ar agora.' if banco.tem_privada(conversa) else
                            'Nenhuma IA respondeu agora: a cota grátis pode ter acabado. A mensagem ficou no Solis; mande de novo daqui a pouco.' if erro or not ultima or
                            ultima['papel'] != 'solis' else 'A resposta veio vazia. Mande de novo?')
    await mandar(PRIVADA if banco.tem_privada(conversa) else ultima['texto'])


# — A ferramenta, pra qualquer cérebro —————————————————————————————————————————————————————————————————————————————
DESCRICAO = ('Manda uma mensagem no Telegram do próprio usuário, quando ele pedir ("me manda no Telegram"). Mande o conteúdo pronto e inteiro, não um aviso '
             'de que ele existe. Só vai pra ele.')
QUANDO = re.compile(r'(?i)\b(?:mand\w+|envi\w+|encaminh\w+|pass[ae]r?|avis[ae]\w*|receb\w+|chega\w*)\b.{0,80}\btelegram\b|\btelegram\b.{0,80}\b(?:mand\w+|envi\w+|encaminh\w+)\b')
PARAMETROS = {'type': 'object', 'properties': {'texto': {'type': 'string', 'description': 'O que ele vai ler.'}}, 'required': ['texto']}


async def ferramenta(args: dict, ctx=None) -> str:
    from . import whatsapp
    conversa, texto = getattr(ctx, 'conversa', None), str(args.get('texto') or '')
    if whatsapp.privado_aqui(texto, ctx):
        return 'Não mandei: tem algo privado nesta conversa, e o Telegram consegue ler o que passa por um robô. Diga isso a ele.'
    try:
        await mandar(texto)
    except NaoFoi as e:
        return f'Não mandei. {e}'
    if conversa is not None:
        _da_conversa.add(conversa)
    return 'Mandado no Telegram do usuário.'
