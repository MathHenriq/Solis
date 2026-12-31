"""A PSIA (psia.py, 29/12/2026): o nível íntimo. O que importa aqui é quem lê o quê: o
desabafo só chega num cérebro em que ele confia, e fica selado no banco."""
import asyncio
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from solis import banco, cerebros, conversa_voz, main, memoria, ollama, personalidades as p, psia, roteador, transcricao

FRASES = json.loads((Path(__file__).parent / 'dados' / 'intimo.json').read_text(encoding='utf-8'))
DESABAFO = 'briguei com meu pai hoje e tô me sentindo um lixo'


@pytest.fixture(autouse=True)
def limpo():
    psia._conferidas.clear()


@pytest.fixture
def nuvem(monkeypatch):
    """Todos os cérebros de pé, na ordem Groq, Claude, local. `pedidos`: o que cada um recebeu."""
    pedidos, fora = [], set()
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'claude', 'local'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda nome: nome not in fora)

    async def abrir(nome, sistema, prompt, etapas=None, sessao=None, **k):
        pedidos.append({'cerebro': nome, 'prompt': sistema + prompt, 'sessao': sessao})
        if nome in fora:
            raise cerebros.CerebroFalhou('fora')

        async def fluxo():
            yield RESPOSTA['texto']
        return fluxo()
    monkeypatch.setattr(cerebros, 'abrir', abrir)

    async def local(*a, **k):
        if 'local' in fora:
            raise ollama.OllamaIndisponivel()
        pedidos.append({'cerebro': 'local', 'prompt': str(a), 'sessao': None})

        async def fluxo():
            yield RESPOSTA['texto']
        return fluxo()
    monkeypatch.setattr(ollama, 'conversar', local)

    async def depois(*a, **k):
        pass
    monkeypatch.setattr(main, '_depois', depois)
    RESPOSTA['texto'] = 'Tô aqui.'
    return type('N', (), {'pedidos': pedidos, 'fora': fora})


RESPOSTA = {'texto': 'Tô aqui.'}


def mandar(texto, conversa=None, **k):
    c = TestClient(main.app)
    conversa = conversa or c.post('/conversas').json()['id']
    r = c.post(f'/conversas/{conversa}/mensagens', json={'modelo': 'm', 'texto': texto, **k})
    linhas = [json.loads(l) for l in r.text.splitlines()]
    return conversa, linhas


# — reconhecer —

@pytest.mark.parametrize('parte', ['ajuste', 'prova', 'prova2', 'prova3'])
def test_reconhece_o_desabafo_e_deixa_passar_o_comum(parte):
    """Um piso, e não a nota: 'prova3' reconheceu 28 de 30 antes de ser vista (docs/ESCRITORIO.md)."""
    f = FRASES[parte]
    achou = [t for t in f['intimo'] if psia.intimo(t) or psia.talvez(t)]
    assert len(achou) >= 0.95 * len(f['intimo'])
    assert not [t for t in f['comum'] if psia.intimo(t)]                       # a regra sozinha não erra
    assert sum(map(psia.talvez, f['comum'])) <= 0.1 * len(f['comum'])          # e quase nada comum vai pro PC conferir


@pytest.mark.parametrize('frase, quem', [
    ('PSIA, posso te contar uma coisa?', 'psia'), ('chama a Pisia', 'psia'), ('Solis, quero falar com a PSIA', 'psia'),
    ('preciso desabafar', 'psia'), (DESABAFO, 'psia'), ('não durmo de ansiedade', 'psia'),
    ('tô esgotado com o meu trabalho', 'eva'), ('tô desanimado com o treino da academia', 'ed'), ('Eva, tô triste', 'eva'),
])
def test_quem_atende(frase, quem):
    assert p.quem(frase) == quem


def test_a_suspeita_e_conferida_no_pc_e_a_duvida_guarda(monkeypatch):
    pedidas = []

    async def responder(modelo, instrucao, texto, transporte=None, pensar=None):
        pedidas.append(texto)
        if texto.startswith('fora'):
            raise ollama.OllamaIndisponivel()
        return 'NÃO.' if 'clicar' in texto else 'SIM'
    monkeypatch.setattr(ollama, 'responder_texto', responder)
    monkeypatch.setattr(ollama, 'fora', lambda: False)
    eh = lambda t: asyncio.run(psia.eh_intimo(t))
    assert eh('meu avô tá internado') and not eh('tô cansado de clicar nisso')
    assert not eh('que horas são?') and eh(DESABAFO)                           # nem a comum nem a óbvia gastam o modelo
    assert pedidas == ['meu avô tá internado', 'tô cansado de clicar nisso']
    monkeypatch.setattr(ollama, 'fora', lambda: True)
    assert eh('eu queria ter coragem') and len(pedidas) == 2                   # sem o modelo, vale o lado seguro


# — quem lê —

def test_o_desabafo_vai_pro_claude_e_nunca_pra_groq(nuvem):
    conversa, linhas = mandar(DESABAFO)
    assert [x['cerebro'] for x in nuvem.pedidos] == ['claude']
    assert next(l for l in linhas if l.get('etapa') == 'personalidade')['quem'] == 'psia'
    # Sem a sessão do CLI, que ficaria em texto aberto no disco.
    assert nuvem.pedidos[0]['sessao']['sem_rastro'] and not nuvem.pedidos[0]['sessao'].get('id')
    assert [(m['papel'], m['privada'], m['intima']) for m in banco.mensagens(conversa)] == [('pessoa', True, True), ('solis', True, True)]


def test_a_conversa_que_volta_ao_comum_nao_leva_o_desabafo_junto(nuvem):
    conversa, _ = mandar(DESABAFO)
    mandar('Solis, qual a capital da Austrália?', conversa)
    mandar('volta pro Solis', conversa)
    mandar('qual a capital da França?', conversa)
    assert nuvem.pedidos[-1]['cerebro'] == 'groq'
    assert 'lixo' not in nuvem.pedidos[-1]['prompt'] and 'briguei' not in nuvem.pedidos[-1]['prompt']


def test_a_psia_lembra_e_os_outros_nao(nuvem):
    a = banco.nova_conversa()
    banco.adicionar_memoria('Tem medo de decepcionar o pai.', 'Família', False, a, intima=True, area='psia')
    banco.adicionar_memoria('Conta no banco tal.', 'Banco', False, a, privada=True)
    conversa, _ = mandar(DESABAFO)
    assert 'medo de decepcionar' in nuvem.pedidos[-1]['prompt'] and 'Conta no banco' not in nuvem.pedidos[-1]['prompt']
    mandar('qual a capital da França?')
    assert nuvem.pedidos[-1]['cerebro'] == 'groq' and 'decepcionar' not in nuvem.pedidos[-1]['prompt']
    mandar('/claude qual a capital da França?')
    assert nuvem.pedidos[-1]['cerebro'] == 'claude' and 'decepcionar' not in nuvem.pedidos[-1]['prompt']


def test_o_que_ela_notou_so_vai_pra_quem_ele_liberou(nuvem):
    """A observação (padroes.py) chega na conversa com ela, e só pelo cérebro de confiança."""
    banco.adicionar_observacao('Você perde o sono antes de reunião.', ['f1', 'f2', 'f3'])
    banco.mudar_observacao(1, 'certo')
    mandar(DESABAFO)
    assert nuvem.pedidos[-1]['cerebro'] == 'claude' and 'ele confirmou: Você perde o sono' in nuvem.pedidos[-1]['prompt']
    for comum in ('qual a capital da França?', '/claude qual a capital da França?', '/groq ' + DESABAFO):
        mandar(comum)
        assert 'perde o sono' not in nuvem.pedidos[-1]['prompt'], comum
    assert nuvem.pedidos[-1]['cerebro'] == 'groq'


def test_o_cadeado_manda_mais_que_a_psia(nuvem):
    conversa, _ = mandar(DESABAFO, privada=True)
    mandar('isso é privado: ' + DESABAFO)
    assert {x['cerebro'] for x in nuvem.pedidos} == {'local'}
    assert not any(m['intima'] for m in banco.mensagens(conversa))
    # E o que ficou trancado não chega no Claude pela conversa com ela.
    mandar('PSIA, o que você acha?', conversa)
    assert nuvem.pedidos[-1]['cerebro'] == 'claude' and 'lixo' not in nuvem.pedidos[-1]['prompt']


def test_sem_ninguem_de_confianca_ela_diz_e_nao_passa_adiante(nuvem):
    nuvem.fora |= {'claude', 'local'}
    _, linhas = mandar(DESABAFO)
    assert linhas[-1]['erro'] == 'psia_sem_cerebro' and 'groq' not in [x['cerebro'] for x in nuvem.pedidos]


def test_ele_libera_outro_cerebro_ou_nenhum(nuvem):
    c = TestClient(main.app)
    assert [x['id'] for x in c.get('/psia').json()['cerebros'] if x['confia']] == ['claude']
    c.put('/psia', json={'cerebros': ['codex', 'claude', 'local', 'inventado']})
    assert psia.ordem() == ['codex', 'claude', 'local']
    mandar(DESABAFO)
    assert nuvem.pedidos[-1]['cerebro'] == 'codex'
    c.put('/psia', json={'cerebros': []})
    mandar(DESABAFO)
    assert nuvem.pedidos[-1]['cerebro'] == 'local'
    assert c.put('/psia', json={}).status_code == 400


def test_o_que_foi_guardado_antes_de_ela_existir_tambem_nao_sai(nuvem):
    a = banco.nova_conversa()
    banco.adicionar_memoria('Sofre de ansiedade antes de prova.', 'Estudo', False, a)
    mandar('qual a capital da França?')
    assert nuvem.pedidos[-1]['cerebro'] == 'groq' and 'ansiedade' not in nuvem.pedidos[-1]['prompt']


# — o que fica —

def test_o_que_ela_aprende_nasce_selado_e_a_senha_fica_trancada(monkeypatch):
    async def extrair(*a, **k):
        return {'memorias': [{'texto': 'Brigou com o pai.', 'tema': 'Família', 'privada': False},
                             {'texto': 'A senha do cofre é 12.', 'tema': 'Senhas', 'privada': True}]}
    monkeypatch.setattr(memoria, 'extrair', extrair)
    a = banco.nova_conversa()
    m = banco.adicionar(a, 'pessoa', DESABAFO, intima=True)
    asyncio.run(memoria.aprender('m', a, DESABAFO, [], m, area='psia'))
    assert {x['texto']: (x['privada'], x['intima']) for x in banco.memorias()} == {
        'Brigou com o pai.': (True, True), 'A senha do cofre é 12.': (True, False)}
    assert banco.mensagens(a)[0]['intima']


def test_sem_o_ollama_o_desabafo_nao_ensina_pela_groq(monkeypatch):
    async def extrair(cerebro, *a, **k):
        assert cerebro == 'local'
        raise ollama.OllamaIndisponivel()
    monkeypatch.setattr(memoria, 'extrair', extrair)
    monkeypatch.setattr(memoria, 'na_nuvem', lambda: True)
    a = banco.nova_conversa()
    m = banco.adicionar(a, 'pessoa', DESABAFO, intima=True)
    asyncio.run(memoria.aprender('m', a, DESABAFO, [], m))
    assert banco.memorias() == []


def test_o_lembrete_feito_por_ferramenta_nasce_selado():
    from solis import corpo, olhos
    a = banco.nova_conversa()
    banco.adicionar(a, 'pessoa', DESABAFO, intima=True)
    asyncio.run(corpo._criar_lembrete({'texto': 'Ligar pro meu pai', 'dia': '', 'hora': ''}, olhos.Contexto(conversa=a)))
    b = banco.nova_conversa()
    banco.adicionar(b, 'pessoa', 'me lembra do pão')
    asyncio.run(corpo._criar_lembrete({'texto': 'Comprar pão', 'dia': '', 'hora': ''}, olhos.Contexto(conversa=b)))
    assert {t['texto']: t['privada'] for t in banco.tarefas()} == {'Ligar pro meu pai': True, 'Comprar pão': False}


# — a crise —

def test_na_crise_a_ajuda_chega_responda_quem_responder(nuvem):
    _, linhas = mandar('não quero mais viver')
    texto = ''.join(l.get('texto', '') for l in linhas if l.get('texto'))
    assert '188' in texto and '192' in texto and texto.startswith('Tô aqui.')
    RESPOSTA['texto'] = 'Você está seguro agora? O CVV atende no 188.'
    conversa, _ = mandar('eu queria morrer')
    assert banco.mensagens(conversa)[-1]['texto'].count('188') == 1            # ela já passou: não repete
    nuvem.fora |= {'claude', 'local'}
    conversa, linhas = mandar('penso em me matar')
    assert '188' in banco.mensagens(conversa)[-1]['texto'] and not any('erro' in l for l in linhas)


@pytest.mark.parametrize('frase', [
    'esse bug vai me matar de rir', 'mata o processo do node', 'o servidor morreu', 'tô morrendo de fome', 'quero morrer de rir com isso',
    'me machuquei no treino', 'me cortei fazendo a janta', 'queria morrer de tanto rir', 'quero me matar de trabalhar esse mês'])
def test_o_que_nao_e_crise(frase):
    assert not psia.crise(frase)


@pytest.mark.parametrize('frase', [
    'penso em me matar', 'eu queria morrer', 'não quero mais viver', 'tô com vontade de me cortar', 'me machuquei de propósito',
    'voltei a me cortar', 'preferia não ter nascido', 'quero acabar com a minha vida', 'queria morrer de uma vez'])
def test_o_que_e_crise(frase):
    assert psia.crise(frase) and psia.intimo(frase)


# — a voz —

@pytest.fixture
def ouvidos(monkeypatch):
    quem, dito = [], {'texto': ''}

    async def pequeno(audio):
        return dito['texto']

    async def groq(audio):
        quem.append('groq')
        return dito['texto']

    async def daqui(audio):
        quem.append('pc')
        return dito['texto']
    monkeypatch.setattr(transcricao, 'online', lambda: True)
    monkeypatch.setattr(transcricao, 'pequeno_disponivel', lambda: True)
    monkeypatch.setattr(transcricao, 'palavra', pequeno)
    monkeypatch.setattr(transcricao, 'nuvem', groq)
    monkeypatch.setattr(transcricao, '_local', daqui)
    return quem, dito


def test_a_fala_intima_e_transcrita_no_pc(ouvidos):
    quem, dito = ouvidos
    for tipo, texto in (('comando', DESABAFO), ('comando', 'que horas são'), ('frase', 'Solis, ' + DESABAFO), ('frase', 'Solis, que horas são')):
        dito['texto'] = texto
        asyncio.run(transcricao.escuta(tipo, b''))
    assert quem == ['pc', 'groq', 'pc', 'groq']


def test_enquanto_ele_fala_com_ela_nada_vai_pra_fora(ouvidos):
    quem, dito = ouvidos
    a = banco.nova_conversa()
    banco.guardar_personalidade(a, 'psia')
    banco.adicionar(a, 'pessoa', 'oi', intima=True)
    dito['texto'] = 'e aí ele foi embora'
    asyncio.run(transcricao.escuta('comando', b''))
    assert quem == ['pc']
    banco.adicionar(banco.nova_conversa(), 'pessoa', 'abre o Spotify')          # foi pra outra conversa
    dito['texto'] = 'aumenta o volume'
    asyncio.run(transcricao.escuta('comando', b''))
    assert quem == ['pc', 'groq']


def test_o_modo_conversa_responde_por_quem_ele_confia(monkeypatch):
    monkeypatch.setattr(cerebros, 'disponivel', lambda nome: True)
    vistos = []

    async def claude(sistema, prompt, etapas=None):
        vistos.append(sistema + prompt)
        yield 'Conta mais.'
    monkeypatch.setattr(cerebros, 'claude_sem_ferramentas', claude)
    a = banco.nova_conversa()
    banco.adicionar_memoria('Tem medo de falhar.', 'Medos', False, a, intima=True)
    assert asyncio.run(conversa_voz._responder_intimo(a, DESABAFO)) == ('Conta mais.', 'claude')
    assert 'medo de falhar' in vistos[0] and p.da_conversa(a) == 'psia'
    assert 'medo de falhar' not in conversa_voz.sistema(a)                     # o Gemini não lê
    conversa_voz.salvar_turno(a, 'e foi isso', 'Entendi.', 'claude')
    assert all(m['intima'] for m in banco.mensagens(a))


def test_a_voz_de_fora_nao_fala_a_conversa_intima():
    from solis import fala
    a = banco.nova_conversa()
    banco.adicionar(a, 'pessoa', DESABAFO, intima=True)
    assert fala.privado('Conta mais.', a)


def test_o_claude_abre_sem_guardar_a_sessao(monkeypatch):
    from solis import agente
    visto = {}

    async def falso(sistema, prompt, etapas=None, **k):
        visto.update(k)
        yield 'ok'
    monkeypatch.setattr(cerebros, 'USAR_AGENTE', True)
    monkeypatch.setattr(agente, 'claude', falso)

    async def rodar(sessao):
        return [x async for x in cerebros.claude('s', 'p', sessao=sessao)]
    asyncio.run(rodar({**psia.SEM_RASTRO, 'conversa': 7}))
    assert visto['sem_rastro'] is True and visto['ao_sessao'] is None and visto['conversa'] == 7
