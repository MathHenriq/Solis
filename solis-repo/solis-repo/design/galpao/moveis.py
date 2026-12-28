"""Os móveis e as coisas que não existem prontas: cada uma está ali por um motivo."""
from nucleo import *; import luz; from pecas import foto,quadro,aro,pilha,livros,COR
def raio(e,p,d):
    """onde um raio (nas coordenadas do objeto e) bate na malha dele"""
    m=None
    for o in e.children:
        i=o.matrix_local.inverted(); a=i@V(p); b=(i.to_3x3()@V(d)).normalized(); ok,q,_,_=o.ray_cast(a,b)
        if ok: q=o.matrix_local@q; m=q if m is None or (q-V(p)).length<(m-V(p)).length else m
    return m
TV={'a':('Television_01',(-.064,.262),(.355,.275),.012),'b':('television_02',(0,.256),(.312,.226),.01),'c':('classic_laptop',(0,.329),(.44,.36),0)}
def tv(k,p,rz,img,f=5,s=1,tinta=None,liga=True):
    n,(x,z),(w,h),cv=TV[k]; e=obj(n,p,rz,s,tinta=tinta)
    if liga:
        ps=[raio(e,(x+a*w*.42,-3,z+b*h*.42),(0,1,0)) for a in(-1,0,1) for b in(-1,0,1)]; y=min(q.y for q in ps if q); q=quadro(w,h,(x,y-.003,z),foto('t_'+img,f'crt_{img}.png',emite=f),curva=cv*.0,n=2); q.parent=e
    return e
def vidro_claro():
    if 'vidroc' in MATS: return MATS['vidroc']
    m=bpy.data.materials.new('vidroc'); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Transmission Weight'].default_value=1; b.inputs['Roughness'].default_value=.02; b.inputs['IOR'].default_value=1.45; MATS['vidroc']=m; return m
def telescopio(p,rz,el=28):
    """refrator de latão num tripé de madeira"""
    ob=[]; T=[torno([(0,-.72),(.05,-.72),(.052,-.70),(.052,.42),(.047,.425),(.047,.43),(.04,.43),(.04,.62),(.036,.625),(.028,.63),(.028,.74),(.034,.745),(.034,.77),(.018,.775),(0,.775)],(0,0,0),'latao',40),torno([(.054,-.90),(.066,-.90),(.066,-.62),(.054,-.60)],(0,0,0),'couroe',40),torno([(0,-.80),(.053,-.80),(.053,-.79),(0,-.785)],(0,0,0),vidro_claro(),40)]
    for z in (-.5,-.05,.3): T.append(torno([(.052,-.012),(.058,-.009),(.058,.009),(.052,.012)],(0,0,z),'cobre',40))
    T.append(torno([(0,-.2),(.011,-.2),(.011,.14),(0,.14)],(0,.075,.2),'latao',20))
    for z in (.06,.3): T.append(tubo([(0,.045,z),(0,.075,z)],.005,'latao',10))
    g=grupo(T,(0,0,1.42),rot=(math.radians(90-el),0,0)); ob.append(g)
    ob.append(torno([(0,1.14),(.045,1.14),(.06,1.17),(.05,1.2),(.022,1.22),(.022,1.32),(.04,1.34),(.03,1.40),(0,1.41)],(0,0,0),'latao',32))
    for k in range(3):
        a=k*math.tau/3+.5; c,s=math.cos(a),math.sin(a); A=V((c*.05,s*.05,1.15)); B=V((c*.52,s*.52,.0))
        for d in (-.028,.028): o=V((-s,c,0))*d; ob.append(viga(A+o,A.lerp(B,.62)+o*.6,.018,.03,'mogno',.004))
        ob.append(viga(A.lerp(B,.45),B,.022,.034,'mogno',.004)); ob.append(torno([(0,0),(.012,.02),(.018,.06),(.018,.07)],B,'latao',16)); ob.append(viga(A.lerp(B,.6),V((0,0,.55)),.008,.014,'latao',.001))
    ob.append(cil(.03,.02,(0,0,.54),'latao',24)); return grupo(ob,p,rz)
def tocadiscos(p,rz):
    ob=[caixa(.46,.37,.11,(0,0,.07),'mogno',.008),caixa(.44,.35,.012,(0,0,.128),'preto',.003)]
    for x in (-.18,.18):
        for y in (-.14,.14): ob.append(cil(.018,.018,(x,y,0),'preto',20))
    ob.append(cil(.15,.018,(-.05,0,.134),'aco',64,.004)); d=[(0,0)]
    for k in range(36): r=.05+k*.0026; d+=[(r,.0022 if k%2 else .0014)]
    ob.append(torno([(.146,0)]+[(r,z+.0012) for r,z in reversed(d)],(-.05,0,.153),'preto',72)); ob.append(torno([(0,0),(.05,0)],(-.05,0,.1558),'la',40)); ob.append(cil(.003,.02,(-.05,0,.153),'aco',10,.001))
    ob+=[cil(.026,.05,(.17,.12,.134),'aco',24,.004),tubo([(.17,.16,.187),(.17,.10,.188),(.165,-.03,.186),(.105,-.105,.172)],.005,'aco',12,8),caixa(.02,.036,.012,(.097,-.113,.166),'preto',.002,(0,0,.6)),cil(.016,.03,(.17,.165,.172),'preto',20,.003,(-math.pi/2,0,0))]
    for y in (-.12,-.07): ob.append(cil(.012,.014,(.19,y,.134),'latao',20,.002))
    return grupo(ob,p,rz)
def discos(p,n,sem,rz=0):
    q=random.Random(sem); ob=[]; y=0
    for k in range(n):
        c=q.choice(COR+['#c9b48a','#a5552f','#28607a']); m='l'+c
        if m not in MATS: CAT[m]=(None,1,c,.62,0,.5,{}); mat(m)
        ob.append(caixa(.315,.0035,.315,(q.uniform(-.004,.004),y,.158+q.uniform(-.003,.003)),m,.0008,(q.uniform(-.05,-.02),0,0),seg=1)); y+=.0052
    return grupo(ob,p,rz)
def saco(p,topo):
    """saco de pancada de couro remendado, preso na viga por corrente"""
    ob=[torno([(0,-.62),(.12,-.61),(.165,-.57),(.178,-.45),(.172,-.2),(.176,.1),(.172,.4),(.16,.5),(.13,.52),(0,.525)],(0,0,0),'couro',56)]
    for z in (-.42,-.02,.38): ob.append(aro(.174,.05,.003,'couroe',56)); ob[-1].rotation_euler=(0,0,0); ob[-1].location=(0,0,z)
    ob+=[caixa(.004,.14,.16,(.176,.02,.16),'couroe',.002,(.2,0,0))]
    for k in range(4): a=k*math.pi/2+.4; ob+=[tubo([(.15*math.cos(a),.15*math.sin(a),.5),(0,0,.86)],.004,'aco',8)]
    ob.append(aro(.022,.008,.006,'aco',24)); ob[-1].location=(0,0,.88); z=.9
    k=0
    while p[2]+z<topo-.03: o=tubo([(0,0,0),(.012,0,.012),(.012,0,.032),(0,0,.044),(-.012,0,.032),(-.012,0,.012)],.003,'aco',6,3,True); o.location=(0,0,z); o.rotation_euler=(0,0,(k%2)*math.pi/2); ob.append(o); z+=.036; k+=1
    ob.append(caixa(.10,.34,.012,(0,0,topo-p[2]),'ferro',.003)); return grupo(ob,p,.6)
def barra(p,rz):
    ob=[]; R=math.pi/2
    ob.append(cil(.014,1.9,(-.95,0,.225),'aco',20,.003,(0,R,0)))
    for s in (-1,1):
        for x,r,e in ((.70,.225,.045),(.755,.17,.035),(.80,.12,.028)): ob.append(torno([(.03,0),(r*.55,.0),(r*.6,e*.3),(r*.86,e*.3),(r*.9,0),(r-.004,0),(r,.006),(r,e-.006),(r-.004,e),(r*.9,e),(r*.86,e*.7),(r*.6,e*.7),(r*.55,e),(.03,e)],(s*x-(e if s<0 else 0),0,.225),'ferro',56,(0,R,0)))
        ob.append(cil(.028,.04,(s*.85-.02,0,.225),'aco',20,.004,(0,R,0)))
    return grupo(ob,p,rz)
def relogio(p,rz,topo,h=17.7,r=.3):
    """relógio de estação, de duas faces, pendurado na viga: a hora é a de verdade"""
    ob=[]; ob.append(aro(r,.15,.022,'ferrov',72))
    for s in (1,-1):
        g=[quadro(r*2,r*2,(0,-.062,0),foto('mostrador','mostrador.png',.4,uvs=1))]
        bpy.data.objects.remove(g.pop()); d=torno([(r,0),(0,0)],(0,0,0),foto('mostrador','mostrador.png',.4),64); u=d.data.uv_layers['UV'].data
        for lp in d.data.loops: c=d.data.vertices[lp.vertex_index].co; u[lp.index].uv=(c.x/(2*r)+.5,c.y/(2*r)+.5)
        d.rotation_euler=(math.pi/2,0,0); d.location=(0,-.062,0); g.append(d)
        for a,L,w in ((h/12*math.tau,.17,.016),((h%1)*math.tau,.24,.011)): g.append(viga((-.03*math.sin(a),-.066,-.03*math.cos(a)),(L*math.sin(a),-.066,L*math.cos(a)),.003,w,'preto',.001)); g[-1]['din']=('hora' if L<.2 else 'minuto')+('A' if s>0 else 'B')
        g.append(torno([(0,.012),(.014,.01),(.016,0)],(0,-.062,0),'latao',20,(math.pi/2,0,0))); g.append(torno([(r-.02,0),(r-.004,.016),(r+.024,.012),(r+.026,0)],(0,-.07,0),'latao',72,(math.pi/2,0,0))); ob.append(grupo(g,(0,0,0),0 if s>0 else math.pi))
    ob+=[tubo([(0,0,r+.01),(0,0,topo-p[2]-.02)],.016,'ferro',14),torno([(.016,0),(.03,.01),(.034,.03),(.016,.05)],(0,0,r+.015),'latao',24),torno([(.016,0),(.07,.03),(.075,.05),(0,.05)],(0,0,topo-p[2]-.05),'ferro',24)]
    return grupo(ob,p,rz)
def poltrona_pe(p,alvo,w=60):
    """luminária de pé, com cúpula de linho"""
    x,y,z=p; torno([(0,0),(.15,.0),(.155,.012),(.05,.035),(.016,.06),(.012,.1),(.012,1.5),(.016,1.51),(.01,1.56),(0,1.56)],p,'latao',40)
    m='cupula'
    if m not in MATS: q=bpy.data.materials.new(m); q.use_nodes=True; n=q.node_tree.nodes; l=q.node_tree.links; o=n['Material Output']; a=n.new('ShaderNodeBsdfTranslucent'); a.inputs[0].default_value=(.8,.62,.4,1); b=n.new('ShaderNodeBsdfDiffuse'); b.inputs[0].default_value=(.7,.6,.45,1); s=n.new('ShaderNodeMixShader'); l.new(a.outputs[0],s.inputs[1]); l.new(b.outputs[0],s.inputs[2]); l.new(s.outputs[0],o.inputs[0]); MATS[m]=q
    torno([(.22,1.36),(.13,1.66),(.129,1.66),(.219,1.36)],p,MATS[m],56); torno([(0,-.03),(.025,-.01),(.03,.01),(.014,.05)],(x,y,z+1.48),luzidio('lampada','#ffc58a',38),16); luz.ponto((x,y,z+1.5),w,'#ffb067',.03)
def cabos(p0,n,sem,raio=.5):
    q=random.Random(sem)
    for k in range(n): r=raio*q.uniform(.75,1); a0=q.random()*6; tubo([(p0[0]+r*(1+.08*math.sin(3*a+k))*math.cos(a+a0),p0[1]+r*(1+.08*math.sin(2*a+k))*math.sin(a+a0),p0[2]+.008+.007*k) for a in (i*math.tau/16 for i in range(16))],.006,'preto',8,4,True)
def ferramentas(p,rz):
    """painel de ferramentas: cada uma no seu contorno"""
    ob=[caixa(2.1,.022,1.05,(0,0,0),'tampo',.004)]
    for z in (-.5,.5): ob.append(caixa(2.16,.034,.05,(0,-.004,z+.01*z),'nogueira',.004))
    I=[('handsaw_wood',-.72,.26,(0,math.pi/2*0,math.pi/2)),('rusted_hacksaw',-.68,-.05,(0,0,0)),('cross_pein_hammer',-.22,.18,(0,0,0)),('adjustable_wrench',.0,.2,(0,0,0)),('pliers',.18,.22,(0,0,0)),('screwdriver',.32,.22,(math.pi,0,0)),('vintage_hand_drill',.52,.14,(0,0,0)),('ratchet_wrench',.72,.2,(0,0,0)),('crowbar_01',.9,.1,(0,0,math.pi/2)),('combination_wrench',.12,-.12,(math.pi/2,0,0)),('combination_wrench',.22,-.12,(math.pi/2,0,0)),('combination_wrench',.32,-.12,(math.pi/2,0,0))]
    for n,x,z,r in I: ob.append(obj(n,(x,-.035,z),rot=r,pivo=True)); ob.append(tubo([(x,-.01,z+.06),(x,-.05,z+.06),(x,-.055,z+.075)],.003,'aco',8))
    for k in range(6): ob.append(caixa(.13,.10,.075,(-.86+k*.145,-.06,-.37),['ferrov','ferro','mogno'][k%3],.006))
    return grupo(ob,p,rz)
def letreiro(p,rz,w=3.9):
    if 'letreiro' not in MATS:
        m=bpy.data.materials.new('letreiro'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; b=n['Principled BSDF']; t=n.new('ShaderNodeTexImage'); t.image=bpy.data.images.load(AQUI+'/tex/letreiro.png'); l.new(t.outputs[0],b.inputs['Base Color']); l.new(t.outputs[1],b.inputs['Alpha']); b.inputs['Roughness'].default_value=.95; MATS['letreiro']=m
    return grupo([quadro(w,w/2.6,(0,0,0),MATS['letreiro'])],p,rz)
def cama(p,rz):
    ob=[caixa(1.45,2.05,.28,(0,0,.26),'mogno',.01),caixa(1.4,1.98,.2,(0,0,.46),'linho',.07,seg=4),caixa(1.52,1.35,.09,(0,-.28,.56),'la',.04,seg=4),caixa(1.52,.28,.1,(0,.33,.575),'linho',.04,seg=4)]
    for x in (-.36,.36): ob.append(caixa(.6,.36,.15,(x,.74,.62),'linho',.07,(.25,0,.05*x),seg=4))
    ob.append(caixa(1.5,.05,.95,(0,1.04,.5),'mogno',.012)); return grupo(ob,p,rz)

def montacargas(x=0.0,y=-.94):
    """o elevador de carga: grade pantográfica de ferro, cabine de zinco e o mostrador que diz o andar"""
    W,H,P=2.4,2.55,1.9; ob=[]; ad=ob.append
    for s in (-1,1): ad(caixa(.16,.2,H+.2,(x+s*(W/2+.08),y+.02,H/2+.1),'ferrov',.006)); ad(caixa(.04,P,H,(x+s*(W/2-.0),y-.25-P/2,H/2),'corrug',.004))
    ad(caixa(W+.32,.22,.26,(x,y+.02,H+.13),'ferrov',.006)); ad(caixa(W,.04,H,(x,y-.25-P,H/2),'corrug',.004)); ad(caixa(W,P+.3,.05,(x,y-P/2-.1,H+.02),'ferro',.004)); ad(caixa(W,P,.04,(x,y-.25-P/2,-.018),'tampo',.003)); ad(caixa(W,.24,.012,(x,y-.13,-.002),'ferro',.003))
    for k in range(9): ad(caixa(.03,.03,H,(x-W/2+.05+k*(W-.1)/8,y-.21-P,H/2),'ferro',.003))
    ad(tubo([(x-W/2+.05,y-.3-P+.12,1.0),(x+W/2-.05,y-.3-P+.12,1.0)],.02,'latao',14))
    # grade pantográfica, recolhida pela metade
    n=9; A=x-W/2+.03; L=W*.58; dx=L/n; g0=len(ob)
    for i in range(n+1): ad(caixa(.022,.02,H-.06,(A+i*dx,y-.06,H/2),'ferro',.003))
    for z0 in (.12,.92,1.72):
        for i in range(n):
            for s in (0,1): a,b=(A+i*dx,z0+(.7 if s else 0)),(A+(i+1)*dx,z0+(0 if s else .7)); ad(viga((a[0],y-.075-.012*s,a[1]),(b[0],y-.075-.012*s,b[1]),.006,.018,'ferro',.001)); 
            ad(torno([(.009,0),(.007,.008),(0,.01)],(A+(i+.5)*dx,y-.055,z0+.35),'latao',10,(-math.pi/2,0,0)))
    ad(caixa(.05,.05,.3,(A+n*dx+.03,y-.05,1.05),'latao',.01))
    for o in ob[g0:]: o['din']='grade'
    ad(caixa(W,.05,.03,(x,y-.06,H-.01),'ferro',.004))
    # mostrador de andares, em meia-lua
    zc=H+.40; c=[(.42*math.cos(math.pi*k/40),.42*math.sin(math.pi*k/40)) for k in range(41)]; g=chapa(c,.03,'latao'); g.location=(x,y+.12,zc); ad(g); g=chapa([(a*.93,b*.93+.006) for a,b in c],.008,'preto'); g.location=(x,y+.138,zc); ad(g)
    for k,t in enumerate(('3','2','1')):
        a=math.radians(35+55*k); cu=bpy.data.curves.new('n','FONT'); cu.body=t; cu.size=.13; cu.align_x='CENTER'; cu.align_y='CENTER'; cu.extrude=.002; o=bpy.data.objects.new('n',cu); bpy.context.scene.collection.objects.link(o); me=bpy.data.meshes.new_from_object(o); bpy.data.objects.remove(o); o=bpy.data.objects.new('andar'+t,me); bpy.context.scene.collection.objects.link(o); me.materials.clear(); me.materials.append(mat('latao')); o.location=(x-.30*math.cos(a),y+.146,zc+.30*math.sin(a)); o.rotation_euler=(math.pi/2,0,math.pi); ad(o)
    a=math.radians(145); ad(viga((x,y+.15,zc+.02),(x-.2*math.cos(a),y+.15,zc+.2*math.sin(a)),.004,.014,'cobre',.001)); ad(torno([(.03,0),(.022,.012),(0,.014)],(x,y+.146,zc+.02),'latao',20,(-math.pi/2,0,0)))
    ad(caixa(.12,.03,.24,(x+W/2+.42,y+.015,1.25),'latao',.006)); 
    for z,l in ((1.31,1),(1.19,0)): ad(torno([(.026,0),(.022,.014),(0,.016)],(x+W/2+.42,y+.03,z),luzidio('botao','#ffb45e',3) if l else 'preto',24,(-math.pi/2,0,0)))
    luz.ponto((x,y-1.1,H-.25),55,'#ffc07a',.04); torno([(0,-.05),(.028,-.02),(.03,.0),(.014,.04)],(x,y-1.1,H-.1),luzidio('lampada','#ffc58a',38),16); return ob
def espada(p,rz):
    ob=[caixa(1.75,.03,.24,(0,0,0),'mogno',.01)]; ob.append(obj('antique_estoc',(-.2,-.05,0),rot=(0,math.pi/2,0),pivo=True))
    for x in (-.25,.5): ob.append(tubo([(x,-.01,-.03),(x,-.06,-.035),(x,-.075,-.01)],.005,'latao',10,4))
    return grupo(ob,p,rz)
