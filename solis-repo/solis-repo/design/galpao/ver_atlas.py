"""Fotografa o autômato em pose: ver_atlas.py saida LxA amostras vista[,vista] [pose]"""
import sys,time; sys.path.insert(0,'.'); from corpo import *; import luz,json; T0=time.time(); limpa()
d=np.load('out/atlas.npz'); PT=json.loads(str(d['partes'])); OS=json.loads(str(d['ossos'])); ix={o[0]:i for i,o in enumerate(OS)}
C={'esmalte':('#e6dcc6',.34,0),'esmaltep':('#d9ccb2',.34,0),'latao':('#b98532',.24,1),'couro':('#4b2c18',.45,0),'couroe':('#24140c',.5,0),'solado':('#1a100a',.7,0),'pano':('#1f3a58',.9,0),'pano2':('#1a3049',.9,0),'forro':('#a8742c',.9,0),'galao':('#c79a4a',.45,.6),'calca':('#2b2621',.9,0),'cabelo':('#2c180e',.38,0),'olho':('#0b0d10',.06,0),'palpebra':('#d2c5a8',.34,0),'cilio':('#170d08',.35,0),'la':('#b9822f',.95,0),'papel':('#d8c9a5',.9,0),'lapis':('#b5862a',.5,0),'pagina':('#e4d9bd',.9,0),'capa':('#5b1f18',.5,0),'mapa':('#dccba2',.9,0),'pasta':('#a5814d',.85,0),'lacre':('#a3261a',.35,0),'luzinha':('#ffb45e',.4,0)}
def mt(n):
    m=bpy.data.materials.get(n)
    if m: return m
    m=bpy.data.materials.new(n); m.use_nodes=True; b=m.node_tree.nodes['Principled BSDF']; c,a,k=C[n]; b.inputs['Base Color'].default_value=(*lin(c),1); b.inputs['Roughness'].default_value=a; b.inputs['Metallic'].default_value=k; b.inputs['Sheen Weight'].default_value=.35 if n in('pano','pano2','la','calca','forro') else 0; b.inputs['Coat Weight'].default_value=.5 if n in('esmalte','cabelo') else 0
    if n=='luzinha': b.inputs['Emission Color'].default_value=(*lin(c),1); b.inputs['Emission Strength'].default_value=3
    return m
def Rx(e,g): e=A(*e)/np.linalg.norm(e); a=np.radians(g); K=np.array([[0,-e[2],e[1]],[e[2],0,-e[0]],[-e[1],e[0],0]]); return np.eye(3)+np.sin(a)*K+(1-np.cos(a))*K@K
AB={**{f'palpebra.{x}':Rx((1,0,0),-14) for x in 'ed'},**{f'palpebrab.{x}':Rx((1,0,0),26) for x in 'ed'}}
POSE={'a':{},'pe':{'braco.e':Rx((0,1,0),33),'braco.d':Rx((0,1,0),-33),'antebraco.e':Rx((1,0,0),-14),'antebraco.d':Rx((1,0,0),-14)},
 'anda':{'braco.e':Rx((1,0,0),24)@Rx((0,1,0),33),'braco.d':Rx((1,0,0),-24)@Rx((0,1,0),-33),'antebraco.e':Rx((1,0,0),-16),'antebraco.d':Rx((1,0,0),-34),'coxa.e':Rx((1,0,0),-26),'canela.e':Rx((1,0,0),12),'coxa.d':Rx((1,0,0),20),'canela.d':Rx((1,0,0),26),'peito':Rx((0,0,1),-5),'cabeca':Rx((0,0,1),5),**{f'saia{c}_0':Rx((1,0,0),-15*math.cos((c+.5)*math.pi/6)*(1)) for c in range(12)}}}
def poe(P):
    G=[]
    for n,p,h in OS:
        R=np.eye(4); R[:3,:3]=P.get(n,np.eye(3)); L=np.eye(4); L[:3,3]=A(*h)-(A(*OS[p][2]) if p>=0 else 0); G.append((G[p] if p>=0 else np.eye(4))@L@R)
    M_=[]
    for (n,p,h),g in zip(OS,G): B=np.eye(4); B[:3,3]=-A(*h); M_.append(g@B)
    return np.array(M_)
mm=poe({**AB,**POSE[sys.argv[5] if len(sys.argv)>5 else 'a']})
for i,(n,m) in enumerate(PT):
    V_,N_,T_,I,W=(d[f'{i}{k}'] for k in 'vntiw'); H=np.einsum('vk,vkab->vab',W,mm[I]); P=np.einsum('vab,vb->va',H[:,:3,:3],V_)+H[:,:3,3]; Q=np.einsum('vab,vb->va',H[:,:3,:3],N_); pro_blender(n,P,Q/(np.linalg.norm(Q,axis=1,keepdims=True)+1e-9),T_.astype('i4'),mt(m))
for lo,en,co,tm in (((-1.6,-2,2.4),75,'#ffd9b0',.8),((2,1.5,2),60,'#a9c4e8',.8)): a=bpy.data.lights.new('k','AREA'); a.energy=en; a.size=tm; a.color=lin(co); o=bpy.data.objects.new('k',a); o.location=lo; o.rotation_euler=(V((0,0,1))-V(lo)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o)
luz.ceu(f=.35); W_,H_=map(int,sys.argv[2].split('x'))
VI={'f':((0,-5,1.2),(0,0,.90),80),'q':((-3.3,-3.7,1.5),(0,0,.90),80),'c':((1.0,4.9,1.5),(0,0,.90),80),'l':((4.9,-1.0,1.2),(0,0,.90),80),'b':((-.75,-1.75,1.62),(0,0,1.45),80),'t':((.55,-1.5,1.70),(0,0,1.56),110),'e':((1.9,-1.6,1.0),(.05,0,.95),80),'o':((4.2,-3.2,2.4),(4.2,0,1.0),42),'h':((-1.6,-.9,1.1),(-.16,0,.92),80)}
for v in sys.argv[4].split(','): p,a,f=VI[v]; luz.camera(p,a,f); luz.render(f'{AQUI}/out/{sys.argv[1]}_{v}.png',W_,H_,int(sys.argv[3]))
print('ok',round(time.time()-T0,1))
