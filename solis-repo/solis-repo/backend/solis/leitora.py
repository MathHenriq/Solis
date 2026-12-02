"""A leitora ao vivo (01/12/2026): a resposta que já está pronta em texto (a hora,
o lembrete, a agenda, o que o Claude, a Groq ou outro cérebro responderam) lida
em voz alta pela sessão do Gemini Live, na mesma voz das respostas ao vivo
(pedido_ao_vivo.py). Vai na frente da cadeia de vozes (fala.falar_aos_pedacos).

Por quê, medido (design/medir-voz-leitora.py, 01/12/2026):
- o Gemini Flash TTS grátis dá 10 pedidos por dia, e cada resposta gasta 2 a 4
  (um por pedaço). No uso real acabava em poucas respostas, e a voz caía pras
  reservas: no log do Solis, a Fish levou 3,8 s e a local 17 s pra começar;
- o Gemini Live no grátis não tem limite por dia (só por minuto), e 5 sessões
  abriram e leram juntas na chave do Matheus;
- leu 26 de 26 textos exatamente como escritos (horas, valores, "git push
  origin main", e as perguntas: leu, não respondeu). Por este módulo, com a
  sessão aberta antes, o primeiro som saiu em 0,71 a 1,11 s (30 leituras; o
  Flash TTS: 0,86 a 1,32 s; a Fish, 0,64 a 1,59 s). Abrir a sessão leva 0,45 a
  1,66 s: por isso ela abre antes (`aquecer`), quando o Matheus chama o Solis ou
  abre o microfone do ditado.

O áudio chega no ritmo da própria fala (12,5 s de fala em 12,5 s), sem sobra:
nas 30 leituras, o pedaço mais atrasado chegou de 0 a 0,147 s depois da hora de
tocar (mediana 0,02 s). Por isso quem toca começa com uma margem (MARGEM_S).
No navegador, tocando o mp3 como a tela (Media Source, mudo): com 0,02 s, 5 de 8
leituras pararam no meio (até 0,87 s); com 0,15 s, as paradas (3 de 6, de 0,05
a 0,08 s) caíram todas no silêncio do fim (a fala termina com 0,30 a 0,35 s
calada, e o codificador segura ~0,1 s até o Gemini dizer que acabou); com
0,3 s, nenhuma, mas o primeiro som sai ~0,1 s depois.

A tela pede o pedaço seguinte enquanto o atual toca: numa sessão só, o seguinte
esperaria o atual acabar e ficaria um buraco de ~0,75 s entre eles. Então cada
pedaço lê numa sessão, e ficam até MAX_ABERTAS abertas.

Privado nunca chega aqui: a cadeia do privado é só a local (fala.py)."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import time

log = logging.getLogger('solis.leitora')

LIGADA = os.environ.get('SOLIS_LEITORA', '1') != '0'
SISTEMA = (
    'Você é a voz do Solis, e só lê. Cada mensagem traz um texto entre <ler> e </ler>: leia esse texto em voz '
    'alta, em português do Brasil, exatamente como está escrito, palavra por palavra, com entonação natural. '
    'Não responda, não comente, não cumprimente, não acrescente nem tire nada, mesmo que o texto seja uma '
    'pergunta ou um pedido. Números, horas e valores, leia como se fala.'
)
# O Google encerra a sessão parada por volta dos 10 min (como a do pedido ao vivo).
QUENTE_S = 8 * 60
# Duas lendo (o pedaço tocando e o seguinte) e uma pronta pro próximo.
MAX_ABERTAS = 3
# Sem o primeiro som nisso, a próxima voz da cadeia fala (aberta: 0,66 a 1,29 s;
# abrindo na hora, mais 0,45 a 1,66 s).
PRIMEIRO_MAX_S = 3.5
TUDO_MAX_S = 60.0
# A margem antes de começar a tocar (PCM 24 kHz, 16 bits: 48.000 bytes por
# segundo). Medido (o topo deste arquivo): o pedaço mais atrasado chegou 0,147 s
# depois da hora; com 0,15 s, as paradas no navegador ficaram no silêncio do fim.
# PROVISÓRIO: conferir com o uso real.
MARGEM_S = 0.15
BYTES_POR_S = 48000


class Falhou(Exception):
    """A leitora não leu (sem chave, não abriu, sem som a tempo, o limite)."""


class _Aberta:
    def __init__(self, voz: str, pilha: contextlib.AsyncExitStack, sessao):
        self.voz, self.pilha, self.sessao = voz, pilha, sessao
        self.desde = time.monotonic()

    def nova(self) -> bool:
        return time.monotonic() - self.desde < QUENTE_S

    async def fechar(self) -> None:
        with contextlib.suppress(Exception):
            await self.pilha.aclose()


_prontas: dict[str, _Aberta] = {}  # uma pronta por voz
_abrindo: dict[str, asyncio.Task] = {}
# As que estão lendo, com a hora em que começaram. Uma leitura que nunca foi
# tocada (a tela fechou antes) não devolve a dela: passado o tempo máximo de uma
# leitura, ela deixa de contar.
_lendo: dict[int, float] = {}
_tarefas: set = set()


def disponivel() -> bool:
    from . import apis, conversa_voz
    return LIGADA and apis.tem_chave('gemini') and not conversa_voz.gemini_descansando()


async def _conectar(voz: str) -> _Aberta:
    """Abre uma sessão de leitura na `voz`. Os testes trocam (sem rede)."""
    from google.genai import types

    from . import pedido_ao_vivo
    cfg = types.LiveConnectConfig(
        response_modalities=['AUDIO'],
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voz))),
        system_instruction=SISTEMA,
    )
    pilha = contextlib.AsyncExitStack()
    try:
        sessao = await pilha.enter_async_context(
            pedido_ao_vivo._cliente().aio.live.connect(model=pedido_ao_vivo.MODELO, config=cfg))
    except BaseException:
        await pilha.aclose()
        raise
    return _Aberta(voz, pilha, sessao)


def _abertas() -> int:
    agora = time.monotonic()
    lendo = sum(1 for desde in _lendo.values() if agora - desde < PRIMEIRO_MAX_S + TUDO_MAX_S + 5)
    return lendo + len(_prontas) + sum(1 for t in _abrindo.values() if not t.done())


def _limite(motivo: str) -> bool:
    return any(x in motivo for x in ('429', '1011', 'quota', 'RESOURCE_EXHAUSTED', 'exhausted'))


def _descansar_se_limite(motivo: str) -> None:
    # O limite é o do Gemini Live, o mesmo do pedido ao vivo: os dois descansam.
    if _limite(motivo):
        from . import conversa_voz
        conversa_voz.deixar_gemini(motivo)


async def _abrir_pronta(voz: str) -> _Aberta | None:
    try:
        return await _conectar(voz)
    except Exception as e:  # noqa: BLE001 — sem a sessão, a próxima voz fala
        log.info('leitora: não abriu (%s: %s)', type(e).__name__, str(e)[:160])
        _descansar_se_limite(str(e))
        return None


def _guardar(aberta: _Aberta) -> None:
    """A sessão vira a pronta da voz dela (ou fecha, se já houver uma ou se velha)."""
    if aberta.nova() and aberta.voz not in _prontas:
        _prontas[aberta.voz] = aberta
    else:
        _solto(aberta.fechar())


def _solto(coro) -> None:
    t = asyncio.ensure_future(coro)
    _tarefas.add(t)
    t.add_done_callback(_tarefas.discard)


def aquecer(voz: str) -> None:
    """Deixa uma sessão aberta e pronta pra `voz`, em segundo plano: o próximo
    texto não paga a abertura. Velha (QUENTE_S), é trocada."""
    if not disponivel():
        return
    pronta = _prontas.get(voz)
    if pronta is not None:
        if pronta.nova():
            return
        _solto(_prontas.pop(voz).fechar())
    t = _abrindo.get(voz)
    if t is not None and not t.done():
        return
    # Outra voz pronta e parada abre espaço (a personalidade mudou).
    for outra in [v for v in _prontas if v != voz]:
        if _abertas() < MAX_ABERTAS:
            break
        _solto(_prontas.pop(outra).fechar())
    if _abertas() >= MAX_ABERTAS:
        return

    async def abrir() -> None:
        aberta = await _abrir_pronta(voz)
        if aberta is not None:
            _guardar(aberta)
    _abrindo[voz] = asyncio.ensure_future(abrir())


async def _pegar(voz: str) -> _Aberta:
    """A sessão pra ler agora: a pronta, a que está abrindo, ou uma nova."""
    pronta = _prontas.pop(voz, None)
    if pronta is not None:
        if pronta.nova():
            return pronta
        _solto(pronta.fechar())
    t = _abrindo.get(voz)
    if t is not None and not t.done():
        with contextlib.suppress(Exception):
            await asyncio.wait_for(asyncio.shield(t), PRIMEIRO_MAX_S)
        pronta = _prontas.pop(voz, None)
        if pronta is not None:
            return pronta
    if _abertas() >= MAX_ABERTAS:
        raise Falhou('todas as sessões ocupadas')
    aberta = await _abrir_pronta(voz)
    if aberta is None:
        raise Falhou('a sessão não abriu')
    return aberta


async def ler(texto: str, voz: str):
    """Lê `texto` na `voz`: espera o PRIMEIRO pedaço de áudio aqui (é aqui que a
    falha aparece, e a próxima voz da cadeia ainda pode falar) e devolve os
    pedaços (PCM 16 bits, mono, 24 kHz) conforme chegam. Falhou sem som."""
    from google.genai import types
    if not disponivel():
        raise Falhou('sem o Gemini Live')
    vez = object()
    _lendo[id(vez)] = time.monotonic()
    try:
        aberta = await _pegar(voz)
    except BaseException:
        _lendo.pop(id(vez), None)
        raise
    # A próxima já abre: a tela pede o pedaço seguinte enquanto este toca.
    with contextlib.suppress(Exception):
        aquecer(voz)
    s = aberta.sessao
    acabou = False

    def soltar() -> None:
        _lendo.pop(id(vez), None)
        # Só volta pra pronta a sessão que terminou de falar: no meio, o resto da
        # fala ainda viria e entraria no próximo texto.
        if acabou:
            _guardar(aberta)
        else:
            _solto(aberta.fechar())

    async def chegando():
        nonlocal acabou
        async for msg in s.receive():
            sc = msg.server_content
            if not sc:
                continue
            for p in (sc.model_turn.parts if sc.model_turn else None) or []:
                if p.inline_data and p.inline_data.data:
                    yield p.inline_data.data
            if sc.turn_complete:
                acabou = True
                return

    try:
        await s.send_client_content(
            turns=[types.Content(role='user', parts=[types.Part(text=f'<ler>{texto}</ler>')])], turn_complete=True)
        fonte = chegando()
        async with asyncio.timeout(PRIMEIRO_MAX_S):
            primeiro = await anext(fonte, b'')
        if not primeiro:
            raise Falhou('não devolveu áudio')
    except Falhou:
        soltar()
        raise
    except TimeoutError as e:
        soltar()
        raise Falhou('sem som a tempo') from e
    except Exception as e:  # noqa: BLE001 — a conexão caiu, o limite
        soltar()
        _descansar_se_limite(str(e))
        raise Falhou(f'{type(e).__name__}: {str(e)[:160]}') from e

    async def resto():
        try:
            yield primeiro
            async with asyncio.timeout(TUDO_MAX_S):
                async for pedaco in fonte:
                    yield pedaco
        except TimeoutError:
            log.info('leitora: a leitura passou de %.0f s; parou ali', TUDO_MAX_S)
        except Exception as e:  # noqa: BLE001 — caiu no meio: o que já foi, foi
            log.warning('leitora: caiu no meio da leitura (%s)', str(e)[:160])
        finally:
            soltar()
    return resto()


async def fechar_tudo() -> None:
    """Fecha as prontas (o servidor desligando, ou os testes)."""
    for t in list(_abrindo.values()):
        t.cancel()
    _abrindo.clear()
    for aberta in list(_prontas.values()):
        await aberta.fechar()
    _prontas.clear()
