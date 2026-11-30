"""Mede a escuta sobre uma gravação do teste da escuta (Configurações → Voz →
Testar a escuta), NO RITMO REAL: a gravação entra na escuta no tempo dela, como
o microfone, e os pedidos ao Whisper da Groq ficam no ritmo da fala (o grátis
aceita 20 por minuto; mandados de uma vez, o limite criava picos de 4 s que não
eram da escuta). Conta, por variante, as chamadas que acordaram e entenderam e
o tempo do fim da fala até o texto (voz_teste.pontuar). Não grava nada na pasta
da gravação: só imprime.

    $env:SOLIS_BANCO = <cópia do banco>   # os pedidos não mexem no banco dele
    python design/medir-escuta-ritmo.py <pasta da gravação> [variante ...]

Medido em 30/11/2026 (o comentário de FIM_CEDO_COMPLETO em ativacao.py)."""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'backend'))
from solis import ativacao, voz_teste  # noqa: E402

pasta = Path(sys.argv[1])
amostras = voz_teste._ler_wav((pasta / 'gravacao.wav').read_bytes())
passos = json.loads((pasta / 'roteiro.json').read_text(encoding='utf-8'))['passos']

VARIANTES = {
    'hoje': dict(FIM_CEDO_COMPLETO=False, RASCUNHO_SILENCIO=0.35),
    'A_completa': dict(FIM_CEDO_COMPLETO=True, RASCUNHO_SILENCIO=0.35),
    'B_rascunho_025': dict(FIM_CEDO_COMPLETO=False, RASCUNHO_SILENCIO=0.25),
    'C_as_duas': dict(FIM_CEDO_COMPLETO=True, RASCUNHO_SILENCIO=0.25),
}
escolhidas = sys.argv[2:] or list(VARIANTES)


async def no_ritmo(amostras, transcrever):
    """voz_teste.rodar_escuta, com a gravação entrando no tempo real: os pedidos
    ao Whisper da Groq ficam no ritmo da fala (o grátis aceita 20 por minuto)."""
    import time as _t
    orig_alimentar = ativacao.Escuta.alimentar
    t0 = _t.monotonic()
    n = 512

    def alimentar(self, pcm):
        return orig_alimentar(self, pcm)

    eventos = []
    escuta = ativacao.Escuta(whisper=True, vad='energia')
    livre = 0.0
    dados = amostras.tobytes()
    passo = escuta.n * 2
    taxa = ativacao.TAXA
    for k in range(0, len(dados) - passo + 1, passo):
        t = (k + passo) / 2 / taxa
        espera = t0 + t - _t.monotonic()
        if espera > 0:
            await asyncio.sleep(espera)
        for tipo, audio in escuta.alimentar(dados[k:k + passo]):
            if tipo in ('previa', 'frase'):
                texto, gasto = await transcrever(tipo, audio)
                livre = max(livre, t) + gasto
                achou, resto = ativacao.palavra_no_inicio(texto)
                if not achou:
                    escuta.descartar()
                    eventos.append({'tipo': 'descartado', 't': round(t, 2), 'pronto': round(livre, 2), 'ouviu': texto})
                    continue
                eventos.append({'tipo': 'ativou', 't': round(t, 2), 'pronto': round(livre, 2), 'ouviu': texto})
                pronto = escuta.confirmar(resto=resto if tipo == 'frase' else '')
                if pronto:
                    eventos.append({'tipo': 'texto', 't': round(t, 2), 'pronto': round(livre, 2), 'texto': pronto})
            elif tipo == 'rascunho':
                texto, gasto = await transcrever(tipo, audio)
                livre = max(livre, t) + gasto
                escuta.guardar_rascunho(ativacao.palavra_no_inicio(texto)[1])
            elif tipo == 'comando':
                if audio is None:
                    eventos.append({'tipo': 'nada', 't': round(t, 2), 'pronto': round(max(livre, t), 2)})
                    continue
                resto = escuta.pronto
                if resto is None:
                    texto, gasto = await transcrever(tipo, audio)
                    livre = max(livre, t) + gasto
                    _, resto = ativacao.palavra_no_inicio(texto)
                eventos.append({'tipo': 'texto' if resto else 'nada', 't': round(t, 2), 'pronto': round(max(livre, t), 2),
                                'texto': resto})
    return eventos


async def main():
    saida = {}
    for nome in escolhidas:
        for k, v in VARIANTES[nome].items():
            setattr(ativacao, k, v)
        chamadas = {'n': 0}
        original = voz_teste._transcrever

        async def contando(tipo, audio):
            chamadas['n'] += 1
            return await original(tipo, audio)

        eventos = await no_ritmo(amostras, contando)
        r = voz_teste.pontuar(passos, eventos, amostras)
        lat = {p['i']: p.get('latencia') for p in r['passos'] if p['tipo'] == 'chamada'}
        ouv = {p['i']: p.get('ouvido') for p in r['passos'] if p['tipo'] == 'chamada'}
        saida[nome] = {'resumo': r['resumo'], 'latencias': lat, 'ouvido': ouv, 'whisper': chamadas['n']}
        print(nome, json.dumps(r['resumo'], ensure_ascii=False), 'whisper:', chamadas['n'], flush=True)
        print('  latências:', lat, flush=True)
        print('  ouvido:', ouv, flush=True)
    print(json.dumps(saida, ensure_ascii=False))


asyncio.run(main())
