"""O privado sai do PC pra quem ele liberou (31/12/2026, decisão do Matheus: "pode subir na nuvem").

De fábrica: Claude, Codex e Groq. O Gemini grátis fica de fora. A senha não vai pra ninguém."""
import asyncio
from datetime import date, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import banco, cerebros, cofre, corpo, fala, juntar, main, memoria, olhos, ollama, planos, psia, roteador, whatsapp
from tests.test_juntar import lados  # noqa: F401
from tests.test_cadeado import _mandar, ouvidos, wav  # noqa: F401

AMANHA = (date.today() + timedelta(days=1)).isoformat()


@pytest.fixture(autouse=True)
def de_fabrica(monkeypatch, ninguem_liberado):
    monkeypatch.setattr(psia, 'LIBERADOS', ['claude', 'codex', 'groq'])


@pytest.fixture
def nuvem(monkeypatch):
    """Todos de pé, e o que cada um recebeu: (quem, o prompt, a sessão)."""
    vistos = []
    monkeypatch.setattr(roteador, '_ordem', lambda: ['gemini', 'groq', 'claude', 'local'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda nome: True)

    async def abrir(nome, sistema, prompt, etapas=None, sessao=None, **k):
        vistos.append((nome, prompt, sessao))

        async def fluxo():
            yield 'Certo.'
        return fluxo()
    monkeypatch.setattr(cerebros, 'abrir', abrir)

    async def depois(*a, **k):
        pass
    monkeypatch.setattr(main, '_depois', depois)
    return vistos


def mandar(texto, **k):
    return _mandar(TestClient(main.app), texto, **k)


# — quem responde ————————————————————————————————————————————————————————————————

def test_o_cadeado_e_o_segredo_vao_pra_quem_ele_liberou(nuvem):
    for texto, k in (('me explica o resultado do laudo de ontem', {'privada': True}), ('isso é privado: explica o laudo', {})):
        nuvem.clear()
        conversa, _ = mandar(texto, **k)
        assert [v[0] for v in nuvem] == ['groq']  # o Gemini vem antes na ordem dele, e não está liberado
        assert all(m['privada'] for m in banco.mensagens(conversa))  # continua selada no banco


def test_nem_o_comando_na_frente_leva_o_cadeado_pra_quem_nao_pode(nuvem):
    mandar('/gemini explica o laudo de ontem', privada=True)
    assert [v[0] for v in nuvem] == ['groq']


def test_a_senha_nao_vai_pra_ninguem_de_fora(nuvem, monkeypatch):
    async def local(*a, **k):
        async def fluxo():
            yield 'Guardei.'
        return fluxo()
    monkeypatch.setattr(ollama, 'conversar', local)
    mandar('isso é privado: a senha do cofre é azul42')
    assert nuvem == []
    banco.adicionar_memoria('A senha do wifi é azul42.', 'Casa', False, None, privada=True)
    banco.adicionar_memoria('Tem asma.', 'Saúde', False, None, privada=True)
    nuvem.clear()
    mandar('o que você sabe da minha asma e do wifi?')
    assert 'Tem asma.' in nuvem[0][1] or nuvem[0][0] == 'gemini'
    assert all('azul42' not in v[1] for v in nuvem)


def test_o_gemini_responde_o_comum_sem_ver_o_privado(nuvem):
    banco.adicionar_compromisso('Consulta com o cardiologista', AMANHA, '09:00', None, None, None, privado=True)
    mandar('qual a capital da França?')
    assert nuvem[0][0] == 'gemini' and 'cardiologista' not in nuvem[0][1]
    nuvem.clear()
    mandar('/groq qual a capital da França?')
    assert 'cardiologista' in nuvem[0][1]


def test_o_claude_responde_o_privado_sem_deixar_rastro_no_disco(nuvem, monkeypatch):
    monkeypatch.setattr(roteador, '_ordem', lambda: ['claude', 'local'])
    mandar('explica o laudo', privada=True)
    assert nuvem[0][0] == 'claude' and nuvem[0][2]['sem_rastro']
    mandar('qual a capital da França?')
    assert not nuvem[1][2].get('sem_rastro')


def test_a_pesquisa_e_a_agendada_passam_pelo_mesmo_filtro(monkeypatch, nuvem):
    ordens = []

    async def responder(ordem, *a, **k):
        ordens.append(list(ordem))
        raise roteador.NinguemRespondeu(ordem, {n: cerebros.CerebroFalhou('caiu') for n in ordem})
    monkeypatch.setattr(roteador, 'responder', responder)
    monkeypatch.setattr(roteador, 'com_corpo', lambda c: c in ('groq', 'gemini'))
    _, linhas = mandar('compara os remédios do laudo', privada=True, pesquisa=True)
    assert ordens == [['claude', 'groq', 'local']]
    assert any(l.get('erro') == 'cerebro_indisponivel' for l in linhas)  # com mais de um na pesquisa, o erro não quebra
    ordens.clear()
    mandar('compara os remédios do laudo', privada=True, agendada='toda manhã')
    assert ordens == [['claude', 'groq', 'local']]


def test_quando_todos_caem_o_erro_diz_quem_e_nao_manda_ligar_o_ollama(monkeypatch, nuvem):
    async def responder(ordem, *a, **k):
        raise roteador.NinguemRespondeu(ordem, {'groq': cerebros.CerebroFalhou('HTTP 500'), 'gemini': cerebros.CerebroFalhou('x')})
    monkeypatch.setattr(roteador, 'responder', responder)
    _, linhas = mandar('explica o laudo', privada=True)
    erro = next(l for l in linhas if l.get('erro'))
    assert (erro['erro'], erro['cerebro']) == ('cerebro_falhou', cerebros.NOMES['groq'])


def test_o_resumo_da_conversa_privada_so_pra_quem_le_tudo():
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'o laudo deu alterado', privada=True)
    assert psia.le_conversa(c, 'groq', False, 'Falou do laudo.')
    assert not psia.le_conversa(c, 'gemini', False, 'Falou do laudo.')
    assert not psia.le_conversa(c, 'groq', False, 'A senha do cofre é azul42.')
    banco.adicionar(c, 'pessoa', 'tô mal com isso', intima=True)
    assert not psia.le_conversa(c, 'groq', False, 'x') and psia.le_conversa(c, 'groq', True, 'x')


# — a PSIA ————————————————————————————————————————————————————————————————————————

def test_a_psia_segue_a_lista_ate_ele_escolher_a_dela(nuvem):
    assert psia.confianca() == ['claude', 'codex', 'groq']
    psia.guardar_confianca(['claude'])
    psia.guardar_liberados(['groq'])
    assert psia.confianca() == ['claude'] and psia.liberados() == ['groq']


def test_o_desabafo_nao_entra_num_pedido_comum(nuvem):
    banco.adicionar_memoria('Se sente travado no trabalho.', 'PSIA', False, None, intima=True)
    mandar('/groq quanto é a raiz de 2?')
    assert 'travado' not in nuvem[0][1]


def test_sem_o_pc_a_psia_le_pela_groq(monkeypatch):
    from solis import apis, padroes
    monkeypatch.setattr(ollama, 'fora', lambda: True)
    monkeypatch.setattr(memoria, 'na_nuvem', lambda: True)
    assert padroes.quem_le() == 'groq'
    psia.guardar_confianca(['claude'])
    assert padroes.quem_le() is None
    psia.guardar_confianca(['groq'])
    c = banco.nova_conversa()
    for i in range(6):
        banco.adicionar(c, 'pessoa', f'tô travado no trabalho {i} ' + 'x' * 380, intima=True)
    pedidos = []

    async def responder_json(nome, sistema, prompt, esquema, **k):
        pedidos.append((nome, len(prompt)))
        return {'observacoes': []}
    monkeypatch.setattr(apis, 'responder_json', responder_json)
    monkeypatch.setattr(padroes, 'NUVEM_LETRAS', 1500)
    asyncio.run(padroes.ler())
    assert pedidos and pedidos[0][0] == 'groq' and pedidos[0][1] <= 1500


# — o que ele aprende, ouve e fala ——————————————————————————————————————————————————

def test_o_privado_ensina_pela_groq_e_nasce_selado(monkeypatch):
    vistos = []

    async def extrair(onde, modelo, mensagem, candidatas, *a, **k):
        if onde == 'local':
            raise ollama.OllamaIndisponivel('fora')
        vistos.append((onde, mensagem))
        return {'memorias': [{'texto': 'Tem pressão alta.', 'tema': 'Saúde', 'substitui': 0, 'privada': False}], 'tarefas': [], 'compromissos': []}
    monkeypatch.setattr(memoria, 'extrair', extrair)
    monkeypatch.setattr(memoria, 'na_nuvem', lambda: True)
    c = banco.nova_conversa()
    m = banco.adicionar(c, 'pessoa', 'descobri que tenho pressão alta', privada=True)
    asyncio.run(memoria.aprender('x', c, 'descobri que tenho pressão alta', [], m))
    assert vistos == [('groq', 'descobri que tenho pressão alta')]
    assert [x['privada'] for x in banco.memorias()] == [True]
    # A senha não vai nem pra aprender: espera o modelo do PC.
    m = banco.adicionar(c, 'pessoa', 'a senha do cofre é azul42', privada=True)
    asyncio.run(memoria.aprender('x', c, 'a senha do cofre é azul42', [], m))
    assert len(vistos) == 1


def test_a_voz_com_o_cadeado_vai_pra_groq(ouvidos):  # noqa: F811
    assert TestClient(main.app).post('/voz?privado=1', content=wav()).status_code == 200
    assert 'groq' in ouvidos and 'daqui' not in ouvidos
    ouvidos.clear()
    psia.guardar_liberados(['claude'])
    TestClient(main.app).post('/voz?privado=1', content=wav())
    assert ouvidos == ['daqui']


def test_a_senha_que_o_pc_ouviu_nao_vai_pra_groq():
    assert not asyncio.run(psia.fica_no_pc('isso é privado, o laudo deu alterado'))
    assert asyncio.run(psia.fica_no_pc('isso é privado, a senha do cofre é azul42'))


def test_a_fala_do_privado_nao_passa_pelo_gemini():
    assert [c[0] for c in fala._nuvem_pode('O laudo deu alterado, isso é privado.', None)] == ['fish', 'ava']
    assert [c[0] for c in fala._nuvem_pode('A senha é azul42.', None)] == []
    assert fala._nuvem_pode('Faz 24 graus.', None) == fala.NUVEM
    psia.guardar_liberados(['groq', 'gemini'])
    assert 'gemini' in [c[0] for c in fala._nuvem_pode('O laudo, isso é privado.', None)]
    psia.guardar_liberados([])
    assert fala._nuvem_pode('O laudo, isso é privado.', None) == []


# — as ferramentas ———————————————————————————————————————————————————————————————————

def ctx(cerebro, conversa=None):
    return olhos.Contexto(cerebro=cerebro, privado=cerebro == 'local', conversa=conversa)


def test_as_ferramentas_mostram_o_privado_so_pra_quem_pode():
    banco.adicionar_compromisso('Consulta com o cardiologista', AMANHA, '09:00', None, None, None, privado=True)
    banco.adicionar_tarefa('Pegar o exame', AMANHA, None, None, privada=True)
    banco.adicionar_memoria('Tem pressão alta.', 'Saúde', False, None, privada=True)
    ver = lambda c: asyncio.run(corpo._ver_agenda({'de': AMANHA, 'ate': AMANHA}, ctx(c)))  # noqa: E731
    assert 'cardiologista' in ver('groq') and 'cardiologista' in ver('claude') and 'cardiologista' in ver('local')
    # Quem não pode sabe que existe algo, e não diz que a manhã está livre.
    assert 'cardiologista' not in ver('gemini-live') and '1 compromisso privado' in ver('gemini-live')
    assert 'exame' in asyncio.run(corpo._ver_tarefas({}, ctx('groq'))) and 'exame' not in asyncio.run(corpo._ver_tarefas({}, ctx('gemini')))
    assert 'pressão' in asyncio.run(corpo._buscar_memoria({'busca': 'pressão'}, ctx('groq')))
    assert 'pressão' not in asyncio.run(corpo._buscar_memoria({'busca': 'pressão'}))
    assert 'Desmarcado' in asyncio.run(corpo._desmarcar_compromisso({'titulo': 'consulta cardiologista'}, ctx('groq')))


def test_o_corpo_diz_a_ferramenta_quem_esta_pedindo():
    banco.adicionar_tarefa('Pegar o exame', AMANHA, None, None, privada=True)
    for quem, ve in (('groq', True), ('gemini', False)):
        c = corpo.Corpo(banco.nova_conversa(), roteador.MUDA, cerebro=quem)
        assert ('exame' in asyncio.run(c.rodar('mcp__solis__ver_tarefas', {}))) is ve


def test_o_plano_que_nasce_de_uma_fala_privada_nasce_selado():
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'monta um plano pra eu pedir demissão', privada=True)
    r = asyncio.run(planos._montar({'objetivo': 'Sair do emprego', 'passos': ['guardar dinheiro']}, ctx('claude', c)))
    assert 'guardar dinheiro' in r and banco.tarefas_abertas(5)[0]['privada']
    assert '(passo privado)' in planos.em_texto(planos.listar()[0], 'gemini')


def test_pro_whatsapp_o_privado_continua_sem_ir():
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'me manda no zap o que eu tenho amanhã')
    assert whatsapp.privado_aqui('Amanhã: consulta às 9h', ctx('groq', c))  # quem leu foi o cérebro
    banco.adicionar(c, 'pessoa', 'me manda no zap: comprar remédio')
    assert not whatsapp.privado_aqui('Comprar remédio', ctx('groq', c))  # quem disse foi ele


# — juntar o PC e o servidor ——————————————————————————————————————————————————————————

def test_o_privado_viaja_selado_dos_dois_lados(lados):  # noqa: F811
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'Bom dia.')
    banco.adicionar(c, 'pessoa', 'o laudo deu alterado', privada=True)
    banco.adicionar(c, 'pessoa', 'tô com medo', intima=True)
    banco.adicionar(c, 'pessoa', 'a senha do cofre é azul42', privada=True)
    banco.guardar_titulo(c, 'O laudo')
    banco.adicionar_memoria('Tem asma.', 'Saúde', False, None, privada=True)
    banco.adicionar_tarefa('Pegar o exame', AMANHA, None, None, privada=True)
    banco.adicionar_compromisso('Consulta', AMANHA, '09:00', None, 'Clínica', None, privado=True)
    pacote = juntar.exportar()
    assert 'azul42' not in str(pacote)
    lados('servidor')
    juntar.importar(pacote)
    [conversa] = banco.conversas()
    assert conversa['titulo'] == 'O laudo'
    assert [(m['texto'], m['privada'], m['intima']) for m in banco.mensagens(conversa['id'])] == [
        ('Bom dia.', False, False), ('o laudo deu alterado', True, False), ('tô com medo', True, True)]
    assert banco.memorias()[0]['texto'] == 'Tem asma.' and banco.memorias()[0]['privada']
    [a] = banco.compromissos(AMANHA, AMANHA)
    assert (a['titulo'], a['onde'], a['privado']) == ('Consulta', 'Clínica', True)
    # No disco de lá, nada disso está legível.
    cru = [str(tuple(l)) for t in ('mensagens', 'memorias', 'tarefas', 'compromissos', 'conversas') for l in banco._con().execute(f'SELECT * FROM {t}')]
    assert not any(p in l for l in cru for p in ('laudo', 'medo', 'asma', 'exame', 'Consulta', 'Clínica'))
    assert sum(cofre.PREFIXO in l for l in cru) == 6
    assert not any(juntar.importar(pacote).values())


def test_a_que_virou_privada_depois_se_sela_la_tambem(lados):  # noqa: F811
    c = banco.nova_conversa()
    m = banco.adicionar(c, 'pessoa', 'amanhã é o cardiologista')
    primeiro = juntar.exportar()
    banco.marcar_privada(m)
    depois = juntar.exportar()
    lados('servidor')
    juntar.importar(primeiro)
    juntar.importar(depois)
    [conversa] = banco.conversas()
    assert banco.mensagens(conversa['id'])[0]['privada']
    assert 'cardiologista' not in str(tuple(banco._con().execute('SELECT texto FROM mensagens').fetchone()))


@pytest.mark.parametrize('endereco,ok', [
    ('https://solis.up.railway.app', True), ('http://127.0.0.1:8765', True), ('http://100.90.1.2:8765', True),
    ('http://casa.tail1234.ts.net', True), ('http://192.168.0.10:8765', False), ('http://solis.exemplo.com', False)])
def test_por_uma_conexao_aberta_o_privado_nao_vai(lados, monkeypatch, endereco, ok):  # noqa: F811
    banco.adicionar_memoria('Tem asma.', 'Saúde', False, None, privada=True)
    banco.adicionar_memoria('Mora em Londrina.', 'Vida', False, None)
    idas = []

    def servidor(pedido: httpx.Request) -> httpx.Response:
        idas.append((pedido.method, str(pedido.url.query, 'ascii'), pedido.content.decode()))
        return httpx.Response(200, json={'versao': juntar.VERSAO} if pedido.method == 'GET' else {})
    monkeypatch.setattr(juntar, '_transporte', httpx.MockTransport(servidor))
    juntar.guardar_servidor(endereco, 'uma-senha')
    asyncio.run(juntar.juntar_com_servidor())
    assert idas[0][1] == ('' if ok else 'privado=0')
    assert 'Londrina' in idas[1][2] and ('asma' in idas[1][2]) is ok


# — a tela ————————————————————————————————————————————————————————————————————————

def test_ele_escolhe_quem_le_e_volta_a_regra_antiga():
    c = TestClient(main.app)
    r = c.get('/privado').json()['cerebros']
    assert [x['id'] for x in r if x['confia']] == ['claude', 'codex', 'groq']
    assert 'Google' in next(x['aviso'] for x in r if x['id'] == 'gemini') and not any(x['id'] == 'local' for x in r)
    assert not any(x['confia'] for x in c.put('/privado', json={'cerebros': []}).json()['cerebros'])
    assert roteador.escolher('isso é privado: explica o laudo')[1] == ['local'] and juntar.exportar(True)['memorias'] == []
    assert c.put('/privado', json={'cerebros': 'claude'}).status_code == 400
    assert psia.guardar_liberados(['claude', 'local', 'nada', 'claude']) == ['claude']


