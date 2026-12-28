import sys,json; from kit import *; import pal, predio as p
W,H,N,saida=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
limpar(); P=pal.base(); d=lambda c,**k:{'c':c,**k}
P.update(casco=d('#e9ebf0',r=.32,coat=.4),casco2=d('#9aa3b8',r=.35,m=.6),piso=d('#3b4256',r=.3,m=.3),pisoc=d('#cfd4df',r=.35),vidro=d('#e6f3ff',r=.02,proc='vidro',f=.35,min=.03),sol_e=d('#ffab3a',e=16),anel=d('#ffc46b',e=7),cor_atlas_e=d('#3f82f2',e=9),cor_nexus_e=d('#8f5cf5',e=9),cor_athena_e=d('#26b586',e=9),madeira=d('#dfe3ec',r=.35),gaveta=d('#f2f4f8',r=.35),painelsolar=d('#2b4bb8',r=.35,m=.3,coat=.6),destaque=d('#ff9a3c',r=.4),estofado=d('#39476b',r=.8))
A={'manager':'#ffb02e','atlas':'#3f8cff','nexus':'#9a5cff','athena':'#22d49a','sentinel':'#ff5566'}
for k,c in A.items(): P['fita_'+k]=d(c,e=14); P['tap_'+k]=d(c,r=.95,proc='tapete')
for k in ('tela_codigo','tela_term','tela_graf','tela_web','tela_doc','tela_ok','tela_missoes','tela_rede','tela_testes'): P[k]={**P[k],'e':P[k]['e']*2}
P['solzao']=d('#ffd9a0',e=120)
PAL.update(P)
def capsula(x,y,r,q,ra=2.5):
    with em(x,y,0,r):
        torno([(0,-1.5),(.5,-1.5),(.8,-1.2),(ra*.72,-.75),(ra+.2,-.3),(ra+.3,-.05),(ra+.3,.1),(ra+.22,.16),(ra+.06,.16),(ra+.04,.0),(0,0)],'casco',seg=96)
        torno([(ra+.045,.03),(ra+.02,.03),(ra+.02,.07),(ra+.045,.07)],'fita_'+q,seg=96); torno([(ra+.225,-.34),(ra+.265,-.34),(ra+.285,-.27),(ra+.23,-.27)],'fita_'+q,seg=96)
        torno([(0,.0),(ra,.0),(ra,.012),(0,.012)],'piso',seg=96); torno([(0,.012),(ra*.72,.012),(ra*.72,.03),(0,.03)],'tap_'+q,seg=96)
        # a parede de trás e a cúpula cortada ao meio
        N=40; bm=bmesh.new(); vs=[]
        for i in range(N+1):
            a=math.radians(-8+196*i/N); vs.append([bm.verts.new(((ra+.12)*math.cos(a)*f,(ra+.12)*math.sin(a)*f,h)) for f,h in ((1,.16),(1.0,.8),(.97,1.4),(.86,2.0),(.66,2.45))])
        for a,b in zip(vs,vs[1:]):
            for k in range(4): bm.faces.new((a[k],b[k],b[k+1],a[k+1]))
        me=bpy.data.meshes.new('cupula'); bm.to_mesh(me); bm.free(); o=_o('cupula',me,'vidro')
        for i in range(0,9):
            a=math.radians(-8+196*i/8); tubo([((ra+.12)*math.cos(a)*f,(ra+.12)*math.sin(a)*f,h) for f,h in ((1,.16),(1.0,.8),(.97,1.4),(.86,2.0),(.66,2.45))],.035,'casco')
        for f,h in ((1.0,.8),(.66,2.45)): tubo([((ra+.12)*math.cos(math.radians(-8+196*i/24))*f,(ra+.12)*math.sin(math.radians(-8+196*i/24))*f,h) for i in range(25)],.035,'casco')
        yield_(q)
        luz('AREA',0,0,2.6,60,'#fff4e6',1.6); luz('POINT',0,1.6,2.0,25,A[q],.3)
import kit; _o=kit._obj
def yield_(q):
    if q=='manager':
        with em(0,1.75): caixa(2.5,.08,1.5,z=.55,m='preto',b=.03); painel(2.4,1.38,0,-.045,1.3,'tela_missoes')
        mesa(.2,-.55,180,1.7,telas=(),extras=True); pessoa('manager',-1.0,.75,-60,'aponta',s=1.2); planta(1.75,.7,.9,0,sem=2)
    elif q=='atlas':
        mesa(0,.0,180,1.8,telas=('tela_web','tela_graf'))
        with em(0,.78,0,180): cadeira()
        with em(0,.74,-.07,180): pessoa('atlas',0,0,0,'sentado',s=1.18)
        p.telescopio(-1.6,1.1,60); estante(1.35,1.75,-25,1.1,1.7,sem=2,n=4)
    elif q=='nexus':
        mesa(0,.95,0,2.1,telas=('tela_codigo','tela_term','tela_codigo'))
        with em(0,.15): cadeira(cor='preto')
        with em(0,.2,-.07): pessoa('nexus',0,0,0,'sentado',s=1.18)
        rack(-1.75,.95,35,1.7); planta(1.8,.5,.9,1,sem=4)
    elif q=='athena':
        estante(-.75,1.8,8,1.3,1.8,sem=11,n=4); estante(.75,1.8,-8,1.3,1.8,sem=12,n=4); mesa(1.0,-.2,115,1.3,.7,telas=('tela_doc',)); pessoa('athena',-.5,.1,190,'anda',s=1.2)
    else:
        p.bancada_teste(0,.9,0); pessoa('sentinel',-.5,-.25,175,'tablet',s=1.2); 
        with em(0,1.95): caixa(2.0,.07,1.15,z=1.15,m='preto',b=.03); painel(1.9,1.05,0,-.04,1.72,'tela_testes')
def ponte(x0,y0,x1,y1):
    L=math.hypot(x1-x0,y1-y0); a=math.degrees(math.atan2(y1-y0,x1-x0))
    with em((x0+x1)/2,(y0+y1)/2,0,a):
        caixa(L,1.15,.14,z=-.12,m='casco',b=.03); caixa(L,.9,.02,z=.02,m='piso',b=0)
        for s in (-1,1):
            caixa(L,.03,.025,0,s*.47,.03,'anel',b=0); tubo([(-L/2,s*.55,.62),(L/2,s*.55,.62)],.022,'casco2',suave=False)
            for i in range(5): tubo([(-L/2+L*(i+.5)/5,s*.55,0),(-L/2+L*(i+.5)/5,s*.55,.62)],.014,'casco2',suave=False)
R=6.6; pos=[]
for i,q in enumerate(['manager','athena','sentinel','nexus','atlas']):
    a=math.radians(90-72*i); x,y=R*math.cos(a),R*math.sin(a); pos.append((q,x,y)); f=(R-2.75)/R; g=2.35/R; ponte(x*g,y*g,x*f,y*f); capsula(x,y,{'manager':0,'athena':-22,'sentinel':-38,'nexus':38,'atlas':22}[q],q)
torno([(0,-1.9),(.6,-1.9),(1,-1.5),(1.7,-.8),(2.35,-.35),(2.5,-.05),(2.5,.08),(2.42,.12),(2.3,.12),(2.28,.01),(0,.01)],'casco',seg=96); torno([(0,.01),(2.28,.01),(2.28,.025),(0,.025)],'piso',seg=96); torno([(2.29,.03),(2.26,.03),(2.26,.07),(2.29,.07)],'anel',seg=96); p.nucleo(0,0,s=1.15)
for a in (20,92,164,236,308): p.banqueta(1.7*math.cos(math.radians(a)),1.7*math.sin(math.radians(a)),'destaque')
luz('POINT',0,0,1.55,260,'#ffa545',.28)
tubo([(0,0,-1.8),(0,0,-3.0)],.34,'casco2',suave=False); torno([(0,-3.9),(.75,-3.9),(.8,-3.8),(.5,-3.0),(.34,-2.8),(0,-2.8)],'casco'); torno([(0,-3.93),(.62,-3.93),(.62,-3.91),(0,-3.91)],'anel')
for s in (-1,1):
    with em(s*13.6,3.2,-.6,s*-8):
        tubo([(-s*4.4,0,0),(s*3.4,0,0)],.09,'casco2',suave=False)
        for k in range(5): caixa(1.35,4.2,.05,-2.0*s+s*k*1.5,0,.0,'painelsolar',b=.01); [caixa(1.35,.025,.07,-2.0*s+s*k*1.5,-1.8+j*.6,0,'casco2',b=0) for j in range(7)]
# o planeta e a aurora no horizonte
m=bpy.data.materials.new('planeta'); m.use_nodes=True; n,l=m.node_tree.nodes,m.node_tree.links; b=next(x for x in n if x.type=='BSDF_PRINCIPLED'); tc=n.new('ShaderNodeTexCoord')
no=n.new('ShaderNodeTexNoise'); no.inputs['Scale'].default_value=9; no.inputs['Detail'].default_value=14; no.inputs['Distortion'].default_value=.4; l.new(tc.outputs['Object'],no.inputs['Vector']); r=n.new('ShaderNodeValToRGB'); e=r.color_ramp.elements; e[0].position=.46; e[0].color=hexa('#0b2f6b'); e[1].position=.62; e[1].color=hexa('#6b7a4a'); k=e.new(.5); k.color=hexa('#1c6fa8'); k=e.new(.53); k.color=hexa('#3f7a4c'); l.new(no.outputs[0],r.inputs[0])
nu=n.new('ShaderNodeTexNoise'); nu.inputs['Scale'].default_value=22; nu.inputs['Detail'].default_value=15; nu.inputs['Distortion'].default_value=1.3; nu.inputs['Roughness'].default_value=.62; l.new(tc.outputs['Object'],nu.inputs['Vector']); rr=n.new('ShaderNodeValToRGB'); rr.color_ramp.elements[0].position=.5; rr.color_ramp.elements[1].position=.68; l.new(nu.outputs[0],rr.inputs[0])
mx=n.new('ShaderNodeMix'); mx.data_type='RGBA'; l.new(rr.outputs[0],mx.inputs[0]); l.new(r.outputs[0],mx.inputs[6]); mx.inputs[7].default_value=(1,1,1,1); l.new(mx.outputs[2],b.inputs['Base Color']); b.inputs['Roughness'].default_value=.55
RP=900; centro=(40,60,-RP-12)
o=bola(1,*centro,m=None,sx=RP,sy=RP,sz=RP,seg=256); o.data.materials.append(m)
for f,c,e_,ex in ((1.003,'#8cc8ff',3.2,20),(1.008,'#2f7dff',.8,13)):
    m2=bpy.data.materials.new('ar'); m2.use_nodes=True; n,l=m2.node_tree.nodes,m2.node_tree.links; n.clear(); lw=n.new('ShaderNodeLayerWeight'); lw.inputs[0].default_value=.5; pw=n.new('ShaderNodeMath'); pw.operation='POWER'; pw.inputs[1].default_value=ex; l.new(lw.outputs[1],pw.inputs[0]); cr=n.new('ShaderNodeValToRGB'); q=cr.color_ramp.elements; q[0].position=0; q[1].position=.72; q[1].color=(1,1,1,1); z=q.new(1); z.color=(0,0,0,1); l.new(pw.outputs[0],cr.inputs[0]); em_=n.new('ShaderNodeEmission'); em_.inputs[0].default_value=hexa(c); mu=n.new('ShaderNodeMath'); mu.operation='MULTIPLY'; mu.inputs[1].default_value=e_; l.new(cr.outputs[0],mu.inputs[0]); l.new(mu.outputs[0],em_.inputs[1]); tr=n.new('ShaderNodeBsdfTransparent'); ad=n.new('ShaderNodeAddShader'); l.new(em_.outputs[0],ad.inputs[0]); l.new(tr.outputs[0],ad.inputs[1]); ou=n.new('ShaderNodeOutputMaterial'); l.new(ad.outputs[0],ou.inputs[0])
    o=bola(1,*centro,m=None,sx=RP*f,sy=RP*f,sz=RP*f,seg=256); o.data.materials.append(m2)
w=mundo('#05070f',1); n,l=w.node_tree.nodes,w.node_tree.links; vo=n.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value=190; tc=n.new('ShaderNodeTexCoord'); l.new(tc.outputs['Generated'],vo.inputs['Vector']); r=n.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].position=0; r.color_ramp.elements[0].color=(3,3,3.4,1); r.color_ramp.elements[1].position=.075; r.color_ramp.elements[1].color=(.004,.006,.018,1); l.new(vo.outputs[0],r.inputs[0]); l.new(r.outputs[0],next(x for x in n if x.type=='BACKGROUND').inputs[0])
luz('SUN',0,0,30,5,'#ffcf9a',.01,rx=-84,rz=-14); luz('SUN',0,0,30,.5,'#9fbcff',.2,rx=40,rz=20); luz('AREA',0,-13,11,1500,'#cfdcff',10,rx=52); o=bola(9,120,640,-94,'solzao',seg=48)
camera((0,-23.5,10.4),(0,0,.9),35); render(saida,W,H,N,exp=.15,look='AgX - High Contrast')
json.dump(projetar({k:(x,y,2.35) for k,(q,x,y) in zip(['Manager · Gerente','Athena · Documentadora','Sentinel · Revisor','Nexus · Desenvolvedor','Atlas · Pesquisador'],pos)}),open(saida+'.json','w'),ensure_ascii=False)
