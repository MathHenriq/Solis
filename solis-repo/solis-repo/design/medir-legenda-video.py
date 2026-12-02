"""A legenda num "vídeo" (02/12/2026): música de fundo o tempo todo (sozinha entre
as falas, mais baixa por baixo delas) e 6 falas em inglês, espanhol, português e
japonês, tocadas no ritmo real pelo motor de verdade (solis.legenda).

Mede: as falas falsas achadas na música, o vigia disparando à toa, quando o
português de cada fala apareceu e o que apareceu, e o caminho usado.

    $env:SOLIS_BANCO = <cópia do banco>   (as chaves da Groq e do Gemini)
    python design/medir-legenda-video.py <pasta pros áudios> [normal|reserva|privado]

normal: o Gemini (e a reserva, se ele travar); reserva: só a Groq; privado: o
cadeado, só o PC."""
import array, asyncio, importlib.util, json, logging, math, random, sys, time, wave
from pathlib import Path
import numpy as np
sys.stdout.reconfigure(encoding='utf-8')
repo = Path(__file__).resolve().parent.parent
pasta, modo = Path(sys.argv[1]), (sys.argv[2] if len(sys.argv) > 2 else 'normal')
sys.path.insert(0, str(repo / 'backend'))
spec = importlib.util.spec_from_file_location('medir', repo / 'design' / 'medir-legenda.py')
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
from solis import legenda
logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(message)s')
TAXA = 16000

FALAS = [  # (voz, texto, o que tem que aparecer em português — palavras-chave)
    ('en-US-GuyNeural', "Welcome back to the channel. Today we're building a home server from old parts.", ['servidor']),
    ('en-US-JennyNeural', 'First, check that the power supply has enough watts for every drive.', ['fonte']),
    ('es-ES-AlvaroNeural', 'Lo más importante es la memoria: con ocho gigas ya funciona bien.', ['memória']),
    ('pt-BR-FranciscaNeural', 'Se você gostou, deixa o like e se inscreve no canal.', ['inscrev']),
    ('ja-JP-NanamiNeural', '次の動画では、ネットワークの設定を説明します。', ['rede']),
    ('en-US-GuyNeural', 'Thanks for watching, and see you next time.', ['obrigad']),
]
# música sozinha antes de cada fala (s); a última é a do fim
MUSICA_ANTES = [4.0, 1.0, 6.0, 1.2, 5.0, 1.0, 4.0]


def musica(n: int, rnd: random.Random) -> np.ndarray:
    """Acordes (Am F C G, 2 s cada) com harmônicos, baixo, bumbo e chimbal, 120 bpm."""
    t = np.arange(n) / TAXA
    acordes = [(220.0, 261.63, 329.63), (174.61, 220.0, 261.63), (261.63, 329.63, 392.0), (196.0, 246.94, 293.66)]
    y = np.zeros(n)
    for k, notas in enumerate(acordes * (n // (8 * TAXA) + 1)):
        a, b = k * 2 * TAXA, min(n, (k + 1) * 2 * TAXA)
        if a >= n:
            break
        tt = t[a:b] - t[a]
        env = np.minimum(1, tt / 0.05) * np.exp(-tt * 0.6)
        for f in notas:
            for h in range(1, 6):
                y[a:b] += env * np.sin(2 * math.pi * f * h * tt) / h / 3
        y[a:b] += 0.8 * env * np.sin(2 * math.pi * notas[0] / 2 * tt)
    batida = int(0.5 * TAXA)
    for i in range(0, n, batida):
        L = min(n - i, int(0.15 * TAXA))
        tt = np.arange(L) / TAXA
        y[i:i + L] += 1.5 * np.sin(2 * math.pi * 55 * tt) * np.exp(-tt * 25)
        j = i + batida // 2
        L = min(max(0, n - j), int(0.05 * TAXA))
        ruido = np.array([rnd.gauss(0, 1) for _ in range(L)])
        y[j:j + L] += 0.3 * np.diff(np.concatenate([[0], ruido])) * np.exp(-np.arange(L) / TAXA * 60)
    return y / np.sqrt(np.mean(y ** 2))


async def montar() -> tuple[bytes, list[tuple[float, float]]]:
    import av, edge_tts
    pasta.mkdir(parents=True, exist_ok=True)
    falas = []
    for i, (voz, texto, _) in enumerate(FALAS):
        mp3 = pasta / f'video-{i:02d}.mp3'
        if not mp3.exists():
            await edge_tts.Communicate(texto, voz).save(str(mp3))
        amostras = array.array('h')
        with av.open(str(mp3)) as c:
            r = av.AudioResampler(format='s16', layout='mono', rate=TAXA)
            for q in c.decode(audio=0):
                for o in r.resample(q):
                    amostras.frombytes(bytes(o.planes[0])[:o.samples * 2])
        a = np.array(amostras, dtype=np.float64)
        nz = np.nonzero(np.abs(a) > 300)[0]
        falas.append(a[nz[0]:nz[-1]])
    fala = []
    tempos = []
    pos = 0
    for i, f in enumerate(falas):
        pos += int(MUSICA_ANTES[i] * TAXA)
        tempos.append((pos / TAXA, (pos + len(f)) / TAXA))
        fala.append((pos, f))
        pos += len(f)
    pos += int(MUSICA_ANTES[-1] * TAXA)
    voz = np.zeros(pos)
    debaixo = np.zeros(pos, dtype=bool)
    for p, f in fala:
        voz[p:p + len(f)] += f
        debaixo[max(0, p - 4000):p + len(f) + 4000] = True
    rms_fala = np.sqrt(np.mean(np.concatenate([f for _, f in fala]) ** 2))
    mus = musica(pos, random.Random(3))
    # sozinha, a música vem ~4 dB abaixo da fala; por baixo dela, ~14 dB abaixo
    nivel = np.where(debaixo, 10 ** (-14 / 20), 10 ** (-4 / 20)) * rms_fala
    nivel = np.convolve(nivel, np.ones(1600) / 1600, mode='same')
    y = np.clip(voz + mus * nivel, -32768, 32767).astype(np.int16)
    with wave.open(str(pasta / 'video.wav'), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(TAXA); w.writeframes(y.tobytes())
    return y.tobytes(), tempos


async def principal():
    pcm, tempos = await montar()
    eventos = []
    t0 = None
    async def mandar(e):
        eventos.append((time.monotonic() - t0, e))
    motor = legenda.Legenda(mandar, privado=(modo == 'privado'), gemini=False if modo == 'reserva' else None)
    falas_achadas = []
    original = motor._fala
    def anotar(f):
        falas_achadas.append(f)
        original(f)
    motor._fala = anotar
    async def fonte():
        for k, i in enumerate(range(0, len(pcm), 3200)):
            espera = t0 + k * 0.1 - time.monotonic()
            if espera > 0:
                await asyncio.sleep(espera)
            yield pcm[i:i + 3200]
    t0 = time.monotonic()
    uso = await motor.rodar(fonte())
    print('\n== as falas de verdade ==')
    for (ini, fim), (voz, texto, _) in zip(tempos, FALAS):
        print(f'{ini:5.1f}–{fim:5.1f}s  {voz[:5]}  {texto}')
    print('\n== as falas que o separador achou ==')
    falsas = 0
    for f in falas_achadas:
        a, b = f.ini / TAXA, f.fim / TAXA
        cobre = any(min(b, fim) - max(a, ini) > 0.2 for ini, fim in tempos)
        falsas += not cobre
        print(f'{a:5.1f}–{b:5.1f}s  {"" if cobre else "<- só música"}')
    print(f'falas falsas (só música): {falsas} de {len(falas_achadas)}')
    print('\n== o português, frase a frase ==')
    pt = motor.pt
    for t, f in pt.frases:
        print(f'{t - t0:6.1f}s  {f}')
    print('\n== cada fala: quando o português dela apareceu (s depois do fim) ==')
    texto_pt = ' '.join(f for _, f in pt.frases).lower()
    for (ini, fim), (voz, texto, chaves) in zip(tempos, FALAS):
        quando = next((t for t, e in eventos if e['tipo'] == 'legenda'
                       and all(c in e['pt'].lower() for c in chaves)), None)
        print(f'{voz[:5]}  {"—" if quando is None else f"{quando - fim:+.1f}"}  '
              f'{"ok" if all(c in texto_pt for c in chaves) else "FALTOU " + str(chaves)}')
    print('\ncaminhos:', {e.get('caminho') for _, e in eventos if e['tipo'] == 'legenda'})
    print('avisos:', [e['texto'] for _, e in eventos if e['tipo'] == 'aviso'])
    print('uso:', uso)
    (pasta / f'video-{modo}.json').write_text(json.dumps(eventos, ensure_ascii=False), encoding='utf-8')

asyncio.run(principal())
