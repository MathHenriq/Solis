"""Ligar o PC pela rede (Wake-on-LAN), 03/12/2026: "Solis, liga o PC".

O Solis do celular pensa no servidor; o PC de casa é o corpo dele
(corpo_remoto.py). Quando o PC está dormindo, alguém dentro da rede de casa
precisa mandar o "pacote mágico" pra placa de rede dele: medido em 03/12/2026,
a internet de casa passa por CGNAT (o salto depois do roteador é um 10.x) e o
roteador da operadora (ARRIS) não acorda nada, então o sinal não chega de fora.

Três peças, todas aqui:

1. **O PC se apresenta** com a placa que acorda (o MAC, a rede, se é cabo e se
   o "pacote mágico" está ligado nela) quando liga no servidor; o servidor guarda.
2. **O despertador** (backend/despertador.py, só a biblioteca do Python): roda em
   qualquer coisa sempre ligada em casa, liga pro servidor (de saída, como o PC;
   nada aberto pra internet) e fica esperando. Com uma senha só dele, que só abre
   a rota dele (nuvem.token_do_despertador). Se o próprio servidor estiver na rede
   de casa, ele mesmo manda.
3. **O servidor espera o PC voltar** e segue: as ferramentas do PC dormindo
   continuam oferecidas, e corpo_remoto.chamar acorda antes de pedir.

Por cabo funciona; por Wi-Fi quase nunca (a placa desliga dormindo). Do
"suspender" volta sempre; do "desligar" depende da BIOS.
"""
from __future__ import annotations

import asyncio
import hashlib
import ipaddress
import json
import logging
import os
import re
import socket
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone

from . import banco

log = logging.getLogger('solis.acordar')

PORTAS = (9, 7)
VEZES = 3            # cada pacote vai 3 vezes (UDP pode perder um)
ESPERA_S = 90        # quanto o servidor espera o PC voltar depois do sinal
VISTO_S = 60         # despertador que perguntou há até isso está de pé
PEDIDO_VALE_S = 30   # o pedido fica valendo pro despertador que perguntar logo depois
DE_NOVO_S = 120      # o sinal deu em nada: não espera tudo de novo a cada pedido
CONFIRMA_S = 10      # o despertador de pé confirma o pedido em ~1 s; sem isso, ele caiu
ESPERA_DESPERTADOR_S = 25  # o despertador pergunta e espera até isso (long-poll)
CHAVE = 'acordar_pc'

_MAC = re.compile(r'^[0-9a-f]{12}$')


# — O pacote ———————————————————————————————————————————————————————————————————————

def mac(valor: str) -> str:
    """"AA-BB-CC-DD-EE-FF" (como o Windows mostra), "aa:bb:..." ou "aabb...": o
    MAC em "AA:BB:CC:DD:EE:FF". ValueError se não é um MAC."""
    puro = re.sub(r'[^0-9a-fA-F]', '', valor or '').lower()
    if not _MAC.match(puro) or puro in ('0' * 12, 'f' * 12):
        raise ValueError(f'não é um MAC: {valor!r}')
    return ':'.join(puro[i:i + 2] for i in range(0, 12, 2)).upper()


def pacote(valor: str) -> bytes:
    """O pacote mágico: 6 bytes FF e o MAC 16 vezes (102 bytes)."""
    return b'\xff' * 6 + bytes.fromhex(mac(valor).replace(':', '')) * 16


def enviar(valor: str, broadcast: str | None = None, portas=PORTAS, vezes: int = VEZES) -> int:
    """Manda o pacote pra rede daqui (o broadcast da rede e o geral). Quantos foram."""
    dados = pacote(valor)
    alvos = [a for a in dict.fromkeys([broadcast, '255.255.255.255']) if a]
    enviados = 0
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for _ in range(vezes):
            for alvo in alvos:
                for porta in portas:
                    try:
                        s.sendto(dados, (alvo, porta))
                        enviados += 1
                    except OSError as e:  # uma rede sem rota pro broadcast não tira as outras
                        log.info('acordar: não mandou pra %s:%s (%s)', alvo, porta, e)
    return enviados


# — No PC: a placa que acorda ————————————————————————————————————————————————————

# A placa ligada agora, o cabo antes do Wi-Fi; as palavras do Windows não mudam
# com a língua (PhysicalMediaType "802.3" é cabo; "*WakeOnMagicPacket" é a chave).
_PLACA_PS = r"""
$a = Get-NetAdapter -Physical | Where-Object { $_.Status -eq 'Up' } |
  Sort-Object @{e={ $_.PhysicalMediaType -ne '802.3' }}, ifIndex | Select-Object -First 1
if (-not $a) { '{}'; exit }
$ip = Get-NetIPAddress -InterfaceIndex $a.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | Select-Object -First 1
$gw = (Get-NetRoute -InterfaceIndex $a.ifIndex -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue |
  Sort-Object RouteMetric | Select-Object -First 1).NextHop
$gwmac = $null
if ($gw) { $gwmac = (Get-NetNeighbor -InterfaceIndex $a.ifIndex -IPAddress $gw -ErrorAction SilentlyContinue).LinkLayerAddress }
$wol = (Get-NetAdapterAdvancedProperty -Name $a.Name -RegistryKeyword '*WakeOnMagicPacket' -ErrorAction SilentlyContinue).RegistryValue
[pscustomobject]@{ placa = $a.InterfaceDescription; mac = $a.MacAddress; meio = $a.PhysicalMediaType;
  ip = $ip.IPAddress; prefixo = $ip.PrefixLength; gateway_mac = $gwmac; magico = $wol } | ConvertTo-Json -Compress
"""
_placa: tuple[float, dict | None] | None = None
PLACA_VALE_S = 600


def _ler_placa() -> dict | None:
    if os.name != 'nt':
        return None
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-Command', _PLACA_PS],
                           capture_output=True, text=True, timeout=20,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        bruto = json.loads((r.stdout or '').strip() or '{}')
    except (OSError, subprocess.TimeoutExpired, ValueError) as e:
        log.info('acordar: não li a placa de rede (%s)', e)
        return None
    if not bruto.get('mac'):
        return None
    try:
        info = {'mac': mac(bruto['mac']), 'placa': str(bruto.get('placa') or '')[:80],
                'cabo': bruto.get('meio') == '802.3'}
    except ValueError:
        return None
    if bruto.get('ip') and bruto.get('prefixo') is not None:
        try:
            rede = ipaddress.IPv4Network(f'{bruto["ip"]}/{bruto["prefixo"]}', strict=False)
            info['broadcast'] = str(rede.broadcast_address)
        except ValueError:
            pass
    try:
        info['rede'] = _rede(bruto.get('gateway_mac'))
    except ValueError:
        pass
    magico = bruto.get('magico')
    magico = magico[0] if isinstance(magico, list) and magico else magico
    info['magico'] = None if magico is None else str(magico) == '1'
    return info


def minha_placa(forcar: bool = False) -> dict | None:
    """A placa deste PC que acorda: mac, placa, cabo, magico (o "pacote mágico"
    ligado nela; None se a placa não diz), broadcast e rede (a marca da rede de
    casa: o MAC do roteador, embaralhado). Lida uma vez a cada 10 min."""
    global _placa
    agora = time.monotonic()
    if not forcar and _placa and agora - _placa[0] < PLACA_VALE_S:
        return _placa[1]
    _placa = (agora, _ler_placa())
    return _placa[1]


def _rede(gateway_mac: str | None) -> str:
    """A marca da rede: o MAC do roteador embaralhado (o servidor compara se está
    na mesma casa sem guardar o do roteador)."""
    return hashlib.sha256(mac(gateway_mac or '').encode()).hexdigest()[:16]


def _rede_daqui() -> str | None:
    """A marca da rede onde este Solis está (no Linux, pelo /proc; no Windows, pela
    placa, lida no fundo: o PowerShell leva 1 a 2 s e isto roda no meio do pedido)."""
    if os.name == 'nt':
        if _placa is None or time.monotonic() - _placa[0] >= PLACA_VALE_S:
            threading.Thread(target=minha_placa, kwargs={'forcar': True}, daemon=True).start()
        return ((_placa[1] if _placa else None) or {}).get('rede')
    try:
        with open('/proc/net/route') as f:
            linhas = f.read().splitlines()[1:]
        gateway = next(c[2] for c in (linha.split() for linha in linhas) if len(c) > 2 and c[1] == '00000000')
        ip = socket.inet_ntoa(bytes.fromhex(gateway)[::-1])
        with open('/proc/net/arp') as f:
            for linha in f.read().splitlines()[1:]:
                c = linha.split()
                if c and c[0] == ip:
                    return _rede(c[3])
    except (OSError, StopIteration, ValueError):
        pass
    return None


# — No servidor: o PC que sabe acordar ———————————————————————————————————————————

def guardar_pc(nome: str, info: dict, capacidades: dict) -> None:
    """O PC ligou no servidor e disse a placa: guarda (vale enquanto ele dormir)."""
    try:
        limpo = {'mac': mac(str(info.get('mac') or '')), 'pc': str(nome or 'PC')[:60],
                 'placa': str(info.get('placa') or '')[:80], 'cabo': bool(info.get('cabo')),
                 'magico': info.get('magico') if info.get('magico') in (True, False) else None,
                 'broadcast': str(info.get('broadcast') or '')[:15] or None,
                 'rede': str(info.get('rede') or '')[:16] or None,
                 'capacidades': {k: bool(capacidades.get(k)) for k in ('terminal', 'tela', 'arquivos')},
                 'visto': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    except ValueError:
        return
    banco.guardar_ajuste(CHAVE, limpo)


def do_pc() -> dict | None:
    return banco.ajuste(CHAVE)


# — Os despertadores (a rota /despertador/espera) ————————————————————————————————

_esperando: set[asyncio.Future] = set()
_vistos: dict[str, float] = {}
_pedido: dict | None = None      # o último pedido, pro despertador que perguntar logo depois
_feitos: dict[str, str] = {}     # id do pedido → quem mandou o sinal
_tentou: dict = {}               # o último sinal que deu em nada


def despertadores() -> list[str]:
    """Os despertadores de pé agora (perguntaram há até VISTO_S)."""
    agora = time.monotonic()
    return sorted(n for n, t in _vistos.items() if agora - t < VISTO_S)


async def esperar_pedido(nome: str, feito: str | None = None, ate: float = ESPERA_DESPERTADOR_S) -> dict | None:
    """O despertador pergunta: devolve o pedido de acordar ({id, mac, broadcast})
    assim que houver, ou None depois de `ate` segundos. `feito`: o id do pedido
    que ele acabou de mandar (a tela diz quem mandou)."""
    nome = (nome or 'despertador')[:40]
    _vistos[nome] = time.monotonic()
    if feito and _pedido and feito == _pedido['id']:
        _feitos.setdefault(feito, nome)
    elif _pedido and time.monotonic() - _pedido['quando'] < PEDIDO_VALE_S and _pedido['id'] not in _feitos:
        return _sem_quando(_pedido)
    futuro = asyncio.get_running_loop().create_future()
    _esperando.add(futuro)
    try:
        return await asyncio.wait_for(futuro, ate)
    except asyncio.TimeoutError:
        return None
    finally:
        # Sem marcar de novo aqui: o despertador que morreu no meio da espera
        # continuaria "de pé" até o fim dela (medido em 03/12/2026: até 85 s).
        _esperando.discard(futuro)


def _sem_quando(p: dict) -> dict:
    return {k: v for k, v in p.items() if k != 'quando'}


def _pedir(info: dict) -> str:
    global _pedido
    _pedido = {'id': uuid.uuid4().hex[:10], 'mac': info['mac'], 'broadcast': info.get('broadcast'),
               'quando': time.monotonic()}
    for futuro in list(_esperando):
        if not futuro.done():
            futuro.set_result(_sem_quando(_pedido))
    return _pedido['id']


# — Ligar ————————————————————————————————————————————————————————————————————————

class NaoAcorda(Exception):
    """Não deu pra acordar o PC (o motivo, pra dizer ao Matheus)."""


DESPERTADOR = 'pelo despertador '
DAQUI = 'pelo próprio servidor (na mesma rede)'


def caminhos(info: dict | None = None) -> list[str]:
    """Por onde o sinal sai agora: os despertadores de pé e, se este Solis está
    na mesma rede do PC, daqui mesmo."""
    info = info if info is not None else do_pc()
    if not info:
        return []
    saida = [f'{DESPERTADOR}{n}' for n in despertadores()]
    if info.get('rede') and _rede_daqui() == info['rede']:
        saida.append(DAQUI)
    return saida


def conhece() -> bool:
    """O servidor sabe qual é o PC (ele já se apresentou): "liga o PC" fica
    oferecido, nem que seja pra dizer por que não dá."""
    return do_pc() is not None


def pode() -> bool:
    """Dá pra tentar acordar o PC agora (o corpo oferece as ferramentas dele dormindo)."""
    info = do_pc()
    return bool(info) and bool(caminhos(info)) and not _deu_em_nada()


def _deu_em_nada() -> bool:
    return bool(_tentou) and time.monotonic() - _tentou.get('quando', 0) < DE_NOVO_S


def capacidades_dormindo() -> dict | None:
    """O que o PC oferecia antes de dormir (se dá pra acordá-lo), pro corpo."""
    if not pode():
        return None
    info = do_pc() or {}
    return {**(info.get('capacidades') or {}), 'pc': info.get('pc') or 'PC', 'dormindo': True}


def _motivo_sem_caminho(info: dict) -> str:
    return (f'O {info.get("pc") or "PC"} está desligado e nada na rede de casa pode mandar o sinal pra ligá-lo: o '
            'despertador (backend/despertador.py, num aparelho sempre ligado em casa) não está de pé. De fora '
            'de casa o sinal não chega sozinho (a internet de casa passa por CGNAT).')


async def ligar(conversa: int | None = None, esperar: bool = True, espera_s: float = ESPERA_S,
                forcar: bool = False) -> str:
    """Acorda o PC e espera ele voltar ao servidor. O texto diz o que aconteceu;
    NaoAcorda com o motivo se não deu. `forcar`: o Matheus pediu ("liga o PC"),
    então tenta mesmo logo depois de um sinal que deu em nada (o acordar sozinho,
    no meio de outra ferramenta, espera DE_NOVO_S)."""
    from . import corpo_remoto
    if corpo_remoto.conectado():
        return f'O {corpo_remoto.conectado().get("pc") or "PC"} já está ligado.'
    info = do_pc()
    if not info:
        raise NaoAcorda('Não sei acordar o PC: ele ainda não se apresentou ao servidor com a placa de rede. Ligue o '
                        'PC uma vez com "Deixar o servidor usar este PC" (Configurações → Servidor).')
    if _deu_em_nada() and not forcar:
        raise NaoAcorda(_tentou.get('motivo') or 'O sinal de ligar acabou de dar em nada.')
    por = caminhos(info)
    if not por:
        raise NaoAcorda(_motivo_sem_caminho(info))
    id_ = _pedir(info) if any(p.startswith(DESPERTADOR) for p in por) else None
    daqui = DAQUI in por
    if daqui:
        await asyncio.to_thread(enviar, info['mac'], info.get('broadcast'))
    nome = info.get('pc') or 'PC'
    banco.registrar_acao(conversa, 'ligar_pc', {'pc': nome}, 'sinal de ligar pela rede ' + ', '.join(por), True)
    log.info('acordar: sinal pro %s %s', nome, ', '.join(por))
    if not esperar:
        return f'Mandei o sinal de ligar o {nome} ({", ".join(por)}).'
    t0 = time.monotonic()
    while time.monotonic() - t0 < espera_s:
        if corpo_remoto.conectado():
            _tentou.clear()
            return f'Liguei o {nome}: voltou em {time.monotonic() - t0:.0f} s.'
        if id_ and not daqui and id_ not in _feitos and time.monotonic() - t0 > CONFIRMA_S:
            quais = ', '.join(p.removeprefix(DESPERTADOR) for p in por)
            motivo = (f'O despertador ({quais}) não pegou o pedido de ligar o {nome} em {CONFIRMA_S:.0f} s: ele '
                      'está ligado e com internet?')
            _tentou.update(quando=time.monotonic(), motivo=motivo)
            raise NaoAcorda(motivo)
        await asyncio.sleep(0.5)
    quem = _feitos.get(id_) if id_ else None
    dica = ('' if info.get('cabo') else ' Ele estava no Wi-Fi: por Wi-Fi a placa quase nunca acorda; ligue o cabo.')
    if info.get('magico') is False:
        dica += ' O "pacote mágico" está desligado na placa dele.'
    motivo = (f'Mandei o sinal de ligar o {nome}' + (f' (o despertador {quem} mandou)' if quem else f' ({", ".join(por)})')
              + f', mas ele não voltou em {espera_s:.0f} s. Do "suspender" ele volta; desligado de vez, depende da '
              'BIOS.' + dica)
    _tentou.update(quando=time.monotonic(), motivo=motivo)
    raise NaoAcorda(motivo)


# — A ferramenta (corpo.py) ——————————————————————————————————————————————————————

DESCRICAO = ('Liga o PC do Matheus pela rede (acorda do "suspender") e espera ele voltar, uns 10 a 30 s. Use '
             'quando ele pedir pra ligar ou acordar o PC; pra usar o PC (terminal, arquivos, tela) não precisa: as '
             'ferramentas dele já acordam o PC sozinhas.')
PARAMETROS = {'type': 'object', 'properties': {}, 'required': []}


async def ferramenta(args: dict, ctx) -> str:
    from . import corpo_remoto
    info = do_pc()
    marcar = getattr(ctx, 'marcar', None)
    if info and corpo_remoto.conectado() is None and marcar:
        marcar('buscando', ferramenta='mcp__solis__ligar_pc', alvo=info.get('pc') or 'PC')  # "Ligando o PC…"
    try:
        return await ligar(getattr(ctx, 'conversa', None), forcar=True)
    except NaoAcorda as e:
        return str(e)
