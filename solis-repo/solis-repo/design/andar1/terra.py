"""O chão do andar 1: alturas, o que cobre cada pedaço e onde nasce cada árvore. Metros, eixo do Blender (x leste, y norte), o mesmo mundo da vila.
python terra.py SAIDA   ->  terra.json, alt.bin (altura), tipo.png (trilha, relva, pedra, mata), arvores.bin"""
import sys,os,json,math,numpy as np; from PIL import Image
AQUI=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[os.path.join(AQUI,'..','casa'),os.path.join(AQUI,'..','galpao')]
SAI=sys.argv[1]; os.makedirs(SAI,exist_ok=True)
X0,Y0,TAM,N=-400.,-290.,880.,1024; P=TAM/(N-1); C=(40.,150.); RB=400.; rng=np.random.default_rng(22); LAJE=(70.,452.)     # onde a torre toca o andar de cima
xs=X0+np.arange(N)*P; ys=Y0+np.arange(N)*P; X,Y=np.meshgrid(xs,ys)
sua=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def ruido(esc,sem,X=X,Y=Y):
    """gradiente em grade, de -1 a 1; esc = tamanho da mancha em metros"""
    r=np.random.default_rng(sem); n=256; a=r.random((n,n))*2*np.pi; gx,gy=np.cos(a),np.sin(a); u=X/esc+500; v=Y/esc+500; i=np.floor(u).astype(int); j=np.floor(v).astype(int); fu=u-i; fv=v-j; k=lambda t:t*t*t*(t*(t*6-15)+10)
    g=lambda a,b:gx[(j+b)%n,(i+a)%n]*(fu-a)+gy[(j+b)%n,(i+a)%n]*(fv-b); return ((g(0,0)*(1-k(fu))+g(1,0)*k(fu))*(1-k(fv))+(g(0,1)*(1-k(fu))+g(1,1)*k(fu))*k(fv))*1.5
def fbm(esc,sem,o=5,g=.5): return sum(ruido(esc/2**i,sem+i*7)*g**i for i in range(o))
def crista(esc,sem,o=4): return sum((1-np.sqrt(ruido(esc/2.03**i,sem+i*5)**2+.012)*1.6)*.40**i for i in range(o))/1.6
# ---- os caminhos: do fim da rua ao passo, ao mirante, ao pouso, à ruína e à torre
def curva(L,n=24):
    L=np.array(L,float); Q=np.vstack([2*L[0]-L[1],L,2*L[-1]-L[-2]]); o=[]
    for i in range(1,len(Q)-2):
        for t in np.linspace(0,1,n,endpoint=False): a,b,c,d=Q[i-1:i+3]; o.append(.5*((2*b)+(-a+c)*t+(2*a-5*b+4*c-d)*t*t+(-a+3*b-3*c+d)*t**3))
    return np.array(o+[L[-1]])
CAM={'passo':curva([(-44.5,15.9),(-41,17.4),(-37,22),(-34,30),(-33,41),(-28,53),(-20,64),(-8,78),(4,92)]),'pouso':curva([(4,92),(14,108),(22,124),(30,142),(34,158)]),
 'torre':curva([(34,158),(44,188),(40,222),(52,262),(50,302),(62,346),(70,392),(70,428)]),'ruina':curva([(50,302),(22,318),(-14,322),(-46,338),(-70,352)]),'mata':curva([(34,158),(70,172),(112,196),(150,204),(196,226),(232,262)]),'borda':curva([(44,188),(-6,206),(-70,214),(-140,232),(-204,262),(-262,300)])}
def dist(L,X=X,Y=Y,lim=60):
    """distância até a linha; só calcula perto, o resto fica no limite. Devolve também o quanto já se andou nela"""
    D=np.full(X.shape,float(lim)); T=np.zeros(X.shape); ac=0
    for (a,b),(c,d) in zip(L[:-1],L[1:]):
        l=math.hypot(c-a,d-b); m=(X>min(a,c)-lim)&(X<max(a,c)+lim)&(Y>min(b,d)-lim)&(Y<max(b,d)+lim); x,y=X[m],Y[m]; t=np.clip(((x-a)*(c-a)+(y-b)*(d-b))/(l*l),0,1); e=np.hypot(x-a-t*(c-a),y-b-t*(d-b)); k=e<D[m]; q=D[m]; q[k]=e[k]; D[m]=q; w=T[m]; w[k]=ac+t[k]*l; T[m]=w; ac+=l
    return D,T
DC={k:dist(L) for k,L in CAM.items()}; dcam=np.min([d for d,_ in DC.values()],0)
# ---- o relevo
ang=np.arctan2(Y-C[1],X-C[0]); r=np.hypot(X-C[0],Y-C[1]); Rr=RB+9*np.sin(3*ang+.7)+7*np.sin(5*ang+2)+4*np.sin(11*ang)+7*fbm(46,3,3); beira=Rr-r       # metros até o fim do mundo
onda=5.5*fbm(190,11,3)+1.7*fbm(52,21,4)+.22*fbm(9,31,3)
H=5+onda+3.5*sua(120,330,Y)
Ys=Y+13*ruido(85,5)*sua(34,60,Y); serra=sua(38,80,Ys)*(1-sua(80,124,Ys)); H+=serra*(16+15*crista(120,41)+4*fbm(24,43,4))*(.75+.35*ruido(140,45))      # a serra entre a vila e o campo
lados=sua(185,310,np.abs(X-40)+22*ruido(80,6))*sua(20,-60,Y); H+=lados*(10+18*crista(150,47))
morro=sua(330,430,Y)*(9+16*crista(110,51)); H+=morro*(1-np.exp(-(np.hypot(X-70,Y-455)/70)**2))
H+=sua(150,260,X)*sua(330,150,np.hypot(X-280,Y-250))*(3+9*crista(90,57)); H+=sua(-150,-260,X)*sua(120,220,Y)*(4+7*crista(110,59))
pedra_=sua(.62,.86,crista(38,61))*sua(130,200,np.abs(Y-215)+40*ruido(60,63)); H+=pedra_*3.2*(1+ruido(6,65)*.35)
borda=sua(34,4,beira); H+=borda*(2.5+5*crista(30,67))*(1-sua(24,3,np.minimum(dcam,60)))
# chato onde precisa ser chato
def plano(cx,cy,raio,alt,m=14):
    global H; k=1-sua(raio,raio+m,np.hypot(X-cx,Y-cy)); H=H*(1-k)+alt*k
plano(30,160,24,7.2,20); plano(-74,356,20,15.5,16); plano(70,452,34,24,30); plano(4,93,5,14.5,12); plano(236,268,15,13,14)
# a altura do caminho: suave ao longo dele, e o terreno desce até ela (é o que abre o passo entre os morros)
from scipy.ndimage import gaussian_filter,gaussian_filter1d,map_coordinates
ORD=['passo','pouso','torre','ruina','mata','borda']; FIX={'passo':(None,14.5),'pouso':(14.5,None)}
em=lambda A,L:map_coordinates(A,[(L[:,1]-Y0)/P,(L[:,0]-X0)/P],order=1)
# ---- do lado da vila vale o terreno que já existe, ponto por ponto
from fora import alt as alt_vila
zona=(np.abs(X)<196)&(Y>-166)&(Y<52); HV=np.zeros_like(H); f=os.path.join(SAI,'_vila.npy')
if os.path.exists(f): HV=np.load(f)
else:
    j,i=np.where(zona); HV[j,i]=[alt_vila(float(xs[a]),float(ys[b])) for a,b in zip(i,j)]; np.save(f,HV)
kv=np.where(zona,sua(52,30,Y)*sua(196,176,np.abs(X))*sua(-166,-146,Y),0); H=H*(1-kv)+HV*kv
for n in ORD:
    L=CAM[n]; h=em(H,L); s=np.r_[0,np.cumsum(np.hypot(*np.diff(L,axis=0).T))]; u=np.linspace(0,s[-1],400); hu=np.interp(u,s,h); g=gaussian_filter1d(hu,34,mode='nearest'); a,b=FIX.get(n,(None,None)); w=np.linspace(0,1,400)
    if n=='passo': k0=1-sua(0,.30,w); g=g*(1-k0)+hu*k0; topo=np.interp(w,[0,.30,.62,1],[hu[0],hu[120],9.4,14.5]); g=np.where(w>.30,gaussian_filter1d(topo,16,mode='nearest'),g)
    else: g=g+(h[0]-g[0])*np.exp(-u/22)
    D,T=DC[n]; hc=np.interp(T,u,g); lar=5.5 if n=='passo' else 2.2; k=1-sua(lar*.55,lar+(15 if n=='passo' else 9),D); k=np.where(Y<30,k*sua(16,30,Y)*0,k) if n=='passo' else k; H=H*(1-k)+hc*k
H=np.where(dcam<14,gaussian_filter(H,1.2),H)
# por baixo do terreno da vila o meu some; e depois da borda, o abismo
dentro=np.minimum.reduce([196-np.abs(X),30-Y,Y+166]); H-=np.clip(dentro*.2,0,3)
liso=H.copy(); H=np.where(beira<0,liso-np.minimum(150,np.maximum(0,-beira)**1.25*7+12*crista(14,71)*sua(0,6,-beira)),H)
# ---- o que cobre
gy,gx=np.gradient(liso,P); decl=np.hypot(gx,gy); trilha=1-sua(.7,1.7,dcam+.5*fbm(5,81,3)); trilha=np.maximum(trilha,(1-sua(9,15,np.hypot(X-30,Y-160)+3*fbm(9,83,3)))*.85); trilha=np.maximum(trilha,(1-sua(13,17,np.hypot(X+74,Y-356)))*.35)
rocha=np.clip(sua(.62,1.05,decl+.16*fbm(8,85,3))+sua(5,1.5,beira+1.5*ruido(5,87)),0,1); rocha=np.where(beira<0,1,rocha)
mt=.5+.5*fbm(80,91,4); mata=np.zeros_like(H); mata=np.maximum(mata,sua(130,190,X+26*ruido(50,93))*sua(.30,.52,mt+.22)); mata=np.maximum(mata,sua(-150,-215,X+30*ruido(60,95))*sua(.36,.56,mt+.12)); mata=np.maximum(mata,serra*sua(.25,.45,mt+.25)); mata=np.maximum(mata,sua(20,-40,Y)*(np.abs(X)>150)); mata=np.maximum(mata,sua(350,400,Y+20*ruido(40,97))*sua(.42,.6,mt+.08)); mata=np.maximum(mata,sua(.66,.76,mt)*.9)
for cx,cy,ra,m in ((30,160,34,16),(-74,356,24,10),(70,452,30,12),(4,96,13,8),(236,268,19,9)): mata*=sua(ra,ra+m,np.hypot(X-cx,Y-cy))
mata*=sua(2.6,6.5,dcam)*(1-sua(.5,.85,rocha))*(beira>4); vista=(1-sua(14,46,np.abs((X-4)*.94-(Y-93)*.34)))*sua(88,96,Y)*(1-sua(150,190,Y)); mata*=1-vista           # a vista do mirante fica aberta
relva=np.clip(1-trilha*1.5,0,1)*(1-rocha)*(1-.72*mata)*(.62+.38*sua(-.25,.3,fbm(17,99,3)))
lo,hi=-150.,float(H.max())+.5; np.round((np.clip(H,lo,hi)-lo)/(hi-lo)*65535).astype('<u2').tofile(f'{SAI}/alt.bin')
u8=lambda *c:np.round(np.dstack(c)*255).clip(0,255).astype(np.uint8); u8(trilha,relva,rocha,mata).tofile(f'{SAI}/tipo.bin')
# a luz do relevo: quanto do sol chega (morro e laje do andar 2 na frente), quanto de céu se vê, e onde tem flor
sol=np.array([.5690,-.3984,.7193]); sv=np.ones_like(H); jj,ii=np.mgrid[0:N,0:N].astype(float)
for t in np.r_[np.arange(2,30,2.),np.arange(30,150,5.)]: h_=map_coordinates(liso,[jj+sol[1]*t/P,ii+sol[0]*t/P],order=1,mode='nearest'); sv=np.minimum(sv,np.clip(1-(h_-(liso+.25+sol[2]*t))/(.25+t*.035),0,1))
q=(224-liso)/sol[2]; lx,ly=X+sol[0]*q-LAJE[0],Y+sol[1]*q-LAJE[1]; sv=np.where((np.abs(X)<196)&(Y>-166)&(Y<34),1,sv); sv*=1-.93*sua(228,196,np.hypot(lx,ly)+16*ruido(60,111,X+sol[0]*q,Y+sol[1]*q))
ceu=np.clip(1-np.clip(gaussian_filter(liso,14/P)-liso,0,9)/14,.4,1)*(1-.60*gaussian_filter(mata,4/P)); ceu*=1-.42*sua(230,120,np.hypot(X-LAJE[0],Y-LAJE[1]))
flor=sua(.24,.42,fbm(38,121,3))*relva*sua(.25,.6,relva)*(rocha<.2); cor_f=np.clip(.5+.9*ruido(90,123)+.35*ruido(14,125),0,1); u8(gaussian_filter(sv,1.1),ceu,flor,cor_f).tofile(f'{SAI}/luz.bin')
# ---- as árvores: uma por casinha de uma grade torta. Miolo da mata mais escuro; perto da vila quem manda são as da vila
A=[]; g=4.3; am=lambda M,x,y:map_coordinates(M,[(np.atleast_1d(y)-Y0)/P,(np.atleast_1d(x)-X0)/P],order=1)
gx_,gy_=np.meshgrid(np.arange(X0,X0+TAM,g),np.arange(Y0,Y0+TAM,g)); ax=(gx_+rng.random(gx_.shape)*g*.92).ravel(); ay=(gy_+rng.random(gx_.shape)*g*.92).ravel(); q=am(mata,ax,ay); fecho=gaussian_filter(mata,9); sorte=rng.random(len(ax))
va=(np.abs(ax)<196)&(ay>-166)&(ay<30); solta=(sorte<.0045)&(am(relva,ax,ay)>.5)&(am(beira,ax,ay)>8)&(np.hypot(ax-30,ay-160)>30); ok=((sorte<q*.86)|solta)&~va&(am(beira,ax,ay)>3.5)&(am(dcam,ax,ay)>2.4)
for x,y in zip(ax[ok],ay[ok]): f_=float(am(fecho,x,y)[0]); A.append((x,y,float(am(H,x,y)[0])-.12,.72+.62*rng.random()**1.4+.12*f_,rng.integers(0,10),rng.random()*6.283,f_,0))
A=np.array(A,'<f4'); A.tofile(f'{SAI}/arvores.bin')
B=[]
for k in range(5200):
    a=rng.random()*6.2832; r=400*math.sqrt(rng.random()); x,y=C[0]+r*math.cos(a),C[1]+r*math.sin(a); f=lambda M:float(am(M,x,y)[0])
    if abs(x)<196 and -166<y<30 or f(beira)<1 or f(dcam)<2.6 or math.hypot(x-30,y-160)<20 or math.hypot(x-70,y-452)<33: continue
    pr=.10+.55*f(rocha)+.10*f(mata)
    if rng.random()>pr*.42: continue
    e=.45+1.9*rng.random()**3+(1.5*rng.random()**2 if f(rocha)>.4 else 0); B.append((x,y,f(H)-.16*e,e,rng.random()*6.2832,rng.integers(0,4),rng.normal(0,.16),f(ceu)))
np.array(B,'<f4').tofile(f'{SAI}/pedras.bin')
json.dump({'pedras':len(B),'laje':[*LAJE,224],'x0':X0,'y0':Y0,'tam':TAM,'n':N,'lo':lo,'hi':hi,'c':C,'raio':RB,'arvores':len(A),'cam':{k:[[round(float(a),1),round(float(b),1)] for a,b in L[::6]] for k,L in CAM.items()},'ponto':{'mirante':[4,93],'pouso':[30,160],'ruina':[-74,356],'torre':[70,452],'clareira':[236,268],'saida':[-44.5,15.9]}},open(f'{SAI}/terra.json','w'))
print(len(A),'árvores; altura de',round(float(liso[beira>0].min()),1),'a',round(float(liso[beira>0].max()),1),'; mirante',round(float(am(H,4,93)[0]),1),'pouso',round(float(am(H,30,160)[0]),1),'torre',round(float(am(H,70,452)[0]),1))
if len(sys.argv)>2:
    s=np.clip(.62+(gx*-.7+gy*.5)*.9,0,1.3); cor=np.zeros((N,N,3)); cor[:]=(.36,.52,.24); m=lambda k,c:cor.__setitem__(slice(None),cor*(1-k[...,None])+np.array(c)*k[...,None]); m(1-relva,(.42,.40,.26)); m(mata,(.10,.22,.12)); m(trilha,(.62,.50,.34)); m(rocha,(.50,.48,.45)); cor*=s[...,None]; cor[beira<0]=(.80,.86,.92); cor[(np.abs(X)<196)&(Y>-166)&(Y<30)]*=.75; Image.fromarray((cor[::-1]*255).clip(0,255).astype(np.uint8)).save(sys.argv[2])
