"""A linha do tempo (linha.py): quem mudou o quê, em ordem, e o que dá pra voltar."""
from pathlib import Path

from fastapi.testclient import TestClient

from solis import banco, linha, main, organizar


def falar(texto, cerebro='groq', privada=False, conversa=None):
    c = conversa or banco.nova_conversa()
    m = banco.adicionar(c, 'pessoa', texto, privada=privada)
    return c, m, lambda: banco.adicionar(c, 'solis', 'Feito.', cerebro=cerebro)


def test_junta_quem_o_que_e_o_voltar(tmp_path, monkeypatch):
    monkeypatch.setattr(organizar, '_protegidas', lambda: [])
    a, b = tmp_path / 'a.py', tmp_path / 'b.txt'
    a.write_text('antes')
    b.write_text('b')
    nexus = banco.criar_agente(nome='Zeca', cargo='Código', instrucoes='x', cerebro=None)
    c1, m1, fim = falar('Arruma o a.py')
    banco.abrir_vez(nexus['id'], c1, None)
    banco.guardar_copia(c1, str(a), True, b'antes')
    a.write_text('depois')
    banco.registrar_acao(c1, 'mcp__solis__PowerShell', {'command': 'npm test'}, 'aprovado: Rodar no terminal: npm test', True)
    banco.registrar_acao(c1, 'mcp__solis__PowerShell', {'command': 'x'}, 'recusado: Rodar no terminal: x', False)
    fim()
    c2, _, fim = falar('Move o b', privada=True)
    organizar.fazer('mover_arquivos', {'itens': [{'de': str(b), 'para': str(tmp_path / 'c.txt')}]}, c2)
    banco.guardar_copia(c2, str(a), True, b'depois')
    fim()
    por = {l['conversa']: l for l in linha.juntar()}
    um, dois = por[c1], por[c2]
    assert um['quem'] == 'Zeca' and um['cerebro'] == 'groq' and um['pedido'] == 'Arruma o a.py' and um['volta'] and um['mensagem'] == m1
    assert um['arquivos'] == [{'tipo': 'mudou', 'caminho': str(a), 'para': None}] and um['comandos'] == ['Rodar no terminal: npm test']
    assert dois['pedido'] == 'Mensagem privada' and dois['quem'] == 'Solis' and {x['tipo'] for x in dois['arquivos']} == {'mudou', 'moveu'}
    assert [l['conversa'] for l in linha.juntar(agente=nexus['id'])] == [c1]
    with TestClient(main.app) as cli:
        assert len(cli.get('/linha-do-tempo').json()['linhas']) == 2
        assert cli.post(f'/conversas/{c2}/voltar', json={'desde': dois['mensagem'], 'conversa': False}).json()['erros'] == []
    assert b.exists() and Path(a).read_text() == 'depois'
    assert c2 not in {l['conversa'] for l in linha.juntar()}      # voltou: sai da linha


def test_avisa_quando_outro_mexeu_depois(tmp_path, monkeypatch):
    horas = iter(f'2099-01-01T10:0{n}:00+00:00' for n in range(9))
    c1, _, _ = falar('um')
    c2, _, _ = falar('dois')
    monkeypatch.setattr(banco, '_agora', lambda: next(horas))
    banco.guardar_copia(c1, str(tmp_path / 'x'), False, None)
    banco.guardar_copia(c2, str(tmp_path / 'x'), True, b'1')
    novo, velho = linha.juntar()
    assert (novo['conversa'], novo['depois']) == (c2, []) and (velho['conversa'], velho['depois']) == (c1, ['Solis'])
    assert velho['arquivos'][0]['tipo'] == 'criou'


def test_o_do_claude_mostra_o_arquivo_aprovado(tmp_path):
    c, m, _ = falar('muda')
    banco.registrar_acao(c, 'Edit', {'file_path': 'C:/p/x.ts'}, 'aceito pelo modo: Mudar x.ts', True)
    with banco._con() as con:
        con.execute('INSERT INTO pontos_volta VALUES (?, ?, ?, ?, ?, 1, ?)', (m, c, 's', 'u', 'C:/p', banco._agora()))
    [l] = linha.juntar()
    assert l['volta'] and l['arquivos'][0]['caminho'] == 'C:/p/x.ts' and l['comandos'] == []
