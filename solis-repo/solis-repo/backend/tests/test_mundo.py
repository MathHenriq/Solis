"""O mundo em andares: qualquer cérebro do Solis inventa e fala por ele (/mundo/pensa)."""
import pytest
from fastapi.testclient import TestClient

from solis import cerebros, lugar, main, mesa


@pytest.fixture
def cliente():
    return TestClient(main.app)


def no_ar(monkeypatch, *nomes):
    monkeypatch.setattr(mesa, 'lugares', lambda: [{'nome': n, 'rotulo': cerebros.NOMES[n], 'online': n != 'local'} for n in nomes])


def test_quem_pensa_e_o_primeiro_da_ordem(cliente, monkeypatch):
    no_ar(monkeypatch, 'gemini', 'claude')
    assert cliente.get('/mundo/cerebro').json() == {'nome': cerebros.NOMES['gemini']}


def test_sem_cerebro_o_mundo_sabe_que_vai_improvisar(cliente, monkeypatch):
    no_ar(monkeypatch)
    assert cliente.get('/mundo/cerebro').json() == {'nome': None}
    assert cliente.post('/mundo/pensa', json={'pedido': 'crie algo'}).status_code == 503


def test_se_um_cai_o_outro_responde(cliente, monkeypatch):
    no_ar(monkeypatch, 'claude', 'groq')
    pedidos = []

    async def perguntar(nome, sistema, prompt):
        pedidos.append((nome, sistema, prompt))
        if nome == 'claude':
            raise cerebros.CerebroFalhou('sem cota')
        return 'Aqui vai:\n```json\n{"criacoes": [], "nada": "quieto"}\n```'

    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    r = cliente.post('/mundo/pensa', json={'pedido': 'o que merece existir?'})
    assert r.json() == {'resposta': {'criacoes': [], 'nada': 'quieto'}, 'quem': cerebros.NOMES['groq']}
    assert pedidos == [(n, lugar.MUNDO, 'o que merece existir?') for n in ('claude', 'groq')]


def test_resposta_fora_do_formato_e_dita(cliente, monkeypatch):
    no_ar(monkeypatch, 'claude')

    async def perguntar(*_):
        return 'não vou fazer isso'

    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    r = cliente.post('/mundo/pensa', json={'pedido': 'x'})
    assert r.status_code == 502 and 'formato' in r.json()['detail']


def test_pedido_vazio_ou_gigante_nao_passa(cliente):
    assert cliente.post('/mundo/pensa', json={'pedido': ''}).status_code == 422
    assert cliente.post('/mundo/pensa', json={'pedido': 'x' * (lugar.MUNDO_MAX + 1)}).status_code == 422


def test_o_andar_e_servido_da_pasta_dele(cliente, monkeypatch, tmp_path):
    monkeypatch.setenv('SOLIS_ANDAR1', str(tmp_path))
    (tmp_path / 'index.html').write_text('<h1>andar</h1>', encoding='utf-8')
    assert cliente.get('/andar1/').text == '<h1>andar</h1>'
    assert cliente.get('/andar1/../segredo').status_code == 404
