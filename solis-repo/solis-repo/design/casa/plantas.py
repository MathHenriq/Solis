"""As plantas do ao vivo: cada uma com menos folhas, e as que ficam um pouco maiores, pra copa continuar cheia.
   plantas.py            -> out/vivo/plantas.npz (malhas por espécie, variação e nível) e plantas.json"""
import sys,os,json,time; sys.path[:0]=[os.path.dirname(os.path.abspath(__file__)),os.path.join(os.path.dirname(os.path.abspath(__file__)),'../galpao')]; from nucleo import *; import numpy as np
from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'out/vivo'); T0=time.time()
# espécie: níveis, do perto pro longe, cada um com o alvo de triângulos (folhas, madeira)
N={'abeto':[(140000,12000),(48000,4500)],'muda':[(70000,3600),(18000,1500)],'arvoreta':[(170000,16000),(60000,9000)],
   'capim':[(6000,0),(1500,0),(110,0)],'capim2':[(6000,0),(1500,0),(110,0)],'mato':[(1800,0),(420,0)],'flor':[(1300,0),(260,0)],'dente':[(2600,0),(340,0)],'samb':[(3000,0),(1000,0)],'urtiga':[(2400,0),(420,0)],
   'pedra':[(0,5200)],'pedra2':[(0,900),(0,180)],'galho':[(0,1400),(0,220)]}
FOLHA=('twig','leaves','grass','shrub','celandine','dandelion','fern','nettle')
def dados(o,m):
    """triângulos de um material: posição, normal e uv por canto, e a que pedaço solto cada um pertence"""
    me=o.data; me.calc_loop_triangles(); nt=len(me.loop_triangles); lt=np.empty(nt*3,'i4'); me.loop_triangles.foreach_get('loops',lt); mi=np.empty(nt,'i4'); me.loop_triangles.foreach_get('material_index',mi); lv=np.empty(len(me.loops),'i4'); me.loops.foreach_get('vertex_index',lv); co=np.empty(len(me.vertices)*3,'f4'); me.vertices.foreach_get('co',co); co=co.reshape(-1,3); no=np.empty(len(me.loops)*3,'f4'); me.corner_normals.foreach_get('vector',no); no=no.reshape(-1,3); uv=np.empty(len(me.loops)*2,'f4'); me.uv_layers[0].uv.foreach_get('vector',uv); uv=uv.reshape(-1,2)
    e=np.empty(len(me.edges)*2,'i4'); me.edges.foreach_get('vertices',e); e=e.reshape(-1,2); _,c=connected_components(coo_matrix((np.ones(len(e),'i1'),(e[:,0],e[:,1])),(len(co),)*2),False); W=np.array(o.matrix_world,'f4'); s=np.repeat(mi==m,3); l=lt[s]; Q=no[l]@W[:3,:3].T; Q/=np.linalg.norm(Q,axis=1,keepdims=True)+1e-9
    return co[lv[l]]@W[:3,:3].T+W[:3,3],Q,uv[l],c[lv[l]].reshape(-1,3)[:,0]
def rareia(P,Q,U,c,alvo,pe,rng):
    """sorteia pedaços até o alvo e aumenta os que ficam: em volta da base, quando nasce do chão, ou do próprio meio"""
    nt=len(P)//3
    if nt<=alvo: return P,Q,U
    u,inv,ct=np.unique(c,return_inverse=True,return_counts=True); n=len(u); iv=np.repeat(inv,3); w=np.bincount(iv,minlength=n); C=np.stack([np.bincount(iv,P[:,a],n)/w for a in range(3)],1); R=P-C[iv]
    tam=np.zeros(n); np.maximum.at(tam,iv,np.linalg.norm(R,axis=1)); med=np.median(tam); longo=tam>med*4                    # ramo comprido fica como é: aumentado, furaria a copa
    ordem=np.argsort(np.where(longo,-1,rng.random(n))) if ct[longo].sum()<alvo*.35 else rng.permutation(n); k=np.searchsorted(np.cumsum(ct[ordem]),alvo)+1; fica=np.zeros(n,bool); fica[ordem[:k]]=1; r=nt/max(1,ct[fica].sum())
    A=np.zeros((n,3,3)); [A.__setitem__((slice(None),i,j),np.bincount(iv,R[:,i]*R[:,j],n)/w) for i in range(3) for j in range(3)]; _,E=np.linalg.eigh(A)                                  # os eixos de cada folha: comprimento, largura e grossura
    if pe: z=np.full(n,9e9); np.minimum.at(z,iv,P[:,2]); C[:,2]=z; R=P-C[iv]
    fc,fl=(1,min(4.5,r**.62)) if pe else (min(3.2,r**.33),min(5.6,r**.54)); F=np.where(longo[:,None],1,np.array([[fl,fl,fc]])); L=np.einsum('nij,ni->nj',E[iv],R)*F[iv]; X=C[iv]+np.einsum('nij,nj->ni',E[iv],L); s=np.repeat(fica[inv],3); return X[s].astype('f4'),Q[s],U[s]
def solda(P,Q,U):
    K=np.concatenate([np.round(P*2e4),np.round(Q*30),np.round(U*4096)],1).astype('i4'); K=np.ascontiguousarray(K).view([('',K.dtype)]*8).ravel(); _,ix,inv=np.unique(K,return_index=True,return_inverse=True); T=inv.reshape(-1,3).astype('u4'); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; return P[ix].astype('f4'),Q[ix].astype('f4'),U[ix].astype('f4'),T
def simples(P,Q,U,alvo):
    """madeira e pedra: menos triângulos, com a mesma forma"""
    P,Q,U,T=solda(P,Q,U)
    if len(T)<=alvo*1.1: return P,Q,U,T
    # solda por posição pra simplificar sem abrir as costuras
    me=bpy.data.meshes.new('s'); me.from_pydata(P.tolist(),[],T.tolist()); me.uv_layers.new(name='UV').uv.foreach_set('vector',U[T.ravel()].ravel()); bm=bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm,verts=bm.verts[:],dist=1e-4); bm.to_mesh(me); bm.free(); me.polygons.foreach_set('use_smooth',[True]*len(me.polygons)); o=bpy.data.objects.new('s',me); bpy.context.scene.collection.objects.link(o); d=o.modifiers.new('d','DECIMATE'); d.ratio=min(1,alvo/len(me.polygons)); r=bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); r.calc_loop_triangles(); n=len(r.loop_triangles); lt=np.empty(n*3,'i4'); r.loop_triangles.foreach_get('loops',lt); lv=np.empty(len(r.loops),'i4'); r.loops.foreach_get('vertex_index',lv); co=np.empty(len(r.vertices)*3,'f4'); r.vertices.foreach_get('co',co); no=np.empty(len(r.loops)*3,'f4'); r.corner_normals.foreach_get('vector',no); uv=np.empty(len(r.loops)*2,'f4'); r.uv_layers[0].uv.foreach_get('vector',uv); bpy.data.objects.remove(o)
    return solda(co.reshape(-1,3)[lv[lt]],no.reshape(-1,3)[lt],uv.reshape(-1,2)[lt])
if __name__=='__main__':
    R={}; J=[]; so=sys.argv[1].split(',') if len(sys.argv)>1 else list(N)
    for esp in so:
        limpa()
        with bpy.data.libraries.load(f'{AQUI}/out/esp_{esp}.blend',link=False) as (a,b): b.collections=[esp]
        for v,o in enumerate(sorted(b.collections[0].objects,key=lambda o:o.name)):
            bpy.context.scene.collection.objects.link(o); bpy.context.view_layer.update(); mats=[m.name for m in o.data.materials]; usa=np.empty(len(o.data.polygons),'i4'); o.data.polygons.foreach_get('material_index',usa); usa=np.unique(usa); D={k:dados(o,k) for k in usa}; folha={k:any(x in mats[k].lower() for x in FOLHA) and not any(x in mats[k].lower() for x in ('trunk','bark','branch')) for k in usa}; nm=sum(len(D[k][0])//3 for k in usa if not folha[k]) or 1
            for nv,(af,am) in enumerate(N[esp]):
                for k in usa:
                    P,Q,U,c=D[k]
                    if not len(P): continue
                    if folha[k]: r=solda(*rareia(P,Q,U,c,af,esp not in('abeto','muda','arvoreta'),np.random.default_rng(5+v)))
                    elif 'trunk' in mats[k].lower(): r=simples(P,Q,U,am//3)
                    else: r=simples(P,Q,U,max(24,int(am*(len(P)//3)/nm) if am<6000 and esp in('pedra','pedra2','galho','muda') else int(len(P)//3*.62)))
                    i=len(J); J.append({'esp':esp,'var':v,'nivel':nv,'mat':mats[k].split('.')[0],'folha':int(folha[k]),'v':len(r[0]),'t':len(r[3]),'h':float(P[:,2].max()),'nome':o.name}); [R.__setitem__(f'{i}_{x}',y) for x,y in zip('pqut',r)]
        print(esp,round(time.time()-T0,1),[(j['var'],j['nivel'],j['mat'][-14:],j['t']) for j in J if j['esp']==esp][:8],flush=True)
    s='' if len(sys.argv)<2 else '_'+so[0]; np.savez(f'{OUT}/plantas{s}.npz',**R); json.dump(J,open(f'{OUT}/plantas{s}.json','w')); print(len(J),sum(j['t'] for j in J))
