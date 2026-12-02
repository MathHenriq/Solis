"""A legenda ao vivo de reunião (02/12/2026): qual caminho põe a tradução na tela
mais cedo e entendendo mais, numa reunião em inglês.

O problema real (IDEIAS.md, princípio 1; o Matheus, 11/11): a reunião com a equipe
de fora do Brasil, "não tô entendendo o que minha chefe tá falando, anota pra mim".

Monta uma reunião de mentira com texto conhecido: 12 falas em inglês, 4 vozes
(americana, britânica, indiana), pausas curtas como numa reunião e um chiado
leve por baixo. Toca no ritmo real (pedaços de 100 ms), como o som do PC chegaria,
e mede em cada caminho:

  - gemini-transcribe: o gemini-3.5-transcribe-live (o texto em inglês aparece
    ENQUANTO a pessoa fala, e o final quando ela pausa) + a tradução de cada
    final pela Groq;
  - gemini-traduz: o gemini-3.5-live-translate-preview (fala em inglês entra, a
    tradução em português sai direto, com o texto dela);
  - groq: a pausa achada aqui (energia), o Whisper turbo da Groq e a tradução
    pela Groq — o caminho que o Solis já tem pra voz.

Pra cada fala: quando a legenda em português dela ficou pronta, contado do fim
da fala (negativo = antes de a pessoa terminar); e o quanto o inglês entendido
bate com o texto (palavras erradas, WER).

    $env:SOLIS_BANCO = <cópia do banco>   (as chaves da Groq e do Gemini)
    python design/medir-legenda.py --pasta <pasta pros áudios> [gemini-transcribe gemini-traduz groq]
"""
import argparse
import array
import asyncio
import io
import json
import math
import random
import re
import sys
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'backend'))
from solis import apis, conexoes, pedido_ao_vivo  # noqa: E402

TAXA = 16000
PEDACO_S = 0.1

FALAS = [  # (voz, texto em inglês, tradução de referência — só pra contar palavras)
    ('en-US-GuyNeural', "Good morning everyone, thanks for joining. Let's start with the quarterly results.",
     'Bom dia a todos, obrigado por participarem. Vamos começar pelos resultados do trimestre.'),
    ('en-GB-SoniaNeural', 'Sure. Revenue grew twelve percent compared to last quarter, mostly driven by the new product line.',
     'Claro. A receita cresceu doze por cento em relação ao trimestre passado, puxada principalmente pela nova linha de produtos.'),
    ('en-IN-PrabhatNeural', "That's great news. What about the delays in the Brazilian supply chain?",
     'Ótima notícia. E os atrasos na cadeia de suprimentos do Brasil?'),
    ('en-US-JennyNeural', "We're still waiting on the customs clearance, so shipments should resume by the end of next week.",
     'Ainda estamos esperando a liberação da alfândega, então os envios devem voltar até o fim da semana que vem.'),
    ('en-US-GuyNeural', 'Matheus, can you send me the updated dashboard before Thursday?',
     'Matheus, você pode me mandar o painel atualizado antes de quinta-feira?'),
    ('en-GB-SoniaNeural', "I'd also like to review the data extraction pipeline, because some fields were missing in the last report.",
     'Também quero revisar o fluxo de extração de dados, porque alguns campos faltaram no último relatório.'),
    ('en-IN-PrabhatNeural', 'The model accuracy dropped from ninety four to eighty seven percent after the migration.',
     'A precisão do modelo caiu de noventa e quatro para oitenta e sete por cento depois da migração.'),
    ('en-US-JennyNeural', "Let's schedule a follow-up meeting on Monday at three p.m. to go over the root cause.",
     'Vamos marcar uma reunião de acompanhamento na segunda às três da tarde pra ver a causa raiz.'),
    ('en-US-GuyNeural', 'One more thing: the budget for the pilot was approved, but we need to keep it under fifty thousand dollars.',
     'Mais uma coisa: o orçamento do piloto foi aprovado, mas precisamos mantê-lo abaixo de cinquenta mil dólares.'),
    ('en-GB-SoniaNeural', "Okay, I'll take the action item to draft the proposal and share it with the team.",
     'Certo, eu fico com a tarefa de escrever a proposta e compartilhar com a equipe.'),
    ('en-IN-PrabhatNeural', 'Does anyone have any other questions, or can we wrap up?',
     'Alguém tem mais alguma pergunta, ou podemos encerrar?'),
    ('en-US-JennyNeural', 'No questions from me. Thanks, everyone, have a great day.',
     'Nenhuma pergunta da minha parte. Obrigada a todos, tenham um ótimo dia.'),
]
PAUSAS = [0.9, 0.7, 1.1, 0.6, 0.45, 0.8, 1.2, 0.6, 0.9, 0.7, 0.5]  # entre as falas, como numa reunião
CHIADO = 120  # amplitude do ruído por baixo (~ -48 dBFS)

TRADUTOR = ('Você traduz legendas de uma reunião de trabalho do inglês para o português do Brasil. '
            'Responda só com a tradução da última fala, natural e fiel, sem aspas, sem comentários.')
MODELO_TRADUTOR = 'openai/gpt-oss-20b'  # o llama-3.3-70b saiu da Groq (404 em 02/12/2026)

# O transcribe-live devolve o texto da sessão inteira, acumulado, e só fecha (final)
# quando o áudio acaba: a frase pronta é a que termina em . ? ! e já tem outra
# começando depois, ou a última, quando o texto para de mudar por PARADO_S.
_FIM_DE_FRASE = re.compile(r'(?<=[.?!])\s*(?=[A-Z"\'])')
PARADO_S = 0.5


# — A reunião de mentira ——————————————————————————————————————————————————————————

async def montar(pasta: Path) -> tuple[bytes, list[tuple[float, float]]]:
    """O áudio inteiro (PCM 16 kHz mono) e o [início, fim] de cada fala, em s."""
    import av
    import edge_tts
    pasta.mkdir(parents=True, exist_ok=True)
    pcm = array.array('h')
    tempos = []
    rnd = random.Random(7)
    pcm.extend([0] * int(0.6 * TAXA))
    for i, (voz, texto, _) in enumerate(FALAS):
        mp3 = pasta / f'fala-{i:02d}.mp3'
        if not mp3.exists():
            await edge_tts.Communicate(texto, voz).save(str(mp3))
        amostras = array.array('h')
        with av.open(str(mp3)) as c:
            reamostrar = av.AudioResampler(format='s16', layout='mono', rate=TAXA)
            for quadro in c.decode(audio=0):
                for q in reamostrar.resample(quadro):
                    amostras.frombytes(bytes(q.planes[0])[:q.samples * 2])
        # tira o silêncio do começo e do fim que a voz já traz
        limiar = 300
        ini = next((k for k, a in enumerate(amostras) if abs(a) > limiar), 0)
        fim = len(amostras) - next((k for k, a in enumerate(reversed(amostras)) if abs(a) > limiar), 0)
        amostras = amostras[ini:fim]
        inicio = len(pcm) / TAXA
        pcm.extend(amostras)
        tempos.append((inicio, len(pcm) / TAXA))
        if i < len(PAUSAS):
            pcm.extend([0] * int(PAUSAS[i] * TAXA))
    pcm.extend([0] * int(2.5 * TAXA))
    for k in range(len(pcm)):
        pcm[k] = max(-32768, min(32767, pcm[k] + int(rnd.gauss(0, CHIADO))))
    with wave.open(str(pasta / 'reuniao.wav'), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(pcm.tobytes())
    return pcm.tobytes(), tempos


async def tocar(pcm: bytes, mandar, t0: float) -> None:
    """Manda o áudio em pedaços de 100 ms no ritmo real."""
    passo = int(PEDACO_S * TAXA) * 2
    for k, i in enumerate(range(0, len(pcm), passo)):
        alvo = t0 + k * PEDACO_S
        espera = alvo - time.monotonic()
        if espera > 0:
            await asyncio.sleep(espera)
        await mandar(pcm[i:i + passo])


# — Comparar o texto ——————————————————————————————————————————————————————————————

_UNIDADES = 'zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen ' \
            'sixteen seventeen eighteen nineteen'.split()
_DEZENAS = 'zero ten twenty thirty forty fifty sixty seventy eighty ninety'.split()


def _por_extenso(n: int) -> str:
    if n < 20:
        return _UNIDADES[n]
    if n < 100:
        return _DEZENAS[n // 10] + ('' if n % 10 == 0 else ' ' + _UNIDADES[n % 10])
    if n < 1000:
        return _UNIDADES[n // 100] + ' hundred' + ('' if n % 100 == 0 else ' ' + _por_extenso(n % 100))
    return _por_extenso(n // 1000) + ' thousand' + ('' if n % 1000 == 0 else ' ' + _por_extenso(n % 1000))


def palavras(texto: str) -> list[str]:
    t = texto.lower().replace('’', "'")
    t = re.sub(r'\$\s?([\d,]+)', lambda m: m.group(1) + ' dollars', t)
    t = t.replace('%', ' percent').replace('p.m.', 'pm').replace('p m', 'pm')
    t = re.sub(r'(\d),(\d{3})', r'\1\2', t)
    t = re.sub(r'\d+', lambda m: _por_extenso(int(m.group())), t)
    t = t.replace('-', ' ')
    return re.findall(r"[a-z']+", t)


def wer(ref: list[str], hip: list[str]) -> float:
    d = list(range(len(hip) + 1))
    for i in range(1, len(ref) + 1):
        ant, d[0] = d[0], i
        for j in range(1, len(hip) + 1):
            ant, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, ant + (ref[i - 1] != hip[j - 1]))
    return d[len(hip)] / max(1, len(ref))


# — A tradução pela Groq ——————————————————————————————————————————————————————————

async def traduzir(texto: str, antes: list[str]) -> tuple[str, float]:
    chave = apis._chave_de('groq')
    t = time.monotonic()
    contexto = '\n'.join(antes[-2:])
    r = await conexoes.cliente('groq').post(
        'https://api.groq.com/openai/v1/chat/completions',
        headers={'Authorization': f'Bearer {chave}'},
        json={'model': MODELO_TRADUTOR, 'temperature': 0, 'max_tokens': 600, 'reasoning_effort': 'low',
              'messages': [
            {'role': 'system', 'content': TRADUTOR},
            {'role': 'user', 'content': (f'Falas anteriores (contexto):\n{contexto}\n\n' if contexto else '')
             + f'Última fala:\n{texto}'}]},
        timeout=10)
    r.raise_for_status()
    return r.json()['choices'][0]['message']['content'].strip(), time.monotonic() - t


# — Os caminhos ———————————————————————————————————————————————————————————————————

async def gemini_transcribe(pcm: bytes) -> dict:
    """Eventos: ('parcial', t, texto) e ('final', t, texto, traducao, t_traduzido)."""
    from google.genai import types
    cfg = types.LiveConnectConfig(
        response_modalities=['TEXT'],
        input_audio_transcription=types.AudioTranscriptionConfig(language_codes=['en-US']),
    )
    eventos, traducoes, prontas = [], [], []
    estado = {'texto': '', 'mudou': 0.0, 'ate': 0}

    def soltar(ate_o_fim: bool, agora: float):
        """As frases prontas do texto acumulado vão pra tradução, uma vez cada.
        Conta pela POSIÇÃO no texto (o que já saiu), não pelo número de frases: o
        Google reescreve o que já disse ("Sure." vira "Sure, revenue grew...")."""
        texto, ate = estado['texto'], estado['ate']
        while 0 < ate < len(texto) and texto[ate - 1].isalnum() and texto[ate].isalnum():
            ate += 1  # caiu no meio de uma palavra reescrita: vai pro fim dela
        resto = texto[ate:]
        cortes = [m.start() for m in _FIM_DE_FRASE.finditer(resto) if m.start() > 0]
        if ate_o_fim and resto.strip():
            cortes.append(len(resto))
        ini = 0
        for c in cortes:
            f = resto[ini:c].strip(' ,;:')
            ini = c
            if f:
                prontas.append(f)
                eventos.append(('final', agora - t0, f))
                traducoes.append(asyncio.ensure_future(traduzir_frase(f, list(prontas[:-1]))))
        estado['ate'] = ate + ini

    async def traduzir_frase(texto: str, antes: list[str]):
        pt, _ = await traduzir(texto, antes)
        eventos.append(('traduzido', time.monotonic() - t0, texto, pt))

    async with pedido_ao_vivo._cliente().aio.live.connect(model='gemini-3.5-transcribe-live', config=cfg) as s:
        t0 = time.monotonic() + 0.2

        async def mandar(b):
            await s.send_realtime_input(audio=types.Blob(data=b, mime_type='audio/pcm;rate=16000'))

        async def ouvir():
            async for msg in s.receive():
                sc = msg.server_content
                if not sc:
                    continue
                agora = time.monotonic()
                novo = None
                if sc.interim_input_transcription and sc.interim_input_transcription.text:
                    novo = sc.interim_input_transcription.text
                if sc.input_transcription and sc.input_transcription.text:
                    novo = sc.input_transcription.text
                if novo is not None:
                    eventos.append(('parcial', agora - t0, novo))
                    if novo.strip() != estado['texto'].strip():
                        estado['texto'], estado['mudou'] = novo, agora
                    soltar(False, agora)

        async def vigiar_parado():
            while True:
                await asyncio.sleep(0.1)
                agora = time.monotonic()
                if estado['texto'] and agora - estado['mudou'] >= PARADO_S \
                        and estado['texto'].rstrip()[-1:] in '.?!':
                    soltar(True, agora)

        tarefas = [asyncio.ensure_future(ouvir()), asyncio.ensure_future(vigiar_parado())]
        await tocar(pcm, mandar, t0)
        await s.send_realtime_input(audio_stream_end=True)
        await asyncio.sleep(4)
        soltar(True, time.monotonic())
        for t in tarefas:
            t.cancel()
        erros = [repr(r) for r in await asyncio.gather(*traducoes, return_exceptions=True) if isinstance(r, Exception)]
    return {'eventos': eventos, 'erros': erros}


async def gemini_traduz(pcm: bytes) -> dict:
    from google.genai import types
    cfg = types.LiveConnectConfig(
        response_modalities=['AUDIO'],
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        translation_config=types.TranslationConfig(target_language_code='pt-BR'),
    )
    eventos = []
    som = {'bytes': 0, 'primeiro': None}
    async with pedido_ao_vivo._cliente().aio.live.connect(model='gemini-3.5-live-translate-preview', config=cfg) as s:
        t0 = time.monotonic() + 0.2

        async def mandar(b):
            await s.send_realtime_input(audio=types.Blob(data=b, mime_type='audio/pcm;rate=16000'))

        async def ouvir():
            async for msg in s.receive():
                sc = msg.server_content
                if not sc:
                    continue
                agora = time.monotonic() - t0
                if sc.input_transcription and sc.input_transcription.text:
                    eventos.append(('ingles', agora, sc.input_transcription.text))
                if sc.output_transcription and sc.output_transcription.text:
                    eventos.append(('portugues', agora, sc.output_transcription.text))
                for p in (sc.model_turn.parts if sc.model_turn else []) or []:
                    if p.inline_data and p.inline_data.data:
                        som['bytes'] += len(p.inline_data.data)
                        som['primeiro'] = som['primeiro'] or agora

        tarefa = asyncio.ensure_future(ouvir())
        await tocar(pcm, mandar, t0)
        await s.send_realtime_input(audio_stream_end=True)
        await asyncio.sleep(6)
        tarefa.cancel()
    return {'eventos': eventos, 'som_s': som['bytes'] / 48000, 'primeiro_som': som['primeiro']}


async def groq(pcm: bytes) -> dict:
    """A pausa achada aqui pela energia (o fim depois de 0,5 s calado), o Whisper
    turbo da Groq e a tradução pela Groq."""
    amostras = array.array('h')
    amostras.frombytes(pcm)
    quadro = 512  # 32 ms
    piso = None
    falando, calado, inicio = False, 0, 0
    segmentos = []  # (início, fim achado) em amostras
    for k in range(0, len(amostras) - quadro, quadro):
        q = amostras[k:k + quadro]
        rms = math.sqrt(sum(a * a for a in q) / quadro)
        if piso is None or (not falando and rms < piso * 1.5):
            piso = rms if piso is None else 0.95 * piso + 0.05 * rms
        voz = rms > max(4 * piso, 400)
        if voz and not falando:
            falando, inicio, calado = True, k, 0
        elif falando:
            calado = 0 if voz else calado + quadro
            if calado >= 0.5 * TAXA:
                segmentos.append((inicio, k + quadro))
                falando = False
    eventos, finais = [], []
    t0 = time.monotonic()
    from solis import ativacao
    for ini, fim in segmentos:
        alvo = t0 + fim / TAXA
        espera = alvo - time.monotonic()
        if espera > 0:
            await asyncio.sleep(espera)
        trecho = array.array('h', amostras[max(0, ini - 3200):fim])
        t = time.monotonic()
        r = await conexoes.cliente('groq').post(
            'https://api.groq.com/openai/v1/audio/transcriptions',
            headers={'Authorization': f'Bearer {apis._chave_de("groq")}'},
            files={'file': ('trecho.wav', ativacao._wav(trecho), 'audio/wav')},
            data={'model': 'whisper-large-v3-turbo', 'language': 'en', 'response_format': 'json', 'temperature': '0'},
            timeout=10)
        r.raise_for_status()
        texto = (r.json().get('text') or '').strip()
        dt_whisper = time.monotonic() - t
        eventos.append(('final', time.monotonic() - t0, texto))
        pt, dt = await traduzir(texto, finais)
        finais.append(texto)
        eventos.append(('traduzido', time.monotonic() - t0, texto, pt))
        eventos.append(('tempos', fim / TAXA, dt_whisper, dt))
    return {'eventos': eventos, 'segmentos': len(segmentos)}


# — O relatório ———————————————————————————————————————————————————————————————————

def _contem(ws: list[str], cauda: list[str]) -> bool:
    n = len(cauda)
    return any(ws[k:k + n] == cauda for k in range(len(ws) - n + 1)) or \
        (n > 2 and _contem(ws, cauda[-2:]))


def mediana(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else float('nan')


def relatorio(nome: str, r: dict, tempos: list[tuple[float, float]]) -> dict:
    ref = [palavras(f[1]) for f in FALAS]
    acum = [sum(len(x) for x in ref[:i + 1]) for i in range(len(ref))]
    ev = r['eventos']
    saida = {'caminho': nome}
    if nome in ('gemini-transcribe', 'groq'):
        finais = [e for e in ev if e[0] == 'final']
        hip = [w for e in finais for w in palavras(e[2])]
        saida['wer'] = round(wer([w for x in ref for w in x], hip), 3)
        # a legenda da fala i fica pronta quando chega a tradução do trecho que tem
        # as últimas palavras dela
        trad = sorted((e for e in ev if e[0] == 'traduzido'), key=lambda e: e[1])
        pronto, faltou = [], 0
        for i, (_, fim) in enumerate(tempos):
            cauda = ref[i][-3:]
            t = next((e[1] for e in trad if e[1] > tempos[i][0] and _contem(palavras(e[2]), cauda)), None)
            if t is None:
                faltou += 1
            else:
                pronto.append(round(t - fim, 2))
        saida['legenda_pt_apos_fim_s'] = pronto
        saida['legenda_pt_mediana_s'] = round(mediana(pronto), 2)
        saida['falas_sem_legenda'] = faltou
        if nome == 'gemini-transcribe':
            # o inglês na tela: o texto acumulado da vez
            primeiro, k = [], 0
            for e in ev:
                if e[0] != 'parcial':
                    continue
                tela = len(palavras(e[2]))
                while k < len(tempos) and tela >= acum[k] - 1:
                    primeiro.append(round(e[1] - tempos[k][1], 2))
                    k += 1
            saida['ingles_na_tela_apos_fim_s'] = primeiro
            saida['ingles_na_tela_mediana_s'] = round(mediana(primeiro), 2)
            comeco = []
            for ini, _ in tempos:
                t = next((e[1] for e in ev if e[0] in ('parcial', 'final') and e[1] > ini), None)
                if t is not None:
                    comeco.append(round(t - ini, 2))
            saida['primeira_palavra_apos_inicio_s'] = round(mediana(comeco), 2)
        saida['textos'] = [(e[2], e[3]) for e in trad]
    else:
        ingles = ''.join(e[2] for e in ev if e[0] == 'ingles')
        pt = [e for e in ev if e[0] == 'portugues']
        saida['wer'] = round(wer([w for x in ref for w in x], palavras(ingles)), 3)
        ref_pt = [len(f[2].split()) for f in FALAS]
        acum_pt = [sum(ref_pt[:i + 1]) for i in range(len(ref_pt))]
        pronto, ditas, k = [], 0, 0
        for e in pt:
            ditas += len(e[2].split())
            while k < len(tempos) and ditas >= 0.85 * acum_pt[k]:
                pronto.append(round(e[1] - tempos[k][1], 2))
                k += 1
        saida['legenda_pt_apos_fim_s'] = pronto
        saida['legenda_pt_mediana_s'] = round(mediana(pronto), 2)
        saida['ingles'] = ingles
        saida['portugues'] = ''.join(e[2] for e in pt)
        saida['som_traduzido_s'] = round(r['som_s'], 1)
    return saida


async def principal():
    sys.stdout.reconfigure(encoding='utf-8')
    p = argparse.ArgumentParser()
    p.add_argument('--pasta', required=True)
    p.add_argument('caminhos', nargs='*', default=['gemini-transcribe', 'gemini-traduz', 'groq'])
    a = p.parse_args()
    pcm, tempos = await montar(Path(a.pasta))
    print(f'reunião: {len(pcm) / 2 / TAXA:.1f} s, {len(FALAS)} falas', flush=True)
    for nome in a.caminhos:
        fn = {'gemini-transcribe': gemini_transcribe, 'gemini-traduz': gemini_traduz, 'groq': groq}[nome]
        try:
            r = await fn(pcm)
        except Exception as e:  # noqa: BLE001
            print(json.dumps({'caminho': nome, 'erro': repr(e)}, ensure_ascii=False), flush=True)
            continue
        (Path(a.pasta) / f'eventos-{nome}.json').write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
        print(json.dumps(relatorio(nome, r, tempos), ensure_ascii=False, indent=1), flush=True)


if __name__ == '__main__':
    asyncio.run(principal())
