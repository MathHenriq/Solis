"""Conexões que ficam abertas com as APIs do caminho da voz (Groq e Fish) e com
as fontes do corpo (a busca, a ESPN, o clima).

Cada resposta abria uma conexão nova: DNS, TCP e TLS a cada pergunta. Medido
em 16/11/2026 daqui: a Groq em 0,24–0,46 s com conexão nova contra 0,20 s
reusada; a Fish em 0,29–0,64 s contra 0,17–0,35 s. Um cliente por API, que
guarda as conexões entre uma resposta e outra.

Na voz as perguntas vêm a minutos uma da outra, e o servidor do outro lado
fecha a conexão parada antes disso. Por isso aquecer(): quando a escuta ouve
"Solis", a conexão abre enquanto a pessoa ainda fala o pedido.

As fontes do corpo (01/12/2026, medido): abrir a conexão era quase todo o tempo
delas. As 4 agendas de um time na ESPN levavam 0,22 a 0,71 s em conexões novas e
0,03 a 0,04 s nas abertas; a busca do DuckDuckGo, até 0,3 s a mais. Aquecer só
quando a ferramenta é pedida não dá tempo (a ESPN e o clima levam 0,5 a 0,9 s pra
abrir, o Gemini decide em ~0,5 s): elas abrem também no "Solis", uma conexão por
pedido que a ferramenta faz ao mesmo tempo (as 4 agendas).

O cliente é do laço de eventos em que nasceu (o do servidor). Num laço novo
(os testes, um asyncio.run), nasce outro.
"""
import asyncio
import logging

import httpx

log = logging.getLogger('solis.conexoes')

# Quanto uma conexão parada fica guardada do nosso lado (o servidor pode fechar antes).
PARADA_S = 120.0

# Um pedido barato, sem chave e sem nada do Matheus, só pra abrir a conexão (com
# vários endereços, uma conexão por endereço, ao mesmo tempo). Todos deixam a
# conexão aberta (conferido em 01/12/2026: a raiz da ESPN responde 403 e fecha;
# o endereço da API, 404 e aberta).
_ESPN = 'https://site.api.espn.com/apis/site/v2/sports'
AQUECER: dict[str, str | tuple[str, ...]] = {
    'groq': 'https://api.groq.com/openai/v1/models',
    'fish': 'https://api.fish.audio/model?page_size=1',
    'busca': 'https://html.duckduckgo.com/html/',
    'dados': (_ESPN, _ESPN, _ESPN, _ESPN, 'https://geocoding-api.open-meteo.com/v1/search',
              'https://api.open-meteo.com/v1/forecast'),
}

_clientes: dict[str, tuple[asyncio.AbstractEventLoop, httpx.AsyncClient]] = {}
_aquecendo: set[asyncio.Task] = set()


def cliente(nome: str) -> httpx.AsyncClient:
    loop = asyncio.get_running_loop()
    atual = _clientes.get(nome)
    if atual and atual[0] is loop and not atual[1].is_closed:
        return atual[1]
    c = httpx.AsyncClient(limits=httpx.Limits(max_keepalive_connections=8, keepalive_expiry=PARADA_S))
    _clientes[nome] = (loop, c)
    return c


async def _abrir(nome: str) -> None:
    enderecos = AQUECER[nome]

    async def um(endereco: str) -> None:
        try:
            await cliente(nome).get(endereco, timeout=5.0)
        except httpx.HTTPError as e:
            log.info('a conexão com %s não aqueceu: %s', nome, type(e).__name__)
    await asyncio.gather(*(um(e) for e in ((enderecos,) if isinstance(enderecos, str) else enderecos)))


def aquecer(*nomes: str) -> None:
    """Abre (em segundo plano) a conexão com cada API, pra resposta não pagar o TLS."""
    for nome in nomes:
        if nome not in AQUECER:
            continue
        tarefa = asyncio.get_running_loop().create_task(_abrir(nome))
        _aquecendo.add(tarefa)
        tarefa.add_done_callback(_aquecendo.discard)
