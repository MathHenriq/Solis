"""As automações (automacoes.py): o que dispara, o que não dispara, e os passos."""
import asyncio
import datetime as dt

import pytest

from solis import agente, aprovacoes, automacoes as au, avisos, banco, corpo, web

AGORA = dt.datetime(2026, 12, 28, 10, 0)


@pytest.fixture
def avisados(monkeypatch):
    lista = []

    async def mostrar(t, x, tag, **_):
        lista.append((t, x))
        return True
    monkeypatch.setattr(avisos, 'mostrar', mostrar)
    return lista


@pytest.fixture
def pasta(tmp_path, monkeypatch):
    from solis import organizar
    monkeypatch.setattr(agente, '_dentro', lambda p, projeto=None: str(p).startswith(str(tmp_path / 'livre')))
    monkeypatch.setattr(organizar, '_protegidas', lambda: [])
    (tmp_path / 'livre' / 'Downloads').mkdir(parents=True)
    return tmp_path / 'livre' / 'Downloads'


def volta(minutos=0):
    return asyncio.run(au.uma_volta(AGORA + dt.timedelta(minutes=minutos)))


def nova(**a):
    return asyncio.run(au.guardar({'nome': 'Teste', 'passos': [{'faz': 'avisar', 'texto': 'oi'}], **a}))


def test_arquivo_novo_move_e_da_pra_voltar(pasta, avisados):
    (pasta / 'velho.pdf').write_text('x')
    destino = pasta.parent / 'Contas'
    a = nova(quando='arquivo_novo', pasta=str(pasta), arquivo='pdf', passos=[{'faz': 'mover', 'texto': str(destino)}, {'faz': 'avisar', 'texto': 'Guardei {arquivo}'}])
    assert volta() == []                                   # o que já estava lá não conta
    (pasta / 'boleto.pdf').write_text('metade')
    (pasta / 'foto.png').write_text('x')
    (pasta / 'baixando.pdf.crdownload').write_text('x')
    volta()
    (pasta / 'boleto.pdf').write_text('metade e o resto')   # ainda baixando
    assert volta() == [] and (pasta / 'boleto.pdf').exists()
    [r] = volta()
    assert r['ok'] and (destino / 'boleto.pdf').read_text() == 'metade e o resto' and (pasta / 'velho.pdf').exists() and (pasta / 'foto.png').exists()
    assert avisados == [('Teste', 'Guardei boleto.pdf')]
    # O mesmo nome de novo: não escreve por cima.
    (pasta / 'boleto.pdf').write_text('outro')
    volta()
    volta()
    assert (destino / 'boleto (2).pdf').read_text() == 'outro' and (destino / 'boleto.pdf').read_text() == 'metade e o resto'
    diario = banco.automacao(a['id'])['diario']
    assert len(banco.operacoes_desde(diario, 0)) == 2 and len(banco.mensagens(diario)) == 4  # um diário só
    # Desfazer traz de volta, e a automação não move de novo o que ele acabou de trazer.
    from fastapi.testclient import TestClient
    from solis import main
    desde = max(m['id'] for m in banco.mensagens(diario) if m['papel'] == 'pessoa')
    assert TestClient(main.app).post(f'/conversas/{diario}/voltar', json={'desde': desde, 'conversa': False}).json()['erros'] == []
    assert volta() == [] and volta() == [] and (pasta / 'boleto.pdf').read_text() == 'outro'
    banco.apagar_conversa(diario)
    assert banco.automacao(a['id'])['diario'] is None


def test_o_que_nao_fecha(pasta, tmp_path):
    for a, motivo in (({'quando': 'arquivo_novo', 'pasta': str(tmp_path / 'fora')}, 'não está nas pastas'),
                      ({'quando': 'arquivo_novo', 'pasta': str(pasta), 'passos': [{'faz': 'mover', 'texto': str(pasta)}]}, 'já está nessa'),
                      ({'quando': 'arquivo_novo', 'pasta': str(pasta), 'passos': [{'faz': 'mover', 'texto': str(tmp_path / 'fora')}]}, 'não está nas pastas'),
                      ({'quando': 'gasto', 'passos': [{'faz': 'mover', 'texto': str(pasta)}]}, 'só funciona'),
                      ({'quando': 'horario', 'hora': '9'}, 'acertar'), ({'quando': 'lua cheia'}, 'um destes'), ({'quando': 'gasto', 'passos': []}, 'De 1 a')):
        with pytest.raises(au.Invalida, match=motivo):
            nova(**a)


def test_o_filtro_do_arquivo(pasta):
    f = lambda x: au.montar({'nome': 'a', 'quando': 'arquivo_novo', 'pasta': str(pasta), 'arquivo': x, 'passos': [{'faz': 'avisar', 'texto': 'a'}]})['gatilho']['arquivo']
    assert [f('pdf'), f('.log'), f('boleto'), f('*.zip'), f('')] == ['*.pdf', '*.log', '*boleto*', '*.zip', '*']


def test_pagina(monkeypatch, avisados):
    agora_diz = {'t': 'Ingressos para o show em breve aqui\nAbertura dos portões às dez'}

    async def ler(url, transporte=None, voz=False):
        if agora_diz['t'] is None:
            raise RuntimeError('fora do ar')
        return url, 'Show', agora_diz['t']
    monkeypatch.setattr(web, 'ler', ler)
    nova(quando='pagina_mudou', pagina='show.com', palavra='Comprar')
    nova(nome='Outra', quando='pagina_mudou', pagina='show.com')
    agora_diz['t'] += '\nComprar ingresso agora mesmo'
    assert volta(5) == []                                  # ainda não deu uma hora
    monkeypatch.setattr(au, 'PAGINA_MIN', 0)
    volta(10000)
    assert sorted(avisados) == [('Outra', 'oi\nMudou a página https://show.com (1 trecho novo)'), ('Teste', 'oi\n"Comprar" apareceu em https://show.com')]
    agora_diz['t'] = None
    volta(20000)                                           # fora do ar não é mudança
    assert len(avisados) == 2


def test_gasto_e_compromisso(avisados):
    nova(quando='gasto', valor='100', categoria='mercado')
    nova(nome='Antes', quando='compromisso', minutos_antes=30, compromisso='dentista', passos=[{'faz': 'tarefa', 'texto': 'Sair: {aconteceu}'}])
    for c, cat in ((5000, 'mercado'), (15000, 'transporte'), (12000, 'mercado')):
        banco.adicionar_lancamento('2026-12-28', c, 'gasto', cat, 'compra')
    banco.adicionar_compromisso('Dentista', '2026-12-28', '10:40')
    volta()
    assert avisados == [('Teste', 'oi\nGasto anotado: R$ 120,00 em compra')]
    volta(15)
    volta(16)
    assert [t['texto'] for t in banco.tarefas_abertas(9)] == ['Sair: Dentista às 10:40']


def test_horario_e_ia(monkeypatch, avisados):
    pedidos = []

    async def pedir(nome, pedido):
        pedidos.append(pedido)
        c = banco.nova_conversa()
        return c, 'Resumo do dia: tudo certo.'
    monkeypatch.setattr(au, 'pedir', pedir)
    amanha = (dt.date.today() + dt.timedelta(days=1)).isoformat()
    a = nova(quando='horario', frequencia='uma_vez', hora='08:00', data=amanha, passos=[{'faz': 'ia', 'texto': 'Resuma'}, {'faz': 'tarefa', 'texto': 'Ler: {resultado}'}])
    na_hora = dt.datetime.fromisoformat(f'{amanha}T08:00')
    assert asyncio.run(au.uma_volta(na_hora - dt.timedelta(minutes=1))) == []
    asyncio.run(au.uma_volta(na_hora))
    assert pedidos[0].startswith('Resuma\n\n[O que disparou esta automação') and banco.tarefas_abertas(9)[0]['texto'] == 'Ler: Resumo do dia: tudo certo.'
    assert banco.automacao(a['id'])['ativa'] is False      # uma vez só


def test_o_passo_que_falha_para_os_outros(monkeypatch, avisados):
    async def pedir(nome, pedido):
        raise RuntimeError('sem IA')
    monkeypatch.setattr(au, 'pedir', pedir)
    a = nova(quando='gasto', passos=[{'faz': 'ia', 'texto': 'x'}, {'faz': 'tarefa', 'texto': 'não chega aqui'}])
    banco.adicionar_lancamento('2026-12-28', 100, 'gasto', 'mercado', 'x')
    volta()
    assert banco.tarefas_abertas(9) == [] and 'parou no passo 1' in avisados[0][1]
    assert banco.vezes_da_automacao(a['id'])[0]['ok'] is False


def test_quem_dispara_demais_se_desliga(monkeypatch, avisados):
    monkeypatch.setitem(au.LIMITE_DIA, 'sem_ia', 2)
    a = nova(quando='gasto')
    for _ in range(3):
        banco.adicionar_lancamento('2026-12-28', 100, 'gasto', 'mercado', 'x')
        volta()
    assert banco.automacao(a['id'])['ativa'] is False and 'desliguei' in avisados[-1][1]
    asyncio.run(au.ligar(a['id'], True))
    assert banco.automacao(a['id'])['estado']['ultimo'] == banco.ultimo_lancamento()['id']


def test_o_cartao_mostra_os_passos_e_recusa_o_que_nao_fecha(pasta):
    cartoes = []

    def por(_, e):
        if e[0] == 'aprovacao':
            cartoes.append(e[1])
            aprovacoes.responder(e[1]['id'], True)

    def decidir(e):
        return asyncio.run(aprovacoes.decidir('mcp__solis__criar_automacao', e, por, conversa=banco.nova_conversa()))
    boa = {'nome': 'Boletos', 'quando': 'arquivo_novo', 'pasta': str(pasta), 'arquivo': 'pdf', 'passos': [{'faz': 'mover', 'texto': str(pasta.parent / 'Contas')}]}
    assert decidir(boa).ok and '1. Mover pra' in cartoes[0]['entrada'] and 'Não usa IA' in cartoes[0]['entrada']
    d = decidir({**boa, 'passos': [{'faz': 'explodir', 'texto': 'x'}]})
    assert not d.ok and 'não fecha' in d.mensagem and len(cartoes) == 1


@pytest.mark.parametrize('frase, sim', [
    ('toda vez que eu baixar um pdf, põe na pasta Contas', True), ('quando chegar um arquivo novo em Downloads me avisa', True),
    ('todo boleto que cair em Downloads vai pra pasta Contas', True), ('cria uma automação', True), ('que horas são?', False), ('quando é o Natal?', False),
])
def test_quando_a_ferramenta_aparece(frase, sim):
    assert bool(au.QUANDO.search(frase)) is sim


def test_pela_conversa(pasta):
    f = {x[0]: x[3] for x in au.FERRAMENTAS}
    assert 'criada' in asyncio.run(f['criar_automacao']({'nome': 'A', 'quando': 'gasto', 'passos': {'faz': 'avisar', 'texto': 'x'}}))
    assert '#1 A (ligada)' in asyncio.run(f['ver_automacoes']({}))
    assert 'Desligada' in asyncio.run(f['mudar_automacao']({'numero': '#1', 'acao': 'desligar'}))
    assert 'Apagada' in asyncio.run(f['mudar_automacao']({'numero': '1', 'acao': 'apagar'})) and banco.automacoes() == []


def test_o_cartao_sem_ninguem_olhando_vira_aviso(monkeypatch, avisados):
    """Um cartão sem ninguém olhando vira aviso."""
    from fastapi.responses import StreamingResponse
    from solis import main
    visto = {}

    async def enviar(conversa, envio):
        visto['envio'] = envio

        async def linhas():
            yield '{"etapa": "aprovacao", "resumo": "Rodar no terminal: dir"}\n'
            banco.adicionar(conversa, 'solis', 'Feito.')
            yield '{"etapa": "fim"}\n'
        return StreamingResponse(linhas())
    monkeypatch.setattr(main, 'enviar', enviar)
    _, texto = asyncio.run(main._pedir_da_automacao('Boletos', 'Leia'))
    assert texto == 'Feito.' and visto['envio'].automacao and avisados == [('Boletos espera o seu ok', 'Rodar no terminal: dir')]
