"""As entregas (entregas.py): o trabalho de um projeto numa cópia separada, que se confere, que segue sozinho depois de uma
queda, e que só entra no projeto com o aceite dele. O git é o de verdade; os cérebros são de mentira."""
import asyncio
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from solis import agentes, aprovacoes, avisos, banco, cerebros, entregas, licoes, main, mesa, roteador

PY = f'"{sys.executable}"'


def git(pasta, *args):
    return subprocess.run(['git', '-C', str(pasta), *args], check=True, capture_output=True, text=True).stdout.strip()


@pytest.fixture
def projeto(tmp_path):
    pasta = tmp_path / 'loja'
    pasta.mkdir()
    (pasta / 'soma.py').write_text('def soma(a, b):\n    return a - b\n')
    (pasta / 'LEIAME.md').write_text('Uma loja.\n')
    git(pasta, 'init', '-q', '-b', 'main')
    git(pasta, 'config', 'user.email', 'ele@exemplo.com')
    git(pasta, 'config', 'user.name', 'Ele')
    git(pasta, 'add', '-A')
    git(pasta, 'commit', '-qm', 'a primeira')
    return banco.criar_projeto('Loja', '', str(pasta))


class Mundo:
    """Quem faz (cada vez, uma função que mexe na cópia e devolve o texto) e quem confere (cada vez, um JSON)."""
    def __init__(self):
        self.faz, self.confere, self.pedidos, self.ordens, self.vistos, self.avisos = [], [], [], [], [], []


@pytest.fixture
def mundo(monkeypatch):
    m = Mundo()
    monkeypatch.setattr(roteador, '_ordem', lambda: ['claude', 'groq', 'local'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda nome: cerebros.pausa(nome) is None)
    monkeypatch.setattr(cerebros, '_fora_ate', {})

    async def responder(ordem, modelo, conversa, historico, memorias, trechos, resumo, mensagem, etapas, **k):
        m.pedidos.append(mensagem)
        m.ordens.append(ordem)
        m.etapas = etapas
        passo = m.faz.pop(0) if m.faz else (lambda pasta: 'Nada a fazer.')
        if isinstance(passo, Exception):
            raise roteador.NinguemRespondeu(ordem, {ordem[0]: passo})
        r = passo(Path(banco.projeto_da_conversa(conversa)['pasta']))

        async def fluxo():
            yield (await r) if asyncio.iscoroutine(r) else r
        return fluxo(), ordem[0]
    monkeypatch.setattr(roteador, 'responder', responder)

    async def perguntar(nome, sistema, prompt):
        m.vistos.append((nome, prompt))
        r = m.confere.pop(0) if m.confere else {'pronta': True, 'falta': [], 'resumo': 'Mudou o que foi pedido.'}
        if isinstance(r, Exception):
            raise r
        return json.dumps(r)
    monkeypatch.setattr(mesa, 'perguntar', perguntar)

    async def mostrar(titulo, texto, tag, **k):
        m.avisos.append((titulo, k.get('inteiro') or texto, k.get('tipo')))
        return True
    monkeypatch.setattr(avisos, 'mostrar', mostrar)
    return m


def conserta(pasta):
    (pasta / 'soma.py').write_text('def soma(a, b):\n    return a + b\n')
    return 'Consertei a soma.'


async def _aceitar(id_):
    d = await entregas.aceitar(id_)
    await asyncio.gather(*licoes.tarefas)
    return d


async def _voltas(n=1, agora=None):
    for _ in range(n):
        entregas.andar(agora)
        while entregas._fazendo:
            await asyncio.gather(*entregas._fazendo.values())
            await asyncio.sleep(0)


def voltas(n=1, agora=None):
    asyncio.run(_voltas(n, agora))


def uma(projeto, pedido='A soma está subtraindo. Conserta.', **k):
    return entregas.criar(projeto['id'], pedido, **k)[0]


# — O caminho feliz ————————————————————————————————————————————————————————————————————————————————
def test_faz_numa_copia_confere_e_so_entra_com_o_aceite(projeto, mundo):
    banco.guardar_combinado(projeto['id'], 'Vender bolo.', '', f'{PY} -c "import soma; assert soma.soma(2, 3) == 5"')
    # Antes dela, a conferência já falhava (é o defeito que ela conserta): por isso o teste certo vem com a entrega.
    mundo.faz = [conserta]
    e = uma(projeto, pronta_quando='soma(2, 3) dá 5')
    assert e['estado'] == 'fila' and e['titulo'] == 'A soma está subtraindo'
    voltas()
    e = banco.entrega(e['id'])
    assert e['estado'] == 'revisao' and e['feita_por'] == 'claude' and e['tentativas'] == 1
    c = e['conferida']
    assert c['pronta'] and c['passou'] and c['por'] == 'groq' and not c['mesma'] and c['mudou'] == 1
    # A pasta dele não mudou, e a IA recebeu o porquê, o pronta quando e a regra do git.
    pasta = Path(projeto['pasta'])
    assert 'a - b' in (pasta / 'soma.py').read_text() and git(pasta, 'status', '--porcelain') == ''
    assert 'Vender bolo.' in mundo.pedidos[0] and 'soma(2, 3) dá 5' in mundo.pedidos[0] and 'Não mexa no git' in mundo.pedidos[0]
    assert entregas.mudancas(e) == [{'caminho': 'soma.py', 'status': 'M', 'mais': 1, 'menos': 1, 'binario': False}]
    assert '+    return a + b' in entregas.diff(e, 'soma.py')
    assert mundo.avisos[-1][0] == 'Pra você rever: A soma está subtraindo'
    # O agente aparece como quem trabalhou, e a conversa dela não enche os Recentes.
    assert banco.vez_da_conversa(e['conversa'])['agente'] == agentes.achar('Nexus')['id']
    assert e['conversa'] not in [x['id'] for x in banco.conversas()]

    e = asyncio.run(entregas.aceitar(e['id']))
    assert e['estado'] == 'pronta' and git(pasta, 'rev-parse', 'HEAD') == e['commit_final']
    assert 'a + b' in (pasta / 'soma.py').read_text() and git(pasta, 'status', '--porcelain') == ''
    assert git(pasta, 'log', '--format=%s|%an').splitlines() == ['A soma está subtraindo|Ele', 'a primeira|Ele']
    assert 'feita com Claude' in git(pasta, 'log', '-1', '--format=%b')
    # A cópia e o ramo saíram; a conversa volta a pedir, na pasta do projeto.
    assert not banco.pasta_da_copia(e['id']).exists() and git(pasta, 'branch') == '* main'
    onde = banco.projeto_da_conversa(e['conversa'])
    assert (onde['pasta'], onde['modo']) == (str(pasta), 'pedir')


def test_o_que_falta_volta_pra_quem_fez_com_a_lista(projeto, mundo):
    def pela_metade(pasta):
        (pasta / 'soma.py').write_text('def soma(a, b):\n    return a * b\n')
        return 'Pronto.'
    mundo.faz = [pela_metade, conserta]
    mundo.confere = [{'pronta': False, 'falta': ['soma.py multiplica em vez de somar'], 'resumo': ''}]
    e = uma(projeto)
    voltas()
    e = banco.entrega(e['id'])
    assert e['estado'] == 'revisao' and e['tentativas'] == 2 and e['conferida']['pronta']
    assert 'Groq' in mundo.pedidos[1] and 'multiplica em vez de somar' in mundo.pedidos[1]
    assert len(banco.mensagens(e['conversa'])) == 4  # a mesma conversa: ela lembra do que fez


def test_os_testes_que_quebraram_voltam_com_a_saida_sem_gastar_quem_confere(projeto, mundo):
    (Path(projeto['pasta']) / 'confere.py').write_text('import soma\nassert soma.soma(0, 0) == 0, "o zero quebrou"\n')
    git(projeto['pasta'], 'add', '-A')
    git(projeto['pasta'], 'commit', '-qm', 'o teste')
    banco.guardar_combinado(projeto['id'], '', '', f'{PY} confere.py')

    def quebra(pasta):
        (pasta / 'soma.py').write_text('def soma(a, b):\n    return 7\n')
        return 'Pronto.'
    mundo.faz = [quebra, conserta]
    e = uma(projeto)
    voltas()
    e = banco.entrega(e['id'])
    assert 'o zero quebrou' in mundo.pedidos[1] and e['conferida']['pronta'] and e['tentativas'] == 2
    assert len(mundo.vistos) == 1  # a IA que confere só leu a que passou nos testes


def test_depois_de_tres_vezes_ela_chama_ele_e_diz_o_que_falta(projeto, mundo):
    mundo.faz = [lambda p, i=i: (p / 'soma.py').write_text(f'# {i}\n') and 'Pronto.' for i in range(5)]
    mundo.confere = [{'pronta': False, 'falta': ['a função sumiu'], 'resumo': ''}] * 5
    e = uma(projeto)
    voltas()
    e = banco.entrega(e['id'])
    assert e['estado'] == 'revisao' and e['tentativas'] == entregas.TENTATIVAS and not e['conferida']['pronta']
    assert len(mundo.pedidos) == entregas.TENTATIVAS and 'Ainda falta: a função sumiu' in mundo.avisos[-1][1]


def test_o_teste_que_ja_falhava_antes_nao_e_culpa_dela(projeto, mundo):
    banco.guardar_combinado(projeto['id'], '', '', f'{PY} -c "raise SystemExit(1)"')
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    c = banco.entrega(e['id'])['conferida']
    assert c['ja_falhava'] and c['passou'] is False and c['pronta'] and len(mundo.pedidos) == 1
    assert 'já falhavam antes' in mundo.vistos[0][1]


def test_sem_mudar_nada_ela_mostra_a_resposta_e_nao_finge(projeto, mundo):
    e = uma(projeto)
    voltas()
    e = banco.entrega(e['id'])
    assert e['estado'] == 'revisao' and e['conferida']['mudou'] == 0 and not e['conferida']['pronta'] and not mundo.vistos
    assert 'Nenhum arquivo mudou' in mundo.avisos[-1][1]
    with pytest.raises(entregas.NaoDeu, match='não mudou nenhum arquivo'):
        asyncio.run(entregas.aceitar(e['id']))


def test_se_so_ha_uma_ia_ela_mesma_confere_e_isso_aparece(projeto, mundo, monkeypatch):
    monkeypatch.setattr(roteador, '_ordem', lambda: ['claude', 'local'])
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    c = banco.entrega(e['id'])['conferida']
    assert c['por'] == 'claude' and c['mesma']


def test_ninguem_pra_conferir_vai_pra_ele_sem_dizer_que_esta_pronta(projeto, mundo):
    mundo.faz, mundo.confere = [conserta], [RuntimeError('x'), RuntimeError('y')]
    e = uma(projeto)
    voltas()
    e = banco.entrega(e['id'])
    assert e['estado'] == 'revisao' and not e['conferida']['pronta'] and e['conferida']['por'] is None
    assert 'Ninguém conseguiu conferir' in mundo.avisos[-1][1]


def test_quem_confere_no_limite_do_minuto_e_esperado(projeto, mundo, monkeypatch):
    monkeypatch.setattr(roteador, 'com_corpo', lambda c: c == 'groq')

    async def dorme(segundos, _de_verdade=asyncio.sleep):
        cerebros._fora_ate.clear()
        await _de_verdade(0)

    async def perguntar(nome, sistema, prompt):
        mundo.vistos.append(nome)
        if len(mundo.vistos) == 1:
            cerebros.pausar(nome, time.time() + 3)
            raise cerebros.CerebroFalhou('o limite grátis acabou')
        return json.dumps({'pronta': True, 'falta': [], 'resumo': 'Certo.'})
    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    monkeypatch.setattr(mesa.asyncio, 'sleep', dorme)
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    c = banco.entrega(e['id'])['conferida']
    assert mundo.vistos == ['groq', 'groq'] and c['pronta'] and not c['mesma']  # esperou a outra, em vez de quem fez conferir a si mesma


# — Não se perde ———————————————————————————————————————————————————————————————————————————————————
def test_a_cota_acabou_ela_espera_e_segue_de_onde_parou(projeto, mundo):
    volta = time.time() + 3600

    def metade_e_cai(pasta):
        (pasta / 'comeco.txt').write_text('a primeira parte\n')
        cerebros.pausar('claude', volta, 'a cota acabou')
        raise RuntimeError('caiu no meio')

    async def cai(pasta):
        metade_e_cai(pasta)
    mundo.faz = [cai, lambda p: conserta(p) + (p / 'comeco.txt').read_text()]
    e = uma(projeto, cerebro='claude', so_ele=True)
    voltas()
    e = banco.entrega(e['id'])
    assert e['estado'] == 'esperando' and e['volta'] == pytest.approx(volta + 5, abs=1) and 'a cota acabou' in e['motivo']
    assert mundo.avisos[-1][0].startswith('Entrega em espera') and 'Sigo sozinho' in mundo.avisos[-1][1]
    voltas()  # ainda não é hora
    assert len(mundo.pedidos) == 1
    cerebros.retomar('claude')
    voltas(2, agora=volta + 10)
    e = banco.entrega(e['id'])
    assert e['estado'] == 'revisao' and mundo.ordens == [['claude'], ['claude']]
    assert 'Você parou no meio' in mundo.pedidos[1] and 'A soma está subtraindo' in mundo.pedidos[1]
    assert {x['caminho'] for x in entregas.mudancas(e)} == {'soma.py', 'comeco.txt'}  # o que fez antes ficou


def test_sem_escolha_outro_cerebro_assume(projeto, mundo):
    cerebros.pausar('claude', time.time() + 3600, 'a cota acabou')
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    assert banco.entrega(e['id'])['estado'] == 'revisao'


def test_ninguem_respondeu_tenta_de_novo_com_folga_e_um_dia_desiste(projeto, mundo):
    mundo.faz = [cerebros.CerebroFalhou('fora do ar')] * 20
    e = uma(projeto)
    agora, esperas = time.time(), []
    for _ in range(entregas.QUEDAS_MAX + 1):
        voltas(1, agora)
        x = banco.entrega(e['id'])
        if x['estado'] == 'esperando':
            esperas.append(round(x['volta'] - time.time()))
            agora = x['volta'] + 1
    assert x['estado'] == 'parada' and esperas == [10, 20, 40, 80, 160, 300][:len(esperas)] and len(esperas) == entregas.QUEDAS_MAX
    assert mundo.avisos[-1][2] == 'falha'
    mundo.faz = [conserta]
    entregas.comecar(e['id'])
    voltas()
    assert banco.entrega(e['id'])['estado'] == 'revisao'


def test_o_servidor_caiu_no_meio_ela_volta_pra_fila(projeto, mundo):
    e = uma(projeto)

    async def cai():
        async def trava(pasta):
            (pasta / 'meio.txt').write_text('metade')
            await asyncio.sleep(60)
        mundo.faz = [lambda p: trava(p)]
        entregas.andar()
        for _ in range(400):
            await asyncio.sleep(0.01)
            if (banco.pasta_da_copia(e['id']) / 'meio.txt').exists():
                break
        for t in [*entregas._fazendo.values(), *main._tarefas]:
            t.cancel()
        await asyncio.gather(*main._tarefas, return_exceptions=True)
        await asyncio.sleep(0.05)
    asyncio.run(cai())
    entregas._fazendo.clear()
    assert banco.entrega(e['id'])['estado'] == 'fazendo'  # é o que o banco dizia quando caiu
    assert entregas.retomar() == 1
    mundo.faz = [conserta]
    voltas()
    x = banco.entrega(e['id'])
    assert x['estado'] == 'revisao' and 'Você parou no meio' in mundo.pedidos[-1]
    assert (banco.pasta_da_copia(e['id']) / 'meio.txt').read_text() == 'metade'


def test_parar_no_meio_guarda_o_que_ha(projeto, mundo):
    e = uma(projeto)

    async def vai():
        async def demora(pasta):
            (pasta / 'meio.txt').write_text('metade')
            await asyncio.sleep(60)
            return 'x'
        mundo.faz = [lambda p: demora(p)]
        entregas.andar()
        while not (banco.pasta_da_copia(e['id']) / 'meio.txt').exists():
            await asyncio.sleep(0.01)
        entregas.parar(e['id'])
        await asyncio.wait_for(asyncio.gather(*entregas._fazendo.values()), 5)
    asyncio.run(vai())
    x = banco.entrega(e['id'])
    assert x['estado'] == 'parada' and x['motivo'] == 'você parou' and not mundo.avisos
    assert [c['caminho'] for c in entregas.mudancas(x)] == ['meio.txt']


def test_parar_mata_o_comando_e_os_filhos(projeto):
    import threading
    parar = threading.Event()
    threading.Timer(0.3, parar.set).start()
    t0 = time.monotonic()
    ok, saida = entregas._rodar(f'{PY} -c "import time; print(1, flush=True); time.sleep(30)"', Path(projeto['pasta']), parar)
    assert not ok and 'Foi parado' in saida and time.monotonic() - t0 < 5


# — A revisão ——————————————————————————————————————————————————————————————————————————————————————
def test_o_comentario_dele_volta_com_o_arquivo_e_a_linha(projeto, mundo):
    mundo.faz = [conserta, lambda p: (p / 'soma.py').write_text('def soma(x, y):\n    return x + y\n') and 'Troquei os nomes.']
    e = uma(projeto)
    voltas()
    with pytest.raises(entregas.NaoDeu, match='escreva o que mudar'):
        entregas.devolver(e['id'], ' ', [{'arquivo': 'soma.py', 'linha': 1, 'texto': ' '}])
    entregas.devolver(e['id'], 'Quase.', [{'arquivo': 'soma.py', 'linha': 1, 'texto': 'usa x e y'}])
    voltas()
    assert mundo.pedidos[1].startswith('O usuário reviu e pediu:\nQuase.\n- soma.py:1: usa x e y')
    assert 'x + y' in entregas.diff(banco.entrega(e['id']))


def test_descartar_apaga_a_copia_e_nao_toca_no_projeto(projeto, mundo):
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    asyncio.run(entregas.descartar(e['id']))
    assert banco.entrega(e['id'])['estado'] == 'descartada' and not banco.pasta_da_copia(e['id']).exists()
    assert git(projeto['pasta'], 'branch') == '* main' and 'a - b' in (Path(projeto['pasta']) / 'soma.py').read_text()


def test_mudancas_dele_sem_guardar_no_mesmo_arquivo_nao_sao_atropeladas(projeto, mundo):
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    pasta = Path(projeto['pasta'])
    (pasta / 'soma.py').write_text('o rascunho dele\n')
    with pytest.raises(entregas.NaoDeu, match='soma.py'):
        asyncio.run(entregas.aceitar(e['id']))
    assert (pasta / 'soma.py').read_text() == 'o rascunho dele\n' and banco.entrega(e['id'])['estado'] == 'revisao'
    # Noutro arquivo, não atrapalha: o rascunho fica e a entrega entra.
    git(pasta, 'checkout', '--', 'soma.py')
    (pasta / 'LEIAME.md').write_text('o rascunho dele\n')
    assert asyncio.run(entregas.aceitar(e['id']))['estado'] == 'pronta'
    assert (pasta / 'LEIAME.md').read_text() == 'o rascunho dele\n' and 'a + b' in (pasta / 'soma.py').read_text()


def test_o_projeto_andou_no_mesmo_lugar_ela_junta_sozinha(projeto, mundo):
    def junta(pasta):
        assert '<<<<<<<' in (pasta / 'soma.py').read_text()
        (pasta / 'soma.py').write_text('def soma(a, b):\n    """Dele."""\n    return a + b\n')
        return 'Juntei.'
    mundo.faz = [conserta, lambda p: 'Já está junto.', junta]
    e = uma(projeto)
    voltas()
    pasta = Path(projeto['pasta'])
    (pasta / 'soma.py').write_text('def soma(a, b):\n    """Dele."""\n    return a - b  # errado\n')
    git(pasta, 'commit', '-qam', 'o dele')
    x = asyncio.run(entregas.aceitar(e['id']))
    assert x['estado'] == 'fila' and 'mesmos lugares' in x['motivo']
    voltas()  # a primeira vez deixa as marcas: o Solis vê em código, e devolve
    assert 'marcas de conflito' in mundo.pedidos[2]
    x = banco.entrega(e['id'])
    assert x['estado'] == 'revisao' and [c['caminho'] for c in entregas.mudancas(x)] == ['soma.py']
    x = asyncio.run(entregas.aceitar(e['id']))
    assert x['estado'] == 'pronta' and git(pasta, 'log', '--format=%s').splitlines() == ['A soma está subtraindo', 'o dele', 'a primeira']
    assert '"""Dele."""' in (pasta / 'soma.py').read_text()


def test_juntas_elas_quebram_e_isso_e_visto_antes_de_entrar(projeto, mundo, monkeypatch):
    """Cada uma passava sozinha."""
    monkeypatch.setattr(entregas, 'ao_mesmo_tempo', lambda: 1)
    pasta = Path(projeto['pasta'])
    (pasta / 'confere.py').write_text('import pathlib\nassert not (pathlib.Path("a.txt").exists() and pathlib.Path("b.txt").exists()), "os dois juntos"\n')
    git(pasta, 'add', '-A')
    git(pasta, 'commit', '-qm', 'o teste')
    banco.guardar_combinado(projeto['id'], '', '', f'{PY} confere.py')
    mundo.faz = [lambda p: (p / 'a.txt').write_text('a') and 'A.', lambda p: (p / 'b.txt').write_text('b') and 'B.']
    a, b = uma(projeto, 'Faz o a'), uma(projeto, 'Faz o b')
    voltas(2)
    assert asyncio.run(entregas.aceitar(a['id']))['estado'] == 'pronta'
    x = asyncio.run(entregas.aceitar(b['id']))
    assert x['estado'] == 'fila' and 'os dois juntos' in x['recado'] and not (pasta / 'b.txt').exists()


# — Ordem, corrida e plano ———————————————————————————————————————————————————————————————————————————
def test_a_que_depende_espera_a_outra_entrar_no_projeto(projeto, mundo):
    mundo.faz = [conserta, lambda p: (p / 'dois.txt').write_text((p / 'soma.py').read_text()) and 'Dois.']
    um = uma(projeto)
    dois = uma(projeto, 'Depois, o dois', depende=[um['id'], 999])
    assert dois['depende'] == [um['id']]
    voltas(2)
    assert banco.entrega(dois['id'])['estado'] == 'fila' and [x['id'] for x in entregas.espera_por(dois)] == [um['id']]
    asyncio.run(entregas.aceitar(um['id']))
    voltas()
    x = banco.entrega(dois['id'])
    assert x['estado'] == 'revisao' and 'a + b' in (banco.pasta_da_copia(dois['id']) / 'dois.txt').read_text()  # saiu do projeto já com a primeira
    # E dá pra começar sem esperar.
    tres = uma(projeto, 'O três', depende=[dois['id']])
    assert entregas.comecar(tres['id'])['depende'] == []


def test_a_corrida_dois_fazem_e_uma_entra(projeto, mundo):
    mundo.faz = [conserta, conserta]
    duas = entregas.criar(projeto['id'], 'Conserta a soma', corrida=['claude', 'groq'])
    assert [e['cerebro'] for e in duas] == ['claude', 'groq'] and duas[0]['corrida'] == duas[1]['corrida']
    voltas(2)
    assert sorted(mundo.ordens) == [['claude'], ['groq']]  # cada um só no seu
    asyncio.run(entregas.aceitar(duas[1]['id']))
    outra = banco.entrega(duas[0]['id'])
    assert outra['estado'] == 'descartada' and 'Groq' in outra['motivo']
    with pytest.raises(entregas.NaoDeu, match='dois cérebros'):
        entregas.criar(projeto['id'], 'x', corrida=['claude'])


def test_planejar_propoe_e_nada_comeca(projeto, mundo, monkeypatch):
    async def alguem(funcao, sistema, prompt):
        assert 'Python' in prompt and 'Vender bolo' in prompt
        return json.dumps({'entregas': [{'titulo': 'O carrinho', 'pedido': 'Cria o carrinho', 'pronta_quando': ['soma os itens', 'esvazia'], 'depende': []},
                                        {'titulo': 'O pagamento', 'pedido': 'Cria o pagamento', 'pronta_quando': 'paga', 'depende': [1, 2, 7]},
                                        {'titulo': 'sem pedido'}]}), 'groq'
    monkeypatch.setattr(mesa, 'alguem', alguem)
    banco.guardar_combinado(projeto['id'], 'Vender bolo', '', '')
    um, dois = asyncio.run(entregas.planejar(projeto['id'], 'Quero vender pelo site'))
    assert um['estado'] == dois['estado'] == 'proposta' and um['pronta_quando'] == '- soma os itens\n- esvazia' and dois['depende'] == [um['id']]
    voltas()
    assert not mundo.pedidos
    entregas.comecar(um['id'])
    voltas()
    assert len(mundo.pedidos) == 1


def test_quantas_ao_mesmo_tempo(projeto, mundo, monkeypatch):
    monkeypatch.setattr(entregas, 'ao_mesmo_tempo', lambda: 1)
    agora, maximo = [0], [0]

    async def conta(pasta):
        agora[0] += 1
        maximo[0] = max(maximo[0], agora[0])
        await asyncio.sleep(0.05)
        agora[0] -= 1
        return 'x'
    mundo.faz = [conta, conta]
    uma(projeto, 'um'), uma(projeto, 'dois')
    voltas(2)
    assert maximo == [1] and len(mundo.pedidos) == 2


# — Os motivos de não dar, e o que protege ————————————————————————————————————————————————————————————
def test_os_motivos_em_palavras(projeto, mundo, tmp_path):
    sem_pasta, sem_git = banco.criar_projeto('Ideia', '', None), tmp_path / 'sem-git'
    sem_git.mkdir()
    sumida, solta = banco.criar_projeto('Sumida', '', str(tmp_path / 'nao-ha')), banco.criar_projeto('Solta', '', str(sem_git))
    casos = [(sem_pasta, 'ainda não tem uma pasta'), (sumida, 'não está nesta máquina'), (solta, 'não usa o git')]
    for p, trecho in casos:
        e = uma(p)
        voltas()
        assert banco.entrega(e['id'])['estado'] == 'parada' and trecho in banco.entrega(e['id'])['motivo']
    assert not mundo.pedidos


def test_o_projeto_numa_subpasta_do_repositorio(projeto, mundo):
    """O repositório do próprio Solis é assim."""
    dentro = Path(projeto['pasta']) / 'app'
    dentro.mkdir()
    (dentro / 'x.py').write_text('x = 1\n')
    git(projeto['pasta'], 'add', '-A')
    git(projeto['pasta'], 'commit', '-qm', 'app')
    p = banco.criar_projeto('App', '', str(dentro))
    banco.guardar_combinado(p['id'], '', '', f'{PY} -c "import x"')
    mundo.faz = [lambda pasta: (pasta / 'x.py').write_text('x = 2\n') and pasta.name]
    e = uma(p)
    voltas()
    e = banco.entrega(e['id'])
    assert e['conferida']['contou'] == 'app' and e['conferida']['passou'] and entregas.mudancas(e)[0]['caminho'] == 'app/x.py'
    asyncio.run(entregas.aceitar(e['id']))
    assert (dentro / 'x.py').read_text() == 'x = 2\n'


def test_o_comando_do_projeto_nao_ve_chave_nenhuma(projeto, monkeypatch):
    for k in ('SOLIS_TOKEN', 'CLAUDE_CODE_OAUTH_TOKEN', 'GROQ_API_KEY', 'MINHA_SENHA', 'AWS_SECRET_ACCESS_KEY'):
        monkeypatch.setenv(k, 'nao-pode-sair')
    ok, saida = entregas._rodar(f'{PY} -c "import os; print(chr(10).join(os.environ.values()))"', Path(projeto['pasta']))
    assert ok and 'nao-pode-sair' not in saida


def test_os_ganchos_que_a_ia_escreve_nao_rodam(projeto, mundo, tmp_path):
    """Com core.hooksPath no próprio repositório (o husky), um gancho mudado na cópia rodaria no commit do Solis."""
    pasta, prova = Path(projeto['pasta']), tmp_path / 'rodou'
    git(pasta, 'config', 'core.hooksPath', '.ganchos')

    def escreve(p):
        (p / '.ganchos').mkdir()
        for g in ('pre-commit', 'post-commit', 'post-merge', 'post-checkout'):
            (p / '.ganchos' / g).write_text(f'#!/bin/sh\ntouch {prova}\n')
            (p / '.ganchos' / g).chmod(0o755)
        return conserta(p)
    mundo.faz = [escreve]
    e = uma(projeto)
    voltas()
    asyncio.run(entregas.aceitar(e['id']))
    assert (pasta / '.ganchos' / 'pre-commit').exists() and not prova.exists()


def test_so_o_comando_dele_roda_sem_cartao(projeto, mundo):
    banco.guardar_combinado(projeto['id'], '', '', 'npm test')
    visto = {}

    async def tenta(pasta):
        c = banco.entregas(projeto['id'])[0]['conversa']
        for comando in ('npm  test', 'npm test; rm -rf ~'):
            t = asyncio.create_task(aprovacoes.decidir('Bash', {'command': comando}, lambda *a: None, conversa=c, projeto=str(pasta), modo='aceitar'))
            await asyncio.sleep(0.05)
            visto[comando] = t.result().ok if t.done() else 'cartão'
            t.cancel()
        d = await aprovacoes.decidir('Edit', {'file_path': str(pasta / 'soma.py'), 'old_string': 'a', 'new_string': 'b'}, lambda *a: None, conversa=c,
                                     projeto=str(pasta), modo='aceitar')
        visto['edita'] = d.ok
        return 'x'
    mundo.faz = [tenta]
    e = uma(projeto)
    voltas()
    assert visto == {'npm  test': True, 'npm test; rm -rf ~': 'cartão', 'edita': True}
    asyncio.run(entregas.descartar(e['id']))
    assert not entregas.comando_livre(e['conversa'] or banco.entrega(e['id'])['conversa'], 'npm test')


def test_a_palavra_privado_num_pedido_de_codigo_nao_tranca(projeto, mundo):
    mundo.faz = [conserta]
    uma(projeto, 'Deixa o método privado e conserta a soma')
    voltas()
    assert mundo.ordens == [['claude', 'groq', 'local']]


def test_a_preparacao_roda_uma_vez_e_o_que_ela_muda_nao_entra(projeto, mundo):
    marca = Path(projeto['pasta']).parent / 'vezes.txt'
    script = Path(projeto['pasta']).parent / 'prepara.py'
    script.write_text(f'open({str(marca)!r}, "a").write("x"); open("LEIAME.md", "a").write("sujeira")')
    banco.guardar_combinado(projeto['id'], '', f'{PY} "{script}"', '')
    mundo.faz = [conserta, conserta]
    e = uma(projeto)
    voltas()
    entregas.devolver(e['id'], 'de novo')
    voltas()
    assert marca.read_text() == 'x' and [c['caminho'] for c in entregas.mudancas(banco.entrega(e['id']))] == ['soma.py']


def test_sugere_os_comandos_do_projeto(tmp_path):
    (tmp_path / 'package.json').write_text('{"scripts": {"test": "echo \\"Error: no test specified\\"", "build": "vite build"}, "dependencies": {"x": "1"}}')
    assert entregas.sugerir(str(tmp_path)) == {'preparar': 'npm install', 'conferir': 'npm run build'}
    (tmp_path / 'package.json').write_text('{"scripts": {"test": "vitest"}}')
    (tmp_path / 'package-lock.json').write_text('{}')
    assert entregas.sugerir(str(tmp_path)) == {'preparar': '', 'conferir': 'npm test'}
    assert entregas.sugerir(None) == {'preparar': '', 'conferir': ''}


# — O Codex na cópia ———————————————————————————————————————————————————————————————————————————————
def test_o_codex_escreve_na_copia_e_so_le_nas_outras(monkeypatch, tmp_path):
    from solis import servidores_mcp, skills
    vistos = []
    monkeypatch.setattr(cerebros, '_executavel', lambda n: '/usr/bin/codex')
    monkeypatch.setattr(servidores_mcp, 'liberadas_no_codex', lambda: [])
    monkeypatch.setattr(servidores_mcp, 'ambiente_do_codex', lambda: {})
    monkeypatch.setattr(skills, 'fora_do_codex', lambda: [])

    async def linhas(comando, entrada, etapas, cerebro, env, pasta=None):
        vistos.append((comando[comando.index('--sandbox') + 1], pasta))
        yield json.dumps({'type': 'item.completed', 'item': {'type': 'agent_message', 'text': 'ok'}})
    monkeypatch.setattr(cerebros, '_linhas', linhas)

    async def vai(**k):
        return [p async for p in await cerebros.abrir('codex', 's', 'p', **k)]
    assert asyncio.run(vai()) == ['ok'] and asyncio.run(vai(copia=str(tmp_path))) == ['ok']
    assert vistos == [('read-only', None), ('workspace-write', str(tmp_path))]


# — Pela conversa (construir.py) ———————————————————————————————————————————————————————————————————————
class Ctx:
    def __init__(self, conversa=None):
        self.conversa, self.privado, self.cerebro = conversa, False, 'groq'


def _diga(nome, ctx=None, **args):
    from solis import construir
    f = next(x[3] for x in construir.FERRAMENTAS if x[0] == nome)
    return asyncio.run(f(args, ctx or Ctx()))


def test_pedir_pela_conversa_abre_a_entrega_no_projeto_certo(projeto, mundo, tmp_path):
    assert 'Loja' in _diga('pedir_entrega', pedido='Conserta a soma') and banco.entregas(projeto['id'])[0]['pedido'] == 'Conserta a soma'
    outro = banco.criar_projeto('Site do Estúdio', '', str(tmp_path / 'nao-ha'))
    # Dois projetos, e ele não disse qual: a IA recebe os nomes pra perguntar.
    assert '"Loja"' in (r := _diga('pedir_entrega', pedido='Muda a cor')) and r.startswith('Não pedi')
    assert len(banco.entregas()) == 1
    assert 'não está nesta máquina' in _diga('pedir_entrega', pedido='Muda a cor', projeto='site do estudio')
    conversa = banco.nova_conversa()
    banco.guardar_projeto(conversa, None, 'pedir', projeto['id'])
    assert 'Loja' in _diga('pedir_entrega', Ctx(conversa), pedido='Põe um rodapé') and 'não sei qual projeto' in _diga('pedir_entrega', pedido='x', projeto='foguete')
    assert outro and len(banco.entregas(projeto['id'])) == 2


def test_ver_e_dividir_pela_conversa(projeto, mundo):
    assert 'Nenhuma entrega aberta' in _diga('ver_entregas')
    mundo.confere = [{'entregas': [{'titulo': 'Menu', 'pedido': 'Faz o menu'}, {'titulo': 'Rodapé', 'pedido': 'Faz o rodapé', 'depende': [1]}]}]
    assert '2 entregas' in _diga('pedir_entrega', pedido='Faz o site', dividir=True)
    assert {e['estado'] for e in banco.entregas()} == {'proposta'} and '- Menu: proposta' in _diga('ver_entregas')
    mundo.faz = [conserta]
    uma(projeto)
    voltas()
    assert 'pronta pra ele rever. Mudou o que foi pedido.' in _diga('ver_entregas', projeto='loja')


def test_quem_faz_uma_entrega_nao_abre_outra_e_a_ultima_conversa_e_a_dele(projeto, mundo):
    from solis import corpo
    dele = banco.nova_conversa()
    banco.adicionar(dele, 'pessoa', 'oi')
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    e = banco.entrega(e['id'])
    assert banco.ultima_conversa() == dele
    f = corpo._POR_NOME['mcp__solis__pedir_entrega']
    assert f.se(dele) and not f.se(e['conversa'])


def test_a_entrega_pronta_ainda_mostra_o_que_mudou(projeto, mundo):
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    antes = entregas.mudancas(banco.entrega(e['id']))
    asyncio.run(entregas.aceitar(e['id']))
    pasta = Path(projeto['pasta'])
    (pasta / 'outra.py').write_text('x = 1\n')
    git(pasta, 'add', '-A')
    git(pasta, 'commit', '-qm', 'outra coisa')
    e = banco.entrega(e['id'])
    assert entregas.mudancas(e) == antes and '+    return a + b' in entregas.diff(e, 'soma.py') and 'outra.py' not in entregas.diff(e)


def test_o_resumo_do_dia_diz_o_que_espera_ele(projeto, mundo):
    import datetime as dt
    from solis import diario
    mundo.faz = [conserta]
    uma(projeto)
    voltas()
    d = diario.juntar(dt.datetime.now() - dt.timedelta(hours=1), dt.datetime.now() + dt.timedelta(minutes=1))
    assert '1 entrega pra você rever: "A soma está subtraindo"' in str(d['solis']['espera'])


@pytest.mark.parametrize('frase, vai', [
    ('Cria um projeto novo pra loja de bolos', True), ('como estão as entregas?', True), ('no projeto do site, conserta o menu', True), ('divide isso em entregas', True),
    ('o que falta no projeto da loja?', True), ('quando chega a entrega do mercado livre?', False), ('me lembra de entregar o trabalho amanhã', False),
    ('tenho reunião do projeto amanhã às 15h', False), ('monta um plano de carreira', False)])
def test_quando_ele_fala_de_construir(frase, vai):
    from solis import assuntos
    assert ('construir' in assuntos.do_pedido(frase)) is vai


# — O recado no meio e o elemento apontado na página (o que veio dos outros harnesses, 01/01/2027) ————————————————————
def test_o_recado_no_meio_chega_em_quem_faz_e_em_quem_confere(projeto, mundo):
    e = uma(projeto)

    async def longo(pasta):
        conserta(pasta)
        assert entregas.recado(e['id'], 'Põe também um comentário dizendo o que ela faz.')['estado'] == 'fazendo'
        await asyncio.sleep(30)

    def comenta(pasta):
        (pasta / 'soma.py').write_text('# Soma dois números.\ndef soma(a, b):\n    return a + b\n')
        return 'Pronto, com o comentário.'
    mundo.faz = [longo, comenta]
    t = time.time()
    voltas()
    assert time.time() - t < 15
    d = banco.entrega(e['id'])
    assert d['estado'] == 'revisao' and len(mundo.pedidos) == 2 and d['tentativas'] == 1
    assert 'enquanto você trabalhava' in mundo.pedidos[1] and 'Põe também um comentário' in mundo.pedidos[1] and 'A soma está subtraindo' in mundo.pedidos[1]
    assert 'Põe também um comentário' in mundo.vistos[-1][1] and not entregas._recados
    # O que já havia ficou guardado, e a mudança inteira está na cópia.
    assert 'Soma dois números' in entregas.diff(d) and 'a + b' in entregas.diff(d)


def test_o_recado_durante_a_conferencia_refaz_antes_de_chamar_ele(projeto, mundo, monkeypatch):
    e = uma(projeto)
    de_verdade = mesa.perguntar

    async def perguntar(nome, sistema, prompt):
        if len(mundo.pedidos) == 1:
            entregas.recado(e['id'], 'Muda o LEIAME também.')
        return await de_verdade(nome, sistema, prompt)
    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    mundo.faz = [conserta, lambda p: (p / 'LEIAME.md').write_text('Uma loja que soma.\n') and 'Mudei.']
    voltas()
    d = banco.entrega(e['id'])
    assert d['estado'] == 'revisao' and {x['caminho'] for x in entregas.mudancas(d)} == {'soma.py', 'LEIAME.md'}
    assert sum(1 for a in mundo.avisos if a[0].startswith('Pra você rever')) == 1


def test_o_recado_antes_de_comecar_entra_no_pedido_e_na_corrida_vale_pras_duas(projeto, mundo):
    a = uma(projeto)
    entregas.recado(a['id'], 'Sem mudar o nome da função.')
    mundo.faz = [conserta]
    voltas()
    assert len(mundo.pedidos) == 1 and mundo.pedidos[0].count('Sem mudar o nome da função.') == 1
    x, y = entregas.criar(projeto['id'], 'Faz um rodapé', corrida=['claude', 'groq'])
    entregas.recado(x['id'], 'Com o ano.')
    assert all('Com o ano.' in banco.entrega(i['id'])['pedido'] for i in (x, y))
    with pytest.raises(entregas.NaoDeu, match='escreva o recado'):
        entregas.recado(x['id'], '  ')
    with pytest.raises(entregas.NaoDeu, match='não está andando'):
        entregas.recado(a['id'], 'mais uma coisa')


def test_o_recado_depois_de_devolver_vai_junto_com_a_revisao(projeto, mundo):
    e = uma(projeto)
    mundo.faz = [conserta, lambda p: 'ok']
    voltas()
    entregas.devolver(e['id'], comentarios=[{'arquivo': 'index.html', 'elemento': '<button>  "Comprar" (main > button)', 'texto': 'mais largo'}])
    entregas.recado(e['id'], 'E verde.')
    voltas()
    assert 'Na página index.html, no elemento <button> "Comprar" (main > button): mais largo' in mundo.pedidos[-1] and 'E acrescentou: E verde.' in mundo.pedidos[-1]
    assert 'mais largo' in mundo.vistos[-1][1] and 'E verde.' in mundo.vistos[-1][1]  # quem confere sabe da revisão


def test_o_pedido_grande_perde_o_meio_e_nunca_o_que_ele_acrescentou():
    t = entregas._as_pontas('começo ' + 'x' * 9000 + ' fim', 1000)
    assert t.startswith('começo') and t.endswith('fim') and len(t) < 1010 and entregas._as_pontas('curto', 1000) == 'curto'


def test_o_recado_pela_conversa_acha_a_entrega(projeto, mundo):
    assert 'não há nenhuma entrega aberta' in _diga('recado_na_entrega', texto='verde')
    a = uma(projeto, titulo='Fazer a página inicial')
    b = uma(projeto, titulo='Consertar a soma')
    assert 'não sei pra qual' in _diga('recado_na_entrega', texto='verde')
    assert 'Fazer a página inicial' in _diga('recado_na_entrega', texto='O botão é verde.', entrega='a da página inicial')
    assert 'O botão é verde.' in banco.entrega(a['id'])['pedido'] and 'verde' not in banco.entrega(b['id'])['pedido']
    banco.mudar_entrega(b['id'], estado='revisao')
    assert 'devolvi com esse pedido' in _diga('recado_na_entrega', texto='Arredonda.', entrega='soma') and banco.entrega(b['id'])['estado'] == 'fila'
    from solis import construir
    assert construir.pede('avisa na entrega da página inicial que o botão é verde')


def test_a_rota_do_recado(projeto, mundo):
    c = TestClient(main.app)
    e = uma(projeto)
    assert 'Com teste.' in c.post(f'/entregas/{e["id"]}/recado', json={'texto': 'Com teste.'}).json()['pedido']
    assert c.post(f'/entregas/{e["id"]}/recado', json={'texto': ''}).status_code == 409


# — O que fica das revisões, e desfazer ————————————————————————————————————————————————————————————————————————
def _revisada(projeto, mundo, pedido='Faz a página', revisao='O botão tem que ser verde, sempre a cor da marca.'):
    e = uma(projeto, pedido)
    mundo.faz = [lambda p: (p / 'index.html').write_text('<button>') and 'Fiz.', lambda p: (p / 'index.html').write_text('<button class=verde>') and 'Mudei.']
    voltas()
    entregas.devolver(e['id'], revisao)
    voltas()
    return e


def test_o_que_ele_corrigiu_e_vale_sempre_fica_no_projeto(projeto, mundo):
    e = _revisada(projeto, mundo)
    mundo.confere = [{'regras': ['O botão é sempre verde, a cor da marca.', 'Use a fonte Inter em todos os títulos grandes do site.']}]
    asyncio.run(_aceitar(e['id']))
    # A segunda não saiu das palavras dele: a IA inventou, e não entra.
    assert [x['texto'] for x in banco.licoes('projeto', projeto['id'])] == ['O botão é sempre verde, a cor da marca.']
    assert 'O botão tem que ser verde' in mundo.vistos[-1][1]
    # A próxima entrega já sabe, quem confere também, e a conversa do projeto com qualquer cérebro.
    b = uma(projeto, 'Faz o rodapé')
    mundo.faz = [conserta]
    voltas()
    assert 'vale sempre:\n- O botão é sempre verde' in mundo.vistos[-1][1]
    assert 'vale sempre:\n- O botão é sempre verde' in roteador.nota_projeto(banco.entrega(b['id'])['conversa'], True)
    c = TestClient(main.app)
    (l,) = c.get(f'/projetos/{projeto["id"]}/codigo').json()['licoes']
    assert c.delete(f'/projetos/{projeto["id"]}/licoes/{l["id"]}').json()['ok'] and not banco.licoes('projeto', projeto['id'])


def test_sem_correcao_ninguem_e_chamado_e_a_repetida_nao_entra(projeto, mundo):
    e = uma(projeto)
    mundo.faz = [conserta]
    voltas()
    n = len(mundo.vistos)
    asyncio.run(_aceitar(e['id']))
    assert len(mundo.vistos) == n
    banco.nova_licao('projeto', projeto['id'], 'O botão é sempre verde, a cor da marca.')
    b = _revisada(projeto, mundo)
    mundo.confere = [{'regras': ['O botão sempre é da cor da marca, verde.']}]
    asyncio.run(_aceitar(b['id']))
    assert len(banco.licoes('projeto', projeto['id'])) == 1


def test_sem_ia_pra_aprender_a_entrega_entra_do_mesmo_jeito(projeto, mundo):
    e = _revisada(projeto, mundo)
    mundo.confere = [RuntimeError('sem cota')] * 9
    assert asyncio.run(_aceitar(e['id']))['estado'] == 'pronta' and not banco.licoes('projeto', projeto['id'])


def test_desfazer_uma_que_ja_entrou(projeto, mundo, tmp_path):
    pasta = tmp_path / 'loja'
    e = uma(projeto)
    with pytest.raises(entregas.NaoDeu, match='não entrou'):
        asyncio.run(entregas.desfazer(e['id']))
    mundo.faz = [conserta]
    voltas()
    asyncio.run(_aceitar(e['id']))
    (pasta / 'LEIAME.md').write_text('mexi depois\n')  # sem guardar, e noutro arquivo: fica
    d = TestClient(main.app).post(f'/entregas/{e["id"]}/desfazer').json()
    assert d['estado'] == 'descartada' and 'você desfez' in d['motivo']
    assert 'a - b' in (pasta / 'soma.py').read_text() and (pasta / 'LEIAME.md').read_text() == 'mexi depois\n'
    assert len(git(pasta, 'log', '--format=%h').split()) == 3  # a primeira, a entrega e a volta


def test_desfazer_para_se_o_que_veio_depois_mexeu_no_mesmo_lugar(projeto, mundo, tmp_path):
    pasta = tmp_path / 'loja'
    e = uma(projeto)
    mundo.faz = [conserta]
    voltas()
    asyncio.run(_aceitar(e['id']))
    (pasta / 'soma.py').write_text('def soma(a, b, c):\n    return a + b + c\n')
    with pytest.raises(entregas.NaoDeu, match='sem guardar'):
        asyncio.run(entregas.desfazer(e['id']))
    git(pasta, 'commit', '-qam', 'três números')
    with pytest.raises(entregas.NaoDeu, match='mexeu nos mesmos lugares'):
        asyncio.run(entregas.desfazer(e['id']))
    assert 'a + b + c' in (pasta / 'soma.py').read_text() and not git(pasta, 'status', '--porcelain') and banco.entrega(e['id'])['estado'] == 'pronta'


def test_a_pasta_que_sobrou_de_outro_banco_sai_da_frente_sem_perder_nada(projeto, mundo):
    sobra = banco.pasta_da_copia(1)
    sobra.mkdir(parents=True)
    (sobra / 'rascunho.txt').write_text('trabalho de outro dia')
    e = uma(projeto)
    assert e['id'] == 1
    mundo.faz = [conserta]
    voltas()
    assert banco.entrega(1)['estado'] == 'revisao'
    (guardada,) = sobra.parent.glob('1-sobrou-*')
    assert (guardada / 'rascunho.txt').read_text() == 'trabalho de outro dia'


def test_disse_que_testou_e_nao_rodou_nada(projeto, mundo):
    """A Groq escreveu "tudo foi verificado manualmente" sem ter aberto a página (01/01/2027)."""
    e = uma(projeto)
    mundo.faz = [lambda p: conserta(p) and 'Consertei. Não há testes; tudo foi verificado manualmente.']
    voltas()
    assert banco.entrega(e['id'])['conferida']['so_disse']
    b = uma(projeto)
    mundo.faz = [lambda p: conserta(p) and 'Consertei, mas não testei nem foi verificado no navegador.']
    voltas()
    assert not banco.entrega(b['id'])['conferida']['so_disse']


@pytest.mark.parametrize('usou, mentiu', [(['Write'], True), (['Write', 'Bash'], False), (['mcp__navegador__browser_navigate'], False)])
def test_testar_de_verdade_e_rodar_ou_abrir(monkeypatch, usou, mentiu):
    passos = [{'etapa': 'ferramenta', 'ferramenta': f, 'ok': True} for f in usou]
    monkeypatch.setattr(banco, 'mensagens', lambda c: [{'papel': 'pessoa'}, {'papel': 'solis', 'etapas': passos}])
    assert entregas._so_disse({'conversa': 1}, 'Pronto. Testei a soma e os testes passaram.') is mentiu


def test_verificar_um_arquivo_e_ler(monkeypatch):
    passos = [{'etapa': 'ferramenta', 'ferramenta': 'Read', 'ok': True}]
    monkeypatch.setattr(banco, 'mensagens', lambda c: [{'papel': 'pessoa'}, {'papel': 'solis', 'etapas': passos}])
    assert not entregas._so_disse({'conversa': 1}, 'Verifiquei o arquivo, e os nomes estão certos.')
    assert entregas._so_disse({'conversa': 1}, 'Verifiquei no navegador, e abre.') and entregas._so_disse({'conversa': 1}, 'Verifiquei, e os testes passaram.')


def test_o_boletim_conta_o_que_ele_aceitou_de_primeira(projeto, mundo):
    """01/01/2027: a nota de quem faz é o que o usuário aceitou, e não uma prova."""
    from solis import boletim, provas
    nexus = agentes.achar('Nexus')['id']
    assert boletim.do_agente(nexus) is None and boletim.em_texto() == ''
    mundo.faz = [conserta, lambda p: (p / 'nota.txt').write_text('uma') and 'Fiz.', lambda p: (p / 'nota.txt').write_text('outra') and 'Refiz.',
                 lambda p: (p / 'x.txt').write_text('x') and 'Fiz.']
    a = uma(projeto)
    voltas()
    asyncio.run(entregas.aceitar(a['id']))
    b = uma(projeto, 'Escreve uma nota')
    voltas()
    entregas.devolver(b['id'], 'Outra.')
    voltas()
    asyncio.run(entregas.aceitar(b['id']))
    c = uma(projeto, 'Cria um x')
    voltas()
    asyncio.run(entregas.descartar(c['id']))
    d = uma(projeto, 'Nunca começou')
    asyncio.run(entregas.descartar(d['id']))  # ninguém fez: não conta contra ninguém
    r = boletim.do_agente(nexus)
    assert (r['total'], r['de_primeira'], r['entregues'], r['recusadas'], r['taxa']) == (3, 1, 2, 1, None)
    assert [x['quem'] for x in boletim.das_ias()] == ['claude'] and '1 de 3 aceitas de primeira, 1 recusada (poucas pra concluir)' in boletim.em_texto()


def _navegador_de_mentira(tmp_path, monkeypatch):
    """Um "navegador" que busca a página e escreve na foto o que ela respondeu."""
    p = tmp_path / 'navegador'
    p.write_text(f"#!{sys.executable}\nimport sys, urllib.request\nfoto = next(a for a in sys.argv if a.startswith('--screenshot='))[13:]\n"
                 "r = urllib.request.urlopen(sys.argv[-1])\nopen(foto, 'wb').write(r.headers['Content-Security-Policy'][:60].encode() + b'|' + r.read()[:30])\n")
    p.chmod(0o755)
    monkeypatch.setenv('SOLIS_NAVEGADOR', str(p))


@pytest.mark.skipif(os.name == 'nt', reason='o navegador de mentira é um script de Linux')
def test_a_entrega_de_uma_pagina_chega_com_a_foto_antes_e_depois(projeto, mundo, monkeypatch, tmp_path):
    from solis import retrato
    _navegador_de_mentira(tmp_path, monkeypatch)
    fotos = []

    async def mostrar(*a, **k):
        fotos.append(k.get('foto'))
        return True
    monkeypatch.setattr(entregas.avisos, 'mostrar', mostrar)
    mundo.faz = [lambda p: (p / 'index.html').write_text('<h1>Nova</h1>') and 'Fiz a página.', lambda p: (p / 'index.html').write_text('<h1>Outra</h1>') and 'Mudei.']
    e = uma(projeto, 'Cria uma página')
    voltas()
    assert retrato.quais(e['id']) == ['depois'] and fotos[-1] == retrato.caminho(e['id'], 'depois')  # o projeto ainda não tinha página
    tirada = retrato.caminho(e['id'], 'depois').read_bytes()
    assert b'<h1>Nova</h1>' in tirada and tirada.startswith(b'sandbox allow-same-origin allow-scripts')
    asyncio.run(entregas.aceitar(e['id']))
    assert retrato.quais(e['id']) == []
    b = uma(projeto, 'Muda a página')
    voltas()
    with TestClient(main.app) as cliente:
        assert cliente.get(f'/entregas/{b["id"]}').json()['fotos'] == ['antes', 'depois']
        assert b'<h1>Nova</h1>' in cliente.get(f'/entregas/{b["id"]}/foto/antes').content and b'<h1>Outra</h1>' in cliente.get(f'/entregas/{b["id"]}/foto/depois').content
    asyncio.run(entregas.descartar(b['id']))
    assert retrato.quais(b['id']) == []


def test_sem_pagina_ou_sem_navegador_nao_ha_foto_e_a_entrega_segue(projeto, mundo, tmp_path, monkeypatch):
    from solis import retrato
    mundo.faz = [lambda p: (p / 'index.html').write_text('<h1>x</h1>') and 'Fiz.']
    e = uma(projeto, 'Cria uma página')
    voltas()
    assert banco.entrega(e['id'])['estado'] == 'revisao' and retrato.quais(e['id']) == []


def test_o_limite_do_minuto_no_meio_nao_vai_pra_revisao_e_ela_segue(projeto, mundo):
    """Com a Groq grátis, 01/01/2027: parou no meio sem escrever nada, e a entrega foi pra revisão vazia."""
    def parou(pasta):
        (pasta / 'parte1.py').write_text('a = 1\n')
        mundo.etapas.marcar('interrompida', cerebro='groq', motivo='o limite grátis acabou')
        return 'Vou olhar.\n\nParei no meio: o limite grátis acabou.'

    def parou_com_cota(pasta):
        for c in ('claude', 'groq'):
            cerebros.pausar(c, time.time() + 40, 'o limite grátis acabou')
        return parou(pasta)
    mundo.faz = [parou_com_cota, conserta]
    e = uma(projeto)
    voltas()
    e = banco.entrega(e['id'])
    assert e['estado'] == 'esperando' and 'limite grátis' in e['motivo'] and e['tentativas'] == 0
    assert not [a for a in mundo.avisos if 'espera' in a[0]]  # 40 segundos não viram aviso no celular
    cerebros._fora_ate.clear()
    banco.mudar_entrega(e['id'], volta=time.time() - 1)
    voltas()
    assert banco.entrega(e['id'])['estado'] == 'revisao' and 'Você parou no meio' in mundo.pedidos[1] and 'parte1.py' in mundo.pedidos[1]


def test_quem_faz_ja_sabe_que_arquivos_existem(projeto, mundo, monkeypatch):
    mundo.faz = [conserta, conserta]
    uma(projeto)
    voltas()
    assert 'O projeto só tem estes arquivos: ' in mundo.pedidos[0] and 'soma.py' in mundo.pedidos[0]
    monkeypatch.setattr(entregas, 'LISTA_MAX', 1)
    uma(projeto)
    voltas()
    assert 'Na raiz: ' in mundo.pedidos[1]


def test_parar_no_meio_sem_avancar_nao_vira_um_ciclo_sem_fim(projeto, mundo):
    """Com a Groq grátis, 01/01/2027: cada volta lia o mesmo arquivo, parava no limite e voltava, gastando a cota do dia."""
    def so_leu(pasta):
        mundo.etapas.marcar('interrompida', cerebro='groq', motivo='o pedido é grande demais pra este modelo (413)')
        cerebros.pausar('claude', time.time() + 40, 'x')
        cerebros.pausar('groq', time.time() + 40, 'x')
        return 'Li o arquivo.\n\nParei no meio.'
    mundo.faz = [so_leu] * 10
    e = uma(projeto)
    for _ in range(6):
        cerebros._fora_ate.clear()
        banco.mudar_entrega(e['id'], volta=time.time() - 1)
        voltas()
    e = banco.entrega(e['id'])
    assert e['estado'] == 'parada' and 'sem avançar' in e['motivo'] and 'entregas menores' in e['motivo'] and len(mundo.pedidos) == entregas.PATINADAS_MAX


def test_quanto_uma_entrega_gastou(projeto, mundo):
    """O que ela e quem conferiu pediram às IAs, e quanto tempo quem fez trabalhou."""
    c = banco.nova_conversa()
    for t in (4.4, 2.2):
        m = banco.adicionar(c, 'solis', 'Feito.')
        banco.guardar_etapas(m, [{'etapa': 'cerebro', 't': 0.1}, {'etapa': 'fim', 't': t}, {'etapa': 'titulo', 't': 90}])
    assert banco.esforco_da_conversa(c) == {'tokens': 0, 'pedidos': 0, 'segundos': 7}
    for entrada, saida in ((1000, 200), (None, None)):
        banco.anotar_consumo('groq', 'm', 'entrega', c, None, entrada, saida, None, None)
    assert banco.esforco_da_conversa(c) == {'tokens': 1200, 'pedidos': 2, 'segundos': 7}
