"""O lado de dentro: a lareira, a mesa do caderno, a parede dos cadernos, a cozinha, o jirau; e o que mora na varanda."""
from nucleo import *; import luz,pecas as P
from casa import *; from casa import _malha,_o
from fora import folha,alt
G=math.radians; Q=random.Random(12); DE=-math.pi/2; EE=math.pi/2
CAT.update({'tapete1':(None,1,'#7a3b2a',.98,0,0,{}),'preto2':(None,1,'#0c0a09',.95,0,0,{}),'tijoloq':('red_bricks_04',2.2,'#5a3426',.9,0,0,{'t':(.42,.36,.34),'sat':.6}),'cinza':('rock_surface',.8,'#8d8880',1,0,0,{'t':(1.1,1.1,1.1),'sat':.2}),'mel':(None,1,'#c9832b',.1,0,0,{}),'musgo':(None,1,'#56663a',.98,0,.1,{}),'creme':(None,1,'#d8c8a4',.95,0,.05,{})})
def piso():
    x=-HX+.12
    while x<HX-.12:
        w=Q.uniform(.15,.21); y=.12; w=min(w,HX-.12-x)
        while y<FD-.13:
            L=min(Q.uniform(1.6,3.4),FD-.13-y); L=FD-.13-y if FD-.13-y-L<.5 else L; caixa(w-.003,L-.002,.03,(x+w/2,y+L/2,P0-.015+Q.uniform(-.0006,.0006)),'tabuao',.003); y+=L
        x+=w
    caixa(2*HX-.2,FD-.2,.04,(0,FD/2,P0-.055),'viga',0)
def chamas():
    if 'chamas' in MATS: return MATS['chamas']
    m=bpy.data.materials.new('chamas'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; n.clear(); o=n.new('ShaderNodeOutputMaterial'); uv=n.new('ShaderNodeUVMap'); uv.uv_map='UV'; s=n.new('ShaderNodeSeparateXYZ'); l.new(uv.outputs[0],s.inputs[0]); at=n.new('ShaderNodeAttribute'); at.attribute_name='sorte'
    def mt(op,a,b=None,c=None):
        z=n.new('ShaderNodeMath'); z.operation=op
        for i,v in enumerate((a,b,c)):
            if v is None: continue
            if isinstance(v,(int,float)): z.inputs[i].default_value=v
            else: l.new(v,z.inputs[i])
        return z.outputs[0]
    U,Vv=s.outputs[0],s.outputs[1]; mp=n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(1.6,.85,1); l.new(uv.outputs[0],mp.inputs[0]); z=n.new('ShaderNodeTexNoise'); z.noise_dimensions='4D'; z.inputs['Scale'].default_value=2.1; z.inputs['Detail'].default_value=4; z.inputs['Distortion'].default_value=.6; l.new(mp.outputs[0],z.inputs[0]); l.new(mt('MULTIPLY',at.outputs['Fac'],40),z.inputs['W'])
    x=mt('ADD',U,mt('MULTIPLY',mt('SUBTRACT',z.outputs['Fac'],.5),mt('MULTIPLY',Vv,2.4))); larg=mt('MULTIPLY',mt('POWER',mt('SUBTRACT',1,Vv),.75),mt('MINIMUM',mt('MULTIPLY_ADD',Vv,5,.35),1)); e=mt('SUBTRACT',larg,mt('ABSOLUTE',x)); e=mt('MULTIPLY',e,mt('MULTIPLY_ADD',z.outputs['Fac'],2.2,.0)); a=n.new('ShaderNodeMapRange'); a.interpolation_type='SMOOTHSTEP'; a.inputs[1].default_value=.02; a.inputs[2].default_value=.55; l.new(e,a.inputs[0])
    r=n.new('ShaderNodeValToRGB'); E=r.color_ramp.elements; E[0].color=(.55,.035,.002,1); E[1].color=(1,.62,.20,1); q=E.new(.45); q.color=(1,.20,.018,1); l.new(a.outputs[0],r.inputs[0]); em=n.new('ShaderNodeEmission'); l.new(r.outputs[0],em.inputs[0]); l.new(mt('MULTIPLY_ADD',a.outputs[0],26,3),em.inputs[1]); t=n.new('ShaderNodeBsdfTransparent'); y=n.new('ShaderNodeMixShader'); l.new(mt('MULTIPLY',a.outputs[0],.8),y.inputs[0]); l.new(t.outputs[0],y.inputs[1]); l.new(em.outputs[0],y.inputs[2]); l.new(y.outputs[0],o.inputs[0]); MATS['chamas']=m; return m
def fogo(p,w,h,n=8,rz=0,sem=1):
    q=random.Random(sem); ob=[]
    for k in range(n):
        bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); hh=h*q.uniform(.55,1); ww=w*q.uniform(.28,.5); N=8; c=q.uniform(-.09,.09); g=[[bm.verts.new((i*ww/2,c*math.sin(j/N*5+k)+.05*(j/N)**2,j/N*hh)) for i in (-1,0,1)] for j in range(N+1)]
        for j in range(N):
            for i in range(2):
                f=bm.faces.new((g[j][i],g[j][i+1],g[j+1][i+1],g[j+1][i]))
                for lp,(a,b) in zip(f.loops,((i-1,j),(i,j),(i,j+1),(i-1,j+1))): lp[uv].uv=(a,b/N)
        o=_o('chama',bm,chamas(),True,80); o.location=(q.uniform(-w*.30,w*.30),q.uniform(-.07,.07),0); o.rotation_euler=(0,0,q.uniform(-.7,.7)); o['din']='chama'; o.visible_shadow=False; ob.append(o)
    return grupo(ob,p,rz)
def brasa():
    if 'brasa' in MATS: return MATS['brasa']
    m=mat('viga').copy(); m.name='brasa'; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=9; z.inputs['Detail'].default_value=8; ge=n.new('ShaderNodeNewGeometry'); l.new(ge.outputs['Position'],z.inputs[0]); r=n.new('ShaderNodeMapRange'); r.inputs[1].default_value=.52; r.inputs[2].default_value=.7; r.inputs[4].default_value=14; l.new(z.outputs['Fac'],r.inputs[0]); l.new(r.outputs[0],b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value=(1,.13,.012,1)
    for k in list(b.inputs['Base Color'].links): l.remove(k)
    b.inputs['Base Color'].default_value=(.012,.010,.009,1); MATS['brasa']=m; return m
def lareira():
    """a lareira é onde a PSIA mora: o fogo muda quando ela escuta e quando fala"""
    x=-HX+.13; f=.62; a,b=2.52,4.48; m=(a+b)/2; w,h=1.02,.82; z=P0+.10; X=x+f
    caixa(1.18,2.5,.10,(x+.59,m,P0+.05),'pedra',.02); 
    for s,(y0,L,z0,H) in enumerate(((a,(b-a-w)/2,z,h+.12),(m+w/2,(b-a-w)/2,z,h+.12),(a,b-a,z+h+.32,.95),(a+.22,b-a-.44,z+h+1.27,zt(3.3)-z-h-1.22))):
        d=.12 if s==3 else 0; grupo(pedras(L,H,.25,31+s,(.045,.10)),(X-d,y0,z0),EE)
        for y,r in ((y0,0),(y0+L,math.pi)): grupo(pedras(f-d,H,.24,41+s*2+(r>0),(.02,.05),fundo=.05),(x if r==0 else X-d,y,z0),r)
        caixa(f-d-.05,L-.1,H,((x+X-d)/2,y0+L/2,z0+H/2),'rejunte',0)
    caixa(.24,b-a+.22,.20,(X-.02,m,z+h+.22),'viga',.02); caixa(.40,b-a+.30,.07,(X+.0,m,z+h+.355),'tampo2',.015)     # viga e prateleira
    for s in (-1,1): grupo(pega(caixa,.012,.02,h+.1,(0,0,0),'preto2',0),(X-.02,m+s*w/2,z+h/2)); caixa(f,.03,h+.12,((x+X)/2,m+s*(w/2+.005),z+h/2+.06),'tijoloq',0)
    caixa(.03,w,h+.12,(x+.10,m,z+h/2+.06),'tijoloq',0); caixa(f,w,.03,((x+X)/2,m,z+h+.11),'preto2',0); caixa(f,w,.012,((x+X)/2,m,z+.006),'cinza',0)
    c=x+.36
    for y in (-.3,.3): tubo([(c-.2,m+y,z+.10),(c+.2,m+y,z+.10),(c+.22,m+y,z+.24)],.012,'ferro',10); tubo([(c-.15,m+y,z),(c-.15,m+y,z+.1)],.012,'ferro',8); tubo([(c+.16,m+y,z),(c+.16,m+y,z+.1)],.012,'ferro',8)
    for i,(dx,dz,r,t) in enumerate(((.10,.17,.06,.05),(-.07,.165,.066,-.04),(.02,.275,.055,.12))): tora((c+dx,m-.38+.05*i,z+dz),(c+dx+t,m+.36-.04*i,z+dz+.02*t),r,brasa(),12,.02)
    for k in range(26): u=torno([(0,0),(.02,.0),(.024,.012),(.012,.026),(0,.028)],(c+Q.gauss(0,.09),m+Q.gauss(0,.18),z+.01),brasa(),6); u.scale=(Q.uniform(.6,1.4),)*3
    fogo((c,m,z+.20),.72,.62,9,EE,3); luz.ponto((c+.10,m,z+.42),240,'#ff9a50',.13); luz.ponto((c+.02,m,z+.12),30,'#ff5a1c',.08)
    # em cima: relógio, castiçais, retratos virados pra sala, vaso
    zt_=z+h+.39; T=lambda n,y,r=EE,dx=0,**k:obj(n,(X+.02+dx,y,zt_),r,**k)
    T('mantel_clock_01',m,s=1.25); T('wooden_candlestick',m-.55); T('wooden_candlestick',m-.67,dx=.05,s=.8); T('ceramic_vase_02',m+.72,s=.9); T('horse_statue_01',m+.42,EE+.3); T('standing_picture_frame_02',m-.84,math.pi+.25)
    for y,s,dx in ((m-.55,1,0),(m-.67,.8,.05)): luz.ponto((X+.02+dx,y,zt_+.24*s),2.2,'#ffb25c',.01); torno([(0,-.012),(.004,-.004),(.0045,.004),(0,.022)],(X+.02+dx,y,zt_+.232*s),luzidio('velinha','#ffb050',60),10)
    galhos((X+.02,m+.72,zt_+.26),5,.34)
    espadas((X-.06,m,z+h+1.02))
    # ao lado: lenha empilhada, atiçador
    for r_ in range(5):
        for i in range(5-(r_%2)): yy=1.98+i*.105+(r_%2)*.052-.05; tora((x+.06,yy,P0+.06+r_*.092),(x+.44+Q.uniform(-.04,.03),yy,P0+.06+r_*.092),.049,'lenha',10,.006)
    for y in (1.86,2.46): caixa(.42,.03,.52,(x+.26,y,P0+.26),'ferro',.004)
    for k in range(3): tubo([(X+.18,4.66+.05*k,P0+.02),(X+.14,4.66+.05*k,P0+.62),(X+.12,4.66+.05*k,P0+.70)],.007,'ferro',8,4); torno([(0,0),(.013,.01),(.016,.03),(.01,.05),(0,.055)],(X+.12,4.66+.05*k,P0+.70),'latao',14)
def galhos(p,n,h,m='seco'):
    if m not in CAT: CAT[m]=(None,1,'#7a5a38',.9,0,.2,{})
    for k in range(n):
        a=Q.random()*6.28; t=Q.uniform(.12,.4); tp=V(p)+V((math.cos(a)*h*t,math.sin(a)*h*t,h*Q.uniform(.7,1.1))); tubo([p,V(p).lerp(tp,.5)+V((0,0,.03)),tp],.0022,m,6,4)
        for i in range(7): u=.45+.55*i/6; c=V(p).lerp(tp,u)+V((0,0,.02*(1-u))); torno([(0,0),(.008,.004),(.010,.014),(0,.026)],c+V((Q.uniform(-.018,.018),Q.uniform(-.018,.018),0)),Q.choice(('creme','mel')),7)
def espadas(p):
    """duas espadas numa peça de madeira, uma escura e uma clara: desenho próprio"""
    if 'negro' not in CAT: CAT['negro']=(None,1,'#15161c',.22,1,0,{}); CAT['claro']=(None,1,'#9fc3c4',.18,1,0,{})
    ob=[]
    for s,(m,g,c) in enumerate((('negro','ferro','preto'),('claro','latao','couroe'))):
        L=.98; e=[]; pr=[(0,-.026),(L-.12,-.022),(L,0),(L-.12,.022),(0,.026)]; b=bmesh.new(); u=b.loops.layers.uv.new('UV'); A=[b.verts.new((x,0,z)) for x,z in pr]; f1=[b.verts.new((x,-.005,z*.15)) for x,z in ((0,0),(L-.13,0))]; f2=[b.verts.new((x,.005,z*.15)) for x,z in ((0,0),(L-.13,0))]
        for F_,sg in ((f1,1),(f2,-1)):
            for fc in ((A[0],A[1],F_[1],F_[0]),(A[1],A[2],F_[1]),(A[2],A[3],F_[1]),(A[3],A[4],F_[0],F_[1])): b.faces.new(fc if sg>0 else fc[::-1])
        b.normal_update(); e.append(_o('lamina',b,m,False)); e.append(caixa(.022,.028,.17,(-.012,0,0),g,.006)); e.append(caixa(.03,.034,.05,(-.014,0,0),g,.01)); e.append(tubo([(-.02,0,0),(-.20,0,0)],lambda t:.0125+.002*math.sin(t*3.1),c,14)); 
        for k in range(9): o=P.aro(.0132,.004,.0016,'preto' if s else 'aco',18); o.rotation_euler=(0,0,math.pi/2); o.location=(-.04-.017*k,0,0); e.append(o)
        e.append(torno([(0,0),(.014,.004),(.019,.016),(.013,.03),(0,.034)],(-.20,0,0),g,18,(0,-math.pi/2,0))); ob.append(grupo(e,(-.40,-.075,.09-.20*s),rot=(0,G(-3) if s else G(3),0)))
    for x in (-.28,.34): ob.append(caixa(.05,.035,.42,(x,-.02,0),'viga',.01)); ob+= [tubo([(x,-.03,z-.03),(x,-.085,z-.035),(x,-.095,z-.01)],.006,'ferro',10,4) for z in (.09,-.11)]
    return grupo(ob,p,EE)
def banco(p,rz,m='toraf'):
    """cadeira de encosto de ripas, com assento trançado"""
    ob=[]; w,d=.44,.42
    for sx in (-1,1): ob.append(tora((sx*w/2,-d/2,0),(sx*w/2*.98,-d/2,.46),.019,m,12,.004)); ob.append(tora((sx*w/2*.9,d/2,0),(sx*w/2*.86,d/2+.09,1.02),.019,m,12,.004))
    for z,y0 in ((.14,0),(.28,0)):
        for sx in (-1,1): ob.append(tora((sx*w/2,-d/2,z),(sx*w/2*.9,d/2+.02,z),.010,m,8,.003,(0,0)))
        ob.append(tora((-w/2,-d/2,z+.04),(w/2,-d/2,z+.04),.010,m,8,.003,(0,0)))
    for z in (.58,.74,.91): ob.append(caixa(w*.86,.012,.075,(0,d/2+.02+(z-.46)*.12,z),'pinus',.005,(-.12,0,0)))
    ob.append(caixa(w+.02,d+.02,.03,(0,0,.455),'palha',.012,seg=3)); return grupo(ob,p,rz)
def mesa(p,rz,L=2.35,D=.82,H=.76):
    ob=[]; w=D/4
    for i in range(4): ob.append(caixa(L+Q.uniform(-.02,.02),w-.002,.055,(0,-D/2+w*(i+.5),H-.0275),'tampo2',.008))
    for sx in (-1,1):
        for sy in (-1,1): ob.append(tora((sx*(L/2-.16),sy*(D/2-.10),0),(sx*(L/2-.18),sy*(D/2-.11),H-.05),.048,'tora',16,.008))
        ob.append(tora((sx*(L/2-.17),-D/2+.1,.2),(sx*(L/2-.17),D/2-.1,.2),.03,'tora',12,.006,(0,0)))
    ob.append(tora((-L/2+.17,0,.2),(L/2-.17,0,.2),.032,'tora',12,.01,(0,0))); return grupo(ob,p,rz)
def aberto(p,rz,w=.21,h=.29):
    """o caderno aberto: páginas que se curvam pra dentro da lombada"""
    bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); N=28; f=lambda t:.018*(1-(1-min(1,abs(t)*5.5))**2)+.004*(1-abs(t))-.010*max(0,abs(t)-.7); g=[[bm.verts.new((t*w,y*h/2,.012+f(t)*(1 if y<2 else 1))) for t in (i/N*2-1 for i in range(N+1))] for y in (-1,1)]
    for i in range(N):
        fc=bm.faces.new((g[0][i],g[0][i+1],g[1][i+1],g[1][i]))
        for lp,(a,b) in zip(fc.loops,((i,0),(i+1,0),(i+1,1),(i,1))): lp[uv].uv=(a/N,b)
    ob=[_o('pagina',bm,P.foto('pagina','pagina.png',.9),True,80)]; ob+= [caixa(w-.004,h-.004,.020,(s*w/2,0,.011),'miolo',.002) for s in (-1,1)]; ob.append(caixa(2*w+.02,h+.016,.006,(0,0,.003),'couroe',.002)); ob.append(caixa(.012,.0012,.10,(.02,-h/2-.03,-.0),'la',0,(1.45,0,.1))); return grupo(ob,p,rz)
CHEIA=False                                                             # no ao vivo a parede vai cheia: a página mostra só os cadernos que a memória tem
def cadernos(p,rz,L=4.3,H=2.28,nx=4,nz=5,D=.30):
    """a parede dos cadernos: um assunto por vão; a grossura de cada fileira é o tanto que ela sabe daquilo"""
    ob=[]; ad=ob.append; q=random.Random(77); cw=L/nx; ch=(H-.12)/nz
    for i in range(nx+1): ad(caixa(.045,D,H,(-L/2+cw*i,-D/2,H/2),'tampo2',.006))
    for j in range(nz+1): ad(caixa(L+.04,D+.012,.036,(0,-D/2,.10+ch*j if j else .08),'tampo2',.006))
    ad(caixa(L+.12,D+.05,.05,(0,-D/2-.01,H+.02),'tampo2',.012)); ad(caixa(L,.02,H,(0,-.01,H/2),'tabuao',0)); k=0
    TON=[['#5b2a1d','#6e3524'],['#24384c','#2f4a60'],['#35482f','#445a38'],['#6f5426','#86682f'],['#3f2a44','#533a58'],['#7a4a2c','#8c5a36'],['#2a4648','#36585a'],['#6a2f35','#7c3b40'],['#4b4036','#5d5044'],['#8c7a52','#7a6a45'],['#2e3034','#3c3f44'],['#5a4a22','#6e5c2c']]
    CH=[.86,.62,.95,.40,.33,.70,.52,.78,.30,.24,.58,.46]
    for j in range(nz-1,-1,-1):
        for i in range(nx):
            x0=-L/2+cw*i+.03; x1=x0+cw-.06; z=.118+ch*j
            if j>=nz-3:                                                   # doze assuntos nas três prateleiras da altura do olho
                t=k%12; k+=1; x=x0; fim=x0+(x1-x0)*CH[t]; hh=q.uniform(.24,.29); ql,q,nb=q,q,0
                while x<(x1-.04 if CHEIA else fim):
                    if x>=fim: q=random.Random(t*99+nb)
                    b0=len(ob); w=q.uniform(.018,.040); h=hh+q.uniform(-.006,.006); c=P.corlivro(q.choice(TON[t])); lean=0 if CHEIA or x+w<fim-.03 else -.10; dd=q.uniform(.185,.20); ad(caixa(w-.0015,dd,h,(x+w/2+(h*.05 if lean else 0),-D+.045+dd/2,z+h/2),c,.004,(0,lean,0),seg=2)); ad(caixa(w-.008,dd-.01,.004,(x+w/2+(h*.1 if lean else 0),-D+.05+dd/2,z+h),'papel',0,(0,lean,0)))
                    for zz in (.86,.14): ad(caixa(w-.0008,.0016,.0035,(x+w/2+(h*(.1*zz) if lean else 0),-D+.0445,z+h*zz),'latao',0,(0,lean,0)))
                    for o_ in ob[b0:]: o_['cad']=(t,nb)
                    x+=w; nb+=1
                q=ql
                ad(P.quadro(.17,.0486,((x0+x1)/2,-D-.012,z-.036),P.foto(f'et{t}',f'et_{t}.png',.9))); ad(caixa(.182,.004,.058,((x0+x1)/2,-D-.0085,z-.036),'latao',.002))
            else:
                w=q.random(); xm=(x0+x1)/2
                if (i+j)%2==0: P.livros(x0+.02,x0+(x1-x0)*q.uniform(.5,.95),-D+.05,z,ch-.05,q,ob=ob)
                else: ad(obj('wicker_basket_02' if j else 'wooden_crate_02',(xm,-D/2,z),q.uniform(-.1,.1),s=1.15 if j else .55))
    for x,n,s in ((-1.6,'ceramic_vase_01',.8),(.2,'wooden_lantern_01',.7),(1.5,'potted_plant_04',.9)): ad(obj(n,(x,-D/2,H+.046),q.random()*3,s=s))
    return grupo(ob,p,rz)
def varal(a,b,n=7):
    """retratos presos num barbante: os lugares e os dias que ele contou (nos quadros, cartões de paisagem)"""
    a,b=V(a),V(b); pt=lambda t:a.lerp(b,t)-V((0,0,.16*4*t*(1-t))); tubo([pt(i/24) for i in range(25)],.0016,'creme',6); d=(b-a); rz=math.atan2(d.y,d.x)
    for i in range(n): t=(i+.7)/(n+.4); c=pt(t); e=obj('postcard_set_01',(c.x,c.y,c.z-.128),rz+Q.uniform(-.06,.06),parte=f'postcard_{i*2+1:02d}',s=1.1); caixa(.009,.012,.036,(c.x,c.y,c.z-.008),'pinus',.002,(0,Q.uniform(-.1,.1),rz))
def pano(w,h,m,dobras=7,amp=.03,sem=1,esp=0):
    """tecido pendurado, com dobras"""
    q=random.Random(sem); nx,nz=dobras*8,10; f=[q.uniform(.7,1.3) for _ in range(4)]; bm=bmesh.new(); uv=bm.loops.layers.uv.new('UV'); g=[[bm.verts.new(((i/nx-.5)*w*(1-.10*math.sin(j/nz*3.1)),amp*math.sin(i/nx*dobras*math.tau+f[0]*2)*(.55+.45*j/nz)+amp*.4*math.sin(i/nx*dobras*3.3+j*.3),-(1-j/nz)*h+0)) for i in range(nx+1)] for j in range(nz+1)]
    for j in range(nz):
        for i in range(nx):
            fc=bm.faces.new((g[j][i],g[j][i+1],g[j+1][i+1],g[j+1][i]))
            for lp in fc.loops: lp[uv].uv=(lp.vert.co.x,lp.vert.co.z)
    return _o('pano',bm,m,True,180)
def linho():
    if 'cortina' in MATS: return MATS['cortina']
    m=bpy.data.materials.new('cortina'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; o=n['Material Output']; a=n.new('ShaderNodeBsdfTranslucent'); a.inputs[0].default_value=(.80,.66,.46,1); b=n['Principled BSDF']; b.inputs['Base Color'].default_value=(.66,.56,.42,1); b.inputs['Roughness'].default_value=.95; x=n.new('ShaderNodeMixShader'); x.inputs[0].default_value=.45; l.new(b.outputs[0],x.inputs[1]); l.new(a.outputs[0],x.inputs[2]); l.new(x.outputs[0],o.inputs[0]); MATS['cortina']=m; return m
def cortinas():
    def par(xa,xb,z0,z1,p,rz,s):
        ob=[tubo([(xa-.24,0,z1+.17),(xb+.24,0,z1+.17)],.011,'ferro',12)]
        for x,k in ((xa-.05,0),(xb+.05,1)): o=pano(.34,z1+.15-z0+.12,linho(),5,.022,s+k); o.location=(x,0,z1+.16); ob.append(o)
        grupo(ob,p,rz)
    vf,_=vaos_frente(); par(*vf[1],(0,.235,0),0,1); par(*vf[2],(0,.235,0),0,5)
    for x,J,rz,s in ((-HX+.235,JE,DE,11),(HX-.235,JD,EE,21)):
        for k,(a,b,z0,z1) in enumerate(J): par(-(b-a)/2,(b-a)/2,z0,z1,(x,(a+b)/2,0),rz,s+k*3)
def tapete(p,r,cores=('#7a3b2a','#b98b4e','#3f4a34','#8c5a36','#d2bd92','#5a2c24')):
    """tapete redondo de trança, volta por volta"""
    k=0; rr=.045
    while rr<r:
        c='tr'+cores[(k//3)%len(cores)]
        if c not in CAT: CAT[c]=(None,1,c[2:],.98,0,.2,{})
        n=max(14,int(rr*170)); tubo([((rr+.004*math.sin(i*2.4))*math.cos(i/n*math.tau)+p[0],(rr+.004*math.sin(i*2.4))*math.sin(i/n*math.tau)+p[1],p[2]+.011+.0035*math.sin(i*2.4+1)) for i in range(n)],.0155,c,6,fecha=True); rr+=.0285; k+=1
def sala():
    c=(-1.55,3.45); tapete((c[0],c[1],P0),1.32); z=P0+.022
    obj('ArmChair_01',(-1.85,1.95,z),G(-62-90+180+90)-math.pi/2+G(20),tinta=('#10180f','#5a6b45',.1,.8)); obj('Sofa_01',(-.35,3.65,z),DE+G(-3),tinta=('#24150c','#a07a52',.1,.85)); obj('throw_pillows_01',(-.38,3.3,z+.43),DE+.1,s=.62,tinta=(.75,.62,.6))
    o=pano(.62,.46,mat('musgo'),5,.012,8); grupo([o],(.045,4.05,z+.845),rot=(G(3),0,DE)); o=pano(.62,.42,mat('musgo'),5,.012,9); grupo([o],(-.10,4.05,z+.845),rot=(G(20),0,DE)); caixa(.13,.60,.018,(-.03,4.05,z+.842),'musgo',.008)
    t=tora((-1.55,3.55,z),(-1.55,3.55,z+.40),.36,'toraf',40,.02); obj('tea_set_01',(-1.5,3.62,z+.412),.5,s=.62,tinta=None); P.pilha((-1.68,3.38,z+.412),2,8)
    obj('side_table_01',(-1.05,1.72,z-.02),.2,s=.78); obj('vintage_oil_lamp',(-1.05,1.72,z+.42),0,s=.62); luz.ponto((-1.05,1.72,z+.68),34,'#ffcf98',.04); P.pilha((-1.2,1.66,z+.42),2,31)
def escrita():
    """a mesa debaixo da janela, virada pro lago: o caderno, a caneta e o lugar dele"""
    x,y=1.75,.72; z=P0+.76; mesa((x,y,P0),0); aberto((x-.05,y+.06,z),G(4)); tubo([(x+.26,y-.08,z+.008),(x+.30,y+.06,z+.008)],lambda t:.0045 if t>.12 else .001+.028*t,'preto',10); torno([(.0047,0),(.0052,.002),(.0052,.006),(.0047,.008)],(x+.283,y,z+.008),'latao',12,(-math.pi/2,0,-.27))
    P.pilha((x-.72,y+.02,z),4,51); obj('wooden_lantern_01',(x+.86,y-.12,z),.4,s=.78); luz.ponto((x+.86,y-.12,z+.17),24,'#ffcf98',.02); torno([(0,0),(.022,0),(.022,.07),(.004,.074),(0,.075)],(x+.86,y-.12,z+.03),'creme',20); torno([(0,0),(.005,.008),(.005,.016),(0,.036)],(x+.86,y-.12,z+.108),luzidio('velinha','#ffb050',60),10)
    torno([(0,0),(.034,0),(.038,.01),(.038,.09),(.034,.094),(.034,.012),(0,.01)],(x+.52,y+.12,z),'esmalte',36); tubo([(x+.555,y+.12,z+.075),(x+.585,y+.12,z+.07),(x+.59,y+.12,z+.045),(x+.575,y+.12,z+.022),(x+.556,y+.12,z+.02)],.005,'esmalte',10,4); torno([(.034,0),(0,0)],(x+.52,y+.12,z+.082),'cafe',30)
    torno([(0,0),(.045,0),(.05,.01),(.05,.10),(.036,.125),(.036,.14),(.034,.14),(.034,.124),(.047,.10),(.047,.012),(0,.008)],(x-.42,y-.2,z),vidroc(),36); galhos((x-.42,y-.2,z+.02),6,.30,'talo'); obj('round_spectacles',(x+.5,y-.16,z),.6) if os.path.isdir(PH[:-2]+'pm/round_spectacles') else None
    banco((x-.05,y+.80,P0),G(6))
def vidroc():
    if 'vidroc' in MATS: return MATS['vidroc']
    m=bpy.data.materials.new('vidroc'); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Transmission Weight'].default_value=1; b.inputs['Roughness'].default_value=.02; b.inputs['IOR'].default_value=1.45; MATS['vidroc']=m; return m
def biblioteca():
    cadernos((-1.72,FD-.15,P0),0); obj('GreenChair_01',(.98,6.1,P0),G(-38),tinta=('#1c100a','#8a4a30',.1,.8)); obj('wooden_ladder',(.48,6.55,P0),G(8),s=.0001) if 0 else None
    obj('wooden_stool_01',(-2.9,5.9,P0),.4); P.pilha((-2.9,5.9,P0+.45*0+obj_alt('wooden_stool_01')),3,71)
    varal((.72,FD-.19,P0+2.02),(3.35,FD-.19,P0+2.0),8); varal((.80,FD-.19,P0+1.66),(3.3,FD-.19,P0+1.70),8); P.pilha((1.72,6.52,P0+.44),3,33); obj('side_table_01',(1.72,6.52,P0),.1,s=.8)
    torno([(0,0),(.14,0),(.145,.012),(.04,.03),(.014,.06),(.011,.1),(.011,1.42),(0,1.44)],(1.62,6.62,P0),'ferro',32); c=torno([(.20,1.30),(.11,1.58),(.109,1.58),(.199,1.30)],(1.62,6.62,P0),cupula(),48); torno([(0,-.03),(.025,-.01),(.03,.01),(.014,.05)],(1.62,6.62,P0+1.42),luzidio('lampada','#ffd6a0',30),16); luz.ponto((1.62,6.62,P0+1.43),70,'#ffcf98',.03)
    obj('hanging_picture_frame_03',(HX-.17,3.75,P0+1.25),DE)
def cupula():
    if 'cupula' in MATS: return MATS['cupula']
    q=bpy.data.materials.new('cupula'); q.use_nodes=True; n=q.node_tree.nodes; l=q.node_tree.links; o=n['Material Output']; a=n.new('ShaderNodeBsdfTranslucent'); a.inputs[0].default_value=(.82,.68,.48,1); b=n.new('ShaderNodeBsdfDiffuse'); b.inputs[0].default_value=(.7,.6,.45,1); s=n.new('ShaderNodeMixShader'); l.new(a.outputs[0],s.inputs[1]); l.new(b.outputs[0],s.inputs[2]); l.new(s.outputs[0],o.inputs[0]); MATS['cupula']=q; return q
def obj_alt(n): return max((m@v).z for _,_,m,bb in _fonte(n) for v in bb)-min((m@v).z for _,_,m,bb in _fonte(n) for v in bb)
from nucleo import _fonte
def cozinha():
    x=HX-.13; D=.62; a,b=4.62,6.84
    for y in (a+.02,(a+b)/2,b-.02): caixa(D-.04,.04,.84,(x-D/2,y,P0+.42),'tampo2',.005)
    for i,yy in enumerate((a+(b-a)*k/4 for k in range(4))): w=(b-a)/4; caixa(.022,w-.02,.72,(x-D+.02,yy+w/2,P0+.45),'tabuao',.006); torno([(0,0),(.012,.004),(.015,.014),(.008,.022),(0,.024)],(x-D+.008,yy+(w-.07 if i%2 else .07),P0+.62),'ferro',14,(0,-math.pi/2,0))
    caixa(D+.05,b-a+.05,.05,(x-D/2-.01,(a+b)/2,P0+.865),'tampo2',.01); z=P0+.89; T=lambda n,dx,y,r=0,**k:obj(n,(x-dx,y,z),r,**k)
    T('vintage_electric_kettle',.30,4.95,2.2,s=.8); T('pot_enamel_01',.30,6.45,1,tinta=(.6,.5,.45)); T('jug_01',.18,5.32,2.4,s=.9); T('wooden_bowl_01',.32,5.70,.5); T('brass_pot_01',.24,6.1,0,s=.7); 
    for zz in (1.72,2.05):
        caixa(.24,.62,.03,(x-.14,4.72,P0+zz),'tampo2',.006); caixa(.24,.55,.03,(x-.14,6.55,P0+zz),'tampo2',.006)
        for y in (4.5,4.62,4.75,4.88,6.4,6.52,6.66): h=Q.uniform(.08,.15); r=Q.uniform(.035,.05); torno([(0,0),(r,0),(r,h),(r*.8,h+.012),(r*.8,h+.03),(0,h+.032)],(x-.14,y,P0+zz+.015),Q.choice(('mel','creme','esmalte','cafe','pedra2')),24)
    tubo([(x-.12,4.5,P0+1.55),(x-.12,6.7,P0+1.55)],.009,'ferro',10) if 0 else None
    for k,(n,y) in enumerate((('brass_pan_01',4.55),('brass_pan_01',4.8))): obj(n,(x-.05,y,P0+1.45),rot=(0,-math.pi/2,0),pivo=False) if 0 else None
def jirau():
    z=MEZ
    for y in (MZ0,MZ0+.8,MZ0+1.6): tora((-HX,y,z-.13),(HX,y,z-.13),.095 if y>MZ0 else .125,'tora')
    x=-HX+.12
    while x<HX-.12: w=min(Q.uniform(.15,.2),HX-.12-x); caixa(w-.003,FD-.13-MZ0+.12,.035,(x+w/2,(FD-.13+MZ0-.12)/2,z-.0175),'tabuao',.003); x+=w
    for x in (-HX+.3,-1.9,.3): tora((x,MZ0,z-.02),(x,MZ0,z+.95),.05,'tora',14)
    tora((-HX+.1,MZ0,z+.92),(.42,MZ0,z+.92),.05,'tora',14); tora((-HX+.1,MZ0,z+.16),(.3,MZ0,z+.16),.036,'tora',12)
    x=-HX+.46
    while x<.2: 
        if abs(x+1.9)>.08: tora((x,MZ0,z+.16),(x,MZ0,z+.92),Q.uniform(.017,.024),'tora',9,.02,(0,0))
        x+=.165
    for x in (1.12,): tora((x,MZ0,z-.02),(x,MZ0,z+.95),.05,'tora',14)
    tora((1.12,MZ0,z+.92),(HX-.1,MZ0,z+.92),.05,'tora',14); tora((1.12,MZ0,z+.16),(HX-.1,MZ0,z+.16),.036,'tora',12); x=1.3
    while x<HX-.2: tora((x,MZ0,z+.16),(x,MZ0,z+.92),Q.uniform(.017,.024),'tora',9,.02,(0,0)); x+=.165
    for s in (-.25,.25): tora((.71+s,MZ0-.88,P0),(.71+s,MZ0-.10,z+.75),.034,'tora',12,.01)            # escada de mão
    n=9
    for k in range(n): t=(k+.7)/(n+2.4); tora((.44,MZ0-.88+.78*t,P0+(z+.75-P0)*t),(.98,MZ0-.88+.78*t,P0+(z+.75-P0)*t),.021,'tora',10,.004)
    ob=[caixa(1.45,2.0,.24,(0,0,.22),'tampo2',.012),caixa(1.38,1.92,.18,(0,0,.40),'creme',.06,seg=4),caixa(1.52,1.35,.10,(0,-.26,.50),'la',.045,seg=4),caixa(1.52,.26,.105,(0,.30,.515),'creme',.045,seg=4)]+[caixa(.58,.36,.15,(x,.72,.55),'creme',.07,(.22,0,.06*x),seg=4) for x in (-.35,.35)]
    grupo(ob,(-2.7,5.72,z),EE); obj('vintage_oil_lamp',(-1.35,6.5,z+.44),0,s=.6); obj('side_table_01',(-1.35,6.5,z),0,s=.8); luz.ponto((-1.35,6.5,z+.72),46,'#ffcf98',.04); obj('vintage_suitcase',(2.6,6.2,z),.3,parte='_01'); P.pilha((1.9,6.3,z),5,91)
def tesouras():
    for y in (2.35,): tora((-HX,y,BE+.05),(HX,y,BE+.05),.14,'tora'); tora((0,y,BE+.15),(0,y,CUM-.28),.10,'tora'); [tora((s*.05,y,BE+.75),(s*1.75,y,zt(1.75)-.22),.075,'tora') for s in (-1,1)]
    p=(0,2.35,BE-.12); tubo([p,(0,2.35,BE-.42)],.006,'ferro',8); obj('wooden_lantern_01',(0,2.35,BE-1.02),.6,s=1.15); luz.ponto((0,2.35,BE-.74),120,'#ffcf98',.05); torno([(0,0),(.03,0),(.03,.10),(0,.105)],(0,2.35,BE-.97),'creme',20); torno([(0,0),(.008,.012),(.008,.024),(0,.055)],(0,2.35,BE-.86),luzidio('velinha','#ffb050',60),10)
def entrada():
    y=.17; caixa(.62,.03,.10,(-.52,y+.01,P0+1.72),'tampo2',.008)
    for x in (-.74,-.52,-.30): tubo([(x,y+.02,P0+1.72),(x,y+.08,P0+1.70),(x,y+.10,P0+1.75)],.007,'ferro',10,4)
    o=pano(.30,.92,mat('casaco'),4,.028,31); o.location=(-.74,y+.10,P0+1.72); obj('Lantern_01',(-.30,y+.115,P0+1.42),1); obj('Ukulele_01',(HX-.20,3.35,P0+1.0),EE+math.pi*0,rot=(0,G(6),DE),s=1.05)
    caixa(1.0,.62,.018,(-1.7,.62,P0+.012),'palha',.006); obj('wicker_basket_01',(-3.45,.55,P0),.3,s=.9)
    for i,(yj,w) in enumerate(((1.25,.9),)): obj('potted_plant_04',(-HX+.20,yj,P0+.99),i,s=.8)
    obj('potted_plant_02',(HX-.20,1.6,P0+.83),1,s=.5); obj('potted_plant_04',(HX-.18,2.35,P0+.83),2,s=.75)
def fora_coisas():
    """a varanda: a cadeira de balanço virada pro lago, o banco, a lenha, a lanterna"""
    z=P0-.005; obj('Rockingchair_01',(2.55,-1.55,z),G(-16)); obj('Rockingchair_01',(1.35,-1.45,z),G(14)); obj('side_table_01',(1.98,-1.25,z),.1,s=.7); torno([(0,0),(.034,0),(.038,.01),(.038,.09),(.034,.094),(.034,.012),(0,.01)],(1.95,-1.28,z+.385),'esmalte',30); P.pilha((2.08,-1.2,z+.385),1,14)
    o=pano(.5,.7,mat('la'),4,.012,51); grupo([o],(2.52,-1.22,z+1.02),rot=(G(-10),0,G(-16)))
    obj('painted_wooden_bench',(-3.35,-.45,z),0,s=1.0,tinta=(.7,.75,.6)); obj('wooden_bucket_02',(-3.75,-1.15,z),.5) if os.path.isdir(AQUI+'/pm/wooden_bucket_02') else None; obj('watering_can_metal_01',(-3.45,-1.2,z),2)
    for x in (-2.62,1.7): obj('wooden_lantern_01',(x,VAR+.18,BE-.92),.3,s=1.05); tubo([(x,VAR+.18,BE-.36),(x,VAR+.18,BE-.2)],.005,'ferro',6); luz.ponto((x,VAR+.18,BE-.68),40,'#ffcf98',.05); torno([(0,0),(.03,0),(.03,.10),(0,.105)],(x,VAR+.18,BE-.88),'creme',20); torno([(0,0),(.008,.012),(.008,.024),(0,.055)],(x,VAR+.18,BE-.775),luzidio('velinha','#ffb050',60),10)
    for x,n,s in ((-2.45,'potted_plant_02',1.0),(-.95,'potted_plant_02',.85),(3.75,'potted_plant_01',.8)): obj(n,(x,VAR+.42 if x<3 else -.5,z),x,s=s)
    for r_ in range(8):                                                    # lenha rachada do lado da casa
        for i in range(13-(r_%2)): yy=4.95+i*.135+(r_%2)*.067; tora((HX+.24,yy,alt(HX+.5,yy)+.12+r_*.115),(HX+.66+Q.uniform(-.04,.04),yy,alt(HX+.5,yy)+.12+r_*.115),.062,'lenha',9,.006)
    tubo([(3.9,-.36,z),(3.75,-.28,z+2.1)],lambda t:.011*(1-t*.75),'pinus',8,3); 
    obj('tree_stump_01',(6.0,2.6,alt(6,2.6)-.05),0,s=.62); obj('wooden_axe_02',(6.05,2.58,alt(6,2.6)+.42),rot=(G(200),0,.8),pivo=False) if 0 else None
    obj('dead_tree_trunk_02',(-7.2,-6.4,alt(-7.2,-6.4)-.12),.5,s=1.0)
def pier():
    """o píer de tábua, da trilha até onde a água fica funda"""
    x0,y0=-3.4,-8.0; L=7.2; z=AG+.42; q=random.Random(6); ob=[]; y=0
    while y<L: w=q.uniform(.12,.15); ob.append(caixa(1.36+q.uniform(-.03,.03),w-.008,.04,(q.uniform(-.01,.01),-y-w/2,z+q.uniform(-.003,.003)),'deck',.006,(0,q.uniform(-.006,.006),q.uniform(-.008,.008)))); y+=w
    for s in (-1,1): ob.append(tora((s*.5,.2,z-.09),(s*.5,-L+.1,z-.09),.06,'toraf',12))
    for k in range(4):
        for s in (-1,1): yy=-1.0-k*1.95; h=.55 if k==3 or (k==1 and s>0) else .06; ob.append(tora((s*.66,yy,z-2.6),(s*.66+q.uniform(-.02,.02),yy,z+h),.07,'toraf',14,.02))
    ob.append(obj('wooden_lantern_01',(.66,-L+.35,z+.57),.3,s=.9)); luz_=luz.ponto((x0+.66*math.cos(G(-8))+(-L+.35)*math.sin(G(8)),y0+(-L+.35)*math.cos(G(8)),z+.80),26,'#ffcf98',.04); torno([(0,0),(.008,.012),(.008,.024),(0,.055)],(x0+.66+(-L+.35)*math.sin(G(8)),y0+(-L+.35),z+.70),luzidio('velinha','#ffb050',60),10)
    return grupo(ob,(x0,y0,0),G(-8))
from fora import AGUA as AG
CAT.update({'tampo2':('wood_table_large',1.55,'#6b4426',.5,0,.2,{'t':(1.45,1.45,1.38),'sat':.62,'asp':.8,'rot':0}),'lenha':('pine_bark',.5,'#4a3524',.9,0,.4,{'t':(1.1,.95,.85)}),'palha':(None,1,'#a98a55',.95,0,.1,{}),'cafe':(None,1,'#1c0e07',.12,0,0,{}),'talo':(None,1,'#5a6b35',.9,0,.1,{}),'casaco':(None,1,'#2b3a4a',.95,0,0,{}),'miolo':(None,1,'#cdbd97',.9,0,.15,{})})
def telhado_vivo():
    """o mato que nasceu no telhado: tufos perto do beiral e na cumeeira, e a fumaça da chaminé"""
    import fora; fora.especie('capim','grass_medium_01',tinta=(1.30,1.38,.74)); fora.ESP['capimt']=fora.ESP['capim']; q=random.Random(8); pts=[]
    for k in range(1500):
        s=q.choice((-1,1)); t=q.random()**.6*(HX+.7); y=q.uniform(VAR-.2,FD+.6); f=noise.noise(V((t*.5,y*.5,s*7)))
        if f<.12+.25*(1-t/(HX+.7)): continue
        pts.append((s*(t*1.0+.12*.65),y,CUM-INC*t+.20,q.random()*6.28,q.uniform(.35,.85),q.choice((0,3,4,5,6,7,8,11,12)),0,s*.45))
    fora.semeia('capimt',pts); print('telhado vivo',len(pts))
def fumaca():
    m=bpy.data.materials.new('fumaca'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; n.clear(); o=n.new('ShaderNodeOutputMaterial'); uv=n.new('ShaderNodeUVMap'); uv.uv_map='UV'; z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=2.6; z.inputs['Detail'].default_value=6; z.inputs['Distortion'].default_value=1.1; mp=n.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value=(.9,2.2,1); l.new(uv.outputs[0],mp.inputs[0]); l.new(mp.outputs[0],z.inputs[0]); s=n.new('ShaderNodeSeparateXYZ'); l.new(uv.outputs[0],s.inputs[0])
    def mt(op,a,b): x=n.new('ShaderNodeMath'); x.operation=op; [(l.new(v,x.inputs[i]) if not isinstance(v,(int,float)) else setattr(x.inputs[i],'default_value',v)) for i,v in enumerate((a,b))]; return x.outputs[0]
    u=mt('SUBTRACT',1,mt('POWER',mt('ABSOLUTE',s.outputs[0],0),1.6)); v=mt('MULTIPLY',mt('SUBTRACT',1,s.outputs[1]),mt('MINIMUM',mt('MULTIPLY',s.outputs[1],9),1)); a=mt('MULTIPLY',mt('MAXIMUM',mt('SUBTRACT',mt('MULTIPLY',z.outputs['Fac'],1.7),.55),0),mt('MULTIPLY',mt('MULTIPLY',u,v),.55)); d=n.new('ShaderNodeBsdfTranslucent'); d.inputs[0].default_value=(.8,.82,.86,1); d2=n.new('ShaderNodeBsdfDiffuse'); d2.inputs[0].default_value=(.75,.78,.82,1); ad=n.new('ShaderNodeMixShader'); l.new(d.outputs[0],ad.inputs[1]); l.new(d2.outputs[0],ad.inputs[2]); t=n.new('ShaderNodeBsdfTransparent'); x=n.new('ShaderNodeMixShader'); l.new(a,x.inputs[0]); l.new(t.outputs[0],x.inputs[1]); l.new(ad.outputs[0],x.inputs[2]); l.new(x.outputs[0],o.inputs[0])
    N=40; P=[];F=[];U=[]; x0,y0,z0=-HX-.13-.31,3.5,CUM+.95
    for g in (0,1):
        b=len(P)
        for j in range(N+1):
            t=j/N; w=.16+1.25*t**.8; cx=x0+2.6*t**1.5+.25*math.sin(t*6)*t; cy=y0+.8*t**1.4; zz=z0+4.6*t
            for i in range(-2,3): P.append((cx+(w*i/2 if g==0 else .3*i*w),cy+(.1*math.sin(i+t*5) if g==0 else w*i/2),zz)); U.append((i/2,t))
        F+=[(b+j*5+i,b+j*5+i+1,b+j*5+i+6,b+j*5+i+5) for j in range(N) for i in range(4)]
    o=_malha('fumaca',P,F,[m],uvs=U); o.visible_shadow=False
PARTES=(telhado_vivo,fumaca,piso,lareira,sala,escrita,biblioteca,cozinha,jirau,tesouras,entrada,cortinas,fora_coisas,pier)
def vidros():
    """o vidro das lanternas vem escuro do escaneado: aqui ele deixa a vela aparecer"""
    for m in bpy.data.materials:
        if 'glass' in m.name.lower() and 'spect' not in m.name.lower():
            n=m.node_tree.nodes; l=m.node_tree.links; o=next(x for x in n if x.type=='OUTPUT_MATERIAL'); t=n.new('ShaderNodeBsdfTransparent'); t.inputs[0].default_value=(.96,.93,.86,1); g=n.new('ShaderNodeBsdfAnisotropic'); g.inputs['Roughness'].default_value=.08; x=n.new('ShaderNodeMixShader'); x.inputs[0].default_value=.07; l.new(t.outputs[0],x.inputs[1]); l.new(g.outputs[0],x.inputs[2]); l.new(x.outputs[0],o.inputs[0]); print('vidro',m.name)
def monta():
    antes('../casa/dentro.py','pecas.py'); vidros()
    for f in PARTES: f()
