"""O chão da vila: a rua de tijolo, o galpão visto de fora, o jardim que dá pro lago, a trilha e a mata, no mesmo mundo da casa da PSIA
(../casa/fora.py). A rua corre em x, de -98 a -47; a casa do lago está em 0. As casas estão em londres.py. Metros."""
from nucleo import *; import arq,luz,fora,casa,numpy as np
from arq import caixilho,vidro,plano,luminaria,moldura; from pecas import bancada,estante
ZV,YC,LR,CAL=.12,16.0,3.05,1.25                              # chão da vila, eixo da rua, meia largura, calçada
G=math.radians; Q=random.Random(11)
CAT.update({'laje':('cobblestone_floor_08',1.7,'#77736c',.8,0,0,{'t':(.62,.56,.50),'sat':.6,'asp':.8}),'meiofio':('rock_surface',1.4,'#8a857a',.8,0,.3,{'t':(.75,.72,.68)}),'pedrav':('stone_wall_04',1.7,'#77736c',.9,0,0,{'t':(1.25,1.12,.98),'sat':.9}),'ardosia':('grey_roof_tiles_02',2.3,'#4a4f55',.6,0,0,{'t':(.62,.62,.66),'mac':.3}),'madv':('rough_wood',1.0,'#4a2f1c',.7,0,.3,{'t':(.62,.42,.30),'rot':1}),'verde':(None,1,'#2f4a40',.55,0,.08,{}),'vaso':(None,1,'#8a4b30',.85,0,.2,{}),'forroc':('weathered_brown_planks',1.3,'#c9b899',.8,0,0,{'t':(2.1,1.95,1.75),'sat':.45}),'zinco':(None,1,'#5d646b',.45,.7,.1,{})})
# — o terreno: a vila é plana, e a trilha vai até o degrau da casa do lago —
RET=(-124,-47,2,30); TR=[(-47,16),(-39,15.0),(-31,11.4),(-23,6.4),(-15,1.2),(-9,-2.9),(-4.6,-5.0),(-1.7,-5.0)]
_alt,_dtri=fora.alt,fora.dtri
def dt(x,y):
    m=9e9
    for (a,b),(c,d) in zip(TR,TR[1:]): t=min(1,max(0,((x-a)*(c-a)+(y-b)*(d-b))/((c-a)**2+(d-b)**2))); m=min(m,math.hypot(x-a-t*(c-a),y-b-t*(d-b)))
    return m
def alt(x,y):
    d=math.hypot(max(RET[0]-x,x-RET[1],0),max(RET[2]-y,y-RET[3],0)); h=_alt(x,y); w=1-fora.sua(0,11,d); k=(1-fora.sua(1.2,5,dt(x,y)))*.55; h=h+(min(h,.35)-h)*k if x<-6 else h; return h+(ZV-h)*w
fora.alt=alt; fora.dtri=lambda x,y:min(_dtri(x,y),dt(x,y) if x<-2 else 9e9)
JAR=(-80.6,-71.0)                                             # o jardim, o vão da fileira de baixo que abre pro lago
def construido(x,y): return -98<x<-50 and (YC+4.3<y<YC+13 or (YC-13<y<YC-4.3 and not JAR[0]<x<JAR[1]))
def TRY(x):
    for (a,b),(c,d) in zip(TR,TR[1:]):
        if a<=x<=c: return b+(d-b)*(x-a)/(c-a)
    return -99
def ocupado(x,y,f=0): return (-126-f<x<-101+f and 5-f<y<27+f) or (-101-f<x<-46+f and 2.5-f<y<29.5+f) or (-6-f<x<6+f and -4-f<y<8+f)
def chao():
    M_=fora.mat_chao(); H=[(-22,22,-20,24),(-56,-23,-9,33),(-124,-57,-7,41)]
    def grade(x0,x1,y0,y1,p,nome,longe=0):
        xs=np.arange(x0,x1+p/2,p); ys=np.arange(y0,y1+p/2,p); P=[];K=[]
        for y in ys:
            for x in xs:
                d=fora.margem(x,y); z=alt(x,y); f=fora.fbm(x,y,.5,3,7); b=1.2 if longe and any(a<x<c and e<y<g for a,c,e,g in H) else 0; P.append((x,y,z-b)); v=(1-fora.sua(0,6,max(-108-x,x+44,-26-y,y-31,0)))*(1 if y>-9 else max(0,min(1,.45+1.1*f)))
                t=(1-fora.sua(.5,1.15,fora.dtri(x,y)+.25*f)) if d>0 else 0; g=1-fora.sua(.3,2.0,d+.9*f); lf=(fora.sua(9,16,max(abs(x),y-1))*(.75+.5*f) if y>-12 else .6)*(1-.85*v)
                K.append((t,min(1,g),max(0,min(1,lf)),1 if d>0 else math.exp(-1.5*max(0,fora.AGUA-z-.05))))
        n=len(xs); fora._malha(nome,P,[(j*n+i,j*n+i+1,(j+1)*n+i+1,(j+1)*n+i) for j in range(len(ys)-1) for i in range(n-1)],[M_],cores=K)
    grade(-24,24,-22,26,.3,'t_casa'); grade(-58,-22,-11,35,.3,'t_trilha'); grade(-126,-56,-9,43,.7,'t_vila'); grade(-200,200,-260,170,2.5,'t_longe',1)
# — a rua: tijolo assentado, molhado de chuva, com poça onde o chão afunda —
def mat_rua():
    m=bpy.data.materials.new('rua'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; uv=n.new('ShaderNodeUVMap'); uv.uv_map='UV'; p='worn_brick_floor'
    d=fora._tex(n,l,uv,p,2.1,'diff'); r=fora._tex(n,l,uv,p,2.1,'rough'); q=fora._tex(n,l,uv,p,2.1,'nor'); al=fora._tex(n,l,uv,p,2.1,'disp')
    z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=.42; z.inputs['Detail'].default_value=4; l.new(uv.outputs[0],z.inputs[0])
    a=n.new('ShaderNodeMath'); a.operation='MULTIPLY_ADD'; l.new(al,a.inputs[0]); a.inputs[1].default_value=-.22; l.new(z.outputs['Fac'],a.inputs[2]); w=n.new('ShaderNodeMapRange'); w.name='poca'; w.inputs[1].default_value=.40; w.inputs[2].default_value=.47; l.new(a.outputs[0],w.inputs[0])      # onde a água para
    x=n.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type='MULTIPLY'; x.inputs[0].default_value=1; x.clamp_result=False; l.new(d,x.inputs[6]); x.inputs[7].default_value=(1.05,.92,.86,1); k=n.new('ShaderNodeMix'); k.data_type='RGBA'; l.new(w.outputs[0],k.inputs[0]); l.new(x.outputs[2],k.inputs[6]); k.inputs[7].default_value=(.030,.018,.012,1); l.new(k.outputs[2],b.inputs['Base Color'])
    y=n.new('ShaderNodeMath'); y.operation='MULTIPLY'; l.new(r,y.inputs[0]); y.name='molhado'; y.inputs[1].default_value=.52; e=n.new('ShaderNodeMix'); l.new(w.outputs[0],e.inputs[0]); l.new(y.outputs[0],e.inputs[2]); e.inputs[3].default_value=.035; l.new(e.outputs[0],b.inputs['Roughness'])
    nm=n.new('ShaderNodeNormalMap'); nm.uv_map='UV'; l.new(q,nm.inputs['Color']); s=n.new('ShaderNodeMath'); s.operation='SUBTRACT'; s.inputs[0].default_value=1; l.new(w.outputs[0],s.inputs[1]); l.new(s.outputs[0],nm.inputs['Strength']); l.new(nm.outputs[0],b.inputs['Normal']); return m
def rua():
    x0,x1=-103.4,-46.6; nx=230; ny=14; P=[(x0+(x1-x0)*i/nx,YC-LR+2*LR*j/ny,ZV+.05+.055*(1-(2*j/ny-1)**2)+.012*noise(x0+(x1-x0)*i/nx,j)) for j in range(ny+1) for i in range(nx+1)]
    fora._malha('rua',P,[(j*(nx+1)+i,j*(nx+1)+i+1,(j+1)*(nx+1)+i+1,(j+1)*(nx+1)+i) for j in range(ny) for i in range(nx)],[mat_rua()])
    for s in (-1,1):
        y=YC+s*(LR+CAL/2+.07); caixa(x1-x0,CAL+.2,.2,((x0+x1)/2,y+s*.1,ZV+.06),'laje',.01,des=(0,0)); x=x0
        while x<x1: w=Q.uniform(.8,1.15); caixa(w-.012,.16,.24,(x+w/2,YC+s*(LR+.02),ZV+.055+Q.uniform(-.006,.006)),'meiofio',.018,(0,0,Q.gauss(0,.004))); x+=w
    for x in (-91,-70,-52): obj('water_manhole_cover',(x,YC-.7,ZV+.04),Q.random()*6)
from mathutils import noise as _n
def noise(x,j): return _n.noise(V((x*.4,j*.7,2)))
# — peças de casa. Tudo com a fachada em y=0, olhando pra -y —
def ret(x0,x1,z0,z1): return [(x0,z0),(x1,z0),(x1,z1),(x0,z1)]
def parede(c,m,furos=(),y=0,rz=0,x=0,e=.32): p=chapa(c,e,m,furos); p.location=(x,y+(e/2 if not rz else 0),0); p.rotation_euler=(0,0,rz); return p
def aco(x0,x1,z0,z1,fl,nx,nz,y=.14):
    for o in pega(caixilho,x0,x1,z0,z1,fl,nx,nz): o.location.y+=y
    v=chapa(arco(x0,x1,z0,z1,fl),.004,vidro()); v.location=(0,y,0)
def verga(x0,x1,z,m='madv',h=.24): caixa(x1-x0+.5,.36,h,((x0+x1)/2,.15,z+h/2),m,.012)
def porta(x0,x1,z1,m='verde',vid=1):
    caixa(x1-x0,.06,z1,((x0+x1)/2,.16,z1/2),m,.006); cx=(x0+x1)/2; w=x1-x0
    for k in range(3): caixa(w*.72,.02,z1*.2,(cx,.122,z1*(.17+.27*k)),m,.012)
    if vid: caixa(w*.66,.012,z1*.25,(cx,.118,z1*.79),luzidio('vidroac','#ffb765',2.2),0)
    for x in (x0-.05,x1+.05): caixa(.1,.16,z1+.1,(x,.1,z1/2+.05),'madv',.008)
    caixa(w+.2,.16,.1,(cx,.1,z1+.05),'madv',.008); torno([(0,0),(.022,.005),(.026,.03),(.012,.05),(0,.06)],(x1-.09,.13,1.05),'latao',16,(math.pi/2,0,0)); caixa(w+.4,.45,.14,(cx,-.12,.05),'meiofio',.02)
def folhas(x0,x1,z1,m,ab=(100,100)):
    """porta de oficina, duas folhas de tábua abertas pra rua"""
    w=(x1-x0)/2
    for s,x,a in ((-1,x0,ab[0]),(1,x1,ab[1])):
        ob=[caixa(w/5-.006,.045,z1-.06,(-s*(w/10+w/5*k),0,z1/2),m,.006) for k in range(5)]+[caixa(w-.06,.03,.13,(-s*w/2,-.035,z),m,.006) for z in (.35,z1/2,z1-.4)]+[caixa(w*.7,.012,.05,(-s*w*.35,.03,z),'ferro',.003) for z in (.4,z1-.45)]
        grupo(ob,(x,.0,.03),s*G(a))
def telhado(w,d,h,inc,m,beiral=.42,frente=.42,rz=0,esp=.09):
    """duas águas com a cumeeira em x; w é o comprimento da cumeeira e d a largura coberta. rz=90 vira a empena pra rua"""
    a=math.atan(inc); L=(d/2+beiral)/math.cos(a); C=w+2*frente; hc=h+inc*d/2; ob=[]; f=lambda y,z:(0,y,z)
    for s in (-1,1):
        cy=s*(d/2+beiral)/2; cz=hc-inc*abs(cy); r=(a,0,0 if s<0 else math.pi); up=V((0,-s*0,0)); nx=math.cos(a)
        ob.append(caixa(C,L,esp,(0,cy+s*math.sin(a)*.12,cz+nx*.13),m,.01,r,des=(Q.random()*3,Q.random()*3))); ob.append(caixa(C-.06,L-.05,.03,(0,cy+s*math.sin(a)*.06,cz+nx*.06),'forroc',0,r))
        n=int(C/.62)
        for i in range(n+1): ob.append(caixa(.08,L-.03,.13,(-C/2+.06+(C-.12)*i/n,cy,cz-.005),'madv',.006,r))
        ye,ze=s*(d/2+beiral),hc-inc*(d/2+beiral); ob.append(tubo([(-C/2,ye+s*.07,ze+.03),(C/2,ye+s*.07,ze+.0)],.062,'zinco',10)); ob.append(tubo([(-C/2+.3,ye+s*.07,ze),(-C/2+.3,ye-s*(beiral-.12),ze-.45),(-C/2+.3,ye-s*(beiral-.12),.1)],.042,'zinco',10))
        for x in (-C/2+.02,C/2-.02): ob.append(caixa(.05,L,.2,(x,cy+s*math.sin(a)*.03,cz+nx*.05),'madv',.008,r))
    ob.append(caixa(C,.22,.1,(0,0,hc+.2),m,.04,des=(0,0))); return grupo(ob,(0,0,0),rz)
def arandela(x,z,w=22,y=-.0): obj('industrial_wall_sconce',(x,y-.13,z),0,s=1.1); luz.ponto((x,y-.24,z+.06),w,'#ffb264',.04); torno([(0,-.05),(.04,-.03),(.05,.02),(.03,.07),(0,.08)],(x,y-.2,z+.12),luzidio('lamp2','#ffc98a',30),16)
def oficina(w,d,h1,sem=1,W=120):
    """o que se vê de dentro pela porta: bancada, estante e luz baixa"""
    q=random.Random(sem); 
    for x in (-w*.22,w*.2): luminaria(x,d*.42,h1-1.0,h1-.1,W,'#ffb468',.22)
    bancada((-w*.18,d*.46,.07),0,min(3.2,w*.42)); estante((-w*.2,d-.55,.07),0,2.6,2.3,5,sem); estante((w*.24,d-.55,.07),0,2.0,2.3,5,sem+3); obj('tool_cart',(w*.26,d*.4,.07),G(q.uniform(60,120))); obj('wooden_crate_02',(w*.32,1.0,.07),q.random()); obj('bench_vice_01',(-w*.18-1.1,d*.46-.3,.07+.92+.09),0); luz.ponto((0,d*.6,h1-.5),W*.55,'#ffb469',.12)
def sala(w,d,z,h,W=90,sem=1,cor='#ffbd78'):
    luminaria(0,d*.45,z+2.0,z+h,W*1.3,cor,.24); luz.ponto((w*.18,d*.5,z+2.3),W*2.2,cor,.15); estante((-w*.22,d-.55,z),0,2.4,2.2,5,sem+7); obj('ArmChair_01',(w*.2,d*.42,z),G(-30)); obj('potted_plant_01',(-w*.3,1.0,z),1,s=1.2)
# — o galpão por fora: três andares de equipes e o janelão em cima, olhando a rua —
ZG=10.6
def galpao():
    W=6.02; b=ZG+arq.BEI; hc=ZG+arq.CUM+.12; J=(-2.75,1.55,ZG+.75,ZG+4.95,.62); xs=(-4.6,-2.3,2.3,4.6); f=[arco(*J),arco(-1.7,1.7,0,3.35,.7)]; jan=[]
    for k,z in enumerate((0.95,4.25,7.55)):
        for x in xs if k==0 else (-4.6,-2.3,0,2.3,4.6): jan.append((x-.62,x+.62,z,z+2.05,.18))
    for x in (-4.6,4.6): jan.append((x-.5,x+.5,ZG+1.2,ZG+3.0,.15))
    parede([(-W,0),(W,0),(W,b),(0,hc),(-W,b)],'tijolo',f+[arco(*j) for j in jan],e=.52); moldura(*J,-.012); moldura(-1.7,1.7,0,3.35,.7,-.012); aco(*J,12,8,.3); aco(-1.7,1.7,0,3.35,.7,8,6,.3)
    acesas={(1,-4.6),(1,-2.3),(1,0),(2,2.3),(2,4.6),(0,-2.3),(0,4.6)}
    for j in jan: moldura(*j,-.012); aco(*j,4,5,.26)
    for k,z in enumerate((0.95,4.25,7.55)):
        for x in xs if k==0 else (-4.6,-2.3,0,2.3,4.6):
            if (k,x) in acesas: luz.ponto((x,1.6,z+1.5),170,'#ffb469',.1)
    for z in (3.75,7.05,ZG): caixa(2*W-.4,17.6,.25,(0,9.2,z-.16),'forro',0)
    for z in (3.95,ZG-.12): caixa(2*W+.1,.14,.2,(0,-.05,z),'concreto',.015)
    for s in (-1,1): p=chapa([(-17.98,0),(-.52,0),(-.52,b),(-17.98,b)],.5,'tijolo'); p.rotation_euler=(0,0,-math.pi/2); p.location=(s*(W-.25),0,0)
    parede([(-W+.5,0),(W-.5,0),(W-.5,b),(0,hc-.1),(-W+.5,b)],'tijolo',y=17.45,e=.5); parede(ret(-W+.5,W-.5,0,hc-.6),'reboco',y=8.4,e=.1)
    a=math.atan((hc-b)/W); L=(W+.4)/math.cos(a)
    for s in (-1,1): caixa(18.7,L,.1,(s*(W+.4)/2,8.8,hc-(hc-b)/W*(W+.4)/2+.12),'zincot',.01,(-a,0,-s*math.pi/2),des=(0,0))
    caixa(2.3,3.7,.9,(-2.9,9.8,hc-1.0),luzidio('clara','#e9a857',2.0),.02); luz.ponto((0,5.4,ZG+3.4),1100,'#ffb060',.4); luz.ponto((-1.5,2.4,ZG+2.7),260,'#ffb060',.2); luz.ponto((2.6,4.4,ZG+2.2),300,'#ffb060',.2); luz.ponto((0,2.6,2.6),120,'#ffb469',.15)
    t=b+.9
    for sx in (-1,1):
        for sy in (-1,1): viga((3.2+sx*1.1,12+sy*1.1,t-.6),(3.2+sx*.95,12+sy*.95,t+3.2),.14,.14,'ferro',0)
    cil(1.5,2.9,(3.2,12,t+3.2),'forro',28,.02); torno([(1.66,0),(0,1.2)],(3.2,12,t+6.1),'zinco',28); [torno([(1.505,0),(1.53,.02),(1.53,.05),(1.505,.07)],(3.2,12,t+3.4+k*.6),'ferro',28) for k in range(5)]
    arandela(-2.3,2.7,40); arandela(2.3,2.7,40)
CAT['zincot']=('worn_corrugated_iron',2.4,'#5b5a58',.5,.4,0,{'t':(.55,.55,.6),'sat':.3})
# — o que enche a rua —
def varal(a,b,n=15,folga=.75):
    a,b=V(a),V(b); f=lambda t:a.lerp(b,t)-V((0,0,folga*4*t*(1-t))); tubo([f(i/30) for i in range(31)],.007,'preto',6)
    for i in range(1,n): p=f(i/n); torno([(0,-.115),(.022,-.105),(.034,-.075),(.028,-.045),(.014,-.02),(.014,.01),(0,.012)],p,luzidio('bulbo','#ffbf73',42),12)
    for t in (.25,.5,.75): luz.ponto(f(t)-V((0,0,.2)),11,'#ffb665',.12)
def _vidro_poste():
    """o vidro escaneado é opaco: acende pra câmera e deixa passar a luz de dentro"""
    from nucleo import _fonte
    for m in _fonte('street_lamp_01')[0][1].materials:
        if not m.name.endswith('glass') or m.get('feito'): continue
        m['feito']=1; n=m.node_tree.nodes; l=m.node_tree.links; n.clear(); o=n.new('ShaderNodeOutputMaterial'); e=n.new('ShaderNodeEmission'); e.name='brasa'; e.inputs[0].default_value=(*lin('#ffc27c'),1); e.inputs[1].default_value=9; t=n.new('ShaderNodeBsdfTransparent'); p=n.new('ShaderNodeLightPath'); x=n.new('ShaderNodeMixShader'); l.new(p.outputs['Is Shadow Ray'],x.inputs[0]); l.new(e.outputs[0],x.inputs[1]); l.new(t.outputs[0],x.inputs[2]); l.new(x.outputs[0],o.inputs[0])
def poste(x,y,rz=0,w=95): _vidro_poste(); obj('street_lamp_01',(x,y,ZV+.15),rz); luz.ponto((x,y,ZV+3.42),w,'#ffb566',.09); torno([(0,-.08),(.05,-.05),(.06,.02),(.03,.1),(0,.12)],(x,y,ZV+3.42),luzidio('lamp3','#ffc583',45),16)
def muro(a,b,h=.75,e=.38): a,b=V(a),V(b); d=b-a; c=caixa(d.length,e,h,(a+b)/2+V((0,0,h/2)),'pedrav',.02,(0,0,math.atan2(d.y,d.x)),des=(Q.random(),0)); c=caixa(d.length+.06,e+.1,.09,(a+b)/2+V((0,0,h+.04)),'meiofio',.02,(0,0,math.atan2(d.y,d.x)),des=(Q.random(),0))
def verde(q,dens=1):
    E=fora.especie; E('capim','grass_medium_01',tinta=(1.30,1.38,.74)); E('capim2','grass_medium_02',tinta=(1.30,1.36,.78)); E('flor','celandine_01'); E('samb','fern_02',partes=['_b','_c','_d'],tinta=(1,1.05,.7)); E('pedra2','rock_moss_set_02',vegetal=False); G_=[];H=[];F=[];S_=[];P=[]
    def pt(x,y,e,v,a=.01): return (x,y,alt(x,y)-a,q.random()*6.28,e,v,q.gauss(0,.08),q.gauss(0,.08))
    for k in range(int(210000*dens)):
        x=q.uniform(-101,12); y=q.uniform(-13,33); d=dt(x,y)
        if abs(y-YC)<LR+CAL+.15 and -104<x<-46.4: continue
        if d<.75 or _dtri(x,y)<.7 or fora.margem(x,y)<.2 or construido(x,y) or (-5.2<x<5.2 and -3.4<y<7.6): continue
        jard=-106<x<-44 and y<29; f=_n.noise(V((x*.28,y*.28,11)))
        if q.random()>(.85+.6*f if jard or x>-8 else max(.12,.9-.09*d)): continue
        w=q.random()
        if w<.66: G_.append(pt(x,y,q.uniform(.6,1.25) if jard else q.uniform(.8,1.5),q.randrange(11)))
        elif w<.95: H.append(pt(x,y,q.uniform(.6,1.2),q.randrange(5)))
        elif w<.965 and f>.1: F.append(pt(x,y,q.uniform(.8,1.4),0))
        elif w<.972 and d>1.4: S_.append(pt(x,y,q.uniform(.7,1.3),q.randrange(3),.03))
        elif w<.974: P.append(pt(x,y,q.uniform(.08,.3),q.randrange(5),.05))
    for n,p in (('capim',G_),('capim2',H),('flor',F),('samb',S_),('pedra2',P)): fora.semeia(n,p)
def mata(q,longe=1):
    E=fora.especie; E('abeto','fir_tree_01'); E('muda','fir_sapling_medium'); E('arvoreta','tree_small_02',tinta=(1.15,1.05,.7)); ab=[];mu=[];L=[]; t=0
    while len(ab)<560 and t<60000:
        t+=1; x=q.uniform(-150,62); y=q.uniform(-24,92); m=fora.margem(x,y); d=dt(x,y); beira=y<3 and x<-10
        if m<2.4 or ocupado(x,y,3.2) or d<3.4 or _dtri(x,y)<3 or (abs(x)<11 and y<-1) or (-48<x<34 and abs(y-YC)<4.6+(x+48)*.10) or (beira and q.random()<.72) or (-150<x<-40 and y<3 and q.random()<.97) or (JAR[0]-3<x<JAR[1]+3 and y<9) or (-47<x<-8 and y<TRY(x)-2 and q.random()<.9): continue
        k=2.7+.022*min(math.hypot(x,y),math.hypot(x+70,y-16),d*2)
        if any((a-x)**2+(b-y)**2<k*k for a,b in L): continue
        L.append((x,y)); ab.append((x,y,alt(x,y)-.12,q.random()*6.28,q.uniform(.8,1.35),q.choice((0,1,1,2,2)),q.gauss(0,.02),q.gauss(0,.02)))
    t=0
    while len(mu)<170 and t<20000:
        t+=1; x=q.uniform(-110,30); y=q.uniform(-14,45)
        if (JAR[0]-2<x<JAR[1]+2 and y<9) or fora.margem(x,y)<1.6 or ocupado(x,y,.8) or dt(x,y)<1.8 or _dtri(x,y)<2.2 or any((a-x)**2+(b-y)**2<1.7 for a,b in L): continue
        L.append((x,y)); mu.append((x,y,alt(x,y)-.05,q.random()*6.28,q.uniform(.35,.95),q.randrange(3)))
    fora.semeia('abeto',ab); fora.semeia('muda',mu)
    if not longe: return
    fa=[];fb=[]
    while len(fa)<5200:
        x=q.uniform(-190,190); y=q.uniform(-255,160); d=fora.margem(x,y)
        if d<1.5 or (-150<x<-60 and -75<y<0) or (-152<x<75 and y>-26) or q.random()<d/170: continue
        g=.5+_n.noise(V((x*.06,y*.06,17))); fa.append((x,y,alt(x,y)-.2,q.random()*6.28,q.uniform(.62,1.05)+.55*max(0,min(1,g))*q.uniform(.5,1),2 if q.random()<.6 else q.choice((0,1)),q.gauss(0,.025),q.gauss(0,.025)))
    while len(fb)<2200:
        x=q.uniform(-170,170); y=q.uniform(-230,40); d=fora.margem(x,y)
        if d<1.0 or d>26 or (-140<x<-60 and -70<y<0) or (-152<x<75 and y>-26) or q.random()<d/30: continue
        fb.append((x,y,alt(x,y)-.1,q.random()*6.28,q.uniform(1.0,2.2)+(q.random()<.3)*q.uniform(.6,2.2),q.randrange(3),q.gauss(0,.03),q.gauss(0,.03)))
    fora.ESP['abetol']=fora.ESP['abeto']; fora.semeia('abetol',fa); fora.ESP['mudal']=fora.ESP['muda']; fora.semeia('mudal',fb)
    ba=[];cb=[]                                                   # a margem do galpão: só planta baixa, pra vila aparecer de cima
    for k in range(42000):
        x=q.uniform(-150,-57); y=q.uniform(-82,-12.5); d=fora.margem(x,y)
        if d<.5: continue
        f=_n.noise(V((x*.09,y*.09,23))); w=q.random()
        if w<.035 and f>-.12 and d>1.5 and not JAR[0]-3+(y+12)*.12<x<JAR[1]+3-(y+12)*.12: ba.append((x,y,alt(x,y)-.06,q.random()*6.28,q.uniform(.35,1.15)+.7*max(0,f),q.randrange(3),q.gauss(0,.04),q.gauss(0,.04)))
        elif w<.75+.5*f: cb.append((x,y,alt(x,y)-.02,q.random()*6.28,q.uniform(1.4,3.0),q.randrange(11),q.gauss(0,.08),q.gauss(0,.08)))
    fora.ESP['mudab']=fora.ESP['muda']; fora.semeia('mudab',ba); fora.ESP['capimb']=fora.ESP['capim']; fora.semeia('capimb',cb)
