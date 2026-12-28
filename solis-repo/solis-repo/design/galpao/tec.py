"""A área de tecnologia do galpão: a estação dele, o servidor, a impressora 3D e a bancada de robótica. Tudo por código, na frente pra -y."""
from nucleo import *; import itertools,luz,pecas as P,moveis as F
from nucleo import _obj
G=math.radians; D=-math.pi/2
CAT.update({'grafite':(None,1,'#17181a',.42,.1,.05,{}),'grafitef':(None,1,'#0b0b0c',.62,0,0,{}),'alu':(None,1,'#b9bcc0',.32,1,.04,{}),'alue':(None,1,'#3b3e43',.38,1,.04,{}),'tecla':(None,1,'#24262a',.55,0,.03,{}),'teclac':(None,1,'#cfc8b8',.55,0,.03,{}),'teclaa':(None,1,'#e08a2c',.5,0,0,{}),'borracha':(None,1,'#0e0e0f',.8,0,0,{}),'ambar':(None,1,'#e08a2c',.42,0,.03,{}),'pcb':(None,1,'#0f2a22',.45,0,.0,{}),'ouro':(None,1,'#c9993f',.25,1,0,{}),'brancop':(None,1,'#d6d3cb',.38,0,.03,{}),'feltro':(None,1,'#2a2b2e',.98,0,0,{}),'telat':(None,1,'#1b1c1e',.9,0,0,{}),'liquido':(None,1,'#ff9a2e',.05,0,0,{})})
def led(cor,f=8): return luzidio('led'+cor,cor,f)
def fosco():
    """vidro de gabinete, levemente fumê"""
    if 'fume' in MATS: return MATS['fume']
    m=bpy.data.materials.new('fume'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; n.clear(); o=n.new('ShaderNodeOutputMaterial'); t=n.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value=(.72,.74,.76,1); g=n.new('ShaderNodeBsdfAnisotropic'); g.inputs['Roughness'].default_value=.02; f=n.new('ShaderNodeFresnel'); f.inputs[0].default_value=1.45; x=n.new('ShaderNodeMixShader'); l.new(f.outputs[0],x.inputs[0]); l.new(t.outputs[0],x.inputs[1]); l.new(g.outputs[0],x.inputs[2]); l.new(x.outputs[0],o.inputs[0]); MATS['fume']=m; return m
def lcd(nome,f=1.7): return P.foto('t_'+nome,f't_{nome}.png',emite=f)
def curva(w,h,r,nome,f=1.7,n=28):
    """monitor ultralargo curvo: tela, moldura fina, costas e base"""
    ob=[]; a=w/r
    def folha(dx,dz,y,m,frente=True,uvs=False):
        bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); g=[[bm.verts.new(((r+0)*math.sin(t),y+r-(r)*math.cos(t)-0,z)) for t in [(-.5+i/n)*(a+2*dx/r) for i in range(n+1)]] for z in (-h/2-dz,h/2+dz)]
        for v in [v for l in g for v in l]: v.co.y=-(v.co.y-y)+y                 # as pontas vêm pra frente
        for i in range(n):
            fc=bm.faces.new((g[0][i],g[0][i+1],g[1][i+1],g[1][i])); 
            for lp,(p,q) in zip(fc.loops,((i,0),(i+1,0),(i+1,1),(i,1))): lp[uv].uv=(p/n,q)
        bm.normal_update()
        if not frente: bmesh.ops.reverse_faces(bm,faces=bm.faces)
        return _obj('curva',bm,m,True,80)
    ob.append(folha(0,0,-.0138,lcd(nome,f))); 
    bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); an=[]                       # corpo: seção da moldura varrida pela curva
    for i in range(n+1):
        t=(-.5+i/n)*(a+.018/r); e=[]; k=1-abs(i/n*2-1)**6
        for d,z in ((-.0125,-h/2-.010),(-.0125,h/2+.008),(.012,h/2+.008),(.012+.030*k,h/4),(.012+.034*k,-h/4),(.012,-h/2-.010)): R=r+d; e.append(bm.verts.new((R*math.sin(t),-(r-R*math.cos(t)) if 0 else R*math.cos(t)-r,z)))
        an.append(e)
    for i in range(n):
        for j in range(6): bm.faces.new((an[i][j],an[i+1][j],an[i+1][(j+1)%6],an[i][(j+1)%6]))
    bm.faces.new(an[0]); bm.faces.new(an[-1][::-1]); bm.normal_update(); bmesh.ops.recalc_face_normals(bm,faces=bm.faces); ob.append(_obj('corpo',bm,'grafite',True,40)); return ob
def plana(w,h,nome,f=1.6,m='grafite'):
    ob=[caixa(w+.014,.010,h+.018,(0,.004,-.002),m,.003),caixa(w*.86,.028,h*.72,(0,.020,0),m,.012,seg=3),P.quadro(w,h,(0,-.0016,.0),lcd(nome,f)),caixa(.10,.03,.10,(0,.045,0),'alue',.004)]; return ob
def braco2(a,b,c,m='alue'):
    """braço articulado de monitor: coluna, dois elos e a cabeça"""
    ob=[cil(.030,.03,a,'grafite',24),cil(.017,b[2]-a[2]+.04,a,m,20)]
    for p,q in ((b,((b[0]+c[0])/2,(b[1]+c[1])/2+.06,b[2])),(((b[0]+c[0])/2,(b[1]+c[1])/2+.06,b[2]),c)): ob+= [viga(p,q,.036,.030,m,.008)]+[cil(.024,.05,(v[0],v[1],v[2]-.025),'grafite',20) for v in (p,q)]
    return ob
def teclado(p,rz=0):
    ob=[caixa(.330,.128,.018,(0,0,.012),'alue',.005),caixa(.318,.116,.006,(0,0,.022),'grafitef',.002)]; u=.0205; L=[[1]*13+[2],[1.5]+[1]*12+[1.5],[1.75]+[1]*11+[2.25],[2.25]+[1]*10+[1.75,1],[1.25,1.25,1.25,6.25,1,1,1,1,1]]; q=random.Random(2)
    for j,l in enumerate([[1]*15]+L):
        x=-.1537; y=.047-j*u*.93
        for i,w in enumerate(l):
            m='teclaa' if (j,i) in ((0,0),(3,len(l)-1)) else 'teclac' if (w>1 and w<6) or j==0 else 'tecla'; bm=bmesh.new(); bmesh.ops.create_cube(bm,size=1)
            for v in bm.verts: k=.80 if v.co.z>0 else 1; v.co=V((v.co.x*(w*u-.0022)*(1-(1-k)*.0188/(w*u)),v.co.y*(u*.93-.0016)*k,v.co.z*.0085))
            bmesh.ops.bevel(bm,geom=bm.edges[:],offset=.0011,segments=2,affect='EDGES'); bm.normal_update(); bm.loops.layers.uv.new('UV'); o=_obj('tecla',bm,m,True,40); o.location=(x+w*u/2,y,.0295+.0011*(3-j)*(.5)); ob.append(o); x+=w*u
    ob.append(caixa(.324,.122,.0015,(0,0,.0245),led('#ffb35a',.9),0)); ob.append(torno([(0,0),(.009,0),(.010,.002),(.010,.012),(.0085,.014),(0,.014)],(.150,.054,.024),'alu',28)); return grupo(ob,p,rz)
def rato(p,rz):
    bm=bmesh.new(); bmesh.ops.create_uvsphere(bm,u_segments=28,v_segments=16,radius=1); 
    for v in bm.verts: z=max(v.co.z,-.18); v.co=V((v.co.x*.032*(1-.10*(1-abs(v.co.y))),v.co.y*.060,z*.036*(1-.22*v.co.y)))
    bm.loops.layers.uv.verify(); bm.normal_update(); a=_obj('rato',bm,'brancop',True,80); a.location=(0,0,.0072); return grupo([a,caixa(.0012,.055,.03,(0,.032,.026),'grafitef',.0004),torno([(0,-.004),(.009,-.004),(.0098,0),(.009,.004),(0,.004)],(0,.033,.030),'borracha',20,(0,math.pi/2,0)),caixa(.002,.02,.006,(-.0312,.004,.018),'alue',.0008)],p,rz)
def fone(p,rz):
    """fone de ouvido no suporte"""
    ob=[torno([(0,0),(.065,0),(.067,.004),(.062,.012),(.012,.016),(.0085,.03),(.0085,.255),(0,.257)],(0,0,0),'alue',36),torno([(0,-.045),(.022,-.045),(.022,.045),(0,.045)],(0,0,.258),'nogueira',24,(math.pi/2,0,0))]
    ob.append(tubo([(.086*math.sin(t),0,.196+.102*math.cos(t)) for t in [(-1.75+3.5*i/28) for i in range(29)]],.0052,'alue',10)); ob.append(tubo([(.080*math.sin(t),0,.196+.094*math.cos(t)) for t in [(-1.0+2*i/20) for i in range(21)]],.011,'couroe',10))
    for s in (-1,1): ob+= [torno([(0,0),(.036,0),(.041,.006),(.041,.018),(.034,.026),(0,.028)],(s*.083,0,.165),'grafite',36,(0,s*math.pi/2,0)),torno([(.016,0),(.038,.002),(.042,.012),(.037,.022),(.018,.024)],(s*.083,0,.165),'couroe',36,(0,-s*math.pi/2,0)),torno([(0,0),(.018,0),(.018,.002),(0,.002)],(s*.111,0,.165),'ambar',28,(0,s*math.pi/2,0))]
    return grupo(ob,p,rz)
def mic(p,a,rz=0):
    """microfone de voz no braço articulado: é por ele que o Solis escuta"""
    p,a=V(p),V(a); m=p.lerp(a,.35)+V((0,0,.46)); ob=[cil(.026,.05,p-V((0,0,.02)),'grafite',24)]; dv=(a-p).normalized().cross(V((0,0,1))).normalized()*.011
    for s in (-1,1): ob+= [tubo([p+V((0,0,.03))+dv*s,m+dv*s],.0052,'grafite',8),tubo([m+dv*s,a+V((0,0,.13))+dv*s],.0052,'grafite',8)]
    for q in (p+V((0,0,.035)),m,a+V((0,0,.13))): ob.append(torno([(0,-.018),(.015,-.016),(.015,.016),(0,.018)],q,'alue',18,(math.pi/2,0,math.atan2(dv.y,dv.x)+math.pi/2)))
    ob.append(tubo([p+V((0,0,.05)),m+V((0,0,.012)),a+V((0,0,.15)),a+V((0,.02,.10))],.0028,'borracha',8,8))
    c=[torno([(0,-.082),(.022,-.082),(.026,-.078),(.026,.02),(.029,.024),(.029,.030),(.026,.034),(.026,.068),(.018,.082),(0,.086)],(0,0,0),'grafite',40)]+[torno([(.0268,z),(.0275,z+.0012),(.0268,z+.0024)],(0,0,0),'alu',36) for z in [.037+.0052*k for k in range(6)]]+[torno([(.0265,-.02),(.0268,-.016),(.0265,-.012)],(0,0,0),led('#7dffb0',6),36)]
    g=grupo(c,a,rot=(G(78),0,G(18))); ob.append(g)
    for r in (.046,): ob.append(tubo([(a.x+r*math.cos(t),a.y+.03*math.sin(t)*.4,a.z+r*math.sin(t)+.0) for t in [i/28*math.tau for i in range(28)]],.0028,'alue',8,fecha=True))
    return grupo(ob,(0,0,0),rz)
def caixa_som(p,rz):
    w,h,d=.165,.268,.21; ob=[caixa(w,d,h,(0,0,h/2),'grafite',.007),caixa(w-.012,.004,h-.012,(0,-d/2-.001,h/2),'grafitef',.004)]
    ob.append(torno([(0,.010),(.018,.012),(.022,.004),(.052,.016),(.057,.021),(.063,.021),(.066,.012),(.066,0)],(0,-d/2,.094),'ambar' if 0 else 'couro',48,(math.pi/2,0,0))); ob.append(torno([(.057,.0185),(.0605,.0235),(.064,.0185)],(0,-d/2-.001,.094),'borracha',48,(math.pi/2,0,0))); ob.append(torno([(0,.012),(.010,.010),(.013,.003),(.027,.010),(.030,.010),(.030,0)],(0,-d/2-.001,.208),'alu',36,(math.pi/2,0,0)))
    for x in (-.045,.045): ob.append(torno([(0,0),(.007,0),(.0075,.008),(0,.009)],(x,-d/2-.002,.024),'alu',18,(math.pi/2,0,0)))
    ob.append(torno([(0,0),(.002,0),(.002,.001),(0,.001)],(0,-d/2-.003,.024),led('#ffb35a',12),10,(math.pi/2,0,0))); ob.append(caixa(w+.02,d+.02,.03,(0,0,-.015),'feltro',.006)); return grupo(ob,(p[0],p[1],p[2]+.03),rz)
VT=itertools.count()
def ventoinha(r,m='grafite',giro=0,luzd=None,gira=False):
    """aro quadrado, cubo e nove pás curvas"""
    ob=[]; s=r*2+.008
    for a in range(4): t=a*math.pi/2; ob.append(caixa(s,.025,.006,(math.sin(t)*(s/2-.003),0,math.cos(t)*(s/2-.003)),m,.0015,(0,t,0)))
    ob.append(torno([(r+.0,-.012),(r+.003,-.012),(r+.003,.012),(r+.0,.012)],(0,0,0),m,40,(math.pi/2,0,0))); ob.append(torno([(0,-.013),(r*.30,-.012),(r*.33,-.008),(r*.33,.010),(0,.010)],(0,0,0),m,32,(math.pi/2,0,0))); ob.append(torno([(0,0),(r*.18,0),(r*.18,.001),(0,.001)],(0,-.0125,0),'ambar',24,(math.pi/2,0,0)))
    bm=bmesh.new(); bm.loops.layers.uv.new('UV')
    for k in range(9):
        t0=k*math.tau/9+giro; pr=[]
        for i in range(6):
            u=i/5; R_=r*(.32+.64*u); t=t0+.35*u; e=.30+.10*u; pr.append([bm.verts.new((R_*math.cos(t+e*v),.009*v*1.0*(1-.3*u),R_*math.sin(t+e*v))) for v in (-1,-.33,.33,1)])
        for i in range(5):
            for j in range(3): bm.faces.new((pr[i][j],pr[i][j+1],pr[i+1][j+1],pr[i+1][j]))
    bm.normal_update(); b=_obj('pas',bm,'grafitef',True,80); b['din']=f'vent{next(VT)}' if gira else ''; ob.append(b)
    if luzd: ob.append(torno([(r-.003,-.0135),(r+.002,-.0135),(r+.002,-.012),(r-.003,-.012)],(0,0,0),luzd,48,(math.pi/2,0,0)))
    for x in (-1,1):
        for z in (-1,1): ob.append(cil(.0032,.002,(x*(s/2-.009),-.0135,z*(s/2-.009)),'alu',10,.0006,(math.pi/2,0,0)))
    return ob
def torre(p,rz):
    """o computador, aberto no vidro: placa de vídeo em pé, água âmbar nos canos rígidos, três ventoinhas embaixo e três do lado"""
    w,d,h=.50,.27,.50; ob=[]; ad=ob.append; z0=.02
    for x in (-w/2+.02,w/2-.02):
        for y in (-d/2+.03,d/2-.03): ad(cil(.016,.02,(x,y,0),'borracha',18))
    ad(caixa(w,d,.014,(0,0,z0+.007),'grafite',.004)); ad(caixa(w,d,.014,(0,0,z0+h),'grafite',.004)); ad(caixa(w,.006,h,(0,d/2-.003,z0+h/2),'grafite',.002)); ad(caixa(.010,d,h,(w/2-.005,0,z0+h/2),'grafite',.003))
    for x,y in ((-w/2+.006,-d/2+.006),(w/2-.006,-d/2+.006),(-w/2+.006,d/2-.006)): ad(caixa(.012,.012,h,(x,y,z0+h/2),'alue',.002))
    ad(caixa(w-.02,.004,h-.02,(0,-d/2+.003,z0+h/2),fosco(),.0005)); ad(caixa(.004,d-.02,h-.02,(-w/2+.003,0,z0+h/2),fosco(),.0005))
    # placa-mãe
    yb=d/2-.016; mx,mz=-.045,z0+.27; ad(caixa(.244,.003,.305,(mx,yb,mz),'pcb',.001)); ad(caixa(.06,.02,.12,(mx-.092,yb-.012,mz+.075),'alue',.005)); ad(caixa(.12,.02,.045,(mx-.03,yb-.012,mz+.126),'alue',.005)); q=random.Random(3)
    for k in range(4): ad(caixa(.006,.036,.133,(mx+.045+.0125*k,yb-.02,mz+.055),'grafite',.0012)); ad(caixa(.0062,.005,.131,(mx+.045+.0125*k,yb-.040,mz+.055),led('#ffb35a',7),.001))
    for z in (-.02,-.062,-.104): ad(caixa(.19,.010,.030,(mx-.015,yb-.007,mz+z),'alue' if z!=-.062 else 'grafite',.003))
    for k in range(70): s=q.uniform(.0025,.007); ad(caixa(s,.004*q.uniform(.6,2),s*q.uniform(.6,1.8),(mx+q.uniform(-.115,.115),yb-.003,mz+q.uniform(-.145,.145)),q.choice(('grafitef','grafitef','ouro','alu')),0))
    ad(torno([(0,0),(.036,0),(.038,.003),(.038,.014),(.034,.018),(0,.018)],(mx-.018,yb-.004,mz+.06),'alu',48,(math.pi/2,0,0))); ad(torno([(0,0),(.028,0),(.028,.002),(0,.002)],(mx-.018,yb-.022,mz+.06),'liquido',40,(math.pi/2,0,0)))
    # placa de vídeo, em pé, de frente pro vidro
    gx,gz=-.055,z0+.115; ad(caixa(.325,.052,.132,(gx,-.030,gz),'grafite',.008)); ad(caixa(.33,.004,.136,(gx,-.001,gz),'alue',.001)); ad(caixa(.10,.0015,.010,(gx+.085,-.0567,gz+.055),led('#ffb35a',5),0))
    for k in (-1,0,1): ad(grupo(ventoinha(.044,'grafite',k,gira=True),(gx+k*.103,-.052,gz)))
    for k in range(30): ad(caixa(.0006,.044,.118,(gx-.155+.0107*k,-.026,gz),'alu',0))
    # ventoinhas do lado e embaixo, radiador, reservatório
    for k in range(3): ad(grupo(ventoinha(.060,'grafite',k*.7,led('#ffb35a',3.2),True),(w/2-.045,-.005,z0+.085+k*.1365+.05),D)); 
    ad(caixa(.028,.13,.41,(w/2-.022,-.005,z0+.27),'grafitef',.004)); 
    ad(torno([(0,0),(.030,0),(.030,.012),(.026,.014),(.026,.150),(.030,.152),(.030,.168),(0,.168)],(.120,-.045,z0+.235),P.foto if 0 else 'vidroagua',40)); ad(torno([(0,.002),(.0245,.002),(.0245,.118),(0,.118)],(.120,-.045,z0+.245),'liquido',36)); 
    for z in (.233,.385): ad(torno([(0,0),(.031,0),(.032,.002),(.032,.016),(.031,.018),(0,.018)],(.120,-.045,z0+z),'alu',40))
    C=lambda pts: (ad(tubo(pts,.0065,'liquido',12,4)),ad(tubo(pts,.0082,fosco(),12,4)))
    C([(mx-.030,yb-.022,mz+.075),(mx-.030,-.01,mz+.075),(mx-.030,-.03,mz+.115),(mx-.030,-.045,mz+.165),(.05,-.045,mz+.168),(.120,-.045,mz+.168),(.120,-.045,z0+.402)]); C([(mx-.004,yb-.022,mz+.045),(mx-.004,.0,mz+.045),(mx-.004,-.02,mz+.01),(mx-.004,-.028,gz+.07)]); C([(.095,-.028,gz+.068),(.120,-.030,gz+.085),(.120,-.045,z0+.236)])
    for k in range(10): ad(tubo([(.075+.0036*k,yb-.004,mz-.08),(.090+.0036*k,yb-.035,mz-.10),(.095+.0034*k,.05,z0+.09),(.098+.0034*k,.05,z0+.02)],.0016,'ambar' if k%3 else 'borracha',6,5))
    for k in range(16): ad(caixa(.004,d*.6,.0006,(-w/2+.06+k*.024,0,z0+h+.0072),'grafitef',0))
    e=grupo(ob,p,rz); l=luz.ponto((0,0,0),7,'#ffc88a',.03); l.parent=e; l.location=(.02,-.02,z0+h-.05); return e
def _vidroagua():
    if 'vidroagua' not in MATS: MATS['vidroagua']=fosco()
def cadeira(p,rz):
    """cadeira de trabalho de tela, com braços e base de cinco pés"""
    ob=[]; ad=ob.append
    for k in range(5):
        a=k*math.tau/5; c,s=math.cos(a),math.sin(a); ad(viga((c*.03,s*.03,.105),(c*.31,s*.31,.072),.045,.030,'alue',.010)); ad(torno([(0,-.012),(.024,-.012),(.028,-.008),(.028,.008),(.024,.012),(0,.012)],(c*.31+.016*s,s*.31-.016*c,.029),'borracha',24,(math.pi/2,0,a))); ad(torno([(0,-.012),(.024,-.012),(.028,-.008),(.028,.008),(.024,.012),(0,.012)],(c*.31-.016*s,s*.31+.016*c,.029),'borracha',24,(math.pi/2,0,a))); ad(cil(.009,.05,(c*.31,s*.31,.03),'alue',12))
    ad(cil(.027,.17,(0,0,.09),'grafite',24)); ad(cil(.016,.16,(0,0,.24),'alu',20)); ad(caixa(.20,.24,.05,(0,.02,.415),'grafite',.012))
    bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); N=14                                                # assento estofado, com a borda da frente caída
    def sup(z0,sinal): return [[bm.verts.new(((i/N-.5)*.50*(1-.10*(j/N)**2),(j/N-.5)*.48,z0+.018*((i/N*2-1)**2)-.035*max(0,.28-j/N)**1.3*4+sinal*0)) for i in range(N+1)] for j in range(N+1)]
    A,B=sup(.505,1),sup(.448,0)
    for j in range(N):
        for i in range(N): bm.faces.new((A[j][i],A[j][i+1],A[j+1][i+1],A[j+1][i])); bm.faces.new((B[j][i],B[j+1][i],B[j+1][i+1],B[j][i+1]))
    bor=lambda S:[S[0][i] for i in range(N)]+[S[j][N] for j in range(N)]+[S[N][i] for i in range(N,0,-1)]+[S[j][0] for j in range(N,0,-1)]
    a,b=bor(A),bor(B); n=len(a); [bm.faces.new((a[(i+1)%n],a[i],b[i],b[(i+1)%n])) for i in range(n)]; bmesh.ops.bevel(bm,geom=[e for e in bm.edges if len(e.link_faces)==2 and e.calc_face_angle(0)>1.0],offset=.016,segments=3,affect='EDGES'); bm.normal_update()
    for f in bm.faces:
        for lp in f.loops: lp[uv].uv=lp.vert.co.xy
    ad(_obj('assento',bm,'telat',True,60))
    # encosto: quadro curvo e a tela
    H=.66; bx=lambda u:.235*(1-.18*abs(u*2-1)**2.4-.10*u); by=lambda u,x:.235+.055*math.sin(u*2.6)-.02+.09*u-.050*(abs(x)/.235)**2; zq=lambda u:.56+H*u
    ps=[(-bx(u/14),by(u/14,-bx(u/14)),zq(u/14)) for u in range(15)]+[(bx(1-u/14),by(1-u/14,bx(1-u/14)),zq(1-u/14)) for u in range(15)]; ad(tubo(ps,.0135,'grafite',12,3,True))
    bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); g=[[bm.verts.new((bx(j/20)*(i/10-1),by(j/20,bx(j/20)*(i/10-1)),zq(j/20))) for i in range(21)] for j in range(21)]
    for j in range(20):
        for i in range(20):
            f=bm.faces.new((g[j][i],g[j][i+1],g[j+1][i+1],g[j+1][i]))
            for lp in f.loops: lp[uv].uv=(lp.vert.co.x,lp.vert.co.z)
    bm.normal_update(); ad(_obj('tela',bm,trama(),True,80)); ad(tubo([(0,.10,.41),(0,.245,.44),(0,.315,.60),(0,.318,.82)],.020,'alue',14,6)); ad(caixa(.30,.022,.05,(0,.292,.80),'grafite',.01)); ad(caixa(.26,.045,.11,(0,.345,1.31),'telat',.022,(-.12,0,0),seg=4)); ad(tubo([(0,.31,1.18),(0,.345,1.27)],.010,'alue',10))
    for s in (-1,1): ad(tubo([(s*.12,.03,.43),(s*.275,.03,.44),(s*.29,.03,.50),(s*.29,.03,.69)],.014,'alue',12,5)); ad(caixa(.075,.25,.026,(s*.285,.0,.703),'borracha',.012,seg=4))
    return grupo(ob,p,rz)
def trama():
    if 'trama' in MATS: return MATS['trama']
    m=bpy.data.materials.new('trama'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; o=n['Material Output']; b.inputs['Base Color'].default_value=(.012,.012,.013,1); b.inputs['Roughness'].default_value=.7; t=n.new('ShaderNodeBsdfTransparent'); x=n.new('ShaderNodeMixShader'); x.inputs[0].default_value=.72; l.new(t.outputs[0],x.inputs[1]); l.new(b.outputs[0],x.inputs[2]); l.new(x.outputs[0],o.inputs[0]); MATS['trama']=m; return m
def estante_srv(p,rz,U=22):
    """o servidor de IA: armário aberto, switch com os cabos penteados, três nós com placa de vídeo, discos, no-break"""
    ob=[]; ad=ob.append; w,d,u=.52,.55,.0445; H=U*u; z0=.07; q=random.Random(4)
    for x in (-w/2,w/2):
        for y in (-d/2,d/2): ad(caixa(.034,.034,H+.06,(x,y,z0+H/2),'grafite',.004))
        ad(caixa(.034,d,.034,(x,0,z0-.02),'grafite',.004)); ad(caixa(.034,d,.034,(x,0,z0+H+.02),'grafite',.004))
        for k in range(U*3): ad(caixa(.007,.002,.007,(x+(-.004 if x>0 else .004),-d/2-.0175,z0+.01+k*u/3),'grafitef',0))
    for y in (-d/2,d/2): ad(caixa(w,.034,.034,(0,y,z0-.02),'grafite',.004)); ad(caixa(w,.034,.034,(0,y,z0+H+.02),'grafite',.004))
    for x in (-w/2,w/2):
        for y in (-d/2+.03,d/2-.03): ad(torno([(0,-.012),(.024,-.012),(.026,0),(.024,.012),(0,.012)],(x,y,.027),'borracha',20,(0,math.pi/2,0)))
    def painel(a,n,m='grafite',prof=.44): z=z0+u*(a+n/2); ad(caixa(w-.040,prof,u*n-.003,(0,-d/2+prof/2-.012,z),m,.002)); [ad(caixa(.020,.004,u*n-.004,(s*(w/2-.004),-d/2-.0195,z),m,.001)) for s in (-1,1)]; return z,-d/2-.0125
    f=lambda x,z,y,cor,s=.0028: ad(caixa(s,.0012,s,(x,y,z),led(cor,14),0))
    z,y=painel(0,3,'grafitef'); ad(caixa(.12,.002,.05,(.10,y-.001,z),led('#123a3e',1.2),.001)); [ad(caixa(.30,.0015,.003,(-.06,y-.001,z-.045+.012*k),'grafite',0)) for k in range(4)]; f(-.19,z+.04,y,'#7dffb0')          # no-break
    for i,a in enumerate((4,8,12)):                                                                         # nós de placa de vídeo
        z,y=painel(a,4,'grafite'); ad(caixa(.42,.003,u*4-.030,(-.012,y-.0015,z),'alue',.002)); 
        for r in range(9):
            for c in range(30): 
                if (r+c)%1==0: ad(caixa(.0085,.0012,.0085,(-.208+.0136*c,y-.0034,z-.060+.0148*r),'grafitef',0))
        for k in range(3): g=grupo(ventoinha(.056,'grafite',k+i),(-.145+.135*k,y+.03,z)); ad(g)
        for k in range(4): f(.222,z+.05-.013*k,y,('#7dffb0','#7dffb0','#ffb35a','#6fd8ff')[k])
        ad(caixa(.014,.004,.10,(.222,y-.002,z-.03),'ambar',.002))
    z,y=painel(16.4,2,'grafitef')                                                                           # discos
    for k in range(8): ad(caixa(.050,.006,.072,(-.205+.0545*k,y-.003,z),'alue',.002)); ad(caixa(.006,.004,.045,(-.223+.0545*k,y-.007,z),'grafite',.001)); f(-.190+.0545*k,z+.028,y-.006,'#6fd8ff' if q.random()<.7 else '#7dffb0')
    z,y=painel(18.7,1); zp,yp=painel(20.2,1,'alue')                                                          # switch e painel de cabos
    for k in range(24):
        x=-.195+.0163*k; ad(caixa(.0125,.003,.0115,(x,y-.001,z-.004),'grafitef',0)); ad(caixa(.0125,.003,.0115,(x,yp-.001,zp),'grafitef',0))
        if q.random()<.85: f(x-.003,z+.0125,y,'#7dffb0',.002); f(x+.003,z+.0125,y,'#ffb35a' if q.random()<.4 else '#7dffb0',.002)
        if k%6!=5: ad(tubo([(x,yp-.002,zp),(x,yp-.032,zp-.004),(x+.004*math.sin(k),yp-.045,(z+zp)/2),(x,y-.032,z-.002),(x,y-.002,z-.004)],.0024,('ambar','ambar','borracha','teclac')[k%4] if k%5 else 'ambar',7,5))
    ad(caixa(w+.04,d+.04,.022,(0,0,z0+H+.05),'tampo',.004)); ad(caixa(w-.06,.006,.006,(0,-d/2+.03,z0+H-.004),led('#ffe2b8',9),0)); e=grupo(ob,p,rz); l=luz.ponto((0,0,0),3,'#ffe0b4',.03); l.parent=e; l.location=(0,-d/2-.10,z0+H+.0); return e
def impressora(p,rz):
    """impressora 3D de quadro fechado, no meio de um anel da esfera do Solis"""
    ob=[]; ad=ob.append; w=.44; h=.50; e=.022
    for x in (-w/2,w/2):
        for y in (-w/2,w/2): ad(caixa(e,e,h,(x,y,h/2+.03),'alue',.002)); ad(cil(.018,.03,(x,y,0),'borracha',18))
    for z in (.04,h+.02):
        for s in (-1,1): ad(caixa(w,e,e,(0,s*w/2,z),'alue',.002)); ad(caixa(e,w,e,(s*w/2,0,z),'alue',.002))
    ad(caixa(w,.004,h-.02,(0,w/2,h/2+.03),'grafite',.001)); ad(caixa(w-.02,w-.02,.004,(0,0,.05),'grafite',0)); [ad(caixa(.004,w-.03,h-.06,(s*w/2,0,h/2+.03),fosco(),0)) for s in (-1,1)]; ad(caixa(w+.02,.030,.085,(0,-w/2-.012,.045),'grafite',.006)); ad(P.quadro(.105,.063,(-.10,-w/2-.0285,.047),lcd('impr',1.8))); ad(torno([(0,0),(.015,0),(.0165,.003),(.0165,.014),(.014,.017),(0,.017)],(.145,-w/2-.027,.047),'ambar',28,(math.pi/2,0,0)))
    bz=.175; ad(caixa(.33,.33,.006,(0,.01,bz),'alu',.002)); ad(caixa(.32,.32,.002,(0,.01,bz+.004),'ouro',.001)); 
    for x in (-.13,.13): ad(cil(.004,h-.06,(x,w/2-.035,.05),'alu',12)); ad(cil(.0095,.022,(x,w/2-.035,bz-.012),'ouro',16))
    ad(cil(.004,h-.06,(0,w/2-.03,.05),'alu',12)); gz=bz+.004+.085+.062; ad(caixa(w-.02,.018,.018,(0,-.02,gz+.03),'alue',.002)); [ad(caixa(.02,w-.03,.012,(s*(w/2-.03),0,gz+.03),'alue',.002)) for s in (-1,1)]
    ad(caixa(.05,.050,.075,(.052,-.045,gz+.022),'grafite',.006)); ad(torno([(0,0),(.0035,.004),(.007,.012),(.007,.02),(0,.02)],(.052,-.045,gz-.036),'ouro',14)); ad(grupo(ventoinha(.017,'ambar'),(.052,-.073,gz+.028)))
    a=P.aro(.075,.022,.006,'ambar',72); a.location=(0,.01,bz+.005+.076); ad(a)
    for k in range(5): t=-.9+k*.45; ad(tubo([(0.076*math.sin(t),.01,bz+.005),(.062*math.sin(t),.01,bz+.012)],.0014,'ambar',6))
    ad(tubo([(.052,-.045,gz+.06),(.03,-.02,h+.13),(-.05,.10,h+.16),(-.12,.20,h+.05)],.002,'teclac',8,8)); g=[torno([(.020,-.032),(.098,-.032),(.1,-.030),(.1,-.028),(.022,-.028),(.022,.028),(.1,.028),(.1,.030),(.098,.032),(.020,.032)],(0,0,0),'grafite',48),torno([(.028,-.027),(.084,-.027),(.084,.027),(.028,.027)],(0,0,0),'ambar',48)]; ad(grupo(g,(.05,.06,h+.045+.1),rot=(0,math.pi/2,G(12)))); 
    ad(caixa(w-.06,.010,.006,(0,-w/2+.02,h+.004),led('#ffe2b8',9),0)); e_=grupo(ob,p,rz); l=luz.ponto((0,0,0),5,'#ffe0b4',.05); l.parent=e_; l.location=(0,-.12,h-.02); return e_
def braco_robo(p,rz):
    """braço robótico de seis eixos, de mesa, segurando uma peça de latão"""
    J=[(0,0,.115),(0,.0,.19),(-.06,-.02,.43),(.17,-.05,.53),(.235,-.063,.525),(.262,-.069,.46)]; ob=[torno([(0,0),(.090,0),(.092,.004),(.092,.020),(.080,.028),(.066,.034),(.062,.10),(0,.10)],(0,0,0),'brancop',56),torno([(.0665,.085),(.068,.089),(.0665,.093)],(0,0,0),led('#ffb35a',5),56),torno([(0,0),(.058,0),(.060,.004),(.060,.075),(.050,.09),(0,.09)],(0,0,.103),'brancop',48)]; ad=ob.append
    for k in range(6): a=k*math.tau/6; ad(cil(.006,.006,(.079*math.cos(a),.079*math.sin(a),.022),'alue',12))
    def elo(a,b,r0,r1):
        a,b=V(a),V(b); d=b-a; n=[]; o=tubo([a,a.lerp(b,.12),a.lerp(b,.5),a.lerp(b,.88),b],lambda t:r0+(r1-r0)*t-.010*math.sin(t*math.pi),'brancop',24); n.append(o); 
        for q,r in ((a,r0),(b,r1)): n.append(torno([(0,-r*1.32),(r*.92,-r*1.30),(r*1.06,-r*1.12),(r*1.06,r*1.12),(r*.92,r*1.30),(0,r*1.32)],q,'grafite',36,(math.pi/2,0,G(-13)))); n.append(torno([(r*1.065,-.004),(r*1.075,0),(r*1.065,.004)],q,'ambar',36,(math.pi/2,0,G(-13))))
        return n
    ob+=elo(J[1],J[2],.044,.037)+elo(J[2],J[3],.034,.028)+elo(J[3],J[4],.025,.022); h=V(J[5]); ad(torno([(0,-.045),(.020,-.045),(.022,-.041),(.022,.03),(.016,.04),(0,.042)],h,'brancop',28)); ad(caixa(.075,.030,.018,h-V((0,0,.054)),'grafite',.004))
    for s in (-1,1): ad(caixa(.010,.018,.052,h+V((s*.020,0,-.086)),'alu',.003)); ad(caixa(.004,.016,.018,h+V((s*.0135,0,-.104)),'borracha',.001))
    ad(torno([(0,-.012),(.011,-.012),(.011,.012),(0,.012)],h+V((0,0,-.105)),'latao',28)); ad(tubo([(-.05,.05,.09),(-.10,.03,.26),(-.105,.0,.42),(.02,-.0,.52),(.14,-.02,.575),(.20,-.04,.56)],.0048,'borracha',10,8)); return grupo(ob,p,rz)
def oscilo(p,rz):
    ob=[caixa(.33,.105,.185,(0,0,.105),'grafite',.010,seg=3),caixa(.318,.004,.172,(0,-.053,.105),'brancop',.004),P.quadro(.205,.122,(-.048,-.0565,.112),lcd('osc',2.0)),caixa(.214,.003,.131,(-.048,-.0545,.112),'grafitef',.002)]
    for i in range(4): ob.append(torno([(0,0),(.0075,0),(.008,.002),(.008,.012),(0,.013)],(-.120+.048*i,-.054,.034),('ambar','pcb','alue','teclac')[i],20,(math.pi/2,0,0)))
    for x,z,r in ((.082,.158,.011),(.122,.158,.011),(.082,.118,.009),(.122,.118,.009),(.102,.078,.014)): ob.append(torno([(0,.012),(r*.9,.012),(r,.010),(r,0)],(x,-.055,z),'grafite',28,(math.pi/2,0,0)))
    for k in range(6): ob.append(caixa(.012,.004,.006,(.076+.018*(k%3),-.056,.050-.012*(k//3)),('teclac','teclaa','teclac')[k%3],.001))
    ob+= [tubo([(-.120,-.066,.034),(-.125,-.12,.03),(-.10,-.20,.006),(.02,-.26,.006),(.10,-.24,.02)],.0024,'borracha',8,8),torno([(0,0),(.004,.01),(.0055,.03),(.005,.10),(0,.102)],(.10,-.24,.02),'ambar',14,(G(70),0,G(-60)))]
    ob.append(tubo([(-.13,.02,.198),(-.12,.02,.225),(.12,.02,.225),(.13,.02,.198)],.007,'grafite',10,5)); return grupo(ob,p,rz)
def solda(p,rz):
    """estação de solda com o ferro no suporte e a esponja de latão"""
    ob=[caixa(.115,.13,.095,(0,0,.05),'grafite',.008),caixa(.105,.003,.085,(0,-.066,.05),'alue',.004),caixa(.062,.003,.026,(-.012,-.0675,.066),led('#ff7a2e',2.2),.001),torno([(0,0),(.013,0),(.014,.002),(.014,.014),(0,.015)],(.03,-.066,.030),'ambar',26,(math.pi/2,0,0))]
    ob+= [torno([(0,0),(.036,0),(.038,.003),(.034,.012),(0,.012)],(.14,-.01,0),'grafite',32),torno([(.012,0),(.019,.0),(.022,.07),(.0205,.07),(.0165,.002)],(.14,.0,.055),'alu',28,(G(-38),0,0)),tubo([(.14,.006,.01),(.14,.02,.05),(.14,.0,.085)],.005,'alu',10,5)]
    ob.append(grupo([torno([(0,-.045),(.0014,-.044),(.0032,-.03),(.0032,.0),(.0075,.004),(.009,.02),(.0085,.10),(.0065,.115),(0,.116)],(0,0,0),'grafite',18),torno([(.0088,.028),(.0104,.032),(.0104,.075),(.0088,.079)],(0,0,0),'ambar',18)],(.14,-.018,.115),rot=(G(38),0,0))); ob.append(tubo([(.14,-.085,.205),(.13,-.12,.18),(.09,-.13,.05),(.05,-.10,.012),(.0,-.075,.02)],.003,'borracha',8,8)); return grupo(ob,p,rz)
def gaveteiro(p,rz,nx=7,nz=6):
    """gavetinhas transparentes de componente"""
    ob=[caixa(nx*.066+.02,.15,nz*.045+.02,(0,0,(nz*.045+.02)/2),'grafite',.004)]; q=random.Random(7)
    for i in range(nx):
        for k in range(nz): x=-nx*.033+.033+i*.066; z=.032+k*.045; ob.append(caixa(.060,.006,.039,(x,-.077,z),fosco(),.002)); ob.append(caixa(.052,.002,.020+.008*q.random(),(x,-.0725,z-.006),q.choice(('ouro','ambar','pcb','teclac','alue','cobre')),.001)); ob.append(caixa(.022,.008,.006,(x,-.083,z+.010),'grafite',.002))
    return grupo(ob,p,rz)
def drone(p,rot):
    ob=[caixa(.12,.17,.045,(0,0,0),'brancop',.016,seg=4),caixa(.07,.09,.02,(0,.01,.030),'ambar',.008,seg=3),torno([(0,0),(.017,.0),(.019,.006),(.019,.022),(0,.024)],(0,-.088,-.012),'grafitef',26,(math.pi/2,0,0)),torno([(0,0),(.010,.0),(.010,.002),(0,.004)],(0,-.112,-.012),'vidroagua',22,(math.pi/2,0,0))]
    for sx in (-1,1):
        for sy in (-1,1):
            a=V((sx*.05,sy*.06,.0)); b=V((sx*.19,sy*.17,.018)); ob.append(viga(a,b,.022,.014,'brancop',.004)); ob.append(torno([(0,-.012),(.016,-.012),(.017,-.008),(.017,.016),(.012,.020),(0,.021)],b,'alue',24)); ob.append(torno([(0,0),(.003,0),(.003,.0012),(0,.0012)],b+V((0,0,-.014)),led('#ffb35a' if sy<0 else '#7dffb0',9),10))
            for s in (0,1): t=.7*sx+sy+s*math.pi; ob.append(viga(b+V((0,0,.024)),b+V((.118*math.cos(t),.118*math.sin(t),.026)),.016,.0018,'grafitef',.0006))
    return grupo(ob,p,rot=rot)
def oculos_vr(p,rz):
    ob=[caixa(.175,.080,.095,(0,-.02,.055),'brancop',.030,seg=5),caixa(.150,.006,.070,(0,-.060,.055),'grafitef',.020,seg=4)]+[torno([(0,0),(.007,0),(.007,.002),(0,.003)],(x,-.0635,.055),'vidroagua',18,(math.pi/2,0,0)) for x in (-.045,0,.045)]; ob.append(tubo([(-.083,.0,.06),(-.092,.09,.066),(-.05,.17,.07),(.05,.17,.07),(.092,.09,.066),(.083,.0,.06)],.009,'telat',10,8)); return grupo(ob,p,rz)
def estacao():
    """a estação dele: tudo de frente pra quem senta"""
    L,Dp,H=2.72,.84,.75; ob=[]; ad=ob.append; z=H; q=random.Random(6)
    for i in range(3): ad(caixa(L,Dp/3-.0015,.045,(0,-Dp/2+Dp/3*(i+.5),H-.0225),'tampo',.006))
    for s in (-1,1):
        ad(caixa(.07,.07,H-.09,(s*(L/2-.22),.06,(H-.09)/2+.03),'grafite',.004)); ad(caixa(.055,.055,.30,(s*(L/2-.22),.06,H-.2),'alue',.003)); ad(caixa(.075,Dp-.10,.032,(s*(L/2-.22),0,.018),'grafite',.006)); ad(caixa(.06,Dp-.16,.03,(s*(L/2-.22),0,H-.06),'grafite',.004))
    ad(caixa(L-.5,.06,.03,(0,.06,H-.06),'grafite',.004)); ad(caixa(1.5,.16,.05,(0,.27,H-.16),'grafitef',.006)); ad(caixa(.09,.022,.018,(.55,-Dp/2+.012,H-.055),'grafite',.004)); ad(caixa(.018,.002,.007,(.545,-Dp/2,H-.055),led('#7fd0d6',4),0))
    # telas
    ad(grupo(curva(1.19,.335,1.15,'ultra'),(0,.20,z+.315))); ad(grupo([torno([(0,0),(.10,0),(.115,.004),(.115,.008),(.02,.016),(0,.016)],(0,0,0),'alue',48),caixa(.05,.025,.30,(0,.02,.15),'alue',.006),caixa(.10,.05,.10,(0,-.0,.31),'grafite',.01)],(0,.285,z)))
    ad(grupo([caixa(.50,.022,.022,(0,0,0),'alue',.010,seg=4),caixa(.44,.012,.004,(0,-.004,-.011),led('#ffe2b8',7),0)],(0,.115,z+.505),rot=(G(-18),0,0)))
    for s,n,r in ((-1,'rede',9),(1,'numeros',-9)): ad(grupo(plana(.600,.3375,n),(s*.325,.215,z+.735),rot=(G(9),0,G(-r)*1))); ad(junta(braco2((s*.325,.37,z),(s*.325,.37,z+.735),(s*.325,.275,z+.735))))
    ad(grupo(plana(.300,.533,'registro'),(-.985,.10,z+.40),G(30))); ad(junta(braco2((-1.06,.33,z),(-1.06,.33,z+.40),(-1.01,.145,z+.40))))
    for x,r in ((-.735,14),(.735,-14)): ad(caixa_som((x,.20,z),G(r)))
    ad(torre((1.075,.14,z),G(-9)))
    # mesa
    ad(caixa(.92,.40,.003,(.03,-.185,z+.0015),'feltro',.001)); ad(teclado((-.06,-.20,z+.003))); ad(rato((.275,-.20,z+.003),G(-8))); ad(fone((.80,-.215,z),G(-28))); ad(mic((-.66,.375,z),(-.335,-.075,z+.300)))
    ad(torno([(0,0),(.036,0),(.040,.006),(.040,.092),(.0365,.095),(.0365,.012),(0,.010)],(-.52,-.17,z),'grafite',40)); ad(tubo([(-.557,-.17,z+.075),(-.590,-.17,z+.070),(-.592,-.17,z+.030),(-.557,-.17,z+.024)],.0052,'grafite',10,5)); ad(torno([(0,0),(.036,0)],(-.52,-.17,z+.080),'cafe',30))
    ad(caixa(.165,.235,.007,(-.86,-.235,z+.0035),'alue',.003,(0,0,G(14)))); ad(grupo([P.quadro(.152,.222,(0,0,0),lcd('sol2',1.0))],(-.86,-.235,z+.0076),rot=(-math.pi/2,0,G(14)))); ad(caixa(.145,.205,.014,(.56,-.27,z+.007),'couroe',.003,(0,0,G(-9)))); ad(tubo([(.58,-.36,z+.020),(.63,-.20,z+.020)],.0042,'alue',10))
    # atrás e em cima: prateleira, fita de luz, coisas dele
    for x in (-1.2,1.2): ad(caixa(.03,.26,.03,(x,.28,1.955),'ferro',.004)); ad(viga((x,.41,1.80),(x,.18,1.95),.02,.02,'ferro',.003))
    ad(caixa(L-.1,.27,.036,(0,.285,1.99),'tampo',.006)); ad(caixa(L-.3,.012,.008,(0,.37,1.968),led('#ffb35a',16),0)); zz=2.008
    ad(gaveteiro((-1.02,.30,zz),0,6,4)); ad(oculos_vr((-.52,.27,zz),G(12))); ad(obj('potted_plant_04',(.95,.29,zz),1,s=.95)); ad(grupo(P.pilha((0,0,0),3,64),(-.20,.29,zz),.2)); ad(caixa(.20,.14,.030,(.18,.29,zz+.015),'grafite',.008)); [ad(tubo([(.11+.07*k,.35,zz+.03),(.11+.07*k,.355,zz+.17)],.0045,'grafite',10)) for k in range(3)]; [ad(caixa(.004,.0012,.004,(.13+.018*k,.2195,zz+.015),led('#7dffb0',12),0)) for k in range(5)]
    c=[torno([(0,0),(.030,0),(.032,.003),(.026,.012),(.008,.016),(.008,.03),(0,.03)],(0,0,0),'brancop',32),torno([(.034*math.cos(math.pi*(k/16-.5)),.034*math.sin(math.pi*(k/16-.5))) for k in range(17)],(0,0,.060),'brancop',36),torno([(0,0),(.018,0),(.020,.003),(.018,.008),(0,.009)],(0,-.026,.060),'grafitef',28,(math.pi/2,0,0)),torno([(0,0),(.009,0),(.007,.002),(0,.003)],(0,-.0345,.060),'vidroagua',20,(math.pi/2,0,0)),torno([(0,0),(.0016,0),(0,.001)],(0,-.0352,.0715),led('#7dffb0',14),8,(math.pi/2,0,0))]; ad(grupo(c,(.50,.24,zz),G(20)))          # a câmera do Solis
    for k in range(9): x=q.uniform(-.7,.9); ad(tubo([(x,.36,z+.05),(x+q.uniform(-.05,.05),.42,z-.05),(x*.8,.30,H-.13),(x*.5+q.uniform(-.2,.2),.27,H-.15)],q.choice((.0028,.0035)),q.choice(('borracha','borracha','ambar')),8,6))
    for k in range(4): ad(tubo([(1.05+.016*k,.30,z+.06),(1.16+.016*k,.40,z-.02),(1.22+.016*k,.40,.30),(1.27+.016*k,.36,.03)],.0042,'borracha',8,6))
    e=grupo(ob,(4.99,10.70,0),D); a=bpy.data.lights.new('fita','AREA'); a.shape='RECTANGLE'; a.size=2.3; a.size_y=.03; a.energy=26; a.color=lin('#ffb35a'); o=bpy.data.objects.new('fita',a); bpy.context.scene.collection.objects.link(o); o.location=(5.36,10.70,1.955); o.rotation_euler=(0,0,math.pi/2)
    cadeira((3.98,10.62,0),G(-90+180+16)+math.pi); return e
def maker():
    """a bancada da impressora, na parede, embaixo do drone"""
    x,y=5.02,8.08; H=.90
    for k in range(3): caixa(.235,1.28,.05,(x-.235+.236*k,y,H-.025),'tampo',.006)
    for sx in (-.30,.30):
        for sy in (-.58,.58): caixa(.05,.05,H-.05,(x+sx,y+sy,(H-.05)/2),'grafite',.004)
        caixa(.05,1.16,.04,(x+sx,y,.22),'grafite',.004)
    caixa(.60,1.20,.03,(x,y,.255),'tampo',.004); impressora((x+.04,y-.24,H),D); gaveteiro((x+.20,y+.40,H),D,5,6); solda((x-.06,y+.30,H),D+.1) if 0 else None
    for k,(c,zz) in enumerate((('ambar',0),('teclac',0),('grafite',0),('pcb',0))): g=[torno([(.020,-.032),(.098,-.032),(.1,-.030),(.1,-.028),(.022,-.028),(.022,.028),(.1,.028),(.1,.030),(.098,.032),(.020,.032)],(0,0,0),'grafite',40),torno([(.028,-.027),(.088-.006*k,-.027),(.088-.006*k,.027),(.028,.027)],(0,0,0),c,40)]; grupo(g,(x-.02,y-.45+.085*k,.37),rot=(math.pi/2,0,0))
    obj('plastic_crate_01',(x,y+.30,.27),D+.1,s=.62); drone((5.40,y+.02,1.98),(G(90),0,D)); [tubo([(5.485,y+dy,2.06),(5.38,y+dy,2.06),(5.37,y+dy,2.09)],.004,'ferro',8,4) for dy in (-.06,.06)]
    for k,(dx,dy) in enumerate(((-.16,.10),(-.20,.18),(-.12,.22))): a=P.aro(.030-.006*k,.012,.004,'ambar',40); a.rotation_euler=(0,0,k); a.location=(x+dx,y+dy,H+.007)
def robotica():
    """a ilha: braço robótico, osciloscópio, solda, a placa aberta"""
    x,y=2.92,10.72; H=.92; L=1.95; z=H
    for k in range(3): caixa(.235,L,.055,(x-.236+.236*k,y,H-.0275),'tampo',.007)
    for sx in (-.28,.28):
        for sy in (-L/2+.10,L/2-.10): caixa(.06,.06,H-.055,(x+sx,y+sy,(H-.055)/2),'grafite',.004)
        caixa(.05,L-.2,.045,(x+sx,y,.20),'grafite',.004)
    caixa(.56,L-.14,.03,(x,y,.238),'tampo',.004); caixa(.004,.92,.012,(x-.348,y+.0,H-.062),led('#ffb35a',5),0) if 0 else None
    braco_robo((x+.02,y-.52,z),G(-60)); oscilo((x+.14,y+.62,z),D+G(10)); solda((x+.18,y+.20,z),D+G(-8)); caixa(.34,.46,.003,(x-.14,y+.12,z+.0015),'feltro',.001); obj('circuit_board',(x-.15,y+.14,z+.003),G(78)); obj('retro_multimeter',(x-.16,y+.56,z),G(-70),s=.0001) if 0 else None
    obj('screwdrivers_02',(x-.20,y-.10,z),G(95)); P.braco((x+.24,y-.02,z),(x-.15,y+.14,z),cor='esmalte',w=34)
    q=random.Random(3)
    for k in range(4): caixa(.030,.022,.010,(x-.10+q.uniform(-.08,.08),y-.24+.05*k,z+.005),q.choice(('ouro','pcb','alue')),.001,(0,0,q.random()*3))
    for k,dy in enumerate((-.62,-.16,.32,.74)): obj(('plastic_crate_01','cardboard_box_01','plastic_crate_01','metal_toolbox')[k],(x,y+dy,.254),D+q.uniform(-.1,.1),s=(.60,.72,.60,.78)[k])
    obj('metal_stool_03',(2.28,10.95,0),.5)
def arq_l(p):
    """régua de luz pendurada em cima da ilha"""
    x,y,z=p; caixa(.05,1.35,.035,(x,y,z),'grafite',.006); caixa(.034,1.30,.004,(x,y,z-.019),led('#ffe2b8',9),0); [tubo([(x,y+dy,z+.02),(x,y+dy,2.60)],.0018,'borracha',6) for dy in (-.6,.6)]
    a=bpy.data.lights.new('regua','AREA'); a.shape='RECTANGLE'; a.size=.05; a.size_y=1.3; a.energy=34; a.color=lin('#ffdcb0'); o=bpy.data.objects.new('regua',a); bpy.context.scene.collection.objects.link(o); o.location=(x,y,z-.03)
def monta():
    _vidroagua(); CAT['cafe']=(None,1,'#1c0e07',.12,0,0,{}); estacao(); maker(); robotica(); estante_srv((5.14,12.98,0),D)
    arq_l((2.92,10.72,2.30))
    luz.mancha((3.98,10.7,2.45),(4.6,10.7,.75),120,'#ffdcb0',95,.05,.7)
