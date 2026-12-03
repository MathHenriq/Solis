"""As imagens de teste da visão (nenhuma da câmera ou da tela de verdade), pro
design/medir-visao.py. Uso (do backend, com o .venv):

    .venv/Scripts/python.exe ../design/gerar-imagens-visao.py <pasta>
"""
import random, sys, shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

saida = Path(sys.argv[1]); saida.mkdir(exist_ok=True)
F = 'C:/Windows/Fonts/'
rnd = random.Random(3)

def ruido(img, forca=12):
    px = img.load()
    for _ in range(img.width * img.height // 6):
        x, y = rnd.randrange(img.width), rnd.randrange(img.height)
        r, g, b = px[x, y][:3]
        d = rnd.randint(-forca, forca)
        px[x, y] = (max(0, min(255, r + d)), max(0, min(255, g + d)), max(0, min(255, b + d)))
    return img

# 1. A caixa de remédio na mão: pele, a caixa inclinada, borrada como webcam
fundo = Image.new('RGB', (1280, 720), (92, 84, 78))
d = ImageDraw.Draw(fundo)
d.ellipse((300, 260, 980, 900), fill=(214, 168, 136))  # a palma
for i in range(4):
    d.rounded_rectangle((380 + i * 140, 120, 470 + i * 140, 420), 40, fill=(206, 160, 128))  # dedos
caixa = Image.new('RGB', (620, 300), (246, 246, 242))
c = ImageDraw.Draw(caixa)
c.rectangle((0, 0, 620, 60), fill=(200, 30, 40))
c.text((20, 12), 'GENÉRICO', font=ImageFont.truetype(F + 'arialbd.ttf', 32), fill='white')
c.text((20, 80), 'Dipirona Monoidratada', font=ImageFont.truetype(F + 'arialbd.ttf', 44), fill=(20, 20, 20))
c.text((20, 140), '500 mg', font=ImageFont.truetype(F + 'arialbd.ttf', 56), fill=(200, 30, 40))
c.text((20, 220), '10 comprimidos  ·  Uso oral  ·  Lote 2417B', font=ImageFont.truetype(F + 'arial.ttf', 24), fill=(60, 60, 60))
c.text((20, 260), 'Validade: 08/2027', font=ImageFont.truetype(F + 'arial.ttf', 24), fill=(60, 60, 60))
caixa = caixa.rotate(-9, expand=True, fillcolor=(0, 0, 0, 0)).convert('RGBA')
mascara = Image.new('L', (620, 300), 255).rotate(-9, expand=True)
fundo.paste(caixa, (330, 250), mascara)
fundo = ruido(fundo.filter(ImageFilter.GaussianBlur(1.6)))
fundo.save(saida / 'remedio-na-mao.jpg', quality=80)

# 2. O bilhete à mão (Ink Free), num post-it amarelo, torto
fundo = Image.new('RGB', (1280, 720), (120, 96, 70))  # a mesa
nota = Image.new('RGB', (560, 520), (252, 236, 120))
n = ImageDraw.Draw(nota)
f = ImageFont.truetype(F + 'Inkfree.ttf', 46)
for i, linha in enumerate(['Comprar pão,', 'leite e café', 'Ligar pro João', 'às 15h', 'Senha do wifi: girassol42']):
    n.text((30, 30 + i * 92), linha, font=f if i < 4 else ImageFont.truetype(F + 'Inkfree.ttf', 34), fill=(30, 40, 120))
nota = nota.rotate(6, expand=True, fillcolor=(120, 96, 70))
fundo.paste(nota, (360, 60))
fundo = ruido(fundo.filter(ImageFilter.GaussianBlur(1.2)))
fundo.save(saida / 'bilhete.jpg', quality=80)

# 3. Um erro no terminal (a tela)
tela = Image.new('RGB', (1366, 768), (12, 12, 12))
t = ImageDraw.Draw(tela)
fc = ImageFont.truetype(F + 'consola.ttf', 20)
linhas = [r'PS C:\projetos\contas> python conta.py', 'Traceback (most recent call last):',
          r'  File "C:\projetos\contas\conta.py", line 31, in <module>', '    print(media(valores))',
          r'  File "C:\projetos\contas\conta.py", line 12, in media', '    return sum(lista) / len(lista)',
          '           ~~~~~~~~~~^~~~~~~~~~~', 'ZeroDivisionError: division by zero', r'PS C:\projetos\contas> ']
for i, l in enumerate(linhas):
    t.text((16, 16 + i * 28), l, font=fc, fill=(230, 80, 80) if 'Error' in l else (204, 204, 204))
tela.save(saida / 'erro-terminal.png')

# 4. Um gráfico de barras
g = Image.new('RGB', (900, 560), 'white')
gd = ImageDraw.Draw(g)
fa = ImageFont.truetype(F + 'arial.ttf', 22)
gd.text((30, 20), 'Gastos por mês (R$)', font=ImageFont.truetype(F + 'arialbd.ttf', 28), fill='black')
for i, (mes, v) in enumerate([('Jan', 1200), ('Fev', 850), ('Mar', 1530), ('Abr', 990), ('Mai', 1100)]):
    x = 90 + i * 160
    gd.rectangle((x, 500 - v * 0.25, x + 90, 500), fill=(70, 110, 200))
    gd.text((x + 25, 510), mes, font=fa, fill='black')
    gd.text((x + 10, 470 - v * 0.25), str(v), font=fa, fill='black')
g.save(saida / 'grafico.png')

# 5. Uma foto de verdade (papel de parede do Windows) e 6. uma tela do Solis
shutil.copy('C:/Windows/Web/Wallpaper/ThemeA/img20.jpg', saida / 'foto.jpg')
