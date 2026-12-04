"""As agendas de fora (Google, Outlook...) pelo link secreto iCal, pra qualquer cérebro.

O Google Agenda e o Outlook dão um endereço secreto da agenda em formato iCal
(.ics), só de leitura: no Google, Configurações da agenda → "Endereço secreto
no formato iCal"; no Outlook, Configurações → Agenda → Agendas compartilhadas →
Publicar uma agenda → o link ICS. Colado aqui (Configurações → Ferramentas →
Agendas de fora), o Solis lê a agenda direto do Google ou da Microsoft, sem
login, sem conta nova e sem depender do Claude (os conectores do claude.ai só o
Claude usa). Os compromissos de lá aparecem na Agenda do Solis, nos pedidos (a
agenda dos próximos dias), no ver_agenda e na reunião (reuniao.py).

- O link é uma senha (quem tem, lê a agenda): fica selado no cofre (DPAPI), e
  a tela e os cérebros só veem o nome e o site.
- Lida de novo a cada LER_S; se cair, vale a última boa por até GUARDA_S.
- Só leitura: mudar um compromisso de lá é no Google ou no Outlook.
- O iCal inteiro aqui, sem biblioteca nova: as linhas dobradas, o fuso (o nome
  do Google, o do Windows que o Outlook usa, ou o VTIMEZONE do próprio
  arquivo), a repetição (RRULE, pelo dateutil), as exceções (EXDATE), a
  ocorrência mudada (RECURRENCE-ID) e o cancelado.
"""
from __future__ import annotations

import io
import logging
import re
import secrets
import threading
import time
from datetime import date, datetime, timedelta
from datetime import timezone as dt_timezone
from urllib.parse import urlparse
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import banco, cofre

log = logging.getLogger('solis.agendas_de_fora')

CHAVE = 'agendas_de_fora'
LER_S = 5 * 60
GUARDA_S = 24 * 3600
TEMPO_S = 8.0
TAMANHO_MAX = 8 * 1024 * 1024
OCORRENCIAS_MAX = 2000

# O Outlook escreve o fuso pelo nome do Windows. Os mais comuns; o resto sai do
# VTIMEZONE que vem no próprio arquivo.
WINDOWS = {
    'E. South America Standard Time': 'America/Sao_Paulo', 'SA Eastern Standard Time': 'America/Fortaleza',
    'Central Brazilian Standard Time': 'America/Cuiaba', 'SA Western Standard Time': 'America/Manaus',
    'Tocantins Standard Time': 'America/Araguaina', 'Bahia Standard Time': 'America/Bahia',
    'Argentina Standard Time': 'America/Buenos_Aires', 'SA Pacific Standard Time': 'America/Bogota',
    'Pacific SA Standard Time': 'America/Santiago', 'Eastern Standard Time': 'America/New_York',
    'Central Standard Time': 'America/Chicago', 'Mountain Standard Time': 'America/Denver',
    'Pacific Standard Time': 'America/Los_Angeles', 'Central Standard Time (Mexico)': 'America/Mexico_City',
    'GMT Standard Time': 'Europe/London', 'W. Europe Standard Time': 'Europe/Zurich',
    'Romance Standard Time': 'Europe/Paris', 'Central Europe Standard Time': 'Europe/Budapest',
    'Central European Standard Time': 'Europe/Warsaw', 'GTB Standard Time': 'Europe/Bucharest',
    'India Standard Time': 'Asia/Kolkata', 'China Standard Time': 'Asia/Shanghai',
    'Singapore Standard Time': 'Asia/Singapore', 'Tokyo Standard Time': 'Asia/Tokyo',
    'AUS Eastern Standard Time': 'Australia/Sydney', 'UTC': 'UTC', 'Coordinated Universal Time': 'UTC',
}

_guarda: dict[str, dict] = {}  # id → {'quando', 'eventos' (os VEVENT lidos), 'fusos', 'erro', 'tentou'}
_trava = threading.Lock()


class LinkInvalido(ValueError):
    pass


# — A lista ————————————————————————————————————————————————————————————————————————

def _guardadas() -> list[dict]:
    return list(banco.ajuste(CHAVE) or [])


def _url(item: dict) -> str:
    return cofre.abrir(item['url']) or ''


def _site(url: str) -> str:
    return (urlparse(url).hostname or '').removeprefix('www.')


def lista(ler: bool = False) -> list[dict]:
    """O que a tela mostra: o nome, o site, quantos compromissos e se leu. Com
    `ler` (a tela abrindo), lê as que estão velhas, pra contagem não sumir
    depois que o servidor reinicia."""
    saida = []
    for item in _guardadas():
        if ler:
            with _trava:
                _atual(item)
        g = _guarda.get(item['id']) or {}
        saida.append({'id': item['id'], 'nome': item['nome'], 'site': _site(_url(item)),
                      'eventos': len(g.get('eventos') or []), 'lida': g.get('quando_iso'), 'erro': g.get('erro')})
    return saida


def _normalizar(url: str) -> str:
    url = (url or '').strip().strip('"').strip()
    if url.lower().startswith('webcal://'):
        url = 'https://' + url[len('webcal://'):]
    p = urlparse(url)
    if p.scheme != 'https' or not p.hostname:
        raise LinkInvalido('o link tem que começar com https:// ou webcal://')
    return url


def adicionar(nome: str, url: str) -> dict:
    """Confere o link (lê a agenda uma vez) e guarda. LinkInvalido com o motivo."""
    url = _normalizar(url)
    texto = _baixar(url)
    eventos, fusos = _ler(texto)
    nome = (nome or '').strip()[:60] or _nome_de(texto) or _site(url)
    item = {'id': secrets.token_hex(6), 'nome': nome, 'url': cofre.selar(url)}
    banco.guardar_ajuste(CHAVE, _guardadas() + [item])
    _guarda[item['id']] = _lida(eventos, fusos)
    return {'id': item['id'], 'nome': nome, 'site': _site(url), 'eventos': len(eventos)}


def remover(id_: str) -> bool:
    antes = _guardadas()
    depois = [i for i in antes if i['id'] != id_]
    banco.guardar_ajuste(CHAVE, depois)
    _guarda.pop(id_, None)
    return len(depois) < len(antes)


def _nome_de(texto: str) -> str:
    m = re.search(r'^X-WR-CALNAME:(.+)$', texto, re.M)
    return _valor(m.group(1).strip())[:60] if m else ''


def _lida(eventos, fusos) -> dict:
    return {'quando': time.monotonic(), 'quando_iso': datetime.now(dt_timezone.utc).isoformat(timespec='seconds'),
            'eventos': eventos, 'fusos': fusos, 'erro': None, 'tentou': time.monotonic()}


# — Baixar ————————————————————————————————————————————————————————————————————————

def _baixar(url: str) -> str:
    import httpx
    try:
        with httpx.Client(timeout=TEMPO_S, follow_redirects=True, headers={'User-Agent': 'Solis'}) as c:
            r = c.get(url)
    except httpx.HTTPError as e:
        raise LinkInvalido(f'não consegui abrir o link ({type(e).__name__})') from e
    if r.status_code in (401, 403, 404):
        raise LinkInvalido(f'o site recusou o link ({r.status_code}): confira se é o endereço secreto, inteiro')
    if r.status_code >= 400:
        raise LinkInvalido(f'o site respondeu {r.status_code}')
    if len(r.content) > TAMANHO_MAX:
        raise LinkInvalido('a agenda é grande demais')
    texto = r.content.decode('utf-8', errors='replace')
    if 'BEGIN:VCALENDAR' not in texto[:2000]:
        raise LinkInvalido('o link não é de uma agenda iCal (.ics)')
    return texto


_lendo: set[str] = set()


def _ler_no_fundo(item: dict) -> None:
    if item['id'] in _lendo:
        return
    _lendo.add(item['id'])

    def ler():
        try:
            with _trava:
                _atual(item)
        finally:
            _lendo.discard(item['id'])
    threading.Thread(target=ler, name='solis-agenda-de-fora', daemon=True).start()


def _atual(item: dict, esperar: bool = True) -> dict | None:
    """A agenda lida há menos de LER_S, ou lida de novo agora. Se não deu pra
    ler, a última boa (até GUARDA_S). Sem `esperar` (a agenda que vai em cada
    pedido, a voz não pode esperar a rede): a guardada, e lê de novo no fundo."""
    g = _guarda.get(item['id'])
    agora = time.monotonic()
    if g and g.get('eventos') is not None and agora - g['quando'] < LER_S:
        return g
    if not esperar:
        _ler_no_fundo(item)
        return g if g and g.get('eventos') is not None and agora - g['quando'] < GUARDA_S else None
    if g and agora - g.get('tentou', 0) < 60:  # falhou há pouco: não insiste a cada pedido
        return g if g.get('eventos') is not None and agora - g['quando'] < GUARDA_S else None
    try:
        eventos, fusos = _ler(_baixar(_url(item)))
        g = _guarda[item['id']] = _lida(eventos, fusos)
        return g
    except (LinkInvalido, ValueError) as e:
        log.warning('agenda de fora %s: %s', item['nome'], e)
        g = _guarda.setdefault(item['id'], {'quando': 0.0, 'eventos': None})
        g.update(erro=str(e), tentou=agora)
        return g if g.get('eventos') is not None and agora - g['quando'] < GUARDA_S else None


# — Ler o iCal —————————————————————————————————————————————————————————————————————

def _valor(v: str) -> str:
    return re.sub(r'\\([\\;,nN])', lambda m: '\n' if m.group(1) in 'nN' else m.group(1), v)


def _linhas(texto: str):
    """(nome, parâmetros, valor) de cada linha, com as dobradas desfeitas."""
    texto = re.sub(r'\r?\n[ \t]', '', texto.replace('\r\n', '\n'))
    for linha in texto.split('\n'):
        if ':' not in linha:
            continue
        # O ":" do valor pode vir depois de um parâmetro entre aspas (TZID="...: ...").
        cabeca, valor, aspas = '', '', False
        for i, ch in enumerate(linha):
            if ch == '"':
                aspas = not aspas
            elif ch == ':' and not aspas:
                cabeca, valor = linha[:i], linha[i + 1:]
                break
        partes = cabeca.split(';')
        params = {}
        for p in partes[1:]:
            if '=' in p:
                k, v = p.split('=', 1)
                params[k.upper()] = v.strip('"')
        yield partes[0].upper(), params, valor


def _ler(texto: str) -> tuple[list[dict], dict]:
    """Os VEVENT (cada propriedade: lista de (parâmetros, valor)) e os fusos do
    VTIMEZONE do arquivo."""
    eventos, atual, fundo = [], None, []
    for nome, params, valor in _linhas(texto):
        if nome == 'BEGIN':
            fundo.append(valor.upper())
            if fundo == ['VCALENDAR', 'VEVENT']:
                atual = {}
            continue
        if nome == 'END':
            if fundo and fundo[-1] == 'VEVENT' and atual is not None and len(fundo) == 2:
                eventos.append(atual)
                atual = None
            if fundo:
                fundo.pop()
            continue
        if atual is not None and fundo == ['VCALENDAR', 'VEVENT']:
            atual.setdefault(nome, []).append((params, valor))
    fusos = {}
    if 'BEGIN:VTIMEZONE' in texto:
        try:
            from dateutil import tz
            blocos = re.findall(r'BEGIN:VTIMEZONE.*?END:VTIMEZONE', texto.replace('\r\n', '\n'), re.S)
            cal = tz.tzical(io.StringIO('\n'.join(blocos) + '\n'))
            fusos = {k: cal.get(k) for k in cal.keys()}
        except Exception:  # noqa: BLE001 — sem o VTIMEZONE, o nome resolve (ou a hora local)
            log.debug('VTIMEZONE ilegível', exc_info=True)
    return eventos, fusos


def _fuso(tzid: str | None, fusos: dict):
    if not tzid:
        return None
    tzid = tzid.strip('"')
    for nome in (tzid, WINDOWS.get(tzid)):
        if nome:
            try:
                return ZoneInfo(nome)
            except (ZoneInfoNotFoundError, ValueError):
                pass
    return fusos.get(tzid)


def _data(params: dict, valor: str, fusos: dict) -> date | datetime | None:
    """date (dia inteiro) ou datetime com fuso (a hora local quando o arquivo não diz)."""
    valor = valor.strip()
    try:
        if params.get('VALUE') == 'DATE' or re.fullmatch(r'\d{8}', valor):
            return datetime.strptime(valor[:8], '%Y%m%d').date()
        d = datetime.strptime(valor[:15], '%Y%m%dT%H%M%S')
    except ValueError:
        return None
    if valor.endswith('Z'):
        return d.replace(tzinfo=dt_timezone.utc)
    fuso = _fuso(params.get('TZID'), fusos)
    return d.replace(tzinfo=fuso) if fuso else d.astimezone()


def _um(ev: dict, nome: str) -> tuple[dict, str] | None:
    v = ev.get(nome)
    return v[0] if v else None


def _duracao(texto: str) -> timedelta | None:
    m = re.fullmatch(r'([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?', texto.strip())
    if not m:
        return None
    s, w, d, h, mi, se = m.groups()
    td = timedelta(weeks=int(w or 0), days=int(d or 0), hours=int(h or 0), minutes=int(mi or 0), seconds=int(se or 0))
    return -td if s == '-' else td


def _chave(d) -> str:
    """A mesma ocorrência, venha com o fuso que vier: em UTC (ou o dia)."""
    if isinstance(d, datetime):
        return d.astimezone(dt_timezone.utc).strftime('%Y%m%dT%H%M%S')
    return d.strftime('%Y%m%d')


def _ocorrencias(ev: dict, fusos: dict, de: datetime, ate: datetime) -> list:
    inicio = _data(*_um(ev, 'DTSTART'), fusos) if _um(ev, 'DTSTART') else None
    if inicio is None:
        return []
    regra = _um(ev, 'RRULE')
    if not regra:
        return [inicio]
    from dateutil import rrule
    texto = regra[1]
    base = inicio if isinstance(inicio, datetime) else datetime(inicio.year, inicio.month, inicio.day)
    if isinstance(inicio, datetime):
        # UNTIL sem o Z com início com fuso: o dateutil recusa; o UNTIL é em UTC.
        texto = re.sub(r'UNTIL=(\d{8}T\d{6})(?!Z)', r'UNTIL=\1Z', texto)
    else:
        texto = re.sub(r'UNTIL=(\d{8})T\d{6}Z?', r'UNTIL=\1', texto)
    try:
        r = rrule.rrulestr(texto, dtstart=base)
    except (ValueError, TypeError):
        return [inicio]
    if isinstance(inicio, datetime):
        datas = r.between(de, ate, inc=True)
    else:
        datas = [d.date() for d in r.between(de.replace(tzinfo=None), ate.replace(tzinfo=None), inc=True)]
    fora = set()
    for params, valor in ev.get('EXDATE', []):
        for v in valor.split(','):
            d = _data(params, v, fusos)
            if d is not None:
                fora.add(_chave(d))
    return [d for d in datas[:OCORRENCIAS_MAX] if _chave(d) not in fora]


def _texto(ev: dict, nome: str) -> str:
    v = _um(ev, nome)
    return _valor(v[1]).strip() if v else ''


def _compromissos(eventos: list[dict], fusos: dict, de: date, ate: date, fonte: str) -> list[dict]:
    de_dt = datetime(de.year, de.month, de.day).astimezone() - timedelta(days=1)
    ate_dt = datetime(ate.year, ate.month, ate.day).astimezone() + timedelta(days=2)
    mudadas: dict[tuple[str, str], dict] = {}
    for ev in eventos:
        rid = _um(ev, 'RECURRENCE-ID')
        if rid:
            d = _data(*rid, fusos)
            if d is not None:
                mudadas[(_texto(ev, 'UID'), _chave(d))] = ev
    saida = []

    def por(ev: dict, quando, inicio_original) -> None:
        if _texto(ev, 'STATUS').upper() == 'CANCELLED':
            return
        fim = _um(ev, 'DTEND')
        dur = None
        if fim and isinstance(inicio_original, (date, datetime)):
            f = _data(*fim, fusos)
            if f is not None and type(f) is type(inicio_original):
                dur = f - inicio_original
        elif _um(ev, 'DURATION'):
            dur = _duracao(_um(ev, 'DURATION')[1])
        if isinstance(quando, datetime):
            local = quando.astimezone().replace(tzinfo=None)
            dia, hora, inicio = local.date(), f'{local:%H:%M}', local
            minutos = int(dur.total_seconds() // 60) if dur else None
        else:
            dia, hora, inicio, minutos = quando, None, None, None
        if not (de <= dia <= ate):
            return
        saida.append({'titulo': _texto(ev, 'SUMMARY') or '(sem título)', 'dia': dia.isoformat(), 'hora': hora,
                      'inicio': inicio, 'duracao': minutos, 'onde': _texto(ev, 'LOCATION'),
                      'descricao': _texto(ev, 'DESCRIPTION')[:2000], 'fonte': fonte})

    for ev in eventos:
        if _um(ev, 'RECURRENCE-ID'):
            continue
        uid = _texto(ev, 'UID')
        inicio = _data(*_um(ev, 'DTSTART'), fusos) if _um(ev, 'DTSTART') else None
        for quando in _ocorrencias(ev, fusos, de_dt, ate_dt):
            mudada = mudadas.pop((uid, _chave(quando)), None)
            if mudada is not None:
                novo = _data(*_um(mudada, 'DTSTART'), fusos) if _um(mudada, 'DTSTART') else quando
                por(mudada, novo, novo)
            else:
                por(ev, quando, inicio)
    for (_, _), ev in mudadas.items():  # a ocorrência mudada pra dentro do período
        novo = _data(*_um(ev, 'DTSTART'), fusos) if _um(ev, 'DTSTART') else None
        if novo is not None:
            por(ev, novo, novo)
    return saida


def eventos(de: date, ate: date, esperar: bool = True) -> list[dict]:
    """Os compromissos de todas as agendas de fora de `de` a `ate` (inclusos):
    titulo, dia, hora (None no dia inteiro), inicio (datetime local ou None),
    duracao (min), onde, descricao, fonte ("agenda Trabalho")."""
    saida = []
    for item in _guardadas():
        if esperar:
            with _trava:
                g = _atual(item)
        else:
            g = _atual(item, esperar=False)
        if not g or g.get('eventos') is None:
            continue
        saida += _compromissos(g['eventos'], g.get('fusos') or {}, de, ate, f'agenda {item["nome"]}')
    return sorted(saida, key=lambda e: (e['dia'], e['hora'] is not None, e['hora'] or ''))
