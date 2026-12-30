import sys,time,os; A=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[A,A+'/../cidade',A+'/../casa',A+'/../galpao']; t=time.time()
from nucleo import *; import luz,fora,casa,lago
# python prova.py saida.blend partes (predio, casas, chao, psia, volta, verde, mata): cada pedaço num processo, ao mesmo tempo
sai=sys.argv[1]; q=random.Random(3); limpa(); pt=sys.argv[2].split(','); d=lambda n:print(n,round(time.time()-t,1),len(bpy.data.objects),flush=True)
if 'predio' in pt: lago.predio(); d('predio')
if 'casas' in pt: lago.casas(); d('casas')
if 'praca' in pt: lago.praca(); lago.volta(); d('praca')
if 'chao' in pt: lago.chao(); fora.montanhas(); d('chao')
if 'psia' in pt:
    import dentro; casa.monta(); dentro.pier(); dentro.fumaca(); [luz.ponto(p,w,'#ffb469',.12) for p,w in (((-2.6,3.4,1.9),160),((2.2,3.0,1.9),160),((0,3.5,4.2),120),((1.0,-1.6,2.2),25))]; d('psia')
if 'verde' in pt: lago.verde(q); d('verde')
if 'mata' in pt: lago.mata(q); d('mata')
n=os.path.basename(sai)[:-6]; c=bpy.data.collections.new(n); bpy.context.scene.collection.children.link(c); T=list(bpy.context.scene.collection.objects)
for o in T: c.objects.link(o)
for o in T: bpy.context.scene.collection.objects.unlink(o)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sai),compress=False); d('salvo')
