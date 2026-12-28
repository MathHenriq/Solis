"""A legenda ao vivo (02/12/2026): o que toca no PC (uma reunião no Teams, no
Meet, no Discord, um vídeo, uma aula, um jogo) aparece em português enquanto
a pessoa ainda fala, traduzido de qualquer língua; o que já é português vira
legenda como foi dito. O som vem do PC (som_do_pc.py); a tela recebe a legenda
por evento.

Os caminhos, medidos em 02/12/2026 com uma reunião de mentira de 70 s em
inglês, 4 vozes (design/medir-legenda.py), e um vídeo com música de fundo e
falas em inglês, espanhol, português e japonês:
- principal: o tradutor ao vivo do Gemini (gemini-3.5-live-translate-preview),
  grátis por ora: a melhor tradução, português na tela ~2 s depois do fim de
  cada fala, aos pedaços enquanto ela ainda corre; 1,2% de erro no inglês.
  Ele acha a língua sozinho; o português ele só repete com o eco ligado;
- reserva: a Groq (Whisper turbo + gpt-oss-20b), 1,4 s, mas a faixa grátis
  não aguenta uma reunião inteira (20 pedidos por minuto, 2 h de áudio por
  dia): entra quando o Gemini cai ou atrasa;
- cadeado (privado): tudo no PC, o Whisper turbo da GPU e a tradução pelo
  modelo do Ollama; nada sai do computador.

O vigia: as falas são separadas aqui pelo detector de voz (o Silero que vem
com o faster-whisper; o fim é 0,5 s sem voz): música e barulho de jogo não são
fala. Se uma fala acabou há ATRASO_S e o Gemini não disse nada dela, ele
travou (numa das três medições ele chegou a atrasar 16 s): a fala e as
seguintes vão pela reserva, e a sessão do Gemini recomeça.

Eventos pra tela: {"tipo": "pronta", "caminho"}, {"tipo": "legenda", "pt",
"original", "caminho"} (o fim do texto, o que cabe em duas linhas; o original
na língua que foi dita), {"tipo": "aviso", "texto"} e, no fim, {"tipo": "fim",
...} com o uso.

O que ELE diz (o microfone) não vira legenda: vai só pra ata, marcado "Você:"
(legenda_voz.py, 06/12/2026)."""
from __future__ import annotations

import array
import asyncio
import contextlib
import io
import logging
import os
import re
import time
import wave
from collections import deque
from dataclasses import dataclass
from typing import AsyncIterator, Awaitable, Callable

from . import consumo

log = logging.getLogger('solis.legenda')

TAXA = 16000
MODELO_GEMINI = 'gemini-3.5-live-translate-preview'
MODELO_WHISPER = 'whisper-large-v3-turbo'
MODELO_TRADUTOR = 'openai/gpt-oss-20b'  # o llama-3.3-70b saiu da Groq (404 em 02/12/2026)
URL_GROQ = 'https://api.groq.com/openai/v1'
PARA = 'pt-BR'

ATRASO_S = 5.0  # o Gemini calado esse tempo depois do fim de uma fala: travou
CONFERIR_S = 2.0  # depois do fim de uma fala que ele ouviu: o português dela já saiu? (saía até +1,7 s)
RENOVAR_S = 9 * 60  # a sessão do Gemini vive ~10 min: troca antes, num silêncio...
RENOVAR_JA_S = 9.6 * 60  # ...ou já, se a fala não para
VOLTAR_S = (5.0, 30.0, 60.0)  # o Gemini caiu: tentar de novo depois disso
MOSTRAR = 170  # caracteres na legenda (~2 linhas)
GUARDAR_S = 60  # o áudio recente guardado, pra reserva transcrever a fala
CONTEXTO = 2  # falas anteriores que vão junto pra tradução

TRADUTOR = ('Você traduz legendas (de uma reunião, um vídeo, uma aula) para o português do Brasil, '
            'de qualquer língua. Responda só com a tradução da última fala, natural e fiel, sem aspas, '
            'sem comentários. Se ela já estiver em português, repita como está, só corrigindo erro óbvio '
            'de reconhecimento (uma palavra que saiu em espanhol, por exemplo).')

Mandar = Callable[[dict], Awaitable[None]]


# — As falas, pelo detector de voz ——————————————————————————————————————————————————

@dataclass
class Fala:
    ini: int  # amostras desde o começo
    fim: int  # onde a fala acabou (sem o silêncio que fechou ela)
    visto: int  # onde o fim foi percebido


class DetectorDeVoz:
    """A chance de cada quadro de 512 amostras ser fala: o Silero que vem com o
    faster-whisper, na CPU, aos pedaços (o estado passa de um pedaço pro outro;
    conferido: dá o mesmo que o arquivo inteiro). ~0,4 ms a cada 100 ms de som.
    Música, barulho de jogo e teclado não são fala; pra energia, eram."""

    CONTEXTO = 64

    def __init__(self):
        import numpy as np
        from faster_whisper.vad import get_vad_model
        self.sessao = get_vad_model().session
        self.h = np.zeros((1, 1, 128), dtype=np.float32)
        self.c = np.zeros((1, 1, 128), dtype=np.float32)
        self.contexto = np.zeros(self.CONTEXTO, dtype=np.float32)

    def __call__(self, quadros):
        """quadros: (n, 512) em float32 de -1 a 1. Devolve n chances, de 0 a 1."""
        import numpy as np
        antes = np.concatenate([self.contexto[None, :], quadros[:-1, -self.CONTEXTO:]], 0)
        saida, self.h, self.c = self.sessao.run(
            None, {'input': np.concatenate([antes, quadros], 1), 'h': self.h, 'c': self.c})
        self.contexto = quadros[-1, -self.CONTEXTO:].copy()
        return saida.reshape(-1)


def _detector() -> DetectorDeVoz | None:
    try:
        return DetectorDeVoz()
    except Exception as e:  # noqa: BLE001 — sem o faster-whisper ou o onnxruntime: fica a energia
        log.warning('legenda: sem o detector de voz (%s); separando as falas pela energia', type(e).__name__)
        return None


class Separador:
    """Uma fala começa quando o detector de voz passa de COMECA (sem detector,
    quando a energia passa de 4x o piso de ruído e de ~-38 dBFS) e acaba depois
    de 0,5 s sem voz. Fala comprida demais (uma pessoa que não para, ou duas
    falas com menos de 0,5 s entre elas) é cortada no primeiro respiro de 0,2 s
    depois de LONGA, ou em MAX. (Cortar no primeiro quadro quieto partia a frase
    no meio de uma palavra: "in the last | report" virou "in the last month" no
    Whisper, no teste de 02/12/2026.)"""

    QUADRO = 512  # 32 ms
    CALADO = int(0.5 * TAXA)
    RESPIRO = int(0.2 * TAXA)
    LONGA = int(8 * TAXA)
    MAX = int(14 * TAXA)
    COMECA, SEGUE = 0.5, 0.35  # os limiares do próprio faster-whisper

    def __init__(self, detector: DetectorDeVoz | None = None):
        self.detector = detector
        self.piso: float | None = None
        self.falando = False
        self.inicio = 0
        self.ultima_voz = 0
        self.pos = 0
        self.resto = b''

    def __call__(self, pcm: bytes) -> list[Fala]:
        import numpy as np
        dados = self.resto + pcm
        n = len(dados) // (2 * self.QUADRO)
        self.resto = dados[n * 2 * self.QUADRO:]
        if not n:
            return []
        x = np.frombuffer(dados[:n * 2 * self.QUADRO], dtype=np.int16).astype(np.float32).reshape(n, self.QUADRO)
        chances = self.detector(x / 32768.0) if self.detector else None
        falas = []
        for i, r in enumerate(np.sqrt((x * x).mean(axis=1))):
            k = self.pos
            self.pos += self.QUADRO
            if chances is not None:
                voz = chances[i] >= (self.SEGUE if self.falando else self.COMECA)
            else:
                if self.piso is None or (not self.falando and r < self.piso * 1.5):
                    self.piso = float(r) if self.piso is None else 0.95 * self.piso + 0.05 * float(r)
                voz = r > max(4 * self.piso, 400)
            if voz:
                self.ultima_voz = self.pos
            if voz and not self.falando:
                self.falando, self.inicio = True, k
            elif self.falando:
                dura = self.pos - self.inicio
                if self.pos - self.ultima_voz >= self.CALADO:
                    falas.append(Fala(self.inicio, self.ultima_voz, self.pos))
                    self.falando = False
                elif dura >= self.MAX or (dura >= self.LONGA and self.pos - self.ultima_voz >= self.RESPIRO):
                    falas.append(Fala(self.inicio, self.ultima_voz if not voz else self.pos, self.pos))
                    self.inicio = self.pos
        return falas

    def fechar(self) -> list[Fala]:
        if self.falando:
            self.falando = False
            return [Fala(self.inicio, self.ultima_voz, self.pos)]
        return []


# — O texto que vai chegando ——————————————————————————————————————————————————————

# O fim de uma frase: o ponto e um espaço; o "。" do japonês e do chinês, sem
# espaço; e o ponto colado numa frase em japonês ("canal.次の動画では").
_FIM_DE_FRASE = re.compile(r'(?<=[.?!…])\s+(?=\S)|(?<=[。！？])\s*(?=\S)|(?<=[.?!…])(?=[぀-鿿가-힯])')
_PONTOS = '.?!…。！？'


class Fio:
    """O texto de uma língua, como vai chegando (aos pedaços, do Gemini, ou uma
    fala inteira, da reserva): o fim dele vai pra tela, e as frases prontas, com
    a hora, pra ata."""

    def __init__(self):
        self.texto = ''
        self.ate = 0  # até onde já virou frase
        self.frases: list[tuple[float, str]] = []
        self.inteira = False  # o último que entrou foi uma fala inteira (da reserva)

    def somar(self, pedaco: str, quando: float, fala_inteira: bool = False) -> None:
        if (fala_inteira or self.inteira) and self.texto and not self.texto[-1].isspace():
            pedaco = ' ' + pedaco.lstrip()
        self.inteira = fala_inteira
        self.texto += pedaco
        resto = self.texto[self.ate:]
        cortes = [m.start() for m in _FIM_DE_FRASE.finditer(resto)]
        if fala_inteira:
            cortes.append(len(resto))
        ini = 0
        for c in cortes:
            frase = resto[ini:c].strip()
            ini = c
            if frase:
                self.frases.append((quando, frase))
        self.ate += ini

    def fechar(self, quando: float) -> None:
        frase = self.texto[self.ate:].strip()
        if frase:
            self.frases.append((quando, frase))
        self.ate = len(self.texto)

    def tela(self) -> str:
        """O fim do texto que cabe na legenda: começa numa frase quando dá (sem
        perder muito), senão numa palavra."""
        t = ' '.join(self.texto.split())
        if len(t) <= MOSTRAR:
            return t
        janela = t[-MOSTRAR:]
        m = _FIM_DE_FRASE.search(janela)
        if m and len(janela) - m.end() >= MOSTRAR * 0.45:
            return janela[m.end():]
        i = janela.find(' ')
        return janela[i + 1:] if i >= 0 else janela

    def terminou(self) -> bool:
        return not self.texto.strip() or self.texto.rstrip()[-1] in _PONTOS

    def cortar(self) -> None:
        """A frase em curso parou no meio (o Gemini travou): fecha com '…'."""
        if not self.terminou():
            self.texto = self.texto.rstrip() + '…'
            self.inteira = True

    def ultimas(self, n: int) -> list[str]:
        return [f for _, f in self.frases[-n:]]


def _wav(pcm: bytes) -> bytes:
    saida = io.BytesIO()
    with wave.open(saida, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(pcm)
    return saida.getvalue()


# — A legenda —————————————————————————————————————————————————————————————————————

class Legenda:
    """`await rodar(fonte)`: a fonte é o som (PCM 16 kHz mono, em pedaços), em
    tempo real; acaba quando a fonte acaba. `mandar` leva os eventos pra tela."""

    def __init__(self, mandar: Mandar, privado: bool = False, gemini: bool | None = None):
        self.mandar = mandar
        self.privado = privado
        from . import apis
        self.com_gemini = (not privado) and (apis._chave_de('gemini') is not None if gemini is None else gemini)
        self.original, self.pt = Fio(), Fio()  # o que foi dito (na língua que for) e o português
        self.separador = Separador(_detector())
        self.t0 = 0.0
        self.recebido = 0  # amostras
        self.audio = array.array('h')  # o áudio recente (GUARDAR_S), pra reserva
        self.audio_de = 0  # a amostra onde self.audio começa
        self.pendentes: deque[Fala] = deque()  # falas que o Gemini tem que dizer
        self.conferir: deque[Fala] = deque()  # falas que ele ouviu: saiu o português?
        # Os pedaços do Gemini com a hora em que chegaram (o último minuto), pra conferir.
        self.chegou_dito: deque[tuple[float, str]] = deque()
        self.chegou_pt: deque[tuple[float, str]] = deque()
        # Uma fala (a reserva transcreve e traduz) ou um texto (o Gemini ouviu e não traduziu).
        self.fila_reserva: asyncio.Queue[Fala | str] = asyncio.Queue()
        self.fila_gemini: asyncio.Queue[bytes] = asyncio.Queue()
        self.gemini = 'fora'  # 'conectando', 'aberto' ou 'fora' (caiu, esperando pra tentar de novo)
        self.gemini_desde = 0  # a amostra desde a qual a sessão atual ouviu tudo
        self.ultima_dito = 0.0  # quando o Gemini mandou o texto do que ouviu pela última vez
        self.ultima_gemini = 0.0
        self.go_away = False
        self.tarefa_gemini: asyncio.Task | None = None
        self.quedas = 0
        self.groq_fora_ate = 0.0
        self.uso = {'gemini_s': 0.0, 'groq_falas': 0, 'local_falas': 0, 'reinicios': 0}
        self.caminho = 'local' if privado else ('gemini' if self.com_gemini else 'groq')
        self.avisado: set[str] = set()
        self.reinicios: deque[float] = deque(maxlen=3)
        self.esperar_silencio = False  # a sessão nova só ouve a partir do próximo silêncio
        self.coberta: Fala | None = None  # a última fala que o Gemini disse
        self.fonte_acabou = False
        self._na_reserva = False

    # — o relógio: amostras ↔ monotonic (a fonte é em tempo real)
    def _hora(self, amostra: int) -> float:
        return self.t0 + amostra / TAXA

    async def rodar(self, fonte: AsyncIterator[bytes]) -> dict:
        self.t0 = time.monotonic()
        tarefas = [asyncio.create_task(self._reserva()), asyncio.create_task(self._vigiar())]
        if self.com_gemini:
            self._abrir_gemini(0)
        aquecendo = self.privado and self._aquecer_local()
        await self._mandar({'tipo': 'pronta', 'caminho': self.caminho, 'privado': self.privado})
        try:
            async for pcm in fonte:
                self._receber(pcm)
            for f in self.separador.fechar():
                self._fala(f)
            self.fonte_acabou = True
            await self._esvaziar()
        finally:
            for t in tarefas + ([self.tarefa_gemini] if self.tarefa_gemini else []):
                t.cancel()
            for t in tarefas + ([self.tarefa_gemini] if self.tarefa_gemini else []):
                with contextlib.suppress(BaseException):
                    await t
            if aquecendo:
                from . import voz
                voz.soltar()
            agora = time.monotonic()
            self.original.fechar(agora)
            self.pt.fechar(agora)
        return self.resumo_do_uso()

    def _aquecer_local(self) -> bool:
        """No cadeado, o Whisper do PC carrega já, antes da primeira fala (medido:
        sem isso a primeira legenda levou 9,1 s; as outras, 0,9 s), e fica na
        memória até a legenda desligar."""
        from . import voz
        if not voz.disponivel():
            return False
        voz.segurar()

        async def aquecer():
            with contextlib.suppress(Exception):
                await asyncio.to_thread(voz.aquecer)
        self.aquecimento = asyncio.create_task(aquecer())
        return True

    def resumo_do_uso(self) -> dict:
        return {'minutos': round(self.recebido / TAXA / 60, 1), **self.uso,
                'gemini_s': round(self.uso['gemini_s'], 1)}

    def _receber(self, pcm: bytes) -> None:
        self.recebido += len(pcm) // 2
        self.audio.frombytes(pcm)
        sobra = len(self.audio) - GUARDAR_S * TAXA
        if sobra > TAXA * 5:
            del self.audio[:sobra]
            self.audio_de += sobra
        falas = self.separador(pcm)
        if self.gemini != 'fora':
            if self.esperar_silencio and not self.separador.falando:
                # A sessão nova começa num silêncio: ouvir só o fim de uma fala
                # (que a reserva já leva inteira) repetia o pedaço na legenda.
                self.esperar_silencio = False
                self.gemini_desde = self.recebido
            if not self.esperar_silencio:
                self.fila_gemini.put_nowait(pcm)
        for f in falas:
            self._fala(f)

    def _fala(self, f: Fala) -> None:
        if f.fim - f.ini < int(0.25 * TAXA):
            return  # um estalo, não uma fala
        if self.com_gemini and self.gemini != 'fora' and f.ini >= self.gemini_desde:
            self.pendentes.append(f)
        else:
            self.fila_reserva.put_nowait(f)

    async def _esvaziar(self) -> None:
        """A fonte acabou: espera o Gemini terminar de dizer (ou travar) e a
        reserva dar conta do que ficou."""
        limite = time.monotonic() + ATRASO_S + 6
        while time.monotonic() < limite:
            agora = time.monotonic()
            gemini_quieto = not self.pendentes and not self.conferir and agora - self.ultima_gemini > 2.0
            if gemini_quieto and self.fila_reserva.empty() and not self._na_reserva:
                return
            await asyncio.sleep(0.2)

    async def _mandar(self, evento: dict) -> None:
        try:
            await self.mandar(evento)
        except Exception as e:  # noqa: BLE001 — a tela fechou; a legenda segue até a fonte acabar
            log.debug('legenda: a tela não recebeu (%s)', e)

    async def _mostrar(self, caminho: str) -> None:
        if caminho != self.caminho:
            self.caminho = caminho
        await self._mandar({'tipo': 'legenda', 'pt': self.pt.tela(), 'original': self.original.tela(), 'caminho': caminho})

    async def _avisar(self, chave: str, texto: str) -> None:
        if chave in self.avisado:
            return
        self.avisado.add(chave)
        log.info('legenda: %s', texto)
        await self._mandar({'tipo': 'aviso', 'texto': texto})

    # — o vigia: o Gemini travou?
    async def _vigiar(self) -> None:
        while True:
            await asyncio.sleep(0.25)
            agora = time.monotonic()
            while self.conferir and agora >= self._hora(self.conferir[0].fim) + CONFERIR_S:
                await self._conferir(self.conferir.popleft())
            while self.pendentes:
                f = self.pendentes[0]
                fala_s = (f.fim - f.ini) / TAXA
                # Disse algo dela: o texto dela chega ~0,5 s depois de dito.
                limiar = self._hora(f.ini) + min(max(fala_s - 0.2, 0.8), 1.5)
                if self.ultima_dito >= limiar:
                    self.coberta = self.pendentes.popleft()
                    self.conferir.append(self.coberta)
                    continue
                if agora - self._hora(f.visto) > ATRASO_S:
                    log.info('legenda: o Gemini não disse a fala de %.1f s (%.1f s depois); indo pela reserva',
                             f.ini / TAXA, agora - self._hora(f.fim))
                    # A fala de antes ficou pela metade (o português parou sem
                    # ponto final)? Ela vai de novo, inteira, pela reserva.
                    if self.coberta and not self.pt.terminou():
                        with contextlib.suppress(ValueError):
                            self.conferir.remove(self.coberta)  # a reserva leva ela inteira
                        self.fila_reserva.put_nowait(self.coberta)
                        self.original.cortar()
                        self.pt.cortar()
                    self.coberta = None
                    while self.pendentes:
                        self.fila_reserva.put_nowait(self.pendentes.popleft())
                    self.uso['reinicios'] += 1
                    self.reinicios.append(agora)
                    await self._avisar('atraso', 'O Gemini atrasou; a legenda segue pela reserva enquanto ele volta.')
                    # Travando toda hora: descansa um minuto, e a reserva segue.
                    de_novo = len(self.reinicios) == 3 and agora - self.reinicios[0] < 120
                    self._abrir_gemini(self.recebido, espera=60.0 if de_novo else 0.0)
                break

    async def _conferir(self, f: Fala) -> None:
        """O Gemini ouviu a fala: saiu o português dela? Com música de fundo ele
        não repetiu a fala que já era em português, nem com o eco (teste de
        02/12/2026: ouviu certinho e não disse), e pode pular uma."""
        # O que chega logo no começo ainda é o fim da fala de antes (o português
        # dela chegou até 0,7 s depois de esta começar, no teste).
        ate = self._hora(f.fim) + CONFERIR_S
        dito = ''.join(x for t, x in self.chegou_dito if self._hora(f.ini) + 0.3 <= t <= ate).strip()
        pt = ''.join(x for t, x in self.chegou_pt if self._hora(f.ini) + 1.0 <= t <= ate).strip()
        falta = _falta_portugues(dito, pt)
        if falta == 'portugues':
            log.info('legenda: a fala de %.1f s já era em português e o Gemini não repetiu; vai como foi dita',
                     f.ini / TAXA)
            self.pt.somar(dito, time.monotonic(), fala_inteira=True)
            await self._mostrar('gemini')
        elif falta == 'traduzir':
            log.info('legenda: o Gemini ouviu a fala de %.1f s e não traduziu; a reserva traduz', f.ini / TAXA)
            self.fila_reserva.put_nowait(dito)

    # — o Gemini
    def _abrir_gemini(self, desde: int, espera: float = 0.0) -> None:
        if self.tarefa_gemini and not self.tarefa_gemini.done():
            self.tarefa_gemini.cancel()
        while not self.fila_gemini.empty():
            self.fila_gemini.get_nowait()
        self.gemini_desde = desde
        self.esperar_silencio = self.separador.falando
        self.gemini = 'fora' if espera else 'conectando'
        self.tarefa_gemini = asyncio.create_task(self._gemini(espera))

    async def _gemini(self, espera: float) -> None:
        from google.genai import types

        from . import pedido_ao_vivo
        if espera:
            await asyncio.sleep(espera)
            self.gemini_desde = self.recebido
            self.esperar_silencio = self.separador.falando
            self.gemini = 'conectando'
        cfg = types.LiveConnectConfig(
            response_modalities=['AUDIO'],
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
            # O eco: o que já é dito em português ele repete. Sem ele, a fala em
            # português de um vídeo sumia da legenda (teste de 02/12/2026); com ele,
            # sai como foi dita, e as outras línguas seguem traduzidas.
            translation_config=types.TranslationConfig(target_language_code=PARA, echo_target_language=True),
        )
        while True:
            try:
                async with pedido_ao_vivo._cliente().aio.live.connect(model=MODELO_GEMINI, config=cfg) as s:
                    self.gemini = 'aberto'
                    self.go_away = False
                    fechou = False
                    aberta = time.monotonic()
                    ouvir = asyncio.create_task(self._ouvir_gemini(s))
                    try:
                        while True:
                            try:
                                pcm = await asyncio.wait_for(self.fila_gemini.get(), 0.25)
                            except asyncio.TimeoutError:
                                pcm = None
                            if pcm:
                                await s.send_realtime_input(audio=types.Blob(data=pcm, mime_type=f'audio/pcm;rate={TAXA}'))
                                self.uso['gemini_s'] += len(pcm) / 2 / TAXA
                            elif self.fonte_acabou and not fechou:
                                fechou = True  # o som acabou: o Gemini diz o que falta
                                await s.send_realtime_input(audio_stream_end=True)
                            if ouvir.done():
                                ouvir.result()
                                raise ConnectionError('a sessão do Gemini fechou')
                            vida = time.monotonic() - aberta
                            calado = not self.separador.falando and time.monotonic() - self.ultima_gemini > 1.5
                            if (vida > RENOVAR_S and calado) or vida > RENOVAR_JA_S or self.go_away:
                                log.info('legenda: renovando a sessão do Gemini (%.0f s)', vida)
                                break
                    finally:
                        ouvir.cancel()
                        with contextlib.suppress(BaseException):
                            await ouvir
                self.quedas = 0
                self.gemini = 'conectando'
                # A fila guarda o som durante a troca: a sessão nova ouve tudo.
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 — sem rede, cota, recusa: a reserva segue
                self.gemini = 'fora'
                espera = VOLTAR_S[min(self.quedas, len(VOLTAR_S) - 1)]
                self.quedas += 1
                log.warning('legenda: o Gemini caiu (%s); de novo em %.0f s', f'{type(e).__name__}: {e}'[:200], espera)
                while self.pendentes:
                    self.fila_reserva.put_nowait(self.pendentes.popleft())
                await self._avisar('caiu', 'O tradutor do Gemini não respondeu; a legenda segue pela reserva.')
                await asyncio.sleep(espera)
                while not self.fila_gemini.empty():
                    self.fila_gemini.get_nowait()
                self.gemini_desde = self.recebido
                self.esperar_silencio = self.separador.falando
                self.gemini = 'conectando'

    async def _ouvir_gemini(self, s) -> None:
        while True:
            alguma = False
            async for msg in s.receive():
                alguma = True
                if getattr(msg, 'go_away', None):
                    self.go_away = True
                sc = msg.server_content
                if not sc:
                    continue
                agora = time.monotonic()
                mudou = False
                if sc.input_transcription and sc.input_transcription.text:
                    self.original.somar(sc.input_transcription.text, agora)
                    self.ultima_dito = self.ultima_gemini = agora
                    _anotar(self.chegou_dito, agora, sc.input_transcription.text)
                    mudou = True
                if sc.output_transcription and sc.output_transcription.text:
                    self.pt.somar(sc.output_transcription.text, agora)
                    self.ultima_gemini = agora
                    _anotar(self.chegou_pt, agora, sc.output_transcription.text)
                    mudou = True
                if mudou:
                    await self._mostrar('gemini')
            if not alguma:
                return  # a sessão fechou

    # — a reserva (a Groq) e o cadeado (o PC)
    async def _reserva(self) -> None:
        while True:
            f = await self.fila_reserva.get()
            self._na_reserva = True
            try:
                if isinstance(f, str):
                    # O texto que o Gemini ouviu e não traduziu: só falta a tradução.
                    pt = await self._traduzir(f, self.original.ultimas(CONTEXTO))
                    if pt:
                        self.pt.somar(pt, time.monotonic(), fala_inteira=True)
                        await self._mostrar('groq' if self._groq_pode() else 'local')
                    continue
                ini = max(f.ini - int(0.2 * TAXA), self.audio_de) - self.audio_de
                fim = max(ini, f.visto - self.audio_de)
                pcm = self.audio[ini:fim].tobytes()
                if len(pcm) < int(0.3 * TAXA) * 2:
                    continue
                dito, lingua, caminho = await self._transcrever(pcm)
                if not dito:
                    continue
                agora = time.monotonic()
                antes = self.original.ultimas(CONTEXTO)
                self.original.somar(dito, agora, fala_inteira=True)
                await self._mostrar(caminho)
                # Já é português: vira legenda como foi dito, sem tradutor.
                pt = dito if _portugues(lingua) else await self._traduzir(dito, antes)
                if pt:
                    self.pt.somar(pt, time.monotonic(), fala_inteira=True)
                    await self._mostrar(caminho)
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 — uma fala perdida não derruba a legenda
                log.warning('legenda: a reserva falhou numa fala: %s', f'{type(e).__name__}: {e}'[:200])
            finally:
                self._na_reserva = False

    def _groq_pode(self) -> bool:
        from . import apis
        return not self.privado and time.monotonic() >= self.groq_fora_ate and apis._chave_de('groq') is not None

    def _groq_fora(self, r) -> None:
        espera = 60.0
        with contextlib.suppress(Exception):
            espera = float(r.headers.get('retry-after', espera))
        self.groq_fora_ate = time.monotonic() + max(2.0, espera)
        log.info('legenda: a Groq pediu %.0f s de pausa (%s)', espera, r.status_code)

    def ouvido(self, de: float, ate: float) -> str:
        """O que o som do PC disse entre essas horas (monotonic), na língua em
        que foi dito, com a frase que ainda está chegando."""
        frases = [f for t, f in self.original.frases if de <= t <= ate]
        return ' '.join(frases + [self.original.texto[self.original.ate:]])

    async def _transcrever(self, pcm: bytes, contar: bool = True) -> tuple[str, str, str]:
        """(o texto, a língua que o Whisper achou, o caminho). A língua não vai
        no pedido: o Whisper acha sozinho (a fala pode ser de qualquer uma).
        contar=False: a fala é do microfone dele (legenda_voz.py), que conta a dele."""
        if self._groq_pode():
            from . import apis, conexoes
            try:
                r = await conexoes.cliente('groq').post(
                    f'{URL_GROQ}/audio/transcriptions',
                    headers={'Authorization': f'Bearer {apis._chave_de("groq")}'},
                    files={'file': ('fala.wav', _wav(pcm), 'audio/wav')},
                    data={'model': MODELO_WHISPER, 'response_format': 'verbose_json',
                          'temperature': '0', 'prompt': _vocabulario()},
                    timeout=8.0)
                if r.status_code == 429:
                    self._groq_fora(r)
                else:
                    r.raise_for_status()
                    if contar:
                        self.uso['groq_falas'] += 1
                    with consumo.como('legenda'):
                        consumo.da_resposta('groq', MODELO_WHISPER, r)
                    resposta = r.json()
                    return _sem_alucinacao(resposta), resposta.get('language') or '', 'groq'
            except Exception as e:  # noqa: BLE001 — a Groq falhou: o PC tenta
                log.info('legenda: a Groq não transcreveu (%s)', type(e).__name__)
        texto, lingua = await self._transcrever_local(pcm, contar)
        return texto, lingua, 'local'

    async def _transcrever_local(self, pcm: bytes, contar: bool = True) -> tuple[str, str]:
        from . import voz
        if not voz.disponivel():
            await self._avisar('sem-local', 'Sem a reserva da nuvem e sem o Whisper no PC: parte da fala ficou sem legenda.')
            return '', ''
        r = await asyncio.to_thread(voz.transcrever_agora, _wav(pcm), _vocabulario(), False, 'auto')
        if contar:
            self.uso['local_falas'] += 1
        return r['texto'].strip(), r.get('lingua') or ''

    @consumo.funcao('legenda')
    async def _traduzir(self, dito: str, antes: list[str]) -> str:
        contexto = '\n'.join(antes)
        pedido = (f'Falas anteriores (contexto):\n{contexto}\n\n' if contexto else '') + f'Última fala:\n{dito}'
        if self._groq_pode():
            from . import apis, conexoes
            try:
                r = await conexoes.cliente('groq').post(
                    f'{URL_GROQ}/chat/completions',
                    headers={'Authorization': f'Bearer {apis._chave_de("groq")}'},
                    json={'model': MODELO_TRADUTOR, 'temperature': 0, 'max_tokens': 600, 'reasoning_effort': 'low',
                          'messages': [{'role': 'system', 'content': TRADUTOR}, {'role': 'user', 'content': pedido}]},
                    timeout=8.0)
                if r.status_code == 429:
                    self._groq_fora(r)
                else:
                    r.raise_for_status()
                    consumo.da_resposta('groq', MODELO_TRADUTOR, r)
                    return (r.json()['choices'][0]['message']['content'] or '').strip()
            except Exception as e:  # noqa: BLE001
                log.info('legenda: a Groq não traduziu (%s)', type(e).__name__)
        from . import ollama
        modelo = os.environ.get('SOLIS_MODELO_FUNDO', 'qwen3:8b')
        try:
            return (await ollama.responder_texto(modelo, TRADUTOR, pedido, pensar=False)).strip()
        except Exception as e:  # noqa: BLE001 — sem o Ollama: fica o original
            log.info('legenda: o Ollama não traduziu (%s)', type(e).__name__)
            await self._avisar('sem-traducao', 'Sem tradutor agora: parte da legenda ficou só na língua original.')
            return ''


def _anotar(chegou: deque, quando: float, texto: str) -> None:
    chegou.append((quando, texto))
    while chegou and quando - chegou[0][0] > 60:
        chegou.popleft()


def _palavras(texto: str) -> list[str]:
    return re.findall(r'\w+', (texto or '').lower())


# Palavras que só o português usa (o espanhol e o inglês, não), e as deles.
_SO_PT = set('você vocês não é um uma do da dos das na nas nos em eu ele ela isso isto com pra já tá está '
             'muito foi tem vai aqui também meu minha seu sua gente então agora hoje ao pelo pela obrigado '
             'obrigada bom boa sim ou mais mas e'.split())
_SO_ES = set('el la los las es y en un del lo muy pero hoy bien con yo usted gracias hay son al ya '
             'esto eso aquí también'.split()) - {'também'}
_SO_EN = set('the and is you to of it that this we for with are have what i'.split())


def _parece_portugues(texto: str) -> bool:
    """Português, pelas palavras e letras que só ele usa (o Gemini às vezes
    escreve a fala em português meio em espanhol: "eu reviso hoy a la tarde")."""
    t = (texto or '').lower()
    ws = _palavras(t)
    pt = sum(w in _SO_PT for w in ws) + 2 * len(re.findall(r'[ãõç]', t))
    es = sum(w in _SO_ES for w in ws) + 2 * len(re.findall(r'[ñ¿¡]', t))
    en = sum(w in _SO_EN for w in ws)
    return pt >= 2 and pt > 1.5 * es and pt > en


def _falta_portugues(dito: str, pt: str) -> str:
    """O que o Gemini ouviu de uma fala e o português que ele disse dela:
    'ok'; 'portugues' (a fala já era em português e ele não repetiu: vai como
    foi dita); ou 'traduzir' (ele ouviu e quase nada saiu em português; se era
    português e as palavras não mostraram, o tradutor devolve como está)."""
    if len(dito) < 8:
        return 'ok'  # um "ah", um "ok"
    if _parece_portugues(dito):
        palavras = set(_palavras(dito))
        return 'ok' if len(palavras & set(_palavras(pt))) >= 0.5 * len(palavras) else 'portugues'
    return 'ok' if len(pt) >= 0.3 * len(dito) else 'traduzir'


def _portugues(lingua: str) -> bool:
    """A língua que o Whisper devolve: 'pt' (o do PC) ou 'portuguese' (a Groq)."""
    return (lingua or '').strip().lower() in ('pt', 'pt-br', 'portuguese', 'português')


def _vocabulario() -> str:
    """Os nomes que o Whisper erra ("Matheus" virava "Matthias" no teste)."""
    from . import voz
    return ', '.join(voz.vocabulario_base()) + '.'


def _sem_alucinacao(resposta: dict) -> str:
    """O Whisper inventa texto ("Thank you.") em ruído: fica de fora o trecho que
    ele mesmo acha que não é fala (a regra do próprio Whisper)."""
    segmentos = resposta.get('segments')
    if not segmentos:
        return (resposta.get('text') or '').strip()
    bons = [s.get('text', '') for s in segmentos
            if not (s.get('no_speech_prob', 0) > 0.6 and s.get('avg_logprob', 0) < -1.0)]
    return ' '.join(t.strip() for t in bons if t.strip())


# — A ata: o que foi dito, o resumo e as tarefas ————————————————————————————————————
#
# A reunião só entra no Solis quando ele pede (o botão "Guardar" no fim): reunião
# de trabalho é dado da empresa, e dado da empresa não entra no Solis pessoal sem
# ele autorizar (docs/AGENTES.md §13). Até lá a ata fica só na memória do
# servidor, por ATA_VIVE_S, e some.

ATA_VIVE_S = 30 * 60
_atas: dict[str, dict] = {}

INSTRUCAO_ATA = (
    'Você escreve a ata do que o usuário ouviu no PC com a legenda ligada (uma reunião, uma aula, um vídeo), '
    'a partir da transcrição automática (na língua em que foi dito, com a tradução automática para o '
    'português). Responda em português do Brasil.\n'
    'As linhas com "Você:" são o que o próprio usuário disse (o microfone dele); as outras, o que tocou no PC '
    '(as outras pessoas da reunião, o vídeo). Uma ação que ele assumiu numa linha "Você:" ("I\'ll send it by '
    'Friday", "eu mando amanhã") é dele.\n'
    '- tipo: "reuniao" (pessoas conversando, combinando coisas), "aula" (alguém explicando para uma turma), '
    '"video" (um vídeo, uma live, um podcast) ou "outro".\n'
    '- titulo: o assunto principal, curto (até 6 palavras).\n'
    '- resumo: de 3 a 8 tópicos curtos do que foi falado, com números, nomes e datas como foram ditos.\n'
    '- decisoes: o que ficou decidido (vazio se nada).\n'
    '- tarefas: as ações combinadas. texto: a ação no infinitivo, começando com maiúscula. quem: o nome de '
    'quem vai fazer ("usuário", um nome, ou "alguém da reunião"). minha: true só quando a ação é do usuário '
    '(pediram a ele, ou ele assumiu); num vídeo, o "se inscreva" e o "deixa o like" não são tarefa. quando: o prazo como foi dito, em português ("quinta-feira", "amanhã", '
    '"segunda às 15h", "fim da semana que vem"), ou "" se ninguém disse. prazo: AAAA-MM-DD desse dia, senão "". '
    'hora: HH:MM quando disseram, senão "".\n'
    'Nos tópicos e nas decisões, escreva as datas como foram ditas ("segunda-feira às 15h"), nunca AAAA-MM-DD.\n'
    'A transcrição pode ter erros de reconhecimento (nomes trocados): corrija pelo contexto quando for óbvio.'
)
ESQUEMA_ATA = {
    'type': 'object',
    'properties': {
        'tipo': {'type': 'string', 'enum': ['reuniao', 'aula', 'video', 'outro']},
        'titulo': {'type': 'string'},
        'resumo': {'type': 'array', 'items': {'type': 'string'}},
        'decisoes': {'type': 'array', 'items': {'type': 'string'}},
        'tarefas': {'type': 'array', 'items': {
            'type': 'object',
            'properties': {'texto': {'type': 'string'}, 'quem': {'type': 'string'}, 'minha': {'type': 'boolean'},
                           'quando': {'type': 'string'}, 'prazo': {'type': 'string'}, 'hora': {'type': 'string'}},
            'required': ['texto', 'quem', 'minha', 'quando', 'prazo', 'hora'],
        }},
    },
    'required': ['tipo', 'titulo', 'resumo', 'decisoes', 'tarefas'],
}
TIPOS = {'reuniao': 'Reunião', 'aula': 'Aula', 'video': 'Vídeo'}  # o resto: "Legenda"
DIAS =['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']


def guardar_na_memoria(motor: Legenda, inicio, voz=None) -> str | None:
    """Guarda a ata da legenda que acabou, por ATA_VIVE_S; devolve a senha dela
    (None se ninguém falou). `inicio`: a data e hora em que a legenda ligou;
    `voz`: o microfone dele (legenda_voz.SuaVoz), quando estava ligado."""
    import secrets
    agora = time.monotonic()
    for k in [k for k, a in _atas.items() if agora - a['guardada'] > ATA_VIVE_S]:
        del _atas[k]
    dele = list(voz.frases) if voz is not None else []
    if not motor.original.frases and not motor.pt.frases and not dele:
        return None
    senha = secrets.token_urlsafe(12)
    _atas[senha] = {
        'guardada': agora, 'inicio': inicio, 'privado': motor.privado,
        'minutos': round(motor.recebido / TAXA / 60, 1),
        'original': [(max(0.0, t - motor.t0), f) for t, f in motor.original.frases],
        'pt': [(max(0.0, t - motor.t0), f) for t, f in motor.pt.frases],
        'voce': [(max(0.0, t - motor.t0), f) for t, f in dele],
    }
    return senha


def _dito(ata: dict) -> list[tuple[float, str, bool]]:
    """O que foi dito, na ordem: (a hora, a frase, se foi ele)."""
    return sorted([(t, f, False) for t, f in ata['original']] + [(t, f, True) for t, f in ata.get('voce') or []],
                  key=lambda x: x[0])


def descartar(senha: str) -> bool:
    return _atas.pop(senha, None) is not None


def _mmss(s: float) -> str:
    return f'{int(s) // 60:02d}:{int(s) % 60:02d}'


def _limpo(resposta):
    """O gpt-oss escreve "quinta‑feira" com o hífen que não quebra (U+2011)."""
    if isinstance(resposta, str):
        return resposta.replace('‑', '-').replace('‐', '-').replace(' ', ' ')
    if isinstance(resposta, list):
        return [_limpo(r) for r in resposta]
    if isinstance(resposta, dict):
        return {k: _limpo(v) for k, v in resposta.items()}
    return resposta


def _dia_dito(quando: str, inicio) -> str | None:
    """O dia de "quinta-feira", "amanhã", "segunda às 15h", contado aqui: o
    modelo erra o dia da semana mesmo com o calendário na frente (no teste de
    02/12/2026, "segunda" saiu 05/12, um sábado)."""
    import datetime as dt

    from .memoria import SEMANA
    q = (quando or '').lower()
    if not q:
        return None
    if re.search(r'\bamanh[ãa]\b', q):
        return (inicio.date() + dt.timedelta(days=1)).isoformat()
    if re.search(r'\bhoje\b', q):
        return inicio.date().isoformat()
    for nome, n in SEMANA.items():
        if re.search(rf'\b{nome}', q):
            dias = (n - inicio.weekday()) % 7 or 7
            if re.search(r'semana que vem|pr[óo]xima semana', q) and dias < 7 - inicio.weekday():
                dias += 7
            return (inicio.date() + dt.timedelta(days=dias)).isoformat()
    return None


def _data(prazo: str) -> str:
    import datetime as dt
    try:
        return f'{dt.date.fromisoformat(prazo.strip()):%d/%m}'
    except ValueError:
        return prazo.strip()


@consumo.funcao('ata')
async def _resumir(ata: dict) -> tuple[dict, str]:
    """O resumo e as tarefas. Online primeiro (a Groq, depois o Gemini); a do
    cadeado, só no PC (o Ollama)."""
    import datetime as dt

    from . import apis, ollama, pessoa
    inicio = ata['inicio']
    # O calendário dos próximos dias, pronto: a conta do dia da semana o modelo
    # erra ("segunda às 15h" saiu num sábado no teste de 02/12/2026).
    dias = '; '.join(f'{DIAS[d.weekday()]} {d:%Y-%m-%d}'
                     for d in (inicio.date() + dt.timedelta(days=k) for k in range(1, 15)))
    pedido = (f'Hoje: {inicio:%Y-%m-%d} ({DIAS[inicio.weekday()]}). A legenda ligou às {inicio:%H:%M}.\n'
              f'Os próximos dias: {dias}.\n\n'
              'Transcrição (na língua em que foi dito):\n'
              + '\n'.join(f'[{_mmss(t)}] {"Você: " if dele else ""}{f}' for t, f, dele in _dito(ata))
              + '\n\nTradução automática:\n' + ' '.join(f for _, f in ata['pt']))
    erros = []
    if not ata['privado']:
        for nome in ('groq', 'gemini'):
            if apis._chave_de(nome) is None:
                continue
            try:
                return _limpo(await apis.responder_json(nome, pessoa.nomear(INSTRUCAO_ATA), pedido, ESQUEMA_ATA)), nome
            except Exception as e:  # noqa: BLE001 — o próximo tenta
                erros.append(f'{nome}: {type(e).__name__}')
    modelo = os.environ.get('SOLIS_MODELO_FUNDO', 'qwen3:8b')
    try:
        return _limpo(await ollama.responder_json(modelo, pessoa.nomear(INSTRUCAO_ATA), pedido, ESQUEMA_ATA)), 'local'
    except Exception as e:  # noqa: BLE001
        erros.append(f'local: {type(e).__name__}')
    raise RuntimeError('ninguém resumiu a legenda (' + ', '.join(erros) + ')')


async def guardar(senha: str) -> dict:
    """O que foi legendado vira uma conversa do Solis (o resumo e a
    transcrição), e as tarefas dele vão pra lista de tarefas. KeyError se a ata
    já sumiu."""
    from . import banco, memoria
    ata = _atas[senha]
    try:
        resumo, quem = await _resumir(ata)
    except RuntimeError as e:
        log.warning('legenda: %s; guardando só a transcrição', e)
        resumo, quem = {'titulo': '', 'resumo': [], 'decisoes': [], 'tarefas': []}, None
    inicio = ata['inicio']
    privado = ata['privado']
    tipo = TIPOS.get(resumo.get('tipo') or '', 'Legenda')
    titulo = (resumo.get('titulo') or '').strip() or 'sem título'
    conversa = banco.nova_conversa(titulo=f'{tipo} · {titulo}')
    todas = [t for t in resumo.get('tarefas') or [] if (t.get('texto') or '').strip()]
    for t in todas:
        t['prazo'] = _dia_dito(t.get('quando', ''), inicio) or t.get('prazo') or ''
    minhas = []
    for t in todas:
        if t.get('minha'):
            prazo, hora = memoria._prazo(t, inicio)
            banco.adicionar_tarefa(t['texto'].strip(), prazo, hora, conversa=conversa, privada=privado)
            minhas.append({'texto': t['texto'].strip(), 'prazo': prazo, 'hora': hora})

    def lista(itens) -> str:
        return '\n'.join(f'- {i}' for i in itens if str(i).strip())

    minutos = f'{ata["minutos"]:g}'.replace('.', ',')
    partes = [f'**{tipo} de {inicio:%d/%m, %H:%M}** · {minutos} min'
              + (' · no cadeado (nada saiu do PC)' if privado else '')]
    if resumo.get('resumo'):
        partes.append('### Resumo\n' + lista(resumo['resumo']))
    if resumo.get('decisoes'):
        partes.append('### Decisões\n' + lista(resumo['decisoes']))
    if todas:
        partes.append('### Tarefas\n' + lista(
            f'{t["texto"].strip()} ({"você" if t.get("minha") else (t.get("quem") or "alguém").strip()}'
            + (f', até {_data(t["prazo"])}' if (t.get('prazo') or '').strip() else '') + ')' for t in todas))
    if quem is None:
        partes.append('_Não consegui resumir agora; ficou só a transcrição._')
    banco.adicionar(conversa, 'solis', '\n\n'.join(partes), privada=privado, cerebro=quem)
    dito = '### O que foi dito\n' + '\n'.join(f'`{_mmss(t)}` {"**Você:** " if dele else ""}{f}'
                                              for t, f, dele in _dito(ata))
    if ata['pt']:
        dito += '\n\n### Em português, como apareceu na legenda\n' + ' '.join(f for _, f in ata['pt'])
    banco.adicionar(conversa, 'solis', dito, privada=privado, cerebro='legenda')
    _atas.pop(senha, None)
    return {'conversa': conversa, 'titulo': titulo, 'tipo': tipo, 'tarefas': minhas, 'resumiu': quem}
