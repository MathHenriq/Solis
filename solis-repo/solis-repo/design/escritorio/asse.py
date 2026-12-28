import sys,kit,time; from kit import *; import luzes
modo,T,N=sys.argv[1],int(sys.argv[2]),int(sys.argv[3]); t=time.time()
bpy.ops.wm.open_mainfile(filepath=os.path.join(AQUI,'vivo','base.blend')); kit._col[0]=bpy.context.scene.collection; PAL.update(luzes.paleta(modo))
velhos={m.name:m for m in bpy.data.materials}
for n,m in velhos.items(): m.name='velho_'+n
for o in bpy.data.objects:
    if o.type=='MESH':
        for i,m in enumerate(o.data.materials): o.data.materials[i]=mat(m.name.replace('velho_',''))
luzes.luzes(modo); camera_iso((0,0,.35),21.6); s=bpy.context.scene; s.render.engine='CYCLES'; s.cycles.samples=N; s.cycles.use_denoising=False; s.cycles.max_bounces=6; s.cycles.sample_clamp_indirect=4; s.cycles.use_adaptive_sampling=False
s.render.bake.view_from='ACTIVE_CAMERA'; s.render.bake.margin=6; s.render.bake.margin_type='EXTEND'
def assar(nome,T):
    o=bpy.data.objects[nome]; im=bpy.data.images.new(nome+modo,T,T,float_buffer=True); im.colorspace_settings.name='Linear Rec.709'
    for m in o.data.materials: n=m.node_tree.nodes.new('ShaderNodeTexImage'); n.image=im; m.node_tree.nodes.active=n; [setattr(x,'select',x==n) for x in m.node_tree.nodes]
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o; bpy.ops.object.bake(type='COMBINED'); print(nome,round(time.time()-t,1)); im.filepath_raw=os.path.join(AQUI,'vivo',f'{nome}-{modo}.exr'); im.file_format='OPEN_EXR'; im.save(); return im
assar('fundo',1024 if T>1000 else 256); assar('fixo',T)
