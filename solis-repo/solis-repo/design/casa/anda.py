"""Onde dá pra andar, e em que altura: a casa, a varanda, os degraus, a trilha, o terreiro e o píer; o jirau é outro andar."""
import sys,os; AQ=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQ,AQ+'/../galpao']
import numpy as np; from nucleo import *; from casa import *; import fora
bpy.ops.wm.open_mainfile(filepath=AQ+'/out/vivo/base.blend'); [bpy.data.objects.remove(bpy.data.objects[n]) for n in ('alvo','sondas','agua')]
for o in list(bpy.data.objects):
    if o.type=='MESH' and o.name.startswith('s_') : bpy.data.objects.remove(o)
dg=bpy.context.evaluated_depsgraph_get(); sc=bpy.context.scene; P=.08; X=np.arange(-11,11,P); Y=np.arange(-16.2,9.4,P); a=math.radians(-8); PX,PY=-3.4,-8.0
Z=np.load(AQ+'/out/vivo/verde.npz'); TR=[(x[0],x[1],(.34 if e=='abeto' else .30)*x[4]+.22) for e in('abeto','muda','arvoreta') for x in Z[e] if abs(x[0])<13 and -17<x[1]<11]; TR+=[(x[0],x[1],1.15*x[4]) for x in Z['pedra']]
def pier(x,y): dx,dy=x-PX,y-PY; return dx*math.cos(a)+dy*math.sin(a),-dx*math.sin(a)+dy*math.cos(a)
def altura(x,y):
    """a altura do chão esperado aqui, e se é chão de madeira; None fora do que se anda"""
    if -HX+.1<x<HX-.1 and .16<y<FD-.16: return P0,1
    if -2.2<x<-1.2 and -.2<=y<=.16: return P0,1
    if -HX<x<HX and VAR+.06<y<=-.1: return P0-.04,1
    if -2.35<x<-1.05 and VAR-.40<y<=VAR+.06: return P0-.21,1
    if -2.35<x<-1.05 and VAR-.72<y<=VAR-.40: return P0-.38,1
    u,v=pier(x,y)
    if abs(u)<.62 and -7.0<v<-.16: return AG+.44,1
    if abs(u)<.62 and -.16<=v<.95: k=max(0,(v-.12)/.83); k=k*k*(3-2*k); return AG+.44+(fora.alt(x,y)-AG-.44)*k,2                     # o passo do píer pro chão (44 cm)
    if abs(u)<1.0 and v<-.6: return None
    if fora.margem(x,y)<(-.25 if fora.dtri(x,y)<.62 else .25) or max(0,abs(x)-6.6)+max(0,y-6.4)>2.6 or y>FD+.6: return None
    if -HX-.3<x<HX+.3 and VAR-.1<y<FD+.4: return None
    return fora.alt(x,y),0
AG=fora.AGUA; n=(len(Y),len(X)); H=np.full(n,-32768,'i2'); M_=np.zeros(n,'u1')
for j,y in enumerate(Y):
    for i,x in enumerate(X):
        r=altura(x+P/2,y+P/2)
        if r is None: continue
        z,mad=r
        if mad==2: H[j,i]=round(z*1000); continue
        bom=[]                                                    # cinco raios: a fresta entre duas tábuas não é buraco
        for dx,dy in ((.5,.5),(.15,.3),(.85,.4),(.3,.85),(.7,.12)):
            h,q,_,_,_,_=sc.ray_cast(dg,V((x+P*dx,y+P*dy,z+1.86)),V((0,0,-1)),distance=2.4)
            if h and -.16<=q.z-z<=.17: bom.append(q.z)
        livre=mad and (-2.1<x+P/2<-1.3 and (abs(y+P/2)<.34 or VAR-.72<y+P/2<VAR+.35))
        if livre: H[j,i]=round(z*1000); M_[j,i]=1; continue
        if len(bom)<3: continue
        qz=sorted(bom)[len(bom)//2]
        if not mad and any((x-a_)**2+(y-b_)**2<r_*r_ for a_,b_,r_ in TR): continue
        H[j,i]=round((z if mad else qz)*1000) if not mad or abs(qz-z)<.08 else -32768; M_[j,i]=mad
J=np.zeros(n,'u1')
for j,y in enumerate(Y):
    for i,x in enumerate(X):
        if not(-HX+.12<x<HX-.15 and MZ0-.12<y<FD-.2): continue
        h,q,_,_,_,_=sc.ray_cast(dg,V((x+P/2,y+P/2,MEZ+1.5)),V((0,0,-1)),distance=1.8); J[j,i]=h and abs(q.z-MEZ)<.12
print('chão',(H>-32768).mean(),'jirau',J.mean()); import base64
from PIL import Image; k=np.where(H>-32768,np.clip((H/1000+1)*110+40,0,255),0).astype('u1'); Image.fromarray(np.flipud(np.stack([k,np.where(M_>0,k,0),J*200],2).astype('u1'))).resize((n[1]*3,n[0]*3),0).save(AQ+'/out/anda.png')
json.dump({'x0':float(X[0]),'y0':float(Y[0]),'p':P,'nx':n[1],'ny':n[0],'alt':base64.b64encode(H.astype('<i2').tobytes()).decode(),'mad':''.join(map(str,M_.ravel())),'jir':''.join(map(str,J.ravel())),'mez':MEZ,'p0':P0,'esc':[.71,MZ0-.88,MZ0-.02]},open(AQ+'/out/vivo/anda.json','w'))
