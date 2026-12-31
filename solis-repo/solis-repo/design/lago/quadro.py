import sys,time,os; A=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[A,A+'/../cidade',A+'/../casa',A+'/../galpao']; import bpy,math,importlib.util
from mathutils import Vector as V
# python quadro.py partes.blend,... W H amostras saida_#.png cams fase [exposição a mais]
sp=importlib.util.spec_from_file_location('quadro_vila',A+'/../cidade/quadro.py'); qv=importlib.util.module_from_spec(sp); sp.loader.exec_module(qv); junta=qv.junta
CAM={'pier':((-1.2,-3.2,2.35),(3.6,-106,4.6),29),'ar':((-106,-30,60),(12,-55,-4),27),'mapa':((8,-52,215),(8,-51.9,0),40),'praca':((20.6,-91.6,1.8),(11.6,-108,8.4),19),'casas':((-41.5,-70.5,2.1),(-33,-97,3.6),26),'volta':((29,-91.5,1.9),(-2,2,3.2),40),'predio':((9.0,-70,5.0),(12.4,-106.3,12.6),23)}
FASES={'tarde':('kloppenheim_06_puresky',None,.75,1.0,(150,24,9.0,'#ffc48c'),.7,.15,0,0,(.45,.52),1,5700),
 'azul':('qwantani_dusk_1_puresky',150,.30,1.2,None,1.15,.95,.0014,0,(.42,.48),1,5300),
 'mapa':('syferfontein_1d_clear_puresky',None,1.0,1.0,(150,38,9,'#ffe8c8'),.35,-.1,0,0,(.5,.6),1,0)}
if __name__=='__main__':
    a=sys.argv; W,H,am=map(int,a[2:5]); qv.junta(a[1]); import luz,clima; clima.FASES.update(FASES); clima.neblina.__defaults__=(((-75,90),(-128,9),(-1,16)),); ex=clima.aplica(a[7],[])+(float(a[8]) if len(a)>8 else 0); s=bpy.context.scene; s.cycles.use_light_tree=True; s.cycles.debug_use_compact_bvh=True; s.render.use_simplify=True; s.cycles.texture_limit_render='1024'      # sem isto a foto grande passa de 15 GB e o sistema mata o processo no fim
    for c in a[6].split(','): t=time.time(); luz.camera(*CAM[c]); bpy.context.scene.camera.data.clip_end=2000; luz.render(os.path.abspath(a[5].replace('#',f'{c}_{a[7]}')),W,H,am,ex); print(c,a[7],round(time.time()-t,1),flush=True)
