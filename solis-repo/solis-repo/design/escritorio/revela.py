"""Tira o ruído e aplica a mesma curva de cor do render (AgX) nas texturas assadas."""
import sys,bpy,os; from kit import AQUI
modo=sys.argv[1]; exp={'dia':.05,'noite':.45}[modo]
for nome in ('fixo','fundo'):
    bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; im=bpy.data.images.load(f'{AQUI}/vivo/{nome}-{modo}.exr'); W=im.size[0]
    c=bpy.data.cameras.new('c'); o=bpy.data.objects.new('c',c); s.collection.objects.link(o); s.camera=o; s.render.engine='CYCLES'; s.cycles.samples=1; s.render.resolution_x=s.render.resolution_y=W; s.render.resolution_percentage=100
    g=bpy.data.node_groups.new('comp','CompositorNodeTree'); s.compositing_node_group=g; s.render.use_compositing=True; g.interface.new_socket('Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    a=g.nodes.new('CompositorNodeImage'); a.image=im; d=g.nodes.new('CompositorNodeDenoise'); z=g.nodes.new('NodeGroupOutput'); g.links.new(a.outputs[0],d.inputs[0]); g.links.new(d.outputs[0],z.inputs[0])
    s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'; s.view_settings.exposure=exp; s.render.image_settings.file_format='PNG'; s.render.filepath=f'{AQUI}/vivo/{nome}-{modo}.png'; bpy.ops.render.render(write_still=True); print(nome,W)
