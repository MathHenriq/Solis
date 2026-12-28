"""O letreiro pintado no tijolo quando o prédio era uma fábrica de instrumentos. Desbotado, com a tinta caindo."""
from PIL import Image,ImageDraw,ImageFont,ImageFilter; import numpy as np
W,H=2600,1000; n=np.random.default_rng(4); L=Image.new('L',(W,H)); d=ImageDraw.Draw(L); f=lambda n,t:ImageFont.truetype(f'fontes/{n}.ttf',t)
d.rectangle([20,20,W-20,H-20],outline=255,width=16); d.rectangle([52,52,W-52,H-52],outline=255,width=5)
d.text((W/2,215),'OFICINA DO SOL',font=f('PlayfairDisplaySC',250),fill=255,anchor='mm'); d.line([(300,395),(W-300,395)],fill=255,width=8)
d.text((W/2,555),'INSTRUMENTOS DE PRECISÃO',font=f('Oswald',178),fill=255,anchor='mm'); d.text((W/2,800),'BÚSSOLAS · RELÓGIOS · ESFERAS',font=f('Oswald',112),fill=255,anchor='mm')
a=np.asarray(L).astype('f4')/255
def ru(s,k=1): return np.asarray(Image.fromarray((n.random((H//s+2,W//s+2))*255).astype('uint8')).resize((W,H),3)).astype('f4')/255
z=.45*ru(160)+.3*ru(40)+.15*ru(10)+.1*ru(3); z=(z-z.min())/(z.max()-z.min())
t=np.asarray(Image.open('ph/red_bricks_04/red_bricks_04_diff_2k.jpg').convert('L')).astype('f4')/255; e=2048/2.5*3.9/W   # 3,9 m de largura
yy,xx=np.mgrid[0:H,0:W]; tj=t[((H-yy)*e).astype(int)%2048*-1,(xx*e).astype(int)%2048]
al=a*np.clip((z-.26)*3.2,0,1)*np.clip(.35+tj*2.2,0,1)*.62
im=np.dstack([np.full((H,W),225),np.full((H,W),212),np.full((H,W),180),al*255]).astype('uint8'); Image.fromarray(im,'RGBA').save('tex/letreiro.png')
# mostrador do relógio de estação
S=1024; i=Image.new('RGB',(S,S),'#efe6cf'); d=ImageDraw.Draw(i); import math
for k in range(60):
    q=k*math.tau/60; r0=.40 if k%5 else .35; w=6 if k%5 else 20; c=S/2; d.line([(c+S*r0*math.sin(q),c-S*r0*math.cos(q)),(c+S*.445*math.sin(q),c-S*.445*math.cos(q))],fill='#1b1a18',width=w)
d.ellipse([S*.03,S*.03,S*.97,S*.97],outline='#1b1a18',width=8); d.text((S/2,S*.66),'OFICINA DO SOL',font=f('PlayfairDisplaySC',44),fill='#3a332a',anchor='mm'); i.save('tex/mostrador.png')
