"""Os agentes (agentes.py): o pedido a um agente é uma conversa de verdade, por
qualquer cérebro, com o histórico, os cartões, o Gerente e o parar."""
import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from solis import agentes, aprovacoes, banco, cerebros, corpo, main, olhos, personalidades, roteador


@pytest.fixture
def cerebro(monkeypatch):
    """O cérebro de mentira: guarda o que recebeu e responde pelo nome do agente."""
    vistos, respostas = [], {}
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'claude', 'local'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda nome: True)

    async def responder(ordem, modelo, conversa, historico, memorias, trechos, resumo, mensagem, etapas, voz=False,
                        notas='', agente=False):
        a = banco.vez_da_conversa(conversa)
        nome = banco.agente(a['agente'])['nome'] if a else None
        vistos.append({'ordem': ordem, 'conversa': conversa, 'pedido': mensagem, 'notas': notas, 'agente': agente,
                       'nome': nome, 'etapas': etapas})
        r = respostas.get(nome, f'Pronto, de {nome}.')

        async def fluxo():
            yield (await r(conversa, etapas)) if callable(r) else r
        return fluxo(), ordem[0]
    monkeypatch.setattr(roteador, 'responder', responder)

    async def nada(*a, **k):
        raise AssertionError('o pedido a um agente não vira memória nem tarefa')
    monkeypatch.setattr(main, '_depois', nada)
    return type('C', (), {'vistos': vistos, 'respostas': respostas})


def ctx(conversa=None, **k):
    return olhos.Contexto(conversa=conversa, **k)


def chamar(agente, pedido='Pesquise X', conversa=None, **k):
    return asyncio.run(agentes.chamar({'agente': agente, 'pedido': pedido}, ctx(conversa, **k)))


def test_a_equipe_de_nascenca():
    assert [agentes.rotulo(a) for a in banco.agentes()] == [
        'Manager · Gerente', 'Atlas · Pesquisador', 'Nexus · Desenvolvedor', 'Athena · Documentadora',
        'Sentinel · Revisor', 'Argos · Avaliador']
    for dito in ('atlas', 'o pesquisador', 'Atlas · Pesquisador', 'ATLAS'):
        assert agentes.achar(dito)['nome'] == 'Atlas'
    assert agentes.achar('') is None and agentes.achar('Fulano') is None


def test_quem_ja_existia_fica_na_equipe_do_solis(tmp_path):
    """O banco dele, de antes das equipes (versão 40), com um agente que ele criou."""
    caminho = tmp_path / 'velho.db'
    banco.usar(caminho)
    banco.criar_agente('Zeca', 'Cozinheiro', 'Você cozinha.', 'groq')
    banco._con().execute('ALTER TABLE agentes DROP COLUMN equipe')
    for coluna in ('cerebro', 'modelo'):  # a migração 43
        banco._con().execute(f'ALTER TABLE agendadas DROP COLUMN {coluna}')
    banco._con().execute('PRAGMA user_version = 40')
    banco._con().commit()
    banco.usar(caminho)
    assert {a['equipe'] for a in banco.agentes()} == {'solis'} and len(banco.agentes()) == 7
    assert agentes.achar('Zeca')['cerebro'] == 'groq'


def test_chamar_faz_o_trabalho_numa_conversa_dele(cerebro):
    minha = banco.nova_conversa()
    banco.adicionar(minha, 'pessoa', 'pede pro Atlas pesquisar X')
    r = chamar('Atlas', conversa=minha)
    assert r == 'Atlas · Pesquisador terminou. O resultado:\n\nPronto, de Atlas.'
    v = cerebro.vistos[0]
    assert v['agente'] and v['pedido'] == 'Pesquise X' and 'Atlas · Pesquisador' in v['notas']
    assert v['ordem'] == ['groq', 'claude', 'local']  # sem preferido, a ordem dele
    vez = banco.vezes(agentes.achar('Atlas')['id'])[0]
    assert (vez['estado'], vez['pedido'], vez['cerebro'], vez['de']) == ('feito', 'Pesquise X', 'groq', minha)
    # A parte dele não enche os Recentes: abre pela tela Agentes.
    assert [c['id'] for c in banco.conversas()] == [minha]


def test_o_cerebro_preferido_vai_na_frente_e_os_outros_ficam_de_reserva(cerebro):
    chamar('Nexus')
    assert cerebro.vistos[0]['ordem'] == ['claude', 'groq', 'local']


def test_gasto_no_pedido_do_agente_nao_e_lancado(cerebro):
    chamar('Atlas', 'gastei 50 no mercado')
    assert cerebro.vistos  # foi pro cérebro, e não pro atalho em código


def test_o_gerente_chama_a_equipe_e_so_ele(cerebro):
    async def gerente(conversa, _):
        a, b = await asyncio.gather(agentes.chamar({'agente': 'Atlas', 'pedido': 'parte 1'}, ctx(conversa)),
                                    agentes.chamar({'agente': 'Athena', 'pedido': 'parte 2'}, ctx(conversa)))
        return a + b

    async def atlas(conversa, _):
        return await agentes.chamar({'agente': 'Athena', 'pedido': 'faz pra mim'}, ctx(conversa))
    cerebro.respostas.update(Manager=gerente, Atlas=atlas)
    r = chamar('Gerente', 'a missão')
    assert 'Pronto, de Athena.' in r and 'Só o Gerente chama outros agentes' in r
    # Os dois começam ao mesmo tempo: qual chega antes varia com a máquina cheia.
    assert cerebro.vistos[0]['nome'] == 'Manager' and sorted(v['nome'] for v in cerebro.vistos[1:]) == ['Athena', 'Atlas']
    assert 'A sua equipe' in cerebro.vistos[0]['notas'] and 'Sentinel · Revisor' in cerebro.vistos[0]['notas']
    assert not any('A sua equipe' in v['notas'] for v in cerebro.vistos[1:])


def test_a_missao_tem_limite_mesmo_com_tudo_ao_mesmo_tempo(cerebro):
    async def gerente(conversa, _):
        rs = await asyncio.gather(*(agentes.chamar({'agente': 'Atlas', 'pedido': f'{i}'}, ctx(conversa)) for i in range(9)))
        outro = await agentes.chamar({'agente': 'Manager', 'pedido': 'x'}, ctx(conversa))
        return f'{sum("terminou" in r for r in rs)} feitas; {outro}'
    cerebro.respostas['Manager'] = gerente
    r = chamar('Manager')
    assert f'{agentes.CHAMADAS_MAX} feitas' in r and 'Um gerente não chama outro' in r


def test_o_cartao_do_agente_aparece_em_quem_chamou(cerebro):
    marcados, estados = [], []

    async def atlas(conversa, etapas):
        etapas.marcar('aprovacao', id='x1', ferramenta='PowerShell', resumo='Rodar', alvo='dir')
        await asyncio.sleep(0.02)
        estados.append(agentes.estado(agentes.vez_de_agora(2)))
        etapas.marcar('aprovacao_resposta', id='x1', aprovado=True)
        await asyncio.sleep(0.02)
        estados.append(agentes.estado(agentes.vez_de_agora(2)))
        return 'ok'
    cerebro.respostas['Atlas'] = atlas
    chamar('Atlas', marcar=lambda etapa, **d: marcados.append((etapa, d)))
    assert [(e, d['id'], d['agente']) for e, d in marcados] == [
        ('aprovacao', 'x1', 'Atlas'), ('aprovacao_resposta', 'x1', 'Atlas')]
    assert estados == ['esperando', 'trabalhando'] and agentes.estado(agentes.vez_de_agora(2)) == 'feito'


def test_parar_quem_chamou_para_o_agente(cerebro):
    async def tudo():
        comecou, parou = asyncio.Event(), []

        async def atlas(conversa, _):
            comecou.set()
            try:
                await asyncio.sleep(30)
            except asyncio.CancelledError:
                parou.append(conversa)
                raise
        cerebro.respostas['Atlas'] = atlas
        t = asyncio.create_task(agentes.chamar({'agente': 'Atlas', 'pedido': 'x'}, ctx()))
        await asyncio.wait_for(comecou.wait(), 5)
        t.cancel()
        with pytest.raises(asyncio.CancelledError):
            await t
        for _ in range(100):
            if parou:
                break
            await asyncio.sleep(0.01)
        return parou
    assert asyncio.run(tudo())
    assert banco.vezes(2)[0]['estado'] == 'parou'


def test_do_laco_do_claude_a_conversa_nasce_no_do_servidor(cerebro):
    """As ferramentas do Claude rodam noutra thread (agente.py)."""
    lacos = []

    async def atlas(conversa, _):
        lacos.append(asyncio.get_running_loop())
        return 'ok'
    cerebro.respostas['Atlas'] = atlas

    async def tudo():
        agentes.laco = asyncio.get_running_loop()
        r = await asyncio.to_thread(chamar, 'Atlas')
        return r, lacos == [agentes.laco]
    r, no_servidor = asyncio.run(tudo())
    assert 'terminou' in r and no_servidor


def test_pela_voz_ele_nao_espera_e_o_aviso_vem_depois(cerebro, monkeypatch):
    avisados = []

    async def mostrar(titulo, texto, tag='', **_):
        avisados.append((titulo, texto))
    monkeypatch.setattr(agentes.avisos, 'mostrar', mostrar)

    async def tudo():
        conversa = banco.nova_conversa()
        agentes.pela_voz.add(conversa)
        try:
            r = await agentes.chamar({'agente': 'Atlas', 'pedido': 'x'}, ctx(conversa))
        finally:
            agentes.pela_voz.discard(conversa)
        antes = list(avisados)
        await asyncio.gather(*agentes._tarefas)
        return r, antes
    r, antes = asyncio.run(tudo())
    assert 'começou a trabalhar' in r and 'ainda não tem o resultado' in r and antes == []
    assert avisados == [('Atlas · Pesquisador', 'Pronto, de Atlas.')]


def test_o_que_falha_diz_que_falhou(cerebro):
    async def cai(conversa, _):
        raise RuntimeError('caiu')
    cerebro.respostas['Atlas'] = cai
    assert chamar('Atlas').startswith('Não terminou: Atlas · Pesquisador (')
    assert banco.vezes(2)[0]['estado'] == 'falhou'


def test_interrompida_quando_o_servidor_caiu_no_meio():
    banco.abrir_vez(2, banco.nova_conversa(), None)
    assert agentes.estado(agentes.vez_de_agora(2)) == 'interrompida'


def test_criar_pede_o_cartao_com_as_instrucoes_inteiras():
    entrada = {'nome': 'Caçador', 'cargo': 'Vagas', 'instrucoes': 'Você procura vagas de análise de dados. ' * 20}
    mandados = []

    def por(tipo, valor=None):
        mandados.append(valor)
        if valor[0] == 'aprovacao':
            asyncio.get_running_loop().call_soon(aprovacoes.responder, valor[1]['id'], True)
    assert asyncio.run(aprovacoes.decidir('mcp__solis__criar_agente', entrada, por, conversa=None)).ok
    cartao = mandados[0][1]
    assert cartao['resumo'] == 'Criar o agente Caçador · Vagas' and cartao['entrada'] == entrada['instrucoes']
    assert 'Criado: Caçador · Vagas' in asyncio.run(agentes.criar(entrada))
    # De novo com o mesmo nome: muda, e o cartão diz isso.
    assert agentes.resumo_criar({'nome': 'caçador'}) == 'Mudar o agente Caçador · Vagas'
    asyncio.run(agentes.criar({'nome': 'cacador', 'instrucoes': 'Só remotas.'}))
    a = agentes.achar('Caçador')
    assert (a['nome'], a['cargo'], a['instrucoes']) == ('Caçador', 'Vagas', 'Só remotas.')


def _do_ed():
    banco.criar_agente('Zeca', 'Cozinheiro', 'Você monta cardápio.', equipe='ed')
    conversa = banco.nova_conversa()
    personalidades.escolher(conversa, 'Ed, monta meu cardápio')
    return conversa


def test_a_equipe_responde_a_quem_responde_na_conversa(cerebro, monkeypatch):
    conversa = _do_ed()
    nota = agentes.nota_da_equipe('ed')
    assert 'Zeca · Cozinheiro' in nota and 'Atlas' not in nota and 'responda você' in nota
    # Quem não tem equipe não gasta nada com isso, e o Solis já vê todos na ferramenta.
    assert agentes.nota_da_equipe('eva') == agentes.nota_da_equipe('solis') == agentes.nota_da_equipe('psia') == ''
    assert agentes.tem_equipe(conversa) and not agentes.tem_equipe(banco.nova_conversa())
    assert 'Zeca · Cozinheiro (na equipe do Ed)' in agentes.quem_ha()
    # Na resposta dele a nota vai, e o agente sabe pra quem trabalha.
    async def nada(*a, **k):
        pass
    monkeypatch.setattr(main, '_depois', nada)
    TestClient(main.app).post(f'/conversas/{conversa}/mensagens', json={'texto': 'Ed, e o de amanhã?'})
    assert 'A sua equipe:\n- Zeca · Cozinheiro' in cerebro.vistos[-1]['notas']
    chamar('Zeca', conversa=conversa)
    assert 'Você é da equipe do Ed' in cerebro.vistos[-1]['notas']


def test_do_fundo_quem_conta_e_o_dono_da_equipe(cerebro, monkeypatch):
    monkeypatch.setattr(agentes.avisos, 'mostrar', lambda *a, **k: asyncio.sleep(0))
    conversa = _do_ed()

    async def tudo():
        await agentes.chamar({'agente': 'Zeca', 'pedido': 'x', 'ao_fundo': True}, ctx(conversa))
        await asyncio.gather(*agentes._tarefas)
    asyncio.run(tudo())
    ultima = banco.mensagens(conversa)[-1]
    assert ultima['personalidade'] == 'ed' and 'Zeca · Cozinheiro terminou' in ultima['texto']


def test_o_agente_criado_com_o_ed_nasce_na_equipe_dele():
    conversa = _do_ed()
    entrada = {'nome': 'Rita', 'cargo': 'Corrida', 'instrucoes': 'Você monta planilha de corrida.'}
    assert agentes.resumo_criar(entrada, conversa) == 'Criar o agente Rita · Corrida, na equipe do Ed'
    assert 'na equipe do Ed' in asyncio.run(agentes.criar(entrada, conversa))
    # Mudar por outra conversa não tira da equipe; dizendo de quem é, muda, e o cartão conta.
    asyncio.run(agentes.criar({**entrada, 'instrucoes': 'Só na rua.'}, None))
    assert agentes.achar('Rita')['equipe'] == 'ed'
    assert agentes.resumo_criar({**entrada, 'equipe': 'eva'}) == 'Mudar o agente Rita · Corrida, que passa pra equipe da Eva'
    # A PSIA não tem equipe: o que for criado ali responde ao Solis.
    psia = banco.nova_conversa()
    personalidades.escolher(psia, 'PSIA, posso falar?')
    assert agentes.equipe_pedida({}, psia) == 'solis'


def test_o_que_foi_dito_a_psia_nao_vai_pro_cerebro_de_outro(cerebro):
    """O Claude, liberado por ele, pensa com a PSIA e chama um agente: o pedido só pode rodar no PC."""
    minha = banco.nova_conversa()
    banco.adicionar(minha, 'pessoa', 'ando me sentindo sozinho', intima=True)
    chamar('Atlas', 'como lidar com isso', conversa=minha)
    v = cerebro.vistos[0]
    assert v['ordem'] == ['local'] and banco.mensagens(v['conversa'])[0]['privada']
    # Uma fala comum depois, na mesma conversa, volta à ordem dele.
    banco.adicionar(minha, 'pessoa', 'qual o preço do pneu?')
    chamar('Atlas', 'preço de pneu', conversa=minha)
    assert cerebro.vistos[1]['ordem'] == ['groq', 'claude', 'local']


def test_as_ferramentas_dizem_quem_existe_agora():
    banco.criar_agente('Zeca', 'Cozinheiro', 'Você cozinha.')
    specs = asyncio.run(corpo.Corpo(None, navegar=False, cerebro='groq').especificacoes())
    f = next(s['function'] for s in specs if s['function']['name'] == 'mcp__solis__chamar_agente')
    assert 'Zeca · Cozinheiro' in f['description']


@pytest.mark.parametrize('texto,vai', [
    ('pede pro Atlas ver o preço', True), ('cria um agente que procura vagas', True), ('o que a Athena achou?', True),
    ('quanto é 2 + 2?', False), ('comprei um atlas novo', False), ('ele é agenteado', False),
])
def test_o_pedido_que_fala_de_agente_vai_com_as_ferramentas(texto, vai):
    assert agentes.citado(texto) is vai


def test_agendada_com_agente(cerebro):
    cli = TestClient(main.app)
    base = {'nome': 'Vagas', 'pedido': 'Procure vagas', 'frequencia': 'diaria', 'hora': '08:00'}
    a = cli.post('/agendadas', json={**base, 'agente': 2}).json()
    assert a['agente'] == {'id': 2, 'nome': 'Atlas'}
    assert cli.post('/agendadas', json={**base, 'agente': 99}).status_code == 404
    # Mudar o horário sem dizer o agente não tira o agente.
    assert cli.put(f'/agendadas/{a["id"]}', json={**base, 'hora': '09:00'}).json()['agente']['nome'] == 'Atlas'

    async def tudo():
        c = await main._agendada_do_agente(banco.agendada(a['id']), banco.agente(2))
        await asyncio.gather(*agentes._tarefas)
        return c
    conversa = asyncio.run(tudo())
    assert banco.titulo(conversa) == 'Vagas' and banco.vezes(2)[0]['estado'] == 'feito'
    assert banco.agendada(a['id'])['ultima_conversa'] == conversa
    assert [c['id'] for c in banco.conversas()] == [conversa]  # essa aparece nos Recentes
    # Apagar o agente desliga a tarefa dele, em vez de rodar com outro.
    assert cli.delete('/agentes/2').status_code == 200
    assert banco.agendada(a['id'])['ativa'] is False


def test_rotas():
    cli = TestClient(main.app)
    novo = {'nome': ' Caçador ', 'cargo': 'Vagas', 'instrucoes': 'Você procura vagas.', 'cerebro': 'groq'}
    a = cli.post('/agentes', json=novo).json()
    assert (a['nome'], a['estado'], a['ultima'], a['horarios']) == ('Caçador', 'parado', None, [])
    for ruim in ({'nome': 'cacador'}, {'nome': ''}, {'nome': 'X', 'instrucoes': ' '}, {'nome': 'X', 'cerebro': 'hal'}):
        assert cli.post('/agentes', json={**novo, **ruim}).status_code == 400
    assert cli.put(f'/agentes/{a["id"]}', json={**novo, 'cerebro': None}).json()['cerebro'] is None
    assert a['equipe'] == 'solis' and cli.post('/agentes', json={**novo, 'nome': 'Y', 'equipe': 'psia'}).status_code == 400
    assert cli.put(f'/agentes/{a["id"]}', json={**novo, 'equipe': 'ed'}).json()['equipe'] == 'ed'
    assert cli.put(f'/agentes/{a["id"]}', json=novo).json()['equipe'] == 'ed'  # sem dizer, fica onde está
    assert cli.post(f'/agentes/{a["id"]}/chamar', json={'pedido': ' '}).status_code == 400
    assert cli.post('/agentes/99/chamar', json={'pedido': 'x'}).status_code == 404
    assert cli.get(f'/agentes/{a["id"]}/vezes').json() == {'vezes': []}
    assert cli.delete(f'/agentes/{a["id"]}').status_code == 200 and len(cli.get('/agentes').json()['agentes']) == 6


def test_o_que_e_privado_segue_so_no_local(cerebro):
    minha = banco.nova_conversa()
    banco.adicionar(minha, 'pessoa', 'isso é privado: ...', privada=True)
    chamar('Nexus', conversa=minha, privado=True)
    assert cerebro.vistos[0]['ordem'] == ['local']


# — Só olha, e o que ele aprende com as correções (licoes.py, limites.py) ————————————————————————————————————————
def _rodar(conversa, *chamadas, pedidos=None, **k):
    pedidos = [] if pedidos is None else pedidos

    async def tudo():
        return [await aprovacoes.decidir(n, e, lambda t, v=None: pedidos.append((t, v)), conversa=conversa, **k) for n, e in chamadas]
    return asyncio.run(tudo())


def _vez(nome='Lia', **k):
    a = banco.criar_agente(nome, 'Fiscal', 'Você confere.', 'groq', **k)
    conversa = banco.nova_conversa()
    banco.abrir_vez(a["id"], conversa, None)
    return a, conversa


def test_quem_so_olha_nao_muda_nada_e_nao_mostra_cartao(tmp_path):
    a, conversa = _vez(so_olha=True)
    assert banco.agente(a['id'])['so_olha']
    solis = 'mcp__solis__'
    nao = [('Write', {'file_path': str(tmp_path / 'a.txt'), 'content': 'x'}), ('Bash', {'command': 'ls'}), (solis + 'criar_lembrete', {'texto': 'x'}),
           (solis + 'mandar_no_whatsapp', {'texto': 'x'}), (solis + 'pedir_entrega', {}), (solis + 'chamar_agente', {}), ('mcp__navegador__browser_click', {}),
           (solis + 'uma_que_ainda_nao_existe', {}), ('mcp__notion__criar', {})]
    pedidos = []
    assert [d.ok for d in _rodar(conversa, *nao, pedidos=pedidos)] == [False] * len(nao)
    assert not pedidos and not aprovacoes._pendentes
    sim = [('WebSearch', {'query': 'x'}), (solis + 'buscar_memoria', {'busca': 'x'}), (solis + 'ver_agenda', {})]
    assert all(d.ok for d in _rodar(conversa, *sim)) and _rodar(conversa, ('mcp__claude_ai_Notion__ler', {}), so_le=True)[0].ok
    # Outro agente, e a conversa comum, seguem como eram.
    assert _rodar(_vez('Ana')[1], (solis + 'criar_lembrete', {'texto': 'x'}))[0].ok and _rodar(None, (solis + 'criar_lembrete', {'texto': 'x'}))[0].ok
    assert 'só olha' in agentes.nota(banco.agente(a['id']))


def test_so_olha_pela_tela_e_pela_conversa():
    c = TestClient(main.app)
    a = c.post('/agentes', json={'nome': 'Lia', 'instrucoes': 'Você confere.', 'so_olha': True}).json()
    assert a['so_olha'] and a['licoes'] == []
    # Quem salva sem dizer não muda o que já era.
    assert c.put(f'/agentes/{a["id"]}', json={'nome': 'Lia', 'instrucoes': 'Você confere tudo.'}).json()['so_olha']
    assert not c.put(f'/agentes/{a["id"]}', json={'nome': 'Lia', 'instrucoes': 'Você confere.', 'so_olha': False}).json()['so_olha']
    pede = {'nome': 'Bia', 'cargo': 'Fiscal', 'instrucoes': 'Você confere os gastos.', 'so_olha': True}
    assert 'só olha' in agentes.resumo_criar(pede)
    asyncio.run(agentes.criar(pede, None))
    assert agentes.achar('Bia')['so_olha']
    asyncio.run(agentes.criar({**pede, 'so_olha': None}, None))
    assert agentes.achar('Bia')['so_olha']


def test_o_hook_do_claude_tambem_para_as_livres():
    from solis import agente
    _, conversa = _vez(so_olha=True)
    viva = agente._Viva(conversa, None, None, 'pedir')
    antes = agente._proibido_antes(viva)
    r = asyncio.run(antes({'tool_name': 'mcp__solis__criar_lembrete', 'tool_input': {'texto': 'x'}}, None, None))
    assert r['hookSpecificOutput']['permissionDecision'] == 'deny' and 'só olha' in r['hookSpecificOutput']['permissionDecisionReason']
    assert asyncio.run(antes({'tool_name': 'WebSearch', 'tool_input': {'query': 'x'}}, None, None)) == {}


def _escrever(conversa, texto):
    with TestClient(main.app) as c:
        r = c.post(f'/conversas/{conversa}/mensagens', json={'texto': texto})
        assert r.status_code == 200, r.text


def test_voltar_a_conversa_do_agente_e_falar_com_ele(cerebro, monkeypatch):
    async def nada(*a, **k):
        return None
    monkeypatch.setattr(main, '_depois', nada)
    a, conversa = _vez()
    banco.adicionar(conversa, 'pessoa', 'Pesquise três monitores')
    banco.adicionar(conversa, 'solis', 'Achei três.', cerebro='claude')
    _escrever(conversa, 'Da próxima vez, traga o preço em reais.')
    v = cerebro.vistos[-1]
    assert 'você é Lia · Fiscal' in v['notas'] and 'falando com você agora' in v['notas'] and v['ordem'][0] == 'groq'
    # O que ele corrigiu é da Lia, não de todo mundo.
    from solis import jeito
    assert [x['texto'] for x in banco.licoes('agente', a['id'])] == ['Da próxima vez, traga o preço em reais'] and not jeito.listar()
    assert 'vale sempre:\n- Da próxima vez, traga o preço em reais' in agentes.nota(banco.agente(a['id']))
    assert 'preço em reais' not in agentes.nota(agentes.achar('Atlas'))
    c = TestClient(main.app)
    (l,) = next(x for x in c.get('/agentes').json()['agentes'] if x['id'] == a['id'])['licoes']
    assert c.delete(f'/agentes/{a["id"]}/licoes/{l["id"]}').json()['ok'] and not banco.licoes('agente', a['id'])
    # O assunto é do Assessor, e quem continua respondendo é ela.
    _escrever(conversa, 'E quanto eu gastei nos gastos do orçamento?')
    assert 'você é Lia' in cerebro.vistos[-1]['notas'] and banco.mensagens(conversa)[-1]['personalidade'] is None
    # Chamou o Ed ali: quem responde é o Ed.
    _escrever(conversa, 'Ed, o que você acha disso?')
    assert 'você é Lia' not in cerebro.vistos[-1]['notas']


def test_o_trabalho_do_agente_nao_sai_assinado_por_outro(cerebro):
    banco.criar_agente('Lia', 'Fiscal', 'Você confere.')
    chamar('Lia', 'Confere os gastos e o orçamento do Ed')
    assert banco.mensagens(cerebro.vistos[-1]['conversa'])[-1]['personalidade'] is None


def test_a_ia_so_e_chamada_quando_parece_regra(cerebro, monkeypatch):
    from solis import licoes, mesa
    a, conversa = _vez()
    pedidos = []

    async def alguem(funcao, sistema, prompt):
        pedidos.append(prompt)
        return json.dumps({'regras': ['Os preços vêm sempre com o frete incluído.']}), 'groq'
    monkeypatch.setattr(mesa, 'alguem', alguem)
    assert not licoes.parece_regra('E qual deles é o mais leve?') and not licoes.parece_regra('Da próxima vez, traga o preço em reais.')
    frase = 'Os preços têm que vir com o frete incluído toda vez, senão não serve'
    assert licoes.parece_regra(frase) and not licoes.na_hora(a, frase)
    assert asyncio.run(licoes.aprender('agente', a['id'], frase, 'Pesquise monitores')) == 1
    assert len(pedidos) == 1 and 'Pesquise monitores' in pedidos[0]
    assert [x['texto'] for x in banco.licoes('agente', a['id'])] == ['Os preços vêm sempre com o frete incluído.']


def test_cerebro_desligado_nao_volta_pelo_costume(cerebro, monkeypatch):
    """O Nexus prefere o Claude de nascença, e ele era chamado mesmo desligado em Configurações (medido em 01/01/2027)."""
    async def nada(*a, **k):
        return None
    monkeypatch.setattr(main, '_depois', nada)
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'local'])
    assert agentes.achar('Nexus')['cerebro'] == 'claude'
    chamar('Nexus', 'Escreva um arquivo')
    assert cerebro.vistos[-1]['ordem'] == ['groq', 'local']
    asyncio.run(_ler_tudo(main.Envio(texto='as notícias de hoje', agendada='Notícias')))
    asyncio.run(_ler_tudo(main.Envio(texto='compare três monitores', pesquisa=True)))
    assert all('claude' not in v['ordem'] for v in cerebro.vistos[-2:]) and len(cerebro.vistos) == 3
    # Escolhido na hora, vale.
    asyncio.run(_ler_tudo(main.Envio(texto='as notícias de hoje', agendada='Notícias', cerebro='claude')))
    assert cerebro.vistos[-1]['ordem'][0] == 'claude'


async def _ler_tudo(envio):
    async for _ in (await main.enviar(banco.nova_conversa(), envio)).body_iterator:
        pass


def test_quem_responde_sabe_de_que_agente_ele_fala():
    nota = agentes.nota_dos_citados('O Atlas é bom em quê?')
    assert 'Atlas · Pesquisador' in nota and 'Nexus' not in nota
    assert agentes.nota_dos_citados('que dia é hoje?') == '' == agentes.nota_dos_citados('o atlasdecor fecha às 18h?')


def test_criado_falando_com_o_ed_e_da_equipe_do_ed_mesmo_que_a_ia_escreva_solis():
    conversa = banco.nova_conversa()
    banco.guardar_personalidade(conversa, 'ed')
    banco.adicionar(conversa, 'pessoa', 'Ed, cria um agente que monta cardápio, o nome dele é Nico')
    assert agentes.equipe_pedida({'equipe': 'solis'}, conversa) == 'ed'
    banco.adicionar(conversa, 'pessoa', 'Ed, cria outro, mas na equipe do Solis')
    assert agentes.equipe_pedida({'equipe': 'solis'}, conversa) == 'solis'
