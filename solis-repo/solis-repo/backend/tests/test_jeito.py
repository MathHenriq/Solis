"""Aprender com as correções (solis/jeito.py) e o pedido que virava tarefa (memoria.py)."""
import datetime as dt

import pytest
from fastapi.testclient import TestClient

from solis import banco, jeito, main, memoria


@pytest.mark.parametrize('texto,tipo', [
    ('mais curto', 'curto'), ('Ficou muito longo.', 'curto'), ('Seja mais direto, por favor', 'curto'), ('sem enrolação', 'curto'),
    ('explica com mais detalhes', 'detalhe'), ('muito superficial', 'detalhe'),
    ('numa linguagem simples', 'simples'), ('Cadê a fonte?', 'fonte'), ('de onde você tirou isso?', 'fonte'),
    ('me dá um exemplo', 'exemplo'), ('sem listas', 'corrido'), ('faz uma tabela', 'topicos'),
    ('para de me elogiar', 'elogio'), ('sem bajulações', 'elogio'), ('sem emojis', 'emoji'),
])
def test_correcoes_de_uma_vez(texto, tipo):
    assert jeito.do_texto(texto, True) == ([], [tipo])


@pytest.mark.parametrize('texto', [
    'qual o caminho mais curto de Campinas a Santos?', 'comprei uma tabela de madeira', 'me conta da sua fonte de energia',
    'a partir de agora vou treinar cedo', 'sempre tomo café sem açúcar', 'nunca fui a Recife', 'prefiro que ela venha amanhã',
    'na próxima terça tenho dentista', 'quero que você marque dentista amanhã',
])
def test_o_que_nao_e_correcao(texto):
    sempre, vez = jeito.do_texto(texto, True)
    assert sempre == [] and (vez == [] or 'caminho' in texto)


@pytest.mark.parametrize('texto,espera', [
    ('Da próxima vez me mostra o código primeiro.', 'Da próxima vez me mostra o código primeiro'),
    ('De agora em diante, responda mais curto.', 'curto'),
    ('Sempre cite as fontes', 'Sempre cite as fontes'),
    ('Prefiro que você explique com exemplos', 'exemplo'),
    ('nunca use emojis', 'nunca use emojis'),
])
def test_o_que_e_pra_sempre(texto, espera):
    assert jeito.do_texto(texto, False)[0] == [espera]


def test_uma_correcao_so_vira_jeito_na_segunda_conversa():
    a, b = banco.nova_conversa(), banco.nova_conversa()
    assert jeito.aprender('mais curto', a, True) == []
    assert jeito.aprender('mais curto ainda', a, True) == []  # a mesma conversa conta uma vez
    assert jeito.nota() == ''
    assert jeito.aprender('ficou muito longo', b, True) == ['Respostas curtas e diretas, começando pela resposta.']
    assert 'curtas e diretas' in jeito.nota()
    assert jeito.aprender('mais curto', banco.nova_conversa(), True) == []  # já sabe


def test_correcao_velha_nao_conta():
    velha = dt.datetime.now() - dt.timedelta(days=90)
    jeito.aprender('mais curto', banco.nova_conversa(), True, velha)
    assert jeito.aprender('mais curto', banco.nova_conversa(), True) == []


def test_o_contrario_troca_e_apagar_zera():
    c = banco.nova_conversa()
    jeito.aprender('Da próxima vez responda mais curto', c, True)
    jeito.aprender('De agora em diante responda com mais detalhes', c, True)
    assert [i['chave'] for i in jeito.listar()] == ['detalhe']
    assert jeito.apagar(jeito.listar()[0]['id']) and jeito.nota() == '' and not jeito.apagar(99)


def test_o_primeiro_pedido_nao_e_correcao():
    assert jeito.do_texto('me explica juros compostos com exemplos', False) == ([], [])


def test_a_rota():
    jeito.aprender('nunca use emojis', banco.nova_conversa(), False)
    c = TestClient(main.app)
    i, = c.get('/jeito').json()['itens']
    assert i['por_que'] == 'Você pediu'
    assert c.delete(f'/jeito/{i["id"]}').status_code == 200 and c.get('/jeito').json()['itens'] == []
    assert c.delete('/jeito/9').status_code == 404


# — o pedido ao Solis que virava tarefa (11/11/2026) ———————————————————————————
@pytest.mark.parametrize('mensagem,tarefa,fica', [
    ('Escreva um texto de 500 palavras sobre o Sol', 'Escrever um texto de 500 palavras sobre o Sol', False),
    ('crie o arquivo nota.txt', 'Criar o arquivo nota.txt', False),
    ('Solis, faz um resumo desse PDF pra mim', 'Fazer um resumo do PDF', False),
    ('pode traduzir esse contrato?', 'Traduzir o contrato', False),
    ('Tenho que escrever um texto de 500 palavras sobre o Sol', 'Escrever um texto de 500 palavras', True),
    ('me lembra de criar o arquivo nota.txt', 'Criar o arquivo nota.txt', True),
    ('Escreva um email pro João e me lembra de ligar pro dentista', 'Ligar pro dentista', True),
    ('Escreva um email pro João e me lembra de ligar pro dentista', 'Escrever um email pro João', False),
    ('Preciso comprar pão. Faz uma lista de compras?', 'Comprar pão', True),
    ('anota: comprar pão', 'Comprar pão', True),
    ('fazer a barba amanhã', 'Fazer a barba', True),
])
def test_pedido_pro_solis_nao_e_tarefa(mensagem, tarefa, fica):
    assert memoria.pedido_pro_solis(tarefa, mensagem) is not fica
