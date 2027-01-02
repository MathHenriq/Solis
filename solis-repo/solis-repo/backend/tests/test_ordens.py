"""A ordem permanente (ordens.py): a tarefa agendada que vira entrega de um projeto, e o que pode entrar nele sem ele ver."""
import asyncio
import datetime as dt
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from solis import agendadas, banco, corpo, diario, entregas, historico, main, ordens
from test_entregas import PY, conserta, git, mundo, projeto, voltas  # noqa: F401 — os preparos são os mesmos

BASE = {'nome': 'Arrumar a soma', 'pedido': 'Confere se a soma está certa.', 'frequencia': 'diaria', 'hora': '03:00'}
CONFERE = f'{PY} -c "import soma; assert soma.soma(2, 3) == 5"'


@pytest.fixture
def cliente():
    with TestClient(main.app) as c:
        yield c


def ordem(projeto, sozinha=True, confere=CONFERE, **k):
    banco.guardar_combinado(projeto['id'], '', '', confere)
    a = banco.criar_agendada(BASE['nome'], BASE['pedido'], 'diaria', '03:00', None, None, '2027-01-03T03:00')
    ordens.guardar(a['id'], projeto['id'], k.get('pronta_quando', ''), k.get('so_em', ''), sozinha)
    return a


def rodar(a):
    """A hora chegou: nasce a entrega, e ela anda até o fim."""
    e = ordens.disparar(banco.agendada(a['id']), banco.ordem(a['id']))
    voltas()
    return banco.entrega(e['id'])


def test_a_que_passa_em_tudo_entra_sozinha_e_ele_sabe_no_resumo(projeto, mundo):
    mundo.faz = [conserta]
    a = ordem(projeto)
    e = rodar(a)
    pasta = Path(projeto['pasta'])
    assert e['estado'] == 'pronta' and 'a + b' in (pasta / 'soma.py').read_text() and git(pasta, 'status', '--porcelain') == ''
    assert e['titulo'] == 'Arrumar a soma' and 'comece a resposta com "Nada a fazer"' in mundo.pedidos[0]
    # Ninguém foi chamado de madrugada; fica no resumo do dia, e não conta como algo que ele aprovou.
    assert not mundo.avisos and banco.entregas_julgadas() == []
    agora = dt.datetime.now().astimezone()
    d = diario.juntar(agora - dt.timedelta(hours=1), agora + dt.timedelta(hours=1))
    assert 'Entrou no projeto sem precisar de você: "Arrumar a soma (Loja)"' in ' '.join(d['solis']['feito']) and not d['solis']['falhou']
    # Ele desfaz como qualquer outra, e aí conta contra quem fez.
    asyncio.run(entregas.desfazer(e['id']))
    assert 'a - b' in (pasta / 'soma.py').read_text() and [x['id'] for x in banco.entregas_julgadas()] == [e['id']]


def test_sem_ele_ligar_ela_espera_a_revisao(projeto, mundo):
    mundo.faz = [conserta]
    e = rodar(ordem(projeto, sozinha=False))
    assert e['estado'] == 'revisao' and e['motivo'] == '' and mundo.avisos[-1][0] == 'Pra você rever: Arrumar a soma'


def test_a_segunda_espera_a_primeira(projeto, mundo):
    mundo.faz = [conserta]
    a = ordem(projeto, sozinha=False)
    rodar(a)
    assert ordens.disparar(a, banco.ordem(a['id'])) is None and len(banco.entregas()) == 1


def test_nada_a_fazer_fecha_sem_chamar_ele(projeto, mundo):
    mundo.faz = [lambda p: '**Nada a fazer.** Olhei a soma, e ela está certa.', lambda p: 'Não consegui abrir o arquivo.']
    a = ordem(projeto)
    e = rodar(a)
    assert e['estado'] == 'descartada' and e['motivo'] == 'não havia nada pra mudar' and not mundo.avisos
    assert not banco.pasta_da_copia(e['id']).exists() and git(projeto['pasta'], 'branch') == '* main'
    assert banco.entregas_julgadas() == [] and historico.parecidas({**e, 'id': 0}) == []
    agora = dt.datetime.now(dt.timezone.utc)
    assert ordens.no_resumo((agora - dt.timedelta(hours=1)).isoformat(timespec='seconds'), (agora + dt.timedelta(hours=1)).isoformat(timespec='seconds'))[1] == ['Arrumar a soma (Loja)']
    # Não mudou nada, e não disse que não havia o que fazer: isso ele precisa ver.
    e = rodar(a)
    assert e['estado'] == 'revisao' and mundo.avisos


def _e(nome, texto):
    def faz(pasta):
        conserta(pasta)
        (pasta / nome).parent.mkdir(exist_ok=True)
        (pasta / nome).write_text(texto)
        return 'Pronto.'
    return faz


def _apaga(pasta):
    conserta(pasta)
    (pasta / 'LEIAME.md').unlink()
    return 'Pronto.'


@pytest.mark.parametrize('faz, porque', [
    (_e('test_soma.py', 'x = 1\n'), 'mexeu no que confere o projeto (test_soma.py)'),
    (_e('tests/novo.py', 'x = 1\n'), 'mexeu no que confere o projeto (tests/novo.py)'),
    (_e('package.json', '{"scripts": {"test": "exit 0"}}'), 'mexeu no que confere o projeto (package.json)'),
    (_e('segredo.py', "K = 'gsk_" + ''.join(chr(65 + i * 7 % 26) + chr(97 + i * 11 % 26) + str(i % 10) for i in range(17)) + "'\n"), 'há uma chave ou senha'),
    (_e('grande.txt', 'linha\n' * 12_000), 'grande demais'),
    (_apaga, 'apaga LEIAME.md'),
])
def test_na_duvida_vai_pra_ele_dizendo_por_que(projeto, mundo, faz, porque):
    (Path(projeto['pasta']) / 'LEIAME.md').write_text('oi')
    git(projeto['pasta'], 'add', '-A'), git(projeto['pasta'], 'commit', '-qm', 'leiame')
    mundo.faz = [faz]
    e = rodar(ordem(projeto))
    assert e['estado'] == 'revisao' and porque in e['motivo'] and 'Não entrou sozinha' in mundo.avisos[-1][1]
    assert 'a - b' in (Path(projeto['pasta']) / 'soma.py').read_text()


def test_dependencia_nova_entra_mas_o_comando_de_teste_nao_muda(projeto, mundo):
    (Path(projeto['pasta']) / 'package.json').write_text('{"scripts": {"test": "vitest"}, "dependencies": {"vite": "1"}}')
    git(projeto['pasta'], 'add', '-A'), git(projeto['pasta'], 'commit', '-qm', 'pacote')
    mundo.faz = [_e('package.json', '{"scripts": {"test": "vitest"}, "dependencies": {"vite": "2"}}'), lambda p: (p / 'package.json').write_text('{quebrado') and 'Pronto.']
    a = ordem(projeto)
    assert rodar(a)['estado'] == 'pronta'
    assert 'package.json' in rodar(a)['motivo']


def test_a_mesma_ia_conferindo_nao_basta(projeto, mundo, monkeypatch):
    mundo.faz = [conserta]
    original = entregas._conferir

    async def sozinha(*a):
        return {**await original(*a), 'mesma': True}
    monkeypatch.setattr(entregas, '_conferir', sozinha)
    assert 'não havia outra IA' in rodar(ordem(projeto))['motivo']


def test_mudanca_dele_sem_guardar_no_mesmo_arquivo_nao_e_atropelada(projeto, mundo):
    mundo.faz = [conserta]
    a = ordem(projeto)
    arquivo = Path(projeto['pasta']) / 'soma.py'
    arquivo.write_text(arquivo.read_text() + '# estou mexendo aqui\n')
    e = rodar(a)
    assert e['estado'] == 'revisao' and 'sem guardar' in e['motivo'] and '# estou mexendo aqui' in arquivo.read_text()


def test_fora_dos_lugares_permitidos_volta_pra_quem_fez(projeto, mundo):
    def volta(pasta):
        (pasta / 'outro.py').unlink()
        return 'Tirei.'
    mundo.faz = [_e('outro.py', 'x = 1\n'), volta]
    e = rodar(ordem(projeto, so_em='soma.py, docs/'))
    assert 'Mexa só em: soma.py, docs/.' in mundo.pedidos[0] and 'você mexeu em outro.py' in mundo.pedidos[1]
    assert e['estado'] == 'pronta' and e['tentativas'] == 2


@pytest.mark.parametrize('caminho, ok', [('docs/a/b.md', True), ('LEIAME.md', True), ('a/LEIAME.md', True), ('src/app.js', True), ('src/app.ts', False), ('docsx/a', False), ('/docs/a', False)])
def test_os_lugares(caminho, ok):
    assert ordens._dentro(caminho, ordens._itens('docs, ./*.md; src/*.js')) is ok


def test_pela_tela(cliente, projeto):
    r = cliente.post('/agendadas', json={**BASE, 'projeto': projeto['id'], 'sozinha': True})
    assert r.status_code == 400 and 'comando que confere' in r.json()['motivo'] and not banco.agendadas()
    assert cliente.post('/agendadas', json={**BASE, 'projeto': 99}).status_code == 400
    assert cliente.post('/agendadas', json={**BASE, 'projeto': projeto['id'], 'so_em': '../fora'}).status_code == 400
    banco.guardar_combinado(projeto['id'], '', '', CONFERE)
    a = cliente.post('/agendadas', json={**BASE, 'projeto': projeto['id'], 'so_em': 'docs/\n*.md', 'sozinha': True}).json()
    assert a['ordem'] == {'projeto': {'id': projeto['id'], 'nome': 'Loja'}, 'pronta_quando': '', 'so_em': 'docs/, *.md', 'sozinha': True, 'ultima': None}
    # O interruptor da lista não manda o projeto, e não tira a tarefa dele.
    assert cliente.put(f'/agendadas/{a["id"]}', json={**BASE, 'ativa': False}).json()['ordem']['sozinha']
    r = cliente.post(f'/agendadas/{a["id"]}/rodar').json()
    assert r['conversa'] is None and banco.entrega(r['entrega'])['projeto'] == projeto['id']
    assert cliente.post(f'/agendadas/{a["id"]}/rodar').status_code == 409
    assert cliente.get(f'/entregas/{r["entrega"]}').json()['ordem'] == {'agendada': a['id'], 'nome': BASE['nome'], 'fim': ''}
    assert cliente.get('/agendadas').json()['agendadas'][0]['ordem']['ultima']['id'] == r['entrega']
    assert cliente.put(f'/agendadas/{a["id"]}', json={**BASE, 'projeto': None}).json()['ordem'] is None


def test_o_relogio_cria_a_entrega(projeto, monkeypatch):
    a = ordem(projeto)
    monkeypatch.setattr(agendadas, 'vencidas', lambda agora: [banco.agendada(a['id'])])

    async def uma_volta():
        t = asyncio.create_task(main._vigiar_agendadas())
        await asyncio.sleep(0.05)
        t.cancel()
    asyncio.run(uma_volta())
    assert [e['titulo'] for e in banco.entregas(projeto['id'])] == ['Arrumar a soma'] and banco.agendada(a['id'])['ultima']
    assert not banco.conversas()


def test_apagar_o_projeto_ou_a_ordem(cliente, projeto):
    a = ordem(projeto)
    e = ordens.disparar(a, banco.ordem(a['id']))
    banco.apagar_agendada(a['id'])
    assert banco.ordem_da_entrega(e['id']) is None and banco.entrega(e['id'])['estado'] == 'fila'  # vira uma como as outras
    ordem(projeto)
    comum = banco.criar_agendada('Notícias', 'Resume', 'diaria', '08:00', None, None, None)
    assert cliente.delete(f'/projetos/{projeto["id"]}').json()['ok']
    assert [x['id'] for x in banco.agendadas()] == [comum['id']]


@pytest.mark.parametrize('fala, lugares', [
    ('Toda segunda às 8, confere os tempos. Só pode mexer no receitas.json.', 'receitas.json'), ('mexe só em docs/ e no README.md, por favor', 'docs/, README.md'),
    ('Só mude src/precos.json e *.md', 'src/precos.json, *.md'), ('atualiza o receitas.json todo dia', ''), ('só quero isso uma vez', ''), ('só mexe no que precisar', '')])
def test_o_limite_que_ele_disse_vale_mesmo_se_o_modelo_esquecer(projeto, fala, lugares):
    from solis import olhos
    assert ordens.lugares_ditos(fala) == lugares
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', fala)
    asyncio.run(corpo._agendar_tarefa({**BASE, 'projeto': 'loja'}, olhos.Contexto(conversa=c)))
    assert banco.ordem(banco.agendadas()[0]['id'])['so_em'] == lugares


def test_pela_conversa_nunca_entra_sozinha(projeto):
    banco.guardar_combinado(projeto['id'], '', '', CONFERE)
    r = asyncio.run(corpo._agendar_tarefa({**BASE, 'projeto': 'loja', 'so_em': 'docs/', 'sozinha': True}))
    assert 'ele revê antes de entrar. Ela só mexe em docs/.' in r
    o = banco.ordem(banco.agendadas()[0]['id'])
    assert o['projeto'] == projeto['id'] and o['so_em'] == 'docs/' and o['sozinha'] is False
    assert 'não sei qual projeto' in asyncio.run(corpo._agendar_tarefa({**BASE, 'projeto': 'foguete'})) and len(banco.agendadas()) == 1
