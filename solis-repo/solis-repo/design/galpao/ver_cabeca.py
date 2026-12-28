import sys,time; sys.path.insert(0,'.'); from nucleo import *; import luz,cabeca,escultura as S; t=time.time(); limpa(); OL=cabeca.OLHO
def mt(n,cor,asp,met=0,verniz=0,em=0,ss=0):
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value=(*lin(cor),1); b.inputs['Roughness'].default_value=asp; b.inputs['Metallic'].default_value=met; b.inputs['Coat Weight'].default_value=verniz; b.inputs['Coat Roughness'].default_value=.12
    if em: b.inputs['Emission Color'].default_value=(*lin(cor),1); b.inputs['Emission Strength'].default_value=em
    return m
MM={'limbo':mt('lim','#120a06',.2),'cilio':mt('cil','#170d08',.35),'sobrancelha':mt('sob','#5a3510',.35,.7),'orelha':mt('ore','#b98532',.24,1),'mascara':mt('esm','#e6dcc6',.34,0,.6),'nuca':mt('nog','#4a2c1a',.42,0,.4),'cabelo':mt('cab','#3a2114',.38,0,.5),'vidro':mt('vid','#0b0d10',.06),'palpebra':mt('pal','#cdbf9f',.34,0,.6),'palpebrab':mt('pal2','#cdbf9f',.34,0,.6),'brilho':mt('bri','#fff2dc',.4,0,0,9),'iris':mt('iris','#ff9a3c',.4,0,0,2.2),'latao':mt('lat','#b98532',.24,1)}
R=cabeca.cabeca(); [S.pro_blender(k,*v[:2],v[2],MM.get(k.split('.')[0])) for k,v in R.items()]; [bpy.data.objects[k].data.transform(M.Translation(V((OL[0]*(1 if k[-1]=='e' else -1),*OL[1:])))@Euler((math.radians(-cabeca.ABRE+8 if 'ab.' not in k else 24),0,0)).to_matrix().to_4x4()@M.Translation(-V((OL[0]*(1 if k[-1]=='e' else -1),*OL[1:])))) for k in R if k[:4] in ('palp','cili')]; print({k:len(v[2]) for k,v in R.items()},round(time.time()-t,1))
a=bpy.data.lights.new('k','AREA'); a.energy=9; a.size=.6; a.color=lin('#ffd9b0'); o=bpy.data.objects.new('k',a); o.location=(-.7,-.8,.6); o.rotation_euler=(V((0,0,0))-V(o.location)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o)
a=bpy.data.lights.new('r','AREA'); a.energy=6; a.size=.4; a.color=lin('#a9c4e8'); o=bpy.data.objects.new('r',a); o.location=(.8,.5,.4); o.rotation_euler=(V((0,0,0))-V(o.location)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o)
luz.ceu(f=.25)
for i,(p,a) in enumerate((((0,-1,.02),(0,0,-.005)),((-.62,-.78,.06),(0,0,-.005)),((-1,-.02,.04),(0,0,-.005)))): c=luz.camera(p,a,110); luz.render(f'{AQUI}/out/cab{i}.png',420,480,int(sys.argv[1]) if len(sys.argv)>1 else 24)
print(round(time.time()-t,1))
