"""Ligar o PC pela rede (acordar.py, despertador.py, 03/12/2026): o PC diz a
placa que acorda, o servidor guarda, o despertador da rede de casa recebe o
pedido e manda o pacote mágico, e o servidor espera o PC voltar e segue."""
import asyncio
import socket
import time
import types

import pytest
from fastapi.testclient import TestClient

from solis import acordar, aprovacoes, banco, corpo, corpo_remoto, main, nuvem, roteador

TOKEN = 'um-token-de-teste-bem-comprido-123'
MAC = 'AA:BB:CC:DD:EE:01'
PLACA = {'mac': 'aa-bb-cc-dd-ee-01', 'placa': 'Realtek PCIe GbE', 'cabo': True, 'magico': True,
         'broadcast': '192.168.0.255', 'rede': '0123456789abcdef'}


@pytest.fixture(autouse=True)
def do_zero(monkeypatch):
    """Cada teste sem despertador, sem pedido e sem o PC ligado; e a rede daqui
    nunca é a de casa (o teste não manda pacote de verdade sem querer)."""
    monkeypatch.setattr(acordar, '_vistos', {})
    monkeypatch.setattr(acordar, '_pedido', None)
    monkeypatch.setattr(acordar, '_feitos', {})
    monkeypatch.setattr(acordar, '_tentou', {})
    monkeypatch.setattr(acordar, '_esperando', set())
    monkeypatch.setattr(acordar, '_rede_daqui', lambda: None)
    monkeypatch.setattr(corpo_remoto, '_pc', None)


class _Ligacao:
    capacidades = {'pc': 'PC-DO-MATHEUS', 'terminal': True, 'tela': False, 'arquivos': True}


def _pc_dormindo(**placa):
    acordar.guardar_pc('PC-DO-MATHEUS', {**PLACA, **placa}, {'terminal': True, 'tela': False, 'arquivos': True})


def _despertador_de_pe(nome='celular-velho'):
    acordar._vistos[nome] = time.monotonic()


# — O pacote ———————————————————————————————————————————————————————————————————————

def test_o_pacote_magico_tem_o_mac_16_vezes():
    assert acordar.mac('aa-bb-cc-dd-ee-01') == acordar.mac('AABBCCDDEE01') == MAC
    for ruim in ('', 'aa:bb', '00:00:00:00:00:00', 'ff-ff-ff-ff-ff-ff', 'zz:bb:cc:dd:ee:01'):
        with pytest.raises(ValueError):
            acordar.mac(ruim)
    p = acordar.pacote(MAC)
    assert len(p) == 102 and p[:6] == b'\xff' * 6 and p[6:] == bytes.fromhex('aabbccddee01') * 16


def test_o_pacote_sai_pela_rede():
    """Mandado pro endereço da rede (aqui, o da própria máquina), chega inteiro;
    um alvo que falha não tira os outros."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as escuta:
        escuta.bind(('127.0.0.1', 0))
        escuta.settimeout(3)
        porta = escuta.getsockname()[1]
        enviados = acordar.enviar(MAC, '127.0.0.1', portas=(porta,), vezes=2)
        recebidos = [escuta.recvfrom(200)[0] for _ in range(2)]
    assert enviados >= 2 and recebidos == [acordar.pacote(MAC)] * 2


def test_o_despertador_monta_o_mesmo_pacote():
    import despertador
    assert despertador.pacote('aa-bb-cc-dd-ee-01') == acordar.pacote(MAC)


# — O PC se apresenta ———————————————————————————————————————————————————————————————

class _WsFalso:
    def __init__(self):
        self.do_pc, self.pro_pc = asyncio.Queue(), asyncio.Queue()

    async def accept(self):
        pass

    async def receive_json(self):
        m = await self.do_pc.get()
        if m is None:
            from starlette.websockets import WebSocketDisconnect
            raise WebSocketDisconnect()
        return m

    async def send_json(self, m):
        await self.pro_pc.put(m)

    async def close(self, code=1000):
        pass


def test_o_pc_diz_a_placa_e_o_servidor_guarda_pra_quando_ele_dormir():
    async def cenario():
        ws = _WsFalso()
        await ws.do_pc.put({'tipo': 'ola', 'pc': 'PC-DO-MATHEUS', 'terminal': True, 'tela': False, 'arquivos': True,
                            'acordar': PLACA})
        atendendo = asyncio.create_task(corpo_remoto.atender(ws))
        while corpo_remoto.conectado() is None:
            await asyncio.sleep(0)
        await ws.do_pc.put(None)  # dormiu
        await atendendo
    asyncio.run(cenario())
    assert corpo_remoto.conectado() is None
    guardado = acordar.do_pc()
    assert guardado['mac'] == MAC and guardado['pc'] == 'PC-DO-MATHEUS' and guardado['cabo'] is True
    assert guardado['broadcast'] == '192.168.0.255' and guardado['rede'] == '0123456789abcdef'
    assert guardado['capacidades'] == {'terminal': True, 'tela': False, 'arquivos': True}


def test_o_pc_calado_sai_da_lista(monkeypatch):
    """Dormiu sem fechar a ligação: sem pulso, o servidor desiste dele (antes,
    achava o PC dormindo ligado até a rede desistir)."""
    monkeypatch.setattr(corpo_remoto, 'SILENCIO_MAX', 0.05)

    async def cenario():
        ws = _WsFalso()
        await ws.do_pc.put({'tipo': 'ola', 'pc': 'PC-DO-MATHEUS', 'terminal': True})
        await asyncio.wait_for(corpo_remoto.atender(ws), 2)
    asyncio.run(cenario())
    assert corpo_remoto.conectado() is None


def test_o_pc_que_acordou_religa_na_hora(monkeypatch):
    """No PC: o relógio pulou (dormiu e acordou), a ligação velha fecha já."""
    relogio = iter([1000.0, 1002.0, 1040.0])
    monkeypatch.setattr(corpo_remoto, 'time', types.SimpleNamespace(time=lambda: next(relogio, 1040.0)))
    monkeypatch.setattr(corpo_remoto, 'OLHADA', 0.01)

    class Ws:
        def __init__(self):
            self.fechou = asyncio.Event()

        def __aiter__(self):
            return self

        async def __anext__(self):
            await self.fechou.wait()
            raise StopAsyncIteration

        async def close(self):
            self.fechou.set()

        async def send(self, _):
            pass

    async def cenario():
        ws = Ws()
        await asyncio.wait_for(corpo_remoto._servir(ws), 2)
        return ws.fechou.is_set()
    assert asyncio.run(cenario())


# — Ligar ——————————————————————————————————————————————————————————————————————————

def test_o_despertador_recebe_o_pedido_e_o_servidor_espera_o_pc_voltar():
    _pc_dormindo()

    async def cenario():
        despertador = asyncio.create_task(acordar.esperar_pedido('celular-velho', ate=5))
        while 'celular-velho' not in acordar.despertadores():
            await asyncio.sleep(0)
        ligando = asyncio.create_task(acordar.ligar(espera_s=5))
        pedido = await despertador
        assert pedido['mac'] == MAC and pedido['broadcast'] == '192.168.0.255' and 'quando' not in pedido
        # O despertador conta que mandou; o PC acorda e liga no servidor.
        await asyncio.wait_for(acordar.esperar_pedido('celular-velho', feito=pedido['id'], ate=0.01), 1)
        assert acordar._feitos[pedido['id']] == 'celular-velho'
        corpo_remoto._pc = _Ligacao()
        return await ligando
    texto = asyncio.run(cenario())
    assert texto.startswith('Liguei o PC-DO-MATHEUS: voltou em')
    acao = banco.acoes(1)[0]
    assert (acao['ferramenta'], bool(acao['ok'])) == ('ligar_pc', True)


def test_o_despertador_que_pergunta_logo_depois_ainda_pega_o_pedido():
    """Ele estava religando quando o pedido saiu: o pedido fica valendo uns segundos."""
    _pc_dormindo()
    _despertador_de_pe()

    async def cenario():
        assert (await acordar.ligar(esperar=False)).startswith('Mandei o sinal de ligar o PC-DO-MATHEUS')
        return await asyncio.wait_for(acordar.esperar_pedido('celular-velho', ate=5), 1)
    assert asyncio.run(cenario())['mac'] == MAC


def test_na_mesma_rede_o_proprio_servidor_manda(monkeypatch):
    _pc_dormindo()
    mandados = []
    monkeypatch.setattr(acordar, '_rede_daqui', lambda: PLACA['rede'])
    monkeypatch.setattr(acordar, 'enviar', lambda m, b=None: mandados.append((m, b)) or 6)
    texto = asyncio.run(acordar.ligar(esperar=False))
    assert mandados == [(MAC, '192.168.0.255')] and acordar.DAQUI in texto
    assert acordar._pedido is None  # sem despertador, ninguém pra pedir


def test_sem_o_pc_ou_sem_caminho_diz_por_que():
    with pytest.raises(acordar.NaoAcorda, match='ainda não se apresentou'):
        asyncio.run(acordar.ligar())
    _pc_dormindo()
    with pytest.raises(acordar.NaoAcorda, match='despertador'):
        asyncio.run(acordar.ligar())
    assert acordar.capacidades_dormindo() is None  # sem caminho, as ferramentas do PC não ficam


def test_despertador_que_caiu_nao_segura_o_matheus_90_s(monkeypatch):
    """Contado de pé, mas ninguém pegou o pedido: em ~10 s diz que o despertador
    não respondeu (antes esperava os 90 s e culpava o PC)."""
    monkeypatch.setattr(acordar, 'CONFIRMA_S', 0.2)
    _pc_dormindo()
    _despertador_de_pe()
    t0 = time.monotonic()
    with pytest.raises(acordar.NaoAcorda, match='celular-velho.*não pegou o pedido'):
        asyncio.run(acordar.ligar(espera_s=30))
    assert time.monotonic() - t0 < 3


def test_o_despertador_que_morreu_esperando_sai_da_lista(monkeypatch):
    """A espera dele termina depois que ele morreu: isso não o conta de pé de novo."""
    monkeypatch.setattr(acordar, 'VISTO_S', 0.3)

    async def cenario():
        await acordar.esperar_pedido('celular-velho', ate=0.5)
    asyncio.run(cenario())
    assert acordar.despertadores() == []


def test_ja_ligado_nao_manda_nada():
    corpo_remoto._pc = _Ligacao()
    assert asyncio.run(acordar.ligar()) == 'O PC-DO-MATHEUS já está ligado.'


def test_nao_voltou_diz_a_dica_e_nao_tenta_de_novo_logo():
    _pc_dormindo(cabo=False, magico=False)
    _despertador_de_pe()
    with pytest.raises(acordar.NaoAcorda) as e:
        asyncio.run(acordar.ligar(espera_s=0.1))
    assert 'não voltou' in str(e.value) and 'Wi-Fi' in str(e.value) and 'pacote mágico' in str(e.value)
    # Logo depois: nem espera tudo de novo, e as ferramentas do PC saem da lista.
    t0 = time.monotonic()
    with pytest.raises(acordar.NaoAcorda, match='não voltou'):
        asyncio.run(acordar.ligar(espera_s=5))
    assert time.monotonic() - t0 < 1 and acordar.capacidades_dormindo() is None


def test_a_ferramenta_marca_ligando_e_devolve_o_motivo_em_texto():
    _pc_dormindo()
    marcas = []

    class Ctx:
        conversa = None

        def marcar(self, etapa, **dados):
            marcas.append((etapa, dados))
    saida = asyncio.run(acordar.ferramenta({}, Ctx()))
    assert 'despertador' in saida
    assert marcas == [('buscando', {'ferramenta': 'mcp__solis__ligar_pc', 'alvo': 'PC-DO-MATHEUS'})]


# — O corpo do servidor com o PC dormindo ————————————————————————————————————————

def test_o_pc_dormindo_continua_no_corpo_e_acorda_antes_do_terminal(monkeypatch):
    monkeypatch.setenv('SOLIS_SERVIDOR', '1')
    monkeypatch.setattr(corpo.os, 'name', 'posix')
    _pc_dormindo()
    _despertador_de_pe()
    ordem = []

    async def ligar(conversa=None, **kw):
        ordem.append('ligar')
        corpo_remoto._pc = _Ligacao()
        return 'Liguei o PC-DO-MATHEUS: voltou em 12 s.'

    async def decidir(nome, entrada, por, **kw):
        ordem.append('cartao')
        return aprovacoes.Decisao(True)

    async def chamar(nome, entrada, prazo=60):
        ordem.append('pc')
        return 'Volume in drive C', True
    monkeypatch.setattr(acordar, 'ligar', ligar)
    monkeypatch.setattr(aprovacoes, 'decidir', decidir)
    monkeypatch.setattr(corpo_remoto, 'chamar', chamar)

    class Gravador:
        lista = []

        def marcar(self, etapa, **dados):
            self.lista.append((etapa, dados))
    g = Gravador()
    c = corpo.Corpo(1, g, navegar=False)
    nomes = {s['function']['name'] for s in asyncio.run(c.especificacoes())}
    assert {'PowerShell', 'mcp__solis__listar_pasta', 'mcp__solis__ligar_pc'} <= nomes
    assert asyncio.run(c.rodar('PowerShell', {'command': 'dir'})) == 'Volume in drive C'
    assert ordem == ['cartao', 'ligar', 'pc']  # o sim antes; o PC acorda só pra fazer
    ligando = [(e, d.get('ok')) for e, d in g.lista if d.get('ferramenta') == 'mcp__solis__ligar_pc']
    assert ligando == [('buscando', None), ('ferramenta', True)]


def test_o_pc_que_nao_acorda_vira_resposta_pro_cerebro(monkeypatch):
    monkeypatch.setenv('SOLIS_SERVIDOR', '1')
    monkeypatch.setattr(corpo.os, 'name', 'posix')
    _pc_dormindo()
    _despertador_de_pe()

    async def nao(conversa=None, **kw):
        raise acordar.NaoAcorda('Mandei o sinal de ligar o PC-DO-MATHEUS, mas ele não voltou em 90 s.')

    async def decidir(nome, entrada, por, **kw):
        return aprovacoes.Decisao(True)
    monkeypatch.setattr(acordar, 'ligar', nao)
    monkeypatch.setattr(aprovacoes, 'decidir', decidir)
    saida = asyncio.run(corpo.Corpo(1, navegar=False).rodar('mcp__solis__listar_pasta', {'caminho': 'Documentos'}))
    assert saida.startswith('Não deu: Mandei o sinal') and 'não voltou' in saida


def test_pedir_ao_pc_dormindo_acorda_antes(monkeypatch):
    """O corpo_remoto.chamar direto (a rota /corpo/ler, os ajudantes): acorda antes."""
    with pytest.raises(corpo_remoto.PcFora, match='não está ligado'):
        asyncio.run(corpo_remoto.chamar('mcp__solis__tela_ler', {}))
    _pc_dormindo()
    with pytest.raises(corpo_remoto.PcFora, match='despertador'):
        asyncio.run(corpo_remoto.chamar('mcp__solis__tela_ler', {}))


def test_liga_o_pc_vai_com_o_corpo():
    for sim in ('Solis, liga o PC', 'acorda o notebook pra mim', 'liga o computador lá de casa', 'ligue a máquina'):
        assert roteador.quer_ligar_pc(sim), sim
    for nao in ('o PC está ligado?', 'desliga o PC', 'liga pra minha mãe', 'a luz liga sozinha'):
        assert not roteador.quer_ligar_pc(nao), nao


# — As rotas ———————————————————————————————————————————————————————————————————————

@pytest.fixture
def servidor(monkeypatch):
    monkeypatch.setenv('SOLIS_SERVIDOR', '1')
    monkeypatch.setenv('SOLIS_TOKEN', TOKEN)
    return TestClient(main.app)


def test_a_senha_do_despertador_so_abre_a_rota_dele(servidor, monkeypatch):
    async def nada(nome, feito=None):
        return None
    monkeypatch.setattr(acordar, 'esperar_pedido', nada)
    dele = {'Authorization': f'Bearer {nuvem.token_do_despertador()}'}
    assert nuvem.token_do_despertador() != TOKEN
    r = servidor.get('/despertador/espera?nome=celular-velho', headers=dele)
    assert r.status_code == 200 and r.json() == {'acordar': None}
    assert servidor.get('/despertador/espera').status_code == 401
    for rota in ('/corpo/pc', '/conversas', '/servidor'):
        assert servidor.get(rota, headers=dele).status_code == 401, rota
    assert servidor.post('/corpo/ligar', headers=dele).status_code == 401
    # A do servidor abre tudo, a rota do despertador também.
    assert servidor.get('/despertador/espera', headers={'Authorization': f'Bearer {TOKEN}'}).status_code == 200


def test_ligar_pela_rota_diz_o_motivo(servidor):
    r = servidor.post('/corpo/ligar', headers={'Authorization': f'Bearer {TOKEN}'})
    assert r.status_code == 503 and r.json()['erro'] == 'nao_acordou' and 'apresentou' in r.json()['motivo']


def test_no_pc_as_rotas_do_servidor_nao_existem(monkeypatch):
    monkeypatch.delenv('SOLIS_SERVIDOR', raising=False)
    cliente = TestClient(main.app)
    assert cliente.get('/despertador/espera').status_code == 404
    assert cliente.post('/corpo/ligar').status_code == 404
