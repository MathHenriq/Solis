"""A sua voz na ata (06/12/2026): com a legenda ligada, o microfone dele também
é ouvido, e o que ELE disse entra na ata marcado "Você:". Sem isso, a ata de
uma reunião só tinha o que os outros falaram, e a tarefa que ele assumiu ("I'll
send the dashboard by Wednesday") não virava tarefa dele.

A voz dele não aparece na legenda (ele sabe o que disse): vai só pra ata, que
continua só entrando no Solis com o clique dele. Online primeiro: cada fala vai
pro Whisper turbo da Groq (o mesmo da reserva da legenda); se a Groq não der, o
Whisper do PC. No cadeado, só o do PC.

O problema de verdade é o eco: com caixa de som (o notebook sem fone), o
microfone ouve também quem fala na reunião, e essa fala viraria "Você:" na ata
(e a tarefa de outra pessoa, tarefa dele). O Windows tem um cancelador de eco,
mas ele liga o modo "chamada" (o que abafava o Discord em 19 e 21/11) e abaixa
o som dos outros programas; um cancelador de verdade (o do WebRTC) seria uma
biblioteca nova. Aqui, o Eco: o som do PC (a cópia que a legenda já pega, o que
vai pras caixas) diz quanto eco esperar a cada 32 ms, banda por banda, e só
conta como voz dele o que passa disso com folga. O resto vira silêncio antes
do detector de voz, e a fala do eco nem chega a existir. Depois, uma segunda
rede: a fala dele transcrita que repete o que o som do PC disse na mesma hora
é eco que passou, e fica de fora.

Medido em 06/12/2026 numa reunião de mentira (design/medir-legenda-voz.py):
ver o README do backend, "A sua voz na ata"."""
from __future__ import annotations

import array
import asyncio
import contextlib
import logging
import re
import time
from collections import deque
from typing import AsyncIterator

import numpy as np

from . import legenda

log = logging.getLogger('solis.legenda_voz')

TAXA = legenda.TAXA
QUADRO = 512  # 32 ms, o mesmo quadro do detector de voz
DT = QUADRO / TAXA
GUARDAR_S = 60  # o áudio recente do microfone, pra transcrever a fala
# A hora de uma frase dele na ata: o fim da fala + isso. As do som do PC levam a
# hora em que o texto chegou (~1 s depois do fim da fala, pelo Gemini ou pela
# reserva); sem isso, no teste de 06/12/2026, o "Monday works for me" dele
# ficou antes da frase que ele respondia.
DEPOIS_S = 1.0

# As bandas: 16, do grave da voz (125 Hz) ao fim do que importa (7,5 kHz), em escala de ouvido.
_BORDAS = np.unique(np.round(np.geomspace(125.0, 7500.0, 17) / (TAXA / QUADRO)).astype(int))
_JANELA = np.hanning(QUADRO).astype(np.float32)
NB = len(_BORDAS) - 1


def bandas(quadros: np.ndarray) -> np.ndarray:
    """(n, 512) em float de -1 a 1 → (n, NB): a potência de cada banda."""
    espectro = np.abs(np.fft.rfft(quadros * _JANELA, axis=1)) ** 2
    soma = np.cumsum(espectro, axis=1)
    return (soma[:, _BORDAS[1:] - 1] - soma[:, _BORDAS[:-1] - 1]) / QUADRO


class Relogio:
    """A hora (monotonic) de cada amostra de um som que chega aos pedaços: o
    pedaço chega com atraso variável, e o menor atraso é o mais perto do certo.
    Sobe devagar (o relógio da placa de som anda um pouco diferente do PC) e
    desce na hora."""

    def __init__(self):
        self.base: float | None = None
        self.n = 0

    def chegou(self, amostras: int, agora: float | None = None) -> None:
        agora = time.monotonic() if agora is None else agora
        self.n += amostras
        b = agora - self.n / TAXA
        if self.base is None or b < self.base:
            self.base = b
        else:
            self.base += 0.002 * (b - self.base)

    def hora(self, amostra: int) -> float:
        return (self.base or 0.0) + amostra / TAXA


class Eco:
    """Quanto do que o microfone ouve é eco do som do PC, a cada quadro de 32 ms.

    O som do PC é guardado banda por banda, com a cauda da sala (cada quadro
    deixa CAUDA da sua potência no seguinte: ~0,5 s pra cair 60 dB). O eco chega
    ao microfone `atraso` quadros depois (a placa de som e o ar), achado pela
    correlação dos dois sons nos últimos segundos, e com `ganho` por banda (o
    volume da caixa, o microfone, a sala), aprendido nos quadros em que o PC
    está falando: sobe rápido (um eco mais forte não pode passar) e desce
    devagar. Um quadro do microfone é voz dele quando passa do eco previsto por
    FOLGA na maior parte da sua potência."""

    ATRASO_MAX = 25  # quadros: o eco chega até 0,8 s depois do som do PC...
    ADIANTADO = 6  # ...ou até 0,2 s antes (os dois relógios erram um pouco)
    CAUDA = 0.41  # 3,8 dB por quadro: uma sala comum (~0,5 s pra cair 60 dB)
    FOLGA = 4.0  # 6 dB acima do eco previsto
    PARTE = 0.4  # a parte da potência que tem que passar do eco
    TOCANDO = 10 ** (-60 / 10)  # o som do PC acima de -60 dBFS
    QUANTIL, PASSO = 0.85, 0.05  # o ganho segue o alto do eco (0,5 dB por quadro)
    GANHO_MIN, GANHO_MAX = -6.0, 2.0  # em log10: de -60 dB a +20 dB
    BUSCAR_S = 1.0

    def __init__(self):
        self.pc: deque[np.ndarray] = deque(maxlen=int(10 / DT))  # com a cauda, pra prever o eco
        self.pc_cru: deque[float] = deque(maxlen=int(10 / DT))  # a potência de cada quadro, sem cauda, pra achar o atraso
        self.pc_n = 0  # quadros do som do PC desde o começo
        self.pc_base = 0.0  # a hora do quadro 0
        self.pc_resto = b''
        self.cauda = np.zeros(NB)
        self.pc_piso: float | None = None
        self.ganho = np.zeros(NB)  # 0 dB no começo: o eco tão alto quanto o som do PC
        self.piso: np.ndarray | None = None  # o chiado do microfone, por banda
        self.atraso = 4
        self.achou_atraso = False
        self.hist: deque[tuple[float, float]] = deque(maxlen=int(6 / DT))
        self.ultima_busca = 0.0
        self.correlacao = 0.0

    # — o som do PC
    def som_do_pc(self, pcm: bytes, base: float) -> None:
        self.pc_base = base
        dados = self.pc_resto + pcm
        n = len(dados) // (2 * QUADRO)
        self.pc_resto = dados[n * 2 * QUADRO:]
        if not n:
            return
        x = np.frombuffer(dados[:n * 2 * QUADRO], dtype=np.int16).astype(np.float32).reshape(n, QUADRO) / 32768.0
        for p in bandas(x):
            self.cauda = np.maximum(p, self.cauda * self.CAUDA)
            self.pc.append(self.cauda.copy())
            total = float(p.sum())
            self.pc_cru.append(total)
            if total > 0:
                self.pc_piso = total if self.pc_piso is None else (
                    min(total, self.pc_piso * 1.01) if total > self.pc_piso else 0.7 * self.pc_piso + 0.3 * total)
        self.pc_n += n

    def pc_ate(self) -> float:
        """Até que hora o som do PC já chegou."""
        return self.pc_base + self.pc_n * DT

    def _pc(self, hora: float) -> np.ndarray:
        """O som do PC (com a cauda) que vira eco no quadro do microfone em
        `hora`: o maior dos 3 quadros em volta do atraso (o atraso medido erra
        um quadro pra cá ou pra lá). Antes de achar o atraso, o maior de todos
        os atrasos possíveis: no começo, melhor perder um pedaço da voz dele
        que deixar o eco passar."""
        agora = int(round((hora - self.pc_base) / DT))
        if self.achou_atraso:
            de, ate = agora - self.atraso - 1, agora - self.atraso + 1
        else:
            de, ate = agora - self.ATRASO_MAX - 1, agora + self.ADIANTADO + 1
        primeiro = self.pc_n - len(self.pc)
        de, ate = max(de, primeiro), min(ate, self.pc_n - 1)
        if de > ate:
            return np.zeros(NB)
        return np.max([self.pc[j - primeiro] for j in range(de, ate + 1)], axis=0)

    def _falando(self, total: float) -> bool:
        """O som do PC é fala (ou música), não o chiado de fundo de uma chamada."""
        return total > self.TOCANDO and total > 4 * (self.pc_piso or 0.0)

    # — o microfone
    def quadro(self, x: np.ndarray, hora: float) -> bool:
        """x: um quadro de 512 amostras do microfone (float de -1 a 1), que
        começa em `hora`. True: é voz dele (ou silêncio dele, sem eco)."""
        m = bandas(x[None, :])[0]
        if self.piso is None:
            self.piso = m + 1e-12
        else:
            self.piso = np.where(m < self.piso, 0.7 * self.piso + 0.3 * m, self.piso * 1.003) + 1e-13
        pc = self._pc(hora)
        util = np.maximum(m - 2 * self.piso, 0.0)
        eco = (10.0 ** self.ganho) * pc
        sobra = np.maximum(util - self.FOLGA * eco, 0.0).sum()
        voce = bool(sobra > self.PARTE * util.sum()) if util.sum() > 0 else True
        total_pc = float(pc.sum())
        if self._falando(total_pc):
            # Aprende o eco: as bandas em que o som do PC tem força.
            forte = pc > 0.01 * pc.max()
            r = np.log10(util + 1e-12) - np.log10(pc + 1e-15)
            passo = self.PASSO * (self.QUANTIL - (r < self.ganho))
            self.ganho = np.clip(np.where(forte, self.ganho + passo, self.ganho), self.GANHO_MIN, self.GANHO_MAX)
        self.hist.append((hora, float(np.log10(m.sum() + 1e-12))))
        if hora - self.ultima_busca >= self.BUSCAR_S:
            self.ultima_busca = hora
            self._buscar_atraso()
        return voce

    def _buscar_atraso(self) -> None:
        """O atraso em que o microfone mais parece o som do PC, nos últimos
        segundos em que o PC falou. Fraco (fone de ouvido, ou ele falando por
        cima): fica o de antes."""
        if len(self.hist) < 60 or not self.pc_cru:
            return
        horas = np.array([h for h, _ in self.hist])
        mic = np.array([v for _, v in self.hist])
        cru = np.array(self.pc_cru)
        primeiro = self.pc_n - len(cru)
        atrasos = np.arange(-self.ADIANTADO, self.ATRASO_MAX + 1)
        j = np.round((horas - self.pc_base) / DT).astype(int)[None, :] - atrasos[:, None] - primeiro
        dentro = (j >= 0) & (j < len(cru))
        pc = np.where(dentro, cru[np.clip(j, 0, len(cru) - 1)], 0.0)
        ok = dentro & (pc > self.TOCANDO) & (pc > 4 * (self.pc_piso or 0.0))
        melhor, onde = None, self.atraso
        for k, atraso in enumerate(atrasos):
            if ok[k].sum() < 30:
                continue
            a, b = mic[ok[k]], np.log10(pc[k, ok[k]] + 1e-15)
            if a.std() < 1e-6 or b.std() < 1e-6:
                continue
            r = float(np.corrcoef(a, b)[0, 1])
            if melhor is None or r > melhor:
                melhor, onde = r, int(atraso)
        if melhor is None:
            return
        self.correlacao = melhor
        if melhor > 0.5:
            self.atraso, self.achou_atraso = onde, True


# — A voz dele, pra ata ————————————————————————————————————————————————————————————

_SOLIS = re.compile(r'^\W*s[oóò]l[ií]s\b', re.IGNORECASE)


def _pares(texto: str) -> set[tuple[str, str]]:
    ws = legenda._palavras(texto)
    return set(zip(ws, ws[1:]))


class SuaVoz:
    """O microfone dele, pra ata. `som_do_pc(pcm)` recebe cada pedaço do som do
    PC (o mesmo que a legenda ouve: é com ele que o eco é previsto) e `await
    rodar(fonte)` ouve o microfone até a fonte acabar; pode rodar de novo
    (desligou e ligou o microfone no meio). `frases`: (a hora, o que ele disse)."""

    def __init__(self, motor: legenda.Legenda):
        self.motor = motor
        self.eco = Eco()
        self.rel_pc = Relogio()
        self.frases: list[tuple[float, str]] = []
        self.uso = {'falas': 0, 'groq': 0, 'local': 0, 'eco': 0, 'solis': 0, 'eco_s': 0.0}
        self.fila: asyncio.Queue[legenda.Fala] = asyncio.Queue()
        self._trabalhando = False
        self._abrir()

    def _abrir(self) -> None:
        self.rel_mic = Relogio()
        self.separador = legenda.Separador(legenda._detector())
        self.audio = array.array('h')  # o áudio recente (GUARDAR_S), pra transcrever
        self.audio_de = 0
        self.buf = np.zeros(0, np.float32)  # o que ainda não passou pelo Eco
        self.feito = 0
        self.ultimo = 0.0  # a hora do último pedaço que chegou

    def resumo_do_uso(self) -> dict:
        return {**self.uso, 'eco_s': round(self.uso['eco_s'], 1)}

    # — os dois sons
    def som_do_pc(self, pcm: bytes, agora: float | None = None) -> None:
        agora = time.monotonic() if agora is None else agora
        self.rel_pc.chegou(len(pcm) // 2, agora)
        self.eco.som_do_pc(pcm, self.rel_pc.base)
        self.ultimo = max(self.ultimo, agora)
        self._andar()

    def microfone(self, pcm: bytes, agora: float | None = None) -> None:
        agora = time.monotonic() if agora is None else agora
        self.rel_mic.chegou(len(pcm) // 2, agora)
        self.ultimo = max(self.ultimo, agora)
        self.audio.frombytes(pcm)
        sobra = len(self.audio) - GUARDAR_S * TAXA
        if sobra > TAXA * 5:
            del self.audio[:sobra]
            self.audio_de += sobra
        self.buf = np.concatenate([self.buf, np.frombuffer(pcm, dtype=np.int16).astype(np.float32) / 32768.0])
        self._andar()

    def _andar(self, ate_o_fim: bool = False) -> None:
        """Passa pelo Eco o que já dá: o quadro do microfone espera o som do PC
        da mesma hora chegar (o do PC vem em pedaços maiores, com mais atraso).
        Se o som do PC parou de chegar (não devia: ele completa o silêncio),
        segue sem ele depois de 2 s."""
        while len(self.buf) >= QUADRO:
            hora = self.rel_mic.hora(self.feito)
            falta_pc = hora + Eco.ADIANTADO * DT + 0.05 > self.eco.pc_ate()
            if falta_pc and not ate_o_fim and self.ultimo - hora < 2.0:
                return
            x, self.buf = self.buf[:QUADRO], self.buf[QUADRO:]
            voce = self.eco.quadro(x, hora)
            if not voce:
                self.uso['eco_s'] += DT
                x = np.zeros_like(x)
            for f in self.separador((x * 32767).astype(np.int16).tobytes()):
                self._fala(f)
            self.feito += QUADRO

    def _fala(self, f: legenda.Fala) -> None:
        if f.fim - f.ini >= int(0.25 * TAXA):
            self.fila.put_nowait(f)

    # — o microfone ligado
    async def rodar(self, fonte: AsyncIterator[bytes]) -> dict:
        self._abrir()
        trabalho = asyncio.create_task(self._trabalhar())
        try:
            async for pcm in fonte:
                self.microfone(pcm)
            self._andar(ate_o_fim=True)
            for f in self.separador.fechar():
                self._fala(f)
            limite = time.monotonic() + 12
            while (not self.fila.empty() or self._trabalhando) and time.monotonic() < limite:
                await asyncio.sleep(0.1)
        finally:
            trabalho.cancel()
            with contextlib.suppress(BaseException):
                await trabalho
        return self.resumo_do_uso()

    async def _trabalhar(self) -> None:
        while True:
            f = await self.fila.get()
            self._trabalhando = True
            try:
                ini = max(f.ini - int(0.2 * TAXA), self.audio_de) - self.audio_de
                fim = max(ini, f.visto - self.audio_de)
                pcm = self.audio[ini:fim].tobytes()
                if len(pcm) < int(0.3 * TAXA) * 2:
                    continue
                texto, _, caminho = await self.motor._transcrever(pcm, contar=False)
                if not texto:
                    continue
                self.uso[caminho] = self.uso.get(caminho, 0) + 1
                de, ate = self.rel_mic.hora(f.ini), self.rel_mic.hora(f.fim)
                motivo = self._de_fora(texto, self.motor.ouvido(de - 4, ate + 6))
                if motivo:
                    self.uso[motivo] += 1
                    log.info('legenda: uma fala do microfone ficou de fora da ata (%s)', motivo)
                    continue
                self.frases.append((ate + DEPOIS_S, texto))
                self.uso['falas'] += 1
            except asyncio.CancelledError:
                raise
            except Exception as e:  # noqa: BLE001 — uma fala perdida não derruba o resto
                log.warning('legenda: a fala do microfone não foi transcrita: %s', f'{type(e).__name__}: {e}'[:200])
            finally:
                self._trabalhando = False

    @staticmethod
    def _de_fora(texto: str, ouvido: str) -> str | None:
        """'solis': um pedido pro Solis ("Solis, desliga a legenda"), não a
        reunião; 'eco': a fala repete o que o som do PC disse na mesma hora (o
        eco que passou pelo Eco: a metade dos pares de palavras igual). Ele
        resumindo com outras palavras o que alguém disse não bate tanto."""
        if _SOLIS.match(texto):
            return 'solis'
        pares = _pares(texto)
        if len(pares) >= 2 and len(pares & _pares(ouvido)) >= 0.5 * len(pares):
            return 'eco'
        return None
