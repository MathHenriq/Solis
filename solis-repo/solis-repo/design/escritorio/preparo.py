import kit,time,math; from kit import *; import predio as p, luzes
t=time.time(); limpar(); PAL.update(luzes.paleta('dia')); SEGMAX[0]=2
p.predio(); luzes.fitas(); caixa(60,60,.1,z=-.66,m='fundo',b=0)
for w,dd,x,y in ((16.5,.3,0,6.1),(16.5,.3,0,-6.1),(.3,11.9,8.1,0),(.3,11.9,-8.1,0)): caixa(w,dd,.02,x,y,-.066,'base',b=0)
for o in [o for o in bpy.data.objects if o.type=='LIGHT']: bpy.data.objects.remove(o)
dg=bpy.context.evaluated_depsgraph_get(); dirs=[Vector((math.cos(a)*math.cos(e),math.sin(a)*math.cos(e),math.sin(e))) for a in (math.radians(-80),math.radians(-45),math.radians(-10)) for e in (math.radians(18),math.radians(36),math.radians(62))]
fixo,sep,vid=[],[],[]
for o in list(bpy.data.objects):
    mt=o.data.materials[0].name; me=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); q=bpy.data.objects.new(o.name,me); bpy.context.scene.collection.objects.link(q); bpy.data.objects.remove(o)
    (vid if mt=='vidro' else sep if PAL.get(mt,{}).__class__ is dict and PAL[mt].get('img') else fixo).append(q)
def junta(L,nome):
    bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active=L[0]; bpy.ops.object.join(); L[0].name=nome; return L[0]
f=junta(fixo,'fixo'); junta(vid,'vidros')
for o in sep: o.name='img|'+o.data.materials[0].name
n0=len(f.data.polygons); bm=bmesh.new(); bm.from_mesh(f.data); bm.normal_update()
bmesh.ops.delete(bm,geom=[x for x in bm.faces if 150<x.calc_area()<400 or max(x.normal.dot(d) for d in dirs)<.02 or x.calc_center_median().z<-.6 and x.normal.z<.9],context='FACES'); bm.to_mesh(f.data); bm.free()
while f.data.uv_layers: f.data.uv_layers.remove(f.data.uv_layers[0])
f.data.uv_layers.new(name='bake')
# o chão de fora leva pouco texel: vai num objeto à parte, de cor lisa com sombra própria
bpy.ops.object.select_all(action='DESELECT'); f.select_set(True); bpy.context.view_layer.objects.active=f; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='DESELECT'); bpy.ops.object.mode_set(mode='OBJECT')
ix=[i for i,m in enumerate(f.data.materials) if m.name=='fundo'][0]
for x in f.data.polygons: x.select=x.material_index==ix
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.separate(type='SELECTED'); bpy.ops.object.mode_set(mode='OBJECT'); g=[o for o in bpy.context.selected_objects if o!=f][0]; g.name='fundo'
print('faces',n0,len(f.data.polygons),round(time.time()-t,1))
for o in (f,g):
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(50),island_margin=.0004,area_weight=0,scale_to_bounds=False); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True,shape_method='CONCAVE' if o is f else 'AABB',margin_method='FRACTION',margin=.0006); bpy.ops.object.mode_set(mode='OBJECT')
    print(o.name,round(time.time()-t,1))
bm=bmesh.new(); bm.from_mesh(f.data); u=bm.loops.layers.uv.active; print('ocupa',round(sum(abs(sum(a[u].uv.cross(b[u].uv) for a,b in zip(x.loops,x.loops[1:]+x.loops[:1])))/2 for x in bm.faces),3),'area',round(sum(x.calc_area() for x in bm.faces))); bm.free()
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(AQUI,'vivo','base.blend'))
