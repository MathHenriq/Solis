from nucleo import *
def sol(dirv=(.80,-.27,-.535),forca=16,cor='#ffbf7c',ang=.7):
    l=bpy.data.lights.new('sol','SUN'); l.energy=forca; l.color=lin(cor); l.angle=math.radians(ang); o=bpy.data.objects.new('sol',l); o.rotation_euler=V(dirv).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o)
def ceu(z='#9dbbd8',h='#ffe2bd',f=5):
    w=bpy.data.worlds.new('ceu'); bpy.context.scene.world=w; w.use_nodes=True; n=w.node_tree.nodes; l=w.node_tree.links; g=n.new('ShaderNodeNewGeometry'); s=n.new('ShaderNodeSeparateXYZ'); l.new(g.outputs['Incoming'],s.inputs[0])
    m=n.new('ShaderNodeMapRange'); m.inputs[1].default_value=.02; m.inputs[2].default_value=-.55; l.new(s.outputs[2],m.inputs[0]); r=n.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color=(*lin(h),1); r.color_ramp.elements[1].color=(*lin(z),1); e=r.color_ramp.elements.new(.25); e.color=(*lin('#f0cfae'),1); l.new(m.outputs[0],r.inputs[0])
    b=n['Background']; l.new(r.outputs[0],b.inputs[0]); b.inputs[1].default_value=f
def nevoa(d=.016,g=.55):
    o=caixa(11.6,18.6,8.6,(0,7.9,3.9),'preto',0,nome='nevoa'); m=bpy.data.materials.new('nevoa'); m.use_nodes=True; n=m.node_tree.nodes; n.clear(); v=n.new('ShaderNodeVolumeScatter'); v.inputs['Density'].default_value=d; v.inputs['Anisotropy'].default_value=g; v.inputs['Color'].default_value=(1,.95,.88,1); s=n.new('ShaderNodeOutputMaterial'); m.node_tree.links.new(v.outputs[0],s.inputs['Volume']); o.data.materials[0]=m
def ponto(p,w,cor='#ffb469',r=.03):
    l=bpy.data.lights.new('p','POINT'); l.energy=w; l.color=lin(cor); l.shadow_soft_size=r; o=bpy.data.objects.new('p',l); o.location=p; bpy.context.scene.collection.objects.link(o); return o
def mancha(p,a,w,cor='#ffb469',ang=70,r=.04,sua=.5):
    l=bpy.data.lights.new('s','SPOT'); l.energy=w; l.color=lin(cor); l.spot_size=math.radians(ang); l.spot_blend=sua; l.shadow_soft_size=r; o=bpy.data.objects.new('s',l); o.location=p; o.rotation_euler=(V(a)-V(p)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o); return o
def camera(p,a,mm=24,foco=None,f=4):
    c=bpy.data.cameras.new('cam'); c.lens=mm; c.sensor_width=36; o=bpy.data.objects.new('cam',c); o.location=p; o.rotation_euler=(V(a)-V(p)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera=o
    if foco: c.dof.use_dof=True; c.dof.focus_distance=(V(foco)-V(p)).length; c.dof.aperture_fstop=f
    return o
WB=0; TRANSP=12                                                   # TRANSP: quantas transparências uma linha de visão atravessa (nuvem empilhada pede mais)
def render(arq,W,H,am,exp=0,look='AgX - Medium High Contrast',tempo=0):
    s=bpy.context.scene; s.render.engine='CYCLES'; c=s.cycles; c.samples=am; c.use_adaptive_sampling=True; c.adaptive_threshold=.02; c.use_denoising=True; c.denoiser='OPENIMAGEDENOISE'; c.denoising_input_passes='RGB_ALBEDO_NORMAL'
    c.max_bounces=8; c.diffuse_bounces=5; c.glossy_bounces=3; c.transparent_max_bounces=TRANSP; c.volume_bounces=0; c.sample_clamp_indirect=6; c.caustics_reflective=c.caustics_refractive=False; c.time_limit=tempo
    s.render.resolution_x=W; s.render.resolution_y=H; s.view_settings.view_transform='AgX'; s.view_settings.look=look; s.view_settings.exposure=exp; s.render.filepath=arq; s.render.use_persistent_data=False
    if WB: s.view_settings.use_white_balance=True; s.view_settings.white_balance_temperature=WB                  # temperatura do branco, como numa câmera (a casa do lago usa)
    bpy.ops.render.render(write_still=True)

def ceuhdr(n,giro,f=1,sat=1):
    """céu fotografado (Poly Haven); giro em graus alinha o clarão com o sol"""
    w=bpy.data.worlds.new('ceu'); bpy.context.scene.world=w; w.use_nodes=True; nd=w.node_tree.nodes; l=w.node_tree.links; e=nd.new('ShaderNodeTexEnvironment'); e.image=bpy.data.images.load(f'{AQUI}/hd/{n}.hdr'); t=nd.new('ShaderNodeTexCoord'); m=nd.new('ShaderNodeMapping'); m.inputs['Rotation'].default_value=(0,0,math.radians(giro)); l.new(t.outputs['Generated'],m.inputs[0]); l.new(m.outputs[0],e.inputs[0]); h=nd.new('ShaderNodeHueSaturation'); h.inputs['Saturation'].default_value=sat; l.new(e.outputs[0],h.inputs['Color']); l.new(h.outputs[0],nd['Background'].inputs[0]); nd['Background'].inputs[1].default_value=f
def portais(jan):
    for p,rot,w,h in jan:
        a=bpy.data.lights.new('portal','AREA'); a.shape='RECTANGLE'; a.size=w; a.size_y=h; a.cycles.is_portal=True; o=bpy.data.objects.new('portal',a); o.location=p; o.rotation_euler=rot; bpy.context.scene.collection.objects.link(o)
