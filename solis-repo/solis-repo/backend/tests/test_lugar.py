"""O lugar do Solis (lugar.py): o galpão mostra só o que está acontecendo de verdade."""
import asyncio

import pytest
from fastapi.testclient import TestClient
from test_agentes import cerebro, chamar  # noqa: F401 (o cérebro de mentira)

from solis import agentes, banco, lugar, main


@pytest.fixture(autouse=True)
def sem_voz():
    lugar.voz(None)
    lugar.avulsos.clear()


def atlas() -> dict:
    return next(a for a in lugar.agora()['agentes'] if a['nome'] == 'Atlas')


def test_parado_ninguem_finge():
    r = TestClient(main.app).get('/lugar').json()
    assert r['solis'] == {'estado': 'parado'}
    assert [a['nome'] for a in r['agentes']] == ['Manager', 'Atlas', 'Nexus', 'Athena', 'Sentinel', 'Argos']
    assert all(a['estado'] == 'parado' and 'gesto' not in a for a in r['agentes'])


def test_o_gesto_e_o_da_ultima_ferramenta(cerebro):  # noqa: F811
    vistos = []

    async def trabalha(conversa, etapas):
        vistos.append(atlas())
        etapas.marcar('cerebro', cerebro='groq')
        etapas.marcar('ferramenta', ferramenta='WebSearch', alvo='kokoro tts', ok=True, id='1')
        vistos.append(atlas())
        etapas.marcar('ferramenta', ferramenta='Read', alvo='notas.md', ok=True, id='2')
        vistos.append(atlas())
        etapas.marcar('aprovacao', id='c', ferramenta='Write', resumo='escrever relatorio.md')
        await asyncio.sleep(0)
        vistos.append(atlas())
        etapas.marcar('aprovacao_resposta', id='c', permitido=True)
        return 'Pronto.'
    cerebro.respostas['Atlas'] = trabalha
    chamar('Atlas', 'Compare duas vozes')
    pensa, busca, le, espera = vistos
    assert (pensa['estado'], pensa['gesto'], pensa['passos']) == ('trabalhando', 'pensar', 0)
    assert (busca['gesto'], busca['passo'], busca['cerebro']) == ('pesquisar', 'pesquisou kokoro tts', 'groq')
    assert le['gesto'] == 'ler' and le['pedido'] == 'Compare duas vozes' and le['conversa']
    assert espera['passo'].startswith('está esperando a aprovação')
    # Acabou: ele deixa de trabalhar, e o que fez continua dito.
    fim = atlas()
    assert fim['estado'] == 'feito' and 'gesto' not in fim and fim['ha'] < 5 and fim['pedido'] == 'Compare duas vozes'


def test_o_privado_aparece_sem_dizer_o_que_e(cerebro):  # noqa: F811
    vistos = []

    async def trabalha(conversa, etapas):
        etapas.marcar('ferramenta', ferramenta='Read', alvo='exame.pdf', ok=True, id='1')
        vistos.append(atlas())
        return 'Pronto.'
    cerebro.respostas['Atlas'] = trabalha
    asyncio.run(agentes.trabalhar(agentes.achar('Atlas'), 'Leia o meu exame', privada=True))
    assert vistos[0]['estado'] == 'trabalhando' and vistos[0]['gesto'] == 'ler' and vistos[0]['privada']
    for visto in (vistos[0], atlas()):
        assert not {'exame', 'Leia'} & set(str(visto).replace("'", ' ').replace('.', ' ').split())
        assert visto['pedido'] is None and visto['conversa'] is None


def test_o_solis_pensa_e_a_voz_vai_por_cima(cerebro, monkeypatch):  # noqa: F811
    c, vistos = TestClient(main.app), []

    async def depois(*a, **k):
        pass
    monkeypatch.setattr(main, '_depois', depois)

    async def trabalha(conversa, etapas):
        vistos.append(lugar.agora()['solis'])
        etapas.marcar('ferramenta', ferramenta='mcp__solis__ver_agenda', alvo='', ok=True, id='1')
        vistos.append(lugar.agora()['solis'])
        lugar.voz('falando')
        vistos.append(lugar.agora()['solis'])
        return 'Oi.'
    cerebro.respostas[None] = trabalha
    conversa = banco.nova_conversa()
    c.post(f'/conversas/{conversa}/mensagens', json={'texto': 'me explica como funciona um relógio de sol'})
    assert [(v['estado'], v['gesto']) for v in vistos] == [('pensando', 'pensar'), ('trabalhando', 'ler'), ('falando', 'ler')]


def test_a_voz_da_tela_vence_sozinha(monkeypatch):
    c = TestClient(main.app)
    assert c.post('/lugar/voz', json={'estado': 'ouvindo'}).json() == {'ok': True}
    assert lugar.agora()['solis']['estado'] == 'ouvindo'
    agora = lugar.time.time()
    monkeypatch.setattr(lugar.time, 'time', lambda: agora + lugar.VOZ_VALE + 1)
    assert lugar.agora()['solis']['estado'] == 'parado'
    c.post('/lugar/voz', json={'estado': 'dançando'})
    assert lugar._voz['estado'] is None


@pytest.mark.parametrize('ferramenta, gesto', [
    ('WebFetch', 'pesquisar'), ('mcp__navegador__browser_navigate', 'pesquisar'), ('Grep', 'ler'), ('mcp__solis__buscar_memoria', 'ler'),
    ('Bash', 'maquina'), ('PowerShell', 'maquina'), ('Edit', 'escrever'), ('mcp__solis__criar_lembrete', 'escrever'),
    ('mcp__solis__chamar_agente', 'conversar'), ('mcp__github__qualquer', 'pensar'), ('', 'pensar')])
def test_gestos(ferramenta, gesto):
    assert lugar.gesto(ferramenta) == gesto


def test_a_pesquisa_da_semana_mostra_o_atlas_trabalhando(monkeypatch):
    from solis import pesquisador
    vistos = []

    async def coletar(agora=None):
        vistos.append(atlas())
        return [], {}
    monkeypatch.setattr(pesquisador, 'coletar', coletar)
    with pytest.raises(pesquisador.Falhou):
        asyncio.run(pesquisador.rodar())
    assert (vistos[0]['estado'], vistos[0]['gesto']) == ('trabalhando', 'pesquisar')
    assert atlas()['estado'] == 'parado'


@pytest.mark.parametrize('predio', lugar.PREDIOS)
def test_cada_predio_e_servido_daqui(predio, tmp_path, monkeypatch):
    c = TestClient(main.app)
    monkeypatch.setenv(f'SOLIS_{predio.upper()}', str(tmp_path / predio))
    r = c.get(f'/{predio}/')
    assert r.status_code == 404 and (r.json()['erro'], r.json()['predio']) == ('predio_nao_instalado', predio)
    (tmp_path / predio / 'dados').mkdir(parents=True)
    (tmp_path / predio / 'index.html').write_text(f'<h1>{predio}</h1>', 'utf-8')
    (tmp_path / predio / 'dados' / 'malha0.bin').write_bytes(b'\0\1')
    (tmp_path / 'segredo.txt').write_text('não', 'utf-8')
    assert predio in c.get(f'/{predio}').text                                  # leva pra /<prédio>/
    assert c.get(f'/{predio}/dados/malha0.bin').content == b'\0\1'
    assert c.get(f'/{predio}/dados/nada.bin').json() == {'detail': 'Not Found'}
    assert c.get(f'/{predio}/..%2Fsegredo.txt').status_code == 404             # só de dentro da pasta
    assert c.get(f'/{predio}/%2e%2e/segredo.txt').status_code == 404


# — a casa do lago —
def test_a_estante_conta_por_assunto_e_o_privado_fica_no_bau():
    a = banco.nova_conversa()
    for texto, tema in (('Corre de manhã.', 'Hábitos'), ('Lê antes de dormir.', 'Hábito'), ('Toma café sem açúcar.', 'Hábitos'),
                        ('Estuda análise de dados.', 'Estudo')):
        banco.adicionar_memoria(texto, tema, False, a)
    banco.adicionar_memoria('Um segredo.', 'Saúde', True, a, privada=True)
    r = TestClient(main.app).get('/lugar/casa').json()
    assert [(x['nome'], x['quantas']) for x in r['assuntos']] == [('Hábitos', 3), ('Estudo', 1)]
    assert (r['total'], r['bau']) == (4, 1)
    assert r['recentes'][0]['texto'] == 'Estuda análise de dados.'
    assert 'segredo' not in str(r) and 'Saúde' not in str(r)


def test_o_que_a_psia_sabe_tem_um_vao_so_contado():
    a = banco.nova_conversa()
    banco.adicionar_memoria('Corre de manhã.', 'Hábitos', False, a)
    for texto in ('Tem medo de falhar com a família.', 'Sente falta do avô.'):
        banco.adicionar_memoria(texto, 'Família', False, a, intima=True)
    r = lugar.casa()
    assert [(x['nome'], x['quantas'], x.get('so_ela')) for x in r['assuntos']] == [('Por dentro', 2, True), ('Hábitos', 1, None)]
    assert (r['total'], r['bau']) == (3, 0)
    assert 'medo' not in str(r) and 'avô' not in str(r) and 'Família' not in str(r)


def test_a_estante_vazia_nao_inventa():
    assert lugar.casa() == {'total': 0, 'assuntos': [], 'recentes': [], 'bau': 0}


def test_corrigida_troca_a_antiga_e_e_contada():
    a = banco.nova_conversa()
    velha = banco.adicionar_memoria('Treina às 7h.', 'Treino', False, a)
    banco.adicionar_memoria('Treina às 19h.', 'Treino', True, a, substitui=velha)
    [treino] = lugar.casa()['assuntos']
    assert (treino['quantas'], treino['corrigidas']) == (1, 1)
    assert [m['texto'] for m in lugar.casa()['recentes']] == ['Treina às 19h.']


def test_o_que_o_navegador_ja_tem_nao_baixa_de_novo(tmp_path, monkeypatch):
    monkeypatch.setenv('SOLIS_LAGO', str(tmp_path))
    (tmp_path / 'index.html').write_text('lago', encoding='utf-8')
    (tmp_path / 'malha.bin').write_bytes(b'x' * 5000)
    c = TestClient(main.app)
    r = c.get('/lago/malha.bin')
    assert r.status_code == 200 and len(r.content) == 5000
    de_novo = c.get('/lago/malha.bin', headers={'If-None-Match': r.headers['etag']})
    assert de_novo.status_code == 304 and de_novo.content == b''
    (tmp_path / 'malha.bin').write_bytes(b'y' * 6000)  # refeito: baixa
    assert len(c.get('/lago/malha.bin', headers={'If-None-Match': r.headers['etag']}).content) == 6000


def test_a_lista_dos_lugares_diz_o_que_esta_instalado(tmp_path, monkeypatch):
    from solis import casa
    for p in lugar.PREDIOS:
        monkeypatch.setenv(f'SOLIS_{p.upper()}', str(tmp_path / p))
    (tmp_path / 'lago').mkdir()
    (tmp_path / 'lago' / 'index.html').write_text('<h1>lago</h1>', 'utf-8')
    r = TestClient(main.app).get('/predios').json()
    assert [x['id'] for x in r] == list(lugar.PREDIOS) and r[0]['id'] == 'lago'
    assert [x['id'] for x in r if x['instalado']] == ['lago']
    assert all(x['link'].startswith('https://claude.ai/artifact/') and x['nome'] and x['faz'] for x in r)
    assert casa._fica('/predios') and all(casa._fica(f'/{p}/index.html') for p in lugar.PREDIOS)   # com o Solis na nuvem, o 3D segue no PC
