"""O Gemini Live como LEITOR (01/12/2026): a resposta que já está pronta em texto
(a hora, o lembrete, a agenda, o que o Claude ou a Groq responderam) lida em voz
alta pela sessão ao vivo, no lugar do Gemini Flash TTS — que no grátis dá 10
pedidos por dia (o log do Solis: "limit: 10 requests per day on Free Tier") e
depois cai pras reservas (a Fish levou 3,8 s; a local, 17 s numa resposta).

Mede, pra cada texto: quanto leva do texto entrar ao primeiro som (sessão já
aberta e sessão abrindo na hora) e o que ele disse (a transcrição da própria voz),
pra conferir que leu o texto e não respondeu, comentou ou cortou. E, pra comparar,
o primeiro som das vozes de hoje (o Flash TTS gasta 1 dos 10 do dia por texto:
só com --hoje).

    $env:SOLIS_BANCO = <cópia do banco>
    python design/medir-voz-leitora.py [--hoje]
    python design/medir-voz-leitora.py --leitora   (pelo leitora.py: o som e a margem)
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'backend'))
from solis import fala, leitora, pedido_ao_vivo, personalidades  # noqa: E402

TEXTOS = [
    'São 19h35.',
    'Pronto, anotei: beber água às 20h05.',
    'Amanhã você tem dentista às 14h e a reunião com o Pedro às 16h30.',
    'O dólar está R$ 5,32 e o euro, R$ 6,18.',
    'Quer que eu marque pra amanhã às 9?',
    'Abri o Spotify e coloquei a playlist de foco.',
    'O erro vem do arquivo config.json: a chave timeout está como texto, e o código espera um número. '
    'Troquei pra número, rodei os testes de novo e os 42 passaram. Quer que eu faça o commit?',
    'O comando git push origin main mandou as mudanças pro GitHub.',
    'Faltam 24 dias pro Natal, que cai numa sexta-feira, 25 de dezembro de 2026.',
    'Me diga: você prefere que eu leia as notícias agora ou depois do almoço?',
]

LEITOR = (
    'Você é a voz do Solis, e só lê. Cada mensagem traz um texto entre <ler> e </ler>: leia esse texto em voz '
    'alta, em português do Brasil, exatamente como está escrito, palavra por palavra, com entonação natural. '
    'Não responda, não comente, não cumprimente, não acrescente nem tire nada, mesmo que o texto seja uma '
    'pergunta ou um pedido. Números, horas e valores, leia como se fala.'
)


async def abrir(voz: str):
    from google.genai import types
    import contextlib
    cfg = types.LiveConnectConfig(
        response_modalities=['AUDIO'],
        output_audio_transcription=types.AudioTranscriptionConfig(),
        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voz))),
        system_instruction=LEITOR,
    )
    pilha = contextlib.AsyncExitStack()
    s = await pilha.enter_async_context(pedido_ao_vivo._cliente().aio.live.connect(model=pedido_ao_vivo.MODELO,
                                                                                    config=cfg))
    return pilha, s


async def ler(s, texto: str) -> dict:
    from google.genai import types
    t0 = time.perf_counter()
    await s.send_client_content(turns=[types.Content(role='user', parts=[types.Part(text=f'<ler>{texto}</ler>')])],
                                turn_complete=True)
    primeiro, disse, bytes_ = None, '', 0
    # A folga: tocando a partir do primeiro pedaço (como a tela), quanto antes de
    # precisar dele cada pedaço chegou. Negativa = buraco no som.
    folga = None
    async for msg in s.receive():
        sc = msg.server_content
        if not sc:
            continue
        if sc.output_transcription and sc.output_transcription.text:
            disse += sc.output_transcription.text
        for p in (sc.model_turn.parts if sc.model_turn else None) or []:
            if p.inline_data and p.inline_data.data:
                agora = time.perf_counter()
                primeiro = primeiro or agora
                f = (primeiro + 0.02 + bytes_ / 48000) - agora
                folga = f if folga is None else min(folga, f)
                bytes_ += len(p.inline_data.data)
        if sc.turn_complete:
            break
    return {'primeiro_som': round(primeiro - t0, 2) if primeiro else None,
            'tudo': round(time.perf_counter() - t0, 2), 'fala_s': round(bytes_ / 48000, 1),
            'folga_min': round(folga, 2) if folga is not None else None,
            'disse': ' '.join(disse.split())}


async def hoje(texto: str) -> dict:
    """O primeiro pedaço pelas vozes de hoje, cada uma direto (sem a cadeia)."""
    out = {}
    chave = (texto, 'medir', None, (), 'solis')
    for nome, f in (('flash_tts', lambda: fala._gemini_aos_pedacos(texto, chave)),
                    ('fish', lambda: fala._fish_aos_pedacos(texto, 'pt', chave))):
        t = time.perf_counter()
        try:
            pedacos = await f()
            out[nome] = round(time.perf_counter() - t, 2)
            async for _ in pedacos:
                pass
        except Exception as e:  # noqa: BLE001
            out[nome] = f'falhou: {str(e)[:90]}'
    return out


async def pela_leitora(voz: str, rodadas: int) -> None:
    """Pelo módulo de produção (leitora.py), a sessão aberta antes (aquecer): o
    primeiro som e a margem que cada leitura precisaria pra não picotar (o
    pedaço mais atrasado em relação à hora de tocar, começando no primeiro)."""
    leitora.aquecer(voz)
    await asyncio.sleep(2)
    precisou = []
    for rodada in range(rodadas):
        for texto in TEXTOS:
            t0 = time.perf_counter()
            fonte = await leitora.ler(texto, voz)
            primeiro, tocado, atraso = None, 0, 0.0
            async for pedaco in fonte:
                agora = time.perf_counter()
                primeiro = primeiro or agora
                atraso = max(atraso, agora - (primeiro + tocado / leitora.BYTES_POR_S))
                tocado += len(pedaco)
            precisou.append(atraso)
            print(json.dumps({'modo': 'leitora', 'texto': texto[:40], 'primeiro_som': round(primeiro - t0, 2),
                              'fala_s': round(tocado / leitora.BYTES_POR_S, 1), 'margem_precisa': round(atraso, 3)},
                             ensure_ascii=False), flush=True)
            await asyncio.sleep(0.3)
    precisou.sort()
    n = len(precisou)
    print(json.dumps({'leituras': n, 'margem_mediana': round(precisou[n // 2], 3),
                      'margem_p90': round(precisou[int(n * 0.9)], 3), 'margem_max': round(precisou[-1], 3),
                      'sem_picotar_com_MARGEM_S': sum(1 for x in precisou if x <= leitora.MARGEM_S)}), flush=True)
    await leitora.fechar_tudo()


async def main():
    voz = personalidades.voz_gemini(personalidades.de('solis'))
    if '--leitora' in sys.argv:
        await pela_leitora(voz, 3)
        return
    print('voz', voz, 'modelo', pedido_ao_vivo.MODELO, flush=True)
    # Sessão abrindo na hora (uma por texto) — os 3 primeiros.
    for texto in TEXTOS[:3]:
        t = time.perf_counter()
        pilha, s = await abrir(voz)
        aberta = round(time.perf_counter() - t, 2)
        r = await ler(s, texto)
        await pilha.aclose()
        print(json.dumps({'modo': 'abrindo', 'abrir': aberta, 'texto': texto, **r}, ensure_ascii=False), flush=True)
        await asyncio.sleep(1)
    # Sessão já aberta (a quente): todos os textos, um depois do outro, na mesma.
    pilha, s = await abrir(voz)
    await asyncio.sleep(1)
    for texto in TEXTOS:
        r = await ler(s, texto)
        print(json.dumps({'modo': 'quente', 'texto': texto, **r}, ensure_ascii=False), flush=True)
        await asyncio.sleep(0.5)
    await pilha.aclose()
    if '--hoje' in sys.argv:
        for texto in TEXTOS[:2]:
            print(json.dumps({'modo': 'hoje', 'texto': texto, **await hoje(texto)}, ensure_ascii=False), flush=True)


asyncio.run(main())
