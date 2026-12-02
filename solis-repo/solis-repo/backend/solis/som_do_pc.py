"""O som que sai do PC (02/12/2026): o que toca nas caixas ou no fone — a pessoa
falando na reunião do Teams, do Meet, do Discord, um vídeo — pra legenda ao vivo
(legenda.py).

Pela API de áudio do Windows (WASAPI) em modo "loopback": uma cópia do que vai
pro aparelho de som padrão, sem mexer nele (o Discord e o resto seguem como
estão; nada vira "chamada", o problema que o microfone do WebView2 tinha). Nada a
instalar: as interfaces COM são chamadas pelo ctypes, como o microfone_nativo.py
faz com o waveIn.

O Windows entrega no formato do aparelho (quase sempre 48 kHz, 2 canais, float
32); aqui vira 16 kHz, mono, 16 bits, o que a transcrição e o Gemini pedem. Quando
nada toca, o Windows não entrega nada: o silêncio é completado aqui, pelo relógio,
pra quem ouve ver o tempo passar (o fim de uma fala é um silêncio). Se o aparelho
padrão muda (o fone foi ligado), a captura reabre no novo.

Mesma interface do microfone_nativo.Gravador: `abrir(laco, fila)` e `fechar()`;
cada item da fila é um pedaço de PCM de ~100 ms."""
from __future__ import annotations

import asyncio
import ctypes
import logging
import os
import threading
import time
from ctypes import wintypes

log = logging.getLogger('solis.som_do_pc')

TAXA = 16000
PEDACO_S = 0.1
REABRIR_S = 1.0  # o aparelho sumiu (trocou o padrão): tenta de novo depois disso


class SemSom(Exception):
    pass


# — COM pelo ctypes ———————————————————————————————————————————————————————————————

class _GUID(ctypes.Structure):
    _fields_ = [('d1', wintypes.DWORD), ('d2', wintypes.WORD), ('d3', wintypes.WORD), ('d4', ctypes.c_ubyte * 8)]

    @classmethod
    def de(cls, texto: str) -> '_GUID':
        import uuid
        u = uuid.UUID(texto)
        g = cls()
        ctypes.memmove(ctypes.byref(g), u.bytes_le, 16)
        return g


CLSID_MMDeviceEnumerator = _GUID.de('BCDE0395-E52F-467C-8E3D-C4579291692E')
IID_IMMDeviceEnumerator = _GUID.de('A95664D2-9614-4F35-A746-DE8DB63617E6')
IID_IAudioClient = _GUID.de('1CB9AD4C-DBFA-4C32-B178-C2F568A703B2')
IID_IAudioCaptureClient = _GUID.de('C8ADBD64-E71E-48A0-A4DE-185C395CD317')
SUBTIPO_FLOAT = '00000003-0000-0010-8000-00aa00389b71'

CLSCTX_ALL = 0x17
E_RENDER, E_CONSOLE = 0, 0
AUDCLNT_SHAREMODE_SHARED = 0
AUDCLNT_STREAMFLAGS_LOOPBACK = 0x00020000
AUDCLNT_BUFFERFLAGS_SILENT = 0x2
WAVE_FORMAT_IEEE_FLOAT = 3
WAVE_FORMAT_EXTENSIBLE = 0xFFFE


class _Formato(ctypes.Structure):
    _fields_ = [('wFormatTag', wintypes.WORD), ('nChannels', wintypes.WORD), ('nSamplesPerSec', wintypes.DWORD),
                ('nAvgBytesPerSec', wintypes.DWORD), ('nBlockAlign', wintypes.WORD),
                ('wBitsPerSample', wintypes.WORD), ('cbSize', wintypes.WORD)]


def _metodo(obj: ctypes.c_void_p, indice: int, *argtypes):
    """O método `indice` da tabela virtual do objeto COM (HRESULT de volta)."""
    tabela = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(tabela[indice])
    return lambda *args: fn(obj, *args)


def _ok(hr: int, oque: str) -> None:
    if hr < 0:
        raise SemSom(f'{oque}: HRESULT 0x{hr & 0xFFFFFFFF:08X}')


def _soltar(obj) -> None:
    if obj:
        _metodo(obj, 2)()  # IUnknown::Release


class _Trocou(Exception):
    """O aparelho de som padrão mudou: reabrir já, no novo."""


def _padrao(enum: ctypes.c_void_p, saida: ctypes.c_void_p | None = None) -> str:
    """O id do aparelho de som padrão (e, com `saida`, o próprio aparelho nela)."""
    aparelho = saida if saida is not None else ctypes.c_void_p()
    _ok(_metodo(enum, 4, ctypes.c_int, ctypes.c_int, ctypes.POINTER(ctypes.c_void_p))(
        E_RENDER, E_CONSOLE, ctypes.byref(aparelho)), 'aparelho padrão de som')
    texto = ctypes.c_wchar_p()
    try:
        _ok(_metodo(aparelho, 5, ctypes.POINTER(ctypes.c_wchar_p))(ctypes.byref(texto)), 'GetId')
        ident = texto.value or ''
        ctypes.windll.ole32.CoTaskMemFree(texto)
        return ident
    finally:
        if saida is None:
            _soltar(aparelho)


# — De 48 kHz estéreo pra 16 kHz mono ———————————————————————————————————————————————

class Reamostrador:
    """Mono, um passa-baixa em 7 kHz (pra não dobrar o agudo) e a interpolação
    pra 16 kHz, guardando a ponta de um pedaço pro próximo (sem estalo na emenda).
    Serve pra qualquer taxa (48 kHz, 44,1 kHz...)."""

    def __init__(self, taxa_entrada: int, canais: int):
        import numpy as np
        self.np = np
        self.passo = taxa_entrada / TAXA
        self.canais = canais
        n = 31
        corte = 7000 / taxa_entrada
        k = np.arange(n) - (n - 1) / 2
        h = np.sinc(2 * corte * k) * np.hamming(n)
        self.filtro = (h / h.sum()).astype(np.float32)
        self.historia = np.zeros(n - 1, dtype=np.float32)  # o fim do pedaço anterior, pro filtro
        self.ultimo = np.zeros(1, dtype=np.float32)  # a última amostra filtrada do anterior
        self.pos = 0.0  # onde cai a próxima amostra de saída, contando do começo do pedaço

    def mono(self, quadros):
        np = self.np
        c = quadros.reshape(-1, self.canais)
        if self.canais == 1:
            return c[:, 0].astype(np.float32)
        if self.canais == 2:
            return c.mean(axis=1).astype(np.float32)
        # 5.1 / 7.1: a fala vem na frente (esquerda, direita e centro); o resto é ambiente
        return ((c[:, 0] + c[:, 1] + 0.707 * c[:, 2]) / 2).astype(np.float32)

    def __call__(self, quadros) -> bytes:
        np = self.np
        x = self.mono(quadros)
        if self.passo == 1.0 or not len(x):
            y = x
        else:
            junto = np.concatenate([self.historia, x])
            self.historia = junto[-(len(self.filtro) - 1):]
            f = np.convolve(junto, self.filtro, mode='valid')  # len(f) == len(x)
            g = np.concatenate([self.ultimo, f])  # g[0] fica 1 amostra antes do pedaço
            pos = np.arange(self.pos + 1, len(g) - 1, self.passo)
            i = pos.astype(np.int64)
            fr = (pos - i).astype(np.float32)
            y = g[i] * (1 - fr) + g[i + 1] * fr
            seguinte = (pos[-1] + self.passo) if len(pos) else self.pos + 1
            self.pos = seguinte - 1 - len(f)
            self.ultimo = f[-1:]
        return (np.clip(y, -1.0, 1.0) * 32767).astype(np.int16).tobytes()


# — Um arquivo no lugar do som do PC (pra testar a legenda) ———————————————————————————

class Arquivo:
    """Toca um WAV (16 kHz, mono, 16 bits) como se fosse o som do PC, em tempo
    real, e depois silêncio, sem sair nada nas caixas. Pra testar a legenda com a
    reunião de mentira (design/medir-legenda.py) sem pegar o que ele está ouvindo
    de verdade: SOLIS_LEGENDA_TESTE=<o .wav> no servidor. Mesma interface do
    Gravador."""

    def __init__(self, caminho: str):
        self.caminho = caminho
        self._parar = threading.Event()
        self._fio: threading.Thread | None = None
        self.aparelho = {'arquivo': caminho}

    def abrir(self, laco: asyncio.AbstractEventLoop, fila: asyncio.Queue) -> None:
        import wave
        try:
            with wave.open(self.caminho) as w:
                if (w.getframerate(), w.getnchannels(), w.getsampwidth()) != (TAXA, 1, 2):
                    raise SemSom('o arquivo de teste tem que ser 16 kHz, mono, 16 bits')
                pcm = w.readframes(w.getnframes())
        except (OSError, wave.Error) as e:
            raise SemSom(f'não abri o arquivo de teste: {e}') from e
        self._parar.clear()
        self._fio = threading.Thread(target=self._tocar, args=(laco, fila, pcm), daemon=True, name='solis-som-teste')
        self._fio.start()

    def _tocar(self, laco, fila, pcm: bytes) -> None:
        passo = int(PEDACO_S * TAXA) * 2
        inicio = time.monotonic()
        k = 0
        while not self._parar.is_set():
            pedaco = pcm[k * passo:(k + 1) * passo] or bytes(passo)
            espera = inicio + k * PEDACO_S - time.monotonic()
            if espera > 0:
                time.sleep(espera)
            try:
                laco.call_soon_threadsafe(fila.put_nowait, pedaco.ljust(passo, b'\0'))
            except RuntimeError:
                return
            k += 1

    def fechar(self) -> None:
        self._parar.set()
        if self._fio is not None:
            self._fio.join(2)
            self._fio = None


# — O gravador ————————————————————————————————————————————————————————————————————

class Gravador:
    """`abrir(laco, fila)` começa a captar o som do PC e põe cada pedaço (PCM 16
    kHz mono, ~100 ms) na fila; `fechar()` para. `aparelho`: a taxa e os canais
    do que está sendo captado (pra conferir)."""

    def __init__(self):
        self._parar = threading.Event()
        self._aberto = threading.Event()
        self._erro: Exception | None = None
        self._fio: threading.Thread | None = None
        self.aparelho: dict = {}

    def abrir(self, laco: asyncio.AbstractEventLoop, fila: asyncio.Queue) -> None:
        if os.name != 'nt':
            raise SemSom('só no Windows')
        self._parar.clear()
        self._aberto.clear()
        self._erro = None
        self._fio = threading.Thread(target=self._rodar, args=(laco, fila), daemon=True, name='solis-som-do-pc')
        self._fio.start()
        self._aberto.wait(5)
        if self._erro is not None:
            self.fechar()
            raise SemSom(str(self._erro))
        if not self._aberto.is_set():
            self.fechar()
            raise SemSom('o Windows não abriu o som do PC a tempo')

    def fechar(self) -> None:
        self._parar.set()
        if self._fio is not None:
            self._fio.join(2)
            self._fio = None

    # A thread: COM só nela (CoInitializeEx por thread).
    def _rodar(self, laco, fila) -> None:
        ole = ctypes.WinDLL('ole32')
        ole.CoInitializeEx(None, 0)  # COINIT_MULTITHREADED
        try:
            primeira = True
            while not self._parar.is_set():
                try:
                    self._captar(ole, laco, fila)
                except _Trocou:
                    log.info('som do PC: o aparelho padrão mudou; reabrindo no novo')
                except SemSom as e:
                    if primeira:
                        self._erro = e
                        self._aberto.set()
                        return
                    log.info('som do PC: caiu (%s); reabrindo', e)
                    self._parar.wait(REABRIR_S)
                primeira = False
        finally:
            ole.CoUninitialize()

    def _captar(self, ole, laco, fila) -> None:
        import numpy as np
        enum, aparelho, cliente, captura, formato = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p(), \
            ctypes.c_void_p(), ctypes.c_void_p()
        try:
            _ok(ole.CoCreateInstance(ctypes.byref(CLSID_MMDeviceEnumerator), None, CLSCTX_ALL,
                                     ctypes.byref(IID_IMMDeviceEnumerator), ctypes.byref(enum)), 'enumerador')
            meu_id = _padrao(enum, aparelho)
            _ok(_metodo(aparelho, 3, ctypes.POINTER(_GUID), wintypes.DWORD, ctypes.c_void_p,
                        ctypes.POINTER(ctypes.c_void_p))(
                ctypes.byref(IID_IAudioClient), CLSCTX_ALL, None, ctypes.byref(cliente)), 'Activate')
            _ok(_metodo(cliente, 8, ctypes.POINTER(ctypes.c_void_p))(ctypes.byref(formato)), 'GetMixFormat')
            fmt = ctypes.cast(formato, ctypes.POINTER(_Formato)).contents
            taxa, canais, bloco, bits = fmt.nSamplesPerSec, fmt.nChannels, fmt.nBlockAlign, fmt.wBitsPerSample
            eh_float = fmt.wFormatTag == WAVE_FORMAT_IEEE_FLOAT
            if fmt.wFormatTag == WAVE_FORMAT_EXTENSIBLE:
                import uuid
                sub = bytes((ctypes.c_ubyte * 16).from_address(formato.value + 24))
                eh_float = str(uuid.UUID(bytes_le=sub)) == SUBTIPO_FLOAT
            if not eh_float and bits not in (16, 32):
                raise SemSom(f'formato do aparelho sem suporte ({bits} bits)')
            _ok(_metodo(cliente, 3, ctypes.c_int, wintypes.DWORD, ctypes.c_longlong, ctypes.c_longlong,
                        ctypes.c_void_p, ctypes.c_void_p)(
                AUDCLNT_SHAREMODE_SHARED, AUDCLNT_STREAMFLAGS_LOOPBACK, 10_000_000, 0, formato, None), 'Initialize')
            _ok(_metodo(cliente, 14, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p))(
                ctypes.byref(IID_IAudioCaptureClient), ctypes.byref(captura)), 'GetService')
            _ok(_metodo(cliente, 10)(), 'Start')
            self.aparelho = {'taxa': taxa, 'canais': canais, 'bits': bits, 'float': eh_float}
            log.info('som do PC: aberto (%d Hz, %d canais, %s)', taxa, canais, 'float' if eh_float else f'{bits} bits')
            self._aberto.set()

            proximo = _metodo(captura, 5, ctypes.POINTER(wintypes.UINT))
            pegar = _metodo(captura, 3, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(wintypes.UINT),
                            ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p, ctypes.c_void_p)
            devolver = _metodo(captura, 4, wintypes.UINT)
            reamostrar = Reamostrador(taxa, canais)
            tipo = np.float32 if eh_float else (np.int16 if bits == 16 else np.int32)
            escala = 1.0 if eh_float else float(2 ** (bits - 1))
            inicio = conferido = time.monotonic()
            entregue = 0  # quadros (na taxa do aparelho) já entregues, contando o silêncio completado
            saida = bytearray()
            tamanho = int(PEDACO_S * TAXA) * 2
            n, dados, quadros, flags = wintypes.UINT(), ctypes.c_void_p(), wintypes.UINT(), wintypes.DWORD()
            while not self._parar.is_set():
                time.sleep(0.03)
                pedacos = []
                _ok(proximo(ctypes.byref(n)), 'GetNextPacketSize')
                while n.value:
                    _ok(pegar(ctypes.byref(dados), ctypes.byref(quadros), ctypes.byref(flags), None, None), 'GetBuffer')
                    q = quadros.value
                    if flags.value & AUDCLNT_BUFFERFLAGS_SILENT or not dados.value:
                        pedacos.append(np.zeros(q * canais, dtype=np.float32))
                    else:
                        bruto = np.frombuffer(ctypes.string_at(dados.value, q * bloco), dtype=tipo)
                        pedacos.append(bruto.astype(np.float32) / escala)
                    _ok(devolver(q), 'ReleaseBuffer')
                    entregue += q
                    _ok(proximo(ctypes.byref(n)), 'GetNextPacketSize')
                agora = time.monotonic()
                if pedacos:
                    inicio = agora - entregue / taxa  # o relógio segue o do aparelho
                else:
                    # Nada tocando: o Windows não entrega nada. Completa o silêncio pelo
                    # relógio, com 200 ms de folga (o pacote atrasado não vira silêncio).
                    devido = int((agora - inicio) * taxa)
                    if devido - entregue > 0.2 * taxa:
                        falta = devido - entregue - int(0.1 * taxa)
                        pedacos.append(np.zeros(falta * canais, dtype=np.float32))
                        entregue += falta
                    # O aparelho padrão mudou (o fone foi ligado)? Reabre no novo.
                    if agora - conferido > 2:
                        conferido = agora
                        if _padrao(enum) != meu_id:
                            raise _Trocou()
                if pedacos:
                    saida += reamostrar(np.concatenate(pedacos))
                while len(saida) >= tamanho:
                    pedaco, saida = bytes(saida[:tamanho]), saida[tamanho:]
                    try:
                        laco.call_soon_threadsafe(fila.put_nowait, pedaco)
                    except RuntimeError:  # o laço fechou
                        return
        finally:
            if cliente:
                _metodo(cliente, 11)()  # Stop
            _soltar(captura)
            _soltar(cliente)
            _soltar(aparelho)
            _soltar(enum)
            if formato:
                ole.CoTaskMemFree(formato)
            if self._aberto.is_set():
                log.info('som do PC: fechado')
