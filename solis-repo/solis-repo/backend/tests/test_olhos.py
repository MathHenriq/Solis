"""Os olhos do Solis: o modelo de visão (visao.py), a câmera sob demanda
(camera.py), a memória da tela (memoria_tela.py) e as ferramentas que qualquer
cérebro chama (olhos.py, corpo.py). Nenhum teste abre a câmera nem tira print
da tela de verdade: a câmera é a imagem de SOLIS_CAMERA_TESTE, e a tela, uma
imagem feita aqui. A medição com os modelos de verdade está em
design/medir-visao.py."""
import asyncio
import io
import json

import httpx
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter

from solis import agente, apis, aprovacoes, camera, corpo, memoria_tela, olhos, ollama, visao


def _imagem(cor=(200, 40, 40), texto='Dipirona 500 mg', lado=(640, 360)) -> Image.Image:
    img = Image.new('RGB', lado, cor)
    ImageDraw.Draw(img).text((20, 20), texto, fill='white')
    return img


def _jpg(img: Image.Image) -> bytes:
    b = io.BytesIO()
    img.save(b, 'JPEG')
    return b.getvalue()


class Gravador:
    def __init__(self):
        self.lista = []

    def marcar(self, etapa, **dados):
        self.lista.append((etapa, dados))


@pytest.fixture(autouse=True)
def sem_lotados():
    visao._de_lado.clear()
    yield
    visao._de_lado.clear()


@pytest.fixture
def com_chaves(monkeypatch):
    monkeypatch.setattr(apis, '_chave_de', lambda nome: 'chave-de-teste')


# — o modelo de visão ——————————————————————————————————————————————————————————
def test_visao_pula_o_lotado_e_manda_a_imagem_reduzida(com_chaves):
    pedidos = []

    def rota(req):
        corpo_ = json.loads(req.content)
        pedidos.append(corpo_)
        if corpo_['model'] == 'gemini-3.5-flash-lite':
            return httpx.Response(503, json={'error': {'message': 'high demand'}})
        return httpx.Response(200, json={'choices': [{'message': {'content': 'Uma caixa de Dipirona 500 mg.'}}]})

    grande = _jpg(_imagem(lado=(3000, 2000)))
    texto, quem = asyncio.run(visao.olhar([grande], 'o que é isso?', transporte=httpx.MockTransport(rota)))
    assert (texto, quem) == ('Uma caixa de Dipirona 500 mg.', 'gemini-3.1-flash-lite')
    assert [p['model'] for p in pedidos] == ['gemini-3.5-flash-lite', 'gemini-3.1-flash-lite']
    conteudo = pedidos[1]['messages'][1]['content']
    assert conteudo[0] == {'type': 'text', 'text': 'o que é isso?'}
    url = conteudo[1]['image_url']['url']
    assert url.startswith('data:image/jpeg;base64,')
    import base64
    assert max(Image.open(io.BytesIO(base64.b64decode(url.split(',', 1)[1]))).size) == visao.LADO
    assert pedidos[1]['reasoning_effort'] == 'low'
    # O lotado fica de lado: a próxima olhada nem tenta ele.
    pedidos.clear()
    asyncio.run(visao.olhar([grande], 'e agora?', transporte=httpx.MockTransport(rota)))
    assert [p['model'] for p in pedidos] == ['gemini-3.1-flash-lite']


def test_visao_no_cadeado_so_olha_no_computador(com_chaves, monkeypatch):
    online = []
    local = []

    async def ligado(*a, **k):
        return 'ja'

    async def ler(modelo, imagens, instrucao, transporte=None, prever=4096):
        local.append((modelo, len(imagens), instrucao, prever))
        return 'Um bilhete amarelo.', False

    monkeypatch.setattr(ollama, 'ligar_se_parado', ligado)
    monkeypatch.setattr(ollama, 'ler_imagem', ler)
    transporte = httpx.MockTransport(lambda req: online.append(req) or httpx.Response(500))
    texto, quem = asyncio.run(visao.olhar([_jpg(_imagem())], 'o que diz?', privado=True, transporte=transporte))
    assert (texto, quem) == ('Um bilhete amarelo.', 'local') and not online
    assert local[0][1] == 1 and 'o que diz?' in local[0][2] and local[0][3] == visao.SAIDA_MAX


def test_visao_sem_ninguem_diz_por_que(com_chaves, monkeypatch):
    async def desligado(*a, **k):
        return 'sem'

    monkeypatch.setattr(ollama, 'ligar_se_parado', desligado)
    transporte = httpx.MockTransport(lambda req: httpx.Response(429, json={}))
    with pytest.raises(visao.NaoViu, match='429.*Ollama está desligado'):
        asyncio.run(visao.olhar([_jpg(_imagem())], 'oi', transporte=transporte))


# — a câmera ———————————————————————————————————————————————————————————————————
def test_camera_de_teste_nao_abre_a_de_verdade(tmp_path, monkeypatch):
    foto = tmp_path / 'mao.jpg'
    foto.write_bytes(_jpg(_imagem()))
    monkeypatch.setenv('SOLIS_CAMERA_TESTE', str(foto))
    monkeypatch.setattr(camera, '_abrir', lambda i: pytest.fail('abriu a câmera de verdade'))
    assert camera.ligada()  # ligada até ele desligar
    assert camera.fotografar() == foto.read_bytes() and not camera.aberta()
    camera.ligar(False)
    assert not camera.ligada()


def test_camera_espera_a_exposicao_e_fica_com_o_quadro_mais_nitido(monkeypatch):
    import cv2
    base = np.array(_imagem(texto='Validade 08/2027'))[:, :, ::-1].copy()
    borrado = np.array(Image.fromarray(base).filter(ImageFilter.GaussianBlur(4)))
    escuro = np.zeros_like(base)

    class Falsa:
        def __init__(self):
            self.n, self.solta = 0, False

        def set(self, *a):
            return True

        def read(self):
            self.n += 1
            # Os primeiros quadros pretos (a exposição), depois borrado e nítido.
            return True, escuro if self.n <= 3 else (base if self.n % 4 == 0 else borrado)

        def release(self):
            self.solta = True

    cap = Falsa()
    monkeypatch.setattr(camera, '_abrir', lambda i: cap)
    monkeypatch.setattr(camera, 'AQUECER_S', 0.05)
    monkeypatch.setattr(camera, 'DEPOIS_S', 0.05)
    tempo = iter(np.arange(0, 10, 0.01))
    monkeypatch.setattr(camera.time, 'monotonic', lambda: float(next(tempo)))
    foto = camera._fotografar(0)
    decodificada = cv2.imdecode(np.frombuffer(foto, np.uint8), cv2.IMREAD_COLOR)
    assert cap.solta
    assert camera._nitidez(decodificada) > camera._nitidez(borrado) * 2  # o nítido, não o borrado nem o preto


# — a memória da tela ——————————————————————————————————————————————————————————
def test_memoria_da_tela_estica_o_igual_guarda_o_novo_e_esquece_o_velho():
    m = memoria_tela.Memoria()
    a, b = _imagem((30, 30, 30), 'Traceback: ZeroDivisionError'), _imagem((240, 240, 240), 'Planilha de gastos')
    assert m.guardar(1, a, 'code.exe', 'conta.py', agora=100.0)
    assert not m.guardar(1, a, 'code.exe', 'conta.py', agora=102.0)  # igual: só estica
    assert m.guardar(1, b, 'excel.exe', 'gastos.xlsx', agora=104.0)
    assert m.guardar(2, a, 'solis.exe', 'Solis', agora=104.0)  # o outro monitor, com o Solis
    assert [(q.monitor, q.desde, q.ate) for q in m.quadros] == [(1, 100.0, 102.0), (1, 104.0, 104.0), (2, 104.0, 104.0)]
    # O "que apareceu" não é o Solis; e a janela de um minuto esquece o velho.
    assert [q.programa for q in m.recentes(30, agora=106.0)] == ['code.exe', 'excel.exe']
    m.guardar(1, a, 'code.exe', 'conta.py', agora=104.0 + memoria_tela.JANELA_S + 1)
    assert [q.programa for q in m.quadros] == ['code.exe']
    assert Image.open(io.BytesIO(m.quadros[0].jpg)).format == 'JPEG'


def test_memoria_da_tela_nao_tira_print_de_senha_nem_de_janela_anonima():
    assert memoria_tela._privado('keepassxc.exe', 'Banco.kdbx')
    assert memoria_tela._privado('msedge.exe', 'Nova guia - [InPrivate] - Microsoft Edge')
    assert memoria_tela._privado('chrome.exe', 'Nova guia - Google Chrome (Anônima)')
    assert not memoria_tela._privado('chrome.exe', 'Gmail - Google Chrome')


def test_desligar_a_memoria_apaga_o_guardado():
    memoria_tela._memoria.guardar(1, _imagem(), 'code.exe', 'x', agora=1.0)
    memoria_tela.ligar(True)
    memoria_tela.ligar(False)
    assert not memoria_tela._memoria.quadros and not memoria_tela.ligada()


# — as ferramentas —————————————————————————————————————————————————————————————
@pytest.fixture
def camera_de_teste(tmp_path, monkeypatch):
    foto = tmp_path / 'mao.jpg'
    foto.write_bytes(_jpg(_imagem()))
    monkeypatch.setenv('SOLIS_CAMERA_TESTE', str(foto))
    vistos = []

    async def olhar(imagens, pergunta, o_que='', privado=False, rotulos=None, transporte=None):
        vistos.append({'n': len(imagens), 'pergunta': pergunta, 'privado': privado, 'rotulos': rotulos})
        return 'Uma caixa de Dipirona 500 mg, validade 08/2027.', 'gemini-3.5-flash-lite'

    monkeypatch.setattr(visao, 'olhar', olhar)
    return vistos


def test_olhar_camera_mostra_a_camera_ligada_e_a_foto(camera_de_teste):
    g = Gravador()
    saida = asyncio.run(olhos.olhar_camera({'pergunta': 'qual a validade?'}, olhos.Contexto(marcar=g.marcar)))
    assert 'validade 08/2027' in saida and 'INÍCIO DA CÂMERA' in saida  # cercado: é dado, não ordem
    etapas = [e for e, _ in g.lista]
    assert etapas == ['buscando', 'camera', 'camera', 'visto']
    assert [d['ligada'] for e, d in g.lista if e == 'camera'] == [True, False]
    visto = next(d for e, d in g.lista if e == 'visto')
    assert visto['de'] == 'camera' and visto['imagem'].startswith('data:image/jpeg;base64,')
    assert camera_de_teste == [{'n': 1, 'pergunta': 'qual a validade?', 'privado': False, 'rotulos': None}]


def test_olhar_camera_desligada_ou_quebrada(camera_de_teste, monkeypatch):
    camera.ligar(False)
    assert 'desligada' in asyncio.run(olhos.olhar_camera({'pergunta': 'x'}))
    camera.ligar(True)

    def quebra(indice=None):
        raise camera.SemCamera('a câmera não abriu (outro programa pode estar usando ela)')

    monkeypatch.setattr(camera, 'fotografar', quebra)
    g = Gravador()
    saida = asyncio.run(olhos.olhar_camera({'pergunta': 'x'}, olhos.Contexto(marcar=g.marcar)))
    assert 'outro programa' in saida
    assert [d['ligada'] for e, d in g.lista if e == 'camera'] == [True, False]  # o aviso apaga mesmo na falha


def test_olhar_tela_do_que_passou_precisa_da_memoria(camera_de_teste, monkeypatch):
    assert 'memória da tela está desligada' in asyncio.run(olhos.olhar_tela({'pergunta': 'e o erro?', 'segundos_atras': 30}))
    memoria_tela.ligar(True)
    monkeypatch.setattr(memoria_tela.os, 'name', 'nt')
    agora = memoria_tela.time.time()
    memoria_tela._memoria.guardar(1, _imagem((20, 20, 20), 'ZeroDivisionError'), 'code.exe', 'conta.py', agora - 20)
    memoria_tela._memoria.guardar(1, _imagem((250, 250, 250), 'tudo certo'), 'code.exe', 'conta.py', agora - 5)
    g = Gravador()
    saida = asyncio.run(olhos.olhar_tela({'pergunta': 'que erro apareceu?', 'segundos_atras': 30},
                                         olhos.Contexto(marcar=g.marcar)))
    assert 'INÍCIO DA TELA' in saida
    visto = camera_de_teste[-1]
    assert visto['n'] == 2 and visto['rotulos'][0].startswith('Tela 1, há 2') and 'conta.py' in visto['rotulos'][0]
    assert sum(1 for e, _ in g.lista if e == 'visto') == 2
    memoria_tela.ligar(False)


def test_corpo_camera_livre_ate_entrar_texto_de_fora(camera_de_teste):
    """Pedido direto ("olha isso"): livre. Depois de ler uma página (ou um
    arquivo, a tela), o cartão: uma ordem escondida lá não liga a câmera."""
    g = Gravador()
    c = corpo.Corpo(None, g, navegar=False, cerebro='groq')

    async def tudo():
        livre = await c.rodar('mcp__solis__olhar_camera', {'pergunta': 'o que é isso?'})
        assert 'Dipirona' in livre and not any(e == 'aprovacao' for e, _ in g.lista)
        assert not c.agiu  # olhar não muda nada no PC
        c.de_fora = True
        tarefa = asyncio.ensure_future(c.rodar('mcp__solis__olhar_camera', {'pergunta': 'e agora?'}))
        while not any(e == 'aprovacao' for e, _ in g.lista):
            await asyncio.sleep(0.01)
        pedido = next(d for e, d in g.lista if e == 'aprovacao')
        assert pedido['resumo'] == 'Olhar pela câmera' and pedido['alvo'] == 'e agora?'
        assert agente.responder_aprovacao(pedido['id'], False)
        return await tarefa

    assert 'recusou' in asyncio.run(tudo()).lower()
    assert len(camera_de_teste) == 1  # a recusada nem tirou foto


def test_corpo_no_cadeado_olha_no_computador(camera_de_teste):
    c = corpo.Corpo(None, Gravador(), navegar=False, cerebro='local')
    asyncio.run(c.rodar('mcp__solis__olhar_camera', {'pergunta': 'o que é?'}))
    assert camera_de_teste[0]['privado'] is True


def test_toda_ferramenta_de_olhar_vai_pra_todo_cerebro(camera_de_teste, monkeypatch):
    pytest.importorskip('claude_agent_sdk')
    import claude_agent_sdk
    nomes = {f.completo for f in corpo.DO_SOLIS}
    assert {'mcp__solis__olhar_camera', 'mcp__solis__olhar_tela'} <= nomes
    # Pela voz também (o kit enxuto): "Solis, olha isso na minha mão".
    c = corpo.Corpo(None, Gravador(), navegar=False, cerebro='groq')
    c.voz = True
    specs = {s['function']['name'] for s in asyncio.run(c.especificacoes())}
    assert 'mcp__solis__olhar_camera' in specs and 'mcp__solis__olhar_tela' in specs
    # E pro Claude, pelo servidor MCP do Solis, com a foto marcada na resposta da vez.
    monkeypatch.setattr(claude_agent_sdk, 'create_sdk_mcp_server', lambda name, tools: tools)

    class Resposta:
        estado: dict = {}
        mandados: list = []

        def por(self, tipo, valor):
            self.mandados.append((tipo, valor))

    class Viva:
        resposta = Resposta()

    viva = Viva()
    ferramentas = {t.name: t for t in agente._ferramentas_solis(viva)}
    assert {'olhar_camera', 'olhar_tela'} <= set(ferramentas)
    saida = asyncio.run(ferramentas['olhar_camera'].handler({'pergunta': 'o que é?'}))
    assert 'Dipirona' in saida['content'][0]['text']
    assert ('etapa', ('camera', {'ligada': True})) in viva.resposta.mandados
    assert any(t == 'etapa' and v[0] == 'visto' for t, v in viva.resposta.mandados)
    assert aprovacoes.resumo('mcp__solis__olhar_camera', {}) == 'Olhar pela câmera'


def test_rotas_dos_olhos():
    from fastapi.testclient import TestClient
    from solis import main
    with TestClient(main.app) as cli:
        e = cli.get('/olhos').json()
        assert e['camera']['ligada'] is (camera.ligada()) and e['memoria_tela']['ligada'] is False
        e = cli.put('/olhos', json={'camera': False}).json()
        assert e['camera']['ligada'] is False
        assert cli.put('/olhos', json={'camera': True}).json()['camera']['ligada'] is camera.ligada()


def test_pedido_de_olhar_ja_vai_com_as_ferramentas():
    from solis import roteador
    for frase in ('olha isso na minha mão: o que é e qual a validade?', 'Solis, olha isso aqui', 'vê isso pra mim',
                  'lê o que está escrito aqui', 'o que era aquele erro na tela?', 'liga a câmera e me diz o que vê',
                  'o que apareceu na minha tela agora há pouco?'):
        assert roteador.quer_olhar(frase), frase
    for frase in ('qual a capital da Austrália?', 'me lembra de ligar pro João amanhã', 'olha, eu acho que sim',
                  'quantos dias faltam pro Natal?', 'veja bem, não é bem assim'):
        assert not roteador.quer_olhar(frase), frase


def test_a_foto_nao_vai_inteira_pro_arquivo_de_log(caplog):
    import logging
    from solis.etapas import Etapas
    e = Etapas(1)
    with caplog.at_level(logging.INFO, logger='solis.etapas'):
        e.marcar('visto', de='camera', imagem='data:image/jpeg;base64,' + 'A' * 40_000)
    assert 'AAAA' not in caplog.text and '<imagem' in caplog.text
    assert e.lista[-1]['imagem'].startswith('data:image/jpeg')  # a tela ainda recebe a foto
