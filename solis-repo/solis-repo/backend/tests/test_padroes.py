"""O que a PSIA nota (padroes.py): só entra o que tem prova, ele manda no que ela notou, e nada disso sai do PC.
As falas são inventadas."""
import asyncio
import datetime as dt
import json

import pytest
from fastapi.testclient import TestClient

from solis import banco, cofre, main, ollama, padroes, psia

FALAS = [('2026-12-01T01:10', 'não dormi de novo, amanhã tenho reunião com o cliente'),
         ('2026-12-03T14:00', 'hoje foi um dia bom, almocei com a minha irmã'),
         ('2026-12-08T02:00', 'tô acordado pensando na reunião de amanhã'),
         ('2026-12-15T01:30', 'mais uma noite sem dormir antes da reunião')]
BOA = {'texto': 'Você costuma perder o sono na noite antes de uma reunião.', 'de': [1, 3, 4]}


def dizer(quando, texto, intima=True):
    c = banco.nova_conversa()
    return banco.adicionar(c, 'pessoa', texto, intima=intima, criada=dt.datetime.fromisoformat(quando).astimezone(dt.timezone.utc).isoformat())


@pytest.fixture
def modelo(monkeypatch):
    """O modelo do PC de mentira: devolve o que o teste mandar e guarda o que leu."""
    m = type('M', (), {'diz': [BOA], 'leu': []})()

    async def responder(modelo, instrucao, texto, esquema, transporte=None):
        m.leu.append(texto)
        return {'observacoes': m.diz}
    monkeypatch.setattr(ollama, 'responder_json', responder)
    return m


def ler():
    return asyncio.run(padroes.ler())


def test_le_com_a_data_e_guarda_com_a_prova_selada(modelo):
    ids = [dizer(*f) for f in FALAS]
    assert ler()['novas'] == [BOA['texto']]
    assert '1. [terça-feira, 01/12 01:10] não dormi de novo' in modelo.leu[0]
    o = padroes.listar()[0]
    assert (o['estado'], o['de'], o['ritmo']) == ('novo', [f'f{ids[i]}' for i in (0, 2, 3)], False)
    assert [f['texto'] for f in o['fontes']] == [FALAS[i][1] for i in (0, 2, 3)]
    if cofre.DISPONIVEL:
        assert banco._con().execute('SELECT texto FROM observacoes').fetchone()[0].startswith(cofre.PREFIXO)


@pytest.mark.parametrize('o,porque', [
    ({'texto': BOA['texto'], 'de': [1, 3]}, 'poucas fontes'),
    ({'texto': BOA['texto'], 'de': [1, 3, 99, 3]}, 'poucas fontes'),
    ({'texto': 'Você tem ansiedade generalizada antes de reunião.', 'de': [1, 3, 4]}, 'dá nome de doença ou remédio'),
    ({'texto': 'Você briga com o vizinho quando chega tarde.', 'de': [1, 3, 4]}, 'as fontes não falam disso'),
    ({'texto': 'Reunião.', 'de': [1, 3, 4]}, 'não é uma frase'),
])
def test_sem_prova_nao_entra(modelo, o, porque):
    for f in FALAS:
        dizer(*f)
    modelo.diz = [o]
    assert ler()['recusadas'] == [(o['texto'], porque)] and padroes.listar() == []


def test_tres_falas_do_mesmo_dia_nao_sao_um_padrao(modelo):
    for h in ('01:00', '02:00', '03:00'):
        dizer(f'2026-12-01T{h}', 'não consigo dormir, tenho reunião')
    modelo.diz = [{**BOA, 'de': [1, 2, 3]}]
    assert ler()['recusadas'][0][1] == 'tudo do mesmo dia'


def test_ela_nao_repete_nem_insiste_no_que_ele_arrancou(modelo):
    for f in FALAS:
        dizer(*f)
    ler()
    id_ = padroes.listar()[0]['id']
    # A mesma ideia com outras palavras.
    modelo.diz = [{'texto': 'Na noite antes de uma reunião você perde o sono.', 'de': [1, 3, 4]}]
    assert ler()['novas'] == [] and BOA['texto'] in modelo.leu[1]  # e ela é avisada do que já notou
    # Arrancada: o texto some do banco, e a mesma prova não traz de volta.
    assert banco.arrancar_observacao(id_) and padroes.listar() == []
    assert banco._con().execute('SELECT texto FROM observacoes').fetchone()[0] == ''
    modelo.diz = [{'texto': 'Reunião marcada tira o seu descanso, noite após noite.', 'de': [1, 3, 4]}]
    assert ler()['novas'] == [] and BOA['texto'] not in modelo.leu[2]


def test_o_que_ele_apaga_leva_junto_so_o_que_ele_nao_confirmou(modelo):
    for f in FALAS:
        dizer(*f)
    ler()
    id_ = padroes.listar()[0]['id']
    assert banco.mudar_observacao(id_, 'certo')
    banco._con().execute('DELETE FROM mensagens WHERE id = 1')
    assert len(padroes.listar()) == 1 and len(padroes.listar()[0]['fontes']) == 2
    banco.mudar_observacao(id_, 'novo')
    assert padroes.listar() == [] and banco.observacoes() == []


def test_o_trancado_nao_e_lido_nem_pelo_modelo_do_pc_pra_isto(modelo):
    for f in FALAS:
        dizer(*f)
    dizer('2026-12-16T10:00', 'a senha do banco é 4821')
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'uma coisa com o cadeado', privada=True)  # privado, não íntimo
    ler()
    assert '4821' not in modelo.leu[0] and 'cadeado' not in modelo.leu[0]


# — o ritmo ——————————————————————————————————————————————————————————————————————————

def dias(horas, intima, desde='2026-11-02'):
    d = dt.datetime.fromisoformat(desde)
    return [(d + dt.timedelta(days=i, hours=h), intima) for i, h in enumerate(horas)]


def test_o_ritmo_compara_com_o_costume_dele():
    # Desabafa sempre de madrugada, e usa o Solis de tarde: foge do costume.
    foge = padroes.ritmo(dias([1] * 8, True) + dias([15] * 40, False))
    assert foge == [('hora:0', '8 das 8 vezes em que você me contou como estava foram de madrugada. No resto do tempo, esse horário é só 0 de 40.')]
    # Desabafa de madrugada porque só usa o Solis de madrugada: não é nada.
    assert padroes.ritmo(dias([1] * 8, True) + dias([2] * 40, False, '2026-11-10')) == []
    # Pouco pra dizer qualquer coisa.
    assert padroes.ritmo(dias([1] * 5, True) + dias([15] * 40, False)) == []


def test_dez_falas_na_mesma_noite_sao_uma_noite():
    uma = [(dt.datetime(2026, 11, 2, 1, m), True) for m in range(10)]
    assert padroes.ritmo(uma + dias([15] * 40, False)) == []


def test_o_acaso_sozinho_quase_nunca_vira_observacao():
    """Quem fala em horários sorteados: menos de 1 em 20 leituras acha um ritmo que não existe."""
    import random
    r, falsos = random.Random(7), 0
    for _ in range(400):
        falas = [(dt.datetime(2026, 9, 1) + dt.timedelta(days=r.randrange(90), hours=r.randrange(24)), r.random() < .2) for _ in range(120)]
        falsos += bool(padroes.ritmo(falas))
    assert falsos / 400 < .05


def test_o_acaso_e_o_de_fisher():
    # A xícara de chá: 8 xícaras, 4 de um tipo, acertar as 4 → 1 em 70.
    assert padroes.acaso(8, 4, 4, 4) == pytest.approx(1 / 70)
    assert padroes.acaso(8, 4, 4, 0) == pytest.approx(1)


# — quando ela lê, a conversa e as rotas ————————————————————————————————————————————————

def test_quando_ela_le(modelo, monkeypatch):
    monkeypatch.setattr(ollama, 'fora', lambda: False)
    assert not padroes.hora_de_ler()  # nada dito a ela
    for f in FALAS:
        dizer(*f)
    assert padroes.hora_de_ler()
    ler()
    assert not padroes.hora_de_ler()  # já leu hoje
    banco.guardar_ajuste('psia_leu', {**banco.ajuste('psia_leu'), 'quando': '2026-12-20T10:00:00'})
    assert not padroes.hora_de_ler()  # nada novo desde então
    for f in FALAS:
        dizer(*f)
    assert padroes.hora_de_ler()
    banco.adicionar(banco.nova_conversa(), 'pessoa', 'que horas são?')
    assert not padroes.hora_de_ler()  # ele está usando o Solis agora


def test_so_chega_na_conversa_com_ela_e_so_pro_cerebro_liberado(modelo):
    for f in FALAS:
        dizer(*f)
    ler()
    item = padroes.na_conversa()[0]
    assert 'ainda não confirmou' in item['texto'] and BOA['texto'] in item['texto']
    assert psia.pode_ler(item, 'claude', True)
    assert not psia.pode_ler(item, 'claude', False) and not psia.pode_ler(item, 'groq', True)
    banco.mudar_observacao(1, 'corrigido', 'Só quando a reunião é com cliente novo.')
    assert padroes.na_conversa()[0]['texto'] == 'Você notou, e ele corrigiu assim: Só quando a reunião é com cliente novo.'


def test_rotas(modelo, monkeypatch):
    cli = TestClient(main.app)
    assert cli.get('/psia/notou').json() == {'observacoes': [], 'falas': 0}
    for f in FALAS:
        dizer(*f)
    r = cli.post('/psia/notou').json()
    assert r['novas'] == 1 and r['falas'] == 4
    id_ = r['observacoes'][0]['id']
    assert cli.put(f'/psia/notou/{id_}', json={}).json()['observacoes'][0]['estado'] == 'certo'
    o = cli.put(f'/psia/notou/{id_}', json={'texto': ' Só  com cliente novo. '}).json()['observacoes'][0]
    assert (o['estado'], o['texto']) == ('corrigido', 'Só com cliente novo.')
    assert cli.delete(f'/psia/notou/{id_}').json()['observacoes'] == []
    assert cli.delete(f'/psia/notou/{id_}').status_code == cli.put(f'/psia/notou/{id_}', json={}).status_code == 404

    async def sem(*a, **k):
        raise ollama.OllamaIndisponivel()
    monkeypatch.setattr(ollama, 'responder_json', sem)
    assert cli.post('/psia/notou').status_code == 503


def test_no_servidor_ela_le_com_quem_ele_confia(modelo, monkeypatch):
    """Sem o modelo do PC (no servidor é sempre assim): a Groq, se ele confia nela e ela está de pé; senão, a próxima em que confia."""
    from solis import cerebros, memoria, mesa
    monkeypatch.setattr(ollama, 'fora', lambda: True)
    monkeypatch.setattr(cerebros, 'disponivel', lambda c: c in ('claude', 'groq', 'gemini'))
    monkeypatch.setattr(memoria, 'na_nuvem', lambda: True)
    psia.guardar_confianca(['claude', 'groq'])
    assert padroes.quem_le() == 'groq'
    monkeypatch.setattr(memoria, 'na_nuvem', lambda: False)  # a Groq está sem cota
    assert padroes.quem_le() == 'claude'
    psia.guardar_confianca([])
    assert padroes.quem_le() is None  # o Gemini está de pé, mas ele não confia nele pra isto
    psia.guardar_confianca(['claude'])
    pedidos = []

    async def perguntar(nome, sistema, prompt):
        pedidos.append((nome, sistema, prompt))
        return 'Aqui está:\n```json\n' + json.dumps({'observacoes': [BOA]}) + '\n```'
    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    for f in FALAS:
        dizer(*f)
    assert ler()['novas'] == [BOA['texto']] and pedidos[0][0] == 'claude' and 'JSON' in pedidos[0][1]

    async def caiu(*a):
        raise cerebros.CerebroFalhou('sem cota')
    monkeypatch.setattr(mesa, 'perguntar', caiu)
    with pytest.raises(cerebros.CerebroFalhou):
        ler()
