"""Onde dá pra andar e em que altura: a rua, as calçadas, o jardim e a trilha até perto da casa do lago.
   anda.py -> out/vivo/anda.bin (altura em mm, casa de 10 cm), anda.json e out/anda.png pra conferir"""
import sys,os,json,math,time; AQ=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQ,AQ+'/../casa',AQ+'/../galpao']; T0=time.time()
import leva,vila; from leva import *
P=.1; X=np.arange(-103,-5,P); Y=np.arange(-7,21,P); limpa(); d=np.load(OUT+'/tudo.npz'); nm=[str(x) for x in d['nomes']]; PV=[];PT=[];b=0
for i,n in enumerate(nm):
    a,t=d[f'{i}_a'][:,:3],d[f'{i}_t']; q=a[t]; lo,hi=q.min(1),q.max(1); m=(hi[:,0]>-103.4)&(lo[:,0]<-4.6)&(hi[:,1]>-7.6)&(lo[:,1]<21.4)&(lo[:,2]<3.2)&(hi[:,2]>-1.5)
    if m.any(): PV.append(a); PT.append(t[m]+b); b+=len(a)
o=leva._malha_np('m',np.concatenate(PV),np.concatenate(PT)); dg=bpy.context.evaluated_depsgraph_get(); dg.update(); e=o.evaluated_get(dg); print('malha',len(o.data.polygons),round(time.time()-T0,1),flush=True)
Z=np.load(OUT+'/verde.npz'); TR_=[(x[0],x[1],(.34 if k=='abeto' else .30)*x[4]+.24) for k in('abeto','muda') for x in Z[k] if x[8]<4]; cx=(JAR[0]+JAR[1])/2; TR_+=[(JAR[0]+1.6,YC-LR-CAL-.09-5.2,.55),(JAR[1]-1.5,YC-LR-CAL-.09-8.4,.5)]
def esperado(x,y):
    """a altura do chão que se espera aqui; None fora do que se anda"""
    s=abs(y-YC)
    if -101.3<x<-46.7 and s<LR+CAL-.05: return ZV+.05+.055*(1-(s/LR)**2) if s<LR-.02 else ZV+.17
    if -47.5<=x<-46.3 and s<3.35: return max(ZV+.06,vila.alt(x,y))
    if JAR[0]+.35<x<JAR[1]-.35 and 2.6<y<YC-LR-CAL+.06: return ZV+.04 if abs(x-cx)<.86 else ZV+.02
    if x>-46.9 and x<-6.2 and vila.dt(x,y)<1.75: return vila.alt(x,y)
RO=[(math.cos(k*math.pi/4),math.sin(k*math.pi/4)) for k in range(8)]; H=np.full((len(Y),len(X)),-32768,'i2'); raio=lambda p,v,l: e.ray_cast(V(p),V(v),distance=l)
for j,y in enumerate(Y):
    for i,x in enumerate(X):
        x_,y_=x+P/2,y+P/2; z=esperado(x_,y_)
        if z is None or any((x_-a)**2+(y_-b)**2<r*r for a,b,r in TR_): continue
        bom=[]
        for dx,dy in((0,0),(-.035,.03),(.03,-.035)):
            h,q,_,_=raio((x_+dx,y_+dy,z+1.85),(0,0,-1),2.3)
            if h and -.2<=q.z-z<=.2: bom.append(q.z)
        if len(bom)<2: continue
        if any(raio((x_-a*.06,y_-b*.06,z+k),(a,b,0),.12)[0] for k in(.4,.95,1.5) for a,b in RO[:4]): continue             # parede ou poste que o raio de cima não vê
        H[j,i]=round(sorted(bom)[len(bom)//2]*1000)
# só o que se alcança a partir da rua
from scipy import ndimage; L,n=ndimage.label(H>-32768); k=L[int((16-Y[0])/P),int((-52.5-X[0])/P)]; print('partes',n,'da rua',(L==k).sum()); H[L!=k]=-32768
H.astype('<i2').tofile(OUT+'/anda.bin'); json.dump({'x0':float(X[0]),'y0':float(Y[0]),'p':P,'nx':len(X),'ny':len(Y),'trilha':[list(q) for q in vila.TR if q[0]<-7]},open(OUT+'/anda.json','w'))
from PIL import Image; g=np.where(H>-32768,np.clip((H/1000+1)*90+70,0,255),0).astype('u1'); Image.fromarray(np.flipud(g)).resize((len(X)*2,len(Y)*2),0).save(AQ+'/out/anda.png'); print('pronto',round(time.time()-T0,1))
