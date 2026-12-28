import sys,json; from kit import *; import pal, predio as p
W,H,N,saida=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
limpar(); P=pal.base(); B={'c':'#f1efec','r':.42}
cor={k:v for k,v in P.items() if k.startswith(('cor_','cabelo_','calca_','olho','brilho','bochecha','tela_'))}
for k in list(P): P[k]=dict(B)
P.update({k:v for k,v in cor.items()}); P.update(preto={'c':'#dcd9d5','r':.4},metal={'c':'#e4e1dd','r':.3},vidro={'c':'#ffffff','r':.05,'proc':'vidro'},sol_e={'c':'#ff9a2e','e':6},anel={'c':'#ffb45c','e':3},cor_atlas_e={'c':'#3f82f2','e':3},cor_nexus_e={'c':'#8f5cf5','e':3},cor_athena_e={'c':'#26b586','e':3},ceu={'c':'#ffffff','e':.9},fundo={'c':'#dcd8d3','r':.6},lampada={'c':'#ffffff','e':1},led1={'c':'#8f5cf5','e':5},led2={'c':'#8f5cf5','e':5},led3={'c':'#8f5cf5','e':5})
# só quem trabalha tem cor: Atlas, Nexus e o Gerente; Athena e Sentinel, parados, são porcelana
for q in ('athena','sentinel'):
    for k in ('cor_','cabelo_','calca_','pele_'): P[k+q]={'c':'#e9e6e2','r':.4}
for k in ('tela_doc','tela_ok','tela_testes'): P[k]={'c':'#d9d6d2','r':.3}
P.update(tapete={'c':'#a9c8ff','r':.95,'proc':'tapete'},tapete5={'c':'#cbb5ff','r':.95,'proc':'tapete'},tapete2={'c':'#ffd79a','r':.95,'proc':'tapete'},tapete3=dict(B),piso={'c':'#d9d5d0','r':.35},pisoclaro={'c':'#dedad5','r':.35},concreto={'c':'#d2cec9','r':.4})
PAL.update(P); p.predio(); p.gente(); caixa(300,300,.1,z=-.66,m='fundo',b=0)
luz('SUN',0,0,9,2.6,'#fff1df',.09,rx=38,ry=-32); mundo('#eef3ff',.8); luz('POINT',.3,-2.3,1.34,70,'#ff9a3a',.24); luz('AREA',-5.5,3.2,2.6,45,'#5a98ff',1.5); luz('AREA',-6,-2.6,2.6,45,'#8f5cf5',1.5); luz('AREA',-.2,3.9,2.8,40,'#ffb347',1.5)
camera_iso((0,0,.35),21.6); render(saida,W,H,N,exp=.0); json.dump(projetar(p.ROT),open(saida+'.json','w'),ensure_ascii=False)
