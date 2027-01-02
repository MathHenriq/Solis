"""O resumo do dia (diario.py) e as quedas do Solis (quedas.py)."""
import asyncio
import datetime as dt
import json
import time

import pytest
from fastapi.testclient import TestClient

from solis import agentes, avisos, banco, corpo, diario, main, missoes, olhos, quedas, trabalhando, whatsapp
from test_whatsapp import CHAVE, ligado, meta  # noqa: F401

DIA = dt.timedelta(days=1)


def _agora():
    return dt.datetime.now() + dt.timedelta(seconds=2)


def _vez(nome, pedido, estado='feito', privada=False):
    a = agentes.achar(nome)
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', pedido, privada=privada)
    v = banco.abrir_vez(a['id'], c, None)
    if estado:
        banco.fechar_vez(v, estado)
    return v


def _dia_cheio():
    _vez('Atlas', 'comparar o Power BI e o Looker')
    _vez('Atlas', 'o exame de sangue', privada=True)
    _vez('Nexus', 'arrumar o teste da agenda', 'falhou')
    _vez('Athena', 'escrever o guia', 'parou')
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'quanto está o dólar?')
    banco.adicionar(c, 'solis', 'R$ 5,00.')
    s = banco.nova_conversa()
    banco.adicionar(s, 'pessoa', 'segredo que ninguém lê', privada=True)
    banco.adicionar(s, 'solis', 'ok', privada=True)
    banco.adicionar_tarefa('pagar o boleto', '2020-01-01', None, None)


def test_junta_o_que_cada_um_fez_sem_o_privado():
    _dia_cheio()
    d = diario.juntar(_agora() - DIA, _agora())
    por = {a['nome']: a for a in d['agentes']}
    assert set(por) == {'Atlas', 'Nexus'}  # o que ele mandou parar não é notícia
    assert por['Atlas']['feito'] == ['Fiz 2 trabalhos: "comparar o Power BI e o Looker" e 1 trabalho privado']
    assert por['Nexus']['falhou'] == ['Não consegui terminar: "arrumar o teste da agenda"']
    assert d['solis']['feito'] == ['Respondi 2 vezes em 2 conversas: "quanto está o dólar?" (1 privada)']
    assert d['solis']['espera'] == ['1 tarefa sua passou do prazo: "pagar o boleto"']
    texto = diario.em_texto(d, 'Hoje')
    assert 'segredo' not in str(d) and 'sangue' not in str(d) and '- Atlas · Pesquisador: Fiz 2' in texto
    ontem = diario.juntar(_agora() - 3 * DIA, _agora() - DIA)
    assert not ontem['agentes'] and not ontem['solis']['feito']


def test_o_que_esta_em_andamento_e_o_que_espera(monkeypatch):
    v = _vez('Atlas', 'pesquisar vagas', None)
    monkeypatch.setitem(agentes._vivas, v, False)
    etapas = type('E', (), {'lista': [{'etapa': 'aprovacao', 'id': 1, 'resumo': 'rodar npm test'}, {'etapa': 'aprovacao', 'id': 2, 'resumo': 'x'},
                                      {'etapa': 'aprovacao_resposta', 'id': 2}]})()
    monkeypatch.setattr(trabalhando, '_agora', {5: {'desde': time.time() - 600, 'etapas': etapas, 'pedido': 'arruma o projeto', 'privada': False}})
    d = diario.juntar(_agora() - DIA, _agora())
    assert d['agentes'][0]['agora'] == ['Estou em: "pesquisar vagas"']
    assert diario.juntar(_agora() - DIA, _agora(), 5)['solis']['agora'] == []  # é ele perguntando
    assert d['solis']['agora'] == ['"arruma o projeto", há 10 min'] and d['solis']['espera'] == ['O Solis: rodar npm test']


def test_automacao_mesa_site_e_queda_entram():
    a = banco.criar_automacao({'nome': 'Contas', 'gatilho': {'quando': 'horario'}, 'passos': []}, {})
    banco.registrar_vez_da_automacao(a['id'], 'x', 'Feito.', True, None)
    banco.registrar_vez_da_automacao(a['id'], 'x', 'a pasta sumiu', False, None)
    m = banco.abrir_mesa('arena', 'qual o melhor título?', {})
    banco.guardar_mesa(m['id'], 'feito', {})
    agora = _agora()
    ha = lambda n: (agora - dt.timedelta(minutes=n)).isoformat(timespec='seconds')  # noqa: E731
    banco.guardar_ajuste('vigiados', [{'id': 1, 'nome': 'Loja', 'url': 'x', 'estado': 'no_ar', 'desde': ha(5), 'quedas': [{'de': ha(17), 'ate': ha(5), 'motivo': '502'}]}])
    banco.guardar_ajuste(quedas.QUEDAS, [{'de': ha(3), 'ate': ha(2), 'parados': ['Atlas']}])
    s = diario.juntar(agora - DIA, agora)['solis']
    assert 'A automação "Contas" rodou 1 vez' in s['feito'] and 'A automação "Contas" parou 1 vez: a pasta sumiu' in s['falhou']
    assert 'Loja caiu 1 vez, 12 min no total' in s['falhou'] and any(x.startswith('Caí por volta') and 'Atlas parou no meio' in x for x in s['falhou'])
    assert s['espera'] == ['O seu voto na Arena: "qual o melhor título?"']


def test_manda_uma_do_solis_e_uma_de_cada_agente(ligado):  # noqa: F811
    _dia_cheio()
    assert asyncio.run(diario.mandar(_agora())) == 3
    assert [d['template']['name'] for d in ligado.enviadas] == ['solis_resumo', 'solis_aviso', 'solis_aviso']
    quando, feito, andando, falhou, espera = ligado.textos[0]
    assert quando == f'{dt.date.today():%d/%m}' and 'Respondi 2 vezes' in feito and andando == falhou == 'nada' and 'boleto' in espera
    assert ligado.textos[1][0] == 'Atlas · Pesquisador' and ligado.textos[1][1].startswith('Fiz 2 trabalhos')
    assert 'segredo' not in str(ligado.textos)
    # O que a Meta exige do modelo do resumo.
    texto = ligado.corpo['text']
    assert not texto.endswith('}}') and texto.count('{{') == len(ligado.corpo['example']['body_text'][0]) == 1 + len(whatsapp.LINHAS_RESUMO)
    assert len(texto) + sum(whatsapp.LINHAS_RESUMO) <= 1024


def test_o_modelo_do_resumo_em_revisao_vai_como_aviso(ligado):  # noqa: F811
    _dia_cheio()
    ligado.nasce = 'PENDING'
    asyncio.run(diario.mandar(_agora()))
    assert ligado.enviadas[0]['template']['name'] == 'solis_aviso' and 'Feito: Respondi' in ligado.textos[0][1] and 'nada' not in ligado.textos[0][1]


def test_o_dia_parado_tambem_manda(ligado):  # noqa: F811
    assert asyncio.run(diario.mandar(_agora())) == 1 and ligado.textos[0][1] == diario.NADA


def test_a_hora_uma_vez_por_dia_e_o_pc_desligado(ligado, monkeypatch):  # noqa: F811
    monkeypatch.setattr(diario, '_espera_ate', None)
    idos = []

    async def mandar(agora, desde):
        idos.append(desde)
        return 1
    monkeypatch.setattr(diario, 'mandar', mandar)
    em = lambda d, h, m=0: dt.datetime(2027, 1, d, h, m)  # noqa: E731
    roda = lambda agora: asyncio.run(diario.conferir(agora))  # noqa: E731
    assert not roda(em(4, 21))  # desligado
    diario.mudar(ligado=True, hora='20:00', agora=em(4, 21))
    assert not roda(em(4, 21, 1)) and not roda(em(5, 19, 59))  # o primeiro é na próxima vez que a hora bater
    assert roda(em(5, 20)) and not roda(em(5, 20, 1)) and not roda(em(6, 19))
    assert roda(em(7, 8))  # o PC estava desligado às 20h do dia 6: vai quando liga
    assert not roda(em(7, 8, 1)) and roda(em(7, 20)) and roda(em(20, 9))
    assert idos == [em(4, 21), em(5, 20), em(7, 8), em(17, 9)]


def test_nao_foi_tenta_de_novo_depois(ligado, monkeypatch):  # noqa: F811
    monkeypatch.setattr(diario, '_espera_ate', None)
    diario.mudar(ligado=True, hora='20:00', agora=dt.datetime(2027, 1, 4, 21))
    ligado.erro = (131000, 'Something went wrong')
    quando = dt.datetime(2027, 1, 5, 20)
    assert not asyncio.run(diario.conferir(quando))
    ligado.erro = None
    assert not asyncio.run(diario.conferir(quando + dt.timedelta(minutes=5))) and asyncio.run(diario.conferir(quando + dt.timedelta(minutes=31)))


def test_a_ferramenta_conta_hoje_e_ontem():
    f = corpo._POR_NOME['mcp__solis__resumo_do_dia']
    ctx = olhos.Contexto(marcar=lambda *a, **k: None, privado=False, tiradas=[], conversa=None, projeto=None)
    assert 'nada rodou' in asyncio.run(f.rodar({}, ctx))
    _vez('Atlas', 'comparar bancos')
    assert 'comparar bancos' in asyncio.run(f.rodar({'dia': 'hoje'}, ctx)) and 'comparar bancos' not in asyncio.run(f.rodar({'dia': 'ontem'}, ctx))


def test_as_rotas(ligado):  # noqa: F811
    c = TestClient(main.app)
    assert c.get('/avisos/diario').json() == {'ligado': False, 'hora': '20:00', 'whatsapp': True, 'telegram': False}
    assert c.put('/avisos/diario', json={'ligado': True, 'hora': '7:30'}).status_code == 400
    assert c.put('/avisos/diario', json={'ligado': True, 'hora': '07:30'}).json()['hora'] == '07:30'
    assert c.post('/avisos/diario/agora').json()['mensagens'] == 1
    whatsapp.desligar()
    assert c.post('/avisos/diario/agora').status_code == 400


# — O agente assina ———————————————————————————————————————————————————————————————————————————
def test_o_agente_diz_de_que_pedido_fala(monkeypatch):
    idos, c = [], banco.nova_conversa()

    async def mostrar(titulo, texto, tag, **k):
        idos.append((titulo, texto, k))
        return True

    async def trabalhar(a, pedido, **k):
        k['ao_abrir'](c)
        return {'conversa': c, 'estado': estado, 'texto': 'O Looker é mais caro.' if estado == 'feito' else '', 'motivo': 'Groq: no limite'}
    monkeypatch.setattr(avisos, 'mostrar', mostrar)
    monkeypatch.setattr(agentes, 'trabalhar', trabalhar)
    monkeypatch.setattr(missoes, 'VOLTAS_MAX', 0)  # já voltou o que podia: a falha que se conta é a do fim
    a = agentes.achar('Atlas')
    for estado in ('feito', 'falhou'):
        asyncio.run(agentes._no_fundo(a, 'comparar X e Y', ao_abrir=lambda c: None))
    assert idos[0][0] == 'Atlas · Pesquisador' and idos[0][2]['inteiro'] == 'Terminei "comparar X e Y". O Looker é mais caro.' and 'tipo' not in idos[0][2]
    assert idos[1][1] == 'Não consegui terminar "comparar X e Y". Groq: no limite.' and idos[1][2]['tipo'] == 'falha' and idos[1][2]['liga'][0] == 'falhou'
    asyncio.run(agentes._no_fundo(a, 'o exame', ao_abrir=lambda c: None, privada=True))
    assert 'exame' not in str(idos[2])


# — O próprio Solis caiu ——————————————————————————————————————————————————————————————————————
@pytest.fixture
def no_app(monkeypatch):
    monkeypatch.setenv('SOLIS_NO_APP', '1')


def test_cair_e_voltar_vira_aviso_com_quem_parou(no_app):
    _vez('Atlas', 'x', None)
    t = dt.datetime(2027, 1, 5, 3, 12)
    assert quedas.ao_subir(t) is None  # a primeira vez da vida
    _vez('Atlas', 'x', None)
    q = quedas.ao_subir(t + dt.timedelta(minutes=1))
    assert quedas.em_texto(q) == 'Caí por volta das 3h12 e voltei às 3h13. Atlas parou no meio: peça de novo se ainda precisar.'
    assert banco.fechar_vezes_abertas() == []


def test_desligar_com_calma_ou_o_pc_desligado_nao_e_queda(no_app):
    t = dt.datetime(2027, 1, 5, 23)
    quedas.ao_subir(t)
    quedas.desligando()
    assert quedas.ao_subir(dt.datetime.now() + dt.timedelta(seconds=5)) is None
    quedas.ao_subir(t)
    assert quedas.ao_subir(t + dt.timedelta(hours=9)) is None


def test_no_desenvolvimento_nao_avisa(monkeypatch):
    monkeypatch.delenv('SOLIS_NO_APP', raising=False)
    t = dt.datetime(2027, 1, 5, 23)
    quedas.ao_subir(t)
    assert quedas.ao_subir(t + dt.timedelta(minutes=1)) is None


# — O número de teste vence ———————————————————————————————————————————————————————————————————
def test_o_numero_de_teste_avisa_antes_de_vencer(ligado):  # noqa: F811
    hoje = dt.datetime.now()
    assert whatsapp.estado()['vence'] == (hoje.date() + 90 * DIA).isoformat() and whatsapp.notas(hoje) == []
    assert 'vence por volta' in whatsapp.notas(hoje + 85 * DIA)[0]['texto'] and 'já deve ter vencido' in whatsapp.notas(hoje + 95 * DIA)[0]['texto']
    d = banco.ajuste('whatsapp')
    banco.guardar_ajuste('whatsapp', {**d, 'desde': '2026-01-01'})
    asyncio.run(whatsapp.ligar('', '', '', ''))  # a mesma conta: a data fica, e a chave também
    assert banco.ajuste('whatsapp')['desde'] == '2026-01-01' and asyncio.run(whatsapp.mandar('oi')) == 1
    asyncio.run(whatsapp.ligar('', '999', '', ''))
    assert banco.ajuste('whatsapp')['desde'] == hoje.date().isoformat()
    assert CHAVE not in json.dumps(whatsapp.estado())
