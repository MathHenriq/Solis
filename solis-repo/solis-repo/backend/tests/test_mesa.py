"""O Conselho e a Arena (solis/mesa.py), com IAs de mentira."""
import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from solis import avisos, banco, cerebros, consumo, corpo, main, mesa, olhos, roteador

SINTESE = {'convergem': ['usar SQLite'], 'ideias': [{'de': 'Proposta B', 'texto': 'backup diário'}], 'divergencias': ['quando migrar'],
           'riscos': ['crescer'], 'recomendacao': 'Fique no SQLite.', 'decisao_dele': ''}


@pytest.fixture
def ias(monkeypatch):
    """Cada IA responde pelo tipo do pedido; `fala[nome]` troca a resposta dela."""
    vistos, fala = [], {}
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'gemini', 'claude', 'local'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda n: True)

    async def perguntar(nome, sistema, prompt):
        vistos.append((nome, prompt))
        await asyncio.sleep(0.01)
        consumo.anotar(nome, 'm', 100, 50)
        if nome in fala:
            r = fala[nome](prompt)
            if isinstance(r, Exception):
                raise r
            if r is not None:
                return r
        if 'Responda só com um JSON' in prompt:
            return '```json\n' + json.dumps(SINTESE) + '\n```'
        if 'VEREDITO' in prompt:
            return f'Revista de {nome}.\n\n**VEREDITO: CONCORDO**'
        return f'Proposta de {nome}.'
    monkeypatch.setattr(mesa, 'perguntar', perguntar)

    async def mostrar(*a, **_):
        vistos.append(('aviso', a[0]))
        return True
    monkeypatch.setattr(avisos, 'mostrar', mostrar)
    return type('I', (), {'vistos': vistos, 'fala': fala})


def rodar(tipo, pedido='Qual banco usar?', **k):
    async def tudo():
        m = mesa.abrir(tipo, pedido, **k)
        t = mesa._rodando[m['id']]
        await t
        return banco.mesa(m['id'])
    return asyncio.run(tudo())


def test_o_conselho_propoe_critica_e_resume(ias):
    m = rodar('conselho', rodadas=2)
    d = m['dados']
    assert m['estado'] == 'feito' and d['consenso'] == 'consenso' and len(d['rodadas']) == 2  # concordaram: não gasta a segunda
    assert [f['letra'] for f in d['rodadas'][0]] == ['A', 'B', 'C'] and d['rodadas'][1][0]['texto'] == 'Revista de groq.'
    assert d['sintese']['recomendacao'] == 'Fique no SQLite.' and d['sintese']['ideias'] == [{'de': 'B', 'texto': 'backup diário'}]
    propor, criticar = [p for n, p in ias.vistos if n == 'gemini'][:2]
    assert 'Proposta de' not in propor  # a primeira é sozinha
    assert 'A sua é a Proposta B' in criticar and 'Proposta de groq.' in criticar and 'groq' not in criticar.replace('Proposta de groq.', '')
    assert ('aviso', 'O Conselho terminou') in ias.vistos
    assert {l['funcao'] for l in banco.consumo_desde('2000')} == {'conselho'}


def test_sem_acordo_vai_ate_o_limite_e_diz(ias):
    ias.fala['claude'] = lambda p: 'Não.\nVEREDITO: DISCORDO' if 'VEREDITO' in p else None
    d = rodar('conselho', rodadas=2)['dados']
    assert len(d['rodadas']) == 3 and d['consenso'] == 'nenhum'


def test_quem_cai_no_meio_fica_com_a_proposta_dele(ias):
    ias.fala['gemini'] = lambda p: cerebros.CerebroFalhou('a cota acabou') if 'VEREDITO' in p else None
    d = rodar('conselho')['dados']
    assert d['quem'][1]['fora'] == 'a cota acabou' and d['sintese']
    assert 'Proposta de gemini.' in [p for n, p in ias.vistos if 'só com um JSON' in p][0]


def test_no_limite_do_minuto_espera_e_fala(ias, monkeypatch):
    """31/12/2026: a Groq grátis dá 8.000 tokens por minuto, e a segunda rodada batia nele: ela saía da mesa."""
    import time
    from solis import apis
    pausas, vezes = {}, []

    def no_limite(prompt):
        vezes.append(1)
        if len(vezes) == 2:
            pausas['groq'] = {'ate': time.time() + .1}
            return apis.Limite('o limite grátis acabou', pausas['groq']['ate'])
    ias.fala['groq'] = no_limite
    monkeypatch.setattr(roteador, 'com_corpo', lambda n: n == 'groq')
    monkeypatch.setattr(cerebros, 'pausa', lambda n: pausas.get(n))
    d = rodar('conselho', rodadas=1)['dados']
    assert not any(x.get('fora') for x in d['quem']) and [f['letra'] for f in d['rodadas'][1]] == ['A', 'B', 'C']
    # Sozinha e no limite, a pergunta solta também espera.
    vezes.clear(); vezes.append(1)
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq'])
    assert asyncio.run(mesa.alguem('mundo', 's', 'p')) == ('Proposta de groq.', 'groq')


def test_ninguem_responde(ias):
    for n in ('groq', 'gemini', 'claude'):
        ias.fala[n] = lambda p: cerebros.CerebroFalhou('fora')
    m = rodar('conselho')
    assert m['estado'] == 'falhou' and 'nenhuma IA respondeu' in m['dados']['motivo']


def test_sintese_sem_json_ainda_aparece(ias):
    for n in ('groq', 'gemini', 'claude'):
        ias.fala[n] = lambda p: 'Em resumo: SQLite.' if 'só com um JSON' in p else None
    assert rodar('conselho')['dados']['sintese']['recomendacao'] == 'Em resumo: SQLite.'


def test_precisa_de_duas(ias, monkeypatch):
    monkeypatch.setattr(roteador, '_ordem', lambda: ['local'])
    with pytest.raises(mesa.Nao):
        mesa.abrir('conselho', 'x')


def test_o_plano_sai_so_do_que_ele_marcou(ias):
    m = rodar('conselho')
    ias.fala['groq'] = lambda p: 'O plano.' if 'a pessoa escolheu isto' in p else None
    r = asyncio.run(mesa.plano(m['id'], ['backup diário'], 'sem gastar'))
    assert r['dados']['plano']['texto'] == 'O plano.'
    p = ias.vistos[-1][1]
    assert '- backup diário' in p and 'sem gastar' in p and 'usar SQLite' not in p
    with pytest.raises(mesa.Nao):
        asyncio.run(mesa.plano(m['id'], []))


def test_a_arena_e_as_cegas_ate_o_voto(ias):
    m = rodar('arena', quem=['groq', 'gemini'])
    antes = json.dumps(mesa.na_tela(m)['dados']['quem'])
    assert 'segundos' not in antes and '"nome"' not in antes  # o tempo também entrega quem é
    dono = {x['letra']: x['nome'] for x in m['dados']['quem']}
    r = mesa.votar(m['id'], 'A')
    assert r['dados']['quem'][0]['nome'] == dono['A'] and r['dados']['quem'][0]['saida'] == 50
    with pytest.raises(mesa.Nao):
        mesa.votar(m['id'], 'B')


def test_a_letra_nao_diz_quem_e(ias):
    primeiros = {rodar('arena', quem=['groq', 'gemini'])['dados']['quem'][0]['nome'] for _ in range(20)}
    assert primeiros == {'groq', 'gemini'}


def test_o_placar_so_da_taxa_com_votos_que_chegam(ias):
    for _ in range(5):
        m = rodar('arena', quem=['groq', 'gemini'])
        assert all(p['taxa'] is None for p in mesa.placar())
        mesa.votar(m['id'], next(x['letra'] for x in m['dados']['quem'] if x['nome'] == 'gemini'))
    p = mesa.placar()
    assert (p[0]['nome'], p[0]['taxa'], p[1]['taxa'], p[0]['tokens']) == ('gemini', 100, 0, 150)


def test_previsao_vira_a_medida_de_verdade(ias):
    assert mesa.previsao('conselho', 3, 1, 0)['pedidos'] == 7
    for _ in range(3):
        rodar('arena', quem=['groq', 'gemini'])
    assert mesa.previsao('arena', 3, 0, 0) == {'pedidos': 3, 'tokens': 450, 'base': 'as suas últimas mesas'}


def test_parar(ias):
    async def tudo():
        m = mesa.abrir('conselho', 'x')
        await asyncio.sleep(0.005)
        assert mesa.na_tela(banco.mesa(m['id']))['estado'] == 'rodando'
        t = mesa._rodando[m['id']]
        assert mesa.parar(m['id'])
        with pytest.raises(asyncio.CancelledError):
            await t
        return banco.mesa(m['id'])['estado']
    assert asyncio.run(tudo()) == 'parou'


def test_pela_conversa(ias):
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'reúne o conselho pra decidir o banco')
    ctx = olhos.Contexto(conversa=c)
    r = asyncio.run(mesa.ferramenta({'pergunta': 'Qual banco?'}, ctx))
    assert 'chegaram a um consenso' in r and '**Recomendação:** Fique no SQLite.' in r and '(Gemini)' in r
    nomes = {s['function']['name'] for s in asyncio.run(corpo.Corpo(c, navegar=False, cerebro='groq').especificacoes())}
    assert 'mcp__solis__reunir_conselho' in nomes
    banco.adicionar(c, 'pessoa', 'segredo', privada=True)
    assert 'na nuvem' in asyncio.run(mesa.ferramenta({'pergunta': 'x'}, ctx))


def test_as_rotas(ias):
    with TestClient(main.app) as cliente:
        m = cliente.post('/mesas', json={'tipo': 'arena', 'pedido': 'oi', 'quem': ['groq', 'gemini']}).json()
        for _ in range(100):
            l = cliente.get('/mesas?tipo=arena').json()
            if l['mesas'][0]['estado'] == 'feito':
                break
        assert cliente.post(f'/mesas/{m["id"]}/voto', json={'voto': 'empate'}).json()['dados']['quem'][0]['nome']
        assert cliente.get('/mesas/previsao?tipo=conselho').json()['pedidos'] == 7
        assert cliente.post('/mesas', json={'tipo': 'arena', 'pedido': ' '}).status_code == 400
        assert cliente.delete(f'/mesas/{m["id"]}').json() == {'ok': True}


def test_a_linha_do_claude_sem_ferramentas_conta_os_tokens(monkeypatch):
    async def linhas(*a, **k):
        for e in ({'type': 'message_start', 'message': {'model': 'claude-x', 'usage': {'input_tokens': 10, 'cache_read_input_tokens': 5}}},
                  {'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': 'oi'}},
                  {'type': 'message_delta', 'usage': {'output_tokens': 7}}, {'type': 'message_stop'}):
            yield json.dumps({'type': 'stream_event', 'event': e})
    monkeypatch.setattr(cerebros, '_linhas', linhas)
    monkeypatch.setattr(cerebros, '_comando', lambda *a: list(a))

    async def tudo():
        contas = []
        with consumo.como('arena', contar=contas):
            return ''.join([p async for p in cerebros.claude_sem_ferramentas('s', 'p')]), contas
    texto, contas = asyncio.run(tudo())
    assert texto == 'oi' and contas == [{'modelo': 'claude-x', 'entrada': 15, 'saida': 7, 'usd': None}]


def _so_a_groq(monkeypatch, perguntar):
    from solis import apis
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'local'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda n: True)
    banco.guardar_ajuste('modelos:groq', ['openai/gpt-oss-120b', 'openai/gpt-oss-20b'])
    banco.guardar_ajuste('modelo:groq', 'openai/gpt-oss-120b')
    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    return apis


def test_so_com_a_groq_sentam_os_modelos_dela(monkeypatch):
    """01/01/2027: com uma IA só ligada, a Arena e o Conselho não abriam."""
    async def perguntar(nome, sistema, prompt, modelo=None):
        consumo.anotar(nome, modelo, 100, 50)
        return f'Resposta do {modelo}.'
    _so_a_groq(monkeypatch, perguntar)
    assert [(c['nome'], c['rotulo']) for c in mesa.cadeiras()][:2] == [
        ('groq|openai/gpt-oss-120b', 'Groq · gpt-oss-120b'), ('groq|openai/gpt-oss-20b', 'Groq · gpt-oss-20b')]
    m = rodar('arena', quem=['groq|openai/gpt-oss-120b', 'groq|openai/gpt-oss-20b'])
    assert m['estado'] == 'feito' and {x['texto'] for x in m['dados']['quem']} == {
        'Resposta do openai/gpt-oss-120b.', 'Resposta do openai/gpt-oss-20b.'}
    assert 'gpt' not in json.dumps([{k: v for k, v in x.items() if k != 'texto'} for x in mesa.na_tela(m)['dados']['quem']])


def test_resposta_de_outro_modelo_nao_vale_na_mesa(monkeypatch):
    """No limite do minuto o serviço troca de modelo sozinho: na comparação, isso seria o mesmo modelo duas vezes."""
    import time
    vezes = []

    async def perguntar(nome, sistema, prompt, modelo=None):
        vezes.append(modelo)
        consumo.anotar(nome, 'openai/gpt-oss-20b' if vezes.count(modelo) == 1 else modelo, 100, 50)
        return 'ok'
    apis = _so_a_groq(monkeypatch, perguntar)
    monkeypatch.setitem(apis._lotados, ('groq', 'openai/gpt-oss-120b'), time.time() + .5)
    m = rodar('arena', quem=['groq|openai/gpt-oss-120b', 'groq|openai/gpt-oss-20b'])
    assert m['estado'] == 'feito' and vezes.count('openai/gpt-oss-120b') == 2
    monkeypatch.setitem(apis._lotados, ('groq', 'openai/gpt-oss-120b'), time.time() + 3000)
    vezes.clear()
    m = rodar('arena', quem=['groq|openai/gpt-oss-120b', 'groq|openai/gpt-oss-20b'])
    assert m['estado'] == 'falhou' and 'limite' in json.dumps(m['dados'], ensure_ascii=False)
