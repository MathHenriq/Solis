"""A oficina (oficina.py): a peça nova só entra com o código aprovado e testado, e só roda o que foi aprovado."""
import asyncio
import json

import pytest

from solis import agentes, aprovacoes, banco, oficina as of, olhos, pesquisador

SOMA = 'import json, sys\nd = json.load(sys.stdin)\nprint("Total:", d["a"] + d["b"])\n'
FICHA = {'descricao': 'Soma dois números.', 'dados': {'a': 'um número', 'b': 'outro'}, 'exemplos': [{'dados': {'a': 1, 'b': 2}, 'contem': 'Total: 3'}]}


@pytest.fixture(autouse=True)
def casa(tmp_path, monkeypatch):
    from solis import agente
    monkeypatch.setattr(agente, '_pasta_trabalho', lambda: tmp_path / 'trabalho')
    monkeypatch.setattr(banco, 'pasta', lambda: tmp_path / 'solis')


def escrever(codigo=SOMA, nome='soma', **ficha):
    p = of._bancada(nome)
    p.mkdir(parents=True, exist_ok=True)
    (p / 'peca.py').write_text(codigo, encoding='utf-8')
    (p / 'peca.json').write_text(json.dumps({**FICHA, **ficha}), encoding='utf-8')


def cartao(ferramenta, entrada, sim=True):
    vistos = []

    def por(_, e):
        if e[0] == 'aprovacao':
            vistos.append(e[1])
            aprovacoes.responder(e[1]['id'], sim)
    return asyncio.run(aprovacoes.decidir(ferramenta, entrada, por, conversa=banco.nova_conversa())), vistos


def test_do_codigo_ao_uso():
    escrever()
    d, [c] = cartao(of.INSTALAR, {'nome': 'soma'})
    assert d.ok and 'Só calcula' in c['entrada'] and 'd["a"] + d["b"]' in c['entrada'] and 'Total: 3' in c['entrada']
    assert 'Passou em 1 teste' in asyncio.run(of.instalar_peca({'nome': 'soma'}))
    d, vistos = cartao(of.USAR, {'nome': 'soma', 'dados': {'a': 2, 'b': 2}})
    assert d.ok and vistos == []                               # só calcula: sem cartão
    assert asyncio.run(of.usar_peca({'nome': 'soma', 'dados': '{"a": 2, "b": 5}'})) == 'Total: 7'
    assert 'KeyError' in asyncio.run(of.usar_peca({'nome': 'soma', 'dados': {}}))
    assert 'Soma dois números' in of.quais()
    assert of.tirar('soma') and not of._instalada('soma').exists() and not of.tirar('soma')


def test_o_pedido_de_uma_peca_que_ja_existe_vai_com_as_ferramentas():
    banco.guardar_ajuste('pecas', {'sobra-da-taxa': {'descricao': 'Calcula quanto sobra de um valor depois de descontar uma taxa.', 'dados': {}, 'mexe': [], 'digital': ''}})
    assert of.pede('quanto sobra de 200 com 10% de taxa?') and not of.pede('sobra comida de ontem?') and not of.pede('oi, tudo bem?')


def test_so_instala_o_que_ele_viu_e_so_roda_o_que_ele_aprovou():
    escrever()
    assert 'mudou depois do cartão' in asyncio.run(of.instalar_peca({'nome': 'soma'}))  # nunca viu
    cartao(of.INSTALAR, {'nome': 'soma'})
    escrever(SOMA + '# outra coisa')
    assert 'mudou depois do cartão' in asyncio.run(of.instalar_peca({'nome': 'soma'}))
    cartao(of.INSTALAR, {'nome': 'soma'})
    asyncio.run(of.instalar_peca({'nome': 'soma'}))
    (of._instalada('soma') / 'peca.py').write_text('print("troquei")')
    assert 'alterada depois de aprovada' in asyncio.run(of.usar_peca({'nome': 'soma', 'dados': {}}))


def test_a_que_nao_passa_no_teste_nao_entra_e_nao_derruba_a_de_antes():
    escrever()
    cartao(of.INSTALAR, {'nome': 'soma'})
    of.instalar('soma')
    escrever(SOMA.replace('+', '-'))
    cartao(of.INSTALAR, {'nome': 'soma'})
    assert 'Não passou no teste' in asyncio.run(of.instalar_peca({'nome': 'soma'}))
    assert of.usar('soma', {'a': 1, 'b': 1}) == 'Total: 2'


@pytest.mark.parametrize('codigo, mexe', [
    ('import math, re\nprint(math.pi)', []), ('import httpx', ['a internet']), ('open("x")', ['arquivos']), ('from pathlib import Path', ['arquivos']),
    ('import subprocess', ['outros programas']), ('import numpy', ['a biblioteca numpy']), ('import random\nrandom._os.system("x")', ['código montado na hora']),
    ('from json import codecs', ['código montado na hora']), ('import sys\nsys.modules["os"]', ['código montado na hora']), ('().__class__', ['código montado na hora']),
    ('eval("1")', ['código montado na hora']), ('import os.path', ['arquivos']), ('from . import x', ['a biblioteca .']),
])
def test_com_o_que_mexe_sai_do_codigo(codigo, mexe):
    assert of.mexe_com(codigo) == mexe


def test_a_que_mexe_pede_cartao_a_cada_uso_e_nao_ve_as_chaves(monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY', 'segredo')
    escrever('import os\nprint("chave:", os.environ.get("GROQ_API_KEY"))', exemplos=[{'dados': {}, 'contem': 'chave: None'}])
    _, [c] = cartao(of.INSTALAR, {'nome': 'soma'})
    assert 'Mexe com: arquivos' in c['entrada']
    of.instalar('soma')
    d, vistos = cartao(of.USAR, {'nome': 'soma', 'dados': {'x': 1}}, sim=False)
    assert not d.ok and vistos[0]['alvo'] == 'soma' and '"x": 1' in vistos[0]['entrada']


def test_o_que_nem_chega_ao_cartao():
    for codigo, extra, motivo in ((SOMA + '#' * 13000, {}, 'pra caber'), ('isto não é python', {}, 'não abre'), (SOMA, {'exemplos': []}, 'pelo menos um exemplo')):
        escrever(codigo, **extra)
        d, vistos = cartao(of.INSTALAR, {'nome': 'soma'})
        assert not d.ok and vistos == [] and motivo in d.mensagem
    assert not cartao(of.INSTALAR, {'nome': '../../fora'})[0].ok


def test_o_nexus_escreve_na_pasta_dele(monkeypatch):
    onde = {}

    async def enviar(conversa, pedido, a, privada):
        onde.update(banco.projeto_da_conversa(conversa), quem=a['nome'], pedido=pedido)
        escrever()
        banco.adicionar(conversa, 'pessoa', pedido)

        async def eventos():
            banco.adicionar(conversa, 'solis', 'Soma dois números.')
            yield {'etapa': 'fim'}
        return eventos()
    monkeypatch.setattr(agentes, 'enviar', enviar)
    r = asyncio.run(of.criar_peca({'nome': 'Soma', 'o_que_faz': 'somar'}, olhos.Contexto(conversa=banco.nova_conversa())))
    assert 'instalar_peca' in r and onde['quem'] == 'Nexus' and onde['modo'] == 'aceitar' and onde['pasta'].endswith('soma') and 'somar' in onde['pedido']


def test_exemplo_com_a_conta_errada_quem_decide_e_ele():
    """O código certo e o exemplo não: 123,45 mais 12,5% "devia" dar 139,03 (31/12/2026)."""
    escrever(exemplos=[{'dados': {'a': 1, 'b': 2}, 'contem': 'Total: 3'}, {'dados': {'a': 5, 'b': 5}, 'contem': 'Total: 11'}])
    _, [c] = cartao(of.INSTALAR, {'nome': 'soma'})
    r = asyncio.run(of.instalar_peca({'nome': 'soma'}))
    assert 'ATENÇÃO' not in c['entrada'] and r.startswith('Não instalei') and '"Total: 11"' in r and '"Total: 10"' in r and not of.instaladas()
    _, [c] = cartao(of.INSTALAR, {'nome': 'soma'})
    assert c['entrada'].startswith('ATENÇÃO, um teste não bateu') and 'Total: 10' in c['entrada']
    assert 'Passou em 1 teste ' in asyncio.run(of.instalar_peca({'nome': 'soma'})) and list(of.instaladas()) == ['soma']
    # O código mudou: a discordância de antes não vale mais.
    escrever(SOMA.replace('+', '-'), exemplos=[{'dados': {'a': 1, 'b': 2}, 'contem': 'Total: 3'}, {'dados': {'a': 5, 'b': 5}, 'contem': 'Total: 11'}])
    _, [c] = cartao(of.INSTALAR, {'nome': 'soma'})
    assert 'ATENÇÃO' not in c['entrada'] and 'em nenhum teste' in asyncio.run(of.instalar_peca({'nome': 'soma'}))


def test_os_blocos_da_resposta_viram_a_peca(monkeypatch):
    """Um pedido só, sem ferramenta: gravando pelas ferramentas, a Groq grátis levava minutos (31/12/2026)."""
    levou = []

    async def enviar(conversa, pedido, a, privada):
        levou.append(agentes.assuntos_de(a, pedido, conversa))
        banco.adicionar(conversa, 'pessoa', pedido)

        async def eventos():
            banco.adicionar(conversa, 'solis', f'Aqui está:\n```python\n{SOMA}```\n```json\n{json.dumps(FICHA)}\n```\nSoma dois números.')
            yield {'etapa': 'fim'}
        return eventos()
    monkeypatch.setattr(agentes, 'enviar', enviar)
    r = asyncio.run(of.criar_peca({'nome': 'soma', 'o_que_faz': 'somar'}, olhos.Contexto(conversa=banco.nova_conversa())))
    from solis import corpo
    k = corpo.Corpo(banco.nova_conversa(), cerebro='groq')
    k.grupos = {'nenhum'}
    assert asyncio.run(k.especificacoes()) == [] and k.lista_skills() == []
    assert 'instalar_peca' in r and r.endswith('Soma dois números.') and '```' not in r and levou == [{'nenhum'}]
    d, [c] = cartao(of.INSTALAR, {'nome': 'soma'})
    assert d.ok and 'Passou em 1 teste' in asyncio.run(of.instalar_peca({'nome': 'soma'}))


def test_codigo_quebrado_volta_pro_nexus_antes_do_cartao(monkeypatch):
    """31/12/2026: uma aspa aberta no código. O Nexus vê o erro e o que escreveu, e conserta; e o motivo do teste reprovado também vai."""
    pedidos, codigos = [], ['print(f"Conta de {1\n', SOMA.replace('+', '-'), SOMA]

    async def enviar(conversa, pedido, a, privada):
        pedidos.append(pedido)
        banco.adicionar(conversa, 'pessoa', pedido)

        async def eventos():
            banco.adicionar(conversa, 'solis', f'```python\n{codigos[len(pedidos) - 1]}\n```\n```json\n{json.dumps(FICHA)}\n```\nSoma.')
            yield {'etapa': 'fim'}
        return eventos()
    monkeypatch.setattr(agentes, 'enviar', enviar)
    pede = lambda: asyncio.run(of.criar_peca({'nome': 'soma', 'o_que_faz': 'somar'}, olhos.Contexto(conversa=banco.nova_conversa())))  # noqa: E731
    assert 'instalar_peca' in pede() and len(pedidos) == 2
    assert 'não passou' not in pedidos[0] and 'O código não abre' in pedidos[1] and 'Conta de {1' in pedidos[1]
    cartao(of.INSTALAR, {'nome': 'soma'})
    assert 'Não instalei' in asyncio.run(of.instalar_peca({'nome': 'soma'}))
    assert 'instalar_peca' in pede() and len(pedidos) == 3 and 'Não passou no teste' in pedidos[2]
    cartao(of.INSTALAR, {'nome': 'soma'})
    assert 'está instalada' in asyncio.run(of.instalar_peca({'nome': 'soma'})) and not of._reprovou


def test_o_prototipo_usa_o_endereco_do_atlas():
    banco.guardar_ajuste('pesquisador_ultima', {'quando': '2026-12-28T09:00:00', 'lista': [{'titulo': 'dono/voz', 'url': 'https://github.com/dono/voz', 'por_que': 'Fala rápido.', 'o_que_fazer': ''}]})
    nome, pedido = of.pedido_do_prototipo({'novidade': '1'})
    assert nome == 'voz' and 'https://github.com/dono/voz' in pedido and 'LEIA.md' in pedido and len(pedido) < agentes.PEDIDO_MAX
    with pytest.raises(of.NaoDeu):
        of.pedido_do_prototipo({'novidade': '2'})
    d, [c] = cartao(of.PROTOTIPO, {'novidade': '1'})
    assert d.ok and c['entrada'] == pedido
    assert pesquisador.ultima()['lista']


def test_o_resultado_do_fundo_volta_pra_conversa(monkeypatch):
    conversa = banco.nova_conversa()
    vendo = []

    async def enviar(c, pedido, a, privada):
        banco.adicionar(c, 'pessoa', pedido)

        async def eventos():
            vendo.append(agentes.no_fundo_de(conversa))
            banco.adicionar(c, 'solis', 'Achei três fontes.', cerebro='gemini')
            yield {'etapa': 'fim'}
        return eventos()

    async def nada(*a):
        return True
    monkeypatch.setattr(agentes, 'enviar', enviar)
    monkeypatch.setattr(agentes.avisos, 'mostrar', nada)
    ocupada = iter([True, False])
    monkeypatch.setattr(agentes, 'respondendo', lambda c: next(ocupada, False))

    async def tudo():
        r = await agentes.chamar({'agente': 'Atlas', 'pedido': 'pesquise X', 'ao_fundo': True}, olhos.Contexto(conversa=conversa))
        assert 'começou' in r and banco.mensagens(conversa) == []
        while agentes._tarefas:
            await asyncio.sleep(.02)
    asyncio.run(tudo())
    [m] = banco.mensagens(conversa)
    assert 'Achei três fontes.' in m['texto'] and 'Atlas' in m['texto'] and m['cerebro'] == 'gemini'
    assert vendo[0][0]['descricao'].startswith('Atlas') and agentes.no_fundo_de(conversa) == []


@pytest.mark.parametrize('frase, sim', [('pesquisa preço de placa enquanto eu termino isto', True), ('enquanto isso, pesquisa sobre RAG', True), ('pesquisa sobre RAG', False)])
def test_pesquisar_ao_fundo_vai_com_as_ferramentas(frase, sim):
    assert bool(agentes.AO_FUNDO.search(frase)) is sim


@pytest.mark.parametrize('frase, sim', [('cria uma peça que calcula imposto', True), ('faz um protótipo do 2', True), ('quero que você ganhe uma função nova', True),
                                        ('qual peça de roupa combina?', False), ('peça pro Atlas pesquisar', False)])
def test_quando_a_oficina_aparece(frase, sim):
    assert bool(of.QUANDO.search(frase)) is sim
