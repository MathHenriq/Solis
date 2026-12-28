"""Onde dá pra andar: grade de 8 cm no chão e no mezanino (a escada é conta, no ao vivo)."""
import sys; sys.path.insert(0,'.')
import numpy as np; from nucleo import *
bpy.ops.wm.open_mainfile(filepath=AQUI+'/out/vivo/base.blend')
for n in ('alvo','sondas'): bpy.data.objects.remove(bpy.data.objects[n])
dg=bpy.context.evaluated_depsgraph_get(); sc=bpy.context.scene; P=.08; X=np.arange(-5.5,5.5,P); Y=np.arange(-2.9,17.0,P); R={}
for nome,z0,lo,hi,topo in (('chao',0,-.06,.13,1.86),('mez',2.78,-.05,.12,1.7)):
    g=np.zeros((len(Y),len(X)),'u1')
    for j,y in enumerate(Y):
        for i,x in enumerate(X):
            ok=1
            for dx,dy in ((.04,.04),(.015,.06),(.065,.02)):
                h,q,_,_,_,_=sc.ray_cast(dg,V((x+dx,y+dy,z0+topo)),V((0,0,-1)),distance=topo+.3)
                if not h or not lo<=q.z-z0<=hi: ok=0; break
            g[j,i]=ok
    if nome=='chao': g[(Y>-1.5)&(Y<-.86)]=((X>-.86)&(X<1.12)).astype('u1'); g[Y<-1.4]&=((X>-1.1)&(X<1.1)).astype('u1')
    R[nome]=g; print(nome,g.mean())
from PIL import Image
for k,g in R.items(): Image.fromarray(np.flipud(g*255)).resize((g.shape[1]*3,g.shape[0]*3),0).save(f'out/anda_{k}.png')
json.dump({'x0':float(X[0]),'y0':float(Y[0]),'p':P,'nx':len(X),'ny':len(Y),**{k:''.join(map(str,g.ravel())) for k,g in R.items()}},open('out/vivo/anda.json','w'))
