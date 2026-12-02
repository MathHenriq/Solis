"""A legenda ao vivo (solis/legenda.py) e o som do PC (solis/som_do_pc.py): as
partes que não precisam de rede nem do som de verdade. O caminho inteiro (o
Gemini, a reserva da Groq, a ata) foi medido com a reunião de mentira de
design/medir-legenda.py e o vídeo com música, em 4 línguas, de
design/medir-legenda-video.py."""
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


class _DetectorDeMentira:
    """Diz 'fala' nos quadros que começam dentro de `trechos` (em s)."""

    def __init__(self, trechos):
        self.trechos, self.pos = trechos, 0

    def __call__(self, quadros):
        chances = []
        for _ in range(len(quadros)):
            t = self.pos / TAXA
            chances.append(0.9 if any(a <= t < b for a, b in self.trechos) else 0.05)
            self.pos += legenda.Separador.QUADRO
        return np.array(chances)


def test_separador_com_detector_ignora_musica_alta():
    # 6 s de "música" alta o tempo todo; o detector só ouve fala de 2 a 3,5 s
    pcm = _som(6.0, 9000)
    s = legenda.Separador(_DetectorDeMentira([(2.0, 3.5)]))
    falas = []
    for i in range(0, len(pcm), 3200):
        falas += s(pcm[i:i + 3200])
    falas += s.fechar()
    assert len(falas) == 1
    assert abs(falas[0].ini / TAXA - 2.0) < 0.05 and abs(falas[0].fim / TAXA - 3.5) < 0.05


def test_detector_de_voz_aos_pedacos_e_som_que_nao_e_fala():
    d = legenda._detector()
    if d is None:
        return  # sem o faster-whisper: a legenda separa pela energia
    from faster_whisper.vad import get_vad_model
    rnd = np.random.default_rng(1)
    t = np.arange(4 * TAXA) / TAXA
    x = (0.3 * np.sin(2 * math.pi * 440 * t) + 0.05 * rnd.standard_normal(len(t))).astype(np.float32)
    x = x[:len(x) // 512 * 512]
    inteiro = get_vad_model()(x).reshape(-1)
    q = x.reshape(-1, 512)
    aos_pedacos = np.concatenate([d(q[i:i + 6]) for i in range(0, len(q), 6)])
    assert np.abs(aos_pedacos - inteiro).max() < 0.01  # o estado passa de um pedaço pro outro
    assert (aos_pedacos < legenda.Separador.COMECA).mean() > 0.95  # um tom com chiado não é fala


def test_parece_portugues():
    assert legenda._parece_portugues('Se você gostou, deixa o like e se inscreve no canal.')
    assert legenda._parece_portugues('Pessoal, o relatório de vendas já está na pasta compartilhada.')
    assert not legenda._parece_portugues('Lo más importante es la memoria: con ocho gigas ya funciona bien.')
    assert not legenda._parece_portugues('What do you think about it?')
    assert not legenda._parece_portugues('次の動画では、ネットワークの設定を説明します。')
    assert legenda._portugues('portuguese') and legenda._portugues('pt') and not legenda._portugues('spanish')


def test_falta_portugues():
    fala = 'Se você gostou, deixa o like e se inscreve no canal.'
    assert legenda._falta_portugues(fala, '') == 'portugues'  # o Gemini ouviu e não repetiu
    assert legenda._falta_portugues(fala, fala) == 'ok'  # repetiu (o eco)
    en = 'Thanks for watching, and see you next time.'
    assert legenda._falta_portugues(en, 'Obrigado por assistir e até a próxima.') == 'ok'
    assert legenda._falta_portugues(en, '') == 'traduzir'
    assert legenda._falta_portugues('Okay.', '') == 'ok'  # curto demais pra valer


def test_fio_junta_os_pedacos_e_solta_as_frases():
    f = legenda.Fio()
    for pedaco in ['Good morning, everyone. Thanks for', ' joining.', " Let's start with", ' the results.']:
        f.somar(pedaco, 1.0)
    assert [x for _, x in f.frases] == ['Good morning, everyone.', 'Thanks for joining.']
    f.fechar(2.0)
    assert f.frases[-1] == (2.0, "Let's start with the results.")


def test_fio_separa_as_frases_em_japones():
    f = legenda.Fio()
    f.somar('Se inscreve no canal.次の動画では説明します。ありがとう', 1.0)
    f.somar('。 Thanks for watching.', 2.0)
    f.fechar(3.0)
    assert [x for _, x in f.frases] == ['Se inscreve no canal.', '次の動画では説明します。', 'ありがとう。',
                                        'Thanks for watching.']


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
