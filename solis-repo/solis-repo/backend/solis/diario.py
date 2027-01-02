"""O resumo do dia (31/12/2026): o que o Solis e cada agente fizeram, o que está em andamento, o que deu errado e o que
espera por ele, uma vez por dia no WhatsApp (ou, sem ele, no Telegram). O pedido dele: cada agente manda a sua mensagem, do mesmo número.

Tudo sai do que está guardado, em código: nenhum cérebro lê nem escreve, então não custa, não inventa e não falha com a cota.
Vai desde o resumo anterior, e não desde a meia-noite: o que rodou depois da hora de ontem não se perde. O dia parado também
manda: sem mensagem, ele não saberia se nada aconteceu ou se o Solis caiu.

O privado só se conta ("1 trabalho privado"), sem título: a mensagem passa pela Meta.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import re

from . import agentes, banco, linha, ordens, quedas, telegram, trabalhando, whatsapp

log = logging.getLogger('solis.diario')

AJUSTE = 'diario'
HORA = '20:00'                      # PROVISÓRIO: ele escolhe em Configurações
DIAS_MAX = 3                        # depois de dias fechado, só os últimos
CADA = 30                           # s entre uma conferida e outra
DE_NOVO = dt.timedelta(minutes=30)  # não foi: tenta de novo depois disto
NOMES_MAX = 4                       # quantos títulos por linha; o resto vira "e mais 3"
_espera_ate: dt.datetime | None = None


# — O que está guardado ————————————————————————————————————————————————————————————————————————————————————————————
def ajuste() -> dict:
    return {'ligado': False, 'hora': HORA, 'ultimo': '', **(banco.ajuste(AJUSTE) or {})}


def mudar(ligado: bool | None = None, hora: str | None = None, agora: dt.datetime | None = None) -> dict:
    global _espera_ate
    a = ajuste()
    if hora is not None:
        a['hora'] = dt.time.fromisoformat(hora).strftime('%H:%M')
    if ligado is not None:
        a['ligado'] = ligado
    # O primeiro chega na próxima vez que a hora bater, e não na hora em que ele liga ou muda.
    a['ultimo'] = (agora or dt.datetime.now()).isoformat(timespec='seconds')
    _espera_ate = None
    banco.guardar_ajuste(AJUSTE, a)
    return a


# — Juntar —————————————————————————————————————————————————————————————————————————————————————————————————————————
def _utc(d: dt.datetime) -> str:
    return d.astimezone(dt.timezone.utc).isoformat(timespec='seconds')


def _local(quando: str) -> dt.datetime:
    d = dt.datetime.fromisoformat(quando)
    return d.astimezone().replace(tzinfo=None) if d.tzinfo else d


def _curto(texto: str, letras: int = 70) -> str:
    texto = ' '.join(re.sub(r'[*_`#]', '', texto).split())
    return texto if len(texto) <= letras else texto[:letras].rsplit(' ', 1)[0].rstrip(' ,;:.') + '…'


def _quantos(n: int, um: str, varios: str) -> str:
    return f'{n} {um if n == 1 else varios}'


def _lista(nomes: list[str]) -> str:
    """"a", "b" e mais 3; sem repetir o mesmo título."""
    unicos = list(dict.fromkeys(f'"{_curto(n)}"' for n in nomes if n.strip()))
    fora = len(unicos) - NOMES_MAX
    return ', '.join(unicos[:NOMES_MAX]) + (f' e mais {fora}' if fora > 0 else '')


def _com_privados(titulos: list[str], privados: int) -> str:
    partes = [_lista(titulos)] if any(t.strip() for t in titulos) else []
    return ' e '.join([*partes, *([_quantos(privados, 'trabalho privado', 'trabalhos privados')] if privados else [])])


def _ha(segundos: float) -> str:
    m = round(segundos / 60)
    return 'agora há pouco' if m < 1 else f'há {m} min' if m < 90 else f'há {round(m / 60)} h'


def _vazio() -> dict:
    return {'feito': [], 'agora': [], 'falhou': [], 'espera': []}


def _dos_agentes(desde: dt.datetime, ate: dt.datetime, mudou: dict) -> list[dict]:
    saida = []
    vezes = banco.vezes_entre(_utc(desde), _utc(ate))
    novidades = banco.ajuste('pesquisador_ultima') or {}
    for a in banco.agentes():
        d = _vazio()
        por: dict[str, list] = {'feito': [], 'agora': [], 'falhou': []}
        for v in vezes:
            if v['agente'] != a['id']:
                continue
            e = agentes.estado(v)
            if e in ('trabalhando', 'esperando', 'volta', 'feito'):
                por['feito' if e == 'feito' else 'agora'].append(v)
            elif e != 'parou':  # o que ele mandou parar não é notícia
                por['falhou'].append(v)
        for onde, dele in por.items():
            if dele:
                como = {'feito': lambda n: 'Fiz ' + _quantos(n, 'trabalho', 'trabalhos'), 'agora': lambda n: 'Estou em',
                        'falhou': lambda n: 'Não consegui terminar'}[onde]
                d[onde].append(f'{como(len(dele))}: {_com_privados([v["pedido"] for v in dele if not v["privada"]], sum(v["privada"] for v in dele))}')
        if a['nome'] == 'Atlas' and novidades.get('quando') and desde < _local(novidades['quando']) <= ate:
            n = novidades.get('itens', 0)
            d['feito'].append(f'Li {novidades.get("candidatas", 0)} novidades de IA e ' + (f'separei {n} pra você' if n else 'nenhuma valia o seu tempo'))
        if n := mudou.get(a['nome']):
            d['feito'].append(f'Mexi em {_quantos(n, "arquivo", "arquivos")}')
        if any(d.values()):
            saida.append({'id': a['id'], 'nome': a['nome'], 'rotulo': agentes.rotulo(a), **d})
    return saida


def _do_solis(desde: dt.datetime, ate: dt.datetime, mudou: dict, menos: int | None) -> dict:
    d = _vazio()
    conversas = banco.conversas_entre(_utc(desde), _utc(ate))
    if conversas:
        abertas = [c['titulo'] for c in conversas if not c['privada']]
        privadas = len(conversas) - len(abertas)
        d['feito'].append(f'Respondi {_quantos(sum(c["respostas"] for c in conversas), "vez", "vezes")} em '
                          f'{_quantos(len(conversas), "conversa", "conversas")}'
                          + (f': {_lista(abertas)}' if abertas else '') + (f' ({_quantos(privadas, "privada", "privadas")})' if privadas else ''))
    rodaram, falharam = [], []
    for a in banco.agendadas():
        if a['ultima'] and desde < _local(a['ultima']) <= ate and not banco.agente_da_agendada(a['id']) and not banco.ordem(a['id']):
            fim = banco.mensagens(a['ultima_conversa'])[-1:] if a['ultima_conversa'] else []
            (rodaram if fim and fim[0]['papel'] == 'solis' else falharam).append(a['nome'])
    if rodaram:
        d['feito'].append(f'Rodei {"a tarefa agendada" if len(rodaram) == 1 else "as tarefas agendadas"} {_lista(rodaram)}')
    if falharam:
        d['falhou'].append(f'{"A tarefa agendada" if len(falharam) == 1 else "As tarefas agendadas"} {_lista(falharam)} sem resposta de nenhum cérebro')
    sozinhas, nada = ordens.no_resumo(_utc(desde), _utc(ate))
    if sozinhas:
        d['feito'].append(f'{"Entrou" if len(sozinhas) == 1 else "Entraram"} no projeto sem precisar de você: {_lista(sozinhas)}')
    if nada:
        d['feito'].append(f'Olhei e não havia nada pra mudar: {_lista(nada)}')
    for v in banco.automacoes_entre(_utc(desde), _utc(ate)):
        if v['certas']:
            d['feito'].append(f'A automação "{_curto(v["nome"], 40)}" rodou {_quantos(v["certas"], "vez", "vezes")}')
        if v['erradas']:
            d['falhou'].append(f'A automação "{_curto(v["nome"], 40)}" parou {_quantos(v["erradas"], "vez", "vezes")}: {_curto(v["motivo"], 60)}')
    for m in banco.mesas_entre(_utc(desde), _utc(ate)):
        nome = 'O Conselho' if m['tipo'] == 'conselho' else 'A Arena'
        if m['estado'] == 'feito':
            d['feito'].append(f'{nome} respondeu "{_curto(m["pedido"], 50)}"')
            if m['tipo'] == 'arena' and 'voto' not in m['dados']:
                d['espera'].append(f'O seu voto na Arena: "{_curto(m["pedido"], 50)}"')
        elif m['estado'] == 'falhou':
            d['falhou'].append(f'{nome} não terminou "{_curto(m["pedido"], 50)}"')
    if n := mudou.get('Solis'):
        d['feito'].append(f'Mexi em {_quantos(n, "arquivo", "arquivos")} no computador')
    _quedas(d, desde, ate)
    for c, t in list(trabalhando._agora.items()):
        if not t.get('agente') and c != menos:
            d['agora'].append('Uma resposta privada' if t.get('privada') else f'"{_curto(t["pedido"])}", {_ha(dt.datetime.now().timestamp() - t["desde"])}')
    return d


def _quedas(d: dict, desde: dt.datetime, ate: dt.datetime) -> None:
    from . import vigia
    for q in banco.ajuste(quedas.QUEDAS) or []:
        if desde < _local(q['ate']) <= ate:
            d['falhou'].append(quedas.em_texto(q).rstrip('.'))
    for s in vigia.sites():
        if s.get('estado') == 'fora':
            d['falhou'].append(f'{s["nome"]} está fora do ar desde {vigia._hora(_local(s["desde"]))}')
        foras = [q for q in s.get('quedas') or [] if desde < _local(q['ate']) <= ate]
        if foras:
            tempo = sum((_local(q['ate']) - _local(q['de'])).total_seconds() for q in foras)
            d['falhou'].append(f'{s["nome"]} caiu {_quantos(len(foras), "vez", "vezes")}, {vigia._duracao(tempo)} no total')


def _esperando(d: dict, agora: dt.datetime) -> None:
    for t in list(trabalhando._agora.values()):
        respondidas = {e.get('id') for e in t['etapas'].lista if e['etapa'] == 'aprovacao_resposta'}
        for e in t['etapas'].lista:
            if e['etapa'] == 'aprovacao' and e.get('id') not in respondidas:
                quem = t.get('agente') or 'O Solis'
                d['espera'].append(f'{quem}: ' + ('um pedido privado' if t.get('privada') else _curto(str(e.get('resumo') or 'o seu ok'), 60)))
    rever, paradas = [[e['titulo'] for e in banco.entregas(estados=(s,)) if e['motivo'] != 'você parou'] for s in ('revisao', 'parada')]
    if rever:
        d['espera'].append(_quantos(len(rever), 'entrega pra você rever', 'entregas pra você rever') + f': {_lista(rever)}')
    if paradas:
        d['espera'].append(_quantos(len(paradas), 'entrega parada', 'entregas paradas') + f': {_lista(paradas)}')
    velhas = [t for t in banco.tarefas_abertas(500) if t['prazo'] and t['prazo'] < agora.date().isoformat()]
    if velhas:
        abertas = [t['texto'] for t in velhas if not t['privada']]
        d['espera'].append(_quantos(len(velhas), 'tarefa sua passou do prazo', 'tarefas suas passaram do prazo') + (f': {_lista(abertas)}' if abertas else ''))


def juntar(desde: dt.datetime, ate: dt.datetime, menos: int | None = None) -> dict:
    """{'solis': {feito, agora, falhou, espera}, 'agentes': [{nome, rotulo, ...as mesmas listas}]}: só quem teve algo.
    `menos`: a conversa em que ele está perguntando isto não conta como trabalho em andamento."""
    mudou: dict[str, int] = {}
    for l in linha.juntar(max(1, (ate - desde).days + 1)):
        if desde < _local(l['quando']) <= ate and l['arquivos']:
            mudou[l['quem']] = mudou.get(l['quem'], 0) + len(l['arquivos'])
    solis = _do_solis(desde, ate, mudou, menos)
    _esperando(solis, ate)
    return {'solis': solis, 'agentes': _dos_agentes(desde, ate, mudou)}


# — Em palavras ————————————————————————————————————————————————————————————————————————————————————————————————————
NADA = 'Nada rodou, e nada deu errado.'
SECOES = {'feito': 'Feito', 'agora': 'Em andamento', 'falhou': 'Deu errado', 'espera': 'Esperando você'}


def parado(d: dict) -> bool:
    return not d['agentes'] and not any(d['solis'].values())


def do_agente(a: dict) -> str:
    """A mensagem de um agente, na voz dele."""
    return ' '.join(f'{linha_}.' for onde in SECOES for linha_ in a[onde])


def em_texto(d: dict, quando: str) -> str:
    """O resumo inteiro em Markdown, pra conversa."""
    if parado(d):
        return f'{quando}: {NADA[0].lower()}{NADA[1:]}'
    partes = [f'**{quando}**']
    for chave, nome in SECOES.items():
        if d['solis'][chave]:
            partes.append(f'**{nome}**\n' + '\n'.join(f'- {x}' for x in d['solis'][chave]))
    if d['agentes']:
        partes.append('**Os agentes**\n' + '\n'.join(f'- {a["rotulo"]}: {do_agente(a)}' for a in d['agentes']))
    return '\n\n'.join(partes)


# — Mandar —————————————————————————————————————————————————————————————————————————————————————————————————————————
async def mandar(agora: dt.datetime | None = None, desde: dt.datetime | None = None) -> int:
    """Manda o resumo: a mensagem do Solis e uma de cada agente que trabalhou. Levanta whatsapp.NaoFoi."""
    agora = agora or dt.datetime.now()
    d = juntar(desde or agora - dt.timedelta(days=1), agora)
    quando = f'{agora:%d/%m}'
    if not whatsapp.ligado():
        return await _pelo_telegram(d, quando)
    try:
        return await _pelo_whatsapp(d, quando)
    except whatsapp.NaoFoi:
        if not telegram.ligado():
            raise
        return await _pelo_telegram(d, quando)


async def _pelo_telegram(d: dict, quando: str) -> int:
    try:
        n = await telegram.mandar(f'**Resumo de {quando}**\n{NADA}' if parado(d) else em_texto({**d, 'agentes': []}, f'Resumo de {quando}'))
        for a in d['agentes']:
            n += await telegram.mandar(f'**{a["rotulo"]}**\n{do_agente(a)}')
    except telegram.NaoFoi as e:
        raise whatsapp.NaoFoi(str(e), para=e.para) from e
    return n


async def _pelo_whatsapp(d: dict, quando: str) -> int:
    if parado(d):
        return await whatsapp.mandar(NADA, f'resumo de {quando}')
    n = await whatsapp.mandar_resumo(quando, [' • '.join(d['solis'][s]) or 'nada' for s in SECOES], list(SECOES.values()))
    for a in d['agentes']:
        n += await whatsapp.mandar(do_agente(a), a['rotulo'])
    return n


def vence(agora: dt.datetime) -> dt.datetime | None:
    """Desde quando conta o resumo que já devia ter ido; None se não é a hora."""
    a = ajuste()
    if not a['ligado'] or not (whatsapp.ligado() or telegram.ligado()):
        return None
    marco = dt.datetime.combine(agora.date(), dt.time.fromisoformat(a['hora']))
    if agora < marco:
        marco -= dt.timedelta(days=1)
    ultimo = dt.datetime.fromisoformat(a['ultimo'])
    return max(ultimo, agora - dt.timedelta(days=DIAS_MAX)) if ultimo < marco else None


async def conferir(agora: dt.datetime | None = None) -> bool:
    global _espera_ate
    agora = agora or dt.datetime.now()
    if (_espera_ate and agora < _espera_ate) or (desde := vence(agora)) is None:
        return False
    try:
        await mandar(agora, desde)
    except whatsapp.NaoFoi as e:
        log.warning('o resumo do dia não foi: %s', e)
        _espera_ate = agora + DE_NOVO
        return False
    _espera_ate = None
    banco.guardar_ajuste(AJUSTE, {**ajuste(), 'ultimo': agora.isoformat(timespec='seconds')})
    log.info('o resumo do dia foi')
    return True


async def vigiar() -> None:
    while True:
        try:
            await conferir()
        except Exception:
            log.exception('o resumo do dia falhou')
        await asyncio.sleep(CADA)


# — A ferramenta, pra qualquer cérebro —————————————————————————————————————————————————————————————————————————————
async def ferramenta(args: dict, ctx=None) -> str:
    agora = dt.datetime.now()
    hoje = dt.datetime.combine(agora.date(), dt.time())
    if str(args.get('dia') or 'hoje').lower().startswith('ont'):
        d, quando = juntar(hoje - dt.timedelta(days=1), hoje), 'Ontem'
        for x in (d['solis'], *d['agentes']):  # o que roda ou espera é de agora, não de ontem
            x['agora'] = x['espera'] = []
        d['agentes'] = [a for a in d['agentes'] if a['feito'] or a['falhou']]
    else:
        d, quando = juntar(hoje, agora, getattr(ctx, 'conversa', None)), 'Hoje'
    return em_texto(d, quando) + '\n\n[Isto é tudo o que ficou registrado. Conte em poucas frases, sem acrescentar nada.]'


QUANDO = re.compile(r'(?i)\bresumo d(?:o|e) (?:meu |seu )?(?:dia|hoje|ontem)\b|\bo que (?:que )?(?:voc[êe]s?|os agentes|as? ias?|a equipe|o solis|cada (?:um|agente))\b'
                    r'(?: \w+){0,2} (?:fez|fizeram)\b|\bo que (?:foi feito|rolou|aconteceu)(?: \w+){0,3} (?:hoje|ontem)\b')
FERRAMENTA = ('resumo_do_dia', 'O que o Solis e os agentes fizeram hoje ou ontem, o que está rodando, o que deu errado e o que espera o usuário. Não é a agenda '
              'dele nem notícias.', {'type': 'object', 'properties': {'dia': {'type': 'string', 'enum': ['hoje', 'ontem']}}, 'required': []}, ferramenta)
