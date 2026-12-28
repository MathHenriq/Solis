from kit import *
def meia(x0,y0,x1,y1,h=1.0,e=.12,m='parede',topo='topo',vidro=0):
    L=math.hypot(x1-x0,y1-y0); a=math.degrees(math.atan2(y1-y0,x1-x0))
    with em((x0+x1)/2,(y0+y1)/2,0,a):
        caixa(L+e,e,h,m=m,b=.01); caixa(L+e+.03,e+.03,.04,z=h,m=topo,b=.012)
        if vidro:
            caixa(L-.06,.018,vidro,z=h+.04,m='vidro',b=0); n=max(1,round(L/1.3))
            for i in range(n+1): caixa(.03,.035,vidro,-L/2+L*i/n,0,h+.04,'metal',b=.004)
            caixa(L,.04,.035,z=h+.04+vidro,m='metal',b=.006)
def janela(x,y,z,w,h,r=0,fora='ceu'):
    with em(x,y,z,r):
        painel(w,h,0,-.004,h/2,fora)
        for s in (-1,1): caixa(.07,.1,h+.14,s*(w/2+.035),-.01,-.07,'topo',b=.01)
        for zz in (-.07,h): caixa(w+.14,.1,.07,0,-.01,zz,'topo',b=.01)
        caixa(w+.3,.2,.05,0,-.06,-.12,'topo',b=.015)
        for i in range(1,3): caixa(.04,.05,h,-w/2+w*i/3,-.01,0,'topo',b=.006)
        caixa(w,.05,.04,0,-.01,h*.62,'topo',b=.006)
def nucleo(x,y,z=0,s=1,cor='sol_e'):
    """O sol do Solis sobre a mesa da reunião: é o Solis presente no escritório."""
    with em(x,y,z,0,s):
        cil(1.12,.05,z=.7,m='madeira',b=.02,seg=72); torno([(.0,0),(.5,0),(.5,.03),(.12,.08),(.09,.3),(.13,.66),(.3,.7)],'preto')
        [caixa(.21,.297,.004,.8*math.cos(a),.8*math.sin(a),.75,'papel',b=0,r=math.degrees(a)+90) for a in (.4,1.6,2.9,4.1,5.4)]; torno([(.0,.755),(.3,.755),(.32,.77),(.3,.79),(0,.79)],'metalescuro'); torno([(.3,.79),(.315,.797),(.3,.804)],'sol_e')
        bola(.24,0,0,1.34,cor,seg=48)
        for i,(ra,inc,g) in enumerate([(.36,16,0),(.45,-22,50),(.55,9,110)]):
            N=64; M=Matrix.Rotation(math.radians(g),3,'Z')@Matrix.Rotation(math.radians(inc),3,'X')
            tubo([tuple(M@Vector((ra*math.cos(2*math.pi*k/N),ra*math.sin(2*math.pi*k/N),0))+Vector((0,0,1.34))) for k in range(N)],.0055,'anel',fecha=True,res=1)
            p=M@Vector((ra,0,0)); bola(.028,p.x,p.y,p.z+1.34,['cor_atlas_e','cor_nexus_e','cor_athena_e'][i],seg=16)
def banqueta(x,y,cor='estofado'):
    cil(.17,.045,x,y,0,'metal',b=0); cil(.025,.42,x,y,m='metal'); torno([(0,0),(.17,0),(.19,.02),(.19,.07),(.16,.09),(0,.095)],cor,x,y,.41)
def cafe(x,y,r=0):
    with em(x,y,0,r):
        caixa(1.9,.55,.86,m='gaveta',b=.012); caixa(1.94,.59,.04,z=.86,m='madeira',b=.01)
        for i in range(4): caixa(.44,.012,.72,-.7+i*.467,-.278,.07,'gaveta',b=.008); caixa(.14,.016,.014,-.7+i*.467,-.288,.68,'metal',b=.004)
        with em(-.5,.02,.9): caixa(.4,.36,.42,m='preto',b=.03); caixa(.3,.06,.1,0,-.19,.27,'metal',b=.01); caixa(.34,.3,.03,0,-.08,0,'metal',b=.008); caneca(0,-.13,.035); bola(.012,.12,-.185,.36,'led1',seg=10)
        for i in range(4): caneca(.05+i*.11,.05,.9,['ceramica','destaque','ceramica','livro2'][i])
        torno([(0,0),(.1,0),(.13,.03),(.17,.07),(.16,.07),(.1,.02),(0,.02)],'madeira',.7,0,.9)
        for i in range(5): bola(.045,.7+.06*math.cos(i*1.3),.06*math.sin(i*1.3),.97,['livro1','folha2','livro3'][i%3],seg=16)
def telescopio(x,y,r=0):
    with em(x,y,0,r):
        for i in range(3): a=2.09*i; tubo([(0,0,.95),(.3*math.cos(a),.3*math.sin(a),0)],.014,'madeira',suave=False)
        with em(0,0,1.02): cil(.06,.62,-.26,0,-.14,'ceramica',ry=62); cil(.072,.1,.26,0,.135,'destaque',ry=62); cil(.03,.1,-.33,0,-.18,'preto',ry=62)
def globo(x,y,z):
    with em(x,y,z): cil(.07,.02,m='madeira'); cil(.01,.08,m='ouro'); bola(.12,0,0,.2,'livro2',seg=28); tubo([(.135*math.sin(a),0,.2+.135*math.cos(a)) for a in [i*math.pi/10 for i in range(11)]],.007,'ouro')
def impressora(x,y,z,r=0):
    with em(x,y,z,r): caixa(.5,.42,.26,m='ceramica',b=.03); caixa(.42,.3,.03,0,-.02,.26,'metalescuro',b=.01); caixa(.3,.25,.012,0,-.26,.09,'papel',b=.003); bola(.01,.19,-.213,.2,'led1',seg=10)
def bancada_teste(x,y,r=0):
    with em(x,y,0,r):
        caixa(2.1,.8,.05,z=.85,m='ceramica',b=.012)
        for s in (-1,1): caixa(.06,.7,.85,s*.95,0,0,'metal',b=.01)
        caixa(1.84,.6,.03,0,0,.25,'metal',b=.006)
        for i in range(3): caixa(.42,.4,.3,-.6+i*.6,0,.28,['cesto','livro2','cesto'][i],b=.02)
        with em(-.6,.05,.9): cil(.13,.03,m='preto'); tubo([(-.08,0,.02),(-.1,0,.3),(0,0,.42)],.016,'metal'); cil(.05,.16,0,0,.28,'ceramica'); cil(.03,.1,0,0,.18,'destaque')
        for i in range(3): caixa(.16,.16,.16,-.1+i*.24,-.1+.05*(i%2),.9,['cor_atlas','cor_nexus','cor_athena'][i],b=.02,r=i*13)
        monitor(.72,.12,.9,'tela_ok',r=-14)
def predio(o={}):
    g=o.get
    piso=g('piso','piso')
    caixa(16.5,12.5,.5,.0,.0,-.55,'base',b=.06,seg=5)
    caixa(5.4,5,.05,-5.3,3.5,-.05,piso,b=0); caixa(5.6,5,.05,.2,3.5,-.05,g('piso2','pisoclaro'),b=0); caixa(5,5,.05,5.5,3.5,-.05,piso,b=0)
    caixa(5.4,7,.05,-5.3,-2.5,-.05,g('piso3','concreto'),b=0); caixa(5.6,7,.05,.2,-2.5,-.05,piso,b=0); caixa(5,3.5,.05,5.5,-.75,-.05,g('piso3','concreto'),b=0); caixa(5,3.5,.05,5.5,-4.25,-.05,g('piso2','pisoclaro'),b=0)
    H=g('alt',2.7)
    caixa(.2,12.4,H,-8.1,.0,0,'parede',b=.01); caixa(16.4,.2,H,0,6.1,0,'parede',b=.01); caixa(.26,12.5,.05,-8.1,0,H,'topo',b=.012); caixa(16.5,.26,.05,0,6.1,H,'topo',b=.012)
    caixa(.03,12,.12,-7.985,0,0,'topo',b=.005); caixa(16,.03,.12,0,5.985,0,'topo',b=.005)
    V=g('vidro',.95)
    meia(-2.6,6,-2.6,2.9,vidro=V); meia(3,6,3,2.9,vidro=V); meia(-8,1,-4.2,1,vidro=V); meia(4.6,1,8,1,vidro=0,h=.9); meia(-2.6,-6,-2.6,-2.2,h=.9); meia(4.4,-2.5,8,-2.5,h=.9)
    ceu=g('ceu','ceu')
    janela(-6.1,5.98,.95,2.0,1.35,fora=ceu); janela(5.9,5.98,.95,2.2,1.35,fora=ceu); janela(-7.98,-2.4,.95,2.4,1.35,90,ceu); janela(-7.98,3.4,.95,1.8,1.35,90,ceu)
    # Pesquisa
    caixa(3.6,2.8,.02,-5.2,3.3,0,'tapete',b=.006); mesa(-5.5,3.2,180,1.9,telas=('tela_web','tela_graf'),sem=3)
    with em(-5.5,3.92,0,180): cadeira(cor='estofado')
    estante(-3.75,5.8,0,1.7,2.2,sem=2); telescopio(-7.3,5.2,40); quadro(-7.97,1.95,1.75,.8,.9,90,'arte1'); planta(-7.4,1.6,1.05,0,sem=4); globo(-6.3,3.35,.74); luz_teto(-5.4,3.2,o)
    # Diretoria
    caixa(3.7,2.9,.02,.2,3.35,0,'tapete2',b=.006); quadro(.2,5.97,1.62,3.5,1.78,0,'tela_missoes'); mesa(-.2,2.9,180,2.1,telas=(),tampo='madeira',sem=6)
    with em(-.2,3.75,0,180): cadeira(cor='sofa')
    planta(-2.1,3.1,.9,1,sem=2); planta(2.45,5.4,1.1,0,sem=8); luz_teto(-.2,3.0,o)
    # Documentação
    caixa(3.2,2.6,.02,5.6,3.2,0,'tapete3',b=.006); estante(3.9,5.8,0,1.5,2.2,sem=11); estante(7.35,5.8,0,1.1,2.2,sem=12); mesa(6.6,3.3,90,1.6,telas=('tela_doc',),sem=9); 
    with em(7.32,3.3,0,90): pass
    with em(5.85,3.3,0,-90): cadeira(cor='tapete3')
    caixa(.9,.5,.6,7.45,1.5,0,'gaveta',b=.012); impressora(7.45,1.5,.6); luz_teto(5.8,3.2,o); planta(3.6,4.7,.9,1,sem=5)
    # Desenvolvimento
    caixa(3.6,3.2,.02,-5.6,-2.6,0,'tapete5',b=.006); mesa(-6.8,-2.6,90,2.2,telas=('tela_codigo','tela_codigo','tela_term'),sem=14)
    with em(-6.02,-2.6,0,90): cadeira(cor='preto')
    rack(-7.5,.35,90,2.0,sem=1); rack(-7.5,-.35,90,2.0,sem=2); quadro(-7.97,-4.95,1.6,1.6,.96,90,'quadro'); planta(-3.2,-5.4,1.1,0,sem=21); caixa(.9,.9,.42,-3.9,-4.6,0,'almofada',b=.19,seg=6); luz_teto(-5.8,-2.6,o); mesa(-4.6,-.1,0,1.4,.6,telas=('tela_term',),sem=15); 
    # Reunião com o Solis
    torno([(0,0),(1.85,0),(1.87,.01),(1.85,.02),(0,.02)],'tapete4',.3,-2.3,0,seg=96); nucleo(.3,-2.3)
    for a in (20,92,164,236,308): banqueta(.3+1.5*math.cos(math.radians(a)),-2.3+1.5*math.sin(math.radians(a)),'destaque' if a in (92,308) else 'estofado')
    planta(-2.0,.5,1.15,2,sem=31); planta(2.6,-5.4,1.2,0,sem=33)
    # Qualidade
    bancada_teste(6.2,.45,0); quadro(7.985,0,0,0,0,0,'arte1') if False else None; caixa(.5,1.6,.75,7.65,-1.2,0,'gaveta',b=.012); monitor(7.68,-1.55,.75,'tela_ok',r=-90); monitor(7.68,-.85,.75,'tela_ok',r=-90)
    # Descanso
    caixa(3,2.2,.02,5.7,-4.35,0,'tapete6',b=.006); sofa(5.7,-3.2,0,2.1); torno([(0,.33),(.42,.33),(.44,.35),(.42,.37),(0,.37)],'madeira',5.7,-4.5,0); 
    for a in (30,150,270): tubo([(5.7+.12*math.cos(math.radians(a)),-4.5+.12*math.sin(math.radians(a)),.34),(5.7+.32*math.cos(math.radians(a)),-4.5+.32*math.sin(math.radians(a)),0)],.018,'preto',suave=False)
    caneca(5.6,-4.42,.37,'destaque'); papeis(5.82,-4.6,.37,3,8); planta(7.5,-3.1,1.1,0,sem=41); planta(3.5,-5.5,1,1,sem=42)
    with em(7.55,-4.75,0,90): cafe(0,0,180)
def luz_teto(x,y,o):
    if o.get('pendentes'):
        lampada_teto(x,y,2.05,fio=.75,cor=o['pendentes']); luz('POINT',x,y,1.95,o.get('w_pend',30),o.get('c_pend','#ffc98a'),.08)
def gente(quem=None):
    pessoa('manager',-1.15,4.75,-105,'aponta',s=1.2)
    with em(-5.5,3.95,-.07,180): pessoa('atlas',0,0,0,'sentado',s=1.18)
    with em(-5.98,-2.6,-.07,90): pessoa('nexus',0,0,0,'sentado',s=1.18)
    pessoa('athena',3.35,-.25,200,'anda',s=1.2); pessoa('sentinel',5.65,-.6,165,'tablet',s=1.2)
ROT={'Manager · Gerente':(-1.15,4.75,2.0),'Atlas · Pesquisador':(-5.5,3.95,1.85),'Nexus · Desenvolvedor':(-5.98,-2.6,1.85),'Athena · Documentadora':(3.35,-.25,2.1),'Sentinel · Revisor':(5.65,-.6,1.95)}
