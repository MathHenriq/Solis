"""O trabalho de um agente no fundo que para no meio volta sozinho (solis/missoes.py)."""
import asyncio
import json
import time

import pytest
from fastapi.testclient import TestClient

from solis import agentes, avisos, banco, cerebros, diario, entregas, main, missoes, quedas, roteador


class Caiu(Exception):
    pass


@pytest.fixture
def mundo(monkeypatch):
    """Cada vez que um agente é chamado, a próxima função de `faz[nome]`: devolve o texto, ou marca etapas e cai."""
    faz, pedidos, avisados = {}, [], []
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda nome: True)
    monkeypatch.setattr(entregas, '_espera', lambda e: (time.time() + 3600, 'Groq: limite do dia'))

    async def responder(ordem, modelo, conversa, historico, memorias, trechos, resumo, mensagem, etapas, voz=False, notas='', agente=False):
        nome = banco.agente(banco.vez_da_conversa(conversa)['agente'])['nome']
        pedidos.append((nome, mensagem))
        vez = faz.get(nome) or []
        r = vez.pop(0) if vez else f'Pronto, de {nome}.'

        async def fluxo():
            yield (await r(conversa, etapas)) if callable(r) else r
        return fluxo(), 'groq'

    async def mostrar(titulo, texto, *a, **k):
        avisados.append((titulo, k.get('inteiro') or texto))

    async def nada(*a, **k):
        pass
    monkeypatch.setattr(roteador, 'responder', responder)
    monkeypatch.setattr(main, '_depois', nada)
    monkeypatch.setattr(avisos, 'mostrar', mostrar)
    return type('M', (), {'faz': faz, 'pedidos': pedidos, 'avisados': avisados})


async def _ate_o_fim():
    for _ in range(400):
        if not agentes._tarefas:
            return
        await asyncio.sleep(0.01)
    raise AssertionError('não acabou')


def _mandar(nome: str, pedido: str, **extra) -> int:
    async def vai():
        c = await agentes.mandar(agentes.achar(nome), pedido, **extra)
        await _ate_o_fim()
        return c
    return asyncio.run(vai())


def _voltar(quando: float | None = None) -> None:
    async def vai():
        await missoes.andar(quando)
        await _ate_o_fim()
    asyncio.run(vai())


def test_a_missao_volta_com_o_que_a_equipe_ja_entregou(mundo):
    """O Gerente passou a parte do Atlas, a cota acabou, e na volta ele não pede de novo."""
    async def no_meio(conversa, etapas):
        from solis import olhos
        await agentes.chamar({'agente': 'Atlas', 'pedido': 'Compare X e Y'}, olhos.Contexto(conversa=conversa))
        etapas.marcar('ferramenta', ferramenta='mcp__solis__criar_lembrete', alvo='comprar X', ok=True, id='1')
        etapas.marcar('ferramenta', ferramenta='mcp__solis__marcar_compromisso', alvo='não deu', ok=False, id='2')
        etapas.marcar('interrompida', cerebro='groq', motivo='limite do dia')
        return 'Comecei.'
    mundo.faz['Manager'] = [no_meio, 'X é melhor.']
    mundo.faz['Atlas'] = ['X custa menos.']
    c = _mandar('Manager', 'Decida entre X e Y')
    assert agentes.estado(banco.vezes(agentes.achar('Manager')['id'])[0]) == 'volta'
    m = banco.missao(c)
    assert m['voltas'] == 1 and m['motivo'] == 'Groq: limite do dia'
    assert mundo.avisados == [('Manager · Gerente', f'Parei no meio de "Decida entre X e Y": Groq: limite do dia. Volto sozinho: {entregas._hora(m["volta"])}.')]
    _voltar()                       # ainda não é a hora
    assert len(mundo.pedidos) == 2
    _voltar(m['volta'] + 1)
    nome, recado = mundo.pedidos[-1]
    assert nome == 'Manager' and 'Decida entre X e Y' in recado and 'X custa menos.' in recado and 'Atlas · Pesquisador, pra "Compare X e Y"' in recado
    assert '- criar_lembrete: comprar X' in recado and 'não deu' not in recado and 'chamar_agente' not in recado
    assert [n for n, _ in mundo.pedidos] == ['Manager', 'Atlas', 'Manager']
    assert banco.missoes() == [] and banco.vezes(agentes.achar('Manager')['id'])[0]['estado'] == 'feito'
    assert mundo.avisados[-1] == ('Manager · Gerente', 'Terminei "Decida entre X e Y". X é melhor.')


def test_o_solis_desligou_no_meio(mundo):
    """Na subida: o que estava rodando volta, e não entra na conta do que se perdeu."""
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'Pesquise X')
    banco.abrir_vez(agentes.achar('Atlas')['id'], c, None)
    missoes.comecou(c, 'Pesquise X', {})
    perdida = banco.nova_conversa()
    banco.abrir_vez(agentes.achar('Athena')['id'], perdida, None)
    assert banco.fechar_vezes_abertas() == ['Athena']
    assert missoes.ao_subir() == 1 and missoes.ao_subir() == 0
    _voltar(time.time() + 60)
    assert 'o Solis desligou no meio' in mundo.pedidos[0][1] and banco.missoes() == []
    assert mundo.avisados[-1][1].startswith('Terminei "Pesquise X"')


def test_desiste_depois_de_muitas_voltas_e_conta(mundo):
    async def cai(conversa, etapas):
        etapas.marcar('interrompida', cerebro='groq', motivo='limite do dia')
        return 'Só uma parte.'
    mundo.faz['Atlas'] = [cai] * 20
    c = _mandar('Atlas', 'Pesquise X')
    for _ in range(missoes.VOLTAS_MAX):
        assert banco.missao(c)
        _voltar(time.time() + 9999)
    assert banco.missoes() == [] and len(mundo.pedidos) == missoes.VOLTAS_MAX + 1
    assert mundo.avisados[-1][1].startswith('Não consegui terminar "Pesquise X"') and sum('Parei no meio' in t for _, t in mundo.avisados) == 1


def test_ele_desiste_do_que_ia_voltar(mundo):
    async def cai(conversa, etapas):
        etapas.marcar('interrompida', cerebro='groq', motivo='limite do dia')
        return 'Uma parte.'
    mundo.faz['Atlas'] = [cai]
    c = _mandar('Atlas', 'Pesquise X')
    a = agentes.achar('Atlas')['id']
    with TestClient(main.app) as cliente:
        v = cliente.get(f'/agentes/{a}/vezes').json()['vezes'][0]
        assert v['estado'] == 'volta' and v['volta'] > time.time() and v['motivo'] == 'Groq: limite do dia'
        assert cliente.delete(f'/agentes/vezes/{c}/volta').json() == {'ok': True}
        assert cliente.delete(f'/agentes/vezes/{c}/volta').status_code == 404
        v = cliente.get(f'/agentes/{a}/vezes').json()['vezes'][0]
        assert v['estado'] == 'parou' and v['volta'] is None


def test_o_privado_nao_fica_as_claras(mundo):
    async def cai(conversa, etapas):
        etapas.marcar('interrompida', cerebro='groq', motivo='limite do dia')
        return 'Uma parte.'
    mundo.faz['Atlas'] = [cai]
    c = _mandar('Atlas', 'segredo do bairro', privada=True)
    guardado = json.dumps([dict(l) for l in banco._con().execute('SELECT * FROM missoes')], ensure_ascii=False)
    assert banco.missao(c) and 'segredo' not in guardado and not any('segredo' in t for _, t in mundo.avisados)
    _voltar(time.time() + 9999)
    assert banco.mensagens(c)[-2]['privada'] and 'segredo' not in str(banco._con().execute('SELECT texto FROM mensagens WHERE conversa = ?', (c,)).fetchall()[-2][0])
