"""A legenda ao vivo (02/12/2026): numa reunião em inglês (Teams, Meet,
Discord, um vídeo), o que os outros dizem aparece traduzido pro português
enquanto eles ainda falam. O som vem do PC (som_do_pc.py); a tela recebe a
legenda por evento.

Os caminhos, medidos em 02/12/2026 com uma reunião de mentira de 70 s em
inglês, 4 vozes (design/medir-legenda.py):
- principal: o tradutor ao vivo do Gemini (gemini-3.5-live-translate-preview),
  grátis por ora: a melhor tradução, português na tela ~2 s depois do fim de
  cada fala, aos pedaços enquanto ela ainda corre; 1,2% de erro no inglês;
- reserva: a Groq (Whisper turbo + gpt-oss-20b), 1,4 s, mas a faixa grátis
  não aguenta uma reunião inteira (20 pedidos por minuto, 2 h de áudio por
  dia): entra quando o Gemini cai ou atrasa;
- cadeado (privado): tudo no PC, o Whisper turbo da GPU e a tradução pelo
  modelo do Ollama; nada sai do computador.

O vigia: as falas são separadas aqui pela energia do som (o fim é 0,5 s de
silêncio). Se uma fala acabou há ATRASO_S e o Gemini não disse nada dela, ele
travou (numa das três medições ele chegou a atrasar 16 s): a fala e as
seguintes vão pela reserva, e a sessão do Gemini recomeça.

Eventos pra tela: {"tipo": "pronta", "caminho"}, {"tipo": "legenda", "pt",
"en", "caminho"} (o fim do texto, o que cabe em duas linhas), {"tipo":
"aviso", "texto"} e, no fim, {"tipo": "fim", ...} com o uso."""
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

log = logging.getLogger('solis.legenda')

TAXA = 16000
MODELO_GEMINI = 'gemini-3.5-live-translate-preview'
MODELO_WHISPER = 'whisper-large-v3-turbo'
MODELO_TRADUTOR = 'openai/gpt-oss-20b'  # o llama-3.3-70b saiu da Groq (404 em 02/12/2026)
URL_GROQ = 'https://api.groq.com/openai/v1'
PARA = 'pt-BR'
DE = 'en'

ATRASO_S = 5.0  # o Gemini calado esse tempo depois do fim de uma fala: travou
RENOVAR_S = 9 * 60  # a sessão do Gemini vive ~10 min: troca antes, num silêncio...
RENOVAR_JA_S = 9.6 * 60  # ...ou já, se a fala não para
VOLTAR_S = (5.0, 30.0, 60.0)  # o Gemini caiu: tentar de novo depois disso
MOSTRAR = 170  # caracteres na legenda (~2 linhas)
GUARDAR_S = 60  # o áudio recente guardado, pra reserva transcrever a fala
CONTEXTO = 2  # falas anteriores que vão junto pra tradução

TRADUTOR = ('Você traduz legendas de uma reunião de trabalho do inglês para o português do Brasil. '
            'Responda só com a tradução da última fala, natural e fiel, sem aspas, sem comentários.')

Mandar = Callable[[dict], Awaitable[None]]


# — As falas, pela energia do som ——————————————————————————————————————————————————

@dataclass
class Fala:
    ini: int  # amostras desde o começo
    fim: int  # onde a fala acabou (sem o silêncio que fechou ela)
    visto: int  # onde o fim foi percebido


class Separador:
    """Uma fala começa quando a energia passa de 4x o piso de ruído (e de ~-38
    dBFS) e acaba depois de 0,5 s calado. Fala comprida demais (uma pessoa que
    não para, ou duas falas com menos de 0,5 s entre elas) é cortada no primeiro
    respiro de 0,2 s depois de LONGA, ou em MAX. (Cortar no primeiro quadro
    quieto partia a frase no meio de uma palavra: "in the last | report" virou
    "in the last month" no Whisper, no teste de 02/12/2026.)"""

    QUADRO = 512  # 32 ms
    CALADO = int(0.5 * TAXA)
    RESPIRO = int(0.2 * TAXA)
    LONGA = int(8 * TAXA)
    MAX = int(14 * TAXA)

    def __init__(self):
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
        falas = []
        for r in np.sqrt((x * x).mean(axis=1)):
            k = self.pos
            self.pos += self.QUADRO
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

_FIM_DE_FRASE = re.compile(r'(?<=[.?!…])\s+(?=\S)')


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
        return not self.texto.strip() or self.texto.rstrip()[-1] in '.?!…'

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
        self.en, self.pt = Fio(), Fio()
        self.separador = Separador()
        self.t0 = 0.0
        self.recebido = 0  # amostras
        self.audio = array.array('h')  # o áudio recente (GUARDAR_S), pra reserva
        self.audio_de = 0  # a amostra onde self.audio começa
        self.pendentes: deque[Fala] = deque()  # falas que o Gemini tem que dizer
        self.fila_reserva: asyncio.Queue[Fala] = asyncio.Queue()
        self.fila_gemini: asyncio.Queue[bytes] = asyncio.Queue()
        self.gemini = 'fora'  # 'conectando', 'aberto' ou 'fora' (caiu, esperando pra tentar de novo)
        self.gemini_desde = 0  # a amostra desde a qual a sessão atual ouviu tudo
        self.ultima_en = 0.0  # quando o Gemini mandou inglês pela última vez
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
            self.en.fechar(agora)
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
            gemini_quieto = not self.pendentes and agora - self.ultima_gemini > 2.0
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
        await self._mandar({'tipo': 'legenda', 'pt': self.pt.tela(), 'en': self.en.tela(), 'caminho': caminho})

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
            while self.pendentes:
                f = self.pendentes[0]
                fala_s = (f.fim - f.ini) / TAXA
                # Disse algo dela: o inglês dela chega ~0,5 s depois de dito.
                limiar = self._hora(f.ini) + min(max(fala_s - 0.2, 0.8), 1.5)
                if self.ultima_en >= limiar:
                    self.coberta = self.pendentes.popleft()
                    continue
                if agora - self._hora(f.visto) > ATRASO_S:
                    log.info('legenda: o Gemini não disse a fala de %.1f s (%.1f s depois); indo pela reserva',
                             f.ini / TAXA, agora - self._hora(f.fim))
                    # A fala de antes ficou pela metade (o português parou sem
                    # ponto final)? Ela vai de novo, inteira, pela reserva.
                    if self.coberta and not self.pt.terminou():
                        self.fila_reserva.put_nowait(self.coberta)
                        self.en.cortar()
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
            translation_config=types.TranslationConfig(target_language_code=PARA),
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
                    self.en.somar(sc.input_transcription.text, agora)
                    self.ultima_en = self.ultima_gemini = agora
                    mudou = True
                if sc.output_transcription and sc.output_transcription.text:
                    self.pt.somar(sc.output_transcription.text, agora)
                    self.ultima_gemini = agora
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
                ini = max(f.ini - int(0.2 * TAXA), self.audio_de) - self.audio_de
                fim = max(ini, f.visto - self.audio_de)
                pcm = self.audio[ini:fim].tobytes()
                if len(pcm) < int(0.3 * TAXA) * 2:
                    continue
                en, caminho = await self._transcrever(pcm)
                if not en:
                    continue
                agora = time.monotonic()
                antes = self.en.ultimas(CONTEXTO)
                self.en.somar(en, agora, fala_inteira=True)
                await self._mostrar(caminho)
                pt = await self._traduzir(en, antes)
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

    async def _transcrever(self, pcm: bytes) -> tuple[str, str]:
        if self._groq_pode():
            from . import apis, conexoes
            try:
                r = await conexoes.cliente('groq').post(
                    f'{URL_GROQ}/audio/transcriptions',
                    headers={'Authorization': f'Bearer {apis._chave_de("groq")}'},
                    files={'file': ('fala.wav', _wav(pcm), 'audio/wav')},
                    data={'model': MODELO_WHISPER, 'language': DE, 'response_format': 'verbose_json',
                          'temperature': '0', 'prompt': _vocabulario()},
                    timeout=8.0)
                if r.status_code == 429:
                    self._groq_fora(r)
                else:
                    r.raise_for_status()
                    self.uso['groq_falas'] += 1
                    return _sem_alucinacao(r.json()), 'groq'
            except Exception as e:  # noqa: BLE001 — a Groq falhou: o PC tenta
                log.info('legenda: a Groq não transcreveu (%s)', type(e).__name__)
        return await self._transcrever_local(pcm), 'local'

    async def _transcrever_local(self, pcm: bytes) -> str:
        from . import voz
        if not voz.disponivel():
            await self._avisar('sem-local', 'Sem a reserva da nuvem e sem o Whisper no PC: parte da fala ficou sem legenda.')
            return ''
        r = await asyncio.to_thread(voz.transcrever_agora, _wav(pcm), _vocabulario(), False, DE)
        self.uso['local_falas'] += 1
        return r['texto'].strip()

    async def _traduzir(self, en: str, antes: list[str]) -> str:
        contexto = '\n'.join(antes)
        pedido = (f'Falas anteriores (contexto):\n{contexto}\n\n' if contexto else '') + f'Última fala:\n{en}'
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
                    return (r.json()['choices'][0]['message']['content'] or '').strip()
            except Exception as e:  # noqa: BLE001
                log.info('legenda: a Groq não traduziu (%s)', type(e).__name__)
        from . import ollama
        modelo = os.environ.get('SOLIS_MODELO_FUNDO', 'qwen3:8b')
        try:
            return (await ollama.responder_texto(modelo, TRADUTOR, pedido, pensar=False)).strip()
        except Exception as e:  # noqa: BLE001 — sem o Ollama: fica o inglês
            log.info('legenda: o Ollama não traduziu (%s)', type(e).__name__)
            await self._avisar('sem-traducao', 'Sem tradutor agora: parte da legenda ficou só em inglês.')
            return ''


def _vocabulario() -> str:
    """Os nomes que o Whisper erra ("Matheus" virava "Matthias" no teste)."""
    from . import voz
    return ', '.join(voz.VOCABULARIO_BASE) + '.'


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
    'Você escreve a ata de uma reunião para o Matheus, a partir da transcrição automática (em inglês, '
    'com a tradução automática para o português). Responda em português do Brasil.\n'
    '- titulo: o assunto principal, curto (até 6 palavras).\n'
    '- resumo: de 3 a 8 tópicos curtos do que foi falado, com números, nomes e datas como foram ditos.\n'
    '- decisoes: o que ficou decidido (vazio se nada).\n'
    '- tarefas: as ações combinadas. texto: a ação no infinitivo, começando com maiúscula. quem: o nome de '
    'quem vai fazer ("Matheus", um nome, ou "alguém da reunião"). minha: true só quando a ação é do Matheus '
    '(pediram a ele, ou ele assumiu). quando: o prazo como foi dito, em português ("quinta-feira", "amanhã", '
    '"segunda às 15h", "fim da semana que vem"), ou "" se ninguém disse. prazo: AAAA-MM-DD desse dia, senão "". '
    'hora: HH:MM quando disseram, senão "".\n'
    'Nos tópicos e nas decisões, escreva as datas como foram ditas ("segunda-feira às 15h"), nunca AAAA-MM-DD.\n'
    'A transcrição pode ter erros de reconhecimento (nomes trocados): corrija pelo contexto quando for óbvio.'
)
ESQUEMA_ATA = {
    'type': 'object',
    'properties': {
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
    'required': ['titulo', 'resumo', 'decisoes', 'tarefas'],
}
DIAS = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']


def guardar_na_memoria(motor: Legenda, inicio) -> str | None:
    """Guarda a ata da legenda que acabou, por ATA_VIVE_S; devolve a senha dela
    (None se ninguém falou). `inicio`: a data e hora em que a legenda ligou."""
    import secrets
    agora = time.monotonic()
    for k in [k for k, a in _atas.items() if agora - a['guardada'] > ATA_VIVE_S]:
        del _atas[k]
    if not motor.en.frases and not motor.pt.frases:
        return None
    senha = secrets.token_urlsafe(12)
    _atas[senha] = {
        'guardada': agora, 'inicio': inicio, 'privado': motor.privado,
        'minutos': round(motor.recebido / TAXA / 60, 1),
        'en': [(max(0.0, t - motor.t0), f) for t, f in motor.en.frases],
        'pt': [(max(0.0, t - motor.t0), f) for t, f in motor.pt.frases],
    }
    return senha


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


async def _resumir(ata: dict) -> tuple[dict, str]:
    """O resumo e as tarefas. Online primeiro (a Groq, depois o Gemini); a do
    cadeado, só no PC (o Ollama)."""
    import datetime as dt

    from . import apis, ollama
    inicio = ata['inicio']
    # O calendário dos próximos dias, pronto: a conta do dia da semana o modelo
    # erra ("segunda às 15h" saiu num sábado no teste de 02/12/2026).
    dias = '; '.join(f'{DIAS[d.weekday()]} {d:%Y-%m-%d}'
                     for d in (inicio.date() + dt.timedelta(days=k) for k in range(1, 15)))
    pedido = (f'Hoje: {inicio:%Y-%m-%d} ({DIAS[inicio.weekday()]}). A reunião começou às {inicio:%H:%M}.\n'
              f'Os próximos dias: {dias}.\n\n'
              'Transcrição (inglês):\n' + '\n'.join(f'[{_mmss(t)}] {f}' for t, f in ata['en'])
              + '\n\nTradução automática:\n' + ' '.join(f for _, f in ata['pt']))
    erros = []
    if not ata['privado']:
        for nome in ('groq', 'gemini'):
            if apis._chave_de(nome) is None:
                continue
            try:
                return _limpo(await apis.responder_json(nome, INSTRUCAO_ATA, pedido, ESQUEMA_ATA)), nome
            except Exception as e:  # noqa: BLE001 — o próximo tenta
                erros.append(f'{nome}: {type(e).__name__}')
    modelo = os.environ.get('SOLIS_MODELO_FUNDO', 'qwen3:8b')
    try:
        return _limpo(await ollama.responder_json(modelo, INSTRUCAO_ATA, pedido, ESQUEMA_ATA)), 'local'
    except Exception as e:  # noqa: BLE001
        erros.append(f'local: {type(e).__name__}')
    raise RuntimeError('ninguém resumiu a reunião (' + ', '.join(erros) + ')')


async def guardar(senha: str) -> dict:
    """A reunião vira uma conversa do Solis (o resumo e a transcrição), e as
    tarefas dele vão pra lista de tarefas. KeyError se a ata já sumiu."""
    from . import banco, memoria
    ata = _atas[senha]
    try:
        resumo, quem = await _resumir(ata)
    except RuntimeError as e:
        log.warning('legenda: %s; guardando só a transcrição', e)
        resumo, quem = {'titulo': '', 'resumo': [], 'decisoes': [], 'tarefas': []}, None
    inicio = ata['inicio']
    privado = ata['privado']
    titulo = (resumo.get('titulo') or '').strip() or 'reunião legendada'
    conversa = banco.nova_conversa(titulo=f'Reunião · {titulo}')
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
    partes = [f'**Reunião de {inicio:%d/%m, %H:%M}** · {minutos} min'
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
    dito = '### O que foi dito\n' + '\n'.join(f'`{_mmss(t)}` {f}' for t, f in ata['en'])
    if ata['pt']:
        dito += '\n\n### A tradução, como apareceu na legenda\n' + ' '.join(f for _, f in ata['pt'])
    banco.adicionar(conversa, 'solis', dito, privada=privado, cerebro='legenda')
    _atas.pop(senha, None)
    return {'conversa': conversa, 'titulo': titulo, 'tarefas': minhas, 'resumiu': quem}
