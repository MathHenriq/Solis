import sys,json,kit; from kit import *; import pal, predio as p
W,H,N,saida=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
limpar(); P=pal.base(); P.update(ceu={'c':'#000','e':2.6,'ec':'#bfe0ff'},sol_e={'c':'#ffb23e','e':5},anel={'c':'#ffd27a','e':2.5},cor_atlas_e={'c':'#3f82f2','e':3},cor_nexus_e={'c':'#8f5cf5','e':3},cor_athena_e={'c':'#26b586','e':3},fundo={'c':'#f3b77c','r':.9}); PAL.update(P)
p.predio(); p.gente(); caixa(300,300,.1,z=-.66,m='fundo',b=0)
luz('SUN',0,0,9,4.2,'#ffe2b8',.045,rx=38,ry=-32,rz=0); mundo('#cfe0ff',.75); luz('POINT',.3,-2.3,1.34,60,'#ffb860',.24)
camera_iso((0,0,.35),21.6); render(saida,W,H,N,exp=.05); json.dump(projetar(p.ROT),open(saida+'.json','w'),ensure_ascii=False)
print(sum(len(o.data.polygons) for o in bpy.data.objects if o.type=='MESH'),len(bpy.data.objects))
