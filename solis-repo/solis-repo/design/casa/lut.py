"""A revelação dos quadros (AgX, contraste médio-alto, branco em 5550 K) numa tabela 48³ pro ao vivo. A exposição fica de fora: muda ao entrar e sair."""
import sys,os; AQ=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQ,AQ+'/../galpao']
from nucleo import *; import numpy as np
N=48; t=np.linspace(0,1,N); LO,HI=-12.0,6.0; lin_=2**(LO+t*(HI-LO)); lin_[0]=0; OUT=AQ+'/out/vivo'
B,G,R=np.meshgrid(lin_,lin_,lin_,indexing='ij'); a=np.stack([R,G,B,np.ones_like(R)],-1).reshape(N*N,N,4)[::-1]
s=bpy.context.scene; i=bpy.data.images.new('l',N,N*N,float_buffer=True,alpha=False); i.colorspace_settings.name='Linear Rec.709'; i.pixels.foreach_set(a.astype('f4').ravel()); i.update()
s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'; s.view_settings.exposure=0; s.view_settings.use_white_balance=True; s.view_settings.white_balance_temperature=5550; f=s.render.image_settings; f.file_format='PNG'; f.color_depth='16'; f.color_mode='RGB'
i.save_render(OUT+'/lut.png',scene=s); j=bpy.data.images.load(OUT+'/lut.png'); j.colorspace_settings.name='Non-Color'; p=np.empty(N*N*N*4,'f4'); j.pixels.foreach_get(p); p=p.reshape(N*N,N,4)[::-1].reshape(N,N,N,4); print(p[0,0,0],p[20,20,20],p[30,30,30],p[-1,-1,-1])
(p*65535+.5).clip(0,65535).astype('u2').tofile(OUT+'/lut.bin')
