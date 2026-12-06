"""Mede a legenda do texto na tela (backend/solis/legenda_tela.py): quem lê o
texto de uma tela e quanto demora, em 10 telas de teste desenhadas aqui (nenhuma
da tela de verdade do Matheus): um erro de programa, um diálogo de jogo, a
legenda queimada num vídeo, um site em espanhol, um chat com letra pequena,
japonês, russo, francês, uma tela em português (que tem de ser ignorada) e um menu.

- o OCR do Windows (o motor pt-BR, o único instalado no PC; outras línguas pedem
  administrador): acerto por palavra e tempo;
- o Gemini lendo e traduzindo a imagem direto (online);
- a tradução só do texto (o que o OCR leu), pela Groq.

Uso (do backend, com o .venv; as chaves vêm do cofre do Solis, pelo SOLIS_BANCO):

    .venv/Scripts/python.exe ../design/medir-legenda-tela.py . <pasta-de-saida> [ocr,gemini,groq]
"""
import asyncio, base64, io, json, re, subprocess, sys, time, unicodedata
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, sys.argv[1])
from solis import apis  # noqa: E402

SAIDA = Path(sys.argv[2]); SAIDA.mkdir(parents=True, exist_ok=True)
SO = set(sys.argv[3].split(',')) if len(sys.argv) > 3 else {'ocr', 'gemini', 'groq'}
F = 'C:/Windows/Fonts/'
SCRIPT = Path(sys.argv[1]) / 'solis' / 'ocr_windows.ps1'


def fonte(nome, tam, indice=0):
    return ImageFont.truetype(F + nome, tam, index=indice)


def janela(titulo, fundo=(255, 255, 255)):
    img = Image.new('RGB', (1280, 720), fundo)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, 1280, 32), fill=(240, 240, 240))
    d.text((12, 7), titulo, font=fonte('segoeui.ttf', 13), fill=(30, 30, 30))
    return img, d


def cena(semente):
    """Um "quadro de vídeo": manchas de cor borradas, como uma foto fora de foco."""
    import random
    r = random.Random(semente)
    img = Image.new('RGB', (1280, 720), (40, 50, 60))
    d = ImageDraw.Draw(img)
    for _ in range(60):
        x, y, s = r.randrange(1280), r.randrange(720), r.randrange(60, 300)
        d.ellipse((x - s, y - s, x + s, y + s), fill=(r.randrange(256), r.randrange(256), r.randrange(256)))
    return img.filter(ImageFilter.GaussianBlur(18))


def caixa_de_jogo(img, linhas, f, cor=(250, 245, 230)):
    d = ImageDraw.Draw(img, 'RGBA')
    d.rounded_rectangle((90, 500, 1190, 690), 18, fill=(10, 12, 30, 215), outline=(200, 180, 120, 255), width=3)
    for i, l in enumerate(linhas):
        d.text((130, 530 + i * 48), l, font=f, fill=cor)
    return img


def legenda_queimada(img, linhas, f):
    d = ImageDraw.Draw(img)
    for i, l in enumerate(linhas):
        w = d.textlength(l, font=f)
        d.text(((1280 - w) / 2, 590 + i * 46), l, font=f, fill=(255, 255, 255), stroke_width=3, stroke_fill=(0, 0, 0))
    return img


def telas():
    t = {}
    img, d = janela('Notepad++')
    d.rounded_rectangle((390, 250, 890, 450), 8, fill=(250, 250, 250), outline=(180, 180, 180))
    d.text((420, 280), 'Unable to save the file because the disk is full.', font=fonte('segoeui.ttf', 15), fill=(20, 20, 20))
    d.text((420, 306), 'Free up some space and try again.', font=fonte('segoeui.ttf', 15), fill=(20, 20, 20))
    for x, b in ((660, 'Retry'), (770, 'Cancel')):
        d.rounded_rectangle((x, 400, x + 90, 430), 4, fill=(225, 225, 225), outline=(160, 160, 160))
        d.text((x + 22, 405), b, font=fonte('segoeui.ttf', 14), fill=(0, 0, 0))
    t['app-erro-en'] = (img, 'Unable to save the file because the disk is full. Free up some space and try again. Retry Cancel',
                        ['disco', 'cheio'])
    t['jogo-en'] = (caixa_de_jogo(cena(1), ['The ancient gate opens only for those', 'who carry the three keys.'],
                                  fonte('georgia.ttf', 30)),
                    'The ancient gate opens only for those who carry the three keys.', ['portão', 'chaves'])
    t['video-en'] = (legenda_queimada(cena(2), ["I never thought I'd see you again.", 'Not after what happened in Berlin.'],
                                      fonte('arialbd.ttf', 34)),
                     "I never thought I'd see you again. Not after what happened in Berlin.", ['berlim'])
    img, d = janela('Correo - Microsoft Edge')
    d.text((120, 140), 'Cambio de horario', font=fonte('segoeuib.ttf', 28), fill=(20, 20, 20))
    d.text((120, 200), 'La reunión se ha trasladado al jueves a las tres de la tarde.', font=fonte('segoeui.ttf', 18), fill=(40, 40, 40))
    d.text((120, 232), 'Por favor, confirme su asistencia antes del miércoles.', font=fonte('segoeui.ttf', 18), fill=(40, 40, 40))
    t['site-es'] = (img, 'Cambio de horario La reunión se ha trasladado al jueves a las tres de la tarde. Por favor, confirme '
                         'su asistencia antes del miércoles.', ['quinta', 'reunião'])
    img, d = janela('Microsoft Teams', (245, 245, 250))
    d.rounded_rectangle((300, 300, 760, 360), 6, fill=(255, 255, 255))
    d.text((314, 306), 'Sarah Miller  10:42', font=fonte('segoeuib.ttf', 12), fill=(90, 90, 90))
    d.text((314, 326), 'Can you send me the Q3 numbers before the call?', font=fonte('segoeui.ttf', 13), fill=(20, 20, 20))
    t['chat-en'] = (img, 'Sarah Miller 10:42 Can you send me the Q3 numbers before the call?', ['números', 'ligação'])
    t['jogo-ja'] = (caixa_de_jogo(cena(3), ['扉は三つの鍵を持つ者にだけ開かれる。'], fonte('YuGothM.ttc', 32)),
                    '扉は三つの鍵を持つ者にだけ開かれる。', ['chaves'])
    img, d = janela('Почта')
    d.text((120, 200), 'Сервер будет перезагружен сегодня в полночь.', font=fonte('segoeui.ttf', 20), fill=(30, 30, 30))
    t['site-ru'] = (img, 'Сервер будет перезагружен сегодня в полночь.', ['servidor', 'meia-noite'])
    img, d = janela('Messagerie')
    d.text((120, 200), 'Le serveur sera redémarré ce soir à minuit.', font=fonte('segoeui.ttf', 20), fill=(30, 30, 30))
    t['site-fr'] = (img, 'Le serveur sera redémarré ce soir à minuit.', ['servidor', 'meia-noite'])
    img, d = janela('Bloco de Notas')
    d.rounded_rectangle((390, 250, 890, 420), 8, fill=(250, 250, 250), outline=(180, 180, 180))
    d.text((420, 280), 'Deseja salvar as alterações em relatório.txt?', font=fonte('segoeui.ttf', 15), fill=(20, 20, 20))
    for x, b in ((560, 'Salvar'), (660, 'Não salvar'), (780, 'Cancelar')):
        d.text((x, 375), b, font=fonte('segoeui.ttf', 14), fill=(0, 0, 0))
    t['tela-pt'] = (img, 'Deseja salvar as alterações em relatório.txt? Salvar Não salvar Cancelar', [])
    img, d = janela('Untitled - Paint.NET')
    d.text((10, 40), 'File    Edit    View    Image    Layers    Adjustments    Effects    Window    Help',
           font=fonte('segoeui.ttf', 13), fill=(20, 20, 20))
    t['menu-en'] = (img, 'File Edit View Image Layers Adjustments Effects Window Help', ['arquivo'])
    for nome, (img, *_r) in t.items():
        img.save(SAIDA / f'{nome}.png')
    return t


def palavras(texto):
    t = unicodedata.normalize('NFC', texto.lower())
    return re.findall(r"[\w'’]+", t)


def acerto(lido, esperado):
    if re.search(r'[\u3040-\u30ff\u4e00-\u9fff]', esperado):  # japonês: por caractere
        e = [c for c in esperado if not c.isspace() and c not in '。、']
        return sum(1 for c in e if c in lido) / len(e)
    e, l = palavras(esperado), palavras(lido)
    sobra = list(l)
    certas = 0
    for p in e:
        if p in sobra:
            certas += 1
            sobra.remove(p)
    return certas / len(e)


def ocr(img):
    b = io.BytesIO(); img.save(b, 'PNG')
    t0 = time.perf_counter()
    r = subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(SCRIPT), '-Lingua', 'pt-BR'],
                       input=base64.b64encode(b.getvalue()).decode(), capture_output=True, text=True, encoding='utf-8',
                       timeout=60, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    return r.stdout.strip(), time.perf_counter() - t0


PEDIDO = ('Esta é a tela do Matheus. Leia o texto que aparece nela que NÃO está em português e traduza pro português '
          'do Brasil. Ignore o que já está em português. Responda só JSON: {"original": "...", "pt": "..."} (vazios se '
          'não houver texto em outra língua).')


async def gemini(c, img, modelo='gemini-3.5-flash-lite'):
    pequeno = img.copy(); pequeno.thumbnail((1024, 1024))
    b = io.BytesIO(); pequeno.save(b, 'JPEG', quality=85)
    corpo = {'model': modelo, 'max_tokens': 400, 'temperature': 0.1, 'reasoning_effort': 'low',
             'messages': [{'role': 'user', 'content': [
                 {'type': 'text', 'text': PEDIDO},
                 {'type': 'image_url', 'image_url': {'url': 'data:image/jpeg;base64,' + base64.b64encode(b.getvalue()).decode()}}]}]}
    t0 = time.perf_counter()
    r = await c.post(f"{apis.PROVEDORES['gemini']['base']}/chat/completions", json=corpo,
                     headers={'Authorization': f"Bearer {apis._chave_de('gemini')}"}, timeout=60)
    dt = time.perf_counter() - t0
    if r.status_code >= 400:
        return {'erro': f'{r.status_code} {r.text[:120]}', 't': dt}
    j = r.json()
    return {'texto': (j['choices'][0]['message'].get('content') or '').strip(), 't': dt, 'uso': j.get('usage', {})}


TRADUTOR = ('Você traduz o texto que apareceu na tela do Matheus (um programa, um site, um jogo, a legenda de um vídeo) '
            'para o português do Brasil. Responda só com a tradução, natural e fiel, sem aspas nem comentários.')


async def groq(c, texto, modelo='openai/gpt-oss-20b'):
    corpo = {'model': modelo, 'temperature': 0.2, 'max_tokens': 300, 'reasoning_effort': 'low',
             'messages': [{'role': 'system', 'content': TRADUTOR}, {'role': 'user', 'content': texto}]}
    t0 = time.perf_counter()
    r = await c.post(f"{apis.PROVEDORES['groq']['base']}/chat/completions", json=corpo,
                     headers={'Authorization': f"Bearer {apis._chave_de('groq')}"}, timeout=60)
    dt = time.perf_counter() - t0
    if r.status_code >= 400:
        return {'erro': f'{r.status_code} {r.text[:120]}', 't': dt}
    return {'texto': (r.json()['choices'][0]['message'].get('content') or '').strip(), 't': dt}


async def main():
    casos = telas()
    res = {}
    async with httpx.AsyncClient() as c:
        for nome, (img, esperado, chave_pt) in casos.items():
            linha = {}
            if 'ocr' in SO:
                lido, dt = ocr(img)
                linha['ocr'] = {'lido': lido, 't': round(dt, 2), 'acerto': round(acerto(lido, esperado), 2)}
                if 'groq' in SO and lido.strip():
                    g = await groq(c, lido)
                    linha['groq'] = {**g, 't': round(g['t'], 2)}
            if 'gemini' in SO:
                g = await gemini(c, img)
                linha['gemini'] = {**g, 't': round(g['t'], 2)}
                if 'texto' in g:
                    pt = g['texto'].lower()
                    linha['gemini']['pt_ok'] = all(k in pt for k in chave_pt) if chave_pt else ('""' in pt.replace(' ', '') or '"pt": ""' in pt)
                await asyncio.sleep(4.5)  # o grátis do Gemini: ~15 por minuto
            res[nome] = linha
            o = linha.get('ocr', {}); g = linha.get('gemini', {}); q = linha.get('groq', {})
            print(f"{nome:12} OCR {o.get('acerto', '-'):>4} {o.get('t', '-'):>5}s | Groq {q.get('t', '-'):>5}s | "
                  f"Gemini {g.get('t', '-') if isinstance(g.get('t'), str) else round(g.get('t', 0), 2):>5}s ok={g.get('pt_ok', g.get('erro', '-'))}")
    (SAIDA / 'resultado.json').write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')


asyncio.run(main())
