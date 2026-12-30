import sys,time,os; A=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[A,A+'/../casa',A+'/../galpao']; t=time.time()
from nucleo import *; import luz,fora,casa,vila,londres
# python prova.py saida.blend partes (norte, sul, cabeceira, rua, chao, lago, verde, mata): a rua se monta em pedaços, ao mesmo tempo
sai=sys.argv[1]; q=random.Random(3); limpa(); pt=sys.argv[2].split(','); d=lambda n:print(n,round(time.time()-t,1),len(bpy.data.objects),flush=True)
for n in ('norte','sul','cabeceira'):
    if n in pt: getattr(londres,n)(); d(n)
if 'rua' in pt: vila.rua(); londres.enfeita(); d('rua')
if 'chao' in pt: vila.chao(); fora.agua(); fora.montanhas(); d('chao')
if 'lago' in pt:
    import dentro; casa.monta(); dentro.pier(); dentro.fumaca(); [luz.ponto(p,w,'#ffb469',.12) for p,w in (((-2.6,3.4,1.9),160),((2.2,3.0,1.9),160),((0,3.5,4.2),120),((1.0,-1.6,2.2),25))]; d('lago')
if 'mata0' in pt: vila.mata(q,0); d('mata0')
if 'verde' in pt: vila.verde(q); d('verde')
if 'mata' in pt: vila.mata(q); d('mata')
n=os.path.basename(sai)[:-6]; c=bpy.data.collections.new(n); bpy.context.scene.collection.children.link(c); T=list(bpy.context.scene.collection.objects)
for o in T: c.objects.link(o)
for o in T: bpy.context.scene.collection.objects.unlink(o)
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sai),compress=False); d('salvo')
