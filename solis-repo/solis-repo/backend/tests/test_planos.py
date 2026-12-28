"""Os planos (planos.py), o que está sendo feito agora (trabalhando.py) e a skill escrita conversando (28/12/2026)."""
import asyncio
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from solis import aprovacoes, banco, main, planos, skills, trabalhando
from solis.etapas import Etapas
from solis.olhos import Contexto

HOJE = date(2026, 12, 28)


@pytest.mark.parametrize('texto, dia', [
    ('2027-01-15', '2027-01-15'), ('15/01', '2027-01-15'), ('30/12', '2026-12-30'), ('15/01/27', '2027-01-15'),
    ('amanhã', '2026-12-29'), ('em 2 semanas', '2027-01-11'), ('daqui a 3 meses', '2027-03-28'), ('', None)])
def test_as_datas_sao_pra_frente(texto, dia):
    assert planos.dia_futuro(texto, HOJE) == dia


@pytest.mark.parametrize('texto', ['31/02', 'logo', '2027-13-01'])
def test_data_que_nao_existe_e_dita(texto):
    with pytest.raises(planos.Nao):
        planos.dia_futuro(texto, HOJE)


def test_cada_passo_vira_tarefa_e_a_conta_acompanha():
    c = TestClient(main.app)
    p = planos.montar('Virar analista pleno', ['portfólio com 3 projetos | 2020-01-10', 'falar com a gestora | 15/03/2099', 'pedir retorno'],
                      'a promoção no contrato', '30/06/2099', 'eva')
    assert [t['texto'] for t in p['passos']] == ['portfólio com 3 projetos', 'falar com a gestora', 'pedir retorno']
    assert p['atrasados'] == 1 and p['proximo']['texto'] == 'portfólio com 3 projetos'
    assert len(c.get('/tarefas').json()['tarefas']) == 3
    c.patch(f'/tarefas/{p["passos"][0]["id"]}', json={'feita': True})
    [lido] = c.get('/planos').json()['planos']
    assert (lido['feitos'], lido['atrasados'], lido['proximo']['texto']) == (1, 0, 'falar com a gestora')
    # O título fica selado no banco; fechar deixa o que sobrou nas tarefas.
    assert 'analista' not in banco._con().execute('SELECT titulo FROM planos').fetchone()[0]
    assert c.post(f'/planos/{p["id"]}/fechar').json() == {'ok': True}
    assert c.get('/planos').json()['planos'] == [] and len(banco.tarefas_abertas(9)) == 2
    assert c.post(f'/planos/{p["id"]}/fechar').status_code == 404


def test_um_passo_ruim_nao_deixa_plano_pela_metade():
    for passos in (['um | 31/02', 'dois'], [' | 2027-01-01'], [], ['x'] * 16):
        with pytest.raises(planos.Nao):
            planos.montar('Renda extra', passos)
    assert planos.listar() == [] and banco.tarefas_abertas(9) == []
    planos.montar('Renda extra', ['um'])
    with pytest.raises(planos.Nao):
        planos.montar('renda extra', ['outro'])


def test_as_ferramentas_e_o_passo_privado():
    conversa = banco.nova_conversa()
    banco.guardar_personalidade(conversa, 'eva')
    ctx = Contexto(conversa=conversa, privado=True)
    r = asyncio.run(planos._montar({'objetivo': 'Mudar de emprego', 'medida': 'proposta assinada', 'passos': ['falar com o fulano']}, ctx))
    assert 'Guardado' in r and 'fulano' not in r and '(passo privado)' in r
    assert planos.listar()[0]['quem'] == 'eva'
    aberto = Contexto(conversa=conversa)
    assert 'atualizar o currículo' in asyncio.run(planos._mudar({'numero': '#1', 'acao': 'acrescentar', 'passos': ['atualizar o currículo']}, aberto))
    assert 'Não mudei' in asyncio.run(planos._mudar({'numero': '9', 'acao': 'fechar'}, aberto))
    assert 'fechado com 0 de 2' in asyncio.run(planos._mudar({'numero': '1', 'acao': 'fechar'}, aberto))
    assert asyncio.run(planos._ver({}, aberto)) == 'Nenhum plano aberto.'


def test_a_nota_do_plano_parado():
    agora = datetime.now()
    p = planos.montar('Inglês', ['aula 1', 'aula 2'], quem='eva')
    assert planos.notas(agora) == []
    banco._con().execute("UPDATE planos SET criado = '2020-01-01T00:00:00'")
    [n] = planos.notas(agora)
    assert n['quem'] == 'eva' and '"aula 1"' in n['texto'] and 'nenhum passo feito' in n['texto']
    for t in p['passos']:
        banco.mudar_tarefa(t['id'], feita=True)
    assert 'Todos os passos' in planos.notas(agora)[0]['texto']


@pytest.mark.parametrize('frase, pede', [
    ('Eva, monta um plano pra eu virar pleno', True), ('como está o meu plano de carreira?', True), ('fecha o plano do inglês', True),
    ('qual o melhor plano de saúde?', False), ('tô cansado do trabalho', False), ('muda o plano de celular', False)])
def test_o_pedido_de_plano(frase, pede):
    assert planos.pede(frase) is pede


# — o que está sendo feito ————————————————————————————————————————————————————————
def test_o_jarvis_ve_o_que_o_outro_faz_e_para():
    async def rodar():
        etapas, parar = Etapas(7), asyncio.Event()
        trabalhando.comecou(7, etapas=etapas, parar=parar, laco=asyncio.get_running_loop(), pedido='arruma o login', privada=False, agente=None)
        trabalhando.comecou(8, etapas=Etapas(8), parar=asyncio.Event(), laco=None, pedido='a minha senha', privada=True, agente=None)
        etapas.marcar('cerebro', cerebro='claude')
        etapas.marcar('ferramenta', ferramenta='Bash', alvo='npm test', ok=False)
        etapas.marcar('ferramenta', ferramenta='mcp__solis__ver_agenda', alvo='', ok=True)
        etapas.marcar('aprovacao', id='a', ferramenta='Edit', resumo='Editar login.ts')
        texto = await trabalhando.ferramenta({}, Contexto(conversa=1))
        assert 'arruma o login' in texto and 'rodou npm test (deu erro)' in texto and 'usou ver agenda' in texto
        assert 'esperando a aprovação do usuário: Editar login.ts' in texto and 'senha' not in texto
        assert 'arruma o login' not in await trabalhando.ferramenta({}, Contexto(conversa=7))  # ele mesmo não conta
        assert 'Não há nada' in await trabalhando.ferramenta({'parar': '99'}, Contexto())
        await trabalhando.ferramenta({'parar': 'conversa 7'}, Contexto())
        await asyncio.sleep(0)
        assert parar.is_set()
        trabalhando.acabou(7, Etapas(7))  # a resposta seguinte já começou: a de antes não a apaga
        assert 7 in trabalhando._agora
        trabalhando.acabou(7, etapas)
        trabalhando._agora.clear()
        assert 'Nada rodando' in await trabalhando.ferramenta({}, Contexto())
    asyncio.run(rodar())


@pytest.mark.parametrize('frase, pede', [
    ('Jarvis, o que o Claude está fazendo agora?', True), ('o codex tá trabalhando?', True), ('para o Claude', True), ('o que tá rodando?', True),
    ('o que você está achando do meu texto?', False), ('como o Claude funciona?', False)])
def test_o_pedido_de_ver_o_trabalho(frase, pede):
    assert trabalhando.pede(frase) is pede


# — a skill escrita conversando ———————————————————————————————————————————————————
def test_a_skill_pela_conversa(tmp_path, monkeypatch):
    monkeypatch.setattr(skills, 'pasta', lambda para: tmp_path / para)
    monkeypatch.setattr(skills, 'lixeira', lambda: tmp_path / 'lixo')
    assert skills.FERRAMENTA[0] in skills.ESCREVER and skills.ESCREVER in aprovacoes.SOLIS_PEDEM
    args = {'nome': 'Resumo de Aula', 'descricao': 'Quando ele pedir o resumo de uma aula.', 'instrucoes': '1. Os 3 pontos.\n2. Uma pergunta.'}
    assert 'guardada' in asyncio.run(skills._escrever(args))
    assert skills.ler('resumo-de-aula')['para'] == ['claude', 'codex']
    assert 'trocada' in asyncio.run(skills._escrever({**args, 'instrucoes': 'Só um ponto.'}))
    assert skills.ler('resumo-de-aula')['instrucoes'] == 'Só um ponto.'
    assert 'Não guardei' in asyncio.run(skills._escrever({**args, 'instrucoes': ' '}))
    assert skills.QUANDO.search('transforma isso numa skill') and not skills.QUANDO.search('quais skills eu tenho?')
