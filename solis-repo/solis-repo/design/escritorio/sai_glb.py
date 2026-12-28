import bpy,os; from kit import AQUI
bpy.ops.wm.open_mainfile(filepath=AQUI+'/vivo/base.blend')
cinza=bpy.data.materials.new('assado'); vidro=bpy.data.materials.new('vidro')
for o in bpy.data.objects:
    if o.type!='MESH': bpy.data.objects.remove(o); continue
    if o.name.startswith('img|'):
        n=o.name.split('|')[1].split('.')[0]; m=bpy.data.materials.get('i_'+n) or bpy.data.materials.new('i_'+n); o.data.materials.clear(); o.data.materials.append(m)
    else:
        o.data.materials.clear(); o.data.materials.append(vidro if o.name=='vidros' else cinza)
        for p in o.data.polygons: p.material_index=0
bpy.ops.export_scene.gltf(filepath=AQUI+'/vivo/predio.glb',export_yup=True,export_materials='EXPORT')
