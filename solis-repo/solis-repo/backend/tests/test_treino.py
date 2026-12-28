"""O Ed por dentro (treino.py): ler o que ele diz, guardar selado e fazer as contas."""
import asyncio
import datetime as dt
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from solis import banco, corpo, main, mesa, notas, rapidas, treino

HOJE = date(2026, 12, 28)  # segunda


@pytest.mark.parametrize('frase, kg', [
    ('pesei 82,3', 82.3), ('Ed, pesei 82.3 hoje.', 82.3), ('me pesei hoje: 82', 82), ('tô pesando 82 quilos', 82), ('meu peso hoje é 81,5 kg', 81.5),
    ('estou com 83 kg', 83), ('pesei oitenta e dois e meio', 82.5), ('pesei 82 quilos e 300', 82.3), ('pesei 82 e meio', 82.5), ('me pesei e deu 82,3 kg', 82.3),
    ('quanto eu tô pesando?', None), ('pesei 200 g de frango', None), ('tô com 38 de febre', None), ('estou com 45 minutos', None),
    ('meu peso ideal é 75?', None), ('pesei 5 kg de batata', None), ('pesei 5', None), ('tô com 2 filhos', None), ('pesei muito a mão', None),
])
def test_o_peso_dito(frase, kg):
    r = treino.peso_dito(frase, HOJE)
    assert (r and r['kg']) == kg


def test_o_peso_de_ontem():
    assert treino.peso_dito('pesei 82 ontem', HOJE)['dia'] == '2026-12-27'


@pytest.mark.parametrize('linha, esperado', [
    ('supino reto 4x8-12 40kg 90s', ('supino reto', 4, '8-12', 40, 90, '')),
    ('- Agachamento livre: 3 x 10, 62,5 kg, descanso 2 min', ('Agachamento livre', 3, '10', 62.5, 120, '')),
    ('rosca 3x10/8/6 12kg', ('rosca', 3, '10/8/6', 12, None, '')),
    ('flexão 3x15 até a falha', ('flexão', 3, '15', None, None, 'até a falha')),
    ('leg press 4 séries de 12', ('leg press', 4, '12', None, None, '')),
    ('corrida 5 km 30 min', ('corrida', None, None, None, None, '5 km 30 min')),
    ('alongamento', ('alongamento', None, None, None, None, '')),
])
def test_a_linha_do_exercicio(linha, esperado):
    e = treino.exercicio(linha)
    assert (e['nome'], e['series'], e['reps'], e['kg'], e['descanso'], e['obs']) == esperado


def test_a_ida_e_volta_da_ficha():
    for linha in ('supino reto 4x8-12 40kg 90s', 'rosca 3x10/8/6 12,5kg', 'corrida 20 min'):
        assert treino.linha(treino.exercicio(linha)) == linha


def test_o_ritmo_e_a_media():
    pesos = [{'dia': (HOJE - timedelta(days=d)).isoformat(), 'kg': 80 + d / 7} for d in range(21, -1, -3)]
    assert treino.ritmo(pesos, HOJE) == -1.0
    assert treino.ritmo(pesos[-3:], HOJE) is None                    # pouco dado não vira ritmo
    assert treino.medias([{'dia': '2026-12-01', 'kg': 80}, {'dia': '2026-12-03', 'kg': 82}, {'dia': '2026-12-20', 'kg': 90}]) == [80, 81, 90]


def test_o_painel_soma_certo(monkeypatch):
    monkeypatch.setattr(treino, 'date', type('D', (date,), {'today': classmethod(lambda c: HOJE)}))
    treino.guardar_ficha('Treino A', 'supino 3x10 40kg\ncorrida 20 min', 'peito')
    treino.guardar_ficha('treino a', ['supino 4x10 40kg'])           # a de mesmo nome é trocada
    for dia, kg in (('2026-12-14', 40), ('2026-12-21', 42.5), ('2026-12-21', 45), ('2026-12-28', 45)):
        treino.treinar([{'nome': 'Supino', 'series': [{'reps': 10, 'kg': kg}, {'reps': 8, 'kg': '45' if dia[-2:] == '28' else None}]}], 'Treino A', dia)
    treino.comer('2 ovos', 150, 12)
    treino.comer('algo')
    treino.comer('ontem', 2000, 100, 'ontem')
    p = treino.painel(HOJE)
    assert [s['treinos'] for s in p['semanas']][-3:] == [1, 1, 1]     # dois treinos no mesmo dia: um dia
    assert [(c['dia'], c['kg']) for c in p['cargas'][0]['pontos']] == [('2026-12-14', 40), ('2026-12-21', 45), ('2026-12-28', 45)]
    assert len(p['fichas']) == 1 and p['fichas'][0]['exercicios'][0]['ultimo']['dia'] == '2026-12-28'
    assert p['comida']['total'] == {'dia': '2026-12-28', 'kcal': 150, 'proteina': 12, 'sem_numero': 1}
    assert p['comida']['media'] == {'kcal': 2000, 'proteina': 100, 'dias': 1}
    assert 'Carga em Supino: de 40 kg' in treino.em_texto(p)


def test_as_metas_so_mudam_no_que_ele_disse():
    asyncio.run(treino._feita(treino._definir_metas)({'peso': '78', 'treinos_por_semana': '4'}))
    r = asyncio.run(treino._feita(treino._definir_metas)({'proteina_por_dia': '150', 'peso': ''}))
    assert treino.metas() == {'peso': 78, 'treinos': 4, 'kcal': None, 'proteina': 150} and 'peso 78' in r
    assert 'nutricionista' in asyncio.run(treino._feita(treino._definir_metas)({'kcal_por_dia': '500'}))
    treino.guardar_metas({'peso': ''})
    assert treino.metas()['peso'] is None


def test_fica_selado_no_banco():
    treino.pesar(82.3)
    guardado = banco._con().execute('SELECT dados FROM treino').fetchone()[0]
    assert '82.3' not in guardado
    treino.pesar(82.5)  # no mesmo dia, corrige
    assert [p['kg'] for p in banco.registros_de_treino('peso')] == [82.5]


def test_dia_que_nao_chegou():
    with pytest.raises(treino.Nao):
        treino.pesar(80, (date.today() + timedelta(days=2)).isoformat())


def test_pesei_e_respondido_sem_ia():
    r = rapidas.responder('Pesei 82,3', dt.datetime(2026, 12, 28, 9))
    assert r['tipo'] == 'peso' and r['peso'] == {'kg': 82.3, 'dia': '2026-12-28'}
    treino.guardar_metas({'peso': 80})
    assert treino.peso_em_texto(treino.pesar(82.3)) == 'Anotado: 82,3 kg. Faltam 2,3 kg pra meta.'
    assert rapidas.responder('gastei 50 no mercado', dt.datetime(2026, 12, 28, 9))['tipo'] == 'lancamento'


def test_as_ferramentas_em_qualquer_cerebro():
    async def rodar(nome, args):
        return await next(f for f in treino.FERRAMENTAS if f[0] == nome)[4](args)
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'monta um treino pra mim')
    nomes = {s['function']['name'] for s in asyncio.run(corpo.Corpo(c, navegar=False, cerebro='groq').especificacoes())}
    assert 'mcp__solis__guardar_ficha' in nomes
    assert 'supino 3x10 40kg' in asyncio.run(rodar('guardar_ficha', {'nome': 'A', 'exercicios': [{'nome': 'supino', 'series': 3, 'reps': 10, 'carga': '40kg'}]}))
    r = asyncio.run(rodar('anotar_treino', {'exercicios': ['supino 3x10 40kg', 'corrida 5 km']}))
    assert 'supino 3x10 com 40 kg; corrida 5 km' in r and 'nesta semana: 1' in r
    n = r.split('#')[1].split(' ')[0]
    assert 'Apagado' in asyncio.run(rodar('apagar_do_treino', {'numero': f'#{n}'}))


def test_a_nota_so_quando_nao_da_mais_pra_pular():
    treino.guardar_metas({'treinos': 3})
    assert treino.notas(HOJE) == []                                    # nunca treinou: não cobra
    treino.treinar([], 'A', '2026-01-05')
    sexta = date(2026, 1, 9)
    assert treino.notas(sexta) == []                                   # faltam 2, restam 3 dias
    assert '1 de 3' in treino.notas(sexta + timedelta(days=1))[0]['texto']
    assert treino.notas(sexta + timedelta(days=2)) == []               # não dá mais: não adianta cobrar
    assert notas.treinos in notas.CHECAGENS


def test_a_comida_da_tela_estima_ou_anota_sem_numero(monkeypatch):
    cli = TestClient(main.app)

    async def alguem(*a):
        return '{"kcal": 300, "proteina": 20}', 'groq'
    monkeypatch.setattr(mesa, 'alguem', alguem)
    assert cli.post('/treino/comida', json={'o_que': '2 ovos e pão'}).json()['comida']['hoje'][0]['kcal'] == 300

    async def nenhuma(*a):
        raise mesa.Nao('x')
    monkeypatch.setattr(mesa, 'alguem', nenhuma)
    cli.post('/treino/comida', json={'o_que': 'bolo'})
    r = cli.post('/treino/comida', json={'o_que': 'whey', 'kcal': '120', 'proteina': '24'}).json()['comida']['hoje']
    assert r[1]['kcal'] is None and (r[2]['kcal'], r[2]['estimado']) == (120, False)
    assert cli.post('/treino/peso', json={'kg': 'abc'}).status_code == 400


@pytest.mark.parametrize('frase, precisa', [
    ('monta um treino de 4 dias pra mim', True), ('Treinei peito hoje', True), ('comi 2 ovos e pão', True), ('como tá a minha evolução?', True),
    ('quantas calorias eu comi hoje?', True), ('muda a minha meta de peso pra 78', True),
    ('creatina faz mal?', False), ('qual a melhor hora pra treinar?', False), ('quantas calorias tem uma banana?', False), ('que horas são?', False),
])
def test_quando_o_pedido_vai_com_as_ferramentas(frase, precisa):
    assert treino.pede(frase) is precisa
