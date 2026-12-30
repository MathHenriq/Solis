"""A arquitetura do galpão. Metros. A entrada (monta-cargas) fica em y=0; a janela grande, em y=17."""
from nucleo import *
X0,X1,Y1=-5.5,5.5,17.0; ESP=.52; BEI=5.25; CUM=7.95       # parede, beiral, cumeeira
TES=[2.2,5.6,9.0,12.4,15.8]; MEZ=2.78; MX=1.95; MY=7.3   # tesouras, altura do mezanino, sua borda em x e onde começa
CLA=(8.0,11.6)                                            # claraboia, em y
JAN=[(3.9,2.5),(7.3,2.5),(10.7,2.5),(14.1,2.5)]           # janelas da esquerda (centro y, largura)
def zt(x): return CUM-(CUM-BEI)*abs(x)/X1                 # altura do telhado
def caixilho(x0,x1,z0,z1,flecha,nx,nz,y=0,m='caixilho',abre=None):
    """janela de aço: quadro em arco, montantes finos e uma folha basculante aberta"""
    c=arco(x0,x1,z0,z1,flecha,24); tubo([(x,y,z) for x,z in c],.028,m,8,fecha=True)
    w=(x1-x0)/2; r=(w*w+flecha*flecha)/(2*flecha); cx=(x0+x1)/2; cz=z1-r; topo=lambda x:cz+math.sqrt(max(0,r*r-(x-cx)**2))
    dz=(z1-flecha-z0)/nz; viz=[x0+(x1-x0)*i/nx for i in range(1,nx)]; hor=[z0+dz*k for k in range(1,nz+1)]
    for i,x in enumerate(viz): g=.022 if (i+1)%3 else .038; caixa(g,.045,topo(x)-z0,(x,y,(topo(x)+z0)/2),m,.003)
    for k,z in enumerate(hor): g=.022 if k%3!=1 else .038; caixa(x1-x0,.045,g,(cx,y,z),m,.003)
def vidro():
    if 'vidro' in MATS: return MATS['vidro']
    m=bpy.data.materials.new('vidro'); m.use_nodes=True; nt=m.node_tree; n=nt.nodes; l=nt.links; n.clear()
    o=n.new('ShaderNodeOutputMaterial'); t=n.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value=(.93,.96,.94,1); g=n.new('ShaderNodeBsdfAnisotropic'); g.inputs['Roughness'].default_value=.04
    su=n.new('ShaderNodeBsdfTranslucent'); su.inputs[0].default_value=(.7,.66,.56,1); z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=1.6; z.inputs['Detail'].default_value=9; z.inputs['Roughness'].default_value=.68
    tc=n.new('ShaderNodeTexCoord'); l.new(tc.outputs['Object'],z.inputs[0]); r=n.new('ShaderNodeMapRange'); r.inputs[1].default_value=.42; r.inputs[2].default_value=.8; r.inputs[3].default_value=.0; r.inputs[4].default_value=.09; l.new(z.outputs['Fac'],r.inputs[0])
    a=n.new('ShaderNodeMixShader'); l.new(r.outputs[0],a.inputs[0]); l.new(t.outputs[0],a.inputs[1]); l.new(su.outputs[0],a.inputs[2])
    f=n.new('ShaderNodeFresnel'); f.inputs[0].default_value=1.45; b=n.new('ShaderNodeMixShader'); ge=n.new('ShaderNodeNewGeometry'); fr=n.new('ShaderNodeMix'); l.new(ge.outputs['Backfacing'],fr.inputs[0]); l.new(f.outputs[0],fr.inputs[2]); fr.inputs[3].default_value=0      # a face de trás não reflete: sem isso, de lado, a placa vira espelho
    l.new(fr.outputs[0],b.inputs[0]); l.new(a.outputs[0],b.inputs[1]); l.new(g.outputs[0],b.inputs[2])
    lp=n.new('ShaderNodeLightPath'); s=n.new('ShaderNodeMixShader'); t2=n.new('ShaderNodeBsdfTransparent'); t2.inputs[0].default_value=(.86,.88,.84,1); l.new(lp.outputs['Is Shadow Ray'],s.inputs[0]); l.new(b.outputs[0],s.inputs[1]); l.new(t2.outputs[0],s.inputs[2]); l.new(s.outputs[0],o.inputs[0])
    MATS['vidro']=m; return m
def moldura(x0,x1,z0,z1,fl,y,fora=0):
    """arco de tijolos em pé sobre a abertura e peitoril de pedra"""
    w=(x1-x0)/2; r=(w*w+fl*fl)/(2*fl); cx=(x0+x1)/2; cz=z1-r; a=math.asin(min(1,w/r)); N=int(2*a*r/.078)
    for i in range(N+1):
        t=-a+2*a*i/N; ra=r+.115; caixa(.068,.06,.225,(cx+ra*math.sin(t),y,cz+ra*math.cos(t)),'tijolo',.005,(0,t,0))
    caixa(x1-x0+.24,.62,.085,(cx,y+.26,z0-.043),'concreto',.012)
def paredes():
    # fundo, com o janelão em arco e duas laterais estreitas
    G=(-2.75,1.55,.75,4.95,.62); fur=[arco(*G)]
    p=chapa([(X0-ESP,-.4),(X1+ESP,-.4),(X1+ESP,zt(X1)),(0,CUM+.12),(X0-ESP,zt(X0))],ESP,'tijolo',fur); p.location=(0,Y1+ESP/2,0); moldura(*G,Y1-.012)
    pega(lambda:0); 
    for o in pega(caixilho,*G,12,8): o.location.y+=Y1+.3
    v=chapa(arco(*G),.004,vidro()); v.location=(0,Y1+.3,0)
    # esquerda, com quatro janelas
    fur=[arco(y-w/2,y+w/2,.95,4.05,.34) for y,w in JAN]; p=chapa([(-1.5,-.4),(Y1+ESP,-.4),(Y1+ESP,BEI+.12),(-1.5,BEI+.12)],ESP,'tijolo',fur); p.rotation_euler=(0,0,math.pi/2); p.location=(X0-ESP/2,0,0)
    for y,w in JAN:
        for f,a,dy in ((moldura,(y-w/2,y+w/2,.95,4.05,.34,-.012),0),(caixilho,(y-w/2,y+w/2,.95,4.05,.34,6,7),.3)):
            g=grupo(pega(f,*a),(X0-dy,0,0),math.pi/2)
        v=chapa(arco(y-w/2,y+w/2,.95,4.05,.34),.004,vidro()); v.rotation_euler=(0,0,math.pi/2); v.location=(X0-.3,0,0)
    # direita e frente, cegas
    p=chapa([(-1.5,-.4),(Y1+ESP,-.4),(Y1+ESP,BEI+.12),(-1.5,BEI+.12)],ESP,'tijolo'); p.rotation_euler=(0,0,math.pi/2); p.location=(X1+ESP/2,0,0)
    p=chapa([(X0-ESP,-.4),(X1+ESP,-.4),(X1+ESP,zt(X1)),(0,CUM+.12),(X0-ESP,zt(X0))],ESP,'tijolo',[[(-1.2,0),(1.2,0),(1.2,2.55),(-1.2,2.55)]]); p.location=(0,-1.2,0)
    # pilastras na esquerda e na direita, embaixo de cada tesoura
    for y in TES:
        for x,s in ((X0,1),(X1,-1)): caixa(.24,.5,BEI-.35,(x+s*.12,y,(BEI-.35)/2),'tijolo',.006,des=(R.random(),0)); caixa(.34,.6,.14,(x+s*.13,y,BEI-.33),'concreto',.015)
    # rodapé
    for x,s in ((X0,1),(X1,-1)): caixa(.03,Y1+1,.24,(x+s*.015,Y1/2,.12),'nogueira',.006)
    caixa(11,.03,.24,(0,Y1-.015,.12),'nogueira',.006)
def plano(pts,m,uv,nome='plano'):
    """quadrilátero com UV em metros dado por função do ponto"""
    bm=bmesh.new(); u=bm.loops.layers.uv.new('UV'); f=bm.faces.new([bm.verts.new(p) for p in pts])
    for lp in f.loops: lp[u].uv=uv(lp.vert.co)
    bm.normal_update(); return _obj(nome,bm,m)
from nucleo import _obj
def piso():
    caixa(12,20,.2,(0,8,-.12),'viga',0); plano([(X0-.02,-1.3,0),(X1+.02,-1.3,0),(X1+.02,Y1+.02,0),(X0-.02,Y1+.02,0)],'piso',lambda c:(c.y,c.x),'piso')
def telhado():
    for y in TES:
        viga((X0+.05,y,BEI-.12),(X1-.05,y,BEI-.12),.22,.28,'viga',.012); viga((X0,y,BEI+.05),(0,y,CUM-.16),.2,.26,'viga',.012); viga((X1,y,BEI+.05),(0,y,CUM-.16),.2,.26,'viga',.012)
        viga((0,y,BEI-.1),(0,y,CUM-.1),.2,.2,'viga',.012)
        for s in (-1,1): viga((0,y,BEI+.25),(s*2.75,y,zt(2.75)-.2),.14,.18,'viga',.01); viga((s*2.75,y,BEI),(s*2.75,y,zt(2.75)-.2),.12,.16,'viga',.01); viga((s*(X1-.05),y,3.75),(s*4.3,y,BEI-.15),.16,.18,'viga',.01)
        for x,z in ((0,BEI-.12),(-2.75,BEI-.12),(2.75,BEI-.12)):       # ferragens com parafuso
            for d in (-.118,.118):
                caixa(.34,.012,.16,(x,y+d,z),'ferro',.003); caixa(.12,.012,.42,(x,y+d,z+.2),'ferro',.003)
                for dx in (-.12,.12): cil(.016,.02,(x+dx,y+d+(-.02 if d<0 else 0),z),'ferro',8,.004,(math.pi/2*(-1 if d>0 else 1),0,0) if d<0 else (-math.pi/2,0,0))
    ang=math.atan2(CUM-BEI,X1)
    for s in (-1,1):
        for k in range(6):                                              # terças
            x=s*(.35+k*.98); caixa(.12,Y1+1.6,.17,(x,Y1/2-.2,zt(x)-.0),'viga',.008,(0,s*ang,0))
        n=V((-s*math.sin(ang)*-1,0,math.cos(ang)))                       # forro de tábuas, com o vão da claraboia
        def P(x,y,h=0): return (s*x,y,zt(x)+.115+h)
        tr=[(0,5.95,-1.4,CLA[0]),(0,5.95,CLA[1],Y1+.3),(0,2.35,*CLA),(4.55,5.95,*CLA)] if s<0 else [(0,5.95,-1.4,Y1+.3)]
        for x0,x1,y0,y1 in tr:
            q=[P(x0,y0),P(x0,y1),P(x1,y1),P(x1,y0)]; plano(q if s>0 else q[::-1],'forro',lambda c:(c.y,math.hypot(c.x,(CUM-c.z)) ),'forro')
            plano([P(x0,y0,.08),P(x1,y0,.08),P(x1,y1,.08),P(x0,y1,.08)],'preto',lambda c:(c.x,c.y),'capa')
    # claraboia: caixão, montantes e vidro
    xa,xb=-2.35,-4.55; xm=(xa+xb)/2; W=(xb-xa)/math.cos(ang); W=abs(W); ym=(CLA[0]+CLA[1])/2; L=CLA[1]-CLA[0]; zc=zt(xm)+.2
    ob=[]
    for k in range(10): ob.append(caixa(W,.03,.05,(0,-L/2+L*k/9,0),'caixilho',.003))
    for k in (-1,0,1): ob.append(caixa(.04,L,.06,(k*W/2,0,0),'caixilho',.003))
    for d,(w,l,x,y) in enumerate(((W+.1,.05,0,L/2+.03),(W+.1,.05,0,-L/2-.03),(.05,L+.1,W/2+.03,0),(.05,L+.1,-W/2-.03,0))): ob.append(caixa(w,l,.3,(x,y,-.08),'viga',.006))
    ob.append(caixa(W,L,.004,(0,0,.01),vidro(),0)); grupo(ob,(xm,ym,zc),rot=(0,-ang,0))
def coluna(x,y,h,z=0):
    """perfil H de ferro com rebites e capitel"""
    caixa(.19,.018,h,(x,y-.085,z+h/2),'ferrov',.003); caixa(.19,.018,h,(x,y+.085,z+h/2),'ferrov',.003); caixa(.014,.155,h,(x,y,z+h/2),'ferrov',.002)
    caixa(.34,.34,.03,(x,y,z+.015),'ferrov',.004); caixa(.32,.3,.025,(x,y,z+h-.012),'ferrov',.004)
    for k in range(int(h/.16)):
        for dx in (-.066,.066): torno([(.0135,0),(.011,.006),(.005,.009),(0,.0095)],(x+dx,y-.094,z+.1+k*.16),'ferrov',8,(math.pi/2,0,0))
def mezanino():
    ys=[MY,9.0,12.4,15.8]
    for y in ys: coluna(MX,y,MEZ-.24)
    # viga I da borda, com rebites, e travessas
    for z,w in ((MEZ-.235,.15),(MEZ-.045,.15)): caixa(w,Y1-MY+.1,.016,(MX,(MY+Y1)/2,z),'ferrov',.003)
    caixa(.012,Y1-MY+.1,.19,(MX,(MY+Y1)/2,MEZ-.14),'ferrov',.002); caixa(X1-MX,.012,.19,((X1+MX)/2,MY,MEZ-.14),'ferrov',.002)
    for z in (MEZ-.235,MEZ-.045): caixa(X1-MX,.15,.016,((X1+MX)/2,MY,z),'ferrov',.003)
    for k in range(int((Y1-MY)/.15)):
        for z in (MEZ-.2,MEZ-.08): torno([(.011,0),(.008,.006),(0,.008)],(MX-.006,MY+.08+k*.15,z),'ferrov',8,(0,-math.pi/2,0))
    y=MY+.55
    while y<Y1: caixa(X1-MX,.09,.16,((X1+MX)/2,y,MEZ-.125),'viga',.006); y+=.62
    x=MX-.07
    caixa(X1-MX+.07,Y1-MY+.07,.034,((X1+MX-.07)/2,(MY+Y1)/2-.03,MEZ-.021),'forro',.003); plano([(MX-.07,MY-.05,MEZ),(X1,MY-.05,MEZ),(X1,Y1,MEZ),(MX-.07,Y1,MEZ)],'piso',lambda c:(c.y,c.x),'piso2')
    # guarda-corpo
    def guarda(a,b):
        a,b=V(a),V(b); L=(b-a).length; n=round(L/1.15); d=(b-a)/n
        for i in range(n+1): q=a+d*i; tubo([q,q+V((0,0,1.0))],.017,'ferrov',10); torno([(0,-.026),(.019,-.018),(.026,0),(.019,.018),(0,.026)],q+V((0,0,1.03)),'latao',16)
        for h,r in ((1.0,.021),(.7,.009),(.42,.009),(.14,.009)): tubo([a+V((0,0,h)),b+V((0,0,h))],r,'ferrov' if h<1 else 'nogueira',10)
    guarda((MX+.02,MY+1.55,MEZ),(MX+.02,Y1-.05,MEZ)); guarda((X1-.1,MY+.02,MEZ),(MX+.02+1.35,MY+.02,MEZ))
    # escada caracol, encostada no canto do mezanino
    cx,cy=MX+.62,MY-.05-.62; RA=.86; n=14; h=MEZ/n; a0=math.radians(-200)
    cil(.055,MEZ+1.05,(cx,cy,0),'ferrov',20); torno([(0,0),(.05,.01),(.07,.06),(.05,.11),(0,.13)],(cx,cy,MEZ+1.05),'latao',24); mao=[]
    for i in range(n):
        a=a0+math.radians(23)*i; z=h*(i+1); f=math.radians(14); c=[(.05,-.05),(RA,-RA*math.tan(f)),(RA,RA*math.tan(f)),(.05,.05)]
        t=chapa(c,.028,'nogueira'); t.rotation_euler=(-math.pi/2,0,0); e=grupo([t],(cx,cy,z-.014),a)
        viga((cx,cy,z-.05),(cx+RA*math.cos(a),cy+RA*math.sin(a),z-.035),.03,.045,'ferrov',.004); q=V((cx+(RA-.03)*math.cos(a),cy+(RA-.03)*math.sin(a),z)); tubo([q-V((0,0,.05)),q+V((0,0,.92))],.009,'ferrov',8); mao.append(q+V((0,0,.93)))
    tubo(mao,.019,'nogueira',12,6)
def cidade():
    """vizinhos de tijolo com janelas recuadas, cornija, escada de incêndio e caixa d'água"""
    q=random.Random(3); J=[]
    if 'vidrop' not in MATS:
        for n,c,r in (('vidrop','#141a1e',.06),('vidroq','#3a3326',.1)): CAT[n]=(None,1,c,r,0,0,{}); mat(n)
        MATS['vidroq']=luzidio('vidroq2','#ffb45e',1.6); CAT['pedra']=(None,1,'#a89a84',.9,0,.1,{}); CAT['tijolo3']=('red_bricks_04',2.5,'#7a4130',.9,0,0,{'t':(1.0,.95,.9),'sat':.6}); CAT['tijolo4']=('brick_wall_006',3.0,'#7a4130',.9,0,0,{'t':(1.0,.9,.78),'sat':.55})
    def modulo(aceso):
        c=pega(lambda:[caixa(1.06,.05,1.9,(0,.22,0),'vidroq' if aceso else 'vidrop',0),caixa(1.2,.2,.18,(0,-.02,1.03),'pedra',.01),caixa(1.24,.26,.12,(0,-.04,-1.0),'pedra',.01),caixa(1.1,.06,.06,(0,.16,0),'branco',0),caixa(.05,.05,1.9,(0,.17,0),'branco',0),caixa(.07,.08,1.94,(-.52,.15,0),'branco',0),caixa(.07,.08,1.94,(.52,.15,0),'branco',0)]); return junta(c)
    mods=[modulo(0),modulo(1)]
    for m in mods: m.location=(0,-60,-60)
    def fachada(L,H,m,ac):
        """parede furada de L×H e as janelas, com a frente em y=0 pra -y"""
        nx=max(1,int((L-.8)/2.3)); nz=int((H-1.2)/3.3); fu=[]; ob=[]
        for i in range(nx):
            for k in range(nz):
                x=-L/2+L*(i+.5)/nx; z=H-1.9-k*3.3-.4
                if z<1.5: continue
                fu.append([(x-.53,z-.95),(x+.53,z-.95),(x+.53,z+.95),(x-.53,z+.95)]); o=bpy.data.objects.new('jan',mods[q.random()<ac].data); bpy.context.scene.collection.objects.link(o); o.location=(x,0,z); ob.append(o)
        p=chapa([(-L/2,0),(L/2,0),(L/2,H),(-L/2,H)],.3,m,fu); p.location=(0,.15,0); return ob+[p]
    def predio(x,y,w,d,topo,m='tijolo3',ac=.1,frente=0,esc=False,caixa_dagua=True):
        """bloco com duas fachadas; frente=0 olha pra -y (janelão), 1 olha pra +x (janelas da esquerda)"""
        H=26; z0=topo-H; L=(w if frente==0 else d); ob=fachada(L,H,m,ac)+[caixa(L+.5,.55,.35,(0,-.05,H-.1),'pedra',.03),caixa(L+.3,.4,.2,(0,0,H-.75),'pedra',.03),caixa(L,(d if frente==0 else w)-.4,H-.3,(0,(d if frente==0 else w)/2+.25,H/2),m,0)]
        if esc: e=obj('modular_fire_escape',(-L*.22,-.75,H-11.5),0); ob.append(e)
        if caixa_dagua:
            a,b=q.uniform(-L*.3,L*.3),4.0; t=H
            for s in (-1,1):
                for r in (-1,1): ob.append(viga((a+s*1.1,b+r*1.1,t),(a+s*.95,b+r*.95,t+2.8),.14,.14,'ferro',0))
            ob+=[cil(1.5,2.9,(a,b,t+2.8),'forro',28,.02),torno([(1.66,0),(0,1.2)],(a,b,t+5.7),'ferro',28)]
            for k in range(5): ob.append(torno([(1.505,0),(1.53,.02),(1.53,.05),(1.505,.07)],(a,b,t+3+k*.6),'ferro',28))
        ob.append(caixa(2.4,2.2,2.2,(L*.28,5.5,H+1.0),m,.02)); return grupo(ob,(x,y,z0),0 if frente==0 else math.pi/2)
    predio(-7.5,39,14,12,1.6,'tijolo4',.12,esc=True); predio(6.6,45,12,12,6.4,'tijolo3',.16,esc=True); predio(-22,54,14,12,8,'tijolo3',.1); predio(21,40,14,12,4.2,'tijolo4',.1); predio(-6,72,16,12,15,'tijolo3',.2); predio(12,84,15,12,21,'tijolo4',.2); predio(-24,92,17,12,24,'tijolo4',.2); predio(30,78,16,12,18,'tijolo3',.2)
    for y,t,m in ((2,-.6,'tijolo4'),(17,2.2,'tijolo3'),(33,.6,'tijolo4')): predio(-24,y,12,14,t,m,.1,1,esc=(y==17))
def luminaria(x,y,z,topo,w=90,cor='#ffb872',r=.24,luz=None):
    """pendente de fábrica: chapéu esmaltado, soquete de latão, fio torcido"""
    torno([(.03,.17),(.05,.16),(.07,.10),(r*.55,.075),(r*.9,.02),(r,-.02),(r-.006,-.024),(r*.88,.012),(r*.53,.066),(.05,.09)],(x,y,z),'esmalte',48); cil(.026,.09,(x,y,z+.15),'latao',20)
    tubo([(x,y,z+.23),(x,y,topo)],.0045,'preto',6); torno([(0,-.035),(.02,-.028),(.03,-.005),(.026,.02),(.014,.045),(.013,.07)],(x,y,z+.0),luzidio('lampada','#ffc58a',38),20)
    import luz as L; L.mancha((x,y,z+.01),(x,y,0),w,cor,150,.035,.6)
def monta():
    paredes(); piso(); telhado(); mezanino(); cidade()
