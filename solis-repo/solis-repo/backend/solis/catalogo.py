"""Os modelos que cada cérebro tem pra escolher (31/12/2026): a tela da tarefa agendada mostra a lista, e o pedido
pela conversa ("faz isso com o gpt-oss-20b da Groq") acha o nome certo nela.

A lista vem de quem manda: o próprio serviço (Groq, Gemini, Mistral, OpenRouter), o Ollama e o Codex. Só a do Claude
fica no código (agente.MODELOS): são os apelidos da conta, que apontam sempre pro mais novo de cada família.
"""
import asyncio
import json
import logging
import re
import subprocess
import time
import unicodedata

from . import banco, cerebros

log = logging.getLogger('solis.catalogo')

# O nome vai num comando do Codex, que no Windows passa pelo cmd.exe: só o que aparece em nome de modelo.
NOME_OK = re.compile(r'[A-Za-z0-9][\w.:/@~-]{0,119}')
GUARDA_S = 10 * 60
CODEX_MAX_S = 20
# A OpenRouter tem centenas: os pagos, do mais novo pro mais velho, até este tanto (a tela diz que é um pedaço).
PAGOS_MAX = 60
_guardado: dict[str, tuple[float, list[dict]]] = {}


def nome_valido(modelo: str) -> bool:
    return bool(NOME_OK.fullmatch(modelo or ''))


def padrao(cerebro: str) -> str | None:
    """O que ele usa quando ninguém escolhe; None: o da conta (Claude, Codex)."""
    if cerebro == 'local':
        return banco.ajuste('modelo_local')
    if cerebro == 'claude':
        return banco.ajuste('claude_modelo')
    if cerebro == 'codex':
        return None
    from . import apis
    return apis.modelo(cerebro)


async def de(cerebro: str) -> list[dict]:
    """[{'id', 'rotulo', 'preco'}]: `preco` só na OpenRouter, em dólar por milhão de tokens ({'entrada', 'saida'}); o
    grátis tem zero nos dois. Vazia: o serviço não contou."""
    if cerebro == 'claude':
        from . import agente
        return [{'id': m, 'rotulo': m.capitalize()} for m in agente.MODELOS]
    quando, lista = _guardado.get(cerebro, (0.0, []))
    if time.time() - quando < GUARDA_S:
        return lista
    if cerebro == 'local':
        from . import ollama
        try:
            lista = [{'id': m['nome'], 'rotulo': m['nome']} for m in await ollama.listar_modelos()]
        except ollama.OllamaIndisponivel:
            return []
    elif cerebro == 'codex':
        lista = await asyncio.to_thread(_do_codex)
    else:
        from . import apis
        try:
            lista = apis.pra_escolher(cerebro, await apis.itens(cerebro))
        except (apis.ChaveRecusada, apis.ProvedorFora) as e:
            log.info('a lista de modelos de %s não veio: %s', cerebro, e)
            return [{'id': m, 'rotulo': apis.curto(cerebro, m)} for m in banco.ajuste(f'modelos:{cerebro}') or []]
    if lista:
        _guardado[cerebro] = (time.time(), lista)
    return lista


def _do_codex() -> list[dict]:
    """O `codex debug models` (experimental, pela documentação): o catálogo que ele enxerga, em JSON. A forma não é
    documentada e não foi vista rodando: o que não der pra ler vira lista vazia, e a tela deixa escrever o nome."""
    try:
        r = subprocess.run(cerebros._comando('codex', 'debug', 'models'), capture_output=True, timeout=CODEX_MAX_S,
                           stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        dados = json.loads(r.stdout.decode('utf-8', 'replace'))
    except (cerebros.CerebroFalhou, OSError, subprocess.SubprocessError, ValueError) as e:
        log.info('o Codex não contou os modelos dele: %s', e)
        return []
    itens = dados.get('models') or dados.get('data') if isinstance(dados, dict) else dados
    lista = []
    for i in itens if isinstance(itens, list) else []:
        i = {'id': i} if isinstance(i, str) else i if isinstance(i, dict) else {}
        id_ = next((i[k] for k in ('slug', 'id', 'model', 'name') if isinstance(i.get(k), str)), '')
        if nome_valido(id_) and i.get('visibility') not in ('hide', 'hidden', 'none'):
            lista.append({'id': id_, 'rotulo': str(i.get('display_name') or id_)})
    return lista


def _so_letras(texto: str) -> str:
    sem = ''.join(c for c in unicodedata.normalize('NFD', texto.lower()) if not unicodedata.combining(c))
    return re.sub(r'[^a-z0-9]', '', sem)


async def achar(cerebro: str, dito: str) -> str | None:
    """O modelo que ele disse ("gpt oss 20b", "o Haiku"), pelo nome na lista; None: não há. Sem lista pra conferir, vale o
    que foi escrito, se tem cara de nome de modelo."""
    lista = await de(cerebro)
    quer = _so_letras(dito)
    if not quer:
        return None
    for igual in (True, False):
        for m in lista:
            nomes = {_so_letras(m['id']), _so_letras(m['rotulo'])}
            if quer in nomes if igual else any(quer in n for n in nomes):
                return m['id']
    return dito.strip() if not lista and nome_valido(dito.strip()) else None
