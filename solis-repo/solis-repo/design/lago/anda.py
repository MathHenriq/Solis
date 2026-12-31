"""Onde dá pra andar na comunidade do lago e em que altura: a volta inteira, a beira, o largo do prédio, os dois píeres e a varanda da PSIA.
   anda.py -> out/vivo/anda.bin (altura em mm, casa de 10 cm), anda.json e out/anda.png pra conferir. Um raio por casa, repartido em quatro processos."""
import sys,os,json,time; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import leva; from leva import *; from mathutils.bvhtree import BVHTree; import multiprocessing as mp; from lago import dtri; T0=time.time()
P=.1; X=np.arange(-82,93,P); Y=np.arange(-116,5,P); d=np.load(OUT+'/tudo.npz'); PV=[];PT=[];b=0
for i,n in enumerate(d['nomes']):
    if str(n).startswith(('potted','fumaca')): continue
    a,t=d[f'{i}_a'][:,:3],d[f'{i}_t']; q=a[t]; lo,hi=q.min(1),q.max(1); m=(hi[:,0]>X[0]-1)&(lo[:,0]<X[-1]+1)&(hi[:,1]>Y[0]-1)&(lo[:,1]<Y[-1]+1)&(lo[:,2]<4)&(hi[:,2]>-1.6)
    if m.any(): PV.append(a); PT.append(t[m]+b); b+=len(a)
V_=np.concatenate(PV); T_=np.concatenate(PT); u,T_=np.unique(T_,return_inverse=True); BV=BVHTree.FromPolygons(V_[u].tolist(),T_.reshape(-1,3).tolist()); print('triângulos',len(T_)//3,round(time.time()-T0,1),flush=True)
Z=np.load(OUT+'/verde.npz'); TR=[(x[0],x[1],r*x[4]+.24) for k,r in(('abeto',.34),('muda',.30),('arvoreta',.16),('pedra',.8)) for x in Z[k]]; from scipy.spatial import cKDTree; TK=cKDTree(np.array(TR)[:,:2]); TRr=np.array(TR)[:,2]
RO=[(math.cos(k*math.pi/4),math.sin(k*math.pi/4)) for k in range(4)]; BX=V((0,0,-1))
def linha(j):
    r=np.full(len(X),-32768,'i2'); y=Y[j]+P/2
    for i,x in enumerate(X):
        x+=P/2; m=margem(x,y); pier=min(math.hypot(x+3,y+13),math.hypot(x-11,y+88))<16                                     # sobre a água, só o que tem tábua embaixo
        if m<.35 and not pier: continue
        if m>9 and dtri(x,y)>1.9 and math.hypot(x,y)>9:
            q=[no_lote(x,y,L) for L in LOTES]
            if not(abs(q[0][0])<13 and -9<q[0][1]<-.1 or any(abs(u)<2.4 and -9<v<-.1 for u,v in q[1:])): continue
        if any((x-TR[k][0])**2+(y-TR[k][1])**2<TRr[k]**2 for k in TK.query_ball_point((x,y),1.7)): continue
        z0=lago.alt(x,y) if m>-.2 else -9; bom=[]
        for dx,dy in((0,0),(-.035,.03),(.03,-.035)):
            h=BV.ray_cast(V((x+dx,y+dy,max(z0,fora.AGUA)+2.35)),BX,4)[0]
            if h and (h.z>fora.AGUA+.2 and h.z-max(z0,fora.AGUA)<1.25): bom.append(h.z)
        if len(bom)<2: continue
        z=sorted(bom)[len(bom)//2]
        if any(BV.ray_cast(V((x-a*.06,y-c*.06,z+k)),V((a,c,0)),.12)[0] for k in(.4,.95,1.5) for a,c in RO): continue      # parede ou poste que o raio de cima não vê
        r[i]=round(z*1000)
    return r
if __name__=='__main__':
    with mp.get_context('fork').Pool(4) as q: H=np.stack(q.map(linha,range(len(Y)),8))
    # entre a beira e a primeira tábua de cada píer há até um metro e pouco de água rasa, com degrau: vira uma rampa, senão ninguém sobe nele
    from scipy.ndimage import distance_transform_edt as EDT; YY,XX=np.mgrid[:H.shape[0],:H.shape[1]]
    for a,b_ in((-3.4,-8.0),(10.6,-92.8)):
        j0,i0=int((b_-Y[0])/P),int((a-X[0])/P); s=np.s_[j0-90:j0+90,i0-90:i0+90]; h=H[s].astype(float); ok=h>-32768; mg=np.array([[margem(X[i]+P/2,Y[j]+P/2) for i in range(i0-90,i0+90)] for j in range(j0-90,j0+90)]); tab=ok&(mg<.2)&(h>-620); seco=ok&~tab; d1,(p1,q1)=EDT(~tab,return_indices=True); d2,(p2,q2)=EDT(~seco,return_indices=True); vao=(d1<18)&(d2<18)&~tab&(d1+d2<20); w=d2/np.maximum(d1+d2,1e-6); print('píer: tábuas',tab.sum(),'vão',vao.sum()); r=h[p1,q1]*w+h[p2,q2]*(1-w); h[vao]=r[vao]; H[s]=h.astype('i2')
    # só o que se alcança a pé a partir da varanda, com degrau de até 30 cm
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components; n=H.size; I=np.arange(n).reshape(H.shape); E=[]
    for a,b_ in((np.s_[:,1:],np.s_[:,:-1]),(np.s_[1:],np.s_[:-1])): k=(H[a]>-32768)&(H[b_]>-32768)&(np.abs(H[a].astype(int)-H[b_])<300); E.append(np.stack([I[a][k],I[b_][k]]))
    E=np.concatenate(E,1); _,L=connected_components(coo_matrix((np.ones(E.shape[1],'i1'),(E[0],E[1])),(n,n)),False); L=L.reshape(H.shape); cel=lambda x,y:L[int((y-Y[0])/P),int((x-X[0])/P)]; k=cel(-1.9,-2.1); tot=(H>-32768).sum(); H=np.where(L==k,H,-32768).astype('i2'); print('casas de 10 cm',tot,'que se alcançam',(H>-32768).sum())
    print('alcança:',{n:bool(cel(x,y)==k) for n,(x,y) in {'largo':(12.6,-101.5),'píer dela':(-3.9,-11.5),'píer do prédio':(10.4,-89),**{f'porta {i}':(c[0]-1.4*math.cos(c[2]),c[1]-1.4*math.sin(c[2])) for i,c in enumerate(CASAS)}}.items()})
    print('casas em volta de cada píer:',[int((H[int((b-9-Y[0])/P):int((b+9-Y[0])/P),int((a-9-X[0])/P):int((a+9-X[0])/P)]>-32768).sum()) for a,b in((-3,-13),(11,-88))])
    H.astype('<i2').tofile(OUT+'/anda.bin'); json.dump({'x0':float(X[0]),'y0':float(Y[0]),'p':P,'nx':len(X),'ny':len(Y)},open(OUT+'/anda.json','w'))
    from PIL import Image; g=np.where(H>-32768,np.clip((H/1000+1)*90+70,0,255),0).astype('u1'); Image.fromarray(np.flipud(g)).save(AQ+'/out/anda.png'); print('pronto',round(time.time()-T0,1))
