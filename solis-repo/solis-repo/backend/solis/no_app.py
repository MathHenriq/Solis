"""O servidor dentro do app instalado (src-tauri/src/lib.rs): `python -m solis.no_app`.

O app segura a ponta de uma ligação com o servidor (o stdin dele). Quando o app
fecha, ou trava, ou é morto, o Windows solta essa ponta, e o servidor desliga
com calma: fecha o navegador dele e as sessões ao vivo, e não deixa nada seu na
porta. Os programas que o Solis abriu a pedido (um Word) seguem abertos.
"""
from __future__ import annotations

import os
import sys
import threading
import time

import uvicorn

PORTA = 8765
# Se o desligar com calma travar, sai assim mesmo (o instalador espera por isso
# pra trocar os arquivos numa atualização).
LIMITE_S = 8


def separar_ligacao() -> int:
    """Guarda a ligação com o app e põe o NUL no lugar do stdin: os programas
    que o servidor abre herdariam a ligação, e esperariam por ela pra sempre."""
    ligacao = os.dup(0)
    nada = os.open(os.devnull, os.O_RDONLY)
    os.dup2(nada, 0)
    os.close(nada)
    return ligacao


def esperar_o_app(ligacao: int, desligar, sair=os._exit, limite: float = LIMITE_S) -> None:
    """Fica parado até o app soltar a ligação; então desliga o servidor."""
    try:
        while os.read(ligacao, 1024):
            pass
    except OSError:
        pass
    desligar()
    time.sleep(limite)
    sair(0)


def main() -> None:
    # quedas.py: no app, subir de novo sem ter saído com calma é queda. No desenvolvimento não (backend/junto.mjs diz 0).
    os.environ.setdefault('SOLIS_NO_APP', '1')
    porta = int(sys.argv[1]) if len(sys.argv) > 1 else PORTA
    ligacao = separar_ligacao()
    servidor = uvicorn.Server(uvicorn.Config(
        'solis.main:app', host='127.0.0.1', port=porta, access_log=False,
        timeout_graceful_shutdown=2))

    def desligar() -> None:
        servidor.should_exit = True

    threading.Thread(target=esperar_o_app, args=(ligacao, desligar), daemon=True).start()
    servidor.run()


if __name__ == '__main__':
    main()
