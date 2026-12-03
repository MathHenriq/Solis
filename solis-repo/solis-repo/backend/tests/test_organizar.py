"""Mover, renomear, copiar e apagar arquivos (solis/organizar.py), pra qualquer
cérebro: o que se confere antes do cartão, o cartão com a lista, o voltar
atrás e a Lixeira. A Lixeira do Windows é trocada por uma pasta de teste (os
testes nunca põem nada na Lixeira de verdade do Matheus)."""
import asyncio
import os
import struct
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from solis import agente, aprovacoes, banco, corpo, main, organizar, roteador

_PRA_LIXEIRA = organizar.pra_lixeira  # a de verdade (a fixture troca por uma pasta)


@pytest.fixture(autouse=True)
def lixeira_de_teste(tmp_path, monkeypatch):
    """A Lixeira vira uma pasta: o $R e o $I lado a lado, como a de verdade. E o
    banco numa subpasta: a pasta dele é do Solis, onde nada se mexe."""
    banco.usar(tmp_path / 'dados' / 'solis.db')
    aprovacoes._sempre.clear()  # o "sempre" de um teste não vaza pro outro (a conversa 1 de cada banco novo)
    monkeypatch.setenv('SOLIS_BANCO', str(tmp_path / 'dados' / 'solis.db'))
    pasta = tmp_path / '_lixeira'
    pasta.mkdir()
    contador = iter(range(1, 10_000))

    def pra_lixeira(p, espera=3.0):
        n = next(contador)
        r = pasta / f'$R{n:06d}{p.suffix}'
        os.replace(p, r)
        (pasta / f'$I{n:06d}{p.suffix}').write_bytes(b'info')
        return str(r)

    monkeypatch.setattr(organizar, 'pra_lixeira', pra_lixeira)
    monkeypatch.setattr(organizar, '_tem_lixeira', lambda p: True)
    return pasta


def arquivo(p: Path, texto='x') -> Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding='utf-8')
    return p


def conversa_com_fala(pasta=None):
    c = banco.nova_conversa()
    if pasta:
        banco.guardar_projeto(c, str(pasta), 'pedir')
    banco.adicionar(c, 'pessoa', 'organiza aí')
    return c


# — Antes do cartão ————————————————————————————————————————————————————————————

def test_confere_antes_do_cartao(tmp_path):
    a = arquivo(tmp_path / 'a.txt')
    arquivo(tmp_path / 'b.txt')
    (tmp_path / 'Trabalho').mkdir()

    def recusa(nome, **e):
        return organizar.recusa(nome, e)

    assert 'Não existe' in recusa('mover_arquivos', itens=[{'de': str(tmp_path / 'x.txt'), 'para': str(a)}])
    assert 'não escreve por cima' in recusa('mover_arquivos', itens=[{'de': str(a), 'para': str(tmp_path / 'b.txt')}])
    assert 'já está' in recusa('copiar_arquivos', itens=[{'de': str(a), 'para': str(a)}])
    assert 'mesmo lugar' in recusa('copiar_arquivos', itens=[{'de': str(a), 'para': str(tmp_path / 'c.txt')},
                                                             {'de': str(tmp_path / 'b.txt'), 'para': str(tmp_path / 'c.txt')}])
    assert 'dentro dela mesma' in recusa('mover_arquivos', itens=[{'de': str(tmp_path / 'Trabalho'),
                                                                  'para': str(tmp_path / 'Trabalho' / 'sub' / 'T')}])
    assert 'Faltou' in recusa('mover_arquivos', itens=[])
    # Pra uma pasta que existe: vai pra dentro, com o mesmo nome.
    assert organizar.conferir('mover_arquivos', {'itens': [{'de': str(a), 'para': str(tmp_path / 'Trabalho')}]}) == [
        (a, tmp_path / 'Trabalho' / 'a.txt')]
    # Só a caixa das letras: renomear vale.
    assert recusa('mover_arquivos', itens=[{'de': str(a), 'para': str(tmp_path / 'A.txt')}]) is None
    # Um item só, sem a lista, também vale (o modelo às vezes manda assim).
    assert recusa('mover_arquivos', de=str(a), para=str(tmp_path / 'novo.txt')) is None


def test_nao_mexe_no_windows_nos_programas_na_raiz_nem_no_solis(tmp_path, monkeypatch):
    windows = tmp_path / 'Windows'
    arquivo(windows / 'system32' / 'x.dll')
    monkeypatch.setenv('SystemRoot', str(windows))
    a = arquivo(tmp_path / 'a.txt')
    assert 'pasta do Windows' in organizar.recusa('apagar_arquivos', {'caminhos': [str(windows / 'system32' / 'x.dll')]})
    assert 'tem dentro' in organizar.recusa('mover_arquivos', {'itens': [{'de': str(tmp_path), 'para': 'D:/x'}]})
    assert 'Não ponho nada' in organizar.recusa('copiar_arquivos', {'itens': [{'de': str(a), 'para': str(windows)}]})
    # O banco do Solis (nos testes, o temporário) também.
    assert 'próprio Solis' in organizar.recusa('apagar_arquivos', {'caminhos': [str(banco.arquivo())]})
    assert 'raiz de um disco' in organizar._proibido(Path(Path.home().anchor))
    assert 'pasta de usuário' in organizar._proibido(Path.home())
    # Pôr um arquivo direto na pasta do usuário pode; mexer nela inteira, não.
    assert organizar._proibido(Path.home(), destino=True) is None


def test_sem_lixeira_nao_apaga(tmp_path, monkeypatch):
    a = arquivo(tmp_path / 'a.txt')
    monkeypatch.setattr(organizar, '_tem_lixeira', lambda p: False)
    assert 'não tem Lixeira' in organizar.recusa('apagar_arquivos', {'caminhos': [str(a)]})


def test_caminho_como_o_listar_pasta_mostra(tmp_path, monkeypatch):
    from solis import pc
    docs = tmp_path / 'Documentos'
    a = arquivo(docs / 'contratos' / 'aluguel.pdf')
    monkeypatch.setattr(pc, 'pastas', lambda: [str(docs)])
    assert organizar._caminho('Documentos/contratos/aluguel.pdf', None) == a
    assert organizar._caminho('contratos/aluguel.pdf', str(docs)) == a


# — O cartão ——————————————————————————————————————————————————————————————————————

def test_o_cartao_diz_o_que_e_e_lista_tudo(tmp_path):
    a = arquivo(tmp_path / 'relatorio.docx', 'x' * 2048)
    b = arquivo(tmp_path / 'foto.jpg')
    (tmp_path / 'Trabalho').mkdir()
    resumo, lista = organizar.descrever('mover_arquivos', {'itens': [{'de': str(a), 'para': str(tmp_path / 'final.docx')}]})
    assert resumo == 'Renomear relatorio.docx para final.docx'
    resumo, lista = organizar.descrever('mover_arquivos', {'itens': [
        {'de': str(a), 'para': str(tmp_path / 'Trabalho')}, {'de': str(b), 'para': str(tmp_path / 'Trabalho')}]})
    assert resumo.startswith(f'Mover 2 itens pra {tmp_path / "Trabalho"}') and '2,0 KB' in resumo
    assert lista.splitlines() == [f'{a} → {tmp_path / "Trabalho" / a.name}', f'{b} → {tmp_path / "Trabalho" / b.name}']
    resumo, _ = organizar.descrever('apagar_arquivos', {'caminhos': [str(b)]})
    assert resumo == 'Mandar foto.jpg pra Lixeira (1 bytes)'


def responder_cartoes(cartoes: list, resposta):
    async def esperar():
        while not cartoes:
            await asyncio.sleep(0.01)
        aprovacoes.responder(cartoes[0]['id'], *resposta)
    return esperar()


def test_aprovacao_mostra_a_lista_e_so_mover_tem_sempre(tmp_path):
    a = arquivo(tmp_path / 'a.txt')
    c = conversa_com_fala(tmp_path)
    cartoes = []

    def por(tipo, valor):
        if valor[0] == 'aprovacao':
            cartoes.append(valor[1])

    async def pedir(nome, entrada, resposta):
        tarefa = asyncio.ensure_future(aprovacoes.decidir(nome, entrada, por, conversa=c, projeto=str(tmp_path)))
        await responder_cartoes(cartoes, resposta)
        return await tarefa

    # O que vai falhar nem vira cartão.
    d = asyncio.run(aprovacoes.decidir('mcp__solis__mover_arquivos', {'itens': [{'de': 'nada.txt', 'para': 'b.txt'}]},
                                       por, conversa=c, projeto=str(tmp_path)))
    assert not d.ok and 'Não existe' in d.mensagem and not cartoes
    entrada = {'itens': [{'de': 'a.txt', 'para': 'b.txt'}]}
    d = asyncio.run(pedir('mcp__solis__mover_arquivos', entrada, (True, True)))
    assert d.ok and cartoes[0]['alvo'] == 'Renomear a.txt para b.txt'
    assert cartoes[0]['entrada'] == f'{a} → {tmp_path / "b.txt"}'
    # Sempre nesta conversa: o próximo mover passa sem cartão.
    cartoes.clear()
    assert asyncio.run(aprovacoes.decidir('mcp__solis__mover_arquivos', entrada, por, conversa=c,
                                          projeto=str(tmp_path))).ok and not cartoes
    # Apagar: o "sempre" não vale.
    apagar = {'caminhos': [str(a)]}
    assert asyncio.run(pedir('mcp__solis__apagar_arquivos', apagar, (True, True))).ok
    cartoes.clear()
    assert not asyncio.run(pedir('mcp__solis__apagar_arquivos', apagar, (False,))).ok
    assert cartoes[0]['alvo'] == 'Mandar a.txt pra Lixeira (1 bytes)'


# — Fazer e voltar atrás —————————————————————————————————————————————————————————

def test_mover_copiar_apagar_e_o_voltar_atras_desfaz_tudo(tmp_path, lixeira_de_teste):
    a = arquivo(tmp_path / 'a.txt', 'A')
    b = arquivo(tmp_path / 'b.txt', 'B')
    lixo = arquivo(tmp_path / 'lixo.txt', 'L')
    c = conversa_com_fala()
    fala = banco._con().execute("SELECT MAX(id) FROM mensagens WHERE conversa = ? AND papel = 'pessoa'",
                                (c,)).fetchone()[0]
    saida = organizar.fazer('mover_arquivos', {'itens': [{'de': str(a), 'para': str(tmp_path / 'novo' / 'fundo' / 'a.txt')}]}, c)
    assert saida.startswith('Movi 1 item') and 'voltar atrás' in saida
    assert (tmp_path / 'novo' / 'fundo' / 'a.txt').read_text(encoding='utf-8') == 'A' and not a.exists()
    assert organizar.fazer('copiar_arquivos', {'itens': [{'de': str(b), 'para': str(tmp_path / 'b2.txt')}]}, c).startswith('Copiei')
    assert organizar.fazer('apagar_arquivos', {'caminhos': [str(lixo)]}, c).startswith('Mandei pra Lixeira 1 item')
    assert not lixo.exists() and len(list(lixeira_de_teste.glob('$R*'))) == 1

    cli = TestClient(main.app)
    assert cli.get(f'/conversas/{c}/voltar').json()['ultima'] == fala
    previa = cli.post(f'/conversas/{c}/voltar', json={'desde': fala, 'simular': True}).json()
    assert set(previa['arquivos']) == {str(a), str(tmp_path / 'b2.txt'), str(lixo)} and not previa['erros']
    assert (tmp_path / 'b2.txt').exists()  # simular não mexe
    r = cli.post(f'/conversas/{c}/voltar', json={'desde': fala}).json()
    assert not r['erros']
    assert a.read_text(encoding='utf-8') == 'A' and lixo.read_text(encoding='utf-8') == 'L'
    assert not (tmp_path / 'b2.txt').exists() and b.exists()
    # As pastas que o mover criou saem, se ficaram vazias; a Lixeira fica só com a cópia.
    assert not (tmp_path / 'novo').exists()
    assert [p.name for p in lixeira_de_teste.glob('$R*')] == ['$R000002.txt']
    assert cli.get(f'/conversas/{c}/voltar').json()['ultima'] is None


def test_voltar_atras_diz_o_que_nao_deu(tmp_path):
    a = arquivo(tmp_path / 'a.txt')
    c = conversa_com_fala()
    organizar.fazer('mover_arquivos', {'itens': [{'de': str(a), 'para': str(tmp_path / 'b.txt')}]}, c)
    arquivo(tmp_path / 'a.txt', 'outro')  # alguém pôs outro no lugar
    r = organizar.voltar(banco.operacoes_desde(c, 0))
    assert r['arquivos'] == [] and 'já tem outro no lugar' in r['erros'][0]


def test_le_o_registro_da_lixeira_do_windows(tmp_path):
    caminho = r'C:\Users\Matheus\Downloads\nota fiscal.pdf'
    ft = int((1_700_000_000 + 11644473600) * 1e7)
    i = tmp_path / '$IABC123.pdf'
    i.write_bytes(struct.pack('<qqqi', 2, 1234, ft, len(caminho) + 1) + (caminho + '\0').encode('utf-16-le'))
    assert organizar._ler_info(i) == (caminho, 1_700_000_000.0)
    velho = tmp_path / '$IOLD.pdf'  # o do Windows 7/8: o caminho em 520 bytes fixos
    velho.write_bytes(struct.pack('<qqq', 1, 1, ft) + caminho.encode('utf-16-le').ljust(520, b'\0'))
    assert organizar._ler_info(velho)[0] == caminho


def test_espera_o_windows_escrever_o_registro_de_uma_pasta(tmp_path, monkeypatch):
    """Numa pasta, o Windows escreve o $I uns 10 a 50 ms depois de voltar (medido
    na Lixeira de verdade): olhar uma vez só deixava a pasta sem voltar atrás."""
    p = tmp_path / 'pasta'
    p.mkdir()
    r = tmp_path / '$RXYZ'
    vezes = []
    monkeypatch.setattr(organizar, '_lixo_do_windows', lambda q: os.replace(q, r))
    monkeypatch.setattr(organizar, '_achar_na_lixeira', lambda q, desde: vezes.append(1) or (r if len(vezes) >= 3 else None))
    assert _PRA_LIXEIRA(p) == str(r) and len(vezes) == 3
    vezes.clear()
    monkeypatch.setattr(organizar, '_achar_na_lixeira', lambda q, desde: vezes.append(1) and None)
    p.mkdir()
    monkeypatch.setattr(organizar, '_lixo_do_windows', lambda q: q.rmdir())
    assert _PRA_LIXEIRA(p, espera=0.2) == '' and len(vezes) > 1  # não achou: devolve vazio, sem travar


# — Pra todos os cérebros ————————————————————————————————————————————————————————

def test_as_ferramentas_chegam_a_todo_cerebro_e_o_claude_nao_usa_o_terminal():
    nomes = {f.completo for f in corpo.DO_SOLIS}
    assert organizar.COMPLETOS <= nomes
    assert organizar.COMPLETOS <= aprovacoes.ARQUIVOS
    assert 'apagar_arquivos' in roteador.SISTEMA_CLAUDE and 'nunca o terminal' in roteador.SISTEMA_CORPO
    # Pela voz, ficam guardadas atrás do mais_ferramentas.
    assert set(organizar.NOMES) <= corpo.FORA_DA_VOZ and 'mover' in roteador.NOTA_KIT_VOZ


def test_pela_groq_com_o_cartao_e_o_voltar_atras(tmp_path):
    """De ponta a ponta pelo corpo: a Groq (simulada) pede pra renomear, o cartão
    aparece, ele aprova, o arquivo muda de nome e o voltar atrás desfaz."""
    from tests.test_corpo_editar import rodar
    a = arquivo(tmp_path / 'rascunho.txt', 'texto')
    c = conversa_com_fala(tmp_path)
    saida, g, devolvido, vistos = rodar(c, [
        ('mcp__solis__mover_arquivos', {'itens': [{'de': 'rascunho.txt', 'para': 'final.txt'}]})], aprovar=[True])
    assert saida == 'Pronto.' and devolvido[0].startswith('Movi 1 item')
    cartao = [d for e, d in g.lista if e == 'aprovacao'][0]
    assert cartao['alvo'] == 'Renomear rascunho.txt para final.txt' and cartao['cerebro'] == 'groq'
    assert (tmp_path / 'final.txt').read_text(encoding='utf-8') == 'texto' and not a.exists()
    assert 'mcp__solis__mover_arquivos' in [t['function']['name'] for t in vistos[0]['tools']]
    r = organizar.voltar(banco.operacoes_desde(c, 0))
    assert r['arquivos'] == [str(a)] and a.exists()


def test_pelo_claude_o_contexto_leva_a_conversa_e_o_projeto(tmp_path, monkeypatch):
    import claude_agent_sdk
    monkeypatch.setattr(claude_agent_sdk, 'create_sdk_mcp_server', lambda name, tools: tools)
    a = arquivo(tmp_path / 'a.txt')
    c = conversa_com_fala(tmp_path)
    viva = agente._Viva(c, str(tmp_path), None, 'pedir')
    ferramentas = {t.name: t for t in agente._ferramentas_solis(viva)}
    r = asyncio.run(ferramentas['mover_arquivos'].handler({'itens': [{'de': 'a.txt', 'para': 'b.txt'}]}))
    assert r['content'][0]['text'].startswith('Movi 1 item')
    assert (tmp_path / 'b.txt').exists() and not a.exists()
    assert banco.operacoes_desde(c, 0)[0]['tipo'] == 'mover'
