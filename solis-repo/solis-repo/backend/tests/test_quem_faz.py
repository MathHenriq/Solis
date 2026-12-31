"""Quem faz cada tarefa agendada (31/12/2026, pedido do Matheus): o cérebro e o modelo, na tela e pela conversa. E o
pedido privado, que fica no PC seja quem for o escolhido."""
import asyncio
import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import agendadas, agente, apis, banco, catalogo, cerebros, corpo, main, ollama, roteador

BASE = {'nome': 'Notícias', 'pedido': 'Resuma as notícias', 'frequencia': 'diaria', 'hora': '08:00'}
OPENROUTER = [
    {'id': 'openrouter/auto', 'created': 9, 'pricing': {'prompt': '-1', 'completion': '-1'}, 'supported_parameters': ['tools']},
    {'id': 'meta/llama:free', 'created': 5, 'pricing': {'prompt': '0', 'completion': '0'}, 'supported_parameters': ['tools']},
    {'id': 'openai/gpt-oss-120b:free', 'created': 2, 'pricing': {'prompt': '0', 'completion': '0'}, 'supported_parameters': ['tools']},
    {'id': 'velho/pago', 'created': 1, 'pricing': {'prompt': '0.000001', 'completion': '0.000002'}, 'supported_parameters': ['tools']},
    {'id': 'novo/pago', 'created': 8, 'pricing': {'prompt': '0.0000025', 'completion': '0.00001'}, 'supported_parameters': ['tools']},
    {'id': 'so/conversa', 'created': 7, 'pricing': {'prompt': '0', 'completion': '0'}, 'supported_parameters': ['temperature']},
]


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    monkeypatch.setattr(catalogo, '_guardado', {})
    monkeypatch.setattr(cerebros, '_fora_ate', {})
    monkeypatch.setattr(main, '_ultimo_modelo', None)


@pytest.fixture
def ligados(monkeypatch):
    quais = {'claude', 'codex', 'groq', 'openrouter'}
    monkeypatch.setattr(cerebros, 'instalado', lambda n: n in quais)
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'claude', 'openrouter', 'codex', 'local'])
    return quais


@pytest.fixture
def pedido(monkeypatch, ligados):
    """O que chega no roteador, e quem responde (o primeiro da ordem, ou `responde`)."""
    visto = {}

    async def responder(ordem, modelo, *_, modelos=None, **__):
        visto.update(ordem=ordem, local=modelo, modelos=modelos)

        async def fluxo():
            yield 'Pronto.'
        return fluxo(), visto.get('responde') or ordem[0]

    async def nada(*_, **__):
        return None
    monkeypatch.setattr(roteador, 'responder', responder)
    monkeypatch.setattr(main, '_depois', nada)
    return visto


def _rodar(**extra):
    r = TestClient(main.app).post('/agendadas', json={**BASE, **extra})
    assert r.status_code == 200, r.text
    a = banco.agendada(r.json()['id'])
    asyncio.run(main._executar_agendada(a, main._conversa_da_agendada(a)))
    return next(x for x in TestClient(main.app).get('/agendadas').json()['agendadas'] if x['id'] == a['id'])


# --- a ordem -----------------------------------------------------------------

def test_sem_escolha_segue_o_claude_primeiro(pedido):
    a = _rodar()
    assert pedido['ordem'] == ['claude', 'groq', 'openrouter', 'codex', 'local'] and pedido['modelos'] is None
    assert (a['cerebro'], a['escolha'], a['fez']) == (None, None, 'Claude')


def test_um_gratis_deixa_o_claude_e_o_codex_por_ultimo(pedido):
    """Escolheu um simples pra não gastar a cota: a reserva também não gasta."""
    a = _rodar(cerebro='openrouter', modelo='meta/llama:free')
    assert pedido['ordem'] == ['openrouter', 'groq', 'local', 'claude', 'codex']
    assert pedido['modelos'] == {'openrouter': 'meta/llama:free'}
    assert a['escolha'] == 'OpenRouter (meta/llama:free)'


def test_o_gpt_tem_o_claude_de_reserva(pedido):
    _rodar(cerebro='codex')
    assert pedido['ordem'] == ['codex', 'claude', 'groq', 'openrouter', 'local'] and pedido['modelos'] is None


def test_o_modelo_do_pc_nao_muda_o_de_sempre(pedido):
    banco.guardar_ajuste('modelo_local', 'qwen3:8b')
    _rodar(cerebro='local', modelo='llama3.2:3b')
    assert (pedido['ordem'][0], pedido['local'], pedido['modelos']) == ('local', 'llama3.2:3b', None)
    assert banco.ajuste('modelo_local') == 'qwen3:8b'


def test_o_escolhido_fora_do_ar_nao_perde_a_tarefa(pedido, sem_aviso_de_verdade):
    cerebros.pausar('claude', time.time() + 3600, 'a cota acabou')
    a = _rodar(cerebro='claude', modelo='opus')
    assert pedido['ordem'] == ['groq', 'openrouter', 'codex', 'local']
    assert a['fez'] == 'Groq' and a['escolha'] == 'Claude (Opus)'
    assert sem_aviso_de_verdade[-1]['texto'] == '(feita com Groq: Claude não respondeu) Pronto.'


def test_no_limite_do_minuto_espera_por_ele(pedido):
    cerebros.pausar('groq', time.time() + 20, 'o limite')
    _rodar(cerebro='groq')
    assert pedido['ordem'][0] == 'groq'  # o roteador espera os segundos que faltam


def test_a_tarefa_do_agente_leva_a_escolha(pedido):
    ag = banco.criar_agente('Zeca', 'Cozinheiro', 'Você cozinha.', 'claude')
    a = TestClient(main.app).post('/agendadas', json={**BASE, 'agente': ag['id'], 'cerebro': 'groq', 'modelo': 'openai/gpt-oss-20b'}).json()

    async def rodar():
        await main._agendada_do_agente(banco.agendada(a['id']), ag)
        while main.agentes._tarefas:
            await asyncio.gather(*main.agentes._tarefas)
    asyncio.run(rodar())
    assert pedido['ordem'][0] == 'groq' and pedido['modelos'] == {'groq': 'openai/gpt-oss-20b'}


# --- o privado ---------------------------------------------------------------

def test_o_pedido_privado_fica_no_pc_seja_quem_for(pedido):
    """Até 31/12/2026, "isso é privado" numa tarefa agendada ia pro Claude, e num agente, pro cérebro preferido dele."""
    privado = 'isso é privado: resuma o meu exame'
    for escolha in ({}, {'cerebro': 'groq'}, {'cerebro': 'claude', 'modelo': 'opus'}):
        _rodar(pedido=privado, **escolha)
        assert pedido['ordem'] == ['local'], escolha
    ag = banco.criar_agente('Zeca', 'Cozinheiro', 'Você cozinha.', 'groq')

    async def pedir(**k):
        async for _ in (await main.enviar(banco.nova_conversa(), main.Envio(**k))).body_iterator:
            pass
        return pedido['ordem']
    assert asyncio.run(pedir(texto=privado, agente=ag['id'])) == ['local']
    # O botão Pesquisa também: com as palavras, e com o cadeado.
    assert asyncio.run(pedir(texto=privado, pesquisa=True)) == ['local']
    assert asyncio.run(pedir(texto='me explica este exame', pesquisa=True, privada=True)) == ['local']
    assert asyncio.run(pedir(texto='me explica este exame', pesquisa=True))[0] == 'claude'


# --- a tela ------------------------------------------------------------------

def test_a_escolha_muda_sem_mexer_no_resto(ligados):
    cli = TestClient(main.app)
    a = cli.post('/agendadas', json={**BASE, 'cerebro': 'groq', 'modelo': 'openai/gpt-oss-20b'}).json()
    assert a['escolha'] == 'Groq (gpt-oss-20b)'
    # O liga e desliga manda a tarefa sem a escolha: ela fica.
    assert cli.put(f'/agendadas/{a["id"]}', json={**BASE, 'ativa': False}).json()['cerebro'] == 'groq'
    solta = cli.put(f'/agendadas/{a["id"]}', json={**BASE, 'cerebro': None, 'modelo': 'sobrou'}).json()
    assert (solta['cerebro'], solta['modelo'], solta['escolha']) == (None, None, None)
    assert cli.post('/agendadas', json={**BASE, 'cerebro': 'jarvis'}).status_code == 404
    # O nome do modelo vai num comando: nada de aspas, espaço ou "&".
    for ruim in ('gpt & calc', '-m', 'a"b', 'x|y'):
        assert cli.post('/agendadas', json={**BASE, 'cerebro': 'codex', 'modelo': ruim}).status_code == 400


def test_os_modelos_de_cada_um(ligados, monkeypatch):
    cli = TestClient(main.app)

    async def itens(nome, transporte=None):
        return {'openrouter': OPENROUTER, 'groq': [{'id': i} for i in ('whisper-large-v3', 'qwen/qwen3.8-27b', 'openai/gpt-oss-20b', 'openai/gpt-oss-120b')]}[nome]
    monkeypatch.setattr(apis, 'itens', itens)
    banco.guardar_ajuste('modelo:groq', 'openai/gpt-oss-120b')
    r = cli.get('/cerebros/groq/modelos').json()
    assert r['padrao'] == 'openai/gpt-oss-120b'
    assert [m['rotulo'] for m in r['modelos']] == ['gpt-oss-120b', 'gpt-oss-20b', 'qwen3.8-27b']
    # Na OpenRouter: os grátis antes, os pagos com o preço por milhão; fora o roteador e o que não usa ferramenta.
    r = cli.get('/cerebros/openrouter/modelos').json()['modelos']
    assert [m['id'] for m in r] == ['openai/gpt-oss-120b:free', 'meta/llama:free', 'novo/pago', 'velho/pago']
    assert r[2]['preco'] == {'entrada': 2.5, 'saida': 10.0} and r[0]['preco'] == {'entrada': 0.0, 'saida': 0.0}
    assert [m['id'] for m in cli.get('/cerebros/claude/modelos').json()['modelos']] == list(agente.MODELOS)
    assert cli.get('/cerebros/jarvis/modelos').status_code == 404


def test_sem_internet_valem_os_que_ele_ja_conhece(ligados, monkeypatch):
    async def fora(*_, **__):
        raise apis.ProvedorFora('ConnectError')
    monkeypatch.setattr(apis, 'itens', fora)
    banco.guardar_ajuste('modelos:groq', ['openai/gpt-oss-120b'])
    assert asyncio.run(catalogo.de('groq')) == [{'id': 'openai/gpt-oss-120b', 'rotulo': 'gpt-oss-120b'}]
    assert catalogo._guardado == {}  # pergunta de novo da próxima vez


@pytest.mark.parametrize('saida, espera', [
    ('{"models": [{"slug": "gpt-5.6", "display_name": "GPT-5.6"}, {"slug": "velho", "visibility": "hide"}]}', [{'id': 'gpt-5.6', 'rotulo': 'GPT-5.6'}]),
    ('["gpt-5.6", "nome ruim"]', [{'id': 'gpt-5.6', 'rotulo': 'gpt-5.6'}]),
    ('error: unknown command', []), ('{"models": 3}', []), ('7', []),
])
def test_os_modelos_do_codex_lidos_com_defesa(saida, espera, monkeypatch):
    monkeypatch.setattr(cerebros, '_comando', lambda *a: ['x'])
    monkeypatch.setattr(catalogo.subprocess, 'run', lambda *a, **k: type('R', (), {'stdout': saida.encode()})())
    assert catalogo._do_codex() == espera


# --- pela conversa -----------------------------------------------------------

def test_pela_conversa(ligados, monkeypatch):
    async def itens(nome, transporte=None):
        return OPENROUTER if nome == 'openrouter' else [{'id': 'openai/gpt-oss-20b'}, {'id': 'openai/gpt-oss-120b'}]
    monkeypatch.setattr(apis, 'itens', itens)
    pede = lambda **k: asyncio.run(corpo._agendar_tarefa({**BASE, **k}))  # noqa: E731
    ultima = lambda: max(banco.agendadas(), key=lambda a: a['id'])  # noqa: E731
    assert 'com Groq (gpt-oss-20b), todo dia' in pede(cerebro='Grok', modelo='gpt oss 20b')
    assert (ultima()['cerebro'], ultima()['modelo']) == ('groq', 'openai/gpt-oss-20b')
    assert 'com Codex,' in pede(cerebro='o GPT') and ultima()['cerebro'] == 'codex'
    assert 'com Claude (Haiku)' in pede(cerebro='claude', modelo='haiku')
    pede()
    assert ultima()['cerebro'] is None
    antes = len(banco.agendadas())
    # Um pago, só na tela, onde o preço aparece.
    assert 'é pago' in pede(cerebro='open router', modelo='novo/pago')
    assert 'gpt-oss-20b' in pede(cerebro='groq', modelo='gemma')      # diz os que há
    assert 'não está ligado' in pede(cerebro='mistral')
    assert 'não há o cérebro' in pede(cerebro='jarvis')
    assert 'de qual cérebro' in pede(modelo='haiku')
    assert len(banco.agendadas()) == antes


def test_o_cartao_mostra_quem_vai_fazer():
    marcados = []

    def por(tipo, valor=None):
        marcados.append(valor)
        asyncio.get_running_loop().call_soon(agente.responder_aprovacao, valor[1]['id'], False)
    pytest.importorskip('claude_agent_sdk')
    asyncio.run(agente._decidir('mcp__solis__agendar_tarefa', {**BASE, 'cerebro': 'groq', 'modelo': 'gpt-oss-20b'}, por))
    assert marcados[0][1]['entrada'] == 'Cérebro: groq\nModelo: gpt-oss-20b\n\nResuma as notícias'


# --- o modelo chega em cada um -----------------------------------------------

def test_o_modelo_vai_no_pedido_do_servico(monkeypatch):
    pedidos = []

    def rota(req):
        pedidos.append(json.loads(req.content)['model'])
        return httpx.Response(402, json={'error': 'sem crédito'}) if len(pedidos) > 1 else httpx.Response(
            200, text='data: {"choices":[{"delta":{"content":"Oi"}}]}\n\ndata: [DONE]\n\n', headers={'content-type': 'text/event-stream'})
    monkeypatch.setattr(apis, '_chave_de', lambda nome: 'k')
    monkeypatch.setattr(apis.conexoes, 'cliente', lambda nome: httpx.AsyncClient(transport=httpx.MockTransport(rota)))
    banco.guardar_ajuste('modelo:openrouter', 'openai/gpt-oss-120b:free')

    async def pedir():
        return [p async for p in await cerebros.abrir('openrouter', 's', 'p', modelo='novo/pago')]
    assert asyncio.run(pedir()) == ['Oi'] and pedidos == ['novo/pago']
    # Sem crédito pra um pago: o cérebro segue valendo com o grátis de sempre.
    with pytest.raises(cerebros.CerebroFalhou, match='402'):
        asyncio.run(pedir())
    assert cerebros.pausa('openrouter') is None


def test_o_modelo_vai_no_codex_e_no_claude(monkeypatch):
    comandos, pedidos = [], []
    monkeypatch.setattr(cerebros.shutil, 'which', lambda n: f'/x/{n}')

    async def linhas(comando, *_):
        comandos.append(comando)
        yield json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': 'ok'}})
    monkeypatch.setattr(cerebros, '_linhas', linhas)

    async def claude(sistema, prompt, etapas, **extra):
        pedidos.append(extra.get('modelo'))
        yield 'ok'
    monkeypatch.setattr(agente, 'claude', claude)

    async def pedir(nome, **k):
        return [p async for p in await cerebros.abrir(nome, 's', 'p', **k)]
    asyncio.run(pedir('codex', modelo='gpt-5.6'))
    asyncio.run(pedir('codex'))
    assert comandos[0][comandos[0].index('-m') + 1] == 'gpt-5.6' and '-m' not in comandos[1]
    asyncio.run(pedir('claude', modelo='haiku', sessao={'conversa': banco.nova_conversa()}))
    asyncio.run(pedir('claude'))
    assert pedidos == ['haiku', None]


def test_o_roteador_so_troca_o_modelo_de_quem_foi_escolhido(monkeypatch, ligados):
    vistos = []

    async def abrir(nome, *_, modelo=None, corpo=None, **__):
        vistos.append((nome, modelo, corpo.modelo if corpo is not None else None))
        raise cerebros.CerebroFalhou('fora')
    monkeypatch.setattr(cerebros, 'abrir', abrir)

    async def sem_ollama(*_, **__):
        raise ollama.OllamaIndisponivel()
    monkeypatch.setattr(ollama, 'conversar', sem_ollama)
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'marca dentista sexta às 15h')
    with pytest.raises(roteador.NinguemRespondeu):
        asyncio.run(roteador.responder(['groq', 'claude'], '', c, banco.mensagens(c), [], [], None, 'marca dentista sexta às 15h',
                                       modelos={'groq': 'openai/gpt-oss-20b'}))
    # O ajudante que o cérebro chama também roda no escolhido (corpo.modelo).
    assert vistos == [('groq', 'openai/gpt-oss-20b', 'openai/gpt-oss-20b'), ('claude', None, None)]


def test_descrever_a_escolha():
    assert agendadas.escolha_em_texto(None, None) == ''
    assert agendadas.escolha_em_texto('local', 'qwen3:8b') == 'Modelo local (qwen3:8b)'
