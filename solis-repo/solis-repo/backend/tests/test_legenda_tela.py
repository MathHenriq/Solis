"""A legenda do texto na tela (solis/legenda_tela.py): o print e o OCR são de
mentira (imagens desenhadas aqui, nunca a tela de verdade), e os tradutores
também."""
import asyncio
import json
import random

import httpx
import pytest
from PIL import Image, ImageDraw

from solis import apis, legenda_tela as lt, visao


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    lt._de_lado.clear()
    visao._de_lado.clear()
    monkeypatch.setattr(apis, '_chave_de', lambda nome: 'chave-de-teste')

    async def sem_rede(*a, **k):
        raise AssertionError('o Gemini não devia olhar neste teste')
    monkeypatch.setattr(visao, '_online', sem_rede)


def imagem(*caixas, tamanho=(800, 400)):
    """Fundo liso e, em cada caixa (x0, y0, x1, y1, semente), listras que fazem
    as vezes de letra (mudar a semente é mudar o texto)."""
    img = Image.new('RGB', tamanho, (40, 40, 40))
    d = ImageDraw.Draw(img)
    for x0, y0, x1, y1, semente in caixas:
        rnd = random.Random(semente)
        for x in range(x0, x1, 3):
            d.line([(x, y0), (x, y1)], fill=(rnd.randint(120, 255),) * 3)
    return img


class Tela:
    """O print e o OCR de mentira: o teste diz o que está na janela."""

    def __init__(self):
        self.cap = None
        self.linhas = []
        self.leituras = 0

    def mostrar(self, img, linhas=(), hwnd=1, titulo='Programa', programa='programa.exe'):
        self.cap = lt.Captura(hwnd, programa, titulo, img)
        self.linhas = list(linhas)

    def capturar(self):
        return self.cap

    def ler(self, png):
        self.leituras += 1
        return list(self.linhas)


def resposta(texto, status=200, headers=None):
    return httpx.Response(status, json={'choices': [{'message': {'content': texto}}]}, headers=headers or {})


def motor(tela, eventos, traducoes=None, privado=False):
    async def mandar(e):
        eventos.append(e)
    m = lt.LegendaDaTela(mandar, privado=privado, capturar=tela.capturar, ler=tela.ler)
    m.pedidos = []

    async def post(nome, corpo):
        m.pedidos.append((nome, corpo['model'], corpo['messages'][1]['content']))
        r = (traducoes or {}).get(nome)
        if callable(r):
            return r(corpo)
        return r if isinstance(r, httpx.Response) else resposta(r or '-')
    m._post = post
    return m


async def drenar(m):
    juntos = []
    while not m.fila.empty():
        juntos.append(m.fila.get_nowait())
    if juntos:
        await m._atender(juntos)


async def passos(m, n=1):
    for _ in range(n):
        await m.passo()
        await drenar(m)


LINHA_EN = lt.Linha(100, 150, 600, 40, 'The file could not be saved.')
CAIXA_EN = (100, 150, 700, 190, 1)


# — as peças ——————————————————————————————————————————————————————————————————

def test_linhas_do_ocr_com_posicoes():
    linhas = lt._linhas(['13,12,68,13\tNotepad++', 'lixo', '1,2,3\tsem altura', '5,6,7,8\t  ', '1,2,3,4\tOk '])
    assert [(l.x, l.y, l.w, l.h, l.texto) for l in linhas] == [(13, 12, 68, 13, 'Notepad++'), (1, 2, 3, 4, 'Ok')]


def test_linha_nova_so_vale_quando_aparece_de_novo():
    j = lt._Janela()
    assert j.ler([LINHA_EN], 0.0) == []  # acabou de aparecer: espera
    assert j.ler([LINHA_EN], 1.0) == [LINHA_EN]  # ficou: vale
    assert j.ler([LINHA_EN], 2.0) == []  # já vista


def test_linha_lida_com_uma_letra_trocada_e_a_mesma():
    j = lt._Janela()
    j.ler([lt.Linha(10, 10, 300, 20, 'Untitled - Paint')], 0)
    j.ler([lt.Linha(10, 10, 300, 20, 'Untitled - Paint')], 1)
    assert j.ler([lt.Linha(11, 10, 300, 20, 'Untltled - Paint')], 2) == []


def test_print_do_meio_da_troca_de_texto_nao_vira_legenda():
    """O print pegou a janela redesenhando: o texto velho e o novo misturados
    numa leitura, só o novo na seguinte."""
    j = lt._Janela()
    misturado = lt.Linha(100, 150, 640, 40, 'A La conexión se perdió. Reintentando en 5 segundos...s.')
    limpo = lt.Linha(110, 150, 600, 40, 'La conexión se perdió. Reintentando en 5 segundos...')
    assert j.ler([misturado], 0) == []
    assert j.ler([limpo], 1) == []
    assert j.ler([limpo], 2) == [limpo]


def test_linha_que_subiu_na_conversa_continua_valendo():
    """Um chat: a mensagem nova aparece embaixo e, na leitura seguinte, já subiu."""
    j = lt._Janela()
    assert j.ler([lt.Linha(20, 500, 400, 20, 'See you tomorrow at nine')], 0) == []
    assert [l.texto for l in j.ler([lt.Linha(20, 470, 400, 20, 'See you tomorrow at nine')], 1)] == ['See you tomorrow at nine']


def test_dialogo_que_se_escreve_letra_por_letra_so_vai_inteiro():
    j = lt._Janela()
    frase = 'The ancient gate opens only for those who remember'
    vistas = []
    for n in (8, 20, 33, len(frase), len(frase)):
        vistas += j.ler([lt.Linha(130, 535, 10 * n, 30, frase[:n])], n)
    assert [l.texto for l in vistas] == [frase]


def test_dialogo_que_parou_no_meio_e_continuou_vai_inteiro_depois():
    """Alinhado à esquerda (como a caixa de diálogo de um jogo): a escrita
    parou no meio (vai o pedaço) e continuou; a frase inteira não é "a mesma
    linha lida com uma letra trocada"."""
    j = lt._Janela()
    pedaco = lt.Linha(130, 535, 440, 30, 'Welcome back, traveler. The road ahead is da')
    inteira = lt.Linha(130, 535, 520, 30, 'Welcome back, traveler. The road ahead is dangerous.')
    j.ler([pedaco], 0)
    assert j.ler([pedaco], 1) == [pedaco]
    assert j.ler([inteira], 2) == []
    assert j.ler([inteira], 3) == [inteira]


def test_parada_confirma_o_que_esperava():
    j = lt._Janela()
    j.ler([LINHA_EN], 0)
    assert j.parada(1) == [LINHA_EN]
    assert j.parada(2) == []


def test_fim_corta_numa_palavra():
    assert lt._fim('curto') == 'curto'
    longo = 'palavra ' * 50
    fim = lt._fim(longo, 30)
    assert fim.startswith('…') and len(fim) <= 31 and not fim[1:].startswith('alavra')


def test_limpar_e_json():
    assert lt._limpar(' "Olá" ') == 'Olá'
    assert lt._limpar('Linha um.  \n\n  Linha dois.') == 'Linha um.\nLinha dois.'
    assert lt._limpar('-') == '' and lt._limpar('') == ''
    assert lt._json('```json\n{"original": "x", "pt": "y"}\n```') == {'original': 'x', 'pt': 'y'}
    assert lt._json('nada') == {}


# — o motor ————————————————————————————————————————————————————————————————————

def test_texto_novo_em_ingles_vira_legenda():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': 'Não foi possível salvar o arquivo.'})
        tela.mostrar(imagem())
        await passos(m, 2)
        tela.mostrar(imagem(CAIXA_EN), [LINHA_EN])
        await passos(m)  # apareceu: espera a próxima
        assert eventos == []
        await passos(m)  # parou igual: vale
        return m, eventos
    m, eventos = asyncio.run(roda())
    assert eventos == [{'tipo': 'legenda_tela', 'pt': 'Não foi possível salvar o arquivo.',
                        'original': 'The file could not be saved.', 'programa': 'Programa', 'caminho': 'groq'}]
    assert m.pedidos == [('groq', 'openai/gpt-oss-20b', 'Texto da tela:\nThe file could not be saved.')]
    assert m.uso['traduzidas'] == 1


def test_tela_parada_nao_le_de_novo():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos)
        tela.mostrar(imagem(CAIXA_EN), [LINHA_EN])
        await passos(m, 5)
        return tela
    assert asyncio.run(roda()).leituras == 1  # só a primeira: depois, a mesma imagem


def test_portugues_titulo_e_numero_nao_vao_pra_traducao():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': 'não devia'})
        linhas = [lt.Linha(10, 5, 200, 14, 'Sem título - Bloco de Notas'),
                  lt.Linha(100, 150, 600, 30, 'Você não tem permissão para salvar este arquivo aqui.'),
                  lt.Linha(100, 200, 80, 30, '12:45'), lt.Linha(100, 240, 80, 30, 'OK')]
        tela.mostrar(imagem((100, 150, 700, 270, 3)), linhas, titulo='Sem título - Bloco de Notas')
        await passos(m, 3)
        return m, eventos
    m, eventos = asyncio.run(roda())
    assert m.pedidos == [] and eventos == []


def test_tradutor_diz_que_ja_era_portugues():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': '-'})
        tela.mostrar(imagem(CAIXA_EN), [lt.Linha(100, 150, 600, 40, 'Salvar como')])
        await passos(m, 3)
        return m, eventos
    m, eventos = asyncio.run(roda())
    assert len(m.pedidos) == 1 and eventos == []


def test_pagina_inteira_na_primeira_olhada_nao_e_legenda():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': 'tradução'})
        frase = 'This is a long paragraph of an English web page that nobody asked to translate. '
        linhas = [lt.Linha(20, 20 + 30 * i, 700, 24, f'{frase} {i}') for i in range(6)]
        tela.mostrar(imagem((20, 20, 720, 200, 5)), linhas)
        await passos(m, 3)
        # Depois, um aviso curto que aparece na mesma janela: esse vai.
        tela.mostrar(imagem((20, 20, 720, 200, 5), (100, 300, 700, 340, 6)),
                     linhas + [lt.Linha(100, 300, 600, 40, 'Connection lost. Retrying...')])
        await passos(m, 2)
        return m, eventos
    m, eventos = asyncio.run(roda())
    assert [p[2] for p in m.pedidos] == ['Texto da tela:\nConnection lost. Retrying...']
    assert len(eventos) == 1


def test_bloco_grande_de_uma_vez_nao_e_legenda():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': 'tradução'})
        tela.mostrar(imagem())
        await passos(m, 2)
        frase = 'Scrolling down shows a lot of new English text at once on this page. '
        linhas = [lt.Linha(20, 20 + 30 * i, 700, 24, f'{frase} {i}') for i in range(8)]
        tela.mostrar(imagem((20, 20, 720, 260, 7)), linhas)
        await passos(m, 2)
        return m
    assert asyncio.run(roda()).pedidos == []


def test_o_mesmo_texto_de_novo_nao_traduz_outra_vez():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': 'Continuar'})
        continuar = lt.Linha(300, 300, 200, 30, 'Continue')
        for janela in (1, 2):  # o mesmo botão em duas janelas
            tela.mostrar(imagem((300, 300, 500, 330, 9)), [continuar], hwnd=janela)
            await passos(m, 3)
        return m, eventos
    m, eventos = asyncio.run(roda())
    assert len(m.pedidos) == 1 and len(eventos) == 2


def test_groq_lotada_passa_pro_gemini_e_fica_de_lado():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': resposta('', 429, {'retry-after': '30'}), 'gemini': 'Arquivo salvo.'})
        tela.mostrar(imagem(CAIXA_EN), [lt.Linha(100, 150, 600, 40, 'File saved.')])
        await passos(m, 3)
        return m, eventos
    m, eventos = asyncio.run(roda())
    assert [p[:2] for p in m.pedidos] == [('groq', 'openai/gpt-oss-20b'), ('gemini', 'gemini-3.5-flash-lite')]
    assert eventos[0]['caminho'] == 'gemini' and eventos[0]['pt'] == 'Arquivo salvo.'
    assert ('groq', 'openai/gpt-oss-20b') in lt._de_lado


def test_sem_tradutor_mostra_o_original_e_avisa_uma_vez(monkeypatch):
    monkeypatch.setattr(apis, '_chave_de', lambda nome: None)

    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos)
        tela.mostrar(imagem(CAIXA_EN), [LINHA_EN])
        await passos(m, 3)
        return eventos
    eventos = asyncio.run(roda())
    assert eventos[0] == {'tipo': 'aviso', 'texto': 'Sem tradutor online agora: o texto da tela fica na língua original.'}
    assert eventos[1]['pt'] == '' and eventos[1]['original'] == 'The file could not be saved.'


def test_cadeado_traduz_no_pc_e_nao_manda_nada_pra_nuvem(monkeypatch):
    from solis import ollama
    pedidos = []

    async def local(modelo, instrucao, texto, transporte=None, pensar=None):
        pedidos.append(texto)
        return 'Não foi possível salvar o arquivo.'
    monkeypatch.setattr(ollama, 'responder_texto', local)

    async def nuvem(*a, **k):
        raise AssertionError('no cadeado nada vai pra nuvem')
    monkeypatch.setattr(visao, '_online', nuvem)

    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, privado=True)
        m._post = nuvem
        tela.mostrar(imagem(CAIXA_EN), [LINHA_EN])
        await passos(m, 3)
        # Mudou sem texto que o OCR leia: no cadeado, o Gemini não olha.
        tela.mostrar(imagem(CAIXA_EN, (100, 250, 700, 330, 4)), [LINHA_EN])
        await passos(m, 3)
        return eventos
    eventos = asyncio.run(roda())
    assert pedidos == ['Texto da tela:\nThe file could not be saved.']
    assert eventos == [{'tipo': 'legenda_tela', 'pt': 'Não foi possível salvar o arquivo.',
                        'original': 'The file could not be saved.', 'programa': 'Programa', 'caminho': 'local'}]


def _gemini_responde(monkeypatch, *respostas):
    vistos = []
    fila = list(respostas)

    async def online(nome, modelo, corpo, transporte):
        vistos.append((modelo, corpo))
        return fila.pop(0)
    monkeypatch.setattr(visao, '_online', online)
    return vistos


def test_outro_alfabeto_sem_texto_lido_o_gemini_olha_o_pedaco(monkeypatch):
    vistos = _gemini_responde(monkeypatch, '{"original": "門は開かれた", "pt": "O portão se abriu"}')

    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos)
        tela.mostrar(imagem())
        await passos(m, 2)
        tela.mostrar(imagem((150, 300, 650, 350, 11)), [])  # o OCR não lê japonês
        await passos(m)
        assert vistos == []  # mudando: espera parar (um vídeo nunca para)
        await passos(m)
        return m, eventos
    m, eventos = asyncio.run(roda())
    assert eventos == [{'tipo': 'legenda_tela', 'pt': 'O portão se abriu', 'original': '門は開かれた',
                        'programa': 'Programa', 'caminho': 'visao'}]
    assert vistos[0][0] == 'gemini-3.5-flash-lite' and m.uso['olhadas'] == 1
    img = vistos[0][1]['messages'][1]['content'][1]['image_url']['url']
    assert img.startswith('data:image/jpeg;base64,')


def test_olhada_sem_texto_dobra_a_espera_e_nao_repete_o_mesmo_pedaco(monkeypatch):
    vistos = _gemini_responde(monkeypatch, '{"original": "", "pt": ""}', '{"original": "", "pt": ""}')

    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos)
        tela.mostrar(imagem())
        await passos(m, 2)
        tela.mostrar(imagem((150, 300, 650, 350, 12)), [])  # mudou só imagem
        await passos(m, 2)
        assert m.espera_olhar == lt.OLHAR_S * 2
        # Outra mudança logo depois: espera (fica pra próxima olhada).
        tela.mostrar(imagem((150, 300, 650, 350, 12), (100, 50, 300, 120, 13)), [])
        await passos(m, 2)
        assert len(vistos) == 1
        # Passou a espera: olha o que mudou desde a última olhada.
        m.ultima_olhada -= m.espera_olhar
        await passos(m)
        # A mesma tela de novo, mais tarde: não olha de novo.
        m.ultima_olhada -= m.espera_olhar
        await passos(m, 2)
        return m, eventos
    m, eventos = asyncio.run(roda())
    assert len(vistos) == 2 and eventos == [] and m.espera_olhar == lt.OLHAR_S * 4


def test_o_que_mexeu_no_meio_e_voltou_nao_e_olhado(monkeypatch):
    """Um vídeo (a imagem mexendo sem parar) que acabou e deixou a janela como
    estava: nada a olhar. Só o texto que ficou diferente."""
    vistos = _gemini_responde(monkeypatch, '{"original": "門", "pt": "portão"}')

    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos)
        tela.mostrar(imagem())
        await passos(m, 2)
        for semente in range(20, 26):  # mexendo: nunca para
            tela.mostrar(imagem((50 + 20 * (semente - 20), 40, 250 + 20 * (semente - 20), 200, semente)), [])
            await passos(m)
        assert vistos == []
        tela.mostrar(imagem((300, 330, 500, 370, 30)), [])  # parou, com um texto novo embaixo
        await passos(m, 2)
        return vistos
    vistos = asyncio.run(roda())
    assert len(vistos) == 1
    from io import BytesIO
    import base64
    url = vistos[0][1]['messages'][1]['content'][1]['image_url']['url']
    recorte = Image.open(BytesIO(base64.b64decode(url.split(',', 1)[1])))
    assert recorte.size[0] < 300 and recorte.size[1] < 100  # só o texto, não o caminho do vídeo


def test_lixo_do_ocr_o_gemini_olha_onde_estavam_as_linhas(monkeypatch):
    vistos = _gemini_responde(monkeypatch, '{"original": "Сервер перегружен", "pt": "O servidor está sobrecarregado"}')

    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': '?'})
        tela.mostrar(imagem((121, 207, 560, 227, 14)), [lt.Linha(121, 207, 438, 20, 'CepBep nepe3arpyxeH ceroAHR')])
        await passos(m, 3)
        return eventos
    eventos = asyncio.run(roda())
    assert eventos[0]['caminho'] == 'visao' and eventos[0]['pt'] == 'O servidor está sobrecarregado'
    assert len(vistos) == 1


def test_lixo_do_ocr_e_olhada_vazia_nao_dobra_a_espera(monkeypatch):
    """Onde o OCR leu lixo tem texto: o Gemini não achar nada uma vez não faz
    a próxima olhada esperar mais."""
    _gemini_responde(monkeypatch, '{"original": "", "pt": ""}')

    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': '?'})
        tela.mostrar(imagem((121, 207, 560, 227, 14)), [lt.Linha(121, 207, 438, 20, 'CepBep nepe3arpyxeH ceroAHR')])
        await passos(m, 3)
        return m
    assert asyncio.run(roda()).espera_olhar == lt.OLHAR_S


def test_janela_4k_vai_reduzida_pro_ocr_e_as_posicoes_voltam():
    tela, eventos = Tela(), []
    m = motor(tela, eventos)
    vistos = []

    def ler(png):
        import io
        vistos.append(Image.open(io.BytesIO(png)).size)
        return [lt.Linha(100, 200, 300, 20, 'Hello')]
    m._ler = ler
    linhas = m._ler_janela(Image.new('RGB', (3840, 2160)))
    assert vistos == [(2400, 1350)]
    assert (linhas[0].x, linhas[0].y, linhas[0].w, linhas[0].h) == (160, 320, 480, 32)
    m._ler_janela(Image.new('RGB', (1920, 1080)))
    assert vistos[-1] == (1920, 1080)


def test_nada_pra_ler_nao_faz_nada():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos)
        await passos(m, 3)  # o Solis na frente, janela privada, minimizada
        return tela, eventos
    tela, eventos = asyncio.run(roda())
    assert tela.leituras == 0 and eventos == []


def test_troca_de_janela_no_meio_descarta_o_texto_da_de_antes():
    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos, {'groq': lambda corpo: resposta(corpo['messages'][1]['content'].split('\n')[-1])})
        await m._atender([lt._Pedido(1, 'A', [lt.Linha(0, 0, 10, 10, 'Old window text')]),
                          lt._Pedido(2, 'B', [lt.Linha(0, 0, 10, 10, 'New window text')])])
        return eventos
    eventos = asyncio.run(roda())
    assert [e['original'] for e in eventos] == ['New window text'] and eventos[0]['programa'] == 'B'


def test_janela_do_solis_tampada_nao_conta_como_mudanca(monkeypatch):
    vistos = _gemini_responde(monkeypatch)

    async def roda():
        tela, eventos = Tela(), []
        m = motor(tela, eventos)
        tela.mostrar(imagem())
        await passos(m, 2)
        # A caixa da legenda (pintada de preto no print da tela) cresceu.
        img = imagem((200, 300, 600, 390, 15))
        ImageDraw.Draw(img).rectangle((200, 300, 599, 389), fill=(0, 0, 0))
        tela.mostrar(img)
        tela.cap.tampados = [(200, 300, 600, 390)]
        await passos(m, 3)
        return m, tela
    m, tela = asyncio.run(roda())
    assert vistos == [] and tela.leituras == 1


# — a rota ——————————————————————————————————————————————————————————————————————

def test_rota_liga_e_desliga_a_tela_no_meio(monkeypatch):
    from fastapi.testclient import TestClient

    from solis import legenda, main, som_do_pc

    class Gravador:
        def abrir(self, loop, fila):
            pass

        def fechar(self):
            pass

    class Som:
        def __init__(self, mandar, privado=False):
            self.mandar, self.privado = mandar, privado
            self.original = type('F', (), {'frases': []})()

        async def rodar(self, fonte):
            await self.mandar({'tipo': 'pronta', 'caminho': 'groq'})
            async for _ in fonte:
                pass
            return {'minutos': 0}

        def resumo_do_uso(self):
            return {'minutos': 0}

    ligadas = []

    class Tela:
        def __init__(self, mandar, privado=False):
            self.mandar = mandar

        async def rodar(self):
            ligadas.append(True)
            await self.mandar({'tipo': 'legenda_tela', 'pt': 'Olá', 'original': 'Hello'})
            await asyncio.Event().wait()

        def resumo_do_uso(self):
            return {'leituras': 3}

    monkeypatch.setattr(som_do_pc, 'Gravador', Gravador)
    monkeypatch.setattr(legenda, 'Legenda', Som)
    monkeypatch.setattr(legenda, 'guardar_na_memoria', lambda motor, inicio, voz=None: None)
    monkeypatch.setattr(lt, 'LegendaDaTela', Tela)
    monkeypatch.setattr(lt, 'disponivel', lambda: True)
    monkeypatch.delenv('SOLIS_LEGENDA_TESTE', raising=False)
    with TestClient(main.app) as cliente, cliente.websocket_connect('/legenda?tela=1') as ws:
        recebidos = [ws.receive_json() for _ in range(3)]
        assert {'tipo': 'tela', 'ligada': True} in recebidos
        assert {'tipo': 'legenda_tela', 'pt': 'Olá', 'original': 'Hello'} in recebidos
        ws.send_text(json.dumps({'tela': False}))
        assert ws.receive_json() == {'tipo': 'tela', 'ligada': False}
        ws.send_text(json.dumps({'tela': True}))
        recebidos = [ws.receive_json() for _ in range(2)]
        assert {'tipo': 'tela', 'ligada': True} in recebidos
        ws.send_text('[1, 2]')  # não é um pedido: ignora
        ws.send_text(json.dumps({'fim': True}))
        fim = ws.receive_json()
    assert fim['tipo'] == 'fim' and fim['tela'] == {'leituras': 3} and len(ligadas) == 2
