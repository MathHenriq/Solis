"""A sua voz na ata (legenda_voz.py): o Eco segura o eco do som do PC no
microfone e deixa a voz dele; só o que ELE disse vai pra ata, marcado "Você:".
Sons de mentira (ruído com o ritmo de sílabas), nunca o microfone de verdade."""
import asyncio
import datetime as dt
import json

import numpy as np
import pytest

from solis import legenda, legenda_voz

TAXA = 16000
T0 = 1000.0


def fala(segundos: float, semente: int, nivel: float = 3000.0) -> np.ndarray:
    """Ruído com o ritmo de uma fala (~4 sílabas por segundo)."""
    rnd = np.random.default_rng(semente)
    t = np.arange(int(segundos * TAXA)) / TAXA
    envelope = 0.35 + 0.65 * np.abs(np.sin(2 * np.pi * 2.0 * t + semente))
    return rnd.normal(0, 1, len(t)) * envelope * nivel


def cena(eco_db: float | None = -10.0, atraso_s: float = 0.15):
    """20 s: o PC fala em [1, 5] e [9, 13]; ele, nas pausas, em [6, 8] e [14, 17].
    O microfone: a voz dele + o eco do PC (atrasado, com a sala) + chiado."""
    n = 20 * TAXA
    pc, dele = np.zeros(n), np.zeros(n)
    for ini, fim, s in ((1, 5, 1), (9, 13, 2)):
        pc[ini * TAXA:fim * TAXA] = fala(fim - ini, s)
    for ini, fim, s in ((6, 8, 3), (14, 17, 4)):
        dele[ini * TAXA:fim * TAXA] = fala(fim - ini, s)
    mic = dele + np.random.default_rng(9).normal(0, 30, n)
    if eco_db is not None:
        sala = np.random.default_rng(5).normal(0, 1, int(0.3 * TAXA)) * np.exp(-np.arange(int(0.3 * TAXA)) / (0.06 * TAXA))
        sala[0] = 3.0
        eco = np.convolve(pc, sala / np.sqrt((sala ** 2).sum()))[:n]
        k = int(atraso_s * TAXA)
        eco = np.concatenate([np.zeros(k), eco[:n - k]]) * 10 ** (eco_db / 20)
        mic = mic + eco
    pc = pc + np.random.default_rng(8).normal(0, 10, n)
    return pc.clip(-32768, 32767).astype(np.int16), mic.clip(-32768, 32767).astype(np.int16)


def tocar(voz: legenda_voz.SuaVoz, pc: np.ndarray, mic: np.ndarray) -> None:
    """Os dois sons chegando aos pedaços, como no Windows: o do PC de 100 ms
    (com até 120 ms de atraso), o do microfone de 64 ms."""
    rnd = np.random.default_rng(1)
    eventos = [(T0 + (k + 1600) / TAXA + 0.03 + rnd.random() * 0.12, 0, pc[k:k + 1600].tobytes())
               for k in range(0, len(pc), 1600)]
    eventos += [(T0 + (k + 1024) / TAXA + 0.01 + rnd.random() * 0.04, 1, mic[k:k + 1024].tobytes())
                for k in range(0, len(mic), 1024)]
    for agora, qual, pedaco in sorted(eventos):
        (voz.microfone if qual else voz.som_do_pc)(pedaco, agora)
    voz._andar(ate_o_fim=True)
    for f in voz.separador.fechar():
        voz._fala(f)


class Motor:
    """O motor da legenda, de mentira: a transcrição devolve o que estiver na
    lista, na ordem, e o som do PC "disse" `ouvido`."""

    privado = False

    def __init__(self, textos=(), ouvido=''):
        self.textos = list(textos)
        self.dito = ouvido
        self.pedidos = []

    async def _transcrever(self, pcm, contar=True):
        self.pedidos.append((len(pcm), contar))
        return (self.textos.pop(0) if self.textos else ''), 'english', 'groq'

    def ouvido(self, de, ate):
        return self.dito


@pytest.fixture(autouse=True)
def pela_energia(monkeypatch):
    """O detector de voz de verdade não acha fala em ruído: aqui as falas são
    separadas pela energia (o caminho de quando o detector falta)."""
    monkeypatch.setattr(legenda, '_detector', lambda: None)


def falas_em_s(voz):
    falas = []
    while not voz.fila.empty():
        f = voz.fila.get_nowait()
        falas.append((round(f.ini / TAXA, 1), round(f.fim / TAXA, 1)))
    return falas


def test_sem_o_eco_o_eco_viraria_fala_dele():
    """O problema: com caixa de som, o microfone ouve quem fala na reunião."""
    _, mic = cena()
    separador = legenda.Separador(None)
    falas = separador(mic.tobytes()) + separador.fechar()
    assert len(falas) >= 4  # as 2 dele e as 2 do eco


@pytest.mark.parametrize('eco_db, atraso_s', [(-20.0, 0.15), (-10.0, 0.15), (0.0, 0.15), (-10.0, 0.4), (None, 0.0)])
def test_eco_segura_o_eco_e_deixa_a_voz_dele(eco_db, atraso_s):
    pc, mic = cena(eco_db, atraso_s)
    voz = legenda_voz.SuaVoz(Motor())
    tocar(voz, pc, mic)
    falas = falas_em_s(voz)
    assert len(falas) == 2, falas
    (a0, a1), (b0, b1) = falas
    assert 5.7 <= a0 <= 6.3 and 7.5 <= a1 <= 8.2
    assert 13.7 <= b0 <= 14.3 and 16.5 <= b1 <= 17.2
    if eco_db is not None:
        # o atraso do eco medido (os relógios dos dois sons erram uns 20 ms)
        assert voz.eco.achou_atraso and abs(voz.eco.atraso * legenda_voz.DT - atraso_s) <= 0.07
        assert voz.resumo_do_uso()['eco_s'] >= 6


def test_eco_aprende_quando_a_caixa_aumenta():
    """No meio, ele aumenta o volume (o eco sobe 10 dB): o eco mais forte não passa."""
    pc, mic = cena(-10.0)
    _, mais = cena(0.0)
    mic = np.concatenate([mic[:9 * TAXA], mais[9 * TAXA:]])
    voz = legenda_voz.SuaVoz(Motor())
    tocar(voz, pc, mic)
    assert len(falas_em_s(voz)) == 2


def test_de_fora_pedido_pro_solis_e_eco_que_passou():
    de_fora = legenda_voz.SuaVoz._de_fora
    assert de_fora('Solis, desliga a legenda.', '') == 'solis'
    assert de_fora('Sólis desliga a legenda', '') == 'solis'
    ouvido = "Okay, I'll take the action item to draft the proposal and share it with the team."
    assert de_fora("I'll take the action item to draft the proposal.", ouvido) == 'eco'
    # ele falando do mesmo assunto, com as palavras dele, fica
    assert de_fora('So you will draft it and I review the proposal tomorrow.', ouvido) is None
    assert de_fora('Okay.', ouvido) is None  # curta demais pra saber: fica
    assert de_fora('Sure, I will send you the dashboard by Wednesday.', ouvido) is None


async def trabalhar(voz):
    tarefa = asyncio.create_task(voz._trabalhar())
    for _ in range(100):
        await asyncio.sleep(0.01)
        if voz.fila.empty() and not voz._trabalhando:
            break
    tarefa.cancel()


def test_sua_voz_manda_pra_ata_so_o_que_ele_disse():
    asyncio.run(_test_sua_voz_manda_pra_ata_so_o_que_ele_disse())


async def _test_sua_voz_manda_pra_ata_so_o_que_ele_disse():
    """Duas falas dele: a primeira vira frase da ata; a segunda era um pedido
    pro Solis. O eco nem chega a ser transcrito."""
    pc, mic = cena(0.0)
    motor = Motor(["Sure, I'll send you the dashboard by Wednesday.", 'Solis, desliga a legenda.'])
    voz = legenda_voz.SuaVoz(motor)
    tocar(voz, pc, mic)
    await trabalhar(voz)
    assert [f for _, f in voz.frases] == ["Sure, I'll send you the dashboard by Wednesday."]
    assert len(motor.pedidos) == 2 and all(contar is False for _, contar in motor.pedidos)
    uso = voz.resumo_do_uso()
    assert uso['falas'] == 1 and uso['solis'] == 1 and uso['groq'] == 2
    # a hora da frase: o fim da fala dele (8 s depois do começo) + 1 s, como as do som do PC
    assert abs(voz.frases[0][0] - (T0 + 8.0 + legenda_voz.DEPOIS_S)) < 0.3


def test_sua_voz_tira_o_eco_que_passou_pelo_texto():
    asyncio.run(_test_sua_voz_tira_o_eco_que_passou_pelo_texto())


async def _test_sua_voz_tira_o_eco_que_passou_pelo_texto():
    pc, mic = cena(None)
    dito = "We're still waiting on the customs clearance, so shipments should resume next week."
    motor = Motor(['still waiting on the customs clearance, so shipments should resume', 'Thank you all.'], ouvido=dito)
    voz = legenda_voz.SuaVoz(motor)
    tocar(voz, pc, mic)
    await trabalhar(voz)
    assert [f for _, f in voz.frases] == ['Thank you all.']
    assert voz.uso['eco'] == 1


def test_rodar_ouve_o_microfone_ate_a_fonte_acabar():
    asyncio.run(_test_rodar_ouve_o_microfone_ate_a_fonte_acabar())


async def _test_rodar_ouve_o_microfone_ate_a_fonte_acabar():
    """Sem o som do PC chegando (não devia acontecer), o microfone segue depois de 2 s."""
    _, mic = cena(None)
    motor = Motor(['First.', 'Second one here.'])
    voz = legenda_voz.SuaVoz(motor)

    async def fonte():
        for k in range(0, len(mic), 1024):
            yield mic[k:k + 1024].tobytes()

    uso = await voz.rodar(fonte())
    assert uso['falas'] == 2 and [f for _, f in voz.frases] == ['First.', 'Second one here.']


# — a ata ————————————————————————————————————————————————————————————————————————

class Voz:
    def __init__(self, frases):
        self.frases = frases


def test_ata_guarda_a_voz_dele_e_poe_na_ordem():
    motor = legenda.Legenda(lambda e: asyncio.sleep(0), gemini=False)
    motor.t0 = 100.0
    motor.original.frases = [(102.0, 'Matheus, can you send me the dashboard?'), (110.0, 'Great, thanks.')]
    senha = legenda.guardar_na_memoria(motor, dt.datetime(2026, 12, 7, 10, 0),
                                       Voz([(105.0, "Sure, I'll send it by Wednesday.")]))
    ata = legenda._atas[senha]
    assert ata['voce'] == [(5.0, "Sure, I'll send it by Wednesday.")]
    assert [(t, dele) for t, _, dele in legenda._dito(ata)] == [(2.0, False), (5.0, True), (10.0, False)]
    legenda.descartar(senha)
    # só ele falou: ainda tem ata
    motor.original.frases = []
    senha = legenda.guardar_na_memoria(motor, dt.datetime(2026, 12, 7, 10, 0), Voz([(105.0, 'Hello?')]))
    assert senha is not None
    legenda.descartar(senha)
    assert legenda.guardar_na_memoria(motor, dt.datetime(2026, 12, 7, 10, 0), Voz([])) is None


def test_guardar_a_ata_marca_o_que_ele_disse(monkeypatch):
    asyncio.run(_guardar_a_ata(monkeypatch))


async def _guardar_a_ata(monkeypatch):
    from solis import apis, banco
    pedidos = []

    async def responder_json(nome, instrucao, pedido, esquema):
        pedidos.append((instrucao, pedido))
        return {'tipo': 'reuniao', 'titulo': 'Painel do trimestre', 'resumo': ['O painel sai quarta.'],
                'decisoes': [], 'tarefas': [{'texto': 'Enviar o painel', 'quem': 'Matheus', 'minha': True,
                                             'quando': 'quarta-feira', 'prazo': '', 'hora': ''}]}

    monkeypatch.setattr(apis, '_chave_de', lambda nome: 'x' if nome == 'groq' else None)
    monkeypatch.setattr(apis, 'responder_json', responder_json)
    motor = legenda.Legenda(lambda e: asyncio.sleep(0), gemini=False)
    motor.t0 = 100.0
    motor.recebido = 60 * TAXA
    motor.original.frases = [(102.0, 'Matheus, can you send me the dashboard?')]
    senha = legenda.guardar_na_memoria(motor, dt.datetime(2026, 12, 7, 10, 0),
                                       Voz([(105.0, "Sure, I'll send it by Wednesday.")]))
    r = await legenda.guardar(senha)
    instrucao, pedido = pedidos[0]
    assert '"Você:"' in instrucao
    assert ("[00:02] Matheus, can you send me the dashboard?\n[00:05] Você: Sure, I'll send it by Wednesday."
            in pedido)
    assert [t['texto'] for t in r['tarefas']] == ['Enviar o painel']
    textos = [m['texto'] for m in banco.mensagens(r['conversa'])]
    assert "`00:05` **Você:** Sure, I'll send it by Wednesday." in textos[-1]


# — a rota ——————————————————————————————————————————————————————————————————————

def _rota(monkeypatch, gravador_mic):
    from solis import main, microfone_nativo, som_do_pc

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

    rodadas = []

    class SuaVoz:
        def __init__(self, motor):
            self.frases = []

        def som_do_pc(self, pcm):
            pass

        async def rodar(self, fonte):
            rodadas.append(True)
            async for _ in fonte:
                pass
            self.frases.append((0.0, 'Hi'))
            return {'falas': len(self.frases)}

        def resumo_do_uso(self):
            return {'falas': len(self.frases)}

    guardadas = []
    monkeypatch.setattr(som_do_pc, 'Gravador', Gravador)
    monkeypatch.setattr(microfone_nativo, 'Gravador', gravador_mic)
    monkeypatch.setattr(legenda, 'Legenda', Som)
    monkeypatch.setattr(legenda, 'guardar_na_memoria', lambda motor, inicio, voz=None: guardadas.append(voz) or None)
    monkeypatch.setattr(legenda_voz, 'SuaVoz', SuaVoz)
    monkeypatch.delenv('SOLIS_LEGENDA_TESTE', raising=False)
    return main, rodadas, guardadas


def test_rota_liga_e_desliga_o_microfone_no_meio(monkeypatch):
    from fastapi.testclient import TestClient

    abertos = []

    class Mic:
        def abrir(self, loop, fila):
            abertos.append(self)
            self.loop, self.fila = loop, fila

        def fechar(self):
            pass

    main, rodadas, guardadas = _rota(monkeypatch, Mic)
    with TestClient(main.app) as cliente, cliente.websocket_connect('/legenda?mic=1') as ws:
        recebidos = [ws.receive_json() for _ in range(2)]
        assert {'tipo': 'microfone', 'ligado': True} in recebidos
        ws.send_text(json.dumps({'mic': False}))
        assert ws.receive_json() == {'tipo': 'microfone', 'ligado': False}
        ws.send_text(json.dumps({'mic': True}))
        assert ws.receive_json() == {'tipo': 'microfone', 'ligado': True}
        ws.send_text(json.dumps({'fim': True}))
        fim = ws.receive_json()
    assert fim['tipo'] == 'fim' and fim['voce'] == {'falas': 2} and fim['falas'] == 2
    assert len(abertos) == 2 and len(rodadas) == 2 and guardadas[0] is not None


def test_rota_sem_microfone_avisa_e_segue(monkeypatch):
    from fastapi.testclient import TestClient

    from solis import microfone_nativo

    class Mic:
        def abrir(self, loop, fila):
            raise microfone_nativo.SemMicrofone('o Windows não abriu o microfone (waveInOpen 2)')

        def fechar(self):
            pass

    main, rodadas, guardadas = _rota(monkeypatch, Mic)
    with TestClient(main.app) as cliente, cliente.websocket_connect('/legenda?mic=1') as ws:
        recebidos = [ws.receive_json() for _ in range(2)]
        aviso = next(r for r in recebidos if r['tipo'] == 'microfone')
        assert aviso['ligado'] is False and 'som do PC' in aviso['motivo']
        ws.send_text(json.dumps({'fim': True}))
        fim = ws.receive_json()
    assert fim['tipo'] == 'fim' and 'voce' not in fim and rodadas == [] and guardadas == [None]
