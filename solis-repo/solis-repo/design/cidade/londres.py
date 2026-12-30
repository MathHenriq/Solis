"""As casas da vila, no jeito de um vilarejo londrino: duas fileiras coladas, tijolo, vitrine embaixo, porta colorida, janela de
guilhotina e chaminé na parede-meia. Cada casa nasce com a fachada em y=0, olhando pra -y."""
from vila import *; import vila; from mathutils import noise as _n
P=lambda c,a=.42:(None,1,c,a,0,.05,{})
CAT.update({'branco':P('#e8e2d3',.5),'vinho':P('#4d1219',.3),'marinho':P('#142338',.3),'verdel':P('#173a2f',.3),'pretof':P('#141517',.28),'mostarda':P('#b27a1e',.35),'vermelho':P('#a3150f',.28),'turquesa':P('#1f6a6c',.3),'lilas':P('#5a4a78',.35),
 'listra':P('#e9dfc8',.9),'chumbo':(None,1,'#565b60',.5,.5,.1,{}),'seixo':('rock_surface',1.4,'#c9c0ac',.8,0,.2,{'t':(1.55,1.45,1.28),'sat':.5}),
 'tijoloa':('red_bricks_04',2.5,'#a08a5c',.88,0,0,{'t':(2.35,2.15,1.35),'mac':.3,'sat':.5}),'tijoloe':('red_bricks_04',2.5,'#5a3a32',.88,0,0,{'t':(1.0,.88,.84),'mac':.4,'sat':.62}),'rubro':('red_bricks_04',2.5,'#a34a30',.85,0,.1,{'t':(2.1,1.7,1.5),'sat':.95}),
 'rosa':('painted_brick',1.9,'#d8a79a',.8,0,0,{'t':(2.0,1.28,1.12),'sat':.0,'mac':.1}),'azulc':('painted_brick',1.9,'#8aa3b3',.8,0,0,{'t':(.78,1.02,1.22),'sat':.0,'mac':.1}),'estuque':('painted_brick',1.9,'#e6dfcf',.8,0,0,{'t':(1.85,1.75,1.55),'sat':.0,'mac':.1}),
})
R=random.Random(41); D=8.4
def escreve(t,p,h,m='latao',fonte='PlayfairDisplaySC.ttf',rz=0):
    c=bpy.data.curves.new('txt','FONT'); c.body=t; c.size=h; c.extrude=.004; c.align_x='CENTER'; c.align_y='CENTER'; f=f'{AQUI}/fontes/{fonte}'; c.font=bpy.data.fonts.load(f,check_existing=True)
    o=bpy.data.objects.new('txt',c); bpy.context.scene.collection.objects.link(o); o.data.materials.append(mat(m) if isinstance(m,str) else m); o.location=p; o.rotation_euler=(math.pi/2,0,rz); return o
def cortina_mat():
    """pano claro que acende com a luz de dentro"""
    if 'cort' in MATS: return MATS['cort']
    m=bpy.data.materials.new('cort'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; n.clear(); o=n.new('ShaderNodeOutputMaterial'); d=n.new('ShaderNodeBsdfDiffuse'); t=n.new('ShaderNodeBsdfTranslucent'); x=n.new('ShaderNodeMixShader'); x.inputs[0].default_value=.62
    for q in (d,t): q.inputs[0].default_value=(*lin('#f0e2c4'),1)
    l.new(d.outputs[0],x.inputs[1]); l.new(t.outputs[0],x.inputs[2]); l.new(x.outputs[0],o.inputs[0]); MATS['cort']=m; return m
def pano(x0,x1,z0,z1,y,m='cort',ondas=5,f=.035):
    N=ondas*8; P_=[(x0+(x1-x0)*i/N,y+f*math.sin(i/N*ondas*math.tau),z) for z in (z0,z1) for i in range(N+1)]; o=fora._malha('pano',P_,[(i,i+1,N+2+i,N+1+i) for i in range(N)],[cortina_mat()]); return o
def guilhotina(x0,x1,z0,z1,nx=2,nz=2,cor='branco',y=.12,peito=1,verga_='rubro',cortina=1):
    """janela de guilhotina: caixilho branco, folha de cima à frente da de baixo, peitoril e verga"""
    cx,w=(x0+x1)/2,x1-x0; zm=(z0+z1)/2; g=.05
    for x in (x0+g/2,x1-g/2): caixa(g,.12,z1-z0,(x,y,zm),cor,.004)
    for z in (z0+g/2,z1-g/2): caixa(w,.12,g,(cx,y,z),cor,.004)
    for a,b,yy in ((zm,z1-g,y-.02),(z0+g,zm+.03,y+.03)):
        for z in (a+.02,b-.02): caixa(w-2*g,.035,.045,(cx,yy,z),cor,.003)
        for x in (x0+g+.02,x1-g-.02): caixa(.04,.035,b-a,(x,yy,(a+b)/2),cor,.003)
        for i in range(1,nx): caixa(.018,.03,b-a,(x0+w*i/nx,yy,(a+b)/2),cor,0)
        for k in range(1,nz): caixa(w-2*g,.03,.018,(cx,yy,a+(b-a)*k/nz),cor,0)
    caixa(w-.06,.004,z1-z0-.06,(cx,y+.01,zm),vidro(),0)
    if peito: caixa(w+.22,.2,.085,(cx,-.035,z0-.04),'seixo',.012)
    if verga_:
        v=chapa([(x0-.04,z1),(x1+.04,z1),(x1+.16,z1+.27),(x0-.16,z1+.27)],.05,verga_); v.location=(0,-.004,0); k=chapa([(cx-.06,z1-.01),(cx+.06,z1-.01),(cx+.09,z1+.31),(cx-.09,z1+.31)],.09,'seixo'); k.location=(0,-.012,0)
    if cortina: q=R.uniform(.24,.37); pano(x0+.03,x0+w*q,z0,z1,y+.2,ondas=3); pano(x1-w*q,x1-.03,z0,z1,y+.2,ondas=3)
def abajur(x,y,z,W=34):
    torno([(0,0),(.07,0),(.075,.015),(.02,.04),(.05,.1),(.055,.16),(.015,.24),(.012,.3)],(x,y,z),'latao',24); torno([(.15,.26),(.095,.47),(.09,.47),(.145,.26)],(x,y,z),luzidio('cupula','#ffc98c',5.5),28); luz.ponto((x,y-.0,z+.56),W,'#ffbd78',.06); caixa(.5,.4,.04,(x,y,z-.02),'madv',.008)
def quarto(w,z,h,W,sem=0,fundo=3.4,cor='#ffbd78'):
    """o andar de cima visto da rua: teto claro, parede do fundo, estante e luminária"""
    a=w/2-.18; plano([(-a,.33,z+.02),(a,.33,z+.02),(a,fundo,z+.02),(-a,fundo,z+.02)],'piso',lambda c:(c.y,c.x)); plano([(-a,.33,z+h-.24),(a,.33,z+h-.24),(a,fundo,z+h-.24),(-a,fundo,z+h-.24)],'reboco',lambda c:(c.y,c.x)); plano([(-a,fundo,z),(a,fundo,z),(a,fundo,z+h),(-a,fundo,z+h)],'reboco',lambda c:(c.x,c.z)); [plano([(s*a,.33,z),(s*a,fundo,z),(s*a,fundo,z+h),(s*a,.33,z+h)],'reboco',lambda c:(c.y,c.z)) for s in (-1,1)]
    if sem%3!=1: estante((R.uniform(-.2,.2)*w,fundo-.22,z),0,min(2.2,w*.35),2.2,5,sem+30)
    if sem%2==0: obj(R.choice(('potted_plant_01','potted_plant_02')),(R.uniform(-.3,.3)*w,.75,z),R.random()*6,s=1.1)
    x=R.uniform(-.15,.15)*w; luminaria(x,1.7,z+h-1.0,z+h-.25,W*.55,cor,.2); luz.ponto((-x,1.5,z+h-1.1),W*.6,cor,.14)
def bay(x,z0,z1,cor='branco',wf=1.45,p=.58):
    """janela saliente de três faces, com base e telhado de chumbo"""
    wt=wf/2+p; L=p*2**.5; g=lambda c,z,h,m:chapa_z([(x-wt-c,0),(x-wf/2-c*.6,-p-c),(x+wf/2+c*.6,-p-c),(x+wt+c,0)],z,h,m)
    for (cx,cy,rz,w) in ((x,-p,0,wf),(x-wf/2-p/2,-p/2,-math.pi/4,L),(x+wf/2+p/2,-p/2,math.pi/4,L)):
        n=3 if rz==0 else 2; O=pega(guilhotina,-w/2+.06,w/2-.06,z0+.75,z1-.12,n,2,cor,.03,0,None,0)+[caixa(w,.05,.75,(0,.03,z0+.375),cor,.004),caixa(w-.3,.02,.45,(0,-.0,z0+.375),cor,.008),caixa(w,.06,.14,(0,.03,z1-.06),cor,.004)]+[caixa(.09,.09,z1-z0,(s*w/2,.03,(z0+z1)/2),cor,.01) for s in (-1,1)]; grupo([o for o in O if o.parent is None],(cx,cy,0),rz)
    g(.06,z0-.1,.1,cor); g(.0,z0-.2,.1,cor); g(.1,z1,.1,cor); g(.02,z1+.1,.12,'chumbo'); g(-.18,z1+.22,.1,'chumbo')
    for s in (-1,1): viga((x+s*.6,0,z0-.75),(x+s*.6,-p*.8,z0-.2),.09,.09,cor)
def chapa_z(c,z,h,m): o=chapa(c,h,m); o.rotation_euler=(-math.pi/2,0,0); o.scale=(1,1,-1); o.location=(0,0,z+h/2); return o
def porta_l(x,cor,n='',w=1.02,h=2.2,luz_=1):
    """porta colorida com bandeira em leque, pilastras, degrau e número"""
    zt=h+.62; x0,x1=x-w/2,x+w/2; caixa(w,.06,h,(x,.17,h/2),cor,.004)
    for s in (-1,1):
        for z,k in ((.42,.5),(1.12,.62),(1.83,.42)): caixa(w*.34,.022,k,(x+s*w*.22,.132,z),cor,.012); caixa(w*.34-.09,.03,k-.09,(x+s*w*.22,.128,z),cor,.012)
        caixa(.2,.12,zt+.02,(x+s*(w/2+.12),-.03,zt/2),'branco',.01); caixa(.25,.17,.2,(x+s*(w/2+.12),-.04,.1),'branco',.01); caixa(.25,.17,.12,(x+s*(w/2+.12),-.04,zt-.05),'branco',.015)
    caixa(w,.1,.07,(x,.13,h+.03),'branco',.006); v=chapa(arco(x0+.02,x1-.02,h+.07,h+.52,.4),.01,luzidio('leque','#ffb765',3.2)); v.location=(0,.17,0)
    for a in range(1,6): t=math.pi*a/6; viga((x,.15,h+.07),(x+.48*math.cos(t),.15,h+.07+.45*math.sin(t)),.018,.018,'branco',0)
    b=chapa([(x0,h+.06),(x1,h+.06),(x1,zt),(x0,zt)],.1,'branco',[arco(x0+.04,x1-.04,h+.08,h+.53,.41)]); b.location=(0,.12,0)
    caixa(w+.62,.26,.12,(x,-.08,zt+.07),'branco',.012); caixa(w+.78,.4,.07,(x,-.12,zt+.16),'branco',.02); caixa(w+.72,.36,.02,(x,-.1,zt+.205),'chumbo',.004)
    torno([(.032,0),(.04,.012),(.032,.024)],(x,.125,1.52),'latao',20,(math.pi/2,0,0)); caixa(.24,.015,.06,(x,.118,1.02),'latao',.005); torno([(0,0),(.024,.006),(.03,.03),(.014,.055),(0,.06)],(x+w*.4,.14,1.08),'latao',16,(math.pi/2,0,0))
    if n: escreve(n,(x,.118,1.88),.13)
    caixa(w+.5,.42,.15,(x,-.16,.03),'seixo',.02)
    if luz_: arandela(x+w/2+.42,2.05,16)
def vitrine(x0,x1,H,cor,n=4,px=None,sem=0,toldo_=None):
    """frente de loja de madeira: pilastras, rodapé de almofada, vidro grande, bandeira miúda, letreiro em branco e cornija"""
    w=x1-x0; cx=(x0+x1)/2; zf=H-.52; zt=zf-.5; zb=.55; y=.06; ob=[]
    for x in (x0+.12,x1-.12): caixa(.26,.2,H-.05,(x,y-.06,H/2),cor,.008); caixa(.16,.03,H-1.4,(x,y-.17,H/2-.1),cor,.012); caixa(.32,.26,.24,(x,y-.07,.12),cor,.012); caixa(.3,.34,.5,(x,y-.12,H-.27),cor,.03)
    f=caixa(w-.5,.07,.42,(cx,y-.17,H-.29),cor,.008,(.10,0,0)); [caixa(w-.72,.012,.014,(cx,y-.215+dz*.1,H-.29+dz),'latao',0) for dz in (-.14,.14)]
    caixa(w+.12,.3,.07,(cx,y-.14,H-.03),cor,.012); caixa(w+.24,.4,.05,(cx,y-.17,H+.03),cor,.015); caixa(w+.2,.36,.02,(cx,y-.15,H+.065),'chumbo',.004)
    a,b=x0+.25,x1-.25; px=n//2 if px is None else px; W=(b-a)/n
    for i in range(n):
        xa,xb=a+i*W,a+(i+1)*W; xm=(xa+xb)/2
        if i==px:
            caixa(W-.1,.05,.75,(xm,y+.42,.42),cor,.006); caixa(W-.4,.02,.45,(xm,y+.39,.42),cor,.012); [caixa(.1,.05,zt-.05,(xm+s*(W/2-.1),y+.42,zt/2),cor,.004) for s in (-1,1)]; caixa(W-.1,.05,.1,(xm,y+.42,zt-.05),cor,.004); caixa(W-.25,.005,zt-.8,(xm,y+.42,(zt+.75)/2),vidro(),0); tubo([(xm+W/2-.14,y+.36,.95),(xm+W/2-.14,y+.33,1.0),(xm+W/2-.14,y+.33,1.3),(xm+W/2-.14,y+.36,1.35)],.011,'latao',8); caixa(W,.5,.1,(xm,y+.2,.05),'seixo',.01); [caixa(.04,.42,zt,(xm+s*W/2,y+.21,zt/2),cor,.004) for s in (-1,1)]
        else:
            caixa(W,.08,zb,(xm,y,zb/2),cor,.004); caixa(W-.22,.03,zb-.2,(xm,y-.045,zb/2+.02),cor,.014); caixa(W-.05,.005,zt-zb,(xm,y,(zt+zb)/2),vidro(),0)
        caixa(W-.04,.005,zf-zt,(xm,y,(zf+zt)/2),vidro(),0)
        for k in range(1,4): caixa(.02,.035,zf-zt,(xa+W*k/4,y,(zf+zt)/2),cor,0)
    for i in range(n+1): caixa(.065,.1,zf-(zb if 1 else 0),(a+i*W,y,(zf+zb)/2),cor,.008)
    for z in (zb+.03,zt,zf): caixa(b-a,.1,.06,(cx,y,z),cor,.006)
    # o que se vê na vitrine: a prateleira da frente e as lâmpadas
    for i in range(n):
        if i==px: continue
        xm=a+(i+.5)*W; caixa(W-.1,.5,.05,(xm,y+.36,zb+.04),'madv',.006); luz.ponto((xm,y+.42,zt-.12),24,'#ffbe7a',.05); torno([(0,-.05),(.03,-.03),(.035,.01),(.015,.05),(0,.06)],(xm,y+.42,zt-.1),luzidio('lamp2','#ffc98a',30),12)
        for k in range(R.randint(2,3)):
            m=R.choice(VITRINE); obj(m[0],(xm+(k-1)*W*.29+R.uniform(-.05,.05),y+.36,zb+.065),R.uniform(-.6,.6),s=m[1])
    if toldo_: toldo(x0+.1,x1-.1,H-.02,toldo_)
VITRINE=(('potted_plant_04',.9),('planter_pot_clay',1.0),('wooden_lantern_01',.75),('wicker_basket_01',.8),('book_encyclopedia_set_01',1.0),('potted_plant_02',.55),('vintage_oil_lamp',1.0),('mantel_clock_01',1.0))
VITRINE=tuple(x for x in VITRINE if os.path.isdir(f'{AQUI}/pm/{x[0]}'))
def toldo(x0,x1,z,cor,L=1.35,a=.42):
    n=round((x1-x0)/.32); w=(x1-x0)/n; ob=[]
    for i in range(n): m=cor if i%2==0 else 'listra'; x=x0+(i+.5)*w; ob+=[caixa(w,L,.012,(x,-.2-L/2*math.cos(a),z-L/2*math.sin(a)),m,0,(a,0,0)),caixa(w,.012,.17,(x,-.2-L*math.cos(a),z-L*math.sin(a)-.08),m,0),torno([(0,0),(w/2,0),(w/2,.012),(0,.012)],(x,-.2-L*math.cos(a)+.006,z-L*math.sin(a)-.165),m,14,(math.pi/2,0,0))]
    for x in (x0+.05,x1-.05): tubo([(x,-.05,z-.95),(x,-.2-L*math.cos(a)+.03,z-L*math.sin(a)-.02)],.013,'ferro',8)
def cornija(w,z,m='seixo',k=1): [caixa(w,.12+p,h*k,(0,-p/2+.02,z+dz*k),m,.01) for p,h,dz in ((.08,.1,0),(.18,.07,.085),(.27,.08,.16),(.33,.05,.225))]
def lucarna(x,z,y=.35,w=1.2,h=1.55):
    """janelinha do telhado"""
    O=pega(guilhotina,-w/2+.1,w/2-.1,.12,h-.1,2,2,'branco',.05,0,None,1)+[caixa(w,.1,.12,(0,.05,.06),'branco',.006),caixa(w,.1,.12,(0,.05,h-.04),'branco',.006)]+[caixa(.12,.12,h,(s*(w/2-.05),.05,h/2),'branco',.008) for s in (-1,1)]+[caixa(.05,1.8,h,(s*(w/2-.0),.95,h/2),'chumbo',.004) for s in (-1,1)]
    t=chapa(arco(-w/2-.1,w/2+.1,h,h+.32,.3),2.0,'chumbo'); t.location=(0,.92,0); f=chapa(arco(-w/2-.12,w/2+.12,h-.02,h+.36,.32),.08,'branco',[arco(-w/2+.05,w/2-.05,h+.03,h+.25,.2)]); f.location=(0,-.05,0)
    grupo([o for o in O+[t,f] if o.parent is None],(x,y,z)); luz.ponto((x,y+.9,z+h*.7),34,'#ffbd78',.08)
def empilha(x,zr,y=D/2,n=4,m='tijoloe'):
    """parede-meia com a chaminé e os potes de barro"""
    L=.42*n+.3; h=R.uniform(1.5,2.1); caixa(.62,L,h,(x,y,zr+h/2-.5),m,.01,des=(R.random(),0)); [caixa(.62+p,L+p,.08,(x,y,zr+h-.5+dz),m,.008) for p,dz in ((.1,-.12),(.18,-.04))]; caixa(.7,L+.06,.05,(x,y,zr+h-.47),'concreto',.02)
    for k in range(n): e=R.uniform(.9,1.25); torno([(.12,0),(.135,.05),(.105,.12),(.095,.42*e),(.125,.45*e),(.125,.5*e),(.09,.5*e),(.08,.1)],(x,y-L/2+.36+k*.42,zr+h-.45),'vaso',18)
def grade(x0,x1,y=-.95,h=1.0):
    n=round((x1-x0)/.125)
    for i in range(n+1): x=x0+(x1-x0)*i/n; caixa(.016,.016,h,(x,y,h/2),'preto',0); torno([(0,.09),(.013,.03),(.008,0)],(x,y,h),'preto',6)
    for z in (h-.08,.14): caixa(x1-x0+.04,.035,.03,((x0+x1)/2,y,z),'preto',.003)
FOLHA=('#2f4d1e','#42652a','#5a7c33','#263f1c'); FLOR={'coral':('#d8321f','#ef5a34'),'rosaf':('#d9437c','#f08bb0'),'brancaf':('#f3efe2','#e6dfc4'),'roxa':('#6d4bb0','#a48ae0'),'amarela':('#f0b21d','#f6d04c')}
def _pintas():
    if 'folha0' in MATS: return
    for i,c in enumerate(FOLHA): CAT[f'folha{i}']=(None,1,c,.55,0,0,{})
    for k,v in FLOR.items():
        for i,c in enumerate(v): CAT[f'{k}{i}']=(None,1,c,.6,0,0,{})
def mancheia(nome,pts,flor,frac,lf=.034,rf=.02,sem=0):
    """malha de folhas e flores soltas: pts são (ponto, normal); frac é a parte que vira flor"""
    _pintas(); q=random.Random(sem); P_=[];F=[];I=[]
    for p,n in pts:
        n=(n+V((q.gauss(0,.45),q.gauss(0,.45),q.gauss(0,.45)))).normalized(); u=n.orthogonal().normalized(); u.rotate(__import__('mathutils').Quaternion(n,q.random()*6.28)); w=n.cross(u); k=len(P_)
        if q.random()<frac:
            r_=rf*q.uniform(.8,1.3); c=p+n*.02; P_.append(c-n*.006); P_+=[c+(u*math.cos(a)+w*math.sin(a))*r_*(1 if i%2 else .72) for i,a in enumerate([math.tau*i/10 for i in range(10)])]; F+=[(k,k+1+i,k+1+(i+1)%10) for i in range(10)]; I+=[4+(q.random()<.35)]*10
        else: L=lf*q.uniform(.7,1.3); P_+=[p-u*L*.5,p+w*L*.32+n*.004,p+u*L*.6,p-w*L*.32+n*.004]; F.append((k,k+1,k+2,k+3)); I.append(q.randrange(4))
    o=fora._malha(nome,[tuple(x) for x in P_],F,[mat(f'folha{i}') for i in range(4)]+[mat(f'{flor}{i}') for i in (0,1)],idx=I,suave=False); return o
_T={}
def tufo(p,rx=.16,ry=.13,rz=.17,flor='coral',frac=.16,n=900,cai=0,v=None):
    """tufo redondo; cai>0 deixa a folhagem pender. As malhas se repetem, giradas"""
    v=R.randrange(3) if v is None else v; k=(rx,ry,rz,flor,frac,n,cai,v)
    if k not in _T:
        q=random.Random(str(k)); pts=[]
        for _ in range(n):
            d=V((q.gauss(0,1),q.gauss(0,1),q.gauss(0,1))).normalized(); d.z=d.z if d.z>-.25 else -d.z; e=q.uniform(.72,1.06)*(1+.14*_n.noise(d*2.2+V((v*9,0,0)))); z=d.z*rz*e
            if cai and q.random()<.45: z-=cai*q.random()**1.4; e=1.04+.1*q.random(); d.z=.1
            pts.append((V((d.x*rx*e,d.y*ry*e,z)),V((d.x/rx,d.y/ry,d.z/rz)).normalized()))
        o=mancheia('tufo',pts,flor,frac,sem=v+n); _T[k]=o.data
    else: o=bpy.data.objects.new('tufo',_T[k]); bpy.context.scene.collection.objects.link(o)
    o.location=p; o.rotation_euler=(0,0,R.choice((0,math.pi))+R.uniform(-.25,.25)); return o
def cesta(x,z,y=-.42,flor='coral'):
    """cesta de flor pendurada no braço de ferro"""
    tubo([(x,0,z+.55),(x,y*.5,z+.62),(x,y,z+.55)],.012,'preto',8); [tubo([(x,y,z+.55),(x+.17*math.cos(a),y+.17*math.sin(a),z)],.004,'preto',5) for a in (0,2.1,4.2)]; torno([(0,-.17),(.12,-.13),(.18,-.03),(.19,0),(0,0)],(x,y,z),'madv',18); tufo((x,y,z+.04),.27,.27,.21,flor,.2,2300,.3)
def floreira(x,z,L=1.2,y=-.14,flor='coral'):
    caixa(L,.22,.18,(x,y,z),'pretof',.012); m=round(L/.24); [tufo((x-L/2+L*(k+.5)/m,y-.02,z+.1),.17,.14,.15,flor if k%3 else 'brancaf',.2,760,.16) for k in range(m)]
def buxo(p,r=.27,haste=0):
    """buxinho em bola, no vaso; com haste vira arvoreta de porta"""
    torno([(.13,0),(.2,.34),(.215,.34),(.215,.39),(.18,.39),(.17,.34),(0,.33)],p,'pretof',28); z=p[2]+.36
    if haste: cil(.017,haste,(p[0],p[1],z),'madv',10)
    tufo((p[0],p[1],z+haste+r*.8),r,r,r,'brancaf',0,4200)
def glicinia(x0,x1,z,q):
    """a trepadeira de cacho lilás, em volta da porta e por cima das janelas"""
    pts=[];ca=[]; f=lambda x:z+.16*math.sin(x*1.7)+.1*math.sin(x*4.1)
    tubo([(x0+.1,-.05,0),(x0+.02,-.06,1.1),(x0+.16,-.05,2.2),(x0+.3,-.06,z-.1)],.035,'madv',10,4); tubo([(x0+.1+(x1-x0-.2)*i/12,-.06,f(x0+(x1-x0)*i/12)) for i in range(13)],.02,'madv',8,3)
    for _ in range(int(3600*(x1-x0)/4)): x=q.uniform(x0-.1,x1+.1); pts.append((V((x,-.03-abs(q.gauss(0,.09)),f(x)+q.gauss(.02,.13))),V((0,-1,.3))))
    for _ in range(700): t=q.random(); pts.append((V((x0+.1+.06*math.sin(t*6)+q.gauss(0,.09),-.05-abs(q.gauss(0,.05)),.5+t*(z-.5))),V((0,-1,.2))))
    for _ in range(int(17*(x1-x0))):
        x=q.uniform(x0,x1); L=q.uniform(.22,.46); y=-.08-q.random()*.16; zt=f(x)-.02
        for i in range(70): t=q.random()**.8; e=.062*(1-t)**.7+.008; ca.append((V((x+q.gauss(0,e),y+q.gauss(0,e),zt-L*t)),V((q.gauss(0,1),q.gauss(0,1),-.2)).normalized()))
    mancheia('glicinia',pts,'roxa',0,.06,sem=3); mancheia('cachos',ca,'roxa',1,.03,.021,sem=4)
def casa_l(w,mt,topo,cor,frente,andares=2,ja=2,num='',tl=None,toldo_=None,sem=0,bay_=None,flor=0,verga_='rubro',px=None):
    """uma casa da fileira. frente: 'loja' (oficina embaixo, porta da sala ao lado) ou 'casa'"""
    H=[3.75,3.05,2.7][:andares]; z=[0]; [z.append(z[-1]+h) for h in H]; h=z[-1]; f=[]; J=[]; a=w/2
    if frente=='loja': xs0,xs1=-a+.22,a-1.95; xp=a-.95; f+=[ret(xs0+.02,xs1-.02,0,3.12)]
    else: xp=a-1.05; J.append((-a+.85,-a+.85+min(2.0,w-3.1),.95,2.65,0))
    f.append(ret(xp-.51,xp+.51,0,2.82)); E=w/ja
    for k in range(1,andares):
        for i in range(ja):
            x=-a+E*(i+.5); jw=min(1.12,E*.52); 
            if bay_==(k,i): f.append(ret(x-1.05,x+1.05,z[k]+.05,z[k]+2.75)); bay(x,z[k]+.12,z[k]+2.55); continue
            J.append((x-jw/2,x+jw/2,z[k]+.72,z[k]+(2.55 if k==1 else 2.2),k))
    for x0,x1,z0,z1,k in J:
        f.append(ret(x0,x1,z0,z1)); guilhotina(x0,x1,z0,z1,3 if x1-x0>1.3 else 2,2,verga_=verga_)
        if k and R.random()<.5: abajur(x0+.3,.72,z0+.03)
        if flor and k==1: floreira((x0+x1)/2,z0-.02,x1-x0+.16,-.17,('coral','rosaf','roxa','amarela')[sem%4])
    par=.95 if topo=='parapeito' else .3 if topo=='mansarda' else 0; inc=.62; hr=h+par*.2+inc*D/2
    c=[(-a,0),(a,0),(a,h+par),(-a,h+par)]
    if topo=='empena':
        hc=h+1.12*a; q=.62; c=[(-a,0),(a,0),(a,h+.25),(a-q,h+.25),(a-q,h+.95),(a*.45,h+(hc-h)*.62),(a*.45,h+(hc-h)*.86),(-a*.45,h+(hc-h)*.86),(-a*.45,h+(hc-h)*.62),(-a+q,h+.95),(-a+q,h+.25),(-a,h+.25)]; f.append(arco(-.62,.62,h+.35,h+2.2,.55)); guilhotina(-.62,.62,h+.35,h+1.66,2,2,verga_=None); aco(-.6,.6,h+1.66,h+2.2,.5,3,1); luz.ponto((0,1.1,h+1.6),55,'#ffbd78',.1)
        for (p,s) in (((-a+q/2,h+.25),q+.1),((a-q/2,h+.25),q+.1),((0,h+(hc-h)*.86),a*.9+.16)): caixa(s,.46,.09,(p[0],.13,p[1]+.045),'seixo',.015)
        for s in (-1,1): viga((s*(a-q),.13,h+1.0),(s*a*.45,.13,h+(hc-h)*.62+.05),.46,.09,'seixo',.012)
        torno([(0,0),(.12,0),(.1,.08),(.05,.14),(.13,.27),(.13,.34),(.0,.46)],(0,.13,h+(hc-h)*.86+.09),'seixo',20)
    parede(c,mt,f)
    if topo=='parapeito': cornija(w,h+.05); caixa(w,.42,.09,(0,.14,h+par+.04),'seixo',.015)
    elif topo in('mansarda','telhado'): cornija(w,h+par-.2,k=.75)
    if andares>1: caixa(w,.05,.13,(0,-.012,z[1]+.02),'seixo',.006) if frente!='loja' else None
    # fundos, pisos e telhado
    ft=[ret(-b-.5,-b+.5,z[k]+.9,z[k]+2.3) for k in range(andares) for b in (-w*.24,w*.24)]; t=parede(c if topo!='empena' else [(-a,0),(a,0),(a,h),(0,h+inc*a),(-a,h)],'tijoloe',ft,y=0); O=[t]+pega(lambda:[guilhotina(j[0][0],j[1][0],j[0][1],j[2][1],2,1,cortina=0) for j in ft]); grupo([o for o in O if o.parent is None],(0,D,0),math.pi)
    for k in range(1,andares): quarto(w,z[k],H[k],230 if k==1 else 190,sem+k)
    for k in range(andares): luz.ponto((R.uniform(-.2,.2)*w,D-1.3,z[k]+2.2),95,'#ffbd78',.12)
    for zz in z[1:]: caixa(w-.1,D-.7,.2,(0,D/2,zz-.11),'forro',0)
    if topo=='empena': telhado(D-.5,w-.1,h-.05,.62*1.35,'ardosia',.0,-.05,math.pi/2).location.y=D/2+.2; zr=h+.84*a
    elif topo=='mansarda':
        s=(.38,h+.3),(1.25,h+2.55); L=math.hypot(s[1][0]-s[0][0],s[1][1]-s[0][1]); an=math.atan2(s[1][1]-s[0][1],s[1][0]-s[0][0])
        for sg,yb in ((1,0),(-1,D)): caixa(w-.3,L,.1,(0,yb+sg*(s[0][0]+s[1][0])/2,(s[0][1]+s[1][1])/2),'ardosia',.004,(sg*an,0,0) if sg>0 else (-an,0,0))
        caixa(w-.3,.14,.12,(0,1.25,h+2.57),'chumbo',.02); caixa(w-.3,.14,.12,(0,D-1.25,h+2.57),'chumbo',.02)
        for sg in (-1,1): caixa(w-.3,(D-2.5)/2+.05,.08,(0,D/2+sg*(D-2.5)/4,h+2.8),'ardosia',.004,(-sg*.14,0,0))
        n=2 if w<6.5 else 3; [lucarna(-a+w*(i+.5)/n,h+.42,.42) for i in range(n)]; zr=h+3.0
    else:
        L=(D/2-(.35 if par else -.25)); an=math.atan(inc); y0=.35 if par else -.3; zb_=h+(.15 if par else .02)
        for sg in (-1,1): m=(D/2-y0); caixa(w-.3,m/math.cos(an)+.05,.09,(0,D/2+sg*m/2,zb_+inc*m/2),'ardosia',.004,(-sg*an,0,0))
        zr=zb_+inc*(D/2-y0); caixa(w-.3,.24,.1,(0,D/2,zr+.05),'vaso',.04)
        if topo=='telhado': [lucarna(-a+w*(i+.5)/2,h+.35,.55) for i in range(2)]; tubo([(-a,-.36,h+.02),(a,-.36,h+.0)],.06,'preto',10)
    tubo([(-a+.08,-.06,h-.1),(-a+.08,-.06,.15)],.045,'preto',10)
    # parede-meia, dos dois lados, e a chaminé
    for s in (-1,1):
        pf=[(-D+.33,0),(-.33,0),(-.33,h+par),(-D/2,zr+.28),(-D+.33,h+par)] if topo!='mansarda' else [(-D+.33,0),(-.33,0),(-.33,h+.75),(-1.0,h+2.85),(-D/2,h+3.2),(-D+1.0,h+2.85),(-D+.33,h+.75)]; pf=pf if topo!='empena' else [(-D+.33,0),(-.33,0),(-.33,h+.12),(-D+.33,h+.12)]
        p=chapa(pf,.17,'tijoloe'); p.rotation_euler=(0,0,-math.pi/2); p.location=(s*(a-.085),0,0)
    if topo!='empena': empilha(-a+.05,zr+.2,n=R.choice((4,5,6)))
    else: empilha(-a+.5,h+1.0,y=D*.6,n=3)
    # a frente
    [buxo((xp+s*.98,-.42,0),.25,.5 if frente=='loja' else 0) for s in ((-1,1) if xp+1.2<a else (-1,))]; glicinia(-a+.35,a-.25,3.15,random.Random(5)) if sem==3 else None
    porta_l(xp,cor if frente!='loja' else (tl or 'pretof'),num)
    caixa(w-.4,D-.7,.05,(0,D/2,.03),'laje',0,des=(0,0)); plano([(-a+.17,D-.36,.05),(a-.17,D-.36,.05),(a-.17,D-.36,3.6),(-a+.17,D-.36,3.6)],'reboco',lambda c:(c.x,c.z))
    if frente=='loja': vitrine(xs0,xs1,3.35,cor,4 if xs1-xs0>4.6 else 3,px,sem,toldo_); oficina(w,D,3.65,sem,430); cesta(xs1+.12,2.15,-.42,('coral','rosaf','amarela')[sem%3])
    else: quarto(w,.05,3.65,260,sem); grade(-a+.25,a-1.95); abajur(-a+1.25,.75,.98,60); luz.ponto((-a+2.0,1.0,2.7),170,'#ffbd78',.15); [tufo((-a+.55+i*.62,-.48,.12),.33,.24,.34,('rosaf','brancaf','roxa')[sem%3],.07,2600) for i in range(int((w-2.4)/.62))]
#    largura parede    topo       cor        frente andares janelas número porta     toldo
NORTE=((7.6,'tijolo','parapeito','verdel','loja',3,3,'1','vermelho','verdel'),(5.4,'rosa','mansarda','marinho','casa',2,2,'3',None,None),(7.8,'tijoloa','empena','marinho','loja',2,3,'5','mostarda',None),(5.2,'estuque','telhado','vermelho','casa',2,2,'7',None,None),
 (7.4,'tijoloe','mansarda','vinho','loja',2,3,'9','turquesa','vinho'),(5.4,'azulc','parapeito','mostarda','casa',2,2,'11',None,None),(7.2,'tijolo','empena','pretof','loja',2,3,'13','lilas',None))
SUL_A=((5.4,'estuque','mansarda','turquesa','casa',2,2,'8',None,None),(7.6,'tijoloa','parapeito','vinho','loja',3,3,'6','verdel','vinho'))
SUL_B=((7.4,'tijolo','mansarda','turquesa','loja',2,3,'4','vermelho','turquesa'),(5.4,'rosa','telhado','verdel','casa',2,2,'2',None,None),(7.4,'tijoloe','empena','verdel','loja',2,3,'12','mostarda',None))
PRINC=[]                                                          # centro de cada casa com oficina, pra marcar na planta
def fileira(L,x,s,sem):
    for i,(w,mt,tp,cor,fr,an,ja,num,pt,tl) in enumerate(L):
        O=pega(casa_l,w,mt,tp,cor,fr,an,ja,num,pt,tl,sem+i,(1,0) if (sem+i) in (3,9) else None,i%2,'rubro' if mt in('tijolo','tijoloa','tijoloe') else 'branco')
        grupo([o for o in O if o.parent is None],(x+w/2,YC+s*(LR+CAL+.09),ZV+.16),0 if s>0 else math.pi); x+=w
    return x
def flamula(a,b,n=22,folga=.6):
    a,b=V(a),V(b); f=lambda t:a.lerp(b,t)-V((0,0,folga*4*t*(1-t))); tubo([f(i/24) for i in range(25)],.004,'listra',5); d=(b-a).normalized(); C=('vermelho','listra','marinho','mostarda','turquesa'); G_={c:([],[]) for c in C}
    for i in range(n): p=f((i+.5)/n); c=C[i%5]; P_,F_=G_[c]; k=len(P_); o=V((-d.y,d.x,0))*R.gauss(0,.09); P_+=[p-d*.12,p+d*.12,p+V((0,0,-.3))+o]; F_.append((k,k+1,k+2))
    for c,(P_,F_) in G_.items(): fora._malha('flam',[tuple(q) for q in P_],F_,[mat(c)])
def cabine(p,rz=0):
    """a cabine de telefone: é onde a vila mostra as chamadas"""
    v='vermelho'; O=[caixa(.94,.94,.16,(0,0,.08),v,.01),caixa(.9,.9,.1,(0,0,2.08),v,.008),caixa(.98,.98,.3,(0,0,2.27),v,.02),caixa(1.04,1.04,.05,(0,0,2.44),v,.015),caixa(.7,.7,.05,(0,0,2.03),luzidio('claroc','#ffe0b0',5),.0),caixa(.78,.05,1.1,(0,.36,1.35),'pretof',.01),caixa(.26,.16,.42,(0,.28,1.35),'chumbo',.02)]
    for sx in (-1,1):
        for sy in (-1,1): O.append(caixa(.1,.1,2.3,(sx*.42,sy*.42,1.15),v,.012))
    for k in range(4):
        r=k*math.pi/2; L=[caixa(.76,.04,.28,(0,-.43,.3),v,.006),caixa(.66,.012,.17,(0,-.478,2.27),luzidio('claroc','#ffe0b0',5),.002),escreve('TELEFONE',(0,-.486,2.265),.115,'pretof','Oswald.ttf')]+[caixa(.02 if i in(1,3) else .03,.03,1.6,(x,-.43,1.24),v,0) for i,x in ((0,-.36),(1,-.25),(3,.25),(4,.36))]+[caixa(.74,.03,.018,(0,-.43,.44+1.6*j/8),v,0) for j in range(9)]+[caixa(.74,.004,1.6,(0,-.425,1.24),vidro(),0)]; O.append(grupo(L,(0,0,0),r))
    O.append(torno([(.62,0),(.6,.06),(.45,.15),(.25,.2),(0,.22)],(0,0,2.46),v,4,(0,0,math.pi/4))); O.append(luz.ponto((0,-.05,1.95),26,'#ffdca8',.08)); grupo([o for o in O if o.parent is None],p,rz)
def correio(p,rz=0):
    """a caixa de correio vermelha: as mensagens"""
    O=[torno([(0,0),(.25,0),(.25,.16),(.22,.18)],(0,0,0),'pretof',36),torno([(.22,.17),(.215,.2),(.215,1.28),(.25,1.31),(.255,1.38),(.235,1.42),(.16,1.49),(0,1.52)],(0,0,0),'vermelho',40),caixa(.24,.03,.035,(0,-.21,1.17),'pretof',.004),caixa(.28,.02,.015,(0,-.222,1.2),'vermelho',.004),caixa(.17,.012,.2,(0,-.214,.92),'listra',.003),caixa(.3,.02,.5,(0,-.205,.72),'vermelho',.01)]; grupo(O,p,rz)
def ponteiro(o,q): o['din']='hora' if q else 'minuto'; return o                     # no ao vivo ele anda: a página desenha os ponteiros na hora de verdade
def relogio(p,rz,h=17,m=40):
    """o relógio da rua, no braço de ferro, com as duas faces acesas"""
    O=[torno([(0,-.1),(.4,-.1),(.44,-.07),(.44,.07),(.4,.1),(0,.1)],(0,0,0),'pretof',48,(math.pi/2,0,0)),tubo([(0,.02,.44),(0,.02,.62)],.03,'pretof'),tubo([(0,0,.62),(0,1.0,.62)],.028,'pretof'),tubo([(0,1.0,.1),(0,.5,.35),(0,.1,.62)],.018,'pretof',10,4)]
    for s in (0,1): F=[torno([(0,0),(.37,0),(.37,.006),(0,.006)],(0,-.1,0),luzidio('face','#ffe9c4',3.2),48,(math.pi/2,0,0))]+[caixa(.012 if k%3 else .024,.006,.05 if k%3 else .075,(.31*math.sin(math.tau*k/12),-.112,.31*math.cos(math.tau*k/12)),'pretof',0,(0,math.tau*k/12,0)) for k in range(12)]+[ponteiro(caixa(.03 if q else .018,.006,L,(L/2*math.sin(a),-.118,L/2*math.cos(a)),'pretof',0,(0,a,0)),q) for q,L,a in ((1,.19,math.tau*(h%12+m/60)/12),(0,.28,math.tau*m/60))]; O.append(grupo(F,(0,0,0),s*math.pi))
    O.append(luz.ponto((0,-.6,0),7,'#ffe2b4',.2)); O.append(luz.ponto((0,.6,0),7,'#ffe2b4',.2)); grupo(O,p,rz)
def norte(): fileira(NORTE,-97.6,1,0)
def sul(): fileira(SUL_A,-93.8,-1,7); fileira(SUL_B,JAR[1]+.2,-1,9)
def cabeceira(): grupo([o for o in pega(galpao) if o.parent is None],(-104,YC,ZV+.1),math.pi/2)
def enfeita():
    n,s=YC+LR+CAL+.09,YC-LR-CAL-.09; z=ZV+.16
    for x,h in ((-92.0,5.9),(-84.6,5.7),(-70.0,5.6),(-62.4,5.6),(-54.6,5.6)): varal((x,s,ZV+h),(x+R.uniform(1.0,2.2),n,ZV+h+.3),17)
    for x,h in ((-95.4,6.7),(-88.2,6.4),(-66.6,6.4),(-58.6,6.5)): flamula((x+1.4,s,ZV+h),(x,n,ZV+h+.1))
    for x,y in ((-98.0,YC+LR+.4),(-88.0,YC-LR-.4),(-78.4,YC+LR+.4),(-69.6,YC-LR-.4),(-59.2,YC+LR+.4),(-50.4,YC-LR-.4)): poste(x,y)
    cabine((-81.6,s+.75,z),math.pi); correio((-82.7,s+.55,z),math.pi); relogio((-84.55,n-1.05,ZV+4.35),0)
    # o jardim que abre pro lago: grade, árvore, bancos
    O=pega(grade,-4.4,-1.1,0,1.05)+pega(grade,1.1,4.6,0,1.05); grupo([o for o in O if o.parent is None],((JAR[0]+JAR[1])/2,s-.1,ZV+.1)); cx=(JAR[0]+JAR[1])/2
    for t in (-1,1): caixa(.4,.4,1.5,(cx+t*1.1,s-.1,ZV+.8),'tijoloe',.01); caixa(.5,.5,.1,(cx+t*1.1,s-.1,ZV+1.58),'seixo',.02); torno([(0,0),(.1,0),(.17,.12),(.17,.2),(.1,.32),(0,.36)],(cx+t*1.1,s-.1,ZV+1.63),'seixo',24)
    obj('island_tree_02',(JAR[0]+1.6,s-5.2,ZV),2.6,s=1.35); obj('island_tree_02',(JAR[1]-1.5,s-8.4,ZV),.4,s=1.15); obj('painted_wooden_bench',(cx+1.9,s-3.4,ZV),.25); obj('painted_wooden_bench',(cx-.6,s-6.4,ZV),math.pi); caixa(1.7,11,.05,(cx,s-5.6,ZV+.0),'laje',.01,des=(0,0))
    for t in (-1,1): [tufo((cx+t*1.2,s-1.0-k*.6,ZV+.08),.34,.36,.3,('roxa','brancaf','rosaf')[k%3],.12,1700) for k in range(14)]
    for t,k in ((-1,.3),(1,.3),(-1,5.2),(1,5.2),(-1,10.4),(1,10.4)): y=s-.6-k; cil(.05,1.05,(cx+t*1.75,y,ZV),'preto',12); obj('wooden_lantern_01',(cx+t*1.75,y,ZV+1.05),.4,s=1.0); luz.ponto((cx+t*1.55,y+.1,ZV+1.4),20,'#ffc07a',.05)
    poste(cx-2.7,s-3.4,0,150); poste(cx+2.7,s-8.6,0,150)
    for k in (2.6,6.4,10.2): varal((JAR[0]+.3,s-k,ZV+4.0),(JAR[1]-.3,s-k-.6,ZV+4.0),15,.45)
    # calçada viva: mesas, caixas de flor, barris, a carrocinha
    for x,y,r in ((-91.4,n-.72,0),(-94.6,n-.72,0),(-64.6,n-.72,0),(-86.0,s+.7,0)): obj('outdoor_table_chair_set_01',(x,y,z),math.pi/2+r,s=.9); obj('vintage_oil_lamp',(x,y,z+.67),0,s=.8) if os.path.isdir(AQUI+'/pm/vintage_oil_lamp') else None
    for x,y in ((-81.9,n-.35),(-80.2,n-.35),(-67.9,s+.35),(-66.2,s+.35),(-54.4,n-.4),(-53.0,s+.4)): obj('planter_box_03',(x,y,z),0); [tufo((x+dx,y,z+.84),.2,.2,.19,('coral','amarela','rosaf')[int(abs(x*3))%3],.18,1300,.1) for dx in (-.28,0,.28)]
    obj('CoffeeCart_01',(-74.4,n-1.05,z),0); luz.ponto((-74.4,n-1.5,z+1.9),22,'#ffbf7a',.08); obj('wine_barrel_01',(-96.9,n-.5,z),0); obj('wine_barrel_01',(-52.0,n-.5,z),1); obj('wooden_crate_02',(-83.4,n-.45,z),.2); obj('wooden_crate_02',(-83.4,n-.45,z+.3),.5,s=.9)
    for s_ in (-1,1): y=YC+s_*3.9; caixa(.62,.62,2.35,(-46.7,y,ZV+1.1),'pedrav',.03,des=(Q.random(),0)); caixa(.78,.78,.12,(-46.7,y,ZV+2.33),'meiofio',.03); obj('wooden_lantern_01',(-46.7,y,ZV+2.39),.3,s=1.1); luz.ponto((-46.7,y,ZV+2.66),30,'#ffc07a',.05); muro((-46.7,y+s_*.5,ZV),(-46.7,y+s_*9,ZV),.8)
    k=0; falta=2.0                                                # um lampião a cada quatro metros da trilha, um lado de cada vez
    for (a,b),(c,d) in zip(TR,TR[1:]):
        L=math.hypot(c-a,d-b); u=falta
        while u<L and a+(c-a)*u/L<-7: q=(-1)**k*1.25; x,y=a+(c-a)*u/L-(d-b)/L*q,b+(d-b)*u/L+(c-a)/L*q; e=alt(x,y); casa.tora((x,y,e-.3),(x,y,e+.72),.07,'toraf',12); obj('wooden_lantern_01',(x,y,e+.72),k,s=.95); luz.ponto((x,y,e+1.35),70,'#ffc07a',.06); torno([(0,-.07),(.055,-.04),(.06,.02),(.03,.08),(0,.1)],(x,y,e+.95),luzidio('lamp3','#ffc583',45),14); k+=1; u+=4.2
        falta=u-L
