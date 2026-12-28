import sys,json; from kit import *; import pal, predio as p
W,H,N,saida=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
limpar(); P=pal.base(); d=lambda c,**k:{'c':c,**k}
P.update(parede=d('#2a3050',r=.6),topo=d('#3b4470',r=.4),base=d('#161a30',r=.35),piso=d('#3a2d3a',r=.16,proc='concreto'),pisoclaro=d('#2e3152',r=.14,proc='concreto'),concreto=d('#262b45',r=.14,proc='concreto'),
 tapete=d('#1d3a6e',r=.95,proc='tapete'),tapete2=d('#5e2a3f',r=.95,proc='tapete'),tapete3=d('#14504a',r=.95,proc='tapete'),tapete5=d('#3a2a78',r=.95,proc='tapete'),tapete6=d('#5e2a3f',r=.95,proc='tapete'),tapete4=d('#2c325c',r=.95,proc='tapete'),madeira=d('#6b4334',r=.35,proc='madeira'),gaveta=d('#39406a',r=.4),ceu=d('#000',e=.5,ec='#28407c'),
 sol_e=d('#ffab3a',e=14),anel=d('#ffc46b',e=6),cor_atlas_e=d('#3f82f2',e=9),cor_nexus_e=d('#8f5cf5',e=9),cor_athena_e=d('#26b586',e=9),lampada=d('#ffc98a',e=40),fundo=d('#0c1024',r=.3),
 fita_o=d('#ff9a3c',e=11),fita_a=d('#3f8cff',e=11),fita_r=d('#a05cff',e=11),fita_v=d('#22e0a0',e=8),fita_c=d('#ff5a6a',e=9),sofa=d('#b04a5c',r=.85,sheen=.4),estofado=d('#46548c',r=.8))
for k in ('tela_codigo','tela_term','tela_graf','tela_web','tela_doc','tela_ok','tela_missoes','tela_rede','tela_testes'): P[k]={**P[k],'e':P[k]['e']*2.6}
PAL.update(P); p.predio(); [luz('POINT',x,y,1.95,42,'#ffc98a',.08) for x,y in ((-5.4,3.2),(-.2,3.0),(5.8,3.2),(-5.8,-2.6))]; p.gente(); caixa(300,300,.1,z=-.66,m='fundo',b=0)
f=lambda w,x,y,z,m,r=0:caixa(w,.035,.035,x,y,z,m,b=0,r=r)
f(5.2,-5.3,5.97,2.6,'fita_a'); f(5.4,.2,5.97,2.6,'fita_o'); f(4.8,5.5,5.97,2.6,'fita_v'); f(5,-7.97,3.5,2.6,'fita_a',90); f(6.9,-7.97,-2.5,2.6,'fita_r',90)
f(16.4,0,-6.22,-.1,'fita_o'); f(12.4,8.22,0,-.1,'fita_o',90); f(3.4,6.3,.9,.12,'fita_c'); f(3.6,6.2,-2.42,.12,'fita_c'); f(3.7,-2.68,-4.1,.14,'fita_r',90)
for x,y,c,w in ((-5.4,3.2,'#4a90ff',330),(.2,3.2,'#ffab5c',330),(5.6,3.2,'#2fe0a8',240),(-5.6,-2.6,'#9a62ff',420),(6.2,-1,'#ff6a72',260),(5.7,-4.4,'#ffb070',240)): luz('AREA',x,y,3.4,w,c,2.2)
luz('POINT',.3,-2.3,1.34,620,'#ffa545',.24); luz('SUN',0,0,9,1.1,'#7f9cff',.1,rx=35,ry=-30); mundo('#33437e',.8); camera_iso((0,0,.35),21.6)
# névoa fina: os cones de luz aparecem
if '--nevoa' in sys.argv:
    o=caixa(17,13,4,0,0,-.4,'fundo',b=0); o.data.materials.clear(); m=bpy.data.materials.new('nevoa'); m.use_nodes=True; n=m.node_tree.nodes; n.clear(); v=n.new('ShaderNodeVolumePrincipled'); v.inputs['Density'].default_value=.018; ou=n.new('ShaderNodeOutputMaterial'); m.node_tree.links.new(v.outputs[0],ou.inputs['Volume']); o.data.materials.append(m)
render(saida,W,H,N,exp=.45); json.dump(projetar(p.ROT),open(saida+'.json','w'),ensure_ascii=False)
