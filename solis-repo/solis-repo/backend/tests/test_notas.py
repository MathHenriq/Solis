"""Os três níveis de interrupção (solis/notas.py)."""
import datetime as dt

import pytest
from fastapi.testclient import TestClient

from solis import avisos, banco, main, notas, uso

AGORA = dt.datetime(2026, 12, 28, 9, 0)  # uma segunda


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    monkeypatch.setattr(notas, '_falar', {})
    monkeypatch.setattr(notas, '_ditos', set())
    monkeypatch.setitem(uso._cache, 'dados', None)
    monkeypatch.setenv('CODEX_HOME', '/nao/existe')


def textos(checagem, agora=AGORA):
    return [n['texto'] for n in checagem(agora)]


def test_choque_de_horario():
    banco.adicionar_compromisso('Dentista', '2026-12-29', '15:00', 60)
    banco.adicionar_compromisso('Reunião do time', '2026-12-29', '15:30')
    banco.adicionar_compromisso('Mercado', '2026-12-29', '17:00')
    assert textos(notas.choques) == ['Amanhã: "Reunião do time", às 15h30, começa antes de "Dentista" acabar (16h).']


def test_sem_duracao_a_nota_nao_afirma_que_cruza():
    banco.adicionar_compromisso('A', '2026-12-28', '15:00')
    banco.adicionar_compromisso('B', '2026-12-28', '15:40')
    assert textos(notas.choques) == ['Hoje: "B" começa 40 min depois de "A", que está sem duração marcada.']


def test_encostados_ou_passados_nao_sao_choque():
    banco.adicionar_compromisso('A', '2026-12-28', '15:00', 30)
    banco.adicionar_compromisso('B', '2026-12-28', '15:30', 30)
    banco.adicionar_compromisso('C', '2026-12-28', '08:00', 30)
    banco.adicionar_compromisso('D', '2026-12-28', '08:00', 30)
    assert textos(notas.choques) == []


def test_o_titulo_do_privado_nunca_sai():
    banco.adicionar_compromisso('Exame secreto', '2026-12-30', '10:00', privado=True)
    banco.adicionar_compromisso('Aula', '2026-12-30', '10:00')
    banco.adicionar_tarefa('coisa secreta', '2026-12-01', None, None, privada=True)
    notas.checar(AGORA)
    juntas = ' '.join(n['texto'] for n in banco.notas_novas())
    assert 'secret' not in juntas and 'um compromisso privado' in juntas and 'Uma tarefa privada' in juntas


def test_a_mesma_nota_nao_volta_depois_de_vista():
    banco.adicionar_tarefa('pagar o seguro', '2026-12-12', None, None)
    assert notas.checar(AGORA) == 1 and notas.checar(AGORA) == 0
    banco.ver_nota()
    assert notas.checar(AGORA + dt.timedelta(days=1)) == 0 and banco.notas_novas() == []
    assert notas.checar(AGORA + dt.timedelta(days=7)) == 1  # outra semana


def gasto(dia, reais, categoria='Mercado'):
    banco.adicionar_lancamento(dia, reais * 100, 'gasto', categoria, 'x', None, None)


def test_gasto_acima_do_normal_so_com_historico():
    gasto('2026-12-05', 900)
    gasto('2026-11-05', 400)
    assert textos(notas.gastos) == []  # um mês só não é "o normal"
    gasto('2026-10-05', 500)
    t, = textos(notas.gastos)
    assert 'mercado' in t and '900' in t and '450' in t
    gasto('2026-10-06', 10, 'Lazer')
    gasto('2026-12-06', 40, 'Lazer')  # 8 vezes mais, mas é pouco dinheiro
    assert len(textos(notas.gastos)) == 1


def test_cota_alta_avisa_quando_volta(monkeypatch):
    cota = {'tipo': 'sessao', 'rotulo': 'Sessão atual', 'usado': 91, 'volta': '2026-12-28T13:30'}
    monkeypatch.setitem(uso._cache, 'dados', {'cotas': [cota, {**cota, 'tipo': 'semana', 'usado': 40}]})
    t, = textos(notas.cotas)
    assert '91%' in t and 'hoje, às 13h30' in t
    assert textos(notas.cotas, AGORA + dt.timedelta(hours=6)) == []  # já voltou


def test_uma_checagem_quebrada_nao_cala_as_outras(monkeypatch):
    def quebra(_):
        raise RuntimeError
    monkeypatch.setattr(notas, 'CHECAGENS', (quebra, notas.atrasadas))
    banco.adicionar_tarefa('x', '2026-12-01', None, None)
    assert notas.checar(AGORA) == 1



def conferir(monkeypatch, agora):
    import asyncio
    monkeypatch.delenv('SOLIS_AVISOS', raising=False)

    async def mostrar(*a, **_):
        return True
    monkeypatch.setattr(avisos, 'mostrar', mostrar)
    asyncio.run(avisos.conferir(agora))


def test_o_compromisso_e_falado_por_uma_tela_so(monkeypatch):
    banco.adicionar_compromisso('Reunião do time', '2026-12-28', '15:00')
    banco.adicionar_tarefa('ligar pro banco', '2026-12-28', '14:50', None)
    agora = dt.datetime(2026, 12, 28, 14, 50)
    conferir(monkeypatch, agora)
    f = notas.pra_falar(agora)
    assert f['texto'] == 'Posso interromper? Você tem Reunião do time daqui a 10 minutos, às 15h.'
    assert notas.pegar(f['chave']) and not notas.pegar(f['chave'])
    assert notas.pra_falar(agora) is None  # a tarefa da hora é só aviso


def test_a_fala_vence_na_hora_do_compromisso(monkeypatch):
    banco.adicionar_compromisso('X', '2026-12-28', '15:00')
    conferir(monkeypatch, dt.datetime(2026, 12, 28, 14, 55))
    assert notas.pra_falar(dt.datetime(2026, 12, 28, 15, 1)) is None


@pytest.mark.parametrize('hora,ligado', [('06:30', True), ('22:30', True), ('15:00', False)])
def test_de_madrugada_ou_desligado_so_o_aviso(monkeypatch, hora, ligado):
    banco.guardar_ajuste('falar_urgente', ligado)
    banco.adicionar_compromisso('X', '2026-12-28', hora)
    agora = dt.datetime.fromisoformat(f'2026-12-28T{hora}') - dt.timedelta(minutes=5)
    conferir(monkeypatch, agora)
    assert notas.pra_falar(agora) is None


def test_as_rotas():
    c = TestClient(main.app)
    banco.guardar_nota('a', 'solis', 'um')
    banco.guardar_nota('b', 'assessor', 'dois')
    r = c.get('/notas').json()
    assert [(n['nome'], n['texto']) for n in r['notas']] == [('Assessor', 'dois'), ('Solis', 'um')] and r['falando']
    c.post(f'/notas/{r["notas"][0]["id"]}/vista')
    assert len(c.get('/notas').json()['notas']) == 1
    c.post('/notas/vistas')
    assert c.get('/notas').json()['notas'] == []
    assert c.put('/notas/ajustes', json={'ligado': False}).json() == {'falando': False}
    assert c.post('/notas/falar', json={'chave': 'nada'}).json() == {'pode': False}
