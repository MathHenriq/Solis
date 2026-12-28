"""A cabeça do autômato: máscara de esmalte marfim, cabelo entalhado, olhos de vidro com íris de luz, sobrancelhas de latão.
Origem no centro da cabeça; rosto pra -y; metros."""
from escultura import *
OLHO=(.0310,-.0690,-.0035); RO=.0240; ABRE=20
def cranio(p):
    q=espelha(p); d=elip(q,(0,.016,.032),(.0765,.092,.086)); d=u(d,elip(q,(0,-.026,-.006),(.0635,.0645,.068)),.03)
    d=u(d,cone(q,(.040,-.022,-.044),(.0060,-.0650,-.0875),.0215,.0130),.034); d=u(d,elip(q,(0,-.052,-.068),(.026,.034,.030)),.024)   # maxilar em V até o queixo fino
    d=u(d,elip(q,(.036,-.055,-.032),(.020,.022,.022)),.035)                                    # maçã do rosto
    return d
def rosto(p):
    q=espelha(p); d=cranio(p)
    d=u(d,cone(q,(0,-.089,.004),(0,-.1005,-.0265),.0026,.0046),.016)                          # nariz: pequeno, ponta leve
    d=tira(d,elip(q,(.0325,-.1035,-.004),(.0225,.0225,.0165),giro(0,8,16)),.010)               # cava do olho, o canto de fora um pouco mais alto
    d=u(d,elip(q,(0,-.0862,-.0575),(.0095,.0040,.0028)),.009); d=u(d,elip(q,(0,-.0850,-.0640),(.0070,.0040,.0032)),.010)   # lábios, só insinuados
    b=np.abs(q[...,2]+.0606+.0010*np.cos(q[...,0]*230)); d=d+.0013*np.exp(-(b/.0009)**2)*np.clip((.0118-q[...,0])/.003,0,1)*(p[...,1]<-.05)   # linha da boca
    return d
def na_frente(x,z,f=None):
    """y da superfície do rosto olhando de frente"""
    f=f or cranio; lo,hi=-.14,0.
    for _ in range(26):
        m=(lo+hi)/2
        if f(A(x,m,z)[None])[0]>0: lo=m
        else: hi=m
    return hi
def mascara(p):
    """a frente da cabeça é uma peça de esmalte; o resto é madeira"""
    d=rosto(p); q=espelha(p); linha=q[...,1]-(-.010-.30*np.clip(-q[...,2]-.03,0,1)+.25*np.clip(q[...,2]-.03,0,1)); return d,linha
def mecha(pts,larg,esp,torce=0,n=17,k=11,up=(0,0,1)):
    """uma mecha entalhada: fita grossa que segue a curva, larga no meio e fina na ponta, com um vinco no lombo"""
    P=np.array(pts,float); m=len(P); t=np.linspace(0,m-1,n); i=np.clip(t.astype(int),0,m-2); f=(t-i)[:,None]; e=np.vstack([2*P[0]-P[1],P,2*P[-1]-P[-2]]); a,b,c,d=e[i],e[i+1],e[i+2],e[i+3]
    C=.5*((2*b)+(c-a)*f+(2*a-5*b+4*c-d)*f**2+(3*b-a-3*c+d)*f**3); T=np.gradient(C,axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True); N=C-A(0,.010,.012); N-=(N*T).sum(1,keepdims=True)*T; N/=np.linalg.norm(N,axis=1,keepdims=True); B=np.cross(T,N)
    s=np.linspace(0,1,n); w=larg*np.power(np.sin(np.pi*np.clip(s*.86+.10,0,1)),.75)*(1-s**5); w[-1]=1e-4; h=esp*(1-s**3)*np.clip(s*6+.35,0,1); th=np.linspace(0,2*np.pi,k,endpoint=False); V=[]
    for j in range(n):
        x=np.cos(th)*w[j]; z=np.sin(th); z=np.where(z>0,z*h[j]*(1-.28*np.exp(-(x/(w[j]*.22+1e-9))**2)),z*h[j]*.55); V.append(C[j]+x[:,None]*B[j]+z[:,None]*N[j])
    V=np.concatenate(V); F=[]
    for j in range(n-1):
        for q in range(k): r=(q+1)%k; a,b,c,d=j*k+q,j*k+r,(j+1)*k+r,(j+1)*k+q; F+=[(a,b,c),(a,c,d)]
    return V,np.array(F),np.repeat(s,k)
def na_cabeca(az,el,fora=0):
    """ponto na superfície do crânio: azimute (0 = rosto, 90 = lado +x) e altura em graus"""
    a,b=np.radians([az,el]); d=A(np.sin(a)*np.cos(b),-np.cos(a)*np.cos(b),np.sin(b)); o=A(0,.012,.018); lo,hi=0,.2
    for _ in range(30):
        m=(lo+hi)/2
        if cranio((o+d*m)[None])[0]<0: lo=m
        else: hi=m
    return o+d*(lo+fora)
CABELO=[]
def penteado():
    """mechas do redemoinho pra fora: franja caída pro lado direito, laterais por cima da orelha, nuca curta"""
    r=np.random.default_rng(5); L=[]; topo=(168,66)
    def m(az0,el0,az1,el1,larg,sol=.012,cai=0,ponta=.016,esp=.0085):
        P=[]
        for t in np.linspace(0,1,6):
            e=t**1.1; P.append(na_cabeca(az0+(az1-az0)*e,el0+(el1-el0)*e,.003+sol*np.sin(np.pi*min(1,t*1.05))**.8*(.6+.4*t)+ponta*max(0,t-.72)/.28)+A(0,0,-cai*t**3))
        L.append(mecha(P,larg,esp))
    for i,az in enumerate(np.linspace(-172,172,15)): m(az*.98,70,az+r.uniform(-7,7),r.uniform(-20,-6) if abs(az)>105 else r.uniform(2,12),.026,.010,ponta=.004) if abs(az)>66 else None          # casco de baixo
    F=[(-58,60,-74,6,.022),(-44,62,-57,12,.021),(-30,64,-40,19,.020),(-14,66,-24,22,.020),(2,66,-7,20,.021),(18,66,12,22,.020),(33,64,32,18,.021),(47,62,50,10,.021),(62,60,70,4,.022)]
    for a0,e0,a1,e1,w in F: m(a0*1.0,e0+8,a1+r.uniform(-2,2),e1+r.uniform(-2,2),w,.017,.004,.012)
    for a0,a1,e1,w in ((-20,-33,8,.0125),(6,-14,11,.013),(24,21,12,.0125),(40,41,5,.012),(-52,-66,-7,.013),(56,64,-8,.013)): m(a0,72,a1,e1,w,.024,.006,.010,.007)                      # franja solta por cima
    for az in np.linspace(-160,160,11): m(az,82,az+r.uniform(-12,12),r.uniform(18,34),.024,.021,ponta=.014)                                                                         # camada de cima
    for az in (-118,-92,92,118): m(az*.9,58,az*1.02,-14,.019,.018,.004,.012)
    for az in (180,150,-150,120,-120): m(az,40,az+r.uniform(-5,5),-30,.021,.014,.004,.012)
    m(170,86,200,60,.012,.03,ponta=.035)                                                    # fio rebelde
    return L
def _norm(V,F):
    N=np.zeros_like(V); f=np.cross(V[F[:,1]]-V[F[:,0]],V[F[:,2]]-V[F[:,0]])
    for k in range(3): np.add.at(N,F[:,k],f)
    return N/(np.linalg.norm(N,axis=1,keepdims=True)+1e-12)
def olho(lado):
    """globo de vidro escuro; na frente, anel de luz (íris) e a pupila"""
    c=A(OLHO[0]*lado,*OLHO[1:]); out={}
    def calota(r,a0,a1,n=40,m=5):
        a=np.radians(np.linspace(a0,a1,m)); t=np.linspace(0,2*np.pi,n,endpoint=False); V=np.stack([np.outer(np.sin(a),np.cos(t)),np.repeat(-np.cos(a)[:,None],n,1),np.outer(np.sin(a),np.sin(t))],-1).reshape(-1,3); F=[]
        for i in range(m-1):
            for q in range(n): b=(q+1)%n; F+=[(i*n+q,(i+1)*n+b,i*n+b),(i*n+q,(i+1)*n+q,(i+1)*n+b)]
        return c+V*r,V,np.array(F)
    out['vidro']=calota(RO,0,88,40,14); out['iris']=calota(RO+.00025,12,31,44,5); out['limbo']=calota(RO+.0002,31,34,44,2); return out
def fita(P,raio,n=8,achata=1.,nor=None):
    """fio que segue os pontos, afinando nas pontas"""
    P=np.array(P,float); m=len(P); s=np.linspace(0,1,m); r=raio*np.sin(np.pi*np.clip(s*.9+.05,0,1))**.6; T=np.gradient(P,axis=0); T/=np.linalg.norm(T,axis=1,keepdims=True); N=(P-A(0,0,0) if nor is None else np.broadcast_to(A(*nor),P.shape)); N=N-(N*T).sum(1,keepdims=True)*T; N/=np.linalg.norm(N,axis=1,keepdims=True); B=np.cross(T,N); th=np.linspace(0,2*np.pi,n,endpoint=False); V=np.concatenate([P[i]+r[i]*(np.cos(th)[:,None]*B[i]+achata*np.sin(th)[:,None]*N[i]) for i in range(m)]); F=[]
    for i in range(m-1):
        for q in range(n): b=(q+1)%n; F+=[(i*n+q,i*n+b,(i+1)*n+b),(i*n+q,(i+1)*n+b,(i+1)*n+q)]
    return V,_norm(V,np.array(F)),np.array(F)
def sobrancelha(l):
    P=[]
    for t in np.linspace(0,1,14): x=(.0125+.041*t); z=.0225+.0072*np.sin(np.pi*min(1,t*.78))-.0015*t; P.append((x*l,na_frente(x,z,rosto)-.0006,z))
    return fita(P,.0017,10,.8,(0,-1,.1))
def cilio(l):
    """a linha escura da pálpebra de cima, com a ponta de fora mais comprida"""
    c=A(OLHO[0]*l,*OLHO[1:]); P=[]
    for t in np.linspace(-1,1,22):
        el=np.radians(8); az=np.radians(t*66); v=A(np.sin(az)*np.cos(el),-np.cos(az)*np.cos(el),np.sin(el)); P.append(v*(RO+.0016+.0010*max(0,t*l)))
    V,N,F=fita(P,.0016,8,.7); return c+V,N,F
def orelha(l):
    """tampa de latão no lugar da orelha: discos e um parafuso"""
    pf=[(0,.0165),(.0030,.0165),(.0036,.0150),(.0148,.0118),(.0160,.0105),(.0165,.0085),(.0172,.0085),(.0190,.0060),(.0195,0)]; pf=[(0,.0128),(.0040,.0128),(.0046,.0118),(.0050,.0098),(.0125,.0098),(.0135,.0112),(.0158,.0112),(.0170,.0100),(.0176,.0060),(.0205,.0052),(.0212,.0030),(.0212,-.004)]
    n=40; th=np.linspace(0,2*np.pi,n,endpoint=False); o=A(.0655*l,.0085,-.004); V=[];F=[]
    for r,h in pf: V.append(np.stack([np.full(n,h*l),r*np.cos(th),r*np.sin(th)],1))
    V=np.concatenate(V)@giro(0,0,-6*l).T+o
    for i in range(len(pf)-1):
        for q in range(n): b=(q+1)%n; T=[(i*n+q,(i+1)*n+b,i*n+b),(i*n+q,(i+1)*n+q,(i+1)*n+b)]; F+=T if l<0 else [t[::-1] for t in T]
    F=np.array(F); return V,None,F
def palpebra(lado,sobe=1):
    """casca que gira em volta do olho (piscar): origem no centro do olho"""
    n,m=28,12; r=RO+.0012; V=[];F=[]
    for i,a in enumerate(np.linspace(0,1,m)):
        for q,t in enumerate(np.linspace(-1,1,n)):
            el=np.radians((8+82*a)*sobe); az=np.radians(t*86); V.append((np.sin(az)*np.cos(el),-np.cos(az)*np.cos(el),np.sin(el)))
    for i in range(m-1):
        for q in range(n-1): a,b,c_,d=i*n+q,i*n+q+1,(i+1)*n+q+1,(i+1)*n+q; F+=[(a,b,c_),(a,c_,d)] if sobe>0 else [(a,c_,b),(a,d,c_)]
    V=np.array(V); return A(OLHO[0]*lado,*OLHO[1:])+V*r,V,np.array(F)
def cabeca():
    R={}
    f=lambda p: cruza(rosto(p),mascara(p)[1],.004); R['mascara']=malha(f,(-.095,-.125,-.125),(.095,.03,.13),.0013)
    g=lambda p: cruza(cranio(p)+.0022,-mascara(p)[1]+.0014,.004); R['nuca']=malha(g,(-.095,-.05,-.12),(.095,.125,.13),.002)
    for l,s in ((1,'e'),(-1,'d')):
        for k,v in olho(l).items(): R[f'{k}.{s}']=v
        R['palpebra.'+s]=palpebra(l,1); R['palpebrab.'+s]=palpebra(l,-1); R['sobrancelha.'+s]=sobrancelha(l); R['cilio.'+s]=cilio(l); R['orelha.'+s]=orelha(l)
    P=[];N=[];F=[];k=0
    for V,T,s in penteado(): P.append(V);N.append(_norm(V,T));F.append(T+k);k+=len(V)
    R['cabelo']=(np.concatenate(P),np.concatenate(N),np.concatenate(F)); return R
