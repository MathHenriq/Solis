"""O Conhecimento em rede e o bibliotecário (rede.py, 28/12/2026)."""
import asyncio

import numpy as np
import pytest
from fastapi.testclient import TestClient

from solis import banco, busca, main, notas, rede, roteador
from solis.olhos import Contexto


def vetor(memoria: int, *numeros: float) -> None:
    banco.guardar_vetores('memoria', [(memoria, busca._bytes([*numeros, *[0.0] * (4 - len(numeros))]))])


def lembrar(texto, tema='Trabalho', conversa=None, privada=False):
    return banco.adicionar_memoria(texto, tema, False, conversa, privada=privada)


def pares(r, tipo):
    return {tuple(sorted((l['de'], l['para']))) for l in r['ligacoes'] if l['tipo'] == tipo}


def test_a_rede_liga_tema_origem_projeto_nome_e_sentido():
    c = banco.nova_conversa(titulo='Planos de carreira')
    p = banco.criar_projeto('Painel de vendas')
    banco.guardar_projeto(c, None, 'pedir', p['id'])
    a = lembrar('Faz o painel no Power BI', conversa=c)
    b = lembrar('Quer aprender Power BI a fundo', 'Estudo')
    vetor(a, 1, 0.1), vetor(b, 1, 0.2)
    r = rede.montar()
    assert (f'c{c}', f'm{a}') in pares(r, 'origem')
    assert (f'm{a}', 't:trabalho') in pares(r, 'tema')
    assert {(f'm{a}', 'n:power bi'), (f'm{b}', 'n:power bi')} == pares(r, 'nome')
    assert pares(r, 'parecida') == {(f'm{a}', f'm{b}')}
    assert len(pares(r, 'projeto')) == 1 and r['com_sentido']
    ids = {n['id'] for n in r['nos']}
    assert all(l['de'] in ids and l['para'] in ids for l in r['ligacoes'])


def test_nome_so_vale_com_maiuscula_no_meio_e_em_mais_de_uma():
    achados = rede.nomes(['Gosta de café', 'Gosta de chá com a Ana', 'Ana mora em Campinas', 'Reunião toda Segunda', 'Livre na Segunda'])
    assert achados == [set(), {'Ana'}, {'Ana'}, set(), set()]


def test_o_privado_nao_sai_no_texto_pro_cerebro_online():
    lembrar('Conversou com a Ana sobre a dívida', 'Finanças', privada=True)
    lembrar('Almoça com a Ana', 'Pessoas')
    _, _, _, ver = rede.FERRAMENTA
    fora = asyncio.run(ver({'assunto': 'ana'}, Contexto(privado=False)))
    assert 'Almoça' in fora and 'dívida' not in fora
    assert 'dívida' in asyncio.run(ver({'assunto': 'ana'}, Contexto(privado=True)))
    assert 'Nada guardado' in asyncio.run(ver({'assunto': 'xadrez'}, Contexto(privado=False)))


def test_o_mesmo_tema_escrito_igual_nasce_junto():
    lembrar('Um')
    lembrar('Dois', 'trabalho')
    assert {m['tema'] for m in banco.memorias()} == {'Trabalho'}


def test_o_bibliotecario_junta_temas_e_repetidas_so_com_o_clique():
    lembrar('Economiza todo mês', 'Finanças'), lembrar('Investe no Tesouro', 'Finanças'), lembrar('Paga a fatura dia 10', 'Finança')
    velha, nova = lembrar('Gosta de café sem açúcar'), lembrar('gosta de café sem açúcar.')
    c = TestClient(main.app)
    props = c.get('/rede').json()['propostas']
    assert {p['tipo'] for p in props} == {'temas', 'repetidas'} and len(banco.memorias()) == 5
    for p in props:
        assert c.post('/rede/arrumar', json={'id': p['id'], 'arrumar': True}).status_code == 200
    assert c.get('/rede').json()['propostas'] == []
    ativas = banco.memorias()
    assert nova in {m['id'] for m in ativas} and velha not in {m['id'] for m in ativas}
    assert {m['tema'] for m in ativas} == {'Finanças', 'Trabalho'}
    assert c.post('/rede/arrumar', json={'id': props[0]['id'], 'arrumar': True}).status_code == 409


def test_deixar_assim_nao_volta():
    lembrar('Treina de manhã'), lembrar('Treina de manhã')
    p = rede.propostas()[0]
    rede.deixar(p['id'])
    assert rede.propostas() == [] and len(banco.memorias()) == 2


def test_numero_diferente_e_outro_fato_e_privada_nao_se_junta_com_aberta():
    a, b = lembrar('Pesa 82 kg', 'Saúde'), lembrar('Pesa 80 kg', 'Saúde')
    vetor(a, 1), vetor(b, 1)
    lembrar('Tem uma dívida'), lembrar('Tem uma dívida', privada=True)
    assert rede.propostas() == []


def test_solta_em_geral_vai_pro_tema_das_vizinhas():
    for i, t in enumerate(['Corre na rua', 'Faz musculação', 'Nada no sábado']):
        vetor(lembrar(t, 'Treino'), 1, *[0.6 if j == i else 0 for j in range(3)])
    solta = lembrar('Quer fazer uma meia maratona', 'Geral')
    vetor(solta, 1, 0.2, 0.2, 0.2)
    [p] = rede.propostas()
    assert (p['tipo'], p['memoria'], p['tema']) == ('solta', solta, 'Treino')
    rede.arrumar(p['id'])
    assert next(m for m in banco.memorias() if m['id'] == solta)['tema'] == 'Treino'


def test_a_nota_so_vem_com_bastante_coisa(monkeypatch):
    import datetime as dt
    monkeypatch.setattr(rede, 'propostas', lambda: [{}] * 4)
    assert notas.da_memoria(dt.datetime(2026, 12, 28)) == []
    monkeypatch.setattr(rede, 'propostas', lambda: [{}] * 5)
    [n] = notas.da_memoria(dt.datetime(2026, 12, 28))
    assert n['quem'] == 'jarvis' and '5 coisas' in n['texto']


@pytest.mark.parametrize('texto, pede', [('o que está ligado ao Power BI?', True), ('organiza a minha memória', True),
                                         ('isso tem a ver com o projeto?', True), ('desliga a luz', False),
                                         ('me liga às 8', False), ('organiza a pasta Downloads', False)])
def test_quando_a_ferramenta_entra(texto, pede):
    assert bool(rede.QUANDO.search(texto)) is pede


def test_com_muitas_memorias_a_conta_e_rapida():
    import time
    r = np.random.default_rng(1)
    ids = [lembrar(f'Memória número {i} sobre um assunto', f'Tema {i % 9}x') for i in range(rede.MAX_MEMORIAS)]
    banco.guardar_vetores('memoria', [(i, busca._bytes(list(r.normal(size=768)))) for i in ids])
    t = time.perf_counter()
    rede.montar(), rede.propostas()
    assert time.perf_counter() - t < 4
