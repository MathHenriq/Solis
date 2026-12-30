"""As árvores de longe, fotografadas de doze lados com o sol e com a chuva da vila (a noite é a da chuva com outra luz).
   placas.py <amostras>  -> out/vivo/tex/placa_sol0..5.png, placa_chuva0..5.png e placas_vila.json"""
import sys,os,json,time; AQ=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQ,AQ+'/../casa',AQ+'/../galpao']; from nucleo import *; import luz,fora,clima,numpy as np; from PIL import Image; from scipy import ndimage
AM=int(sys.argv[1]); W,H,N=512,1024,12; T=time.time(); OUT=AQ+'/out/vivo'; os.makedirs(OUT+'/tex',exist_ok=True); limpa(); s=bpy.context.scene; s.render.film_transparent=True; s.render.resolution_x=W; s.render.resolution_y=H; s.render.threads_mode='FIXED'; s.render.threads=int(os.environ.get('FIOS',4)); c=s.cycles; s.render.engine='CYCLES'; c.samples=AM; c.use_denoising=True; c.max_bounces=4; c.transparent_max_bounces=10; s.render.use_persistent_data=True
f=s.render.image_settings; f.file_format='OPEN_EXR'; f.color_mode='RGBA'; f.color_depth='32'; cam=bpy.data.cameras.new('c'); cam.type='ORTHO'; co=bpy.data.objects.new('c',cam); s.collection.objects.link(co); s.camera=co; J=[]; F={'sol':[],'chuva':[]}
def le(p): i=bpy.data.images.load(p); i.colorspace_settings.name='Non-Color'; a=np.empty(W*H*4,'f4'); i.pixels.foreach_get(a); bpy.data.images.remove(i); return a.reshape(H,W,4)[::-1].astype('f2')
for fase in F:
    clima.neblina=lambda *a,**k:None; clima.chuva=lambda *a,**k:None; [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.type=='LIGHT']; clima.aplica(fase); Q=[]
    for esp,mod in(('abeto','fir_tree_01'),('muda','fir_sapling_medium')):
        col=fora.especie(esp,mod)
        for k,o in enumerate(sorted(col.objects,key=lambda o:o.name)):
            t=bpy.data.objects.new('t',o.data); t.matrix_world=o.matrix_world; s.collection.objects.link(t); bpy.context.view_layer.update(); P=[t.matrix_world@V(q) for q in t.bound_box]; h=max(q.z for q in P); r=max(math.hypot(q.x,q.y) for q in P); L=max(2*r,h/2)*1.02; Q.append({'esp':esp,'var':k,'larg':L,'alt':2*L,'h':h}); cam.ortho_scale=2*L
            for i in range(N): a=i*math.tau/N; co.location=(math.sin(a)*60,-math.cos(a)*60,L); co.rotation_euler=(math.pi/2,0,a); s.render.filepath=OUT+'/_p.exr'; bpy.ops.render.render(write_still=True); F[fase].append(le(s.render.filepath))
            bpy.data.objects.remove(t); print(fase,esp,k,round(time.time()-T,1),flush=True)
    J=Q
K={}
for fase,L in F.items():                                                   # cor em raiz quadrada, sangrada pra fora do recorte pra não fazer contorno
    v=np.concatenate([(a[...,:3]/np.maximum(a[...,3:],.02)).astype('f4')[a[...,3]>.6][::37] for a in L]); K[fase]=round(float(np.percentile(v,99.7)),3)
    for q in range(len(J)):
        O=np.zeros((H,N*W,4),'u1')
        for k in range(N):
            a=np.array(L[q*N+k],'f4'); al=np.clip(a[...,3],0,1); c_=np.where(al[...,None]>.02,a[...,:3]/np.maximum(al,.02)[...,None],0); x=ndimage.distance_transform_edt(al<.25,return_distances=False,return_indices=True); c_=c_[x[0],x[1]]; al[:6]=al[-1:]=0; al[:,:6]=al[:,-6:]=0; O[:,k*W:(k+1)*W,:3]=np.sqrt(np.clip(c_/K[fase],0,1))*255+.5; O[:,k*W:(k+1)*W,3]=al*255
        Image.fromarray(O).save(f'{OUT}/tex/placa_{fase}{q}.png',compress_level=1)
json.dump({'J':J,'foto':K},open(OUT+'/placas_vila.json','w')); print(K,'pronto',round(time.time()-T,1))
