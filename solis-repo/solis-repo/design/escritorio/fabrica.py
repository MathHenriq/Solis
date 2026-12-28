import sys,json; from kit import *; import pal, predio as p
W,H,N,saida=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
limpar(); P=pal.base(); d=lambda c,**k:{'c':c,**k}
P.update(plat=d('#f4efe6',r=.45,coat=.2),plat2=d('#e2d8c8',r=.5),borracha=d('#2b3040',r=.7),rolo=d('#aeb6c6',r=.25,m=.9),aco=d('#8d97ad',r=.3,m=.85),amarelo=d('#ffc22e',r=.4,coat=.3),laranja=d('#ff7f2e',r=.4,coat=.3),azul=d('#2f7bf0',r=.4,coat=.3),roxo=d('#8a58f2',r=.4,coat=.3),verde=d('#22b585',r=.4,coat=.3),vermelho=d('#f0524a',r=.4,coat=.3),cartao=d('#d9a566',r=.75),fita_cx=d('#f7e3b8',r=.5),fundo=d('#2a8f97',r=.85),sol_e=d('#ffab3a',e=6),anel=d('#ffc46b',e=3),cor_atlas_e=d('#3f82f2',e=3),cor_nexus_e=d('#8f5cf5',e=3),cor_athena_e=d('#26b586',e=3),scan=d('#ff5a50',e=9),fumaca=d('#ffffff',r=1,sss=.3),destaque=d('#ff7f2e',r=.4,coat=.3),trilho=d('#3a4157',r=.4,m=.5))
PAL.update(P)
def plat(x,y,w,dd,h,c):
    with em(x,y): caixa(w,dd,h,m='plat',b=.09,seg=6); caixa(w+.02,dd+.02,.13,z=h-.2,m=c,b=.03); caixa(w-.24,dd-.24,.03,z=h-.005,m='plat2',b=.05,seg=4)
def esteira(pts,z=.95,larg=.78,pacotes=()):
    for (x0,y0),(x1,y1) in zip(pts,pts[1:]):
        L=math.hypot(x1-x0,y1-y0); a=math.degrees(math.atan2(y1-y0,x1-x0))
        with em((x0+x1)/2,(y0+y1)/2,0,a):
            caixa(L+larg*.98,larg,.1,z=z-.12,m='borracha',b=.04,seg=4)
            for s in (-1,1): caixa(L+larg,.07,.17,0,s*(larg/2+.035),z-.15,'amarelo',b=.025)
            for i in range(int(L/.26)+3): caixa(.02,larg-.04,.012,-L/2-.3+i*.26,0,z-.022,'aco',b=0)
            for i in range(max(2,int(L/1.5)+1)):
                q=-L/2+L*i/max(1,int(L/1.5))
                for s in (-1,1): tubo([(q,s*.33,0),(q,s*.33,z-.12)],.04,'aco',suave=False); cil(.08,.03,q,s*.33,0,'borracha')
def pacote(x,y,z=.95,c='cartao',s=1,r=0,doc=None):
    with em(x,y,z-.02,r,s): caixa(.44,.44,.34,m=c,b=.02); caixa(.45,.09,.345,m='fita_cx',b=.004); caixa(.15,.004,.11,.11,-.222,.12,'papel',b=0)
def braco(x,y,z,r=0,c='laranja',a1=38,a2=112,carga=True):
    with em(x,y,z,r):
        cil(.34,.14,m='trilho',b=.03); cil(.25,.3,z=.14,m=c,b=.05); p0=Vector((0,0,.55)); p1=p0+Vector((0,math.sin(math.radians(a1)),math.cos(math.radians(a1))))*.95; p2=p1+Vector((0,math.sin(math.radians(a2)),math.cos(math.radians(a2))))*.85
        for q in (p0,p1,p2): cil(.15 if q is not p2 else .1,.3,q.x-.15,q.y,q.z,'trilho',b=.03,ry=90); cil(.09,.34,q.x-.17,q.y,q.z,'aco',b=.02,ry=90)
        tubo([p0,p1],.105,c,[1.1,.85],suave=False); tubo([p1,p2],.09,c,[1.05,.7],suave=False); tubo([p2,p2+Vector((0,0,-.22))],.05,'aco',suave=False)
        for s in (-1,1): tubo([p2+Vector((0,0,-.2)),p2+Vector((s*.17,0,-.25)),p2+Vector((s*.2,0,-.42))],.028,'aco',suave=False)
        if carga: pacote(0,p2.y,p2.z-.62,s=.8)
def engrenagem(x,y,z,r,c,r_=0):
    with em(x,y,z,r_):
        N=max(8,int(r*22)); cil(r,.14,0,.07,0,c,b=.02,rx=90)
        for i in range(N): a=2*math.pi*i/N; caixa(.1,.13,.13,math.cos(a)*(r+.03),0,math.sin(a)*(r+.03)-.065,c,b=.02)
        cil(r*.55,.16,0,.08,0,'plat',b=.02,rx=90); cil(r*.2,.2,0,.1,0,'aco',b=.02,rx=90)
def chamine(x,y,z,h,c):
    torno([(0,0),(.34,0),(.3,.1),(.24,h-.1),(.3,h-.1),(.3,h),(.2,h),(.2,h-.2)],c,x,y,z)
    for i,(a,b,s) in enumerate([(0,.2,.2),(.12,.5,.28),(-.04,.95,.36),(.26,1.25,.3)]): [bola(s*q,x+a+.12*k,y+.08*k,z+h+b+.07*k,'fumaca',seg=24) for k,q in enumerate((1,.75,.6))]
caixa(200,200,.1,z=-.5,m='fundo',b=0); caixa(17,12.4,.4,0,0,-.4,'plat2',b=.16,seg=6)
for i in range(34): caixa(.26,.5,.012,-8.2+i*.5,-5.9,0,'amarelo' if i%2 else 'borracha',b=0,r=0)
with em(-6.9,2.25,.32): caixa(.9,.12,.9,0,0,.35,'laranja',b=.04,rx=-38); tubo([(0,1.6,.9),(0,.6,.95),(0,-.6,.75)],.3,'aco')
# as estações
plat(-5.7,3.4,4.4,3.6,.32,'amarelo'); plat(0,3.7,4.6,3.2,.32,'azul'); plat(5.8,3.4,4.2,3.6,.32,'roxo'); plat(5.8,-3.4,4.2,3.2,.32,'verde'); plat(-1.0,-4.2,4.6,2.6,.32,'vermelho')
# as esteiras: Gerente → Atlas → Nexus → Athena → Sentinel → pronto
C=[(-4.6,1.0),(6.6,1.0)]; esteira(C); esteira([(7.35,1.0),(7.35,-.75)]); esteira([(6.6,-.75),(-4.6,-.75)]); esteira([(-5.35,-.75),(-5.35,-3.6)])
for x,c in ((-3.8,'cartao'),(-2.2,'cartao'),(-.4,'azul'),(1.2,'azul'),(3.1,'roxo'),(5.0,'roxo')): pacote(x,1.0,c=c,r=(x*31)%9-4)
for x,c in ((5.4,'verde'),(3.6,'verde'),(1.9,'verde'),(-.1,'vermelho'),(-2.4,'vermelho'),(-4.3,'amarelo')): pacote(x,-.75,c=c,r=(x*37)%9-4)
pacote(7.35,.2,c='roxo'); pacote(-5.35,-2.2,c='amarelo'); pacote(-5.35,-3.4,c='amarelo')
# Gerente: o funil dos pedidos e o quadro
with em(0,0,.32):
    with em(-6.9,4.5): caixa(1.2,1.2,1.5,m='amarelo',b=.12,seg=6); torno([(.36,1.45),(.42,1.5),(.85,2.15),(.9,2.15),(.9,2.25),(.8,2.25),(.36,1.6)],'aco'); [caixa(.21,.3,.004,.2*math.cos(k),.2*math.sin(k),2.1+.12*k,'papel',b=0,rx=20*k,ry=33*k,r=50*k) for k in range(6)]; engrenagem(-.1,-.66,.85,.33,'laranja'); engrenagem(.36,-.66,.55,.2,'plat')
    with em(-4.9,4.9): caixa(2.3,.09,1.35,z=.7,m='trilho',b=.03); painel(2.18,1.22,0,-.05,1.38,'tela_missoes'); [tubo([(s*.9,.02,0),(s*.9,.02,.8)],.035,'aco',suave=False) for s in (-1,1)]
    pessoa('manager',-5.7,3.1,-155,'aponta',s=1.25)
    mesa(.0,4.0,180,1.9,telas=('tela_web','tela_graf'),sem=3)
    with em(0,4.74,0,180): cadeira()
    with em(0,4.72,-.07,180): pessoa('atlas',0,0,0,'sentado',s=1.18)
    p.telescopio(-1.75,4.6,50); torno([(0,0),(.4,0),(.42,.05),(.42,1.0),(.3,1.25),(.12,1.35),(.12,1.7),(.2,1.75),(0,1.75)],'azul',1.75,4.6); bola(.24,1.75,4.6,1.95,'vidro'); braco(1.6,2.85,0,205,'azul',30,118)
    mesa(5.5,4.3,0,2.1,telas=('tela_codigo','tela_term','tela_codigo'),sem=14)
    with em(5.5,3.5): cadeira(cor='preto')
    with em(5.5,3.54,-.07): pessoa('nexus',0,0,0,'sentado',s=1.18)
    rack(7.4,4.2,-90,1.7); braco(4.2,2.5,0,170,'roxo',24,115); chamine(3.95,4.7,0,1.7,'roxo')
    estante(6.9,-2.15,0,1.7,1.5,sem=11,n=3); mesa(6.9,-4.1,90,1.5,telas=('tela_doc',),sem=9); caixa(.7,.55,.5,4.4,-4.4,0,'verde',b=.05); p.impressora(4.4,-4.4,.5); pessoa('athena',5.5,-3.2,160,'anda',s=1.25); braco(4.25,-2.15,0,0,'verde',20,112)
    p.bancada_teste(-1.0,-4.6,180); pessoa('sentinel',-.4,-3.55,-12+180,'tablet',s=1.25); planta(-2.75,-4.8,1,0,sem=4)
# o portal da conferência
with em(-1.2,-.75):
    for s in (-1,1): caixa(.5,.22,1.95,0,s*.62,0,'vermelho',b=.07,seg=5)
    caixa(.5,1.46,.36,0,0,1.85,'vermelho',b=.09,seg=5); caixa(.03,.8,.012,.0,0,1.83,'scan',b=0); [caixa(.02,.012,.85,0,s*.5,.98,'scan',b=0) for s in (-1,1)]; torno([(0,0),(.12,0),(.13,.1),(.08,.17),(0,.18)],'scan',0,0,2.21); luz('POINT',0,0,1.6,25,'#ff5a50',.1)
# pronto: o caminhãozinho
with em(-5.35,-5.0,0,180):
    caixa(1.3,1.5,.12,z=.42,m='trilho',b=.03); [caixa(w,dd,.75,x,y,.5,'plat',b=.03) for w,dd,x,y in ((.06,1.5,-.62,0),(.06,1.5,.62,0))]; caixa(1.3,.06,.75,0,.75,.5,'plat',b=.03); caixa(1.24,.75,1.05,0,1.2,.3,'laranja',b=.14,seg=6); caixa(1.0,.02,.36,0,1.58,.8,'preto',b=.01)
    for s in (-1,1):
        for q in (-.4,1.2): cil(.26,.18,s*.62-(.09),q,.27,'borracha',b=.05,ry=90); cil(.12,.2,s*.62-.1,q,.27,'plat',b=.02,ry=90)
    pacote(-.25,-.3,.6,'amarelo',.95); pacote(.28,-.2,.6,'amarelo',.95,8); pacote(0,-.3,.93,'amarelo',.9,-14)
# o Solis no alto, ligado a todas
p.nucleo(1.6,-2.75,.0,.95); luz('POINT',1.6,-2.75,1.3,70,'#ffa545',.24)
for x,y in ((-7.9,-5.4),(8.0,-5.3),(3.0,5.4),(-2.75,5.35)): planta(x,y,1.05,0,sem=int(x*7)%50+3)
for a,b in (((-2.3,5.4,2.6),(2.4,5.4,2.6)),): tubo([(a[0],a[1],.3),(a[0],a[1],2.35),(a[0]+.25,a[1],2.6),(b[0]-.25,b[1],2.6),(b[0],b[1],2.35),(b[0],b[1],.3)],.12,'aco',suave=False); cil(.17,.12,a[0],a[1],1.3,'laranja'); cil(.17,.12,b[0],b[1],1.6,'laranja')
luz('SUN',0,0,9,4.0,'#ffe6c2',.06,rx=36,ry=-34); mundo('#d6ecff',.8); camera_iso((0,0,.95),21.4); render(saida,W,H,N,exp=.05)
json.dump(projetar({'Manager · Gerente':(-5.7,3.1,2.4),'Atlas · Pesquisador':(0,4.72,2.2),'Nexus · Desenvolvedor':(5.5,3.54,2.2),'Athena · Documentadora':(5.9,-2.75,2.5),'Sentinel · Revisor':(-.4,-3.55,2.35)}),open(saida+'.json','w'),ensure_ascii=False)
