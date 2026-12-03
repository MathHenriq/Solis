"""A câmera do PC, sob demanda ("Solis, olha isso na minha mão"): abre só no
instante da foto e fecha em seguida. Enquanto está aberta, a luz da câmera
acende e o Solis mostra "Câmera ligada" na conversa e na ilha da voz; a foto
aparece na conversa, pra ele ver o que o Solis viu. Nunca abre sozinha: só por
um pedido dele (olhos.olhar_camera).

Ligada por padrão (Configurações → Olhos); desligada, nenhum cérebro abre.
Pelo OpenCV (o da pilha do Solis). SOLIS_CAMERA_TESTE (o caminho de uma
imagem): a "foto" é ela, e a câmera de verdade nem abre (os testes e as
medições)."""
from __future__ import annotations

import logging
import os
import threading
import time
from pathlib import Path

from . import banco

log = logging.getLogger('solis.camera')

# A exposição automática começa escura: os quadros do primeiro segundo saem
# pretos ou estourados em muita webcam. Depois dele, o mais nítido dos últimos.
AQUECER_S = 1.0
DEPOIS_S = 0.5
LARGURA, ALTURA = 1280, 720
_trava = threading.Lock()
_aberta_desde: float | None = None


class SemCamera(Exception):
    """A câmera não abriu ou não mandou imagem (o texto diz por quê)."""


def ligada() -> bool:
    """Ligada até ele desligar (ajuste 'camera_ligada')."""
    valor = banco.ajuste('camera_ligada')
    return (valor is None or bool(valor)) and (os.name == 'nt' or bool(_teste()))


def ligar(valor: bool) -> bool:
    banco.guardar_ajuste('camera_ligada', bool(valor))
    return ligada()


def aberta() -> bool:
    return _aberta_desde is not None


def _teste() -> str:
    return os.environ.get('SOLIS_CAMERA_TESTE', '')


def _nitidez(quadro) -> float:
    import cv2
    cinza = cv2.cvtColor(quadro, cv2.COLOR_BGR2GRAY)
    return float(cv2.Laplacian(cinza, cv2.CV_64F).var())


def _abrir(indice: int):
    import cv2
    # Media Foundation primeiro (o padrão do Windows); o DirectShow abre câmera
    # que o MSMF recusa.
    for api in (cv2.CAP_MSMF, cv2.CAP_DSHOW):
        cap = cv2.VideoCapture(indice, api)
        if cap.isOpened():
            return cap
        cap.release()
    raise SemCamera('a câmera não abriu (outro programa pode estar usando ela, ou o Windows bloqueou o acesso '
                    'em Configurações → Privacidade → Câmera)')


def fotografar(indice: int | None = None) -> bytes:
    """Uma foto (JPEG): abre, espera a exposição acertar, guarda o quadro mais
    nítido e fecha. Bloqueia (rode numa thread)."""
    global _aberta_desde
    with _trava:
        _aberta_desde = time.time()
        try:
            if _teste():
                time.sleep(0.2)
                return Path(_teste()).read_bytes()
            return _fotografar(int(banco.ajuste('camera_indice') or 0) if indice is None else indice)
        finally:
            _aberta_desde = None


def _fotografar(indice: int) -> bytes:
    import cv2
    inicio = time.monotonic()
    cap = _abrir(indice)
    try:
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, LARGURA)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, ALTURA)
        aberta_em = time.monotonic()
        quadros = []
        while time.monotonic() - aberta_em < AQUECER_S + DEPOIS_S:
            ok, quadro = cap.read()
            if ok and quadro is not None:
                quadros.append((time.monotonic() - aberta_em, quadro))
    finally:
        cap.release()
    bons = [q for t, q in quadros if t >= AQUECER_S] or [q for _, q in quadros[-3:]]
    if not bons:
        raise SemCamera('a câmera abriu mas não mandou imagem')
    melhor = max(bons, key=_nitidez)
    ok, jpg = cv2.imencode('.jpg', melhor, [cv2.IMWRITE_JPEG_QUALITY, 90])
    if not ok:
        raise SemCamera('não consegui gravar a foto')
    log.info('câmera: %d quadros, foto em %.2f s', len(quadros), time.monotonic() - inicio)
    return jpg.tobytes()
