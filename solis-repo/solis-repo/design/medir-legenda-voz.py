"""A sua voz na ata (06/12/2026): o microfone ouve ele e, com caixa de som, também
o eco de quem fala na reunião. Mede se o Eco (backend/solis/legenda_voz.py)
deixa passar a voz dele e segura o eco.

Monta uma reunião de mentira: 7 falas de 4 vozes de fora (o som do PC) e 6 dele
(5 em inglês respondendo, uma por cima do fim de outra pessoa, e o "Solis,
desliga a legenda"). O microfone é a voz dele (com um pouco de sala) + o eco do
som do PC passado por uma caixa de notebook (sem grave, um pouco distorcida) e
uma sala (~0,45 s de cauda), atrasado + chiado. Os dois sons chegam aos
pedaços, com o atraso variando como no Windows.

Cenas: fone (sem eco) e caixa com o eco a -20, -10 e 0 dB da voz dele, com o
eco chegando 0,12 s e 0,35 s depois. Pra cada uma, sem o Eco e com ele:
- dele: das falas dele, quantas o detector de voz achou (a do "Solis" conta);
- eco: falas achadas que são quase só eco (viram "Você:" na ata se passarem).

    python design/medir-legenda-voz.py --pasta <pasta pros áudios> [--groq]

Com --groq, a cena mais difícil que passou vai de ponta a ponta: cada fala
achada pelo Whisper da Groq e a ata pela Groq (as tarefas dele e a dos outros).
"""
import argparse
import array
import asyncio
import datetime as dt
import random
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'backend'))
from solis import legenda, legenda_voz  # noqa: E402

TAXA = 16000

FALAS = [  # (quem, voz, texto); 'voce' é ele
    ('pc', 'en-US-GuyNeural', "Good morning everyone, thanks for joining. Let's start with the quarterly results."),
    ('pc', 'en-GB-SoniaNeural', 'Revenue grew twelve percent compared to last quarter, mostly driven by the new product line.'),
    ('voce', 'en-US-ChristopherNeural', "That's good to hear. On my side, the data extraction pipeline is running every night now."),
    ('pc', 'en-IN-PrabhatNeural', 'Great. Matheus, can you send me the updated dashboard before Thursday?'),
    ('voce', 'en-US-ChristopherNeural', "Sure, I'll send you the updated dashboard by Wednesday afternoon."),
    ('pc', 'en-US-JennyNeural', "We're still waiting on the customs clearance, so shipments should resume by the end of next week."),
    ('pc', 'en-GB-SoniaNeural', "Okay, I'll take the action item to draft the proposal and share it with the team."),
    ('voce', 'en-US-ChristopherNeural', 'I can also review the missing fields in the last report tomorrow morning.'),
    ('pc', 'en-US-GuyNeural', "Perfect. Let's schedule a follow-up meeting on Monday at three p.m. to go over everything."),
    ('voce', 'en-US-ChristopherNeural', 'Monday works for me.'),  # por cima do fim da de cima
    ('pc', 'en-IN-PrabhatNeural', 'Does anyone have any other questions, or can we wrap up?'),
    ('voce', 'en-US-ChristopherNeural', 'No questions from me. Thank you all.'),
    ('voce', 'pt-BR-AntonioNeural', 'Solis, desliga a legenda.'),
]
PAUSAS = [0.8, 0.7, 0.9, 0.6, 1.0, 0.7, 0.8, 0.6, -0.9, 0.9, 0.7, 1.5]  # depois de cada fala; negativa: por cima
VOZ_DBFS = -20.0  # a voz dele no microfone
CHIADO_MIC = -58.0
CHIADO_PC = -62.0


def _ler(mp3: Path) -> np.ndarray:
    import av
    amostras = array.array('h')
    with av.open(str(mp3)) as c:
        reamostrar = av.AudioResampler(format='s16', layout='mono', rate=TAXA)
        for quadro in c.decode(audio=0):
            for q in reamostrar.resample(quadro):
                amostras.frombytes(bytes(q.planes[0])[:q.samples * 2])
    x = np.frombuffer(amostras.tobytes(), dtype=np.int16).astype(np.float32) / 32768.0
    alto = np.nonzero(np.abs(x) > 0.01)[0]
    return x[alto[0]:alto[-1] + 1] if len(alto) else x


async def montar(pasta: Path):
    """O som do PC e a voz dele, separados, e onde cada fala está (s)."""
    import edge_tts
    pasta.mkdir(parents=True, exist_ok=True)
    partes = []
    for i, (_, voz, texto) in enumerate(FALAS):
        mp3 = pasta / f'fala-{i:02d}.mp3'
        if not mp3.exists():
            await edge_tts.Communicate(texto, voz).save(str(mp3))
        partes.append(_ler(mp3))
    t = 0.8
    onde = []
    for i, x in enumerate(partes):
        onde.append((t, t + len(x) / TAXA))
        t += len(x) / TAXA + (PAUSAS[i] if i < len(PAUSAS) else 0)
    total = int((max(f for _, f in onde) + 2.5) * TAXA)
    pc, voce = np.zeros(total, np.float32), np.zeros(total, np.float32)
    for (quem, _, _), x, (ini, _) in zip(FALAS, partes, onde):
        k = int(ini * TAXA)
        (pc if quem == 'pc' else voce)[k:k + len(x)] += x
    return pc, voce, onde


def _filtro(x: np.ndarray, baixo: float, alto: float) -> np.ndarray:
    n = 1 << int(np.ceil(np.log2(len(x) + 1)))
    f = np.fft.rfftfreq(n, 1 / TAXA)
    ganho = 1 / np.sqrt(1 + (baixo / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / alto) ** 4)
    return np.fft.irfft(np.fft.rfft(x, n) * ganho, n)[:len(x)].astype(np.float32)


def _convolver(x: np.ndarray, h: np.ndarray) -> np.ndarray:
    n = 1 << int(np.ceil(np.log2(len(x) + len(h))))
    return np.fft.irfft(np.fft.rfft(x, n) * np.fft.rfft(h, n), n)[:len(x)].astype(np.float32)


def _sala(rt60: float, rnd: np.random.Generator, direto: float = 1.0) -> np.ndarray:
    n = int(rt60 * TAXA)
    t = np.arange(n) / TAXA
    h = rnd.normal(0, 1, n) * 10 ** (-3 * t / rt60) * 0.08
    h[:int(0.004 * TAXA)] = 0
    h[0] = direto
    return (h / np.sqrt((h ** 2).sum())).astype(np.float32)


def _rms(x):
    return float(np.sqrt(np.mean(x ** 2)) + 1e-12)


def microfone(pc, voce, eco_db: float | None, atraso_s: float, sobe_db: float = 0.0, semente: int = 3) -> np.ndarray:
    """sobe_db: no meio da reunião, ele aumenta o volume da caixa (o eco sobe isso, em 1 s)."""
    rnd = np.random.default_rng(semente)
    falando = voce[np.abs(voce) > 0.01]
    voz = _convolver(voce, _sala(0.3, rnd, direto=4.0))
    voz *= 10 ** (VOZ_DBFS / 20) / _rms(voz[np.abs(voce) > 0.01] if len(falando) else voz)
    mic = voz + rnd.normal(0, 10 ** (CHIADO_MIC / 20), len(voz)).astype(np.float32)
    if eco_db is not None:
        caixa = _filtro(pc, 220.0, 6500.0)
        caixa = np.tanh(2.5 * caixa / (np.abs(caixa).max() + 1e-9)) * np.abs(caixa).max() / np.tanh(2.5)
        eco = _convolver(caixa, _sala(0.45, rnd, direto=1.5))
        k = int(atraso_s * TAXA)
        eco = np.concatenate([np.zeros(k, np.float32), eco[:len(eco) - k]])
        alvo = 10 ** ((VOZ_DBFS + eco_db) / 20)
        eco *= alvo / _rms(eco[np.abs(np.concatenate([np.zeros(k), pc[:len(pc) - k]])) > 0.01])
        if sobe_db:
            meio = len(eco) // 2
            rampa = np.clip((np.arange(len(eco)) - meio) / TAXA, 0, 1)
            eco *= (10 ** (sobe_db / 20)) ** rampa
        mic = mic + eco
    return mic


def passar(pc: np.ndarray, mic: np.ndarray, com_eco: bool, semente: int = 5):
    """Os dois sons chegando aos pedaços (o do PC de 100 ms, o do microfone de
    64 ms, com atraso variando), pelo Eco, e o detector de voz no que sobra.
    Devolve as falas (s) e o que o Eco deixou do microfone."""
    rnd = random.Random(semente)
    pcm_pc = (np.clip(pc + np.random.default_rng(9).normal(0, 10 ** (CHIADO_PC / 20), len(pc)), -1, 1) * 32767).astype(np.int16)
    pcm_mic = (np.clip(mic, -1, 1) * 32767).astype(np.int16)
    eventos = []  # (chegada, 'pc'|'mic', pedaço)
    t0 = 1000.0
    for k in range(0, len(pcm_pc), 1600):
        eventos.append((t0 + (k + 1600) / TAXA + 0.03 + rnd.random() * 0.12, 'pc', pcm_pc[k:k + 1600].tobytes()))
    for k in range(0, len(pcm_mic), 1024):
        eventos.append((t0 + (k + 1024) / TAXA + 0.01 + rnd.random() * 0.04, 'mic', pcm_mic[k:k + 1024].tobytes()))
    eventos.sort(key=lambda e: e[0])
    eco = legenda_voz.Eco()
    rel_pc, rel_mic = legenda_voz.Relogio(), legenda_voz.Relogio()
    separador = legenda.Separador(legenda._detector())
    mic_buf = np.zeros(0, np.float32)
    mic_n = feito = 0
    saida = []
    falas = []
    for chegada, quem, pedaco in eventos:
        if quem == 'pc':
            rel_pc.chegou(len(pedaco) // 2, chegada)
            eco.som_do_pc(pedaco, rel_pc.base)
        else:
            rel_mic.chegou(len(pedaco) // 2, chegada)
            mic_buf = np.concatenate([mic_buf, np.frombuffer(pedaco, np.int16).astype(np.float32) / 32768.0])
            mic_n += len(pedaco) // 2
        while len(mic_buf) >= legenda_voz.QUADRO:
            hora = rel_mic.hora(feito)
            if com_eco and hora + legenda_voz.Eco.ADIANTADO * legenda_voz.DT + 0.05 > eco.pc_ate():
                break
            x = mic_buf[:legenda_voz.QUADRO]
            mic_buf = mic_buf[legenda_voz.QUADRO:]
            voce = eco.quadro(x, hora) if com_eco else True
            y = x if voce else np.zeros_like(x)
            saida.append(y)
            falas += separador((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
            feito += legenda_voz.QUADRO
    falas += separador.fechar()
    falas = [f for f in falas if f.fim - f.ini >= int(0.25 * TAXA)]
    return [(f.ini / TAXA, f.fim / TAXA, f.visto / TAXA) for f in falas], np.concatenate(saida), eco


def contar(achadas, onde):
    dele = [(i, s) for i, ((quem, _, _), s) in enumerate(zip(FALAS, onde)) if quem == 'voce']
    achou = []
    for i, (a, b) in dele:
        cobre = sum(max(0, min(b, f1) - max(a, f0)) for f0, f1, _ in achadas)
        achou.append(cobre >= 0.5 * (b - a))
    eco = []
    for f0, f1, _ in achadas:
        meu = sum(max(0, min(b, f1) - max(a, f0)) for _, (a, b) in dele)
        if meu < 0.3 * (f1 - f0):
            eco.append((round(f0, 1), round(f1, 1)))
    return sum(achou), len(dele), achou, eco


CENAS = [('fone', None, 0.12, 0.0), ('caixa -20 dB', -20.0, 0.12, 0.0), ('caixa -10 dB', -10.0, 0.12, 0.0),
         ('caixa 0 dB', 0.0, 0.12, 0.0), ('caixa -10 dB, 0,35 s', -10.0, 0.35, 0.0),
         ('caixa 0 dB, 0,35 s', 0.0, 0.35, 0.0), ('caixa -10 dB, +10 no meio', -10.0, 0.12, 10.0)]


async def transcrever(motor, mic, achadas, original):
    """Cada fala achada pela Groq (como o Solis faz), e a segunda rede: a que
    repete o som do PC fica de fora."""
    frases = []
    for f0, f1, visto in achadas:
        pcm = (np.clip(mic[max(0, int((f0 - 0.2) * TAXA)):int(visto * TAXA)], -1, 1) * 32767).astype(np.int16).tobytes()
        t = time.monotonic()
        texto, _, caminho = await motor._transcrever(pcm, contar=False)
        ouvido = ' '.join(x for tt, x in original if f0 - 4 <= tt <= f1 + 6)
        motivo = legenda_voz.SuaVoz._de_fora(texto, ouvido)
        print(f'   {f0:5.1f}-{f1:5.1f} s  {caminho} {time.monotonic() - t:.2f} s  {motivo or "fica"}: {texto}')
        if texto and not motivo:
            frases.append((f1, texto))
        await asyncio.sleep(3.2)  # a Groq grátis: 20 pedidos por minuto
    return frases


async def de_ponta_a_ponta(pc, mic, achadas, sem_eco, onde):
    """A cena com o Eco de ponta a ponta (a ata pela Groq), e as falas que o
    Eco segurou, sem ele, pela segunda rede."""
    motor = legenda.Legenda(lambda e: asyncio.sleep(0), gemini=False)
    original = [(onde[i][1] + 1.0, texto) for i, (quem, _, texto) in enumerate(FALAS) if quem == 'pc']
    print('  sem o Eco, só a segunda rede:')
    await transcrever(motor, mic, sem_eco, original)
    print('  com o Eco:')
    frases = await transcrever(motor, mic, achadas, original)
    ata = {'inicio': dt.datetime(2026, 12, 7, 10, 0), 'privado': False, 'minutos': round(len(pc) / TAXA / 60, 1),
           'original': [(t, x) for t, x in original], 'pt': [], 'voce': frases}
    t = time.monotonic()
    resumo, quem = await legenda._resumir(ata)
    print(f'   ata pela {quem} em {time.monotonic() - t:.1f} s')
    for tarefa in resumo.get('tarefas') or []:
        print(f'     - {tarefa["texto"]} ({tarefa["quem"]}, minha={tarefa["minha"]}, {tarefa["quando"]})')


async def principal():
    p = argparse.ArgumentParser()
    p.add_argument('--pasta', required=True, type=Path)
    p.add_argument('--groq', action='store_true')
    args = p.parse_args()
    pc, voce, onde = await montar(args.pasta)
    print(f'reunião de {len(pc) / TAXA:.0f} s; {sum(q == "voce" for q, _, _ in FALAS)} falas dele')
    dificil = None
    for nome, eco_db, atraso, sobe in CENAS:
        mic = microfone(pc, voce, eco_db, atraso, sobe)
        sem = None
        for com in (False, True):
            t = time.perf_counter()
            achadas, _, eco = passar(pc, mic, com)
            custo = time.perf_counter() - t
            n, total, quais, ecos = contar(achadas, onde)
            extra = f' (atraso achado {eco.atraso * legenda_voz.DT:.2f} s, r={eco.correlacao:.2f})' if com else ''
            print(f'{nome:24s} {"com o Eco" if com else "sem o Eco"}: dele {n}/{total} {quais}  eco {len(ecos)} {ecos}'
                  f'  [{custo / (len(pc) / TAXA) * 1000:.1f} ms de CPU por s]{extra}')
            if not com:
                sem = achadas
            elif not ecos and n >= total - 1:
                dificil = (nome, mic, achadas, sem)
    if args.groq and dificil:
        nome, mic, achadas, sem = dificil
        print(f'\nde ponta a ponta: {nome}')
        await de_ponta_a_ponta(pc, mic, achadas, sem, onde)


if __name__ == '__main__':
    asyncio.run(principal())
