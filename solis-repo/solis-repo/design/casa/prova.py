import sys,time,os; sys.path[:0]=[os.path.dirname(os.path.abspath(__file__)),os.path.join(os.path.dirname(os.path.abspath(__file__)),'../galpao')]; t=time.time()
from nucleo import *; import luz,fora,casa
# python prova.py saida.blend partes
sai=sys.argv[1]; q=random.Random(3); limpa(); pt=sys.argv[2].split(',')
if 'casa' in pt: casa.monta(); print('casa',round(time.time()-t,1),len(bpy.data.objects))
if 'dentro' in pt: import dentro; dentro.monta(); print('dentro',round(time.time()-t,1),len(bpy.data.objects))
if 'chao' in pt: fora.terreno(); fora.agua(); fora.montanhas(); print('chao',round(time.time()-t,1))
if 'verde' in pt: fora.chaoverde(q); print('verde',round(time.time()-t,1))
if 'mata' in pt: fora.floresta(q); print('mata',round(time.time()-t,1))
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sai),compress=False); print('salvo',round(time.time()-t,1),sum(len(o.data.polygons) for o in bpy.data.objects if o.type=='MESH'))
