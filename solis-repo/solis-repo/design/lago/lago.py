"""A comunidade em volta do lago (docs/ESCRITORIO.md): a casa da PSIA numa margem, o prédio da equipe na outra, e poucas casas soltas entre
os dois. Mundo próprio, menor que o da vila (../cidade), com as mesmas peças. Metros; a casa da PSIA continua em (0,0) e o lago fica em -y."""
from londres import *
import londres,vila,fora,arq,casa,luz,numpy as np
from mathutils import kdtree,noise as _n
fora.C=(6,-50); fora.A,fora.B_=(60,42)
def margem(x,y):
    """distância até a beira do lago, em metros: positiva em terra"""
    (cx,cy),A,B=fora.C,fora.A,fora.B_; dx,dy=x-cx,y-cy; a=math.atan2(dy,dx); k=1+.05*math.sin(3*a+.6)+.03*math.sin(7*a+2)+.012*math.sin(17*a)
    if y>-28: k=1+(k-1)*min(1,max(0,(abs(x)-10)/22))
    r=math.hypot(dx/A,dy/B); g=max(1/72,math.hypot(dx/A**2,dy/B**2)/max(r,1e-3)); return (r/k-1)/g*k+.35*_n.noise(V((x*.35,y*.35,3)))
fora.margem=margem
_alt,_dtri=vila._alt,vila._dtri
def beira(g,d):
    """o ponto a d metros da água na direção g (graus, do meio do lago), e pra onde fica a terra ali"""
    c,s=math.cos(G(g)),math.sin(G(g)); a,b=20,120
    for _ in range(30): m=(a+b)/2; a,b=(m,b) if margem(fora.C[0]+m*c,fora.C[1]+m*s)<d else (a,m)
    x,y=fora.C[0]+a*c,fora.C[1]+a*s; e=7; n=V((margem(x+e,y)-margem(x-e,y),margem(x,y+e)-margem(x,y-e))).normalized(); return x,y,math.atan2(n.y,n.x)
# — quem fica onde: ângulo em volta do lago, distância da água, largura e fundo do lote —
PREDIO=(-83,14.5,19.8,18.4)
CASAS=((166,12,7.8,D),(206,11.5,7.4,D),(231,12,7.8,D),(-46,12,7.6,D),(-17,11.5,7.8,D))
LOTES=[(*beira(g,d),w,p) for g,d,w,p in (PREDIO,*CASAS)]; ZP=.10
def no_lote(x,y,L): bx,by,a=L[:3]; dx,dy=x-bx,y-by; return dx*math.sin(a)-dy*math.cos(a),dx*math.cos(a)+dy*math.sin(a)      # de lado e pra dentro da terra
def ocupado(x,y,f=0,frente=0):
    for i,L in enumerate(LOTES):
        u,v=no_lote(x,y,L)
        if abs(u)<L[3]/2+f and -max(f,frente)<v<L[4]+f: return True
        if i==0 and abs(u)<13.5+f*.5 and -8.8-f*.3<v<0: return True
    return -6-f<x<6+f and -4-f<y<8+f
# — o caminho: uma volta inteira no lago, e um braço até a porta de cada casa —
def _anel():
    P=[]
    for g in range(0,360,3): d=5.0-2.5*max(0,1-abs(g-96)/22); x,y,_=beira(g,d); P.append((x,y))
    return P
ANEL=_anel(); _K=[]
def _denso(P):
    for (a,b),(c,d) in zip(P,P[1:]): n=max(1,int(math.hypot(c-a,d-b)/.2)); _K.extend((a+(c-a)*i/n,b+(d-b)*i/n) for i in range(n+1))
_denso(ANEL+ANEL[:1])
for L in LOTES[1:]:
    px=L[3]/2-1.05; s=lambda u,v:(L[0]+u*math.sin(L[2])+v*math.cos(L[2]),L[1]-u*math.cos(L[2])+v*math.sin(L[2])); p=s(px,-.4); q=min(ANEL,key=lambda z:math.hypot(z[0]-p[0],z[1]-p[1])); _denso([p,s(px,-2.2),q])
KD=kdtree.KDTree(len(_K)); [KD.insert((x,y,0),i) for i,(x,y) in enumerate(_K)]; KD.balance()
def dtri(x,y): return min(_dtri(x,y),KD.find((x,y,0))[2])
fora.dtri=dtri
def alt(x,y):
    h=_alt(x,y)
    if math.hypot(x,y)<14: return h
    d=margem(x,y); s=fora.sua
    if y<-30 and d>0: h-=s(6,105,d)*s(-30,-60,y)*(16+34*max(0,.45+_n.noise(V((x*.011,y*.004,7)))))      # o morro alto da casa do lago sai daqui: tapava o sol e o prédio
    if d>40: h+=s(40,150,d)*(6+26*max(0,.4+_n.noise(V((x*.012,y*.012,7)))))
    for i,L in enumerate(LOTES):
        u,v=no_lote(x,y,L); w,f=(L[3]/2+4,9) if i==0 else (L[3]/2+1.5,2); d=math.hypot(max(abs(u)-w,0),max(-f-v,v-L[4]-1.5,0))
        if d<13: h+=(ZP-h)*(1-fora.sua(0,13,d))*min(1,max(0,margem(x,y)/2.5))
    return h
fora.alt=alt
def chao():
    M_=fora.mat_chao(); n=M_.node_tree.nodes; l=M_.node_tree.links; e=n['Principled BSDF'].inputs['Base Color']; f=e.links[0].from_socket     # manchas largas de claro e escuro: sem elas a folha seca se repete aos olhos
    tc=n.new('ShaderNodeNewGeometry'); hs=n.new('ShaderNodeHueSaturation')
    for esc,ent,a,b in ((.21,'Value',.45,1.5),(.07,'Saturation',.7,1.35)): z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=esc; z.inputs['Detail'].default_value=7; z.inputs['Roughness'].default_value=.65; l.new(tc.outputs['Position'],z.inputs[0]); mr=n.new('ShaderNodeMapRange'); mr.inputs[1].default_value=.32; mr.inputs[2].default_value=.68; mr.inputs[3].default_value=a; mr.inputs[4].default_value=b; l.new(z.outputs['Fac'],mr.inputs[0]); l.new(mr.outputs[0],hs.inputs[ent])
    l.new(f,hs.inputs['Color']); l.new(hs.outputs[0],e); X=(-72,86,-134,22)
    def grade(x0,x1,y0,y1,p,nome,longe=0):
        xs=np.arange(x0,x1+p/2,p); ys=np.arange(y0,y1+p/2,p); P=[];K=[]
        for y in ys:
            for x in xs:
                d=margem(x,y); z=alt(x,y); f=fora.fbm(x,y,.5,3,7); P.append((x,y,z-(1.3 if longe and X[0]+2<x<X[1]-2 and X[2]+2<y<X[3]-2 else 0)))
                t=(1-fora.sua(.65,1.35,dtri(x,y)+.25*f)) if d>0 and not longe else 0; g=1-fora.sua(.3,2.0,d+.9*f); lf=fora.sua(13,30,d+4*f)*(.75+.5*f)
                K.append((t,min(1,g),max(0,min(1,lf)),1 if d>0 else math.exp(-1.5*max(0,fora.AGUA-z-.05))))
        n=len(xs); fora._malha(nome,P,[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(len(ys)-1) for i in range(n-1)],[M_],cores=K)
    grade(*X,.4,'t_perto'); grade(-200,208,-260,170,3,'t_longe',1); fora.agua()
# — as casas: as da vila, soltas, sem grade, sem vaso, sem flor —
def _nada(*a,**k): return None
def lateral(w,h,n,mt):
    """janela nas paredes de lado, que na rua eram coladas no vizinho"""
    for s in (-1,1):
        for k in range(n):
            for y in (2.3,5.9):
                O=pega(guilhotina,-.5,.5,.95+k*3.7,2.45+k*3.6,2,2,'branco',.12,1,None,0)+[caixa(.9,.01,1.36,(0,.16,1.7+k*3.65),luzidio('janacesa','#ffb765',2.6),0)]; grupo([o for o in O if o.parent is None],(s*(w/2+.17),y,0),s*math.pi/2)
def casinha(i,w,mt,topo,cor,andares,ja,porta_=None):
    L=LOTES[1+i]; G_={k:getattr(londres,k) for k in ('grade','tufo','buxo','cesta')}; [setattr(londres,k,_nada) for k in G_]; velho=MATS.pop('tijoloe',None); MATS['tijoloe']=mat(mt)
    O=pega(casa_l,w,mt,topo,cor,'casa',andares,ja,'',porta_,None,i*2+1,None,0,'rubro' if mt.startswith('tijolo') else 'seixo'); O+=pega(lateral,w,0,andares,mt); O.append(caixa(w+.25,D+.25,.7,(0,D/2,-.33),'pedrav',.02))
    if i in (0,2):                                                                                    # fumaça na chaminé: mora gente
        import dentro,casa as c_; bpy.context.view_layer.update(); z=max((o.matrix_world@V(k)).z for o in O if o.type=='MESH' for k in o.bound_box); O.append(grupo(pega(dentro.fumaca),(-w/2+.05+c_.HX+.44,D/2-3.5,z-c_.CUM-.95)))
    MATS.pop('tijoloe'); velho and MATS.__setitem__('tijoloe',velho); [setattr(londres,k,v) for k,v in G_.items()]
    grupo([o for o in O if o.parent is None],(L[0],L[1],ZP+.12),L[2]-math.pi/2)
#       largura parede    topo      cor da porta andares janelas
LISTA=((7.8,'pedrav','telhado','verdel',1,2),(7.4,'tijoloa','empena','marinho',2,2),(7.8,'estuque','telhado','vermelho',2,2),(7.6,'tijolo','empena','turquesa',2,3),(7.8,'estuque','telhado','mostarda',1,2))
def casas(): [casinha(i,*c) for i,c in enumerate(LISTA)]
# — o prédio —
WB,DP,HT,HA=9.7,17.9,4.5,3.4; ZT=HT+5*HA; BAIA=(-7.55,-3.75,0,3.75,7.55); LADO=(2.6,6.9,11.2,15.5)
def nivel(k): return 0 if k==0 else HT+(k-1)*HA
LUZ=('#ffc07a','#ffad62','#ffd08a','#ffbf80','#ffb565','#d3e4ff')                                   # térreo a 5: cada andar tem a cor do trabalho dele
def janelao(x0,x1,z0,z1,fl,nx,nz): moldura(x0,x1,z0,z1,fl,-.012); aco(x0,x1,z0,z1,fl,nx,nz,.26)
def dentro_andar(k):
    """o que se vê de fora em cada andar: é por aí que se sabe quem trabalha ali"""
    z=nivel(k)+.02; h=(HT if k==0 else HA)-.32; c=LUZ[k]; q=random.Random(k)
    for x in (-5.6,0,5.6):
        for y in (3.2,9.5): luminaria(x,y,z+h-1.0,z+h,420,c,.26)
    for x in (-6.5,-2.2,2.2,6.5): luz.ponto((x,2.6,z+h-.6),420,c,.2)
    for x in (-8,8): luz.ponto((x,11,z+h-.7),480,c,.25)
    for x in (-3.7,3.7):
        for y in (5.6,11.6): arq.coluna(x,y,h,z)
    if k==1:                                                                                          # o Ed: saco de pancada e barra
        import moveis
        for x in (-6.9,-4.3,4.6): moveis.saco((x,1.9,z+1.45),z+h)
        moveis.barra((6.9,2.2,z),0)
    if k==2:                                                                                          # o Assessor: o relógio de estação e o arquivo
        F=[torno([(0,0),(.98,0),(1.02,.05),(1.02,.16),(0,.16)],(0,.06,0),'pretof',56,(math.pi/2,0,0)),torno([(0,0),(.92,0),(.92,.01),(0,.01)],(0,-.1,0),luzidio('face','#ffd79a',.85),56,(math.pi/2,0,0))]+[caixa(.03 if j%3 else .07,.01,.13 if j%3 else .2,(.76*math.sin(math.tau*j/12),-.125,.76*math.cos(math.tau*j/12)),'pretof',0,(0,math.tau*j/12,0)) for j in range(12)]+[caixa(g,.01,L,(L/2*math.sin(a),-.135,L/2*math.cos(a)),'pretof',0,(0,a,0)) for g,L,a in ((.075,.48,5.2),(.045,.7,1.1))]
        grupo(F,(0,1.3,z+1.72)); [estante((x,4.6,z),0,2.6,2.3,5,k*9+j) for j,x in enumerate((-7,7))]
    if k==3:                                                                                          # a Eva: planta e prancheta
        for x,s in ((-8.2,1.25),(-6.8,.9),(3.1,1.2),(8.3,1.3)): obj('potted_plant_01' if s>1 else 'potted_plant_02',(x,1.3,z),x,s=s)
        t=caixa(1.9,1.2,.05,(0,2.0,z+1.15),'papel',.01,(G(38),0,0)); caixa(2.0,1.26,.04,(0,2.03,z+1.12),'madv',.01,(G(38),0,0)); [viga((x,2.1,z),(x,2.1,z+1.1),.06,.06,'madv') for x in (-.8,.8)]
    if k==4:                                                                                          # o Atlas e a Athena: livro de parede a parede
        [estante((x,4.2,z),0,2.9,2.7,6,40+j) for j,x in enumerate((-7.9,-4.7,-1.5,1.7,4.9,8.0))]; obj('ArmChair_01',(-3.6,2.0,z),.5)
    if k==5:                                                                                          # o Nexus e o Sentinel: luz fria, telas, bancada
        for j,x in enumerate((-7.2,-4.0,3.6,7.0)): caixa(1.5,.05,.85,(x,2.4,z+1.62),'pretof',.01); caixa(1.42,.01,.78,(x,2.37,z+1.62),luzidio(f'tela{j%2}',('#6fd0ff','#ffb45e')[j%2],2.4),0); caixa(2.3,1.0,.06,(x,2.3,z+.92),'tampo',.01); [viga((x+d,2.3,z),(x+d,2.3,z+.9),.06,.06,'ferro') for d in (-1.05,1.05)]
        obj('steel_frame_shelves_03',(0,4.0,z),0)
    if k==0: estante((-7.2,5.2,z),0,2.8,2.6,6,77); estante((7.2,5.2,z),0,2.8,2.6,6,78); bancada((0,5.6,z),0,3.2,1.1,1.05)
def astro(p,r=.95):
    """a esfera do Solis, pequena, na empena: o ponto que se vê do outro lado do lago"""
    from pecas import aro
    O=[]
    for rot in ((math.pi/2,0,0),(math.pi/2,.6,1.0),(.35,.3,0)): a=aro(r,.10,.022,'latao',72); a.rotation_euler=rot; O.append(a)
    O.append(torno([(.3*math.sin(math.pi*i/14),-.3*math.cos(math.pi*i/14)) for i in range(15)],(0,0,0),luzidio('solzinho','#ffbe6a',60),28)); O.append(tubo([(0,1.1,0),(0,-.02,0)],.03,'latao',8)); O.append(luz.ponto((0,-.9,0),150,'#ffbe6a',.3)); return grupo(O,p)
def corpo():
    W=6.02; b=ZT+arq.BEI; hc=ZT+arq.CUM+.12; J=(-1.55,2.75,ZT+.75,ZT+4.95,.62); pa=ZT+1.02; E=(-1.9,1.9,0,3.75,.8)
    JF=[(x-1.3,x+1.3,nivel(k)+.72,nivel(k)+(3.72 if k==0 else 2.98),.30) for k in range(6) for x in BAIA if not(k==0 and x==0)]
    parede([(-WB,-.4),(WB,-.4),(WB,pa),(W,pa),(W,b),(0,hc),(-W,b),(-W,pa),(-WB,pa)],'tijolo',[arco(*J),arco(*E)]+[arco(*j) for j in JF]+[arco(-4.75,-3.65,ZT+1.35,ZT+3.0,.15),arco(4.05,5.0,ZT+1.35,ZT+3.0,.15)],e=.52)
    janelao(*J,12,8); moldura(*E,-.012); [janelao(*j,6,6) for j in JF]; janelao(-4.75,-3.65,ZT+1.35,ZT+3.0,.15,3,5); janelao(4.05,5.0,ZT+1.35,ZT+3.0,.15,3,5)
    for s in (-1,1):                                                                                  # os dois lados, com quatro janelas por andar
        F=[(y-1.25,y+1.25,nivel(k)+.72,nivel(k)+(3.72 if k==0 else 2.98),.30) for k in range(6) for y in LADO]; O=[parede([(.02,-.4),(DP,-.4),(DP,pa),(.02,pa)],'tijolo',[arco(*j) for j in F],e=.5)]
        for j in F: O+=pega(janelao,*j,6,6)
        for x in (.5,4.75,9.05,13.35,DP-.4): O.append(caixa(.55,.2,ZT-.2,(x,-.08,ZT/2),'tijolo',.006,des=(Q.random(),0)))
        for k in range(1,6): O.append(caixa(DP,.16,.22,(DP/2,-.05,nivel(k)-.12),'concreto',.015))
        O.append(caixa(DP+.1,.62,.12,(DP/2,.2,pa+.06),'concreto',.02)); O.append(caixa(DP+.3,.34,.3,(DP/2,-.1,ZT-.12),'concreto',.03))
        g=grupo([o for o in O if o.parent is None],(s*WB,0 if s>0 else DP,0),s*math.pi/2)
    parede([(-WB+.5,-.4),(WB-.5,-.4),(WB-.5,pa),(-WB+.5,pa)],'tijolo',[arco(x-1.1,x+1.1,nivel(k)+.9,nivel(k)+2.9,.25) for k in range(6) for x in (-6,6)],y=DP-.5,e=.5); parede([(-W,ZT),(W,ZT),(W,b),(0,hc-.1),(-W,b)],'tijolo',y=DP-.5,e=.5)
    for k in range(6): caixa(2*WB-.6,DP-.6,.3,(0,DP/2,nivel(k+1)-.17),'forro',0); caixa(2*WB-.6,DP-.6,.04,(0,DP/2,nivel(k)+.0),'piso',0,des=(0,0)); dentro_andar(k)
    for x in (-9.35,-5.65,-1.95,1.95,5.65,9.35): caixa(.6,.24,ZT-.2,(x,-.09,ZT/2),'tijolo',.006,des=(Q.random(),0)); caixa(.74,.34,.5,(x,-.1,.25),'concreto',.02)
    for k in range(1,6): caixa(2*WB+.1,.18,.22,(0,-.05,nivel(k)-.12),'concreto',.015)
    cornija(2*WB+.2,ZT-.42,'concreto',1.5); [caixa(WB-W,.62,.12,(s*(WB+W)/2,.2,pa+.06),'concreto',.02) for s in (-1,1)]
    # em cima: o galpão no meio e um terraço de cada lado
    for s in (-1,1):
        J4=[arco(DP-.4-y-1.25,DP-.4-y+1.25,ZT+.95,ZT+4.05,.34) for y,_ in arq.JAN] if s>0 else []; p=[parede([(.3,ZT),(DP,ZT),(DP,b),(.3,b)],'tijolo',J4,e=.5)]
        for y,_ in arq.JAN if s>0 else (): p+=pega(janelao,DP-.4-y-1.25,DP-.4-y+1.25,ZT+.95,ZT+4.05,.34,6,7)
        grupo([o for o in p if o.parent is None],(s*W,0 if s>0 else DP,0),s*math.pi/2)
        caixa(WB-W,DP-.5,.1,(s*(WB+W)/2,DP/2,ZT+.05),'laje',0,des=(0,0))
        for y in (2.6,8.8,15): torno([(0,0),(.30,0),(.42,.62),(.42,.68),(.36,.68),(.34,.6),(0,.58)],(s*(WB-1.0),y,ZT+.1),'concreto',32); tufo((s*(WB-1.0),y,ZT+1.25),.62,.62,.66,'brancaf',0,5200)
        obj('painted_wooden_bench',(s*(W+.55),5.6,ZT+.1),s*math.pi/2); arandela(0,0,0) if 0 else None
    caixa(2*W-.5,DP-.6,.06,(0,DP/2,ZT+.03),'piso',0,des=(0,0)); a=math.atan((hc-b)/W); L=(W+.4)/math.cos(a)
    for s in (-1,1): caixa(DP+.9,L,.1,(s*(W+.4)/2,DP/2,hc-(hc-b)/W*(W+.4)/2+.12),'zincot',.01,(-a,0,-s*math.pi/2),des=(0,0)); caixa(DP-.6,L-.5,.05,(s*(W+.0)/2,DP/2,hc-(hc-b)/W*W/2-.02),'forro',0,(-a,0,-s*math.pi/2),des=(0,0))
    for y in arq.TES: y=DP-.4-y; viga((-W+.3,y,b-.15),(W-.3,y,b-.15),.22,.28,'viga',.01); [viga((s*(W-.3),y,b),(0,y,hc-.35),.2,.26,'viga',.01) for s in (-1,1)]; viga((0,y,b),(0,y,hc-.3),.18,.18,'viga',.01)
    parede([(-W+.5,ZT),(W-.5,ZT),(W-.5,b),(0,hc-.3),(-W+.5,b)],'tijolo2',y=DP-1.2,e=.1)
    for p,w in (((0,5.4,ZT+3.4),1700),((1.5,2.4,ZT+2.7),420),((-2.6,4.4,ZT+2.2),420),((0,12,ZT+3.2),1100)): luz.ponto(p,w,'#ffb060',.35)
    x,y,z=3.0,8.0,hc-(hc-b)/W*3.0+.22                                                                # claraboia na água do telhado, com quadro e pinázios de ferro
    O=[caixa(2.3,3.7,.05,(0,0,0),luzidio('clara','#ffb866',1.1),0)]+[caixa(2.5,.09,.16,(0,s*1.85,.02),'ferro',.004) for s in (-1,1)]+[caixa(.09,3.7,.16,(s*1.2,0,.02),'ferro',.004) for s in (-1,1)]+[caixa(2.3,.05,.1,(0,k*.74-1.11,.04),'ferro',0) for k in range(4)]+[caixa(.05,3.7,.1,(0,0,.04),'ferro',0)]; grupo(O,(x,y,z),rot=(0,a,0))
    t=hc-.6
    for sx in (-1,1):
        for sy in (-1,1): viga((-3.0+sx*1.1,13+sy*1.1,t-1.2),(-3.0+sx*.95,13+sy*.95,t+2.6),.14,.14,'ferro',0)
    cil(1.5,2.9,(-3.0,13,t+2.6),'forro',28,.02); torno([(1.66,0),(0,1.2)],(-3.0,13,t+5.5),'zinco',28); [torno([(1.505,0),(1.53,.02),(1.53,.05),(1.505,.07)],(-3.0,13,t+2.8+k*.6),'ferro',28) for k in range(5)]
    astro((0,-1.1,ZT+6.35))
def porta_predio():
    """a entrada: porta de ferro e vidro, marquise pendurada e o nome"""
    aco(-1.9,1.9,0,3.75,.8,8,7,.3); caixa(.09,.12,2.7,(0,.28,1.35),'caixilho',.004); [caixa(1.7,.12,.09,(s*.9,.28,2.72),'caixilho',.004) for s in (-1,1)]; [tubo([(s*.16,.2,.95),(s*.16,.13,1.0),(s*.16,.13,1.75),(s*.16,.2,1.8)],.018,'latao',10) for s in (-1,1)]
    z=4.02; [caixa(.09,1.9,.12,(x,-.98,z),'ferro',.006) for x in (-2.3,-.77,.77,2.3)]; caixa(4.75,.09,.16,(0,-1.92,z),'ferro',.006); caixa(4.6,1.85,.02,(0,-.98,z+.07),vidro(),0); [tubo([(s*2.1,-1.85,z+.05),(s*2.1,-.05,z+1.5)],.018,'ferro',8) for s in (-1,1)]
    escreve('SOLIS',(0,-1.99,z+.42),.8,luzidio('letreiro','#ffc988',3.2),'Oswald.ttf'); luz.ponto((0,-2.35,z+.05),26,'#ffcf98',.2); luz.ponto((0,-1.0,z-.25),90,'#ffc07a',.2)
    for s in (-1,1): arandela(s*2.35,2.6,34)
    caixa(4.4,1.1,.12,(0,-.5,.04),'meiofio',.02)
def tubos():
    """os tubos de ar comprimido: por eles a missão desce da portaria até quem vai fazer"""
    x=-5.65; lat=luzidio('capsula','#ffbf73',14)
    for d in (-.13,.13):
        tubo([(x+d,-.36,.25),(x+d,-.36,ZT+1.9),(x+d,-.2,ZT+2.25),(x+d,.3,ZT+2.35)],.075,'cobre',16)
        for k in range(1,14): torno([(.078,0),(.1,.0),(.1,.05),(.078,.05)],(x+d,-.36,.9+k*1.7),'latao',20)
    for k in range(6):
        z=nivel(k)+2.45; tubo([(x+.13,-.36,z),(x+.32,-.36,z+.12),(x+.5,-.36,z+.14),(x+.62,-.1,z+.14),(x+.62,.4,z+.14)],.06,'cobre',14,4); caixa(.5,.05,.09,(x,-.27,z-.9),'ferro',.004)
        torno([(.079,0),(.079,.32)],(x-.13,-.36,z-.5),lat,18)
def escada():
    """a escada de incêndio, do lado da água"""
    s=1; y0,y1=8.95,13.45; O=[]
    for k in range(1,6):
        z=nivel(k)+.35; O+=[caixa(y1-y0,1.1,.05,((y0+y1)/2,-.75,z),'ferro',.004)]+[tubo([(a,-1.28,z+h),(b,-1.28,z+h)],.016,'ferro',8) for h in (.5,1.0) for a,b in ((y0,y1),)]+[tubo([(a,-1.28,z),(a,-1.28,z+1.0)],.016,'ferro',8) for a in (y0,(y0+y1)/2,y1)]+[tubo([(a,-1.28,z+h),(a,-.1,z+h)],.016,'ferro',8) for a in (y0,y1) for h in (.5,1.0)]+[viga((a,-.1,z-.7),(a,-1.2,z-.03),.05,.05,'ferro',0) for a in (y0+.2,y1-.2)]
        if k<5:
            a,b=(y0+.5,y1-.5) if k%2 else (y1-.5,y0+.5)
            for d in (-.55,-1.1): O.append(viga((a,d,z+.03),(b,d,z+HA),.035,.14,'ferro',0))
            O+=[caixa(.24,.56,.025,(a+(b-a)*(i+.5)/13,-.82,z+HA*(i+.5)/13),'ferro',0) for i in range(13)]
    grupo([o for o in O if o.parent is None],(s*WB,0,0),s*math.pi/2)
def predio():
    O=pega(corpo)+pega(porta_predio)+pega(tubos)+pega(escada); L=LOTES[0]; grupo([o for o in O if o.parent is None],(L[0],L[1],ZP+.1),L[2]-math.pi/2)
def praca():
    """o largo de pedra entre a porta e a água: duas árvores, dois bancos, um deque"""
    import dentro
    L=LOTES[0]; w=26; O=[caixa(w,8.8,.3,(0,-4.4,-.12),'laje',.01,des=(0,0))]; x=-w/2
    while x<w/2: k=Q.uniform(.8,1.15); O.append(caixa(k-.012,.3,.3,(x+k/2,-8.85,-.08),'meiofio',.018,(0,0,Q.gauss(0,.004)))); x+=k
    for s in (-1,1):
        O+=[obj('painted_wooden_bench',(s*5.2,-6.4,.03),math.pi)]+pega(poste_,s*3.6,-7.7,.03,0,110); O+=[torno([(1.0,-.05),(1.15,-.05),(1.15,.22),(1.0,.22)],(s*11.0,-4.9,0),'meiofio',40),torno([(0,.1),(1.0,.1)],(s*11.0,-4.9,0),'madv',40)]
    grupo([o for o in O if o.parent is None],(L[0],L[1],ZP+.03),L[2]-math.pi/2)
    # o píer do prédio é o mesmo da PSIA, virado pra cá: anda tudo junto, as tábuas, o lampião e a luz dele
    g=pega(dentro.pier); bpy.context.view_layer.update(); x,y,a=beira(PREDIO[0],margem(-3.4,-8.0)); M0=next(o for o in g if o.type=='EMPTY' and o.parent is None).matrix_world.copy(); T=M.Translation(V((x,y,0)))@M.Rotation(a-math.pi/2,4,'Z')@M0.inverted()
    for o in g:
        if o.parent is None: o.matrix_world=T@o.matrix_world
def poste_(x,y,z,rz=0,w=95): vila._vidro_poste(); obj('street_lamp_01',(x,y,z),rz); luz.ponto((x,y,z+3.27),w,'#ffb566',.09); torno([(0,-.08),(.05,-.05),(.06,.02),(.03,.1),(0,.12)],(x,y,z+3.27),luzidio('lamp3','#ffc583',45),16)
def volta():
    """a volta do lago: um poste a cada quinze metros, do lado da água, e um banco de vez em quando"""
    acum=0; k=0
    for i,(a,b) in enumerate(zip(ANEL,ANEL[1:]+ANEL[:1])):
        acum+=math.hypot(b[0]-a[0],b[1]-a[1])
        if acum<15: continue
        acum=0; x,y,r=beira(i*3+3,3.1); u,v=no_lote(x,y,LOTES[0])
        if math.hypot(x,y+6)<13 or (abs(u)<13 and v>-14): continue
        k+=1; poste_(x,y,alt(x,y)-.03,r)
        if k%5==2: x,y,r=beira(i*3+6,7.0); obj('painted_wooden_bench',(x,y,alt(x,y)),r-math.pi/2)
    print('postes',k)
# — o que cresce —
def verde(q,dens=1):
    E=fora.especie; E('capim','grass_medium_01',tinta=(1.30,1.38,.74)); E('capim2','grass_medium_02',tinta=(1.30,1.36,.78)); E('flor','celandine_01'); E('samb','fern_02',partes=['_b','_c','_d'],tinta=(1,1.05,.7)); E('pedra2','rock_moss_set_02',vegetal=False); E('pedra','rock_moss_set_01',vegetal=False); g=[];H=[];F=[];S_=[];P=[];J=[];B=[]
    def pt(x,y,e,v,a=.01): return (x,y,alt(x,y)-a,q.random()*6.28,e,v,q.gauss(0,.08),q.gauss(0,.08))
    for k in range(int(900000*dens)):
        r=math.sqrt(q.uniform(.86,2.7)); a=q.random()*6.283; x,y=fora.C[0]+r*fora.A*math.cos(a),fora.C[1]+r*fora.B_*math.sin(a)
        d=margem(x,y)
        if d<.15 or d>27: continue
        t=dtri(x,y)
        if t<.95 or ocupado(x,y,.1): continue
        f=_n.noise(V((x*.28,y*.28,11)))
        if q.random()>(.8+.7*f)*(1-.75*fora.sua(14,27,d)): continue
        w=q.random()
        if w<.66: g.append(pt(x,y,q.uniform(.6,1.3),q.randrange(11)))
        elif w<.95: H.append(pt(x,y,q.uniform(.6,1.2),q.randrange(5)))
        elif w<.962 and f>.1: F.append(pt(x,y,q.uniform(.8,1.4),0))
        elif w<.972 and d>8: S_.append(pt(x,y,q.uniform(.7,1.3),q.randrange(3),.03))
    for k in range(int(70000*dens)):                                                                  # chão da mata: samambaia em touceiras, até onde a vista alcança
        r=math.sqrt(q.uniform(1.4,7)); a=q.random()*6.283; x,y=fora.C[0]+r*fora.A*math.cos(a),fora.C[1]+r*fora.B_*math.sin(a); d=margem(x,y)
        if not 13<d<75 or ocupado(x,y,1) or dtri(x,y)<1.6 or _n.noise(V((x*.13,y*.13,5)))<-.12+.3*q.random(): continue
        S_.append(pt(x,y,q.uniform(.9,2.1),q.randrange(3),.03))
    for k in range(int(26000*dens)):                                                                  # na beira: junco em moitas e pedra
        a=q.uniform(0,360); x,y=fora.C[0]+q.uniform(.86,1.08)*fora.A*math.cos(G(a)),fora.C[1]+q.uniform(.86,1.08)*fora.B_*math.sin(G(a)); d=margem(x,y)
        if not -1.4<d<1.0 or math.hypot(x+3.6,y+11)<2.6: continue
        u,v=no_lote(x,y,LOTES[0])
        if abs(u)<2.4 and v<0: continue
        f=_n.noise(V((x*.16,y*.16,31)))
        if f>.05 and -.6<d<.6: J.append((x,y,alt(x,y)-.02,q.random()*6.28,q.uniform(1.8,3.4),q.choice((3,4,5)),q.gauss(0,.1),q.gauss(0,.1)))
        elif q.random()<.16: P.append((x,y,alt(x,y)-.04,q.random()*6.28,q.uniform(.06,.24),q.randrange(5),q.uniform(-.4,.4),q.uniform(-.4,.4)))
        elif q.random()<.006: B.append((x,y,alt(x,y)-.2,q.random()*6.28,q.uniform(.35,.8),q.randrange(5),q.uniform(-.2,.2),q.uniform(-.2,.2)))
    fora.ESP['junco']=fora.ESP['capim']
    for n,p in (('capim',g),('capim2',H),('flor',F),('samb',S_),('pedra2',P),('junco',J),('pedra',B)): fora.semeia(n,p)
    print('verde',len(g),len(H),len(S_),len(J),len(P),len(B))
def mata(q):
    E=fora.especie; E('abeto','fir_tree_01'); E('muda','fir_sapling_medium'); E('arvoreta','tree_small_02',tinta=(1.15,1.05,.7)); ab=[];mu=[];ar=[];L=[]; t=0
    while len(ab)<980 and t<90000:
        t+=1; x=q.uniform(-125,140); y=q.uniform(-165,75); d=margem(x,y)
        if d<7 or d>74 or ocupado(x,y,4.2,15) or dtri(x,y)<3 or (d<17 and q.random()<.86) or (abs(x)<11 and -9<y<9): continue
        k=2.9+.03*max(0,d-14)
        if any((a-x)**2+(b-y)**2<k*k for a,b in L): continue
        L.append((x,y)); ab.append((x,y,alt(x,y)-.12,q.random()*6.28,q.uniform(.8,1.3),q.choice((0,1,1,2,2)),q.gauss(0,.02),q.gauss(0,.02)))
    L0=LOTES[0]
    for u in (-11,11): x,y=L0[0]+u*math.sin(L0[2])-4.9*math.cos(L0[2]),L0[1]-u*math.cos(L0[2])-4.9*math.sin(L0[2]); L.append((x,y)); ar.append((x,y,ZP+.05,u+1.6,.95,0))      # as duas da praça: a árvore pesa 2 milhões de faces, e aqui ela já está carregada
    t=0
    while len(ar)<28 and t<9000:
        t+=1; x,y,_=beira(q.uniform(0,360),q.uniform(2.6,13))
        if ocupado(x,y,12,16) or dtri(x,y)<1.7 or (abs(x)<5 and y>-12) or any((a-x)**2+(b-y)**2<20 for a,b in L): continue
        L.append((x,y)); ar.append((x,y,alt(x,y)-.05,q.random()*6.28,q.uniform(.9,1.5),0))
    t=0
    while len(mu)<620 and t<60000:
        t+=1; x=q.uniform(-115,130); y=q.uniform(-155,65); d=margem(x,y)
        if d<5 or d>62 or ocupado(x,y,1.6,11) or dtri(x,y)<2.0 or (d<13 and q.random()<.75) or any((a-x)**2+(b-y)**2<2.2 for a,b in L): continue
        L.append((x,y)); mu.append((x,y,alt(x,y)-.05,q.random()*6.28,q.uniform(.4,1.05),q.randrange(3)))
    fa=[]
    while len(fa)<8200:                                                                               # as últimas 1.800 fecham o fundo atrás do prédio, senão o céu vaza entre os troncos
        tras=len(fa)>=6400; x,y=(q.uniform(-110,125),q.uniform(-256,-175)) if tras else (q.uniform(-195,205),q.uniform(-255,165)); d=margem(x,y)
        if d<58 or (not tras and q.random()<(d-58)/190): continue
        g=.5+_n.noise(V((x*.06,y*.06,17))); fa.append((x,y,alt(x,y)-.2,q.random()*6.28,q.uniform(.62,1.05)+.55*max(0,min(1,g))*q.uniform(.5,1),2 if q.random()<.6 else q.choice((0,1)),q.gauss(0,.025),q.gauss(0,.025)))
    fora.semeia('abeto',ab); fora.semeia('muda',mu); fora.semeia('arvoreta',ar); fora.ESP['abetol']=fora.ESP['abeto']; fora.semeia('abetol',fa); print('mata',len(ab),len(ar),len(mu))
if __name__=='__main__':
    P=ANEL+ANEL[:1]; print('a volta tem',round(sum(math.hypot(c-a,d-b) for (a,b),(c,d) in zip(P,P[1:]))),'m'); [print(n,[round(v,1) for v in L[:2]],round(math.degrees(L[2]))) for n,L in zip(('prédio',)+tuple(c[1] for c in LISTA),LOTES)]
