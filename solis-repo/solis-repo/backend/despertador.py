"""O despertador do Solis: liga o PC de casa pela rede quando o servidor pede.

Roda em qualquer coisa que fique ligada na rede de casa (um Raspberry, um
celular velho com o Termux, outro PC), com o Python 3 e mais nada: liga pro
servidor do Solis (de saída, nada aberto pra internet), espera o pedido e manda
o "pacote mágico" pra placa de rede do PC. Ver solis/acordar.py.

    python despertador.py https://endereco-do-servidor SENHA_DO_DESPERTADOR [nome]

A senha do despertador está no PC, em Configurações → Servidor (ela só abre a
rota do despertador; não é a senha do servidor). Também lê SOLIS_SERVIDOR_URL e
SOLIS_DESPERTADOR_SENHA.
"""
from __future__ import annotations  # roda até no Python 3.7 de aparelho velho

import json
import os
import re
import socket
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

PORTAS = (9, 7)
VEZES = 3
ESPERA_MAX = 60


def pacote(mac: str) -> bytes:
    puro = re.sub(r'[^0-9a-fA-F]', '', mac or '')
    if len(puro) != 12:
        raise ValueError(f'não é um MAC: {mac!r}')
    return b'\xff' * 6 + bytes.fromhex(puro) * 16


def enviar(mac: str, broadcast: str | None = None) -> int:
    dados = pacote(mac)
    alvos = [a for a in dict.fromkeys([broadcast, '255.255.255.255']) if a]
    enviados = 0
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(VEZES):
            for alvo in alvos:
                for porta in PORTAS:
                    try:
                        s.sendto(dados, (alvo, porta))
                        enviados += 1
                    except OSError:
                        pass
    return enviados


def dizer(texto: str) -> None:
    print(time.strftime('%d/%m %H:%M:%S'), texto, flush=True)


def rodar(base: str, senha: str, nome: str) -> None:
    base = base.rstrip('/')
    if not base.startswith(('http://', 'https://')):
        base = 'https://' + base
    feito, espera, avisou = None, 2.0, False
    while True:
        url = f'{base}/despertador/espera?nome={quote(nome)}' + (f'&feito={quote(feito)}' if feito else '')
        try:
            pedido = Request(url, headers={'Authorization': f'Bearer {senha}', 'User-Agent': 'solis-despertador'})
            with urlopen(pedido, timeout=40) as r:
                dados = json.load(r)
            if not avisou:
                dizer(f'De pé, esperando o servidor ({base}).')
                avisou = True
            espera, feito = 2.0, None
            acordar = dados.get('acordar')
            if acordar:
                n = enviar(acordar['mac'], acordar.get('broadcast'))
                dizer(f'O servidor pediu: mandei o sinal de ligar o PC ({n} pacotes).')
                feito = str(acordar.get('id') or '') or None
            continue
        except HTTPError as e:
            if e.code in (401, 403):
                dizer('O servidor recusou a senha do despertador (confira em Configurações → Servidor, no PC).')
                espera = ESPERA_MAX
            else:
                dizer(f'O servidor respondeu {e.code}; tento de novo.')
        except (URLError, OSError, ValueError) as e:
            dizer(f'Sem o servidor ({getattr(e, "reason", e)}); tento de novo em {espera:.0f} s.')
            avisou = False
        time.sleep(espera)
        espera = min(ESPERA_MAX, espera * 2)


if __name__ == '__main__':
    argumentos = sys.argv[1:]
    base = argumentos[0] if argumentos else os.environ.get('SOLIS_SERVIDOR_URL', '')
    senha = argumentos[1] if len(argumentos) > 1 else os.environ.get('SOLIS_DESPERTADOR_SENHA', '')
    nome = argumentos[2] if len(argumentos) > 2 else (socket.gethostname() or 'despertador')
    if not base or not senha:
        print(__doc__)
        sys.exit(2)
    try:
        rodar(base, senha, nome)
    except KeyboardInterrupt:
        pass
