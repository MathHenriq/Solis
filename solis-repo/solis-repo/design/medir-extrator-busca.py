"""A trafilatura x o extrator leve (web.texto_leve) nas páginas que a busca pela
voz lê junto (01/12/2026): o tempo de cada um e o trecho do assunto que sai,
nas mesmas páginas. Medido assim: 21 páginas de 8 buscas, a trafilatura 20,7 s
somadas (até 8,5 s numa), o leve 0,97 s, com o trecho igual ou melhor.

Só lê páginas públicas (a busca do DuckDuckGo e os 3 primeiros resultados);
nada do Matheus sai daqui.

    python design/medir-extrator-busca.py
"""
import asyncio
import json
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'backend'))
from solis import conhecimento, web  # noqa: E402

PERGUNTAS = ['preço do PS5 hoje', 'notícias de hoje', 'preço da gasolina hoje',
             'filmes em cartaz no cinema esta semana', 'lançamento do iPhone 18', 'quem ganhou o oscar 2026',
             'previsão do tempo para o fim de semana em São Paulo', 'resultado da mega sena de ontem']


async def main():
    tot = {'trafilatura': 0.0, 'leve': 0.0}
    for p in PERGUNTAS:
        _, _, corpo = await conhecimento.baixar(web.BUSCA + quote_plus(p))
        for _, u, _ in web._resultados(corpo)[:3]:
            try:
                final, tipo, b = await conhecimento.baixar(u)
            except Exception as e:  # noqa: BLE001
                print(json.dumps({'pagina': u[:60], 'falhou': str(e)[:60]}, ensure_ascii=False))
                continue
            t = time.perf_counter()
            try:
                _, lido = conhecimento.preparar_pagina(final, tipo, b)
                t_traf = '\n\n'.join(x for _, x in lido['trechos'])
            except Exception:  # noqa: BLE001
                t_traf = ''
            s_traf = round(time.perf_counter() - t, 2)
            t = time.perf_counter()
            _, t_leve = web.texto_leve(b, tipo)
            s_leve = round(time.perf_counter() - t, 3)
            tot['trafilatura'] += s_traf
            tot['leve'] += s_leve
            print(json.dumps({'busca': p, 'pagina': u[:60], 'KB': len(b) // 1000, 'trafilatura_s': s_traf,
                              'leve_s': s_leve, 'trafilatura': web.trecho_do_assunto(t_traf, p)[:260],
                              'leve': web.trecho_do_assunto(t_leve, p)[:260]}, ensure_ascii=False), flush=True)
        await asyncio.sleep(1)
    print({k: round(v, 2) for k, v in tot.items()})


asyncio.run(main())
