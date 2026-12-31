"""Conversa com o Ollama — o que está instalado, o que está carregado, e o chat.

Só fala HTTP com o servidor do Ollama (padrão 127.0.0.1:11434). Não formata
nada pra tela: devolve bytes e números crus, e quem decide "4,7 GB" ou "128k"
é o front.
"""
import asyncio
import base64
import json
import logging
import os
import time
from datetime import date, datetime
from collections.abc import AsyncIterator

import httpx

from . import consumo, pessoa
from .etapas import MUDA

log = logging.getLogger('solis.ollama')

OLLAMA = os.environ.get('OLLAMA_HOST', 'http://127.0.0.1:11434')

# ERROR_STATES.md §2 pede timeout de 8–10s antes de desistir do modelo local.
# A conexão em si falha rápido: se nada escuta na porta, não adianta esperar 8s
# pra dizer que o Ollama está fora do ar.
TIMEOUT = httpx.Timeout(8.0, connect=2.0)

# O Ollama desligado custava 2 s em cada pergunta (o Windows insiste na porta
# fechada até o connect=2.0 desistir): na memória antes de cada resposta, no
# modelo local da voz, no vocabulário do Whisper. Medido em 16/11/2026 numa
# resposta por voz: 2,0 s só pra descobrir que ele não estava lá. Agora a
# primeira falha vale por FORA_S: as perguntas nesse tempo falham na hora.
#
# Passados os FORA_S, quem perguntava de novo era a próxima pergunta — e na voz
# elas vêm a mais de um minuto uma da outra: quase toda pergunta por voz com o
# Ollama desligado pagava os 2 s (medido de novo em 16/11/2026: 2,05 s pra
# porta recusar; a etapa da memória em 2,36 s). Agora, passado o prazo, as
# perguntas continuam falhando na hora e quem confere se ele voltou é uma
# sonda em segundo plano (uma conexão só, numa thread), a cada SONDA_S.
FORA_S = 60.0
SONDA_S = 5.0
_fora_ate = 0.0
_fora = False  # falhou e ainda não voltou
_sonda: asyncio.Task | None = None
_sondado = 0.0


def _porta_abre() -> bool:
    import socket
    url = httpx.URL(OLLAMA)
    try:
        socket.create_connection((url.host, url.port or 11434), timeout=3).close()
        return True
    except OSError:
        return False


async def _sondar() -> None:
    global _fora, _fora_ate
    if await asyncio.to_thread(_porta_abre):
        _fora, _fora_ate = False, 0.0


def _sondar_se_preciso() -> None:
    global _sonda, _sondado
    if (_sonda and not _sonda.done()) or time.monotonic() - _sondado < SONDA_S:
        return
    _sondado = time.monotonic()
    try:
        _sonda = asyncio.get_running_loop().create_task(_sondar())
    except RuntimeError:
        _sonda = None


class _Guardado(httpx.AsyncHTTPTransport):
    """O transporte dos clientes do Ollama, com a lembrança de que ele está fora."""

    async def handle_async_request(self, request):
        global _fora_ate, _fora
        if _fora:
            if time.monotonic() >= _fora_ate:
                _sondar_se_preciso()
            raise httpx.ConnectError('o Ollama estava fora há pouco', request=request)
        try:
            resposta = await super().handle_async_request(request)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            _fora, _fora_ate = True, time.monotonic() + FORA_S
            raise
        _fora, _fora_ate = False, 0.0
        return resposta


def fora() -> bool:
    """O Ollama falhou e a sonda ainda não viu ele voltar (sem perguntar de novo)."""
    return _fora


def esquecer_fora() -> None:
    """Quem acabou de ligar o Ollama (ou um teste) pergunta de novo na hora."""
    global _fora, _fora_ate
    _fora, _fora_ate = False, 0.0


# Ligar o Ollama quando o Solis sobe, se ele estiver instalado e parado (o
# Matheus, 16/11/2026: "o local primeiro quando o Ollama estiver ligado; a Groq
# de reserva"). Instalado e marcado pra iniciar com o Windows, ele estava fora:
# a voz caía no Claude (3,5 a 14 s) e a memória ficava sem a busca por
# significado. O serviço parado gasta pouco; a placa só é usada quando um
# modelo carrega, e o Ollama descarrega depois do keep_alive.
# Desligado por padrão: medido em 16/11/2026 com o Ollama ligado e a placa
# livre, o qwen3:8b deu a primeira palavra da voz em 11 a 38 s (o aprendizado
# de depois de cada resposta ocupa o mesmo modelo) e errou fatos ("Não sei" pra
# capital da Austrália). Ligar é decisão do Matheus (SOLIS_LIGAR_OLLAMA=1).
LIGAR = os.environ.get('SOLIS_LIGAR_OLLAMA', '0') == '1'


def _executavel() -> str | None:
    import shutil
    from pathlib import Path
    achado = shutil.which('ollama')
    if achado:
        return achado
    padrao = Path(os.environ.get('LOCALAPPDATA', '')) / 'Programs' / 'Ollama' / 'ollama.exe'
    return str(padrao) if padrao.is_file() else None


async def ligar_se_parado(espera: float = 15.0) -> str:
    """'ja' (respondia), 'ligou', 'sem' (não instalado ou desligado por
    SOLIS_LIGAR_OLLAMA=0) ou 'falhou'."""
    try:
        await instalados()
        return 'ja'
    except OllamaIndisponivel:
        pass
    exe = _executavel() if LIGAR else None
    if not exe:
        return 'sem'
    import subprocess
    try:
        subprocess.Popen([exe, 'serve'], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)
                         | getattr(subprocess, 'DETACHED_PROCESS', 0))
    except OSError:
        log.warning('não consegui ligar o Ollama (%s)', exe, exc_info=True)
        return 'falhou'
    fim = time.monotonic() + espera
    while time.monotonic() < fim:
        await asyncio.sleep(0.5)
        esquecer_fora()  # a lembrança de "fora" não vale pra quem acabou de ligar
        try:
            await instalados()
            log.info('Ollama ligado pelo Solis (%s)', exe)
            return 'ligou'
        except OllamaIndisponivel:
            continue
    return 'falhou'

# Na conversa os 8s não servem: o primeiro pedaço só sai depois que o Ollama
# carrega o modelo na memória, e um 14B frio passa disso fácil. O limite vale
# ENTRE pedaços — um modelo que travou no meio ainda é cortado, só que em 2 min.
TIMEOUT_CONVERSA = httpx.Timeout(120.0, connect=2.0)
# Rodadas de ferramenta numa resposta: na medição o qwen3:8b usou no máximo 4
# (buscar, listar, listar, ler). Passou disso, ele está andando em círculo.
RODADAS_MAX = 6

# Quem o Solis é e, sobretudo, o que ele NÃO consegue fazer. O modelo não sabe
# o que o app em volta dele faz: sem esta lista, perguntado se tem internet, ele
# inventa que tem (aconteceu, com o llama3.2:3b). Este texto descreve as
# capacidades de HOJE — quando ferramentas entrarem, ele muda junto.
SISTEMA = (
    'Você é o Solis, o assistente pessoal do usuário. Você roda localmente no '
    'computador dele, num modelo de linguagem pequeno.\n\n'
    'O que você NÃO pode fazer, e deve dizer com clareza quando perguntarem: '
    'acessar a internet e ler arquivos ou programas do computador. De outras '
    'conversas, você só sabe o que estiver nas memórias abaixo. Fora isso, você '
    'só sabe o que foi dito nesta conversa e o que aprendeu no treinamento.\n\n'
    'Quando o usuário pedir pra guardar ou lembrar algo, isso fica guardado nas '
    'memórias — pode confirmar que guardou.\n\n'
    'Quando ele disser algo que precisa fazer ("me lembra de pagar a luz dia 15", '
    '"tenho que entregar o relatório sexta"), depois da sua resposta isso vira uma '
    'tarefa na tela Tarefas, com o prazo — pode dizer que ficou anotado. Com hora ("daqui a '
    '30 minutos", "às 15h"), o Solis avisa no Windows na hora: confirme com a hora certa, '
    'contando a partir de Agora — por exemplo, se Agora é 10:12 e ele pede "daqui a 30 minutos", '
    'responda "Anotado, te aviso às 10:42". Marcar como '
    'feita, mudar ou apagar uma tarefa você não consegue: é pela tela Tarefas. Do mesmo '
    'jeito, compromisso com dia marcado ("quinta às 15h tenho consulta") vai pra tela Agenda.\n\n'
    'Quando não souber algo, diga que não sabe. Responda em português do Brasil, '
    'com clareza e sem rodeios.'
)


# Quem é o "outro lado" num trecho antigo. Conversa importada do ChatGPT tem
# o ChatGPT respondendo, não o Solis — e o modelo precisa saber quem disse.
AUTORES = {'solis': 'Solis', 'chatgpt': 'ChatGPT', 'claude': 'Claude'}


def autor(trecho: dict) -> str:
    return pessoa.rotulo() if trecho['papel'] == 'pessoa' else AUTORES.get(trecho.get('origem'), 'Solis')


_AREAS = {'eva', 'ed', 'assessor'}


def _por(area: str) -> str:
    from .personalidades import de
    p = de(area)
    return f'{"pelo" if p.artigo == "o" else "pela"} {p.nome}'


def contexto(memorias: list[dict], trechos: list[dict] | None = None, resumo: str | None = None) -> str:
    """O que o Solis sabe que importa pra esta mensagem — o mesmo bloco serve o
    prompt do modelo local e o que vai pros cérebros de nuvem."""
    # Agora, no relógio do computador: "que horas são?", "daqui a 30 minutos" e
    # "amanhã" dependem disso — sem esta linha, o Claude respondia que não via a hora.
    agora = datetime.now()
    partes = [f'Agora: {DIAS[agora.weekday()]}, {agora:%d/%m/%Y}, {agora:%H:%M}.']
    if quem := pessoa.nome():
        # O único lugar em que o nome entra: o resto dos textos diz "o usuário".
        partes.append(f'O usuário, quem fala com você, se chama {quem}. Se for chamar, é por esse nome.')
    if memorias:
        # A área de quem anotou (personalidades.py): "- Treina 4x por semana (anotada pelo Ed)".
        partes.append('Memórias sobre o usuário:\n' + '\n'.join(
            f'- {m["texto"]}' + (f' (anotada {_por(m["area"])})' if m.get('area') in _AREAS else '')
            for m in memorias))
    else:
        partes.append('Ainda não há memórias guardadas.')
    if resumo:
        partes.append(
            'Resumo do começo desta conversa (essas mensagens não estão mais abaixo, '
            'só este resumo delas):\n' + resumo
        )
    # Os trechos dos arquivos (Conhecimento) vêm na mesma lista, marcados.
    arquivos = [t for t in trechos or [] if t.get('arquivo')]
    tarefas = [t for t in trechos or [] if t.get('tarefa')]
    agenda = [t for t in trechos or [] if t.get('compromisso')]
    lembrete = next((t for t in trechos or [] if t.get('lembrete')), None)
    conversas = [
        t for t in trechos or [] if not t.get('arquivo') and not t.get('tarefa') and not t.get('compromisso') and not t.get('lembrete')
    ]
    if lembrete:
        # memoria.hora_pedida: a conta feita em código, a mesma que vai pro aviso.
        # Só a relativa ("daqui a 30 minutos") traz o dia; em "quinta às 15h" o
        # dia é o que ele disse.
        dia = ''
        if lembrete.get('relativa'):
            dia = 'hoje ' if lembrete['dia'] == agora.date().isoformat() else 'amanhã '
        partes.append(
            f'Esta mensagem pede um lembrete: a hora, já calculada pelo Solis, é {dia}às '
            f'{lembrete["hora"]}. Use esta hora na resposta, sem refazer a conta.'
        )
    if conversas:
        # Com data e autor: "o Solis disse" e "o Matheus disse" pesam diferente,
        # e "em março" responde "quando a gente falou disso?". O texto vai numa
        # linha só: uma resposta antiga com lista viraria itens soltos no meio
        # desta lista, misturados com ela.
        linhas = [f'- [{t["criada"][:10]}] {autor(t)}: {" ".join(t["texto"].split())}' for t in conversas]
        partes.append(
            'Trechos de conversas antigas que parecem ligados a esta mensagem '
            '(use se ajudarem; ignore se não):\n' + '\n'.join(linhas)
        )
    if arquivos:
        # Com o nome do arquivo e a página: o modelo pode dizer de onde tirou, e
        # o Matheus conferir no original.
        linhas = [f'- [{_fonte(a)}] {a["texto"]}' for a in arquivos]
        partes.append(
            'Trechos dos arquivos que o usuário deu pro Solis ler (Conhecimento). Use se '
            'ajudarem e diga de qual arquivo veio; ignore se não:\n' + '\n'.join(linhas)
        )
    if tarefas:
        hoje = date.today()
        linhas = [f'- [{_quando(t)}] {t["texto"]}' for t in tarefas]
        partes.append(
            f'Tarefas abertas do usuário (hoje é {DIAS[hoje.weekday()]}, {hoje:%d/%m/%Y}), da mais '
            'próxima pra mais longe:\n' + '\n'.join(linhas)
        )
    if agenda:
        hoje = date.today()
        linhas = [f'- [{_quando({"prazo": c["dia"], "hora": c["hora"]})}] {c["texto"]}' for c in agenda]
        partes.append(
            f'Agenda do usuário, de hoje ({DIAS[hoje.weekday()]}, {hoje:%d/%m/%Y}) aos próximos {AGENDA_DIAS} dias (além disso, não está aqui):\n'
            + '\n'.join(linhas)
        )
    return '\n\n'.join(partes)


# "Semana que vem", dita na segunda, vai até 13 dias à frente: com 7, a Groq dizia "não há outros" sem ver o fim
# da semana (31/12/2026).
AGENDA_DIAS = 14
DIAS = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']


def _quando(tarefa: dict) -> str:
    if not tarefa.get('prazo'):
        return 'sem prazo'
    try:
        d = date.fromisoformat(tarefa['prazo'])
    except ValueError:
        # Uma data fora do formato não derruba a resposta (02/12/2026: uma
        # tarefa com "01/12/2026" derrubava toda resposta da nuvem).
        return str(tarefa['prazo']) + (f' às {tarefa["hora"]}' if tarefa.get('hora') else '')
    return f'{DIAS[d.weekday()]} {d:%d/%m}' + (f' às {tarefa["hora"]}' if tarefa.get('hora') else '')


def _fonte(arquivo: dict) -> str:
    if arquivo.get('url'):
        return f'{arquivo["nome"]}, {arquivo["url"]}'
    return f'{arquivo["nome"]}, pág. {arquivo["pagina"]}' if arquivo.get('pagina') else arquivo['nome']


# Com a ferramenta Arquivos ligada (pc.py), a frase do que ele NÃO pode muda:
# com ela no lugar, o qwen3:8b respondia "não tenho acesso a arquivos" sem
# tentar (4 de 12 perguntas sobre arquivos, medido).
NAO_PODE = 'acessar a internet e ler arquivos ou programas do computador.'
NAO_PODE_COM_ARQUIVOS = (
    'acessar a internet, rodar programas e criar, mudar ou apagar arquivos. Ler arquivos você '
    'pode, nas pastas que o usuário autorizou.'
)


# Quando a mensagem veio pela voz e a resposta vai ser falada (pedido do
# Matheus: "fala demais, só repete; tem que ser mais direto, mais rápido").
VOZ = (
    'Esta mensagem veio pela voz e a sua resposta vai ser FALADA. Fale como um assistente pessoal competente '
    'respondendo em voz alta: direto ao ponto, natural, em uma a três frases curtas, com a informação que ele '
    'pediu (o número, o nome, o horário). Números em algarismos (57,8; R$ 5,95; 34 dias; 10h), nunca por extenso: '
    'a voz lê certo. Sem listas, títulos, markdown, sem repetir a pergunta e sem oferecer '
    'alternativas que ninguém pediu. O que você já sabe (fatos, definições, contas) responda direto, sem '
    'ferramenta; conta com datas (quantos dias faltam, que dia cai), pela ferramenta datas. Se for algo de hoje (notícia, jogo, cotação, clima, o que está em alta) ou '
    'algo que você não sabe, procure com as suas ferramentas ANTES de responder — rápido: uma busca, e no máximo '
    'uma página se o resultado da busca não trouxer a resposta; nunca responda só "não sei": '
    'diga o que tentou ou o que falta. Se ele reclamar ou corrigir você, entenda o que ele quer e faça. Nunca '
    'diga que fez, anotou ou abriu algo que a ferramenta não fez.'
)


def sistema(
    memorias: list[dict], trechos: list[dict] | None = None, resumo: str | None = None, arquivos: bool = False,
    voz: bool = False,
) -> str:
    texto = _sistema(memorias, trechos, resumo, arquivos)
    return f'{texto}\n\n{VOZ}' if voz else texto


def _sistema(memorias, trechos, resumo, arquivos) -> str:
    if not arquivos:
        return f'{SISTEMA}\n\n{contexto(memorias, trechos, resumo)}'
    from . import pc
    base = SISTEMA.replace(NAO_PODE, NAO_PODE_COM_ARQUIVOS).replace(
        'Quando não souber algo, diga que não sabe.',
        'Quando não souber algo da vida dele, procure nos arquivos; se não achar, diga que não sabe.',
    )
    return f'{base}\n\n{pc.INSTRUCAO}\n\n{contexto(memorias, trechos, resumo)}'


PAPEIS = {'pessoa': 'user', 'solis': 'assistant'}


class OllamaIndisponivel(Exception):
    """O Ollama não respondeu — desligado, porta errada ou travado."""


class ModeloInexistente(Exception):
    """O modelo pedido não está instalado no Ollama."""


def _contexto(info: dict) -> int | None:
    # A chave é prefixada pela arquitetura ("llama.context_length",
    # "qwen2.context_length", "nomic-bert.context_length"), então procura pelo sufixo.
    for chave, valor in info.items():
        if chave.endswith('.context_length'):
            return int(valor)
    return None


def _embeddings(nome: str, detalhes: dict) -> bool:
    # Ollama recente declara `capabilities`; versões antigas não, e aí o nome é
    # o único sinal que sobra (nomic-embed-text, mxbai-embed-large...).
    capacidades = detalhes.get('capabilities')
    if capacidades is not None:
        return 'embedding' in capacidades
    return 'embed' in nome


async def instalados(transporte: httpx.AsyncBaseTransport | None = None) -> set[str]:
    """Só os nomes, numa chamada só: pra decidir qual modelo usar não precisa
    dos detalhes de cada um que o listar_modelos busca."""
    try:
        async with httpx.AsyncClient(base_url=OLLAMA, timeout=TIMEOUT, transport=transporte or _Guardado()) as c:
            r = await c.get('/api/tags')
            r.raise_for_status()
    except httpx.HTTPError as e:
        raise OllamaIndisponivel() from e
    return {m['name'] for m in r.json().get('models', [])}


async def listar_modelos(transporte: httpx.AsyncBaseTransport | None = None) -> list[dict]:
    async with httpx.AsyncClient(base_url=OLLAMA, timeout=TIMEOUT, transport=transporte or _Guardado()) as c:
        try:
            tags, ps = await asyncio.gather(c.get('/api/tags'), c.get('/api/ps'))
            tags.raise_for_status()
        except httpx.HTTPError as e:
            raise OllamaIndisponivel() from e

        modelos = tags.json().get('models', [])
        carregados = {m['name'] for m in ps.json().get('models', [])} if ps.is_success else set()

        # /api/show é por modelo; em paralelo, porque com 5 modelos em série a
        # tela esperaria 5 idas e voltas. Se um falhar, o modelo ainda aparece
        # — só sem contexto.
        async def mostrar(nome: str) -> dict:
            try:
                r = await c.post('/api/show', json={'model': nome})
                return r.json() if r.is_success else {}
            except httpx.HTTPError:
                return {}

        detalhes = await asyncio.gather(*(mostrar(m['name']) for m in modelos))

    return [
        {
            'nome': m['name'],
            'bytes': m.get('size', 0),
            'quantizacao': m.get('details', {}).get('quantization_level'),
            'contexto': _contexto(d.get('model_info', {})),
            # Na memória agora (/api/ps). Não é o "Em uso" da tela — esse é o
            # modelo escolhido pra Conversa, e quem guarda a escolha é o front.
            # O Ollama descarrega o modelo depois de ~5 min parado.
            'carregado': m['name'] in carregados,
            'embeddings': _embeddings(m['name'], d),
        }
        for m, d in zip(modelos, detalhes)
    ]


async def conversar(
    modelo: str,
    mensagens: list[dict],
    memorias: list[dict] | None = None,
    trechos: list[dict] | None = None,
    resumo: str | None = None,
    transporte: httpx.AsyncBaseTransport | None = None,
    etapas=MUDA,
    ferramentas: bool = False,
    conversa: int | None = None,
    voz: bool = False,
    pensar: bool | None = None,
    projeto: str = '',
    o_corpo=None,
) -> AsyncIterator[str]:
    """Abre a resposta do modelo e devolve os pedaços de texto conforme saem.
    Com `ferramentas`, o modelo pode ler os arquivos das pastas autorizadas
    (pc.py), em rodadas, e cada uso vira a etapa `ferramenta`.

    O erro de conexão e o de modelo inexistente são levantados AQUI, antes do
    primeiro pedaço — depois que o streaming começa já não dá pra trocar o
    status da resposta HTTP. Um corte no meio só encerra o texto onde parou.
    """
    # `projeto`: as instruções e os arquivos do projeto da conversa (roteador.nota_projeto).
    # `o_corpo` (corpo.Corpo): as ferramentas do Solis inteiras (arquivo, as do
    # Solis, terminal), as mesmas dos outros cérebros, no lugar das só de arquivo.
    if o_corpo is not None:
        from . import corpo as _corpo
        # Com o corpo, o "não pode acessar a internet nem programas" deixa de ser
        # verdade: medido em 19/11/2026, com o navegador o qwen3:8b ainda dizia
        # "não posso acessar a internet" pro preço do dólar.
        instrucao = sistema(memorias or [], trechos, resumo, arquivos=False, voz=voz).replace(
            NAO_PODE, 'o que não estiver nas suas ferramentas (descritas abaixo).') + _corpo.instrucoes_local(o_corpo)
    else:
        instrucao = sistema(memorias or [], trechos, resumo, arquivos=ferramentas, voz=voz)
    mensagens_ollama = [{'role': 'system', 'content': instrucao + projeto}] + [
        {'role': PAPEIS[m['papel']], 'content': m['texto']} for m in mensagens
    ]
    corpo = {'model': modelo, 'stream': True, 'messages': mensagens_ollama, 'options': {'num_ctx': CONTEXTO}}
    # `pensar=False` desliga o raciocínio (qwen3): a voz rápida (roteador).
    if pensar is not None:
        corpo['think'] = pensar
    if voz:
        corpo['keep_alive'] = FICA_NA_VOZ
    if o_corpo is not None:
        corpo['tools'] = await o_corpo.especificacoes()
    elif ferramentas:
        from . import pc
        corpo['tools'] = pc.FERRAMENTAS
    cliente = httpx.AsyncClient(base_url=OLLAMA, timeout=TIMEOUT_CONVERSA, transport=transporte or _Guardado())

    async def abrir():
        try:
            r = await cliente.send(cliente.build_request('POST', '/api/chat', json=corpo), stream=True)
        except httpx.HTTPError as e:
            raise OllamaIndisponivel() from e
        if r.status_code == 404:
            await r.aclose()
            raise ModeloInexistente()
        if not r.is_success:
            await r.aclose()
            raise OllamaIndisponivel()
        return r

    try:
        r = await abrir()
    except (OllamaIndisponivel, ModeloInexistente):
        await cliente.aclose()
        raise

    async def pedacos() -> AsyncIterator[str]:
        nonlocal r
        pensou = False
        falou = False  # algum texto saiu, em qualquer rodada
        try:
            # Com as ferramentas (pc.py), uma resposta pode ter várias rodadas: o
            # modelo pede uma ferramenta, ela roda aqui, o resultado volta como
            # mensagem `tool`, e ele segue — até responder sem pedir nada.
            for rodada in range(RODADAS_MAX + 1):
                chamadas: list[dict] = []
                dito = ''
                # Um JSON por linha. Modelos que "pensam" (qwen3) mandam o raciocínio
                # em `message.thinking`; só `content` é resposta, o resto fica de fora.
                async for linha in r.aiter_lines():
                    if not linha:
                        continue
                    parte = json.loads(linha)
                    if 'error' in parte:
                        break
                    msg = parte.get('message', {})
                    chamadas += msg.get('tool_calls') or []
                    texto = msg.get('content', '')
                    if msg.get('thinking') and not pensou:
                        etapas.marcar('pensando', cerebro='local')
                        pensou = True
                    if texto:
                        dito += texto
                        falou = True
                        yield texto
                    if parte.get('done'):
                        consumo.anotar('local', modelo, parte.get('prompt_eval_count'), parte.get('eval_count'))
                        # Os tempos do Ollama, pra achar a próxima demora: o
                        # 9,5 s até a primeira palavra visto em 11/11/2026 não
                        # se repetiu medido de fora.
                        seg = lambda k: (parte.get(k) or 0) / 1e9  # noqa: E731
                        if seg('total_duration') > 3:
                            log.info('ollama %s: carregar %.1fs, ler o pedido %.1fs (%s tokens), escrever %.1fs',
                                     modelo, seg('load_duration'), seg('prompt_eval_duration'),
                                     parte.get('prompt_eval_count'), seg('eval_duration'))
                        break
                await r.aclose()
                if not chamadas:
                    if not falou:
                        # Pensou e não escreveu nada (visto com o qwen3:8b e a tela,
                        # 19/11/2026): a resposta não pode sair em branco.
                        yield 'Não consegui responder isso agora. Pode pedir de novo, de outro jeito?'
                    return
                if rodada == RODADAS_MAX:
                    yield '\n\nParei de procurar: foram muitas tentativas seguidas sem chegar numa resposta.'
                    return
                from . import pc
                mensagens_ollama.append({'role': 'assistant', 'content': dito, 'tool_calls': chamadas})
                for c in chamadas:
                    f = c.get('function') or {}
                    nome, argumentos = f.get('name', ''), f.get('arguments') or {}
                    if o_corpo is not None:
                        # O corpo marca a etapa e mostra o cartão, quando pede.
                        saida = await o_corpo.rodar(nome, argumentos if isinstance(argumentos, dict) else {})
                    else:
                        saida, ok = await asyncio.to_thread(pc.rodar, nome, argumentos, conversa)
                        etapas.marcar('ferramenta', ferramenta=nome, alvo=pc.alvo(argumentos), ok=ok)
                    mensagens_ollama.append({'role': 'tool', 'content': saida, 'tool_name': nome})
                if o_corpo is not None and o_corpo.kit_mudou:  # pediu as outras ferramentas (o kit da voz)
                    o_corpo.kit_mudou = False
                    corpo['tools'] = await o_corpo.especificacoes()
                try:
                    r = await abrir()
                except (OllamaIndisponivel, ModeloInexistente):
                    # Caiu entre uma ferramenta e a resposta (visto em 20/11/2026,
                    # depois de ler o arquivo): a resposta não pode sair em branco.
                    if not falou:
                        yield CAIU_NO_MEIO
                    return
        except httpx.HTTPError:
            if not falou:
                yield CAIU_NO_MEIO
        finally:
            await r.aclose()
            await cliente.aclose()

    return pedacos()


CAIU_NO_MEIO = 'O modelo local parou no meio da resposta (a conexão com o Ollama caiu). Pode pedir de novo?'

# O tamanho do contexto (num_ctx) de toda conversa, título e aprendizado. As
# ferramentas do corpo sozinhas já são ~2.600 tokens: no padrão do Ollama
# (4.096) uma página lida pelo WebFetch empurrava a pergunta pra fora (medido
# em 20/11/2026: o qwen3:8b resumia a página e esquecia o que o Matheus
# perguntou). O MESMO em todas as chamadas: trocar o tamanho recarrega o
# modelo, e cada troca custou 3,5 a 6 s medidos — a resposta com 8.192 e o
# aprendizado logo depois no padrão recarregariam duas vezes por mensagem.
# Custa ~1,1 GB a mais de placa no qwen3:8b (cabe nos 8 GB).
CONTEXTO = 8192

# Quanto o modelo fica na GPU depois de usado pela voz: o padrão do Ollama são
# 5 minutos, e a segunda pergunta de uma conversa falada costuma vir depois.
FICA_NA_VOZ = '15m'


async def aquecer(modelo: str, transporte: httpx.AsyncBaseTransport | None = None) -> None:
    """Carrega o modelo na GPU sem perguntar nada (um /api/chat sem mensagens).
    Erro aqui não importa: é só pra adiantar."""
    try:
        async with httpx.AsyncClient(base_url=OLLAMA, timeout=TIMEOUT_CONVERSA, transport=transporte or _Guardado()) as c:
            await c.post('/api/chat', json={'model': modelo, 'messages': [], 'keep_alive': FICA_NA_VOZ,
                                            'options': {'num_ctx': CONTEXTO}})
    except httpx.HTTPError:
        pass


async def _perguntar(
    modelo: str,
    instrucao: str,
    texto: str,
    formato: dict | None,
    transporte: httpx.AsyncBaseTransport | None,
    pensar: bool | None = None,
) -> str:
    """Uma pergunta só, sem streaming. Temperatura 0: extração e resumo não são
    lugar de criatividade — a mesma conversa tem que dar o mesmo resultado.

    `pensar=False` desliga o raciocínio dos modelos que pensam (qwen3): pra uma
    tarefa curta ele só custa tempo — o título levava de 5 a 22 s com ele e
    0,2 a 0,4 s sem (medido). Nos que não pensam, não muda nada."""
    corpo = {
        'model': modelo,
        'stream': False,
        'options': {'temperature': 0, 'num_ctx': CONTEXTO},
        'messages': [{'role': 'system', 'content': instrucao}, {'role': 'user', 'content': texto}],
    }
    if pensar is not None:
        corpo['think'] = pensar
    # O título e o aprendizado usam o mesmo modelo da conversa: sem isto, eles
    # devolviam o prazo dele pro padrão do Ollama (5 min), e a próxima pergunta
    # pela voz esperava o modelo subir de novo (9,4 s medidos no app).
    corpo['keep_alive'] = FICA_NA_VOZ
    if formato:
        corpo['format'] = formato
    try:
        async with httpx.AsyncClient(base_url=OLLAMA, timeout=TIMEOUT_CONVERSA, transport=transporte or _Guardado()) as c:
            r = await c.post('/api/chat', json=corpo)
    except httpx.HTTPError as e:
        raise OllamaIndisponivel() from e
    if r.status_code == 404:
        raise ModeloInexistente()
    if not r.is_success:
        raise OllamaIndisponivel()
    dados = r.json()
    consumo.anotar('local', modelo, dados.get('prompt_eval_count'), dados.get('eval_count'))
    return dados['message']['content']


async def responder_json(
    modelo: str,
    instrucao: str,
    texto: str,
    esquema: dict,
    transporte: httpx.AsyncBaseTransport | None = None,
) -> dict:
    """Resposta presa a um JSON Schema. `format` com esquema obriga o Ollama a
    gerar JSON válido nesse formato — sem isso um modelo pequeno devolve
    "Claro! Aqui está o JSON:" antes do JSON."""
    return json.loads(await _perguntar(modelo, instrucao, texto, esquema, transporte))


async def responder_texto(
    modelo: str,
    instrucao: str,
    texto: str,
    transporte: httpx.AsyncBaseTransport | None = None,
    pensar: bool | None = None,
) -> str:
    return await _perguntar(modelo, instrucao, texto, None, transporte, pensar)


async def ler_imagem(
    modelo: str,
    imagem: bytes | list[bytes],
    instrucao: str,
    transporte: httpx.AsyncBaseTransport | None = None,
    prever: int = 4096,
) -> tuple[str, bool]:
    """(texto, cortado) de um modelo de visão. `cortado` = bateu no limite de
    saída, que num OCR quer dizer repetição: nenhuma página tem 4096 tokens.
    `imagem`: uma ou várias (a memória da tela, visao.py); `prever`: a saída máxima.

    Sem raciocínio (o qwen3.5 pensa por padrão, e transcrever não precisa) e
    com 8192 de contexto: uma página A4 a 150 dpi já é mais de mil tokens de
    imagem, e o padrão do Ollama cortaria a resposta de uma página cheia."""
    corpo = {
        'model': modelo,
        'stream': False,
        'think': False,
        'options': {'temperature': 0, 'num_ctx': 8192, 'num_predict': prever},
        'messages': [{'role': 'user', 'content': instrucao, 'images': [
            base64.b64encode(i).decode() for i in (imagem if isinstance(imagem, list) else [imagem])]}],
    }
    try:
        async with httpx.AsyncClient(base_url=OLLAMA, timeout=TIMEOUT_CONVERSA, transport=transporte or _Guardado()) as c:
            r = await c.post('/api/chat', json=corpo)
            if r.status_code == 400 and 'think' in r.text:
                # Modelo de visão que não pensa (gemma3) recusa o `think`.
                del corpo['think']
                r = await c.post('/api/chat', json=corpo)
    except httpx.HTTPError as e:
        raise OllamaIndisponivel() from e
    if r.status_code == 404:
        raise ModeloInexistente()
    if not r.is_success:
        raise OllamaIndisponivel()
    dados = r.json()
    consumo.anotar('local', modelo, dados.get('prompt_eval_count'), dados.get('eval_count'))
    return dados['message']['content'], dados.get('done_reason') == 'length'


async def embeddings(
    modelo: str,
    textos: list[str],
    transporte: httpx.AsyncBaseTransport | None = None,
) -> list[list[float]]:
    """Um vetor por texto, na mesma ordem (/api/embed aceita a lista inteira)."""
    try:
        async with httpx.AsyncClient(base_url=OLLAMA, timeout=TIMEOUT_CONVERSA, transport=transporte or _Guardado()) as c:
            r = await c.post('/api/embed', json={'model': modelo, 'input': textos})
    except httpx.HTTPError as e:
        raise OllamaIndisponivel() from e
    if r.status_code == 404:
        raise ModeloInexistente()
    if not r.is_success:
        raise OllamaIndisponivel()
    return r.json()['embeddings']
