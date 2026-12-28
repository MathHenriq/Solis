"""Pixel art a partir do 3D: render pequeno, contorno pelas normais e pela distância, paleta curta."""
import sys,json; from kit import *; import pal, predio as p, numpy as np
from PIL import Image
W,H,N,saida=int(sys.argv[1]),int(sys.argv[2]),int(sys.argv[3]),sys.argv[4]
limpar(); P=pal.base()
P.update(ceu={'c':'#000','e':2.2,'ec':'#7fd0ff'},sol_e={'c':'#ffc23e','e':3},anel={'c':'#fff0a0','e':2},cor_atlas_e={'c':'#3f82f2','e':3},cor_nexus_e={'c':'#8f5cf5','e':3},cor_athena_e={'c':'#26b586','e':3},fundo={'c':'#4a6fb8','r':.9})
P['parede']={'c':'#f2dcb8','r':.9}; P['base']={'c':'#8a5a4a','r':.9}; P['piso']={'c':'#c98a52','r':.9,'proc':'taco'}; P['pisoclaro']={'c':'#dcae7a','r':.9,'proc':'taco'}; P['concreto']={'c':'#a9b0c2','r':.9}
PAL.update(P); p.predio(); p.gente(); caixa(300,300,.1,z=-.66,m='fundo',b=0)
luz('SUN',0,0,9,4.6,'#ffe2b8',.01,rx=38,ry=-32); mundo('#b9c8ff',.9); luz('POINT',.3,-2.3,1.34,60,'#ffb860',.24); camera_iso((0,0,.35),21.6)
s=bpy.context.scene; s.cycles.pixel_filter_type='BOX' if False else s.cycles.pixel_filter_type; s.cycles.filter_width=.01
render(saida,W,H,N,look='AgX - Punchy',exp=.25)
def passe(nome,no):
    m=bpy.data.materials.new(nome); m.use_nodes=True; n,l=m.node_tree.nodes,m.node_tree.links; n.clear(); e=n.new('ShaderNodeEmission'); o=n.new('ShaderNodeOutputMaterial'); l.new(e.outputs[0],o.inputs[0]); no(n,l,e)
    bpy.context.view_layer.material_override=m; s.view_settings.view_transform='Raw'; s.view_settings.look='None'; s.view_settings.exposure=0; s.cycles.samples=1; s.cycles.use_denoising=False; s.render.filepath=saida+nome; bpy.ops.render.render(write_still=True); return np.asarray(Image.open(saida+nome+'.png').convert('RGB')).astype(float)/255
def nn(n,l,e): g=n.new('ShaderNodeNewGeometry'); v=n.new('ShaderNodeVectorMath'); v.operation='MULTIPLY_ADD'; v.inputs[1].default_value=(.5,)*3; v.inputs[2].default_value=(.5,)*3; l.new(g.outputs['Normal'],v.inputs[0]); l.new(v.outputs[0],e.inputs[0])
def dd(n,l,e): c=n.new('ShaderNodeCameraData'); m=n.new('ShaderNodeMapRange'); m.inputs[1].default_value=46; m.inputs[2].default_value=74; l.new(c.outputs['View Z Depth'],m.inputs[0]); l.new(m.outputs[0],e.inputs[0])
n=passe('n',nn); z=passe('z',dd)[...,0]*28
a=np.asarray(Image.open(saida).convert('RGB')).astype(float)
dz=np.zeros_like(z); dn=np.zeros_like(z)
for dy,dx in ((0,1),(0,-1),(1,0),(-1,0)):
    dz=np.maximum(dz,np.roll(z,(dy,dx),(0,1))-z); dn=np.maximum(dn,np.abs(np.roll(n,(dy,dx),(0,1))-n).sum(-1)*(np.abs(np.roll(z,(dy,dx),(0,1))-z)<.3))
esc=np.clip((dz-.33)/.25,0,1)[...,None]; cla=(np.clip((dn-.5)/.4,0,1)*(dz<.3))[...,None]
a=a*(1-.62*esc)*(1+.16*cla); a=np.clip((a-128)*1.08+132,0,255)
g=a.mean(-1,keepdims=True); a=np.clip(g+(a-g)*1.5,0,255); i=Image.fromarray(a.astype('uint8'))
u,c=np.unique((a//10).reshape(-1,3),axis=0,return_counts=True); k=np.repeat(u*10+5,np.maximum(1,(c**.42).astype(int)),axis=0); k=k[:len(k)//64*64].reshape(-1,64,3).astype('uint8'); pl=Image.fromarray(k).quantize(72,method=Image.Quantize.MEDIANCUT); q=i.quantize(palette=pl,dither=Image.Dither.NONE).convert('RGB'); q.resize((W*4,H*4),0).save(saida); json.dump(projetar(p.ROT),open(saida+'.json','w'),ensure_ascii=False)
