"""Agenda: compromissos criados pela tela ou tirados da conversa — separados das
tarefas —, e os dos próximos dias indo no pedido ao modelo."""
import asyncio
import datetime as dt

from fastapi.testclient import TestClient

from solis import avisos, banco, cofre, corpo, juntar, main, memoria, ollama, repeticao, roteador

AGORA = dt.datetime(2026, 11, 9, 10, 30)  # segunda-feira


def extrator(monkeypatch, resposta, pedidos=None):
    async def falso(modelo, instrucao, texto, esquema, *_):
        if pedidos is not None:
            pedidos.append({'instrucao': instrucao, 'esquema': esquema})
        return {'memorias': [], 'tarefas': [], 'compromissos': [], **resposta}
    monkeypatch.setattr(ollama, 'responder_json', falso)


def aprender(mensagem, **kw):
    conversa = banco.nova_conversa()
    tarefas, compromissos = [], []
    asyncio.run(memoria.aprender(
        'qwen3:8b', conversa, mensagem, [], tarefas=tarefas, compromissos=compromissos, agora=AGORA, **kw))
    return tarefas, compromissos, conversa


# --- tirar da conversa ----------------------------------------------------------

def test_compromisso_da_conversa_com_duracao_e_lugar(monkeypatch):
    pedidos = []
    extrator(monkeypatch, {'compromissos': [
        {'titulo': 'Reunião de alinhamento', 'dia': '2026-11-10', 'hora': '09:00', 'duracao': 60, 'onde': 'Google Meet'},
    ]}, pedidos)
    _, marcados, conversa = aprender('reunião de alinhamento amanhã às 9h no Google Meet, dura uma hora')
    assert marcados == [{'titulo': 'Reunião de alinhamento', 'dia': '2026-11-10', 'hora': '09:00', 'duracao': 60, 'onde': 'Google Meet'}]
    [c] = banco.compromissos('2026-11-10', '2026-11-10')
    assert (c['titulo'], c['hora'], c['duracao'], c['onde'], c['conversa'], c['privado']) == (
        'Reunião de alinhamento', '09:00', 60, 'Google Meet', conversa, False)
    assert 'compromissos' in pedidos[0]['esquema']['properties']
    assert 'NUNCA em tarefas' in pedidos[0]['instrucao']


def test_cancelado_nao_vira_compromisso(monkeypatch):
    extrator(monkeypatch, {'compromissos': [{'titulo': 'Reunião', 'dia': '2026-11-10', 'hora': '', 'duracao': 0, 'onde': ''}]})
    assert aprender('a reunião de amanhã foi cancelada')[1] == []
    assert banco.compromissos('2026-01-01', '2027-01-01') == []


def test_tarefa_que_repete_o_compromisso_sai(monkeypatch):
    extrator(monkeypatch, {
        'tarefas': [{'texto': 'Reunião com o orientador', 'prazo': '2026-11-23', 'hora': ''}],
        'compromissos': [{'titulo': 'Reunião com o orientador do TCC', 'dia': '2026-11-23', 'hora': '', 'duracao': 0, 'onde': ''}],
    })
    tarefas, marcados, _ = aprender('lembrete: reunião com o orientador do TCC daqui a duas semanas')
    assert tarefas == [] and len(marcados) == 1
    assert banco.tarefas() == []


def test_dia_corrigido_saude_privada_e_duracao_absurda_fora(monkeypatch):
    extrator(monkeypatch, {'compromissos': [
        {'titulo': 'Consulta com o psiquiatra', 'dia': '2026-11-11', 'hora': '15:00', 'duracao': 99999, 'onde': ''},
    ]})
    _, [c], _ = aprender('quinta às 15h tenho consulta com o psiquiatra')
    assert (c['dia'], c['duracao']) == ('2026-11-12', None)
    bruto = banco._con().execute('SELECT titulo, privado FROM compromissos').fetchone()
    assert bruto['privado'] == 1
    if cofre.DISPONIVEL:
        assert cofre.selado(bruto['titulo'])


def test_compromisso_sem_dia_e_ignorado(monkeypatch):
    extrator(monkeypatch, {'compromissos': [{'titulo': 'Aula de inglês', 'dia': '', 'hora': '19:00', 'duracao': 0, 'onde': ''}]})
    assert aprender('tenho aula de inglês às 19h')[1] == []


def test_conversa_importada_nao_vira_compromisso(monkeypatch):
    extrator(monkeypatch, {'compromissos': [{'titulo': 'Reunião', 'dia': '2026-11-10', 'hora': '', 'duracao': 0, 'onde': ''}]})
    aprender('reunião amanhã', antiga='ChatGPT, 14/03/2023')
    assert banco.compromissos('2026-01-01', '2027-01-01') == []


# --- pela tela ------------------------------------------------------------------

def test_criar_listar_mudar_e_apagar_pela_tela():
    c = TestClient(main.app)
    m = c.post('/agenda', json={'titulo': ' Treino ', 'dia': '2026-11-10', 'hora': '19:30', 'duracao': 75, 'onde': 'academia'}).json()['compromisso']
    assert (m['titulo'], m['dia'], m['hora'], m['duracao'], m['onde']) == ('Treino', '2026-11-10', '19:30', 75, 'academia')
    c.post('/agenda', json={'titulo': 'Feriado', 'dia': '2026-11-10'})
    c.post('/agenda', json={'titulo': 'Outro dia', 'dia': '2026-11-11', 'hora': '08:00'})
    # O dia inteiro primeiro, depois pela hora; só o dia pedido.
    assert [x['titulo'] for x in c.get('/agenda', params={'de': '2026-11-10'}).json()['compromissos']] == ['Feriado', 'Treino']
    assert len(c.get('/agenda', params={'de': '2026-11-10', 'ate': '2026-11-11'}).json()['compromissos']) == 3

    m = c.patch(f'/agenda/{m["id"]}', json={'hora': '20:00', 'onde': ''}).json()['compromisso']
    assert (m['hora'], m['onde'], m['duracao']) == ('20:00', None, 75)
    assert c.delete(f'/agenda/{m["id"]}').json() == {'ok': True}
    assert c.delete(f'/agenda/{m["id"]}').status_code == 404
    assert c.patch(f'/agenda/{m["id"]}', json={'hora': '10:00'}).status_code == 404


def test_recusa_o_que_nao_e_compromisso():
    c = TestClient(main.app)
    assert c.post('/agenda', json={'titulo': ' ', 'dia': '2026-11-10'}).json() == {'erro': 'titulo_vazio'}
    assert c.post('/agenda', json={'titulo': 'x', 'dia': '10/11'}).json() == {'erro': 'dia_invalido'}
    assert c.post('/agenda', json={'titulo': 'x', 'dia': '2026-11-10', 'hora': '25:00'}).json() == {'erro': 'hora_invalida'}
    assert c.post('/agenda', json={'titulo': 'x', 'dia': '2026-11-10', 'duracao': -5}).json() == {'erro': 'duracao_invalida'}
    assert c.get('/agenda', params={'de': 'ontem'}).status_code == 400
    id_ = c.post('/agenda', json={'titulo': 'x', 'dia': '2026-11-10'}).json()['compromisso']['id']
    assert c.patch(f'/agenda/{id_}', json={'dia': ''}).json() == {'erro': 'dia_vazio'}


# --- no pedido ao modelo ----------------------------------------------------------

def test_agenda_dos_proximos_dias_vai_no_pedido_e_a_privada_nao_vai_pra_nuvem():
    hoje = dt.date.today()
    dia = lambda n: (hoje + dt.timedelta(days=n)).isoformat()
    banco.adicionar_compromisso('Reunião de alinhamento', dia(1), '09:00', 60, 'Google Meet')
    banco.adicionar_compromisso('Consulta com o psiquiatra', dia(2), '15:00', privado=True)
    banco.adicionar_compromisso('Viagem longe', dia(30))
    banco.adicionar_compromisso('Ontem', dia(-1))

    trechos = main._agenda_no_pedido()
    local = ollama.contexto([], trechos)
    assert 'Reunião de alinhamento (Google Meet)' in local and 'psiquiatra' in local
    assert 'Viagem longe' not in local and 'Ontem' not in local
    assert 'conversas antigas' not in local
    nuvem = roteador.prompt_nuvem([], [t for t in trechos if not t['privada']], None, [], 'o que tenho amanhã?')
    assert 'alinhamento' in nuvem and 'psiquiatra' not in nuvem


def test_migracao_12_num_banco_antigo(tmp_path):
    caminho = tmp_path / 'velho.db'
    banco.usar(caminho)
    banco._con().execute('DROP TABLE compromissos')
    banco._con().execute('DROP TABLE avisos')
    banco._con().execute('DROP TABLE acoes')
    banco._con().execute('DROP TABLE sessoes_claude')
    banco._con().execute('DROP TABLE anexos')
    banco._con().execute('DROP TABLE projetos_conversa')
    banco._con().execute('DROP TABLE pontos_volta')
    for tabela in ('entregas_ordem', 'ordens'):  # apontam pros projetos e as agendadas
        banco._con().execute(f'DROP TABLE {tabela}')
    banco._con().execute('DROP TABLE projeto_arquivos')
    banco._con().execute('DROP TABLE projetos')
    banco._con().execute('DROP TABLE agendadas')
    banco._con().execute('DROP TABLE usos')
    banco._con().execute('DROP TABLE copias_volta')
    banco._con().execute('DROP TABLE lancamentos')
    banco._con().execute('ALTER TABLE conversas DROP COLUMN personalidade')
    banco._con().execute('ALTER TABLE mensagens DROP COLUMN personalidade')
    banco._con().execute('ALTER TABLE memorias DROP COLUMN area')
    for tabela in ('mensagens', 'memorias'):
        banco._con().execute(f'ALTER TABLE {tabela} DROP COLUMN intima')
    banco._con().execute('ALTER TABLE agentes DROP COLUMN equipe')
    banco._con().execute('PRAGMA user_version = 11')
    banco._con().commit()
    banco.usar(caminho)
    assert banco._con().execute('PRAGMA user_version').fetchone()[0] == len(banco.MIGRACOES)
    assert banco.compromissos('2000-01-01', '2100-01-01') == []


# --- o que se repete (repeticao.py, 28/12/2026) -----------------------------------

def _dias(de='2026-11-01', ate='2026-11-30'):
    return [(c['dia'], c['titulo']) for c in banco.compromissos(de, ate)]


def _treino(**k):
    return banco.adicionar_compromisso('Treino', '2026-11-10', '19:00', repete=repeticao.ler('toda terça'), **k)


def test_da_conversa_o_que_se_repete(monkeypatch):
    # O modelo dá só o próximo dia (aqui, a quinta, com a terça antes dela).
    extrator(monkeypatch, {'compromissos': [{'titulo': 'Inglês', 'dia': '2026-11-12', 'hora': '20:00', 'duracao': 0, 'onde': ''}]})
    _, [m], _ = aprender('tenho inglês toda terça e quinta às 20h até 20/11')
    assert (m['dia'], m['repete']) == ('2026-11-10', 'toda terça e quinta')
    assert _dias() == [('2026-11-10', 'Inglês'), ('2026-11-12', 'Inglês'), ('2026-11-17', 'Inglês'), ('2026-11-19', 'Inglês')]
    assert aprender('hoje tem inglês às 20h, toda terça')[1] == [] and len(_dias()) == 4  # já está lá


def test_dois_na_mesma_fala_cada_um_no_seu_dia(monkeypatch):
    extrator(monkeypatch, {'compromissos': [
        {'titulo': 'Treino', 'dia': '2026-11-10', 'hora': '19:00', 'duracao': 0, 'onde': ''},
        {'titulo': 'Inglês', 'dia': '2026-11-12', 'hora': '20:00', 'duracao': 0, 'onde': ''}]})
    marcados = aprender('toda terça e quinta: na terça treino às 19h e na quinta inglês às 20h')[1]
    assert [m['repete'] for m in marcados] == ['toda terça', 'toda quinta']


def test_o_que_era_uma_vez_passa_a_repetir(monkeypatch):
    banco.adicionar_compromisso('Treino', '2026-11-10', '19:00', onde='academia')
    extrator(monkeypatch, {'compromissos': [{'titulo': 'Treino', 'dia': '2026-11-10', 'hora': '19:00', 'duracao': 0, 'onde': ''}]})
    [m] = aprender('o treino das 19h é toda terça')[1]
    assert m['repete'] == 'toda terça' and len(_dias()) == 3
    assert banco.compromissos('2026-11-17', '2026-11-17')[0]['onde'] == 'academia'


def test_mudar_so_um_dia_ou_dali_em_diante():
    id_ = _treino(privado=True)
    # Só o dia 17: sai da série e vira um solto, na quarta.
    solto = banco.mudar_compromisso(id_, '2026-11-17', so_este=True, dia='2026-11-18', hora='20:00')
    assert (solto['dia'], solto['hora'], solto['repete'], solto['privado'], solto['titulo']) == (
        '2026-11-18', '20:00', None, True, 'Treino')
    assert [d for d, _ in _dias()] == ['2026-11-10', '2026-11-18', '2026-11-24']
    # Do dia 24 em diante, na quinta: o que já passou fica como foi.
    nova = banco.mudar_compromisso(id_, '2026-11-24', dia='2026-11-26')
    assert nova['repete'] == 'toda quinta' and nova['privado']
    assert [d for d, _ in _dias(ate='2026-12-10')] == ['2026-11-10', '2026-11-18', '2026-11-26', '2026-12-03', '2026-12-10']
    # Um dia que não é da série não muda nada.
    assert banco.mudar_compromisso(id_, '2026-11-11', titulo='x') is None
    # Do primeiro: a própria série muda, e deixar de repetir a faz ser uma vez só.
    assert banco.mudar_compromisso(id_, '2026-11-10', repete=None)['repete'] is None
    assert '2026-11-10' in [d for d, _ in _dias()]


def test_apagar_so_um_dia_ou_dali_em_diante():
    id_ = _treino()
    assert banco.apagar_compromisso(id_, '2026-11-17', so_este=True)
    assert not banco.apagar_compromisso(id_, '2026-11-17', so_este=True)  # já não está lá
    assert [d for d, _ in _dias()] == ['2026-11-10', '2026-11-24']
    assert banco.apagar_compromisso(id_, '2026-11-24')
    assert [d for d, _ in _dias(ate='2027-12-31')] == ['2026-11-10']
    assert banco.apagar_compromisso(id_, '2026-11-10') and _dias() == []
    assert banco._con().execute('SELECT count(*) FROM repeticoes').fetchone()[0] == 0


def test_as_rotas_do_que_se_repete():
    c = TestClient(main.app)
    r = c.post('/agenda', json={'titulo': 'Reunião do time', 'dia': '2026-11-11', 'hora': '09:00', 'repete': 'toda semana'})
    item = r.json()['compromisso']
    assert (item['repete'], item['desde'], item['ate']) == ('toda quarta', '2026-11-11', None)
    url = f'/agenda/{item["id"]}'
    [v] = c.get('/agenda', params={'de': '2026-11-18'}).json()['compromissos']
    assert v['id'] == item['id'] and v['dia'] == '2026-11-18'
    # A tela manda a repetição de volta junto: igual, com a data nova, anda com ela.
    r = c.patch(url, json={'titulo': 'Reunião do time', 'dia': '2026-11-19', 'repete': 'toda quarta', 'ocorrencia': '2026-11-18'})
    assert r.json()['compromisso']['repete'] == 'toda quinta'
    assert [d for d, _ in _dias()] == ['2026-11-11', '2026-11-19', '2026-11-26']
    assert c.request('DELETE', f'/agenda/{r.json()["compromisso"]["id"]}?ocorrencia=2026-11-26&so_este=true').status_code == 200
    assert [d for d, _ in _dias()] == ['2026-11-11', '2026-11-19']
    assert c.post('/agenda', json={'titulo': 'x', 'dia': '2026-11-11', 'repete': 'de vez em quando'}).json() == {'erro': 'repeticao_invalida'}
    assert c.delete(url + '?ocorrencia=ontem').status_code == 400


def test_a_ferramenta_marca_repetindo_e_desmarca(monkeypatch):
    monkeypatch.setattr(corpo, '_hoje', lambda: AGORA.date())
    marcar = lambda **a: asyncio.run(corpo._marcar_compromisso({'titulo': 'Treino', 'dia': '', 'hora': '19h', 'onde': '', **a}))  # noqa: E731
    assert marcar(repete='toda terça') == 'Na agenda: Treino, toda terça, a partir de amanhã, terça (10/11) às 19h.'
    assert 'não entendi a repetição' in marcar(repete='quando der')
    assert 'faltou o dia' in marcar()
    desmarcar = lambda **a: asyncio.run(corpo._desmarcar_compromisso({'titulo': 'treino', **a}))  # noqa: E731
    assert 'Os outros (toda terça) continuam' in desmarcar(dia='2026-11-17')
    assert [d for d, _ in _dias()] == ['2026-11-10', '2026-11-24']
    assert 'Não achei' in desmarcar(dia='2026-11-17') and 'Não achei' in desmarcar(titulo='dentista')
    banco.adicionar_compromisso('Treino funcional', '2026-11-24', '07:00')
    assert 'mais de um' in desmarcar(dia='2026-11-24')
    assert 'em diante' in desmarcar(titulo='treino', todos=True)
    assert _dias() == [('2026-11-24', 'Treino funcional')]
    assert '[toda terça]' not in asyncio.run(corpo._ver_agenda({'de': '2026-11-01', 'ate': '2026-11-30'}))


def test_o_aviso_vem_em_cada_dia():
    _treino()
    for dia in (10, 17):
        [a] = avisos.pendentes(dt.datetime(2026, 11, dia, 18, 55))
        assert a['titulo'] == 'Treino'
        banco.marcar_aviso(a['chave'])
    assert avisos.pendentes(dt.datetime(2026, 11, 18, 18, 55)) == []


def test_a_serie_viaja_e_o_fim_dela_tambem():
    id_ = _treino()
    pacote = juntar.exportar()
    banco.apagar_compromisso(id_, '2026-11-24')
    parada = juntar.exportar()
    uid = pacote['compromissos'][0]['uid']
    # Do outro lado (a mesma série com outro id, ainda sem fim).
    with banco._con() as c:
        c.execute('DELETE FROM compromissos')
        c.execute('DELETE FROM juntados')
    juntar.importar(pacote)
    assert len(_dias()) == 3
    juntar.importar(parada)
    assert [d for d, _ in _dias()] == ['2026-11-10', '2026-11-17']
    assert uid == juntar.exportar()['compromissos'][0]['uid']
