"""O que já foi tentado num projeto entra no pedido da próxima, e uma entrega antiga responde pelo registro dela (historico.py)."""
import asyncio

import pytest
from fastapi.testclient import TestClient

from solis import banco, cerebros, entregas, historico, main, mesa
from test_entregas import _diga, conserta, mundo, projeto, uma, voltas  # noqa: F401 — os preparos são os mesmos


def nova(p, texto, estado='fila', motivo='', depois=(), **k):
    e = banco.criar_entrega(p, entregas._titulo_de(texto), texto + ''.join(entregas._DEPOIS + x for x in depois))
    return banco.mudar_entrega(e['id'], estado=estado, motivo=motivo, **k)


def test_a_parecida_recusada_entra_no_pedido_com_o_motivo(projeto, mundo):
    mundo.faz = [conserta, conserta]
    velha = uma(projeto, 'Calcular o frete pelo CEP no carrinho')
    voltas()
    with TestClient(main.app) as c:
        assert c.post(f'/entregas/{velha["id"]}/descartar', json={'motivo': 'não quero depender  dos Correios'}).json()['motivo'] == 'não quero depender dos Correios'
    e = uma(projeto, 'O frete devia aparecer antes de ele pagar')
    voltas()
    pedido = mundo.pedidos[-1]
    assert f'Entrega {velha["id"]}, "Calcular o frete pelo CEP no carrinho": o usuário não quis: não quero depender dos Correios.' in pedido
    assert 'já houve trabalho parecido' not in mundo.pedidos[0]
    with TestClient(main.app) as c:
        assert [x['id'] for x in c.get(f'/entregas/{e["id"]}').json()['parecidas']] == [velha['id']]


def test_so_lembra_do_que_trata_do_mesmo_assunto_no_mesmo_projeto(projeto, tmp_path):
    p, outro = projeto['id'], banco.criar_projeto('Outro', '', str(tmp_path / 'o'))['id']
    cupom = nova(p, 'Cupom de desconto no carrinho', 'pronta', conferida={'resumo': 'O total muda com o cupom.'}, depois=['o desconto não pode passar de 50%'])
    for outra in ('Tema escuro com um botão no topo', 'Gráfico de vendas por semana', 'Login com a conta do Google'):
        nova(p, outra, 'pronta')
    nova(outro, 'Cupom de desconto', 'pronta')
    e = nova(p, 'O cupom tem que aceitar letra minúscula')
    assert [x['id'] for x in historico.parecidas(e)] == [cupom['id']]
    assert historico.o_que_houve(cupom) == 'já está no projeto. O total muda com o cupom. Ele corrigiu: o desconto não pode passar de 50%'
    assert historico.pro_pedido(nova(p, 'Página de trocas e devoluções')) == ''


def test_o_que_nao_ensina_nada_fica_de_fora(projeto):
    p = projeto['id']
    nova(p, 'Busca de produtos pelo nome', 'descartada')  # a proposta que ele só tirou da lista
    nova(p, 'Busca de produtos pelo nome', 'descartada', 'você ficou com a Groq')  # perdeu a corrida
    nova(p, 'Busca de produtos pelo nome', 'revisao')  # ainda está andando
    e = nova(p, 'A busca de produtos não acha acento')
    assert historico.parecidas(e) == []
    tirada = nova(p, 'Busca de produtos pelo nome', 'descartada', 'entrou no projeto e você desfez')
    parou = nova(p, 'Busca de produtos pela marca', 'parada', 'caiu várias vezes seguidas')
    assert [historico.o_que_houve(x) for x in (tirada, parou)] == ['entrou no projeto, e o usuário tirou.', 'parou: caiu várias vezes seguidas.']
    assert {x['id'] for x in historico.parecidas(e)} == {tirada['id'], parou['id']}
    assert historico.pra_tela(tirada) == []  # a fechada não precisa do aviso


def test_a_entrega_antiga_responde_pelo_registro(projeto, mundo, monkeypatch):
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    asyncio.run(entregas.aceitar(e['id']))
    visto = {}

    async def perguntar(nome, sistema, prompt, modelo=None):
        visto[nome] = prompt
        if nome == 'claude':
            raise cerebros.CerebroFalhou('fora')
        return 'O registro não diz por quê.'
    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    with TestClient(main.app) as c:
        r = c.post(f'/entregas/{e["id"]}/pergunta', json={'pergunta': 'por que você usou o mais?'}).json()
        assert r == {'resposta': 'O registro não diz por quê.', 'por': 'Groq'}
        assert c.post(f'/entregas/{e["id"]}/pergunta', json={'pergunta': ' '}).status_code == 409
        assert c.post('/entregas/999/pergunta', json={'pergunta': 'x'}).status_code == 404
    # A cópia já saiu: o que mudou vem do commit dela.
    for trecho in ('A soma está subtraindo', 'Consertei a soma.', '+    return a + b', 'já está no projeto', 'por que você usou o mais?'):
        assert trecho in visto['groq']
    assert banco.entrega(e['id'])['estado'] == 'pronta'


def test_cada_ia_recebe_o_que_cabe_nela_e_a_chave_nao_sai(projeto, mundo, monkeypatch):
    chave = 'gsk_' + ''.join(chr(65 + i * 7 % 26) + chr(97 + i * 11 % 26) + str(i % 10) for i in range(17))

    def grande(pasta):
        (pasta / 'soma.py').write_text(f'CHAVE = "{chave}"\n' + ''.join(f'x{i} = {i}\n' for i in range(9000)))
        return 'Fiz.'
    mundo.faz = [grande]
    e = uma(projeto)
    voltas()
    visto = {}

    async def perguntar(nome, sistema, prompt, modelo=None):
        visto[nome] = prompt
        raise cerebros.CerebroFalhou('fora')
    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    monkeypatch.setattr(mesa, 'ESPERAS', 0)
    with pytest.raises(entregas.NaoDeu):
        asyncio.run(historico.perguntar(e['id'], 'o que é x1?'))
    assert len(visto['groq']) < 16_000 < 40_000 < len(visto['claude']) < 54_000
    assert chave not in visto['groq'] + visto['claude']


def test_a_conversa_com_algo_privado_nao_vai_no_registro(projeto, mundo, monkeypatch):
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    monkeypatch.setattr(banco, 'tem_privada', lambda c: True)
    assert 'Consertei a soma.' not in asyncio.run(historico.registro(banco.entrega(e['id']), 9000))


@pytest.mark.parametrize('frase, e_disso', [
    ('Por que a entrega dos nomes mudou o pão de queijo?', True), ('o que a entrega 13 mudou?', True), ('por que você fez assim na entrega da página inicial?', True),
    ('que horas a entrega do mercado livre chega?', False), ('por que a entrega do sofá atrasou?', False), ('o que você fez hoje?', False)])
def test_a_pergunta_leva_a_ferramenta(frase, e_disso):
    from solis import construir
    assert construir.pede(frase) is e_disso


def test_perguntar_pela_conversa(projeto, mundo):
    assert _diga('por_que_da_entrega', entrega='frete') == 'Não há nenhuma entrega.'
    mundo.faz = [conserta]
    e = uma(projeto)
    voltas()
    nova(projeto['id'], 'Frete pelo CEP', 'pronta')
    for qual in ('a da soma', f'a {e["id"]}'):
        r = _diga('por_que_da_entrega', entrega=qual, projeto='loja')
        assert 'Consertei a soma.' in r and '+    return a + b' in r
    assert _diga('por_que_da_entrega', entrega='foguete').startswith('Não sei qual.')
    assert 'Não sei qual projeto' in _diga('por_que_da_entrega', entrega='soma', projeto='foguete')
