"""Quanto cada cérebro gastou, em quê, e o que resta (docs/IDEIAS.md, o painel de consumo; 28/12/2026).

Cada pedido a um modelo vira uma linha: o cérebro, o modelo, a função (conversa, voz,
agente, aprendizado...) e os tokens que o PRÓPRIO serviço contou. Nada é estimado: o
serviço que não disse os tokens fica com o pedido contado e os tokens em branco.

O dinheiro só aparece quando o serviço diz o custo (a OpenRouter). O do Claude é o
"equivalente" que o CLI calcula: na assinatura ele não é cobrado, e a tela diz isso.

Quem chama não passa a função por parâmetro: ela vem do contexto (`como`), que segue as
tarefas do asyncio. As threads com laço próprio não herdam; por isso o Claude é anotado
do lado do servidor (agente._ler)."""
from __future__ import annotations

import functools
import json
import logging
import os
import re
import statistics
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import banco

log = logging.getLogger('solis.consumo')

FUNDO = {'funcao': 'fundo', 'conversa': None, 'agente': None}
_agora_em: ContextVar[dict] = ContextVar('solis_consumo', default=FUNDO)


@contextmanager
def como(funcao: str, conversa: int | None = None, agente: int | None = None, contar: list | None = None):
    """Tudo o que for pedido a um modelo aqui dentro conta como `funcao`. Sem a
    conversa ou o agente, valem os de fora (o aprendizado de uma conversa)."""
    fora = _agora_em.get()
    # `contar`: cada pedido feito aqui dentro entra também nesta lista (a Arena mostra
    # o gasto de cada resposta).
    marca = _agora_em.set({'contar': contar if contar is not None else fora.get('contar'), 'funcao': funcao, 'conversa': conversa if conversa is not None else fora['conversa'],
                           'agente': agente if agente is not None else fora['agente']})
    try:
        yield
    finally:
        _agora_em.reset(marca)


def funcao(nome: str):
    """O mesmo, na frente de uma função assíncrona: o que ela pedir conta como `nome`."""
    def envolver(f):
        @functools.wraps(f)
        async def dentro(*a, **k):
            with como(nome):
                return await f(*a, **k)
        return dentro
    return envolver


def anotar(cerebro: str, modelo: str | None, entrada: int | None = None, saida: int | None = None,
           cache: int | None = None, usd: float | None = None, **contexto) -> None:
    """Uma linha. Nunca derruba a resposta: medir é menos importante que responder."""
    try:
        c = {**_agora_em.get(), **contexto}
        if c.get('contar') is not None:
            c['contar'].append({'modelo': modelo, 'entrada': entrada, 'saida': saida, 'usd': usd})
        banco.anotar_consumo(cerebro, modelo or '', c['funcao'], c['conversa'], c['agente'], entrada, saida, cache, usd)
    except Exception:  # noqa: BLE001
        log.exception('não consegui anotar o consumo')


def _int(v) -> int | None:
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def da_api(cerebro: str, modelo: str | None, uso: dict | None) -> None:
    """O `usage` do formato da OpenAI (Groq, Gemini, Mistral, OpenRouter)."""
    uso = uso if isinstance(uso, dict) else {}
    detalhe = uso.get('prompt_tokens_details')
    custo = uso.get('cost')
    anotar(cerebro, modelo, _int(uso.get('prompt_tokens')), _int(uso.get('completion_tokens')),
           _int(detalhe.get('cached_tokens')) if isinstance(detalhe, dict) else None,
           float(custo) if isinstance(custo, (int, float)) and not isinstance(custo, bool) else None)


def do_pedaco(pedaco: dict) -> dict | None:
    """O `usage` dentro de um pedaço do streaming: a Groq manda em `x_groq`."""
    if not isinstance(pedaco, dict):
        return None
    uso = pedaco.get('usage') or (pedaco.get('x_groq') or {}).get('usage')
    return uso if isinstance(uso, dict) else None


def da_resposta(cerebro: str, modelo: str | None, r) -> None:
    """Uma resposta inteira (sem streaming), com os limites que vieram nos cabeçalhos."""
    limites(cerebro, modelo, r.headers)
    try:
        da_api(cerebro, modelo, r.json().get('usage'))
    except (ValueError, AttributeError):
        da_api(cerebro, modelo, None)


# — o que resta ———————————————————————————————————————————————————————————————
def limites(cerebro: str, modelo: str | None, cabecalhos) -> None:
    """Os cabeçalhos `x-ratelimit-*`: o último que o serviço disse, por modelo."""
    try:
        d = {}
        for tipo in ('requests', 'tokens'):
            for campo in ('limit', 'remaining', 'reset'):
                v = cabecalhos.get(f'x-ratelimit-{campo}-{tipo}')
                if v is not None:
                    d[f'{tipo}_{campo}'] = v if campo == 'reset' else _int(float(v))
        if d.get('requests_limit') or d.get('tokens_limit'):
            banco.guardar_limite(cerebro, modelo or '', json.dumps(d))
    except Exception:  # noqa: BLE001 — um cabeçalho estranho não é motivo pra falhar
        log.debug('limites de %s ilegíveis', cerebro, exc_info=True)


_TOKENS_DO_DIA = re.compile(r'tokens per day \(TPD\): Limit (\d+)')


def limite_do_dia(cerebro: str, modelo: str, recusa: str) -> None:
    """O teto de tokens por dia não vem nos cabeçalhos, só na frase da recusa (a Groq, 31/12/2026: 200.000 por modelo). Sem
    ele o cartão dizia "restavam 30 pedidos" com a cota já zerada."""
    if m := _TOKENS_DO_DIA.search(recusa):
        banco.guardar_ajuste(f'tokens_do_dia:{cerebro}/{modelo}', int(m[1]))


def _do_dia(cerebro: str, modelo: str, linhas: list[dict]) -> dict:
    """O teto do dia, se já foi dito, e quanto o Solis gastou nas últimas 24 horas (a conta do serviço é corrida, não vira à meia-noite)."""
    teto = banco.ajuste(f'tokens_do_dia:{cerebro}/{modelo}')
    if not teto:
        return {}
    return {'dia_limit': teto, 'dia_usado': sum((l['entrada'] or 0) + (l['saida'] or 0) for l in linhas if (l['cerebro'], l['modelo']) == (cerebro, modelo))}


def _casa_do_codex() -> Path:
    return Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex')


def cota_do_codex() -> dict | None:
    """A cota do ChatGPT, do último registro que o CLI do Codex deixou no disco
    (~/.codex/sessions): ele anota os limites a cada resposta. Não gasta nada.
    Lido com cuidado: o formato não é documentado; se mudar, a tela diz que não sabe."""
    try:
        arquivos = sorted((_casa_do_codex() / 'sessions').rglob('*.jsonl'), key=lambda a: a.stat().st_mtime, reverse=True)
    except OSError:
        return None
    for arquivo in arquivos[:5]:
        try:
            with arquivo.open('rb') as f:
                f.seek(max(0, arquivo.stat().st_size - 400_000))
                linhas = f.read().decode('utf-8', 'replace').splitlines()
            visto = arquivo.stat().st_mtime
        except OSError:
            continue
        for linha in reversed(linhas):
            if '"rate_limits"' not in linha:
                continue
            try:
                cru = json.loads(linha)
                r = (cru.get('payload') or cru).get('rate_limits') or {}
            except (ValueError, AttributeError):
                continue
            cotas = [c for c in (_cota(r.get('primary'), visto), _cota(r.get('secondary'), visto)) if c]
            if cotas:
                return {'cotas': cotas, 'quando': datetime.fromtimestamp(visto).isoformat(timespec='seconds')}
    return None


def _cota(j, visto: float) -> dict | None:
    if not isinstance(j, dict) or not isinstance(j.get('used_percent'), (int, float)):
        return None
    minutos = _int(j.get('window_minutes')) or 0
    volta = j.get('resets_at')
    if volta is None and isinstance(j.get('resets_in_seconds'), (int, float)):
        volta = visto + j['resets_in_seconds']
    volta = datetime.fromtimestamp(volta) if isinstance(volta, (int, float)) else None
    usado = round(j['used_percent'])
    if volta and volta < datetime.now():
        usado, volta = 0, None  # a janela já virou desde a última resposta
    rotulo = 'Semana' if minutos >= 7 * 24 * 60 else f'Janela de {minutos // 60} horas' if minutos >= 60 else 'Janela atual'
    return {'tipo': f'codex-{minutos}', 'rotulo': rotulo, 'usado': usado,
            'volta': volta.isoformat(timespec='minutes') if volta else None}


# — o Claude: o total vem acumulado ————————————————————————————————————————————
def do_claude(valor: dict, **contexto) -> None:
    """O CLI diz o total da SESSÃO até agora, e o Solis retoma a mesma sessão a
    cada mensagem: somar os totais contaria a primeira mensagem em todas as
    outras. Aqui vale a diferença pro último total da sessão. Numa sessão que já
    existia antes do medidor, sem o total anterior, só os tokens desta vez."""
    try:
        sessao, vez = valor.get('sessao'), valor.get('uso') or {}
        por_modelo = valor.get('modelos') or {}
        total = {'usd': float(valor.get('usd') or 0), 'entrada': 0, 'saida': 0, 'cache': 0}
        for m in por_modelo.values():
            total['entrada'] += (m.get('inputTokens') or 0) + (m.get('cacheCreationInputTokens') or 0) \
                + (m.get('cacheReadInputTokens') or 0)
            total['cache'] += m.get('cacheReadInputTokens') or 0
            total['saida'] += m.get('outputTokens') or 0
        antes = banco.total_da_sessao(sessao) if sessao else None
        if sessao and por_modelo:
            banco.guardar_total_da_sessao(sessao, json.dumps(total))
        if not por_modelo or (antes is None and valor.get('retomada')):
            cache = _int(vez.get('cache_read_input_tokens')) or 0
            entrada = (_int(vez.get('input_tokens')) or 0) + (_int(vez.get('cache_creation_input_tokens')) or 0) + cache
            da_vez = {'usd': None, 'entrada': entrada, 'saida': _int(vez.get('output_tokens')) or 0, 'cache': cache}
        elif antes and total['usd'] >= antes['usd'] and total['saida'] >= antes['saida']:
            da_vez = {k: total[k] - antes[k] for k in total}
        else:
            da_vez = total  # sessão nova, ou a contagem recomeçou (/clear)
        maior = max(por_modelo, key=lambda n: por_modelo[n].get('outputTokens') or 0) if por_modelo else ''
        anotar('claude', maior, da_vez['entrada'], da_vez['saida'], da_vez['cache'], da_vez['usd'], **contexto)
    except Exception:  # noqa: BLE001
        log.exception('não consegui anotar o consumo do Claude')


# — o que a tela mostra ————————————————————————————————————————————————————————
def _somar(linhas: list[dict], chave) -> list[dict]:
    grupos: dict = {}
    for l in linhas:
        k = chave(l)
        if k is None:
            continue
        g = grupos.setdefault(k, {'pedidos': 0, 'entrada': 0, 'saida': 0, 'cache': 0, 'usd': None, 'sem_tokens': 0})
        g['pedidos'] += 1
        for campo in ('entrada', 'saida', 'cache'):
            g[campo] += l[campo] or 0
        g['sem_tokens'] += l['entrada'] is None and l['saida'] is None
        if l['usd'] is not None:
            g['usd'] = round((g['usd'] or 0) + l['usd'], 6)
    return [{'nome': k, **g} for k, g in sorted(grupos.items(), key=lambda x: -(x[1]['entrada'] + x[1]['saida']))]


def _dia(quando: str) -> str:
    return datetime.fromisoformat(quando).astimezone().date().isoformat()


def relatorio(dias: int = 7) -> dict:
    desde = (datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
             - timedelta(days=dias - 1)).astimezone(timezone.utc)
    linhas = banco.consumo_desde(desde.isoformat(timespec='seconds'))
    hoje = datetime.now().date().isoformat()
    nomes = {a['id']: a['nome'] for a in banco.agentes()}
    das_24h = banco.consumo_desde((datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec='seconds'))
    return {
        'dias': dias,
        'hoje': _somar([l for l in linhas if _dia(l['quando']) == hoje], lambda l: l['cerebro']),
        'cerebros': _somar(linhas, lambda l: l['cerebro']),
        'funcoes': _somar(linhas, lambda l: l['funcao']),
        'agentes': _somar(linhas, lambda l: nomes.get(l['agente'])),
        'por_dia': sorted(_somar(linhas, lambda l: _dia(l['quando'])), key=lambda g: g['nome']),
        'limites': [{'cerebro': l['cerebro'], 'modelo': l['modelo'], 'quando': l['quando'], **json.loads(l['dados']),
                     **_do_dia(l['cerebro'], l['modelo'], das_24h)}
                    for l in banco.limites_guardados()],
        'codex': cota_do_codex(),
    }


PREVER_COM = 3  # com menos vezes que isto, qualquer previsão seria chute


def previsao(agente: int) -> dict | None:
    """O que este agente costuma gastar: a mediana das últimas vezes (uma vez fora
    da curva não a estraga, como estragaria a média). Sem histórico, nada."""
    vezes = banco.consumo_por_conversa(agente)
    if len(vezes) < PREVER_COM:
        return None
    totais = [(v['entrada'] or 0) + (v['saida'] or 0) for v in vezes]
    return {'tokens': round(statistics.median(totais)), 'de': min(totais), 'ate': max(totais), 'vezes': len(vezes)}
