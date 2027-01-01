"""O aviso de fora quando a nuvem cai (batimento.py), e os servidores MCP que vão na mudança."""
import asyncio
import datetime as dt
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import avisos, banco, batimento, casa, main, servidores_mcp


@pytest.fixture
def rede(monkeypatch):
    r = {'vistos': [], 'nuvem': 200, 'internet': True, 'batida': 200}

    def responde(p: httpx.Request):
        r['vistos'].append(p)
        if p.url.host == 'bate.exemplo.com':
            return httpx.Response(r['batida'])
        if p.url.host == 'nuvem.exemplo.com':
            if r['nuvem'] is None:
                raise httpx.ConnectError('caiu')
            return httpx.Response(r['nuvem'])
        if not r['internet']:
            raise httpx.ConnectError('sem internet')
        return httpx.Response(204)
    monkeypatch.setattr(batimento, '_transporte', httpx.MockTransport(responde))
    return r


def test_a_batida_liga_so_se_chega_e_nao_diz_de_quem_e(rede, monkeypatch):
    c = TestClient(main.app)
    assert c.get('/batimento').json() == {'vale': False, 'ligado': False, 'bateu': None, 'erro': None}
    rede['batida'] = 404
    r = c.put('/batimento', json={'endereco': 'https://bate.exemplo.com/abc'})
    assert r.status_code == 400 and '404' in r.json()['motivo'] and not batimento.pra_tela()['ligado']
    assert c.put('/batimento', json={'endereco': 'http://bate.exemplo.com/abc'}).status_code == 400
    rede['batida'] = 200
    assert c.put('/batimento', json={'endereco': ' https://bate.exemplo.com/abc '}).json()['bateu']
    p = rede['vistos'][-1]
    assert p.method == 'GET' and not p.content and 'solis' not in str(dict(p.headers)).lower()
    assert 'bate.exemplo' not in str(banco.ajuste('batimento'))  # o endereço é uma senha: quem o tem bate por ele
    rede['batida'] = 500
    assert asyncio.run(batimento.bater()) is False and batimento.pra_tela()['erro'] and batimento.pra_tela()['bateu']
    assert c.delete('/batimento').json()['ligado'] is False and asyncio.run(batimento.bater()) is False


def test_o_pc_avisa_que_a_nuvem_sumiu_uma_vez_e_que_voltou(rede, monkeypatch):
    monkeypatch.setattr(casa, 'alvo', lambda: ('https://nuvem.exemplo.com', 't'))
    mostrados = []

    async def windows(titulo, texto, tag):
        mostrados.append(texto)
        return True
    monkeypatch.setattr(avisos, 'NO_WINDOWS', True)
    monkeypatch.setattr(avisos, 'ligados', lambda: True)
    monkeypatch.setattr(avisos, '_windows', windows)
    batimento._la.update(faltas=0, desde=None, avisou=False)
    t = dt.datetime(2027, 1, 1, 10, 0)

    def passa(n):
        nonlocal t
        for _ in range(n):
            asyncio.run(batimento.olhar(t))
            t += dt.timedelta(minutes=1)
    passa(3)
    rede['nuvem'] = None
    passa(3)
    assert mostrados == []  # uma atualização reinicia em menos que isto
    rede['internet'] = False
    passa(5)
    assert mostrados == []  # é a internet daqui
    rede['internet'] = True
    passa(5)
    assert mostrados == ['A nuvem não responde desde as 10:03. O que você pedir agora não chega nela.']
    rede['nuvem'] = 200
    passa(3)
    assert mostrados[1:] == ['A nuvem voltou. Ficou sem responder desde as 10:03.']


def _seus(*lista):
    return json.dumps(list(lista), ensure_ascii=False)


def test_os_servidores_mcp_chegam_e_o_que_nao_serve_fica_dito(monkeypatch):
    from solis import cofre
    salvos = []
    monkeypatch.setattr(servidores_mcp, 'listar', lambda: [{'nome': 'ja-ha'}])
    monkeypatch.setattr(servidores_mcp, 'salvar', lambda *a: salvos.append(a))
    monkeypatch.setattr(servidores_mcp.os, 'name', 'posix')
    monkeypatch.setattr(servidores_mcp.shutil, 'which', lambda p: f'/usr/bin/{p}' if p in ('npx', 'claude') else None)
    um = lambda nome, comando='', url='', para=('claude', 'codex'), variaveis='': {  # noqa: E731
        'nome': nome, 'tipo': 'endereco' if url else 'comando', 'comando': comando, 'url': url, 'variaveis': variaveis, 'para': list(para)}
    banco.guardar_ajuste(servidores_mcp.NA_MALA, cofre.selar(_seus(
        um('ja-ha', url='https://a.com'), um('notion', url='https://mcp.exemplo.com/mcp', variaveis='Authorization=Bearer x'),
        um('planilha', 'cmd /c "C:\\Program Files\\nodejs\\npx.cmd" -y pacote-mcp', variaveis='CHAVE=1'), um('do-disco', 'npx -y x "C:\\Users\\ele\\notas"'),
        um('proprio', 'python C:\\meu\\servidor.py'), um('so-codex', url='https://b.com', para=('codex',)))))
    servidores_mcp.chegar()
    assert [(s[0], s[2], s[5]) for s in salvos] == [('notion', '', ['claude']), ('planilha', 'npx -y pacote-mcp', ['claude'])]
    assert {f['nome'] for f in banco.ajuste(servidores_mcp.FICARAM)} == {'do-disco', 'proprio'}
    # O Codex ainda não está instalado: ele espera a próxima subida, e as chaves continuam seladas.
    assert [s['nome'] for s in json.loads(cofre.abrir(banco.ajuste(servidores_mcp.NA_MALA)))] == ['so-codex']
    monkeypatch.setattr(servidores_mcp.shutil, 'which', lambda p: f'/usr/bin/{p}')
    servidores_mcp.chegar()
    assert salvos[-1][0] == 'so-codex' and banco.ajuste(servidores_mcp.NA_MALA) is None
    servidores_mcp.chegar()
    assert len(salvos) == 3


def test_a_mala_leva_os_servidores_mcp_selados(monkeypatch, tmp_path):
    from solis import cofre, mala
    monkeypatch.setattr(servidores_mcp, 'pra_mala', lambda: _seus({'nome': 'notion', 'variaveis': 'CHAVE=muito-secreta'}))
    mala.fazer(tmp_path / 'x.mala', 's' * 24, 'pc')
    assert banco.ajuste(servidores_mcp.NA_MALA) is None  # o banco vivo não muda
    mala.instalar(tmp_path / 'x.mala', 's' * 24)
    cru = banco._con().execute("SELECT valor FROM ajustes WHERE chave = 'mcp_na_mala'").fetchone()[0]
    assert 'muito-secreta' not in cru and json.loads(cofre.abrir(banco.ajuste(servidores_mcp.NA_MALA)))[0]['variaveis'] == 'CHAVE=muito-secreta'
