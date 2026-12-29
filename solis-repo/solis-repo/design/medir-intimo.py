"""Mede se o modelo do PC separa o desabafo do comum (backend/solis/psia.py: conferir).

    cd backend; .venv/Scripts/python ../design/medir-intimo.py            # as 280 frases de teste, só as que o PC confere
    cd backend; .venv/Scripts/python ../design/medir-intimo.py --todas    # todas, pra ver o modelo sozinho

Precisa do Ollama ligado com o modelo de fundo. As frases são de mentira (tests/dados/intimo.json).
Nada é guardado. O que decide: quantos desabafos o modelo deixou passar como comuns (iriam pra
fora do PC) e quanto demora cada conferência (acima de 3 s, vale como íntimo sem esperar)."""
import asyncio
import json
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent / 'backend'
sys.path.insert(0, str(RAIZ))

from solis import ollama, psia  # noqa: E402
from solis.main import MODELO_FUNDO  # noqa: E402


async def main() -> None:
    todas = '--todas' in sys.argv
    frases = json.loads((RAIZ / 'tests/dados/intimo.json').read_text(encoding='utf-8'))
    psia.CONFERIR_MAX = 60  # aqui se mede o modelo; o teto de 3 s se aplica na conta do fim
    try:
        await ollama.responder_texto(MODELO_FUNDO, psia.CONFERE, 'oi', pensar=False)  # esquenta
    except Exception as e:  # noqa: BLE001
        sys.exit(f'O modelo {MODELO_FUNDO} não respondeu ({type(e).__name__}). O Ollama está ligado?')
    tempos, escapou, pesou, n = [], [], [], {'intimo': 0, 'comum': 0}
    for parte in ('ajuste', 'prova', 'prova2', 'prova3'):
        for tipo in ('intimo', 'comum'):
            for texto in frases[parte][tipo]:
                if not todas and (psia.intimo(texto) or not psia.talvez(texto)):
                    continue
                n[tipo] += 1
                t0 = time.monotonic()
                disse = await psia.conferir(texto)
                tempos.append(time.monotonic() - t0)
                if tipo == 'intimo' and not disse:
                    escapou.append(texto)
                if tipo == 'comum' and disse:
                    pesou.append(texto)
    tempos.sort()
    print(f'modelo {MODELO_FUNDO}')
    print(f'desabafos que ele chamou de comuns: {len(escapou)} de {n["intimo"]}')
    print(*(f'   {t}' for t in escapou), sep='\n')
    print(f'comuns que ele chamou de desabafo: {len(pesou)} de {n["comum"]}')
    print(*(f'   {t}' for t in pesou), sep='\n')
    if tempos:
        print(f'tempo: mediana {tempos[len(tempos) // 2]:.2f} s, pior {tempos[-1]:.2f} s, acima de 3 s: {sum(t > 3 for t in tempos)} de {len(tempos)}')


asyncio.run(main())
