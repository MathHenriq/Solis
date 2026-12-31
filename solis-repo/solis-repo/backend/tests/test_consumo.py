"""O consumo (solis/consumo.py): só o que o serviço contou, sem somar duas vezes."""
import asyncio
import json
import time
from types import SimpleNamespace

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import apis, banco, cerebros, cofre, consumo, main
from solis.etapas import MUDA


def linhas():
    return banco.consumo_desde('2000')


def chave(nome, modelo='m'):
    banco.guardar_ajuste(f'chave:{nome}', cofre.selar('k'))
    banco.guardar_ajuste(f'modelo:{nome}', modelo)


def responder(nome, rota, **como):
    async def ir():
        with consumo.como(**(como or {'funcao': 'conversa'})):
            return ''.join([p async for p in apis.responder(nome, 's', 'p', transporte=httpx.MockTransport(rota))])
    return asyncio.run(ir())


def sse(*eventos):
    return '\n\n'.join([f'data: {json.dumps(e)}' for e in eventos] + ['data: [DONE]']) + '\n\n'


OI = {'choices': [{'delta': {'content': 'oi'}}]}


def test_a_groq_conta_pelo_x_groq_e_os_limites_vem_dos_cabecalhos():
    chave('groq')
    corpos = []

    def rota(r):
        corpos.append(json.loads(r.content))
        return httpx.Response(200, headers={'x-ratelimit-limit-requests': '1000', 'x-ratelimit-remaining-requests': '990',
                                            'x-ratelimit-reset-requests': '2m', 'x-ratelimit-limit-tokens': '8000'},
                              text=sse(OI, {'choices': [], 'x_groq': {'usage': {'prompt_tokens': 30, 'completion_tokens': 5}}}))
    c = banco.nova_conversa()
    assert responder('groq', rota, funcao='voz', conversa=c) == 'oi'
    l, = linhas()
    assert (l['cerebro'], l['modelo'], l['funcao'], l['conversa'], l['entrada'], l['saida'], l['usd']) == \
        ('groq', 'm', 'voz', c, 30, 5, None)
    assert 'stream_options' not in corpos[0]  # a Groq manda sozinha
    r = consumo.relatorio()['limites'][0]
    assert (r['requests_remaining'], r['requests_limit'], r['requests_reset'], r['tokens_limit']) == (990, 1000, '2m', 8000)


def test_o_teto_de_tokens_do_dia_vem_da_recusa():
    """Os cabeçalhos dizem os pedidos do dia e os tokens do minuto; os tokens do dia, só a frase do 429 (31/12/2026)."""
    chave('groq')
    consumo.anotar('groq', 'm', 1500, 300)
    consumo.anotar('groq', 'outro', 9000, 0)

    def rota(r):
        return httpx.Response(429, headers={'x-ratelimit-limit-requests': '100', 'x-ratelimit-remaining-requests': '30', 'retry-after': '165'},
                              text='Rate limit reached for model `m` on tokens per day (TPD): Limit 200000, Used 199383, Requested 997. Please try again in 2m44s.')
    with pytest.raises(cerebros.CerebroFalhou):
        responder('groq', rota)
    l, = [x for x in consumo.relatorio()['limites'] if x['modelo'] == 'm']
    assert (l['requests_remaining'], l['dia_limit'], l['dia_usado']) == (30, 200000, 1800)


def test_quem_recusa_contar_responde_do_mesmo_jeito(monkeypatch):
    monkeypatch.setattr(apis, '_sem_uso', set())
    chave('gemini', 'gemini-3.0-flash')
    pedidos = []

    def rota(r):
        corpo = json.loads(r.content)
        pedidos.append('stream_options' in corpo)
        if 'stream_options' in corpo:
            return httpx.Response(400, text='Unknown name "stream_options"')
        return httpx.Response(200, text=sse(OI))
    assert responder('gemini', rota) == 'oi'
    assert pedidos == [True, False]
    l, = linhas()  # o pedido conta; os tokens ficam em branco, não em zero
    assert l['entrada'] is None and consumo.relatorio()['cerebros'][0]['sem_tokens'] == 1


def test_a_openrouter_diz_o_custo():
    chave('openrouter', 'x:free')
    responder('openrouter', lambda r: httpx.Response(200, text=sse(OI, {'choices': [], 'usage': {
        'prompt_tokens': 10, 'completion_tokens': 2, 'cost': 0.0005}})))
    assert linhas()[0]['usd'] == 0.0005


def claude(usd, entrada, saida, retomada, sessao='s1'):
    consumo.do_claude({'usd': usd, 'sessao': sessao, 'retomada': retomada,
                       'uso': {'input_tokens': 7, 'output_tokens': 3},
                       'modelos': {'opus': {'inputTokens': entrada, 'outputTokens': saida}}}, funcao='conversa')


def test_o_total_do_claude_e_da_sessao_e_nao_soma_duas_vezes():
    claude(0.10, 100, 10, False)
    claude(0.25, 300, 40, True)
    claude(0.30, 350, 45, True)
    assert [(l['entrada'], l['saida'], round(l['usd'], 2)) for l in linhas()] == [(100, 10, .10), (200, 30, .15), (50, 5, .05)]
    g, = consumo.relatorio()['cerebros']
    assert (g['entrada'], g['usd']) == (350, 0.30)


def test_sessao_de_antes_do_medidor_nao_joga_o_passado_todo_em_hoje():
    claude(9.0, 900000, 5000, True)
    assert [(l['entrada'], l['saida'], l['usd']) for l in linhas()] == [(7, 3, None)]
    claude(9.1, 900100, 5010, True)
    assert (linhas()[1]['entrada'], linhas()[1]['saida']) == (100, 10)


def test_a_contagem_que_recomeca_vale_como_nova():
    claude(1.0, 1000, 100, False)
    claude(0.1, 50, 5, True)
    assert linhas()[1]['entrada'] == 50


def test_medir_nunca_derruba_a_resposta(monkeypatch):
    monkeypatch.setattr(banco, 'anotar_consumo', lambda *a: 1 / 0)
    chave('groq')
    assert responder('groq', lambda r: httpx.Response(200, text=sse(OI))) == 'oi'


def test_o_aprendizado_conta_separado_na_mesma_conversa():
    c = banco.nova_conversa()

    @consumo.funcao('aprendizado')
    async def aprender():
        consumo.anotar('local', 'q', 1, 1)

    async def ir():
        with consumo.como('conversa', c):
            consumo.anotar('groq', 'm', 5, 5)
            await asyncio.create_task(aprender())
            consumo.anotar('groq', 'm', 5, 5)
    asyncio.run(ir())
    assert [(l['funcao'], l['conversa']) for l in linhas()] == [('conversa', c), ('aprendizado', c), ('conversa', c)]


def test_a_previsao_e_a_mediana_e_so_com_historico():
    a = banco.agentes()[0]['id']
    for n in (100, 120):
        consumo.anotar('groq', 'm', n, 0, funcao='agente', agente=a, conversa=banco.nova_conversa())
    assert consumo.previsao(a) is None
    consumo.anotar('groq', 'm', 9000, 0, funcao='agente', agente=a, conversa=banco.nova_conversa())
    assert consumo.previsao(a) == {'tokens': 120, 'de': 100, 'ate': 9000, 'vezes': 3}
    assert consumo.relatorio()['agentes'][0]['nome'] == banco.agentes()[0]['nome']


def test_a_cota_do_codex_sai_do_registro_dele(monkeypatch, tmp_path):
    monkeypatch.setenv('CODEX_HOME', str(tmp_path))
    assert consumo.cota_do_codex() is None
    pasta = tmp_path / 'sessions' / '2026' / '12'
    pasta.mkdir(parents=True)
    agora = time.time()
    evento = {'type': 'event_msg', 'payload': {'type': 'token_count', 'rate_limits': {
        'primary': {'used_percent': 41.6, 'window_minutes': 300, 'resets_at': agora + 3600},
        'secondary': {'used_percent': 90, 'window_minutes': 10080, 'resets_at': agora - 5}}}}
    (pasta / 'rollout.jsonl').write_text('lixo "rate_limits"\n' + json.dumps(evento) + '\n{"type":"outra"}\n')
    cinco, semana = consumo.cota_do_codex()['cotas']
    assert (cinco['rotulo'], cinco['usado'], bool(cinco['volta'])) == ('Janela de 5 horas', 42, True)
    assert (semana['rotulo'], semana['usado'], semana['volta']) == ('Semana', 0, None)  # já virou


def test_a_rota():
    consumo.anotar('groq', 'm', 10, 5, funcao='voz')
    r = TestClient(main.app).get('/consumo?dias=1').json()
    assert r['hoje'] == r['cerebros'] and r['funcoes'][0]['nome'] == 'voz' and len(r['por_dia']) == 1
