"""A memória da tela: o último minuto da tela, só na memória do programa (nunca
no disco, nunca na rede), pra ele perguntar depois ("o que era aquele erro que
apareceu agora há pouco?"). Só quando ele pergunta é que os quadros vão pro
modelo de visão (visao.py), como a foto da câmera.

Desligada até ele ligar (Configurações → Olhos); desligar apaga o que estava
guardado. Enquanto ligada, a tela da conversa mostra que está ligada.

A cada INTERVALO_S, um print de cada monitor, reduzido; igual ao anterior
daquele monitor (a miniatura cinza quase não mudou), só estica o tempo dele.
Fica de fora: o gerenciador de senhas e a janela anônima do navegador (o
quadro nem é tirado), e a janela do próprio Solis não conta como "o que
apareceu"."""
from __future__ import annotations

import asyncio
import io
import logging
import os
import time
from collections import deque
from dataclasses import dataclass

from . import banco, tela

log = logging.getLogger('solis.memoria_tela')

INTERVALO_S = 2.0
JANELA_S = 60
LADO = 1366          # a largura guardada (a mesma do print que o Claude vê)
QUALIDADE = 70
QUADROS_MAX = 40     # ~4 a 8 MB no pior caso (a tela mudando o tempo todo)
PARECIDO = 2.0       # diferença média (0-255) na miniatura 32x18 abaixo da qual é a mesma tela
PROGRAMAS_FORA = {'keepass.exe', 'keepassxc.exe', '1password.exe', 'bitwarden.exe', 'lastpass.exe',
                  'dashlane.exe', 'nordpass.exe', 'enpass.exe'}
TITULOS_FORA = ('inprivate', 'incognito', 'anônima', 'anonima', 'navegação privada', 'private browsing')


@dataclass
class Quadro:
    monitor: int
    desde: float
    ate: float
    jpg: bytes
    programa: str       # o que está no meio do monitor (processo.exe)
    titulo: str
    assinatura: bytes


class Memoria:
    def __init__(self):
        self.quadros: deque[Quadro] = deque()

    def guardar(self, monitor: int, imagem, programa: str, titulo: str, agora: float | None = None) -> bool:
        """Guarda o print (PIL) do monitor, se mudou. True se entrou um quadro novo."""
        agora = time.time() if agora is None else agora
        assinatura = _assinatura(imagem)
        ultimo = next((q for q in reversed(self.quadros) if q.monitor == monitor), None)
        if ultimo is not None and ultimo.ate >= agora - 3 * INTERVALO_S and _diferenca(ultimo.assinatura, assinatura) < PARECIDO:
            ultimo.ate = agora
            self._podar(agora)
            return False
        self.quadros.append(Quadro(monitor, agora, agora, _jpg(imagem), programa, titulo, assinatura))
        self._podar(agora)
        return True

    def _podar(self, agora: float) -> None:
        while self.quadros and (self.quadros[0].ate < agora - JANELA_S or len(self.quadros) > QUADROS_MAX):
            self.quadros.popleft()

    def recentes(self, segundos: float, agora: float | None = None, maximo: int = 4) -> list[Quadro]:
        """Os quadros dos últimos `segundos`, sem os do Solis (a menos que só
        haja eles), os mais novos; no máximo `maximo`, em ordem de tempo."""
        agora = time.time() if agora is None else agora
        janela = [q for q in self.quadros if q.ate >= agora - segundos]
        fora_do_solis = [q for q in janela if q.programa not in tela.SOLIS]
        escolhidos = (fora_do_solis or janela)[-maximo:]
        return sorted(escolhidos, key=lambda q: q.desde)

    def limpar(self) -> None:
        self.quadros.clear()


_memoria = Memoria()


def _assinatura(imagem) -> bytes:
    return imagem.convert('L').resize((32, 18)).tobytes()


def _diferenca(a: bytes, b: bytes) -> float:
    return sum(abs(x - y) for x, y in zip(a, b)) / max(1, len(a))


def _jpg(imagem) -> bytes:
    img = imagem.convert('RGB')
    if img.width > LADO:
        img = img.resize((LADO, round(img.height * LADO / img.width)))
    saida = io.BytesIO()
    img.save(saida, 'JPEG', quality=QUALIDADE)
    return saida.getvalue()


def ligada() -> bool:
    return bool(banco.ajuste('memoria_tela')) and os.name == 'nt'


def ligar(valor: bool) -> bool:
    banco.guardar_ajuste('memoria_tela', bool(valor))
    if not valor:
        _memoria.limpar()
    return ligada()


def estado() -> dict:
    return {'ligada': ligada(), 'segundos': JANELA_S, 'quadros': len(_memoria.quadros)}


def _privado(programa: str, titulo: str) -> bool:
    """Senha, janela anônima, ou o que está na lista "proibido" (um banco, os
    programas e janelas que o Matheus pôs): nem o print é tirado."""
    from . import proibido
    t = titulo.lower()
    return (programa in PROGRAMAS_FORA or any(x in t for x in TITULOS_FORA)
            or proibido.da_janela(programa, titulo) is not None)


def prints() -> list[tuple[int, object, str, str]]:
    """(monitor, print, programa, título) de cada monitor agora, sem os que
    mostram coisa privada. Bloqueia (rode numa thread)."""
    from PIL import ImageGrab
    tela._dpi()
    saida = []
    ativo = tela.janela_ativa()
    for i, m in enumerate(tela.monitores(), 1):
        programa, titulo = tela.janela_em(m['x'] + m['largura'] // 2, m['y'] + m['altura'] // 2)
        if _privado(programa, titulo) or _privado(*ativo):
            continue
        imagem = ImageGrab.grab(bbox=(m['x'], m['y'], m['x'] + m['largura'], m['y'] + m['altura']), all_screens=True)
        saida.append((i, imagem, programa, titulo))
    return saida


def _guardar_agora() -> None:
    for monitor, imagem, programa, titulo in prints():
        _memoria.guardar(monitor, imagem, programa, titulo)


def recentes(segundos: float, maximo: int = 4) -> list[Quadro]:
    return _memoria.recentes(segundos, maximo=maximo)


def agora() -> list[Quadro]:
    """O que está na tela agora (um quadro por monitor, fora os do Solis se
    houver outro), sem guardar."""
    t = time.time()
    quadros = [Quadro(m, t, t, _jpg(img), p, ti, b'') for m, img, p, ti in prints()]
    fora = [q for q in quadros if q.programa not in tela.SOLIS]
    return fora or quadros


async def vigiar() -> None:
    """O laço da memória: um print por INTERVALO_S enquanto ligada."""
    while True:
        try:
            if ligada():
                await asyncio.to_thread(_guardar_agora)
            elif _memoria.quadros:
                _memoria.limpar()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001 — a tela bloqueada, um monitor saindo: tenta de novo depois
            log.debug('memória da tela: o print falhou', exc_info=True)
        await asyncio.sleep(INTERVALO_S)
