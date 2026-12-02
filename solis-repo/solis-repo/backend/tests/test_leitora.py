"""A leitora ao vivo (leitora.py, 01/12/2026): a resposta pronta lida em voz alta
pelo Gemini Live, na frente da cadeia de vozes (fala.falar_aos_pedacos), no lugar
do Flash TTS grátis, que acaba em 10 pedidos por dia. Sem rede: a sessão do
Gemini é simulada."""
import asyncio
import contextlib
from types import SimpleNamespace

import httpx
import numpy as np
import pytest

from solis import banco, cofre, conversa_voz, fala, leitora

PEDACO = 1920  # 0,04 s de PCM 24 kHz, 16 bits


def _pcm(n=PEDACO):
    t = np.arange(n // 2) / 24000
    return (np.sin(2 * np.pi * 220 * t) * 8000).astype(np.int16).tobytes()


def _sse_de_pcm():
    """O Flash TTS (a reserva): uma linha SSE com PCM 24 kHz."""
    import base64
    import json
    dado = base64.b64encode(_pcm(PEDACO * 10)).decode()
    return ('data: ' + json.dumps({'candidates': [{'content': {'parts': [
        {'inlineData': {'mimeType': 'audio/L16;rate=24000', 'data': dado}}]}}]}) + '\n\n').encode()


def _msg(audio=None, fim=False):
    turno = SimpleNamespace(parts=[SimpleNamespace(inline_data=SimpleNamespace(data=audio))]) if audio else None
    return SimpleNamespace(server_content=SimpleNamespace(model_turn=turno, turn_complete=fim), tool_call=None)


class SessaoFalsa:
    """Como a do Gemini Live: cada receive() é uma vez de falar, até o fim dela."""

    def __init__(self, pedacos=6, falha=None):
        self.lidos, self.pedacos, self.falha = [], pedacos, falha
        self.puxados = 0

    async def send_client_content(self, turns, turn_complete):
        self.lidos.append(turns[0].parts[0].text)

    async def receive(self):
        if self.falha:
            raise self.falha
        for _ in range(self.pedacos):
            self.puxados += 1
            yield _msg(_pcm())
            await asyncio.sleep(0)
        yield _msg(fim=True)


@pytest.fixture
def gemini_ao_vivo(monkeypatch):
    """A chave do Gemini colada e a leitora abrindo sessões simuladas."""
    banco.guardar_ajuste('chave:gemini', cofre.selar('chave-boa'))
    fala._cache.clear()
    fala._fora_ate.clear()
    conversa_voz._gemini_fora['ate'] = 0
    abertas = []

    async def conectar(voz):
        s = SessaoFalsa(**conectar.como)
        abertas.append((voz, s))
        return leitora._Aberta(voz, contextlib.AsyncExitStack(), s)
    conectar.como = {}
    monkeypatch.setattr(leitora, '_conectar', conectar)
    yield abertas, conectar
    fala._cache.clear()
    fala._fora_ate.clear()
    conversa_voz._gemini_fora['ate'] = 0


def _falar(texto, conversa=None):
    async def ir():
        pedacos, tipo, quem = await fala.falar_aos_pedacos(texto, conversa)
        return b''.join([p async for p in pedacos]), tipo, quem
    return asyncio.run(ir())


def test_a_resposta_pronta_e_lida_pela_leitora_em_mp3(gemini_ao_vivo):
    abertas, _ = gemini_ao_vivo
    mp3, tipo, quem = _falar('São 19h35.')
    assert (tipo, quem) == ('audio/mpeg', 'gemini-live')
    assert len(mp3) > 500 and (mp3[:3] == b'ID3' or mp3[0] == 0xFF)
    # Na voz escolhida, e marcado como texto pra ler (não como pedido pra responder).
    voz, s = abertas[0]
    assert voz == fala.voz_gemini() and s.lidos == ['<ler>São 19h35.</ler>']


def test_o_privado_nunca_vai_pra_leitora(gemini_ao_vivo, monkeypatch):
    abertas, _ = gemini_ao_vivo

    async def kokoro(texto, lingua_, voz=None):
        return b'RIFFlocal'
    monkeypatch.setattr(fala, 'LOCAL', [('kokoro', 'audio/wav', kokoro)])
    _, _, quem = _falar('O resultado do seu exame de sangue saiu.')
    assert quem == 'kokoro' and abertas == []


def test_sem_a_leitora_o_flash_tts_fala(gemini_ao_vivo, monkeypatch):
    _, conectar = gemini_ao_vivo
    conectar.como = {'pedacos': 0}  # abriu, mas não devolveu áudio
    monkeypatch.setattr(fala, '_transporte_gemini', httpx.MockTransport(
        lambda req: httpx.Response(200, content=_sse_de_pcm(), headers={'content-type': 'text/event-stream'})))
    _, _, quem = _falar('Pronto, anotei.')
    assert quem == 'gemini-flash'


def test_o_limite_do_gemini_live_poe_a_leitora_e_o_pedido_ao_vivo_pra_descansar(gemini_ao_vivo, monkeypatch):
    _, conectar = gemini_ao_vivo
    conectar.como = {'falha': RuntimeError('1011 Resource has been exhausted (e.g. check quota).')}
    monkeypatch.setattr(fala, '_transporte_gemini', httpx.MockTransport(
        lambda req: httpx.Response(200, content=_sse_de_pcm(), headers={'content-type': 'text/event-stream'})))
    _, _, quem = _falar('Pronto, anotei.')
    assert quem == 'gemini-flash'
    # O limite é o mesmo do pedido ao vivo: os dois descansam, e a leitora nem é tentada.
    assert conversa_voz.gemini_descansando() and not leitora.disponivel()


def test_a_sessao_que_terminou_de_ler_fica_pronta_e_a_cortada_fecha(gemini_ao_vivo):
    abertas, _ = gemini_ao_vivo

    async def ir():
        voz = fala.voz_gemini()
        leitora.aquecer(voz)
        await asyncio.sleep(0)
        await asyncio.sleep(0)
        assert len(abertas) == 1 and voz in leitora._prontas
        # Lida até o fim: volta pra pronta. E a seguinte já abriu enquanto lia
        # (a tela pede o próximo pedaço enquanto este toca).
        fonte = await leitora.ler('Oi.', voz)
        _ = [p async for p in fonte]
        await asyncio.sleep(0)
        primeira = abertas[0][1]
        assert len(abertas) == 2 and leitora._prontas[voz].sessao in (primeira, abertas[1][1])
        # Cortada no meio (a tela parou de tocar): fecha, não volta com o resto.
        fonte = await leitora.ler('Uma frase comprida.', voz)
        await anext(fonte)
        usada = next(s for _, s in abertas if s.lidos and s.lidos[-1] == '<ler>Uma frase comprida.</ler>')
        await fonte.aclose()
        await asyncio.sleep(0)
        assert all(a.sessao is not usada for a in leitora._prontas.values())
        assert leitora._lendo == {}
    asyncio.run(ir())


def test_nao_abre_mais_que_o_maximo(gemini_ao_vivo):
    abertas, _ = gemini_ao_vivo

    async def ir():
        fontes = [await leitora.ler(f'Pedaço {i}.', 'Aoede') for i in range(leitora.MAX_ABERTAS)]
        with pytest.raises(leitora.Falhou):
            await leitora.ler('Mais um.', 'Aoede')
        for f in fontes:
            await f.aclose()
    asyncio.run(ir())
    assert len(abertas) == leitora.MAX_ABERTAS


def test_o_primeiro_pedaco_de_mp3_so_sai_com_a_margem_junta(gemini_ao_vivo):
    """O áudio do Gemini Live chega no ritmo da fala (folga medida: -0,07 a
    +0,02 s): sem uma sobra antes de começar, a tela toca no limite e picota."""
    abertas, conectar = gemini_ao_vivo
    conectar.como = {'pedacos': 10}

    async def ir():
        fonte = await fala._leitora_aos_pedacos('Faltam 24 dias pro Natal.', ('k',), 'Aoede', margem_s=0.15)
        primeiro = await anext(fonte)
        puxados = abertas[0][1].puxados
        resto = b''.join([p async for p in fonte])
        return primeiro, puxados, resto
    primeiro, puxados, resto = asyncio.run(ir())
    # 0,15 s = 7.200 bytes = 4 pedaços de 0,04 s antes do primeiro sair.
    assert puxados >= 4 and primeiro and resto
