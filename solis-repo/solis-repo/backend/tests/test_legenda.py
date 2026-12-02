"""A legenda ao vivo (solis/legenda.py) e o som do PC (solis/som_do_pc.py): as
partes que não precisam de rede nem do som de verdade. O caminho inteiro (o
Gemini, a reserva da Groq, a ata) foi medido com a reunião de mentira de
design/medir-legenda.py."""
import asyncio
import datetime as dt
import math

import numpy as np

from solis import legenda, som_do_pc

TAXA = legenda.TAXA


def _som(segundos: float, amplitude: int = 0) -> bytes:
    n = int(segundos * TAXA)
    if not amplitude:
        return bytes(2 * n)
    t = np.arange(n) / TAXA
    return (amplitude * np.sin(2 * math.pi * 220 * t)).astype(np.int16).tobytes()


def _separar(pcm: bytes) -> list[legenda.Fala]:
    s = legenda.Separador()
    falas = []
    for i in range(0, len(pcm), 3200):
        falas += s(pcm[i:i + 3200])
    return falas + s.fechar()


def test_separador_acha_as_falas_pelo_silencio():
    pcm = _som(0.5) + _som(1.2, 6000) + _som(0.8) + _som(0.9, 6000) + _som(0.8)
    falas = _separar(pcm)
    assert len(falas) == 2
    a, b = falas
    assert abs(a.ini / TAXA - 0.5) < 0.05 and abs(a.fim / TAXA - 1.7) < 0.05
    assert abs(b.ini / TAXA - 2.5) < 0.05
    assert b.visto - b.fim >= legenda.Separador.CALADO  # o fim é percebido depois de 0,5 s calado


def test_separador_nao_fecha_numa_pausa_curta():
    # 0,3 s entre as palavras não é fim de fala
    pcm = _som(0.3) + _som(1.0, 6000) + _som(0.3) + _som(1.0, 6000) + _som(0.8)
    assert len(_separar(pcm)) == 1


def test_separador_corta_fala_longa_num_respiro():
    # 10 s de fala com um respiro de 0,25 s aos 9 s: corta ali, não no meio
    pcm = _som(0.2) + _som(9.0, 6000) + _som(0.25) + _som(1.0, 6000) + _som(0.8)
    falas = _separar(pcm)
    assert len(falas) == 2
    assert abs(falas[0].fim / TAXA - 9.2) < 0.05


def test_fio_junta_os_pedacos_e_solta_as_frases():
    f = legenda.Fio()
    for pedaco in ['Good morning, everyone. Thanks for', ' joining.', " Let's start with", ' the results.']:
        f.somar(pedaco, 1.0)
    assert [x for _, x in f.frases] == ['Good morning, everyone.', 'Thanks for joining.']
    f.fechar(2.0)
    assert f.frases[-1] == (2.0, "Let's start with the results.")


def test_fio_fala_inteira_da_reserva_ganha_espaco():
    f = legenda.Fio()
    f.somar('Bom dia', 1.0)
    f.cortar()  # o Gemini travou no meio
    f.somar('Bom dia a todos.', 2.0, fala_inteira=True)
    f.somar('Vamos', 3.0)  # o Gemini voltou: não gruda no ponto
    assert f.texto == 'Bom dia… Bom dia a todos. Vamos'


def test_fio_tela_mostra_o_fim():
    f = legenda.Fio()
    f.somar(' '.join(f'Frase número {i}.' for i in range(40)), 1.0)
    tela = f.tela()
    assert len(tela) <= legenda.MOSTRAR
    assert tela.endswith('Frase número 39.')
    assert tela.startswith('Frase')  # começa numa frase ou numa palavra, nunca no meio


def test_dia_dito_conta_o_dia_da_semana():
    quarta = dt.datetime(2026, 12, 2, 14, 30)
    assert legenda._dia_dito('antes de quinta-feira', quarta) == '2026-12-03'
    assert legenda._dia_dito('segunda às 15h', quarta) == '2026-12-07'
    assert legenda._dia_dito('amanhã', quarta) == '2026-12-03'
    assert legenda._dia_dito('sexta da semana que vem', quarta) == '2026-12-11'
    assert legenda._dia_dito('quarta', quarta) == '2026-12-09'  # o dia de hoje: a próxima
    assert legenda._dia_dito('', quarta) is None
    assert legenda._dia_dito('no fim do mês', quarta) is None


def test_sem_alucinacao_tira_o_que_nao_e_fala():
    resposta = {'text': 'Thank you. The budget was approved.', 'segments': [
        {'text': ' Thank you.', 'no_speech_prob': 0.9, 'avg_logprob': -1.4},
        {'text': ' The budget was approved.', 'no_speech_prob': 0.01, 'avg_logprob': -0.2},
    ]}
    assert legenda._sem_alucinacao(resposta) == 'The budget was approved.'


def test_limpo_troca_o_hifen_que_nao_quebra():
    assert legenda._limpo({'a': ['quinta‑feira']}) == {'a': ['quinta-feira']}


def test_reamostrador_48k_estereo_pra_16k_mono():
    taxa = 48000
    t = np.arange(taxa) / taxa
    seno = 0.5 * np.sin(2 * math.pi * 440 * t)
    estereo = np.stack([seno, seno], axis=1).reshape(-1).astype(np.float32)
    r = som_do_pc.Reamostrador(taxa, 2)
    saida = b''.join(r(estereo[i:i + 2000]) for i in range(0, len(estereo), 2000))
    y = np.frombuffer(saida, dtype=np.int16) / 32767
    assert abs(len(y) - TAXA) <= 1
    ref = 0.5 * np.sin(2 * math.pi * 440 * (np.arange(len(y)) / TAXA - 15 / taxa))
    assert np.sqrt(np.mean((y[100:] - ref[100:]) ** 2)) < 0.005


def test_arquivo_toca_como_o_som_do_pc(tmp_path):
    import wave
    caminho = tmp_path / 'fala.wav'
    with wave.open(str(caminho), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(_som(0.25, 3000))

    async def ouvir():
        fila = asyncio.Queue()
        a = som_do_pc.Arquivo(str(caminho))
        a.abrir(asyncio.get_running_loop(), fila)
        pedacos = [await asyncio.wait_for(fila.get(), 2) for _ in range(4)]
        a.fechar()
        return pedacos

    pedacos = asyncio.run(ouvir())
    assert all(len(p) == 3200 for p in pedacos)
    assert any(pedacos[0]) and not any(pedacos[3])  # o som, depois o silêncio
