"""Mede os modelos de visão (backend/solis/visao.py): acerto (palavras que têm
que aparecer na resposta), tempo e tokens, nas imagens de
design/gerar-imagens-visao.py. Medido em 02/12/2026: o Gemini 3.5 Flash-Lite
acertou 6/6 em 1,0 a 2,1 s; o 3.1 Flash-Lite, 6/6 em 1,5 a 3,2 s; o Qwen 3.8 27B
da Groq, 2/2 em 1,1 a 1,4 s (o limite grátis por minuto é apertado). Uso (do
backend, com o .venv; as chaves vêm do cofre do Solis):

    .venv/Scripts/python.exe ../design/medir-visao.py . <pasta-das-imagens> [modelo,modelo]
"""
import asyncio, base64, io, json, sys, time
from pathlib import Path
import httpx
sys.path.insert(0, sys.argv[1])
from solis import apis
from PIL import Image

PASTA = Path(sys.argv[2])
SO = sys.argv[3].split(',') if len(sys.argv) > 3 else None
SISTEMA = ('Você é os olhos do Solis, o assistente do Matheus. Ele te mostra uma imagem (da câmera ou da tela) e '
           'pergunta algo. Responda em português do Brasil, curto e direto (2 a 4 frases): o que você vê e a resposta '
           'à pergunta. Textos e números, exatamente como estão.')
CASOS = [
    ('remedio-na-mao.jpg', 'O que é isso na minha mão? Qual a dose e a validade?', ['dipirona', '500', '2027']),
    ('bilhete.jpg', 'O que está escrito nesse bilhete?', ['pão', 'leite', 'café', 'joão', '15']),
    ('erro-terminal.png', 'Qual é o erro e em que linha?', [('zerodivision', 'divisão por zero'), '12']),
    ('grafico.png', 'Qual mês teve o maior gasto e quanto?', [('mar',), ('1530', '1.530')]),
    ('foto.jpg', 'O que tem nessa foto?', []),
    ('tela-agenda.png', 'Que tela é essa e o que tem nela?', []),
]
MODELOS = [
    ('gemini', 'gemini-3.8-flash'), ('gemini', 'gemini-3.7-flash'), ('gemini', 'gemini-3.6-flash'),
    ('gemini', 'gemini-3.5-flash'), ('gemini', 'gemini-3.5-flash-lite'), ('gemini', 'gemini-3-flash-preview'),
    ('gemini', 'gemini-3.1-flash-lite'), ('gemini', 'gemma-4-31b-it'),
    ('openrouter', 'nvidia/nemotron-3.5-super-vl:free'), ('openrouter', 'google/gemma-4-31b-it:free'),
    ('groq', 'qwen/qwen3.8-27b'),
]

def preparar(nome):
    img = Image.open(PASTA / nome).convert('RGB')
    img.thumbnail((1024, 1024))
    b = io.BytesIO(); img.save(b, 'JPEG', quality=85)
    return 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode(), img.size

def acertos(texto, esperado):
    t = texto.lower()
    return sum(1 for e in esperado if any(x in t for x in (e if isinstance(e, tuple) else (e,)))), len(esperado)

async def um(c, servico, modelo, chave, caso):
    nome, pergunta, esperado = caso
    url, tam = preparar(nome)
    corpo = {'model': modelo, 'max_tokens': 400, 'temperature': 0.2, 'messages': [
        {'role': 'system', 'content': SISTEMA},
        {'role': 'user', 'content': [{'type': 'text', 'text': pergunta}, {'type': 'image_url', 'image_url': {'url': url}}]}]}
    if servico == 'gemini' and modelo.startswith('gemini-3'):
        corpo['reasoning_effort'] = 'low'
    if servico == 'groq':
        corpo['reasoning_effort'] = 'none'
    t0 = time.perf_counter()
    try:
        r = await c.post(f"{apis.PROVEDORES[servico]['base']}/chat/completions", json=corpo,
                         headers={'Authorization': f'Bearer {chave}'}, timeout=60)
    except httpx.HTTPError as e:
        return {'modelo': modelo, 'caso': nome, 'erro': type(e).__name__}
    dt = time.perf_counter() - t0
    if r.status_code >= 400:
        return {'modelo': modelo, 'caso': nome, 'erro': f'{r.status_code} {r.text[:160]}', 't': round(dt, 2)}
    j = r.json()
    texto = (j['choices'][0]['message'].get('content') or '').strip()
    a, n = acertos(texto, esperado)
    return {'modelo': modelo, 'caso': nome, 't': round(dt, 2), 'acerto': f'{a}/{n}', 'uso': j.get('usage', {}),
            'texto': texto}

async def modelo_inteiro(c, servico, modelo):
    chave = apis._chave_de(servico)
    out = []
    for caso in CASOS:
        res = await um(c, servico, modelo, chave, caso)
        out.append(res)
        if 'erro' in res and not res['erro'].startswith('429'):
            if res['erro'][:3] in ('400', '404'):
                break  # o modelo não aceita imagem / não existe
        await asyncio.sleep(1)
    return out

async def main():
    async with httpx.AsyncClient() as c:
        alvo = [(s, m) for s, m in MODELOS if not SO or m in SO]
        todos = await asyncio.gather(*(modelo_inteiro(c, s, m) for s, m in alvo))
    res = [x for lista in todos for x in lista]
    (PASTA.parent / 'resultado.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')
    for x in res:
        if 'erro' in x:
            print(f"{x['modelo']:36} {x['caso']:18} ERRO {x['erro'][:120]}")
        else:
            u = x['uso']
            print(f"{x['modelo']:36} {x['caso']:18} {x['t']:5.2f}s {x['acerto']:4} in={u.get('prompt_tokens')} out={u.get('completion_tokens')}")

asyncio.run(main())
