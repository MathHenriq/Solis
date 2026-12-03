"""A lista "proibido" (solis/proibido.py): o que nenhum cérebro faz, nem com o ok
do Matheus — sites e janelas de banco, senhas, cartão e CPF, os itens dele — e
que vale no portão de todos (aprovacoes.decidir, o hook do Claude, a memória da
tela, a busca de arquivos)."""
import asyncio
import os
import sys

import pytest
from fastapi.testclient import TestClient

from solis import agente, aprovacoes, banco, main, memoria_tela, pc, proibido


# O banco de cada teste e a tela de verdade fora (a janela da frente, o campo com
# o foco): tests/conftest.py.

def registro() -> str:
    return str([tuple(l) for l in banco._con().execute('SELECT * FROM acoes').fetchall()])


def motivo(nome, entrada, **k):
    r = proibido.conferir(nome, entrada, **k)
    return (r.categoria, r.o_que) if r else None


NAV = 'mcp__navegador__'


def test_os_grupos_vem_ligados_com_o_padrao():
    g = {x['id']: x for x in proibido.grupos()}
    assert list(g) == ['senhas', 'banco', 'documentos', 'seus']
    assert all(x['ligado'] and x['padrao'] for x in g.values())
    assert {'tipo': 'site', 'valor': 'itau.com.br'} in g['banco']['itens']
    assert {'tipo': 'arquivo', 'valor': '*.kdbx'} in g['senhas']['itens']


def test_site_de_banco_no_navegador_no_webfetch_e_no_terminal():
    assert motivo(NAV + 'browser_navigate', {'url': 'https://www.itau.com.br/conta'}) == ('banco', 'o site itau.com.br')
    # A página aberta é de banco: nem ler (o saldo iria pro cérebro).
    assert motivo(NAV + 'browser_snapshot', {}, pagina='https://internetbanking.bb.com.br/x') == ('banco', 'o site bb.com.br')
    assert motivo('WebFetch', {'url': 'https://nubank.com.br/taxas'}) == ('banco', 'o site nubank.com.br')
    assert motivo('Bash', {'command': 'curl -s https://www.bradesco.com.br/api'}) == ('banco', 'o site bradesco.com.br')
    # Parecido não é igual: bbc.com não é bb.com.br, e o Google não é banco.
    assert motivo(NAV + 'browser_navigate', {'url': 'https://www.bbc.com/news'}) is None
    assert motivo(NAV + 'browser_navigate', {'url': 'https://www.google.com/search?q=itau'}) is None


def test_arquivos_de_senha_e_chave():
    assert motivo('Read', {'file_path': r'C:\Users\M\Documents\cofre.kdbx'}) == ('senhas', 'o arquivo *.kdbx')
    assert motivo('Read', {'file_path': r'C:\Users\M\.ssh\id_rsa'}) == ('senhas', 'o arquivo id_rsa')
    assert motivo('Read', {'file_path': r'C:\Users\M\.ssh\id_rsa.pub'}) is None  # a chave pública pode
    cred = os.path.expandvars(r'%APPDATA%\Microsoft\Credentials\ABC123')
    assert motivo('mcp__solis__ler_arquivo', {'caminho': cred})[0] == 'senhas'
    assert motivo('Bash', {'command': r'type "C:\cofre\senhas.kdbx"'}) == ('senhas', 'o arquivo *.kdbx')
    assert motivo('Bash', {'command': 'cat ~/.ssh/id_rsa.pub'}) is None
    assert motivo('mcp__solis__mover_arquivos', {'itens': [{'de': r'C:\x\a.kdbx', 'para': r'C:\y'}]})[0] == 'senhas'
    assert motivo(NAV + 'browser_file_upload', {'paths': [r'C:\x\Login Data']})[0] == 'senhas'
    assert motivo('Read', {'file_path': r'C:\x\notas.txt'}) is None


def test_cartao_e_cpf_digitados_nunca_o_numero_no_motivo():
    assert motivo('mcp__solis__tela_digitar', {'texto': 'cartão 4111 1111 1111 1111'}) == (
        'documentos', 'digitar um número de cartão')
    assert motivo(NAV + 'browser_fill_form', {'fields': [{'name': 'CPF', 'type': 'textbox', 'value': '529.982.247-25'}]}) == (
        'documentos', 'digitar um CPF')
    assert motivo('Bash', {'command': 'echo 52998224725'}) == ('documentos', 'digitar um CPF')
    # Um carimbo de tempo em ms passa no Luhn às vezes, mas não começa como cartão.
    assert motivo('Bash', {'command': 'echo 1700000000000'}) is None
    assert motivo('mcp__solis__tela_digitar', {'texto': 'CPF 111.111.111-11'}) is None  # todos iguais: não é
    assert motivo('mcp__solis__tela_digitar', {'texto': 'reunião às 14h, sala 4111'}) is None


def test_campo_de_senha():
    assert motivo(NAV + 'browser_type', {'element': 'campo Senha', 'ref': 'e3', 'text': 'x'}) == (
        'senhas', 'digitar num campo de senha')
    assert motivo(NAV + 'browser_fill_form', {'fields': [{'name': 'Password', 'type': 'textbox', 'value': 'x'}]})[0] == 'senhas'
    assert motivo(NAV + 'browser_type', {'element': 'campo E-mail', 'ref': 'e2', 'text': 'a@b.c'}) is None


def test_campo_de_senha_pela_tela(monkeypatch):
    monkeypatch.setattr(proibido, 'campo_de_senha', lambda: True)
    assert motivo('mcp__solis__tela_digitar', {'texto': 'qualquer'}) == ('senhas', 'digitar num campo de senha')
    # No servidor, a tela é a do PC lá longe: a daqui não conta.
    assert motivo('mcp__solis__tela_digitar', {'texto': 'qualquer'}, local=False) is None


def test_janelas_de_banco_e_de_senha_na_tela():
    itau = ('chrome.exe', 'Itaú | Internet Banking - Google Chrome')
    assert motivo('mcp__solis__tela_clicar', {'x': 1, 'y': 1}, janela=itau) == ('banco', 'a janela Itaú')
    assert motivo('mcp__solis__tela_ver', {}, janela=('keepassxc.exe', 'Cofre')) == ('senhas', 'o programa keepassxc.exe')
    # "Caixa de entrada" não é a Caixa Econômica; o Itaú sem acento também bate.
    assert motivo('mcp__solis__tela_ver', {}, janela=('outlook.exe', 'Caixa de entrada - Outlook')) is None
    assert motivo('mcp__solis__tela_ver', {}, janela=('chrome.exe', 'ITAU personnalité')) == ('banco', 'a janela Itaú')


def test_a_propria_lista_nenhum_cerebro_muda():
    assert motivo('PowerShell', {'command': 'Invoke-RestMethod -Method Put http://127.0.0.1:8765/proibido'})[1].startswith(
        'mudar a própria lista')


def test_mudar_desligar_os_seus_e_voltar_ao_padrao():
    proibido.mudar('banco', ligado=False)
    assert motivo('WebFetch', {'url': 'https://itau.com.br'}) is None
    proibido.mudar('banco', ligado=True)
    g = proibido.mudar('seus', itens=[{'tipo': 'site', 'valor': 'https://www.Facebook.com/feed'},
                                      {'tipo': 'programa', 'valor': 'Steam'},
                                      {'tipo': 'arquivo', 'valor': 'diario.txt'}])
    seus = next(x for x in g if x['id'] == 'seus')['itens']
    assert seus == [{'tipo': 'site', 'valor': 'facebook.com'}, {'tipo': 'programa', 'valor': 'Steam.exe'},
                    {'tipo': 'arquivo', 'valor': 'diario.txt'}]
    assert motivo('WebFetch', {'url': 'https://m.facebook.com/x'}) == ('seus', 'o site facebook.com')
    assert motivo('mcp__solis__tela_ver', {}, janela=('steam.exe', 'Steam')) == ('seus', 'o programa Steam.exe')
    proibido.mudar('banco', itens=[{'tipo': 'site', 'valor': 'meubanco.com.br'}])
    assert motivo('WebFetch', {'url': 'https://itau.com.br'}) is None
    proibido.mudar('banco', restaurar=True)
    assert motivo('WebFetch', {'url': 'https://itau.com.br'})[0] == 'banco'
    with pytest.raises(ValueError):
        proibido.mudar('seus', itens=[{'tipo': 'pasta', 'valor': 'x'}])
    with pytest.raises(ValueError):
        proibido.mudar('seus', itens=[{'tipo': 'site', 'valor': 'não é site'}])
    with pytest.raises(ValueError):
        proibido.mudar('outro')


# — No portão de todos os cérebros ——————————————————————————————————————————————

def test_no_portao_ate_o_que_e_livre_sem_cartao():
    etapas = []
    c = banco.nova_conversa()
    d = asyncio.run(aprovacoes.decidir('WebFetch', {'url': 'https://www.itau.com.br'}, lambda t, v=None: etapas.append(v),
                                       conversa=c))
    assert not d.ok and 'Proibido pela lista do Matheus (Banco e pagamentos: o site itau.com.br)' in d.mensagem
    assert 'não há outro caminho' in d.mensagem
    assert etapas == [('proibido', {'ferramenta': 'WebFetch', 'categoria': 'banco', 'grupo': 'Banco e pagamentos',
                                    'o_que': 'o site itau.com.br'})]
    # O registro diz o quê, sem o número do cartão.
    asyncio.run(aprovacoes.decidir('mcp__solis__tela_digitar', {'texto': '4111111111111111'}, lambda *a: None,
                                   conversa=c))
    assert 'proibido: Cartão e CPF (digitar um número de cartão)' in registro() and '4111' not in registro()


def test_no_hook_do_claude_ate_nas_livres():
    """As livres do Claude (allowed_tools) não passam pelo can_use_tool: o hook pega."""
    class Resp:
        def __init__(self):
            self.etapas = []

        def por(self, t, v=None):
            self.etapas.append(v)

    viva = agente._Viva(7, None, None, 'pedir')
    viva.resposta = Resp()
    antes = agente._proibido_antes(viva)
    r = asyncio.run(antes({'tool_name': 'WebFetch', 'tool_input': {'url': 'https://picpay.com/x'}}, 'id', None))
    assert r['hookSpecificOutput']['permissionDecision'] == 'deny'
    assert 'picpay.com' in r['hookSpecificOutput']['permissionDecisionReason']
    assert viva.resposta.etapas[0][0] == 'proibido'
    assert asyncio.run(antes({'tool_name': 'WebFetch', 'tool_input': {'url': 'https://g1.globo.com'}}, 'id', None)) == {}


def test_pela_groq_a_recusa_volta_pro_modelo():
    from tests.test_corpo_editar import rodar
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'abre o itaú')
    saida, g, devolvido, _ = rodar(c, [('WebFetch', {'url': 'https://www.itau.com.br'})])
    assert saida == 'Pronto.' and devolvido[0].startswith('Proibido pela lista do Matheus')
    assert [d for e, d in g.lista if e == 'proibido'][0]['o_que'] == 'o site itau.com.br'
    assert not [d for e, d in g.lista if e == 'aprovacao']  # sem cartão


def test_a_memoria_da_tela_nem_tira_o_print():
    assert memoria_tela._privado('chrome.exe', 'Nubank - Google Chrome')
    assert not memoria_tela._privado('chrome.exe', 'YouTube - Google Chrome')


def test_a_busca_de_arquivos_pula_o_proibido(tmp_path, monkeypatch):
    (tmp_path / 'cofre.kdbx').write_text('senhas do banco', encoding='utf-8')
    (tmp_path / 'diario.txt').write_text('o banco me ligou', encoding='utf-8')
    (tmp_path / 'notas.txt').write_text('ligar pro banco amanhã', encoding='utf-8')
    monkeypatch.setattr(pc, '_raizes', lambda: [tmp_path])
    proibido.mudar('seus', itens=[{'tipo': 'arquivo', 'valor': 'diario.txt'}])
    saida = pc.buscar_arquivos('banco')
    assert 'notas.txt' in saida and 'diario' not in saida and 'kdbx' not in saida


def test_as_rotas_da_tela():
    cliente = TestClient(main.app)
    g = cliente.get('/proibido').json()['grupos']
    assert [x['id'] for x in g] == ['senhas', 'banco', 'documentos', 'seus']
    r = cliente.put('/proibido', json={'categoria': 'documentos', 'ligado': False})
    assert not next(x for x in r.json()['grupos'] if x['id'] == 'documentos')['ligado']
    r = cliente.put('/proibido', json={'categoria': 'seus', 'itens': [{'tipo': 'site', 'valor': 'x'}]})
    assert r.status_code == 400 and 'não parece um endereço' in r.json()['motivo']
    assert 'Cartão e CPF: desligado' in registro()


@pytest.mark.skipif(sys.platform != 'win32', reason='a acessibilidade é do Windows')
def test_reconhece_o_campo_de_senha_do_windows():
    """Dois campos escondidos (nunca aparecem): o de senha (ES_PASSWORD) e um comum."""
    import ctypes
    from ctypes import wintypes
    u = ctypes.windll.user32
    u.CreateWindowExW.restype = wintypes.HWND
    u.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.HWND, wintypes.HMENU,
                                  wintypes.HINSTANCE, wintypes.LPVOID]
    ctypes.windll.ole32.CoInitializeEx(None, 2)
    pai = u.CreateWindowExW(0, 'STATIC', 'teste', 0, 0, 0, 10, 10, None, None, None, None)
    try:
        senha = u.CreateWindowExW(0, 'EDIT', '', 0x40000000 | 0x20, 0, 0, 100, 20, pai, None, None, None)
        comum = u.CreateWindowExW(0, 'EDIT', '', 0x40000000, 0, 30, 100, 20, pai, None, None, None)
        assert not u.IsWindowVisible(pai)
        assert proibido.protegido_na_janela(senha) is True
        assert proibido.protegido_na_janela(comum) is False
    finally:
        u.DestroyWindow(pai)
