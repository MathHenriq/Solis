import sys,json; from kit import *; import pal, predio as p
W,H,N,saida=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
limpar(); P=pal.base(); d=lambda c,**k:{'c':c,**k}
P.update(chao=d('#6d6761',r=.2,proc='concreto'),ripa=d('#9a6238',r=.45,proc='madeira'),caixilho=d('#1b1d22',r=.35,m=.8),vidro=d('#f2f7fa',r=.01,proc='vidro',f=.2,min=.03),fita=d('#ffd2a0',e=14),predio1=d('#20263f',r=.5),predio2=d('#2c3050',r=.5),sol_e=d('#ffab3a',e=9),anel=d('#ffc46b',e=4),cor_atlas_e=d('#3f82f2',e=6),cor_nexus_e=d('#8f5cf5',e=6),cor_athena_e=d('#26b586',e=6),solzao=d('#ffc27a',e=90),agua=d('#26334f',r=.08),jan=d('#ffc77a',e=5),pedra=d('#4a4642',r=.6,proc='concreto'))
for k in ('tela_codigo','tela_term','tela_graf','tela_web','tela_doc','tela_ok','tela_missoes','tela_rede','tela_testes'): P[k]={**P[k],'e':P[k]['e']*1.4}
def _janelas(m,b,dd):
    n,l=m.node_tree.nodes,m.node_tree.links; g=n.new('ShaderNodeNewGeometry'); dv=n.new('ShaderNodeVectorMath'); dv.operation='DIVIDE'; dv.inputs[1].default_value=(1.3,1.3,1.9); l.new(g.outputs['Position'],dv.inputs[0])
    fl=n.new('ShaderNodeVectorMath'); fl.operation='FLOOR'; l.new(dv.outputs[0],fl.inputs[0]); wn=n.new('ShaderNodeTexWhiteNoise'); l.new(fl.outputs[0],wn.inputs[0]); fr=n.new('ShaderNodeVectorMath'); fr.operation='FRACTION'; l.new(dv.outputs[0],fr.inputs[0]); s=n.new('ShaderNodeSeparateXYZ'); l.new(fr.outputs[0],s.inputs[0])
    def op(o,a,v):
        q=n.new('ShaderNodeMath'); q.operation=o; l.new(a,q.inputs[0]); (l.new(v,q.inputs[1]) if hasattr(v,'links') else setattr(q.inputs[1],'default_value',v)); return q.outputs[0]
    f=op('MULTIPLY',op('MULTIPLY',op('GREATER_THAN',wn.outputs[0],.62),op('LESS_THAN',s.outputs[0],.62)),op('LESS_THAN',s.outputs[2],.55)); l.new(op('MULTIPLY',f,1.7),b.inputs['Emission Strength']); b.inputs['Emission Color'].default_value=hexa('#ffb866')
PROC['janelas']=_janelas
for k in ('predio1','predio2'): P[k]['proc']='janelas'
PAL.update(P)
caixa(18,16,.3,0,2,-.3,'chao',b=0); caixa(18,16,.12,0,2,3.75,'preto',b=0)
for i in range(58): caixa(.1,15.5,.16,-8.6+i*.3,2,3.55,'ripa',b=.004)
for x in (-5.4,0,5.4): caixa(.09,14,.04,x,2,3.52,'fita',b=0); luz('AREA',x,1.5,3.45,170,'#ffd9b0',.4,tam2=11)
# a parede de vidro
for i in range(9): caixa(.07,.16,3.6,-8.8+i*2.2,9.6,0,'caixilho',b=.008)
for z in (0,2.75,3.5): caixa(17.8,.12,.07,0,9.6,z,'caixilho',b=.006)
caixa(17.6,.02,3.5,0,9.6,0,'vidro',b=0); caixa(.25,16,3.6,-9,2,0,'pedra',b=0)
for i in range(7): caixa(.07,.16,3.6,8.9,-3+i*2.1,0,'caixilho',b=.008)
caixa(.02,14,3.5,8.9,3.4,0,'vidro',b=0)
# o time
caixa(6.2,3.4,.02,-4.9,5.6,0,'tapete',b=.006); mesa(-6.2,5.7,180,1.9,telas=('tela_web','tela_graf'),sem=3); 
with em(-6.2,6.42,0,180): cadeira()
with em(-6.2,6.4,-.07,180): pessoa('atlas',0,0,0,'sentado',s=1.18)
mesa(-3.4,4.9,0,2.1,telas=('tela_codigo','tela_term','tela_codigo'),sem=14)
with em(-3.4,4.12): cadeira(cor='preto')
with em(-3.4,4.16,-.07): pessoa('nexus',0,0,0,'sentado',s=1.18)
torno([(0,0),(2.1,0),(2.12,.01),(2.1,.02),(0,.02)],'tapete4',1.0,4.4,0,seg=96); p.nucleo(1.0,4.4,s=1.12); luz('POINT',1.0,4.4,1.5,130,'#ffa545',.27)
for a in (20,150,236,320): p.banqueta(1.0+1.65*math.cos(math.radians(a)),4.4+1.65*math.sin(math.radians(a)),'destaque')
pessoa('manager',-.75,5.3,-128,'aponta',s=1.2); pessoa('athena',2.5,2.7,150,'anda',s=1.2); pessoa('sentinel',2.9,5.4,125,'tablet',s=1.2)
with em(-8.8,3.4,0,90): caixa(3.6,.08,2.0,z=.85,m='preto',b=.03); painel(3.45,1.9,0,-.045,1.85,'tela_missoes')
sofa(6.6,4.2,-90,2.3); torno([(0,.33),(.46,.33),(.48,.35),(.46,.37),(0,.37)],'madeira',5.1,4.2); caneca(5.0,4.1,.37,'destaque'); papeis(5.25,4.3,.37,3,8); caixa(3,3,.02,5.7,4.2,0,'tapete2',b=.006)
estante(-8.75,.2,90,2.2,2.3,sem=5); planta(-8.1,8.6,1.7,0,sem=4); planta(7.9,7.9,1.5,2,sem=7); planta(-1.6,8.6,1.4,0,sem=9); planta(4.0,8.7,1.3,1,sem=12); planta(8.0,.6,1.6,0,sem=15)
lampada_teto(-6.2,5.6,2.35,.3,1.15); lampada_teto(-3.4,5.0,2.35,.3,1.15); lampada_teto(5.6,4.2,2.2,.36,1.3)
# a cidade e a baía, com o sol no horizonte
R=random.Random(12); caixa(3000,3000,1,0,1500,-62,'agua',b=0)
for i in range(230):
    y=R.uniform(70,330); x=R.uniform(-1,1)*(y*1.0+30); 
    if abs(x-y*.17)<y*.12+6 and y>120: continue
    h=R.uniform(18,56)*(1.25 if R.random()<.15 else 1); w=R.uniform(7,15); caixa(w,w,h,x,y,-61,R.choice(['predio1','predio2']),b=0)
w=mundo(); n,l=w.node_tree.nodes,w.node_tree.links; tc=n.new('ShaderNodeTexCoord'); se=n.new('ShaderNodeSeparateXYZ'); l.new(tc.outputs['Generated'],se.inputs[0]); r=n.new('ShaderNodeValToRGB'); e=r.color_ramp.elements; e[0].position=0; e[0].color=hexa('#ff9a52'); e[1].position=.62; e[1].color=hexa('#2a3f86')
for q,c in ((.04,'#ffb36b'),(.12,'#f58a6a'),(.25,'#b0628f'),(.4,'#5a509a')): k=e.new(q); k.color=hexa(c)
l.new(se.outputs[2],r.inputs[0]); bg=next(x for x in n if x.type=='BACKGROUND'); l.new(r.outputs[0],bg.inputs[0]); bg.inputs[1].default_value=1.0
bola(40,-250,1700,16,'solzao',seg=48); luz('SUN',0,0,9,5.5,'#ffa860',.02,rx=-82,rz=-10)
camera((-.9,-3.0,1.72),(-.75,6,.92),25.5); render(saida,W,H,N,exp=.4)
json.dump(projetar({'Manager · Gerente':(-.75,5.3,1.98),'Atlas · Pesquisador':(-6.2,6.4,1.85),'Nexus · Desenvolvedor':(-3.4,4.16,1.85),'Athena · Documentadora':(2.5,2.7,2.1),'Sentinel · Revisor':(2.9,5.4,1.95)}),open(saida+'.json','w'),ensure_ascii=False)
