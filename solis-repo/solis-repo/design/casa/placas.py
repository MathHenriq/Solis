"""As árvores de longe: cada variação fotografada de doze lados, já com o sol e o céu do lugar, uma folha por variação.
Uma placa sempre virada pra quem olha mostra a foto do lado certo. Por isso a árvore de longe não gira: o sol fica no lugar.
   placas.py <amostras>  -> out/vivo/tex/placa0..5.png (as folhas), placas.json (o tamanho de cada uma) e mata.bin (onde fica cada árvore)"""
import sys,os,json,time; sys.path[:0]=[os.path.dirname(os.path.abspath(__file__)),os.path.join(os.path.dirname(os.path.abspath(__file__)),'../galpao')]; import bpy,math,numpy as np; from mathutils import Vector as V
from nucleo import *; import luz,fora
AM=int(sys.argv[1]); W,H,N=512,1024,12; T=time.time(); os.makedirs('out/vivo',exist_ok=True); limpa()
az,el=math.radians(235),math.radians(14); luz.sol((-math.sin(az)*math.cos(el),-math.cos(az)*math.cos(el),-math.sin(el)),6,'#ffbf7c',.6); luz.ceuhdr('kloppenheim_06_puresky',88,.9)
s=bpy.context.scene; s.render.film_transparent=True; s.render.resolution_x=W; s.render.resolution_y=H; s.render.threads_mode='FIXED'; s.render.threads=int(os.environ.get('FIOS',2)); c=s.cycles; s.render.engine='CYCLES'; c.samples=AM; c.use_denoising=True; c.max_bounces=6; c.transparent_max_bounces=16
s.render.image_settings.file_format='OPEN_EXR'; s.render.image_settings.color_mode='RGBA'; s.render.image_settings.color_depth='32'
cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; co=bpy.data.objects.new('c',cam); s.collection.objects.link(co); s.camera=co; F=[]; J=[]
def le(p):
    i=bpy.data.images.load(p); i.colorspace_settings.name='Non-Color'; a=np.empty(W*H*4,'f4'); i.pixels.foreach_get(a); bpy.data.images.remove(i); return a.reshape(H,W,4)[::-1].astype('f2')
for esp,mod in (('abeto','fir_tree_01'),('muda','fir_sapling_medium')):
    col=fora.especie(esp,mod)
    for k,o in enumerate(sorted(col.objects,key=lambda o:o.name)):
        t=bpy.data.objects.new('t',o.data); t.matrix_world=o.matrix_world; s.collection.objects.link(t); bpy.context.view_layer.update(); P=[t.matrix_world@V(q) for q in t.bound_box]; h=max(q.z for q in P); r=max(math.hypot(q.x,q.y) for q in P); L=max(2*r,h/2)*1.02; J.append({'esp':esp,'var':k,'larg':L,'alt':2*L,'h':h})
        cam.ortho_scale=2*L
        for i in range(N):
            a=i*math.tau/N; co.location=(math.sin(a)*60,-math.cos(a)*60,L); co.rotation_euler=(math.pi/2,0,a); s.render.filepath=os.path.abspath('out/vivo/_p.exr'); bpy.ops.render.render(write_still=True); F.append(le(s.render.filepath))
        bpy.data.objects.remove(t); print(esp,k,'altura',round(h,1),'largura',round(2*r,1),round(time.time()-T,1),flush=True)
from PIL import Image; from scipy import ndimage
os.makedirs('out/vivo/tex',exist_ok=True)
for q in range(len(J)):                                                    # cor em raiz quadrada (até 4), sangrada pra fora do recorte pra não fazer contorno escuro
    O=np.zeros((H,N*W,4),'u1')
    for k in range(N):
        a=np.array(F[q*N+k],'f4'); al=np.clip(a[...,3],0,1); c=np.where(al[...,None]>.02,a[...,:3]/np.maximum(al,.02)[...,None],0); x=ndimage.distance_transform_edt(al<.25,return_distances=False,return_indices=True); c=c[x[0],x[1]]
        al[:6]=al[-1:]=0; al[:,:6]=al[:,-6:]=0; O[:,k*W:(k+1)*W,:3]=np.sqrt(np.clip(c/4,0,1))*255+.5; O[:,k*W:(k+1)*W,3]=al*255
    Image.fromarray(O).save(f'out/vivo/tex/placa{q}.png')
json.dump(J,open('out/vivo/placas.json','w')); np.save('out/vivo/placas_ok.npy',np.array([len(F)]))
# onde fica cada árvore (x, y, z, escala, variação, giro)
import random; D={}; fora.especie=lambda n,*a,**k: fora.ESP.setdefault(n,n); fora.semeia=lambda n,p: D.__setitem__(n,p); fora.ESP.clear(); fora.floresta(random.Random(3)); L=[]
for n,p in D.items():
    b=n[:-1] if n in('abetol','mudal') else n
    if b in('abeto','muda'): L+=[(x[0],x[1],x[2],x[4],(0 if b=='abeto' else 3)+x[5]%3,x[3]) for x in p]
np.array(L,'f4').tofile('out/vivo/mata.bin'); print(len(L),'árvores')
