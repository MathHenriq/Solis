"""Cada agente em duas poses, partido em peças: corpo, pernas e braços viram nós separados, com o eixo na junta."""
import kit; from kit import *; import pal, predio
limpar(); PAL.update(pal.base()); SEGMAX[0]=2
_t=kit.tubo; kit.tubo=lambda *a,**k:_t(*a,**{**k,'lados':k.get('lados',10),'res':k.get('res',5)})
_b=kit.bola; kit.bola=lambda r,*a,**k:_b(r,*a,**{**k,'seg':min(k.get('seg',32),28 if r>.1 else 14 if r>.03 else 8)})
_o=kit.torno; kit.torno=lambda *a,**k:_o(*a,**{**k,'seg':28})
for q in ('manager','atlas','nexus','athena','sentinel'):
    for pose in ('anda0','sentado'):
        antes=set(bpy.data.objects); kit.pessoa(q,0,0,0,'pe' if pose=='anda0' else pose,s=1.2); novos=[o for o in bpy.data.objects if o not in antes]; dg=bpy.context.evaluated_depsgraph_get(); par={}
        for o in novos:
            me=bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); mt=o.data.materials[0].name; n=bpy.data.objects.new('x',me); bpy.context.scene.collection.objects.link(n); bpy.data.objects.remove(o)
            c=sum((v.co for v in me.vertices),Vector())/len(me.vertices); H=(.52 if pose=='anda0' else .47)*1.2
            lado='E' if c.x<0 else 'D'
            if pose=='anda0' and (mt.startswith('calca_') or mt in('tenis','sola')): k='perna'+lado
            elif abs(c.x)>.13*1.2 and H-.1<c.z<H+.5 and (mt.startswith('cor_') or mt.startswith('pele_')): k='braco'+lado
            elif pose=='sentado' and mt.startswith('pele_') and c.y>.3 and c.z<1.05: k='braco'+lado
            else: k='corpo'
            par.setdefault(k,[]).append(n)
        for k,L in par.items():
            bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active=L[0]
            if len(L)>1: bpy.ops.object.join()
            o=L[0]; o.name=f'{q}|{"pe" if pose=="anda0" else pose}|{k}'
            piv=Vector((0,0,0)); s=-1 if k.endswith('E') else 1
            if k.startswith('perna'): piv=Vector((s*.09,0,H+.03))
            if k.startswith('braco'): piv=Vector((s*.18,.01,H+.43))
            o.data.transform(Matrix.Translation(-piv)); o.location=piv
        print(q,pose,{k:len(v) for k,v in par.items()})
for m in bpy.data.materials:   # o que o navegador entende bem
    b=next((x for x in m.node_tree.nodes if x.type=='BSDF_PRINCIPLED'),None)
    if b:
        for i in ('Subsurface Weight','Coat Weight','Sheen Weight'): b.inputs[i].default_value=0
print(sum(len(o.data.polygons) for o in bpy.data.objects)); bpy.ops.export_scene.gltf(filepath='vivo/gente.glb',export_apply=False,export_yup=True,export_texcoords=False)
