"""Atlas · Pesquisador: o autômato cartógrafo. Monta tudo, assenta o pano, pesa cada ponto nos ossos e grava out/atlas.npz.
   atlas.py            monta e grava     |   atlas.py ve   monta e fotografa"""
import sys,time; sys.path.insert(0,'.'); from corpo import *; import corpo,cabeca,json
from scipy.spatial import cKDTree, ConvexHull
T0=time.time(); PARTES=[]; NC=12                                                    # NC: correntes da saia
def diz(*a): print(*a,round(time.time()-T0,1))
def avesso(n,V,N,T):
    """o lado de fora tem que ser a frente do triângulo (só a frente é desenhada ao vivo)"""
    if n in('cabelo','nuca'):
        from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components as cc
        k,g=cc(coo_matrix((np.ones(len(T)),(T[:,0],T[:,1])),(len(V),len(V))),False); q=g[T[:,0]]; C=np.stack([np.bincount(g,V[:,c],k) for c in range(3)],1)/np.bincount(g,minlength=k)[:,None]; A,B,D=(V[T[:,i]]-C[q] for i in range(3)); ruim=np.bincount(q,np.einsum('ij,ij->i',A,np.cross(B,D)),k)<0; T=np.where(ruim[q][:,None],T[:,::-1],T); N=np.where(ruim[g][:,None],-N,N); diz(n,'mechas viradas',int(ruim.sum()),'de',k)
    f=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]]); return N,(T[:,::-1] if (np.einsum('ij,ij->i',f,N[T].mean(1))>0).mean()<.5 else T)
def poe(n,m,V,N,T,W): V=np.asarray(V,'f4'); T=np.asarray(T,'i8'); N=np.asarray(N if N is not None else normais(V,T),'f4'); N,T=avesso(n,V,N,T); PARTES.append((n,m,np.asarray(V,'f4'),np.asarray(N if N is not None else normais(V,T),'f4'),np.asarray(T,'u4'),W))
def normais(V,T):
    V=np.asarray(V,float); N=np.zeros_like(V); f=np.cross(V[T[:,1]]-V[T[:,0]],V[T[:,2]]-V[T[:,0]])
    for k in range(3): np.add.at(N,T[:,k],f)
    return N/(np.linalg.norm(N,axis=1,keepdims=True)+1e-12)
def do_blender(o):
    me=o.data; me.calc_loop_triangles(); V_=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',V_); T_=np.empty(len(me.loop_triangles)*3,'i4'); me.loop_triangles.foreach_get('vertices',T_); return V_.reshape(-1,3),T_.reshape(-1,3)
def reduz(v,n):
    """menos triângulos, com a forma (e a normal) preservada"""
    V_,N_,T_=v
    if len(T_)<=n: return V_,N_,T_
    o=pro_blender('r',V_,None,T_); m=o.modifiers.new('d','DECIMATE'); m.ratio=n/len(T_); dg=bpy.context.evaluated_depsgraph_get(); r=bpy.data.objects.new('r2',bpy.data.meshes.new_from_object(o.evaluated_get(dg))); A_,B_=do_blender(r); bpy.data.objects.remove(o); bpy.data.objects.remove(r); d,i=cKDTree(V_).query(A_,k=3); w=1/(d+1e-5); M_=(N_[i]*w[...,None]).sum(1); return A_,M_/np.linalg.norm(M_,axis=1,keepdims=True),B_
# ---- pesos: dicionário osso -> peso por ponto
sm=lambda a,b,x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def so(o): return lambda P: {o:np.ones(len(P))}
def w_bota(s):
    def f(P):
        t=sm(.075,.125,P[:,2]); d=sm(-.070,-.115,P[:,1])*(1-t); return {f'canela.{s}':t,f'pe.{s}':(1-t)*(1-d),f'dedos.{s}':(1-t)*d}
    return f
def w_calca(P):
    s=np.where(P[:,0]>0,1,0); q=sm(.97,.86,P[:,2]); k=sm(.555,.455,P[:,2]); m=sm(.0,.035,np.abs(P[:,0])); W={'quadril':1-q*m}
    for n,l in (('e',s),('d',1-s)): W[f'coxa.{n}']=q*m*(1-k)*l; W[f'canela.{n}']=q*m*k*l
    return W
def w_tronco(P):
    z=P[:,2]; a=sm(1.02,1.12,z); b=sm(1.12,1.25,z); return {'quadril':1-a,'coluna':a*(1-b),'peito':b}
def braco_t(P,s):
    l=1 if s=='e' else -1; o=A(*J[f'braco.{s}']); c=A(*J[f'antebraco.{s}']); x=dirv(o,c); y=dirv(c,J[f'mao.{s}']); return (P-o)@x,(P-c)@(x+y)/1.98,(P[:,0]*l>.05)
def w_casaco(P,manga=1.,teto=1.):
    W=w_tronco(P); z=P[:,2]
    for s in 'ed':
        t,k,la=braco_t(P,s); a=sm(-.055,.075,t)*la*manga*(z>1.0-.6*(np.abs(P[:,0])>.3))*sm(.10,.19,np.abs(P[:,0])); a=np.minimum(a,teto); om=sm(-.13,-.01,t)*la*(1-a)*sm(1.30,1.40,z)*.55*sm(.06,.14,np.abs(P[:,0])); r=1-a-om; b=sm(-.05,.05,k)*(manga==1.)
        for n in list(W): W[n]=W[n]*r
        W[f'ombro.{s}']=om; W[f'braco.{s}']=a*(1-b); W[f'antebraco.{s}']=a*b
    # saia: correntes em volta da cintura; a abertura da frente e a fenda de trás não misturam os dois lados
    sa=sm(1.035,.985,z)*(np.hypot(P[:,0],P[:,1])<.42)*(1-sum(W[f'braco.{s}']+W[f'antebraco.{s}'] for s in 'ed')); th=np.degrees(np.arctan2(P[:,0],-P[:,1]))%360; u_=th/360*NC-.5; i=np.floor(u_).astype(int); f=u_-i; f=np.where(i<0,1,np.where(i>=NC-1,0,f)); i=np.clip(i,0,NC-2); mt=NC//2-1; f=np.where((i==mt),np.where(f<.5,0,1),f); hz=np.clip((ZS[0]-z)/(ZS[0]-ZS[-1])*(len(ZS)-1),0,len(ZS)-1.001); h=np.floor(hz).astype(int); g=hz-h; g=sm(.0,1.,g)
    for n in list(W): W[n]=W[n]*(1-sa)
    for c in range(NC):
        pc=np.where(i==c,1-f,0)+np.where(i+1==c,f,0)
        for k in range(len(ZS)-1): W[f'saia{c}_{k}']=sa*pc*(np.where(h==k,1-g*.5*(k<len(ZS)-2),0)+np.where(h==k-1,g*.5,0))
    return W
ZS=[1.0,.86,.715,.57,.42]
for c in range(NC):
    a=math.radians((c+.5)*360/NC); t=lambda z: np.clip((CINT-z)/(CINT-HEM),0,1); r=lambda z: .118+.128*t(z)**.88
    for k in range(len(ZS)-1): J[f'saia{c}_{k}']=(math.sin(a)*r(ZS[k])*1.08,-math.cos(a)*r(ZS[k])*.9,ZS[k]); PAI[f'saia{c}_{k}']=f'saia{c}_{k-1}' if k else 'quadril'
def quatro(W,n):
    """os quatro ossos que mais puxam cada ponto"""
    k=list(W); M_=np.stack([np.broadcast_to(W[x],(n,)) for x in k],1).astype('f4'); o=np.argsort(-M_,1)[:,:4]; w=np.take_along_axis(M_,o,1); w=np.pad(w,((0,0),(0,4-w.shape[1]))) if w.shape[1]<4 else w; o=np.pad(o,((0,0),(0,4-o.shape[1]))) if o.shape[1]<4 else o; ru=w.sum(1)<.05; o[ru,0]=k.index('quadril') if 'quadril' in k else o[ru,0]; w[ru]=0; w[ru,0]=1; w/=w.sum(1,keepdims=True); return np.array([OSSOS.index(x) for x in k])[o].astype('u1'),w
def macia(V_,T_,n=3):
    """tira o tremor do tamanho da malha sem encolher a dobra (Taubin)"""
    E=np.unique(np.sort(np.concatenate([T_[:,[0,1]],T_[:,[1,2]],T_[:,[2,0]]]),1),axis=0); E=np.concatenate([E,E[:,::-1]]); c=np.bincount(E[:,0],minlength=len(V_))[:,None]
    for _ in range(n):
        for l in (.55,-.57): V_=V_+l*(np.stack([np.bincount(E[:,0],V_[E[:,1],k],len(V_)) for k in range(3)],1)/np.maximum(c,1)-V_)
    return V_
def pano(o,nome,mat,forro,peso,filtro=None,esp=.0045):
    """malha simulada -> lado de fora, forro e a árvore pra prender galões e botões nela"""
    V_,T_=do_blender(o); V_=macia(V_,T_); N_=normais(V_,T_); W=peso(V_); poe(nome,mat,V_,N_,T_,peso)
    c=V_[T_].mean(1); f=np.ones(len(T_),bool) if filtro is None else filtro(c); T2=T_[f][:,::-1]; us,inv=np.unique(T2,return_inverse=True); Vi=V_[us]-N_[us]*esp; Wi={k:np.asarray(x)[us] for k,x in W.items()}; poe(nome+'_forro',forro,Vi,-N_[us],inv.reshape(-1,3),lambda P,Wi=Wi: Wi)
    return V_,N_,T_,cKDTree(V_),W
def preso(k): return lambda P: {n:np.asarray(x)[k[3].query(P)[1]] for n,x in k[4].items()}
def bordas(T_):
    e={}; 
    for a,b,c in T_:
        for x,y in ((a,b),(b,c),(c,a)): e[(x,y)]=1
    pr={x:y for x,y in e if (y,x) not in e}; L=[]
    while pr:
        a,b=pr.popitem(); l=[a,b]
        while b in pr: b=pr.pop(b); l.append(b)
        if len(l)>12: L.append(l[:-1] if l[0]==l[-1] else l)
    return L
def alisa(P,n=8,fecha=True):
    P=np.array(P)
    for _ in range(n): Q=(np.roll(P,1,0)+2*P+np.roll(P,-1,0))/4; P=Q if fecha else np.vstack([P[:1],Q[1:-1],P[-1:]])
    return P
def galoes(k,nome,mat,r=.0042):
    for i,l in enumerate(bordas(k[2])):
        P=alisa(k[0][l]); P=P[::2] if len(P)>60 else P; V_,N_,T_=cano(P,r,7,True); poe(f'{nome}{i}',mat,V_,N_,T_,preso(k))
def cinta(P,F,larg,esp,fecha=True):
    """tira de couro: P caminho, F direção pra fora"""
    P=np.array(P);F=np.array(F); m=len(P); T=np.roll(P,-1,0)-np.roll(P,1,0); 
    if not fecha: T=np.gradient(P,axis=0)
    T/=np.linalg.norm(T,axis=1,keepdims=True); F=F-(F*T).sum(1,keepdims=True)*T; F/=np.linalg.norm(F,axis=1,keepdims=True); B=np.cross(T,F); pf=[(-1,0),(-1,.7),(-.88,1),(0,1.12),(.88,1),(1,.7),(1,0)]; n=len(pf); V_=np.concatenate([P+B*x*larg/2+F*y*esp for x,y in pf]).reshape(n,m,3).transpose(1,0,2).reshape(-1,3); T_=[]
    for i in range(m if fecha else m-1):
        for q in range(n-1): a,b,c,d=i*n+q,i*n+q+1,((i+1)%m)*n+q+1,((i+1)%m)*n+q; T_+=[(a,b,c),(a,c,d)]
    T_=np.array(T_); N_=normais(V_,T_); 
    if (N_*np.repeat(F,n,0)).sum()<0: T_=T_[:,::-1]; N_=-N_
    return V_,N_,T_
def volta(P,centro,nor,larg_,n=90,folga=.004):
    """o laço esticado (casco convexo) em volta dos pontos que estão perto do plano"""
    centro=A(*centro);nor=A(*nor);nor/=np.linalg.norm(nor); x=np.cross(nor,A(0,1,0)); x/=np.linalg.norm(x); y=np.cross(nor,x); d=(P-centro)@nor; Q=P[np.abs(d)<larg_]-centro; Q=np.stack([Q@x,Q@y],1); H=Q[ConvexHull(Q).vertices]; H=np.vstack([H,H[:1]]); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(H,axis=0),axis=1))]; t=np.linspace(0,s[-1],n,endpoint=False); R_=np.stack([np.interp(t,s,H[:,k]) for k in (0,1)],1); R_=alisa(R_,3); T=np.roll(R_,-1,0)-np.roll(R_,1,0); F=np.stack([T[:,1],-T[:,0]],1); F/=np.linalg.norm(F,axis=1,keepdims=True); F*=np.sign((F*(R_-R_.mean(0))).sum()); R_=R_+F*folga; return centro+R_[:,:1]*x+R_[:,1:]*y,F[:,:1]*x+F[:,1:]*y
def guarda(o,n): V_,T_=do_blender(o); q=[list(f.vertices) for f in o.data.polygons]; np.savez(f'out/pano_{n}.npz',v=V_,q=np.array([x+[x[-1]]*(4-len(x)) for x in q]))
def busca(n): d=np.load(f'out/pano_{n}.npz'); me=bpy.data.meshes.new(n); me.from_pydata(d['v'].tolist(),[],[list(dict.fromkeys(x)) for x in d['q'].tolist()]); me.update(); o=bpy.data.objects.new(n,me); bpy.context.scene.collection.objects.link(o); return o
def casaco_(quadros,c):
    # casaco
    v=malha(casaco,(-.62,-.36,.33),(.62,.36,1.54),.010); k=remalha(v[0],v[2],.0125,'casaco'); W_=A(*j('mao.e')); X=dirv(j('antebraco.e'),j('mao.e'))
    def fora(q):
        x,y,z=abs(q.x),q.y,q.z
        return z<HEM or (x>.3 and (A(x,y,z)-W_)@X>-.010) or (z>1.42 and math.hypot(x,(y-.014)*1.05)<.066) or (y<0 and z<CINT+.02 and x<.012+.034*max(0,(CINT-z)/.6)) or (y>0 and z<.80 and x<.004+.014*(.80-z)/.4)
    corta(k,fora); alisa_borda(k)
    def pino(q):
        x,z=abs(q.x),q.z
        return 1. if (x<.15 and z>1.41) or (abs(z-CINT)<.022 and x<.2) or (x>.3 and (A(x,q.y,z)-W_)@X>-.026) else 0.
    simula(k,quadros,.075,pino,[c]); diz('casaco'); return k
LONGE={'livro':(2.4,0,1.0),'mapa':(3.4,0,1.0),'pasta':(4.4,0,1.0),'carta':(5.4,0,1.0),'grafite':(6.4,0,1.0)}      # onde cada objeto de mão mora no repouso (cada um é um osso solto)
def objetos():
    """o que ele segura ou deixa na mesa; frente pra -y, deitado no plano xy"""
    def folha(L_,H_,n,m_,alt,c):
        x,y=np.meshgrid(np.linspace(-1,1,n),np.linspace(-1,1,m_)); V_=np.stack([x*L_/2,y*H_/2,alt(x,y)],-1).reshape(-1,3)+A(*c); T_=[]
        for i in range(m_-1):
            for q in range(n-1): a,b,c_,d=i*n+q,i*n+q+1,(i+1)*n+q+1,(i+1)*n+q; T_+=[(a,b,c_),(a,c_,d)]
        return V_,np.array(T_)
    def placa(nome,mt,L_,H_,esp,n,m_,alt,c,osso):
        V_,T_=folha(L_,H_,n,m_,alt,c); N_=normais(V_,T_); poe(nome,mt,V_,N_,T_,so(osso)); poe(nome+'v',mt,V_-N_*esp,-N_,T_[:,::-1],so(osso))
        g=[i for i in range(n)]+[i*n+n-1 for i in range(1,m_)]+[(m_-1)*n+i for i in range(n-2,-1,-1)]+[i*n for i in range(m_-2,0,-1)]; g=np.array(g); k=len(g); a=V_[g]; b=(V_-N_*esp)[g]; T2=[]
        for i in range(k): q=(i+1)%k; T2+=[(i,k+i,k+q),(i,k+q,q)]
        V2=np.vstack([a,b]); T2=np.array(T2); N2=normais(V2,T2); f=1 if ((V2-V2.mean(0))*N2).sum()>0 else -1; poe(nome+'b',mt,V2,N2*f,T2 if f>0 else T2[:,::-1],so(osso))
    c=LONGE['livro']; lomb=lambda x: .020*np.exp(-(np.abs(x)-.0)*3.2)*np.clip(np.abs(x)*14,0,1)+.004*np.clip(np.abs(x)*14,0,1)
    placa('livro','pagina',.300,.205,.0,29,5,lambda x,y: .012+lomb(x)-.004,A(*c),'livro'); placa('livro2','pagina',.302,.206,.010,29,3,lambda x,y: .0105+lomb(x)-.004,A(*c),'livro'); placa('livroc','capa',.322,.220,.0035,15,3,lambda x,y: .0008+.010*np.exp(-np.abs(x)*9)*-.25,A(*c),'livro')
    c=LONGE['mapa']; placa('mapa','mapa',.64,.42,.0012,41,9,lambda x,y: .004+.030*np.clip((np.abs(x)-.90)/.10,0,1)**1.6+.0016*np.sin(x*9+y*3),A(*c),'mapa')
    c=LONGE['pasta']; placa('pasta','pasta',.235,.315,.014,9,9,lambda x,y: .0145+.0012*np.cos(x*2),A(*c),'pasta'); placa('pastaf','papel',.222,.300,.0008,5,5,lambda x,y: .0172+0*x,A(*c)+A(.004,.006,0),'pasta'); placa('pastac','pasta',.236,.316,.001,9,9,lambda x,y: .0190+.004*np.clip(x-.7,0,1)*3,A(*c),'pasta')
    for q in (A(0,-.045,.0215),): poe('elastico','couroe',*cano([A(*c)+q+A(x,0,.0004*math.cos(x*9)) for x in np.linspace(-.119,.119,9)],.0022,6),so('pasta'))
    c=LONGE['carta']; placa('carta','papel',.170,.115,.002,7,7,lambda x,y: .003+0*x,A(*c),'carta'); q=A(*c)+A(0,-.002,.0036); poe('lacre','lacre',*reduz(malha(lambda p: elip(p,q,(.0135+0,.0130,.0032))+.0009*np.sin(np.arctan2(p[...,1]-q[1],p[...,0]-q[0])*7),q-.018,q+.018,.0011),700),so('carta'))
    for a,b in (((-.083,.056),(0,-.004)),((.083,.056),(0,-.004))): poe(f'dobra{a[0]}','cilio',*cano([A(*c)+A(a[0],a[1],.0031),A(*c)+A(b[0],b[1],.0033)],.0005,4),so('carta'))
    c=A(*LONGE['grafite']); poe('grafite','lapis',*cano([c+A(0,0,.10),c+A(0,0,.099),c+A(0,0,-.052),c+A(0,0,-.068)],[.0004,.0036,.0036,.0008],7),so('grafite'))
def panos(quadros,so=''):
    v=malha(corpo.corpo,(-.62,-.2,.02),(.62,.2,1.58),.012); c=pro_blender('corpo',*v[:1],None,v[2])
    if so=='m': k=busca('casaco')
    else: k=casaco_(quadros,c)
    # manto curto, por cima
    c2=k.copy(); c2.data=k.data.copy(); bpy.context.scene.collection.objects.link(c2); c2.modifiers.clear()
    v=malha(manta,(-.50,-.30,1.05),(.50,.30,1.56),.010); m=remalha(v[0],v[2],.0115,'manta'); o_=A(*j('braco.e')); ax=dirv(o_,j('antebraco.e'))
    def fm(q):
        x,y,z=abs(q.x),q.y,q.z; t=(A(x,y,z)-o_)@ax
        return t>.165 or z<1.262-.035*(y>0) or (z>1.42 and math.hypot(x,(y-.014)*1.05)<.078) or (y<0 and x<.006+.09*max(0,1.41-z))
    corta(m,fm); alisa_borda(m); simula(m,quadros,.035,lambda q: 1. if q.z>1.452 and abs(q.x)<.12 else 0.,[c2]); diz('manto')
    if so!='m': guarda(k,'casaco')
    guarda(m,'manta'); [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
def monta(quadros=26):
    global OSSOS
    limpa()
    if quadros: panos(quadros,sys.argv[2] if len(sys.argv)>2 else '')
    k=busca('casaco'); m=busca('manta'); W_=A(*j('mao.e')); X=dirv(j('antebraco.e'),j('mao.e'))
    # ossos soltos: cauda do cachecol e bolsa
    for i in range(6): J[f'cauda{i}']=(.052+.006*i,.128+.030*min(1,i/1.2)-.012*i,1.478-.092*i); PAI[f'cauda{i}']=f'cauda{i-1}' if i else 'peito'
    J['bolsa']=(-.170,.02,1.00); PAI['bolsa']='quadril'
    J['raiz']=(0,0,0); PAI['raiz']=None; PAI['quadril']='raiz'
    for s,l in (('e',1),('d',-1)): J[f'olho.{s}']=tuple(CAB+ESC*A(cabeca.OLHO[0]*l,*cabeca.OLHO[1:])); PAI[f'olho.{s}']='cabeca'; J[f'palpebra.{s}']=J[f'olho.{s}']; PAI[f'palpebra.{s}']='cabeca'; J[f'palpebrab.{s}']=J[f'olho.{s}']; PAI[f'palpebrab.{s}']='cabeca'; J[f'sobrancelha.{s}']=tuple(CAB+ESC*A(.033*l,-.085,.026)); PAI[f'sobrancelha.{s}']='cabeca'
    J.update(LONGE); PAI.update({k:'raiz' for k in LONGE})
    D=pecas_rigidas()                                                                 # (cria os ossos dos dedos)
    OSSOS=[]; 
    def desce(p): 
        for n in J:
            if PAI[n]==p: OSSOS.append(n); desce(n)
    desce(None)
    K=pano(k,'casaco','pano','forro',w_casaco,lambda q: (q[:,2]<CINT)|(np.abs(q[:,0])>.42)); galoes(K,'galao','galao')
    w_m=lambda P: {n:x for n,x in w_casaco(P,.62).items() if not n.startswith('saia')}; Mn=pano(m,'manta','pano2','forro',w_m); galoes(Mn,'galaom','galao')
    v=reduz(malha(calca,(-.25,-.2,.28),(.25,.2,1.05),.008),9000); poe('calca','calca',*v,w_calca)
    for n,mt,o,V_,N_,T_ in D: V_,N_,T_=reduz((V_,N_,T_),2600 if 'bota' in n else 2200 if 'palma' in n else 420 if 'junta' in n else 520 if 'falange' in n else 900); poe(n,mt,V_,N_,T_,so(o) if isinstance(o,str) else w_bota(o['l']))
    # cabeça
    for n,v in cabeca.cabeca().items():
        b,_,s=n.partition('.'); V_,N_,T_=v
        if b in('mascara','nuca'): V_,N_,T_=reduz((V_,normais(V_,T_) if N_ is None else N_,T_),15000 if b=='mascara' else 2500)
        os_={'vidro':'olho','iris':'olho','limbo':'olho','palpebra':'palpebra','palpebrab':'palpebrab','cilio':'palpebra','sobrancelha':'sobrancelha'}.get(b); mt={'mascara':'esmalte','nuca':'cabelo','cabelo':'cabelo','vidro':'olho','palpebra':'palpebra','palpebrab':'palpebra','cilio':'cilio','sobrancelha':'cilio','orelha':'latao'}.get(b)
        if mt: poe(n,mt,CAB+ESC*np.asarray(V_),N_,T_,so(f'{os_}.{s}' if os_ else 'cabeca'))
    poe('pescoco','cabelo',*malha(lambda p: cone(p,(0,.018,1.42),(0,.004,1.575),.044,.040),(-.08,-.08,1.40),(.08,.09,1.62),.011),so('pescoco'))
    # fecho da frente: galão, botões em duas filas
    Vc,Nc=K[0],K[1]; fr=lambda x,z,g=.004: (lambda i: A(x,Vc[i][1]-g,z))(np.where((Vc[:,1]<0)&(np.abs(Vc[:,0]-x)<.012)&(np.abs(Vc[:,2]-z)<.012))[0][0])
    P=alisa([fr(.0,z,.001) for z in np.linspace(1.42,CINT+.02,34)],4,False); V_,N_,T_=cano(P,.0036,7); poe('fecho','galao',V_,N_,T_,preso(K))
    for z in (1.10,1.165,1.23):
        for x in (-.042,.042): q=fr(x,z,.0015); poe(f'botao{x}{z}','latao',*reduz(malha(lambda p: tira(elip(p,q,(.0095,.0055,.0095)),n_(p-q-A(0,-.0075,0))-.0038,.002),q-.014,q+.014,.0014),500),preso(K))
    # cinto e fivela
    tor=Vc[np.abs(Vc[:,0])<.2]; P,F=volta(tor,(0,0,CINT),(0,0,1),.012); poe('cinto','couroe',*cinta(P,F,.044,.0045),preso(K)); y=P[:,1].min()-.007; q=A(0,y,CINT)
    poe('fivela','latao',*reduz(malha(lambda p: u(tira(bloco(p,q,(.031,.0032,.027),.006),bloco(p,q,(.0225,.02,.0185),.004),.002),cone(p,q+A(-.027,0,0),q+A(.020,-.002,0),.0026,.0022)),q-A(.04,.012,.036),q+A(.04,.012,.036),.0019),1800),preso(K))
    # cachecol: duas voltas grossas com pregas, e a ponta solta nas costas
    def rolo(c,R1,r,fase,tilt):
        c=A(*c)
        def f(p):
            q=(p-c)@giro(tilt,0,fase*3); a=np.arctan2(q[...,0],-q[...,1]); R_=R1*(1+.05*np.cos(a*2+fase)); d=np.hypot(q[...,0],q[...,1]*1.03)-R_; b=np.arctan2(q[...,2],d); return (np.hypot(d,q[...,2]*.92)-r*(1+.13*np.cos(b*5+a*2.0+fase)+.07*np.cos(b*9-a*3+fase*2)+.10*np.cos(a*3+fase)))*.8
        return f
    a_,b_=rolo((0,.010,1.494),.079,.032,.4,8),rolo((0,-.006,1.470),.101,.033,2.2,13); poe('cachecol','la',*reduz(malha(lambda p: u(a_(p),b_(p),.006),(-.17,-.18,1.38),(.17,.18,1.57),.0034),12000),so('peito'))
    n=30; Q=np.array([J['cauda0']]+[J[f'cauda{i}'] for i in range(1,6)]+[A(*J['cauda5'])+A(.004,0,-.09)]); t=np.linspace(0,6,n); C=np.stack([np.interp(t,range(7),Q[:,i]) for i in range(3)],1); C=alisa(C,3,False); m_=17; V_=[]
    for i in range(n):
        lg=.040+.016*min(1,i/8); x=np.linspace(-1,1,m_); f=.0065*np.cos(x*7+i*.10)+.004*np.cos(x*3-i*.2); V_.append(np.stack([C[i,0]+x*lg,C[i,1]+f+.004,np.full(m_,C[i,2])],1))
    ft=np.concatenate(V_); T_=[]
    for i in range(n-1):
        for q in range(m_-1): a,b,c_,d=i*m_+q,i*m_+q+1,(i+1)*m_+q+1,(i+1)*m_+q; T_+=[(a,c_,b),(a,d,c_)]
    T_=np.array(T_); N_=normais(ft,T_); s_=1 if N_[:,1].mean()>0 else -1; T_=T_ if s_>0 else T_[:,::-1]; N_=N_*s_
    def w_cauda(P): h=np.clip((J['cauda0'][2]-P[:,2])/.092,0,5.999); i=np.floor(h).astype(int); g=h-i; return {f'cauda{k}':np.where(i==k,1-.5*g,0)+np.where(i==k-1,.5*g,0) for k in range(6)}
    poe('cauda','la',ft+N_*.003,N_,T_,w_cauda); poe('cauda2','la',ft-N_*.003,-N_,T_[:,::-1],w_cauda)
    e_=(n-1)*m_; fr_=[]
    for q in range(m_): p=ft[e_+q]; fr_.append(cano([p+A(0,0,.004),p+A(.001*(q%3-1),.002*(q%2),-.022),p+A(.002*(q%3-1),.001,-.044-.004*(q%2))],[.0030,.0036,.0016],5))
    kk=0; VV=[];NN=[];TT=[]
    for a,b,c_ in fr_: VV.append(a);NN.append(b);TT.append(c_+kk);kk+=len(a)
    poe('franja','la',np.concatenate(VV),np.concatenate(NN),np.concatenate(TT),so('cauda5'))
    # bolsa de couro com os mapas enrolados e a alça atravessada
    cb=A(-.236,.022,.850); gb=giro(0,-6,-84); B_=lambda p: (p-cb)@gb
    poe('bolsa','couro',*reduz(malha(lambda p: (lambda q: tira(bloco(q,(0,0,0),(.112,.036,.078),.022)+.004*np.cos(q[...,0]*28)*np.clip(-q[...,2]*10,0,1),bloco(q,(0,0,.085),(.098,.024,.03),.01),.006))(B_(p)),cb-.16,cb+.16,.0038),4200),so('bolsa'))
    poe('aba','couro',*reduz(malha(lambda p: (lambda q: np.maximum(np.abs(bloco(q,(0,0,.004),(.118,.041,.080),.024))-.0028,-(q[...,2]-.010-.030*np.clip(np.abs(q[...,0])/.118,0,1)**2*(q[...,1]<0)+.09*(q[...,1]<-.02)*np.clip(1-np.abs(q[...,0])/.118,0,1)*.45)))(B_(p)),cb-.16,cb+.16,.0036),4200),so('bolsa'))
    f_=cb+gb@A(0,-.047,-.030); poe('fecho_bolsa','latao',*reduz(malha(lambda p: bloco((p-f_)@gb,(0,0,0),(.013,.004,.016),.004),f_-.024,f_+.024,.002),500),so('bolsa'))
    for i,(x,y,le,r,in_) in enumerate(((-.055,.0,.30,.0165,-16),(-.020,.010,.35,.0135,-9),(.012,-.006,.26,.0185,-20))):
        d=giro(0,in_,0)@A(0,0,1); a=cb+gb@A(x,y,.0); b=a+gb@(d*le); V_,N_,T_=cano([a,a+(b-a)*.5,b],r,22); poe(f'mapa{i}','papel',V_,N_,T_,so('bolsa'))
        e=dirv(a,b); u1=np.cross(e,A(0,1,0)); u1/=np.linalg.norm(u1); u2=np.cross(e,u1); P=[b-e*.0025+(u1*np.cos(q)+u2*np.sin(q))*r*(1-.055*q/6.28) for q in np.linspace(0,18,54)]; V_,N_,T_=cano(P,.0011,5); poe(f'mapae{i}','papel',V_,N_,T_,so('bolsa')); V_,N_,T_=cano([a+e*(le*.70),a+e*(le*.70+.012)],r+.0012,22); poe(f'mapaf{i}','galao',V_,N_,T_,so('bolsa'))
    al=np.concatenate([tor[(tor[:,2]>.99)],Mn[0][np.abs(Mn[0][:,0])<.155]]); o1,o2=A(-.158,.0,1.0),A(.095,.0,1.44); nr=np.cross(o2-o1,A(0,1,0)); P,F=volta(al,(o1+o2)/2,nr,.012,110,.0015); poe('alca','couroe',*cinta(P,F,.030,.004),lambda P: w_casaco(P,.2) )
    for y in (-.03,.055): V_,N_,T_=cano([A(-.172,y*.9,1.02),A(-.200,y,.965),cb+gb@A(-.105 if y>0 else .105,0,.055)],[.010,.010,.010],8); V_[:,0]+=0; poe(f'tira{y}','couroe',V_,N_,T_,so('bolsa'))
    # bússola no peito (a luz do estado) e o lápis atrás da orelha
    q=A(0,Mn[0][np.abs(Mn[0][:,0])<.05][:,1].min()+.004,1.395); poe('bussola','latao',*reduz(malha(lambda p: tira(cone(p,q,q+A(0,-.011,0),.0,.0)-.0+np.maximum(np.hypot(p[...,0]-q[0],p[...,2]-q[2])-.021,np.abs(p[...,1]-q[1]+.004)-.007)*0+0,1e9*np.ones(p.shape[:-1])) if 0 else tira(np.maximum(np.hypot(p[...,0],p[...,2]-q[2])-.0225,np.abs(p[...,1]-q[1]+.003)-.0075),np.maximum(np.hypot(p[...,0],p[...,2]-q[2])-.0175,p[...,1]-q[1]+.0065),.002),q-.03,q+.03,.0016),2200),so('peito'))
    th=np.linspace(0,2*np.pi,28,endpoint=False); V_=np.vstack([[q+A(0,-.0068,0)],np.stack([.0172*np.cos(th),np.full(28,q[1]-.0068),q[2]+.0172*np.sin(th)],1)]); T_=np.array([(0,1+i,1+(i+1)%28) for i in range(28)]); poe('luzinha','luzinha',V_,np.tile(A(0,-1,0),(29,1)),T_ if normais(V_,T_)[0,1]<0 else T_[:,::-1],so('peito'))
    a=CAB+ESC*A(-.088,.052,.012); b=CAB+ESC*A(-.079,-.070,.030); e=dirv(a,b); poe('lapis','lapis',*cano([a,a+e*.001,b-e*.016,b-e*.002],[.0001,.0034,.0034,.0011],7),so('cabeca')); poe('lapisf','latao',*cano([a-e*.0,a+e*.010],.0038,8),so('cabeca'))
    objetos(); diz('partes',len(PARTES),'triângulos',sum(len(p[4]) for p in PARTES)); return K
def sombra(am=48):
    """quanto de luz chega em cada ponto com a roupa por cima (oclusão), calculada no Cycles"""
    V_=np.concatenate([p[2]+p[3]*.0006 for p in PARTES]); N_=np.concatenate([p[3] for p in PARTES]); b=np.cumsum([0]+[len(p[2]) for p in PARTES]); T_=np.concatenate([p[4].astype('i4')+b[i] for i,p in enumerate(PARTES)]); [bpy.data.objects.remove(o) for o in list(bpy.data.objects)]
    o=pro_blender('tudo',V_,N_,T_); w=bpy.data.worlds.new('w'); bpy.context.scene.world=w; s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.samples=am; s.cycles.use_denoising=False; w.light_settings.distance=.30; a=o.data.color_attributes.new('ao','FLOAT_COLOR','POINT'); o.data.color_attributes.active_color=a; s.render.bake.target='VERTEX_COLORS'; bpy.context.view_layer.objects.active=o; o.select_set(True); bpy.ops.object.bake(type='AO',margin=0); r=np.empty(len(o.data.vertices)*4,'f4'); o.data.color_attributes['ao'].data.foreach_get('color',r); r=r.reshape(-1,4)[:,0]; assert len(r)==len(V_),(len(r),len(V_)); diz('sombra',r.mean()); return [r[b[i]:b[i+1]] for i in range(len(PARTES))]
def grava(f='out/atlas.npz'):
    d={}; L=[]; AO=sombra()
    for i,(n,m,V_,N_,T_,w) in enumerate(PARTES):          # a manga de cima do casaco vive debaixo da manta: sem ela, nada fura o pano quando o braço levanta
        if n=='casaco':
            tira_=((AO[i]<.10)&(V_[:,2]>1.30)&(np.abs(V_[:,0])>.10))[T_].all(1); us=np.unique(T_[~tira_]); mp=np.full(len(V_),-1); mp[us]=np.arange(len(us)); PARTES[i]=(n,m,V_[us],N_[us],mp[T_[~tira_]],w); AO[i]=AO[i][us]; diz('manga escondida',int(tira_.sum()),'triângulos')
    for i,(n,m,V_,N_,T_,w) in enumerate(PARTES): I,W=quatro(w(np.asarray(V_,float)),len(V_)); d.update({f'{i}v':V_,f'{i}n':N_,f'{i}t':T_,f'{i}i':I,f'{i}w':W,f'{i}a':AO[i].astype('f4')}); L.append([n,m])
    np.savez(f,partes=json.dumps(L),ossos=json.dumps([[o,OSSOS.index(PAI[o]) if PAI[o] else -1,[float(x) for x in J[o]]] for o in OSSOS]),**d); diz('gravado',len(OSSOS),'ossos')
if __name__=='__main__': monta(int(sys.argv[1]) if len(sys.argv)>1 else 0); grava()
