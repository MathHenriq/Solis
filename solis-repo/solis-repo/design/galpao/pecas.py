"""As peças que só existem aqui: o Solis de latão, a bancada, os monitores, o arquivo, a lousa, a estante, os radiadores."""
from nucleo import *; import arq
def foto(nome,arqv,asp=.6,emite=0,uvs=None):
    if nome in MATS: return MATS[nome]
    m=bpy.data.materials.new(nome); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; t=n.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(AQUI+'/tex/'+arqv,check_existing=True); u=n.new('ShaderNodeUVMap'); u.uv_map='UV'; l.new(u.outputs[0],t.inputs[0]); b.inputs['Roughness'].default_value=asp
    if emite: b.inputs['Base Color'].default_value=(.004,.004,.005,1); l.new(t.outputs[0],b.inputs['Emission Color']); b.inputs['Emission Strength'].default_value=emite; b.inputs['Roughness'].default_value=.08
    else: l.new(t.outputs[0],b.inputs['Base Color'])
    MATS[nome]=m; return m
def quadro(w,h,p,m,rot=(0,0,0),curva=0,n=1):
    """plano w×h de frente pra -y, com UV de 0 a 1 (curva>0 abaula, como tubo de TV)"""
    bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); g=[[bm.verts.new(((i/n-.5)*w,-curva*(1-((i/n-.5)*2)**2)*(1-((j/n-.5)*2)**2),(j/n-.5)*h)) for i in range(n+1)] for j in range(n+1)]
    for j in range(n):
        for i in range(n):
            f=bm.faces.new((g[j][i],g[j][i+1],g[j+1][i+1],g[j+1][i]))
            for lp,(a,b) in zip(f.loops,((i,j),(i+1,j),(i+1,j+1),(i,j+1))): lp[uv].uv=(a/n,b/n)
    bm.normal_update(); o=_obj('quadro',bm,m,curva>0,80); o.location=p; o.rotation_euler=Euler(rot); return o
from nucleo import _obj
def aro(R0,l,e,m='latao',n=128,b=.0015):
    """cinta circular de largura l e espessura e, no plano xz (eixo em y)"""
    return torno([(R0,-l/2+b),(R0+b,-l/2),(R0+e-b,-l/2),(R0+e,-l/2+b),(R0+e,l/2-b),(R0+e-b,l/2),(R0+b,l/2),(R0,l/2-b),(R0,-l/2+b)],(0,0,0),m,n,(math.pi/2,0,0),ang=40)
def solis(p,topo,r=.5,w=260):
    """esfera armilar com um sol dentro: meridiano graduado, horizonte, três anéis e o eixo inclinado"""
    ob=[]; ad=ob.append
    ad(aro(r*1.16,.046,.016)); 
    for k in range(72): a=k*math.tau/72; L=.016 if k%6 else .03; ad(caixa(.0024,.0485,L*1.2,((r*1.16+.008)*math.cos(a),0,(r*1.16+.006)*math.sin(a)),'preto' if k%6 else 'cobre',0,(0,-a+math.pi/2,0)))
    h=aro(r*1.2,.075,.013); h.rotation_euler=(0,0,0); ad(h)                                           # horizonte
    for rr,rot,l,m in ((r,(math.radians(90),math.radians(23),0),.02,'latao'),(r*.93,(math.radians(62),math.radians(-18),math.radians(30)),.016,'cobre'),(r*.86,(math.radians(118),math.radians(35),math.radians(-24)),.016,'latao'),(r*.62,(math.radians(80),math.radians(-40),math.radians(12)),.012,'latao')):
        o=aro(rr,l*1.6,.009,m); o.rotation_euler=rot; o['din']=f'anel{int(rr/r*100)}'; ad(o)
    for t,(rr,a) in enumerate(((r,1.1),(r*.93,2.6),(r*.86,4.3),(r*.62,5.6))):                             # contas que correm nos anéis
        rot=(((90,23,0)),((62,-18,30)),((118,35,-24)),((80,-40,12)))[t]; q=Euler([math.radians(x) for x in rot]).to_matrix()@V((rr*math.cos(a),rr*math.sin(a),0)); o=torno([(0,-.022),(.013,-.018),(.022,0),(.013,.018),(0,.022)],q,'latao' if t%2 else 'aco',24); o['din']=f'anel{int(rr/r*100)}'; ad(o)
    ax=V((math.sin(math.radians(23)),0,math.cos(math.radians(23)))); ad(tubo([-ax*r*1.24,-ax*.16],.006,'latao',12)); ad(tubo([ax*.16,ax*r*1.24],.006,'latao',12))
    for s in (-1,1): ad(torno([(0,-.03),(.018,-.02),(.024,0),(.018,.02),(0,.03)],ax*s*r*1.25,'latao',24))
    ad(torno([(.115*math.cos(math.pi*(k/24-.5)),.115*math.sin(math.pi*(k/24-.5))) for k in range(25)],(0,0,0),luzidio('sol','#ffb052',30),48)); ob[-1]['din']='sol'
    for k in range(3): o=aro(.142+.008*k,.010,.004,'latao',64); o.rotation_euler=(math.radians(60*k),math.radians(40*k),0); o['din']='gaiola'; ad(o)        # gaiola do sol
    ad(torno([(0,0),(.045,.0),(.05,.03),(.022,.05),(.016,.12),(.03,.135),(.016,.15),(0,.16)],(0,0,r*1.17),'latao',32))
    e=grupo(ob,p,math.radians(18)); z=p[2]+r*1.17+.16
    while z<topo-.02:                                                                                  # corrente
        o=tubo([(0,0,0),(.011,0,.012),(.011,0,.03),(0,0,.042),(-.011,0,.03),(-.011,0,.012)],.0028,'latao',6,3,True); o.location=(p[0],p[1],z); o.rotation_euler=(0,0,(int(z*1000)%2)*math.pi/2 if False else ((round((z-p[2])/.034))%2)*math.pi/2); z+=.034
    tubo([(p[0]+.02,p[1],p[2]+r*1.17+.1),(p[0]+.05,p[1]+.03,(p[2]+topo)/2+.4),(p[0]+.03,p[1]+.02,topo)],.006,'preto',8,8)
    import luz as L; L.ponto(p,w,'#ffb45e',.1); return e
def arquivo(p,rz,nx=8,nz=11):
    """arquivo de fichas de biblioteca: gavetinhas com porta-etiqueta de latão; algumas ficaram abertas"""
    q=random.Random(11); W,H,D=.175,.128,.44; TW=nx*W+.06; TH=nz*H+.06; ob=[]; ad=ob.append
    ad(caixa(TW,D,TH,(0,D/2+.02,.18+TH/2),'nogueira',.004)); ad(caixa(TW+.05,D+.05,.035,(0,D/2,.18+TH+.017),'nogueira',.008)); ad(caixa(TW+.03,D+.03,.03,(0,D/2,.17),'nogueira',.006))
    for sx in (-1,1):
        for y in (.03,D-.03): ad(torno([(.016,0),(.022,.02),(.018,.06),(.03,.13),(.03,.165)],(sx*(TW/2-.04),y,0),'nogueira',20))
    for i in range(nx):
        for j in range(nz):
            ab=q.choice((0,)*17+(.05,.1,.24)); x=-TW/2+.03+W*(i+.5); z=.21+H*(j+.5); y=-ab
            ad(caixa(W-.01,.02,H-.01,(x,y+.008,z),'carvalho',.004)); 
            for a,b,c,d in ((.074,.003,0,.036),(.074,.003,0,.004),(.003,.035,-.036,.02),(.003,.035,.036,.02)): ad(caixa(a,.004,b,(x+c,y-.003,z+d),'latao',.001))
            ad(caixa(.068,.0015,.03,(x,y-.0015,z+.02),'papel',0)); ad(tubo([(x-.022,y-.002,z-.018),(x-.018,y-.016,z-.024),(x,y-.02,z-.028),(x+.018,y-.016,z-.024),(x+.022,y-.002,z-.018)],.0032,'latao',8,3))
            if ab:
                ad(caixa(W-.024,ab,.004,(x,y+ab/2+.015,z-.05),'carvalho',0)); 
                for s in (-1,1): ad(caixa(.006,ab,H*.6,(x+s*(W/2-.012),y+ab/2+.015,z-.018),'carvalho',0))
                for k in range(int(ab/.0035)): ad(caixa(.125,.0012,.082,(x,y+.02+k*.0035,z-.006+q.uniform(-.003,.003)),'papel',0,(q.uniform(-.12,.02),0,0)))
    return grupo([junta(ob,'arquivo')] if False else ob,p,rz)
def monitor(w,h,d,tela,cor='#8d8877',f=5):
    """monitor de tubo: caixa arredondada, funil atrás, tela abaulada, botões"""
    k='caixa'+cor
    if k not in MATS: CAT[k]=(None,1,cor,.42,0,0,{}); mat(k)
    ob=[]; ad=ob.append; e=.032
    for sx in (-1,1): ad(caixa(e,.10,h,(sx*(w-e)/2,0,0),k,.012,seg=3))
    ad(caixa(w,.10,e,(0,0,(h-e)/2),k,.012,seg=3)); ad(caixa(w,.10,.058,(0,0,-(h-.058)/2),k,.012,seg=3))
    ad(caixa(w*.94,d*.45,h*.94,(0,.05+d*.22,0),k,.03,seg=3)); ad(caixa(w*.66,d*.5,h*.66,(0,.05+d*.68,.0),k,.05,seg=3))
    for i in range(7): ad(caixa(w*.7,.004,.006,(0,.06+d*.12+i*.018,h*.47),'preto',0))
    ad(quadro(w-2*e+.004,h-e-.054,(0,-.026,.013),foto('t_'+tela,f'crt_{tela}.png',emite=f),curva=.022,n=14))
    for i in range(3): ad(cil(.008,.012,(w/2-.05-i*.028,-.05,-h/2+.03),'preto',16,.002,(math.pi/2,0,0)))
    ad(torno([(.0035,0),(.003,.003),(0,.0035)],(-w/2+.045,-.05,-h/2+.03),luzidio('led','#ff7a30',25),10,(math.pi/2,0,0))); return ob
def parede_monitores(p,rz):
    """estante de cano e tábua com monitores de todo tipo"""
    ob=[]; ad=ob.append; L=3.1
    for x in (-L/2,0,L/2):
        for y in (.05,.5): ad(tubo([(x,y,0),(x,y,2.3)],.019,'ferro',14)); ad(cil(.045,.012,(x,y,0),'ferro',20))
        for z in (.72,1.3,1.86): ad(tubo([(x,.05,z-.045),(x,.5,z-.045)],.016,'ferro',12))
    for z in (.72,1.3,1.86): ad(caixa(L+.16,.56,.04,(0,.275,z),'viga',.007))
    M=[(-1.2,.72,.50,.42,.42,'term','#a39a83',0.10),(-.58,.72,.58,.49,.46,'rede','#3a3c3a',-.03),(.12,.72,.44,.38,.36,'onda','#6d7466',.06),(.75,.72,.62,.50,.46,'codigo','#a39a83',-.08),(1.3,.72,.36,.31,.34,'sol','#2e2f30',-.2),
       (-1.22,1.3,.42,.36,.36,'onda','#2f3231',.12),(-.68,1.3,.52,.43,.42,'barras','#b1a78f',0),(.02,1.3,.66,.50,.46,'sol','#4a4a45',0),(.72,1.3,.46,.39,.38,'term','#3a3c3a',-.06),(1.27,1.3,.46,.40,.38,'rede','#a39a83',-.14),
       (-1.0,1.86,.48,.4,.4,'codigo','#6d7466',.08),(.35,1.86,.40,.34,.34,'relogio','#2e2f30',-.05)]
    for x,z,w,h,d,t,c,r in M: ad(grupo(pega(monitor,w,h,d,t,c),(x,.1,z+.02+h/2),r))
    q=random.Random(8)
    for k in range(13):                                                                                  # cabos que escorrem atrás
        x=q.uniform(-1.4,1.4); z=q.choice((.74,1.32,1.88)); x2=x+q.uniform(-.5,.5); ad(tubo([(x,.42,z+.12),(x+.03,.56,z-.02),((x+x2)/2,.6,z*.55),(x2,.56,.1),(x2+q.uniform(-.2,.2),.4,.012)],q.choice((.004,.005,.007)),q.choice(('preto','preto','cobre')),8,6))
    return grupo(ob,p,rz)
def lousa(p,rz):
    ob=[]; ad=ob.append; W,H=2.5,1.45; ad(quadro(W,H,(0,-.014,1.32),foto('lousa','lousa.png',.86))); ad(caixa(W,.024,H,(0,0,1.32),'nogueira',.002))
    for sx in (-1,1): ad(caixa(.075,.045,H+.15,(sx*(W/2+.037),0,1.32),'carvalho',.006)); ad(caixa(.07,.07,1.95,(sx*(W/2+.13),0,1.06),'carvalho',.008)); ad(caixa(.07,.66,.07,(sx*(W/2+.13),0,.12),'carvalho',.01)); ad(torno([(0,-.03),(.03,-.02),(.034,0),(.03,.02),(0,.03)],(sx*(W/2+.13),-.045,1.32),'latao',24,(math.pi/2,0,0)))
    for z in (-1,1): ad(caixa(W,.045,.075,(0,0,1.32+z*(H/2+.037)),'carvalho',.006))
    ad(caixa(W,.09,.014,(0,-.06,1.32-H/2-.07),'carvalho',.004)); q=random.Random(4)
    for k in range(7): ad(cil(.0055,q.uniform(.03,.075),(q.uniform(-1,1),-.07,1.32-H/2-.057),'branco',10,.001,(0,math.pi/2,q.uniform(-.5,.5))))
    ad(caixa(.14,.05,.035,(.85,-.07,1.32-H/2-.045),'nogueira',.005)); ad(caixa(.14,.05,.018,(.85,-.07,1.32-H/2-.02),'papel',.004))
    for sx in (-1,1):
        for y in (-.28,.28): ad(cil(.03,.025,(sx*(W/2+.13)-.012,y,.04),'preto',20,.004,(0,math.pi/2,0)))
    for k in range(9):                                                                                   # fichas presas na moldura e na lousa
        x,z=q.uniform(.55,1.15),1.0+q.uniform(-.28,.28)
        if k<4: ad(caixa(.13,.0015,.085,(x,-.0175-k*.0006,z),'papel',0,(0,q.uniform(-.14,.14),0))); ad(torno([(0,0),(.006,.001),(.007,.006),(0,.009)],(x,-.018,z+.032),'cobre',12,(math.pi/2,0,0)))
    return grupo(ob,p,rz)
COR=['#5b1f1d','#23324a','#2f4634','#6f5426','#3c2a20','#7a6a4d','#1f2224','#84492c','#45304a','#8c8268','#26474a','#612f3a']
def livros(x0,x1,y,z,h,q,prof=.2,ob=None):
    x=x0
    while x<x1-.03:
        if q.random()<.05: x+=q.uniform(.04,.18); continue
        w=q.uniform(.016,.052); a=min(h-.02,q.uniform(.17,.30)); d=q.uniform(.13,prof); k=corlivro(q.choice(COR))
        t=q.uniform(-.02,.02) if q.random()<.93 else q.uniform(.1,.22)
        ob.append(caixa(w-.002,d,a,(x+w/2,y+d/2+.0,z+a/2),k,.004,(0,t,0),seg=1))
        ob.append(caixa(w-.008,d-.006,.004,(x+w/2,y+d/2+.004,z+a),'papel',0,(0,t,0)))
        if q.random()<.45:
            for zz in (.82,.76,.2): ob.append(caixa(w-.0005,.002,.004,(x+w/2,y+.0003,z+a*zz),'latao',0,(0,t,0)))
        x+=w+(.03 if abs(t)>.05 else 0)
def estante(p,rz,L=2.2,H=2.4,n=6,sem=1,cheia=1):
    q=random.Random(sem); ob=[]; ad=ob.append; D=.3
    for x in (-L/2,0,L/2): ad(caixa(.035,D,H,(x,D/2,H/2),'nogueira',.004))
    ad(caixa(L+.1,D+.05,.05,(0,D/2,H+.02),'nogueira',.01)); ad(caixa(L,.012,H,(0,D-.006,H/2),'nogueira',0)); ad(caixa(L,D,.09,(0,D/2,.045),'nogueira',.004))
    dz=(H-.1)/n
    for k in range(n):
        z=.1+k*dz; ad(caixa(L,D-.01,.026,(0,D/2,z-.013),'nogueira',.003))
        for a,b in ((-L/2+.02,-.02),(.02,L/2-.02)): livros(a,b-(q.uniform(.0,.4) if q.random()<.4 else 0),.045,z,dz-.03,q,.22,ob)
    return grupo(ob,p,rz)
def corlivro(c):
    m='l'+c
    if m not in MATS: CAT[m]=('fabric_leather_02',.35,c,.62,0,.5,{'t':tuple(min(3,x*2.6+.02) for x in lin(c)),'sat':0}); mat(m)
    return m
def livro(w,d,h,m,q):
    """deitado: w de largura (lombada em -x), d de altura, h de grossura; origem embaixo no meio"""
    e=.0032; ob=[caixa(w,d,e,(0,0,e/2),m,.001,seg=1),caixa(w,d,e,(0,0,h-e/2),m,.001,seg=1),caixa(w-.012,d-.010,h-2*e,(.002,0,h/2),'miolo',0,seg=1)]
    n=8; bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); A=[]
    for i in range(n+1): t=math.pi*(i/n-.5); A.append((-w/2-.006*math.cos(t)+.001,h/2+h/2*math.sin(t)))
    V_=[[bm.verts.new((x,y,z)) for x,z in A] for y in (-d/2,d/2)]
    for i in range(n):
        f=bm.faces.new((V_[0][i],V_[0][i+1],V_[1][i+1],V_[1][i]))
        for lp in f.loops: lp[uv].uv=(lp.vert.co.y,lp.vert.co.z)
    bm.normal_update(); ob.append(_obj('lombada',bm,m,True,80))
    if h>.02:
        for y in (-d*.38,-d*.33,d*.36): ob.append(caixa(.0012,.0022,h*.86,(-w/2-.0056,y,h/2),'latao',0,seg=1))
        ob.append(caixa(.0012,d*.26,h*.42,(-w/2-.0056,d*.1,h/2),q.choice(('latao','preto','la')),0,seg=1))
    return ob
def pilha(p,n,sem,ob=None):
    q=random.Random(sem); z=p[2]; o=[]
    if 'miolo' not in CAT: CAT['miolo']=(None,1,'#cdbd97',.9,0,.15,{})
    for k in range(n):
        w,d,h=q.uniform(.15,.2),q.uniform(.21,.29),q.uniform(.018,.05); a=q.uniform(-.5,.5) if k else 0; o.append(grupo(livro(w,d,h,corlivro(q.choice(COR)),q),(p[0]+q.uniform(-.01,.01),p[1]+q.uniform(-.01,.01),z),a+q.choice((0,math.pi,math.pi/2,0)))); z+=h+.0006
    return o
def radiador(p,rz,n=16):
    """radiador de ferro fundido, embaixo da janela"""
    ob=[]
    for i in range(n):
        x=(i-(n-1)/2)*.062
        for y in (-.055,.055): ob.append(tubo([(x,y,.10),(x,y*1.1,.2),(x,y*1.1,.56),(x,y,.66)],.019,'branco',10,3))
        for z in (.11,.65): ob.append(tubo([(x,-.055,z),(x,0,z+(.02 if z>.3 else -.02)),(x,.055,z)],.024,'branco',10,3))
    for z in (.12,.64): ob.append(tubo([(-n*.031-.03,0,z),(n*.031+.03,0,z)],.02,'branco',12))
    for sx in (-1,1): ob.append(caixa(.04,.15,.1,(sx*(n*.031-.03),0,.05),'branco',.012))
    ob.append(tubo([(n*.031+.02,0,.12),(n*.031+.12,0,.12),(n*.031+.13,0,.1),(n*.031+.13,0,-.05)],.013,'cobre',12,4)); ob.append(torno([(0,0),(.028,.004),(.03,.02),(.012,.03),(0,.03)],(n*.031+.13,0,.16),'latao',20)); return grupo(ob,p,rz)
def bancada(p,rz=0,L=3.3,D=1.25,H=.92):
    """bancada de marcenaria: tampo grosso, pés de ferro fundido, gavetas e um torno de bancada"""
    ob=[]; ad=ob.append
    for k in range(6): ad(caixa(L,D/6-.002,.085,(0,-D/2+D/6*(k+.5),H-.042),'carvalho',.004))
    for sx in (-1,1):
        x=sx*(L/2-.34)
        for sy in (-1,1): ad(tubo([(x,sy*.16,H-.1),(x,sy*.3,.6),(x,sy*.22,.35),(x,sy*.46,.03)],.028,'ferro',14,8)); ad(caixa(.09,.16,.03,(x,sy*.48,.015),'ferro',.008))
        ad(tubo([(x,-.24,.42),(x,.24,.42)],.02,'ferro',12)); ad(caixa(.07,D-.1,.05,(x,0,H-.11),'ferro',.006))
    ad(tubo([(-L/2+.34,0,.42),(L/2-.34,0,.42)],.02,'ferro',12)); ad(caixa(L-.9,.46,.03,(0,.05,.36),'viga',.005))
    for i in range(4): x=-.9+i*.6; ad(caixa(.58,.5,.14,(x,-D/2+.29,H-.16),'nogueira',.004)); ad(caixa(.55,.02,.115,(x,-D/2+.035,H-.16),'carvalho',.005)); ad(torno([(0,0),(.012,.002),(.009,.014),(.018,.024),(.014,.034),(0,.036)],(x,-D/2+.026,H-.16),'latao',20,(math.pi/2,0,0)))
    x=-L/2+.02; ad(caixa(.12,.17,.10,(x,-.3,H+.05),'esmalte',.012)); ad(caixa(.05,.19,.07,(x-.10,-.3,H+.07),'esmalte',.01)); ad(caixa(.012,.17,.05,(x-.065,-.3,H+.085),'aco',.002)); ad(tubo([(x-.26,-.3,H+.03),(x,-.3,H+.03)],.013,'aco',14)); ad(tubo([(x-.25,-.42,H+.03),(x-.25,-.18,H+.03)],.006,'aco',10))
    return grupo(ob,p,rz)
def braco(p,alvo,rz=0,cor='esmalte',w=28):
    """luminária articulada de mesa"""
    p=V(p); a=p+V((0,0,.03)); d=V(alvo)-p; d.z=0; d.normalize(); c=a-d*.10+V((0,0,.38)); e=c+d*.36+V((0,0,.20))
    cil(.075,.028,p,'ferro',32,.008); 
    for s in (-.012,.012): o=V((-d.y,d.x,0))*s; tubo([a+o,c+o],.005,'latao',8); tubo([c+o,e+o],.005,'latao',8)
    for q in (a,c,e): torno([(0,-.02),(.012,-.018),(.012,.018),(0,.02)],q,'latao',16,(math.pi/2,0,math.atan2(d.y,d.x)))
    n=(d*.35+V((0,0,-1))).normalized(); rot=n.to_track_quat('-Z','Y').to_euler(); h=e+n*.05
    for o in (torno([(.018,.09),(.024,.085),(.03,.05),(.072,-.02),(.078,-.05),(.075,-.05),(.069,-.018),(.026,.045)],h,cor,36),torno([(0,-.03),(.02,-.02),(.025,0),(.016,.03),(.013,.05)],h,luzidio('lampada','#ffc58a',38),16)): o.rotation_euler=rot
    import luz as L; L.mancha(h,h+n,w,'#ffb469',125,.025,.6)
