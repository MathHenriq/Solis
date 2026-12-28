import sys,numpy as np; from PIL import Image
Image.MAX_IMAGE_PIXELS=None
def enche(a,m):   # preenche o vazio da textura com a cor vizinha (puxa e empurra)
    a=a.astype('f4'); P=[(a*m[...,None],m.astype('f4'))]
    while P[-1][1].shape[0]>4:
        c,w=P[-1]; r=lambda x:(x[::2,::2]+x[1::2,::2]+x[::2,1::2]+x[1::2,1::2])/4
        c,w=r(c),r(w); k=np.where(w>0,1/np.maximum(w,1e-6),0); P.append((c*k[...,None],(w>0).astype('f4')))
    x=P[-1][0]
    for c,w in P[-2::-1]: x=np.where(w[...,None]>0,c,x.repeat(2,0).repeat(2,1))
    return x
b=np.asarray(Image.open('vivo/fixo-dia.png').convert('RGB')); m=b.max(-1)>1
from PIL import ImageFilter
F=lambda x,f:np.asarray(Image.fromarray(x).filter(f))
g=b.max(-1); viz=F(g,ImageFilter.MaxFilter(7)).astype('f4'); borda=F((m*255).astype('uint8'),ImageFilter.MinFilter(5))==0
m=m&~(borda&(g<viz*.72)); print('cheio',round(m.mean(),3))
for q in sys.argv[1:]:
    a=np.asarray(Image.open(f'vivo/fixo-{q}.png').convert('RGB'))
    Image.fromarray(enche(a,m).round().astype('uint8')).save(f'site/vivo/fixo-{q}.webp',quality=90,method=4)
    Image.open(f'vivo/fundo-{q}.png').convert('RGB').save(f'site/vivo/fundo-{q}.webp',quality=92,method=4)
