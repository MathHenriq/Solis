"""Do Blender pro ao vivo: junta a sala por material, recorta em pedaços pequenos, assa a luz em cada vértice.
   exporta.py malha            -> out/vivo/malha.npz + base.blend (cena com a malha junta)
   exporta.py assa <amostras>  -> luz por vértice (sem o sol direto, que é ao vivo)
"""
import sys,time; sys.path.insert(0,'.'); T0=time.time()
import numpy as np
from nucleo import *
OUT=AQUI+'/out/vivo'; os.makedirs(OUT,exist_ok=True)
PASSO={'tijolo':.13,'piso':.09,'forro':.2,'tampo':.07,'tapete':.09,'tapete2':.09,'viga':.2,'lousa':.12,'la':.12,'preto':.4}
FORA=('pedra','vidrop','vidroq2','tijolo3','tijolo4','modular_fire'); LIM=26000
def fatia(me,passo):
    """corta a malha em grade pelos eixos dela, pra luz ter onde variar"""
    c=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',c); c=c.reshape(-1,3)
    if not len(c): return None
    lo,hi=c.min(0),c.max(0); d=hi-lo
    if (d<passo*1.6).all(): return None
    bm=bmesh.new(); bm.from_mesh(me)
    for k in range(3):
        n=int(d[k]//passo)
        for i in range(1,n+1):
            q=[0,0,0]; q[k]=lo[k]+d[k]*i/(n+1); no=[0,0,0]; no[k]=1; bmesh.ops.bisect_plane(bm,geom=bm.verts[:]+bm.edges[:]+bm.faces[:],plane_co=q,plane_no=no)
    m2=bpy.data.meshes.new('f'); bm.to_mesh(m2); bm.free()
    return m2
CACHE={}
def leve(o):
    """malha com no máximo LIM triângulos (as escaneadas vêm com até 176 mil)"""
    me=o.data; k=me.name
    if k in CACHE: return CACHE[k]
    me.calc_loop_triangles(); n=len(me.loop_triangles); r=me; lim=min(LIM,int(5000+16000*max(o.dimensions)))
    if n>lim*1.15 and me.users<40:
        t=bpy.data.objects.new('t',me); bpy.context.scene.collection.objects.link(t); d=t.modifiers.new('d','DECIMATE'); d.ratio=lim/n; dg=bpy.context.evaluated_depsgraph_get(); r=bpy.data.meshes.new_from_object(t.evaluated_get(dg)); bpy.data.objects.remove(t); print('  leve',k,n,'->',lim)
    CACHE[k]=r; return r
def junta_tudo():
    import cena; limpa(); cena.monta(); bpy.context.view_layer.update(); print('monta',round(time.time()-T0,1))
    G={}; dig={}; N=0
    json.dump({m.name:[x*m.node_tree.nodes['Principled BSDF'].inputs['Emission Strength'].default_value for x in m.node_tree.nodes['Principled BSDF'].inputs['Emission Color'].default_value[:3]] for m in bpy.data.materials if m.name.startswith('led#')},open(OUT+'/leds.json','w'))
    json.dump({o['din']:[list(o.matrix_world.translation),list(o.matrix_world.col[1].xyz.normalized())] for o in bpy.data.objects if str(o.get('din','')).startswith('vent')},open(OUT+'/eixos.json','w'))
    for o in list(bpy.data.objects):
        if o.type!='MESH' or not len(o.data.polygons): continue
        mt=[m.name if m else 'preto' for m in o.data.materials] or ['preto']; m0=mt[0]
        if m0=='nevoa': continue
        fora=any(m0.startswith(f) for f in FORA) or o.matrix_world.translation.y>25 or o.matrix_world.translation.x<-12
        if o.matrix_world.translation.y<-40: continue                                   # módulos de janela guardados
        proprio=m0 in CAT or m0 in PASSO; me=leve(o) if not proprio else o.data; novo=None
        if proprio and not fora and max(o.dimensions)>.25: novo=fatia(me,PASSO.get(m0,.16)); me=novo or me
        me.calc_loop_triangles(); nt=len(me.loop_triangles); nl=len(me.loops)
        if not nt: continue
        lt=np.empty(nt*3,'i4'); me.loop_triangles.foreach_get('loops',lt); pt=np.empty(nt,'i4'); me.loop_triangles.foreach_get('polygon_index',pt)
        lv=np.empty(nl,'i4'); me.loops.foreach_get('vertex_index',lv); co=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',co); co=co.reshape(-1,3)
        no=np.empty(nl*3); me.corner_normals.foreach_get('vector',no); no=no.reshape(-1,3)
        if me.uv_layers: u=me.uv_layers.get('UV') or me.uv_layers[0]; uv=np.empty(nl*2); u.uv.foreach_get('vector',uv); uv=uv.reshape(-1,2)
        else: uv=np.zeros((nl,2))
        mi=np.zeros(len(me.polygons),'i4'); me.polygons.foreach_get('material_index',mi)
        so=np.full(len(me.polygons),.5); a=me.attributes.get('sorte')
        if a and a.domain=='FACE': a.data.foreach_get('value',so)
        W=np.array(o.matrix_world); P=co[lv[lt]]@W[:3,:3].T+W[:3,3]; NI=np.linalg.inv(W[:3,:3]); Q=no[lt]@NI; Q/=np.linalg.norm(Q,axis=1,keepdims=True)+1e-12
        if np.linalg.det(W[:3,:3])<0: P=P.reshape(-1,3,3)[:,::-1].reshape(-1,3); Q=Q.reshape(-1,3,3)[:,::-1].reshape(-1,3); lt=lt.reshape(-1,3)[:,::-1].reshape(-1)
        mm=np.clip(mi[pt],0,len(mt)-1); din=o.get('din','')
        for k in np.unique(mm):
            s=np.repeat(mm==k,3); n=mt[k]; nome=n+('~fora' if fora else '')+('~d:'+din if din else ''); G.setdefault(nome,[]).append((P[s],Q[s],uv[lt][s],np.repeat(so[pt],3)[s]))
        N+=nt
        if novo: bpy.data.meshes.remove(novo)
    print('junta',N,len(G),round(time.time()-T0,1)); D={}; tv=0
    for n,L in G.items():
        P,Q,U,S=(np.concatenate([x[i] for x in L]) for i in range(4))
        if not n.split('~')[0] in PASSO and '~fora' not in n:                 # aresta comprida: corta no meio, igual dos dois lados
            for _ in range(5):
                p=P.reshape(-1,3,3); e=np.linalg.norm(p-np.roll(p,-1,1),axis=2); c=e>.24
                if not c.any(): break
                A=np.concatenate([P,Q,U,S[:,None]],1).reshape(-1,3,9); f=c.sum(1); R=[A[f==0]]
                a=A[f>0]; k=np.argmax(np.where(c[f>0],e[f>0],0),1); i=np.arange(len(a)); v0,v1,v2=a[i,k],a[i,(k+1)%3],a[i,(k+2)%3]; m=(v0+v1)/2; R+=[np.stack([v0,m,v2],1),np.stack([m,v1,v2],1)]; A=np.concatenate(R).reshape(-1,9); P,Q,U,S=A[:,:3],A[:,3:6],A[:,6:8],A[:,8]
            Q=Q/(np.linalg.norm(Q,axis=1,keepdims=True)+1e-12)
        K=np.concatenate([np.round(P*2e4),np.round(Q*60),np.round(U*4096),np.round(S*200)[:,None]],1).astype('i4'); K=np.ascontiguousarray(K).view([('',K.dtype)]*9).ravel(); _,ix,inv=np.unique(K,return_index=True,return_inverse=True)
        T=inv.reshape(-1,3).astype('u4'); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; D[n]=(P[ix].astype('f4'),Q[ix].astype('f4'),U[ix].astype('f4'),S[ix].astype('f4'),T); tv+=len(ix)
    nomes=sorted(D); print('vértices',tv,'triângulos',sum(len(D[n][4]) for n in nomes),round(time.time()-T0,1))
    np.savez(OUT+'/malha.npz',nomes=np.array(nomes),**{f'{i}_{k}':D[n][j] for i,n in enumerate(nomes) for j,k in enumerate('pqust')}); return nomes,D
def base(nomes,D):
    """cena de assar: a malha junta (com os materiais) e o alvo branco 1 mm acima"""
    for o in list(bpy.data.objects):
        if o.type=='MESH' and o.name.split('.')[0]!='nevoa' or o.type=='EMPTY': bpy.data.objects.remove(o)
    def faz(nome,L,mats,off=0):
        P=np.concatenate([D[n][0]+D[n][1]*off for n in L]); Q=np.concatenate([D[n][1] for n in L]); U=np.concatenate([D[n][2] for n in L]); S=np.concatenate([D[n][3] for n in L]); b=np.cumsum([0]+[len(D[n][0]) for n in L]); T=np.concatenate([D[n][4]+b[i] for i,n in enumerate(L)]); mi=np.concatenate([np.full(len(D[n][4]),i) for i,n in enumerate(L)])
        me=bpy.data.meshes.new(nome); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.ravel()); me.loops.add(len(T)*3); me.loops.foreach_set('vertex_index',T.ravel().astype('i4')); me.polygons.add(len(T)); me.polygons.foreach_set('loop_start',np.arange(0,len(T)*3,3,'i4')); 
        for x in ('UV','UVMap'): me.uv_layers.new(name=x).uv.foreach_set('vector',U[T.ravel()].ravel())
        if mats: a=me.attributes.new('sorte','FLOAT','POINT'); a.data.foreach_set('value',S); [me.materials.append(m) for m in mats]; me.polygons.foreach_set('material_index',mi.astype('i4'))
        me.update(); me.validate(); me.normals_split_custom_set_from_vertices(Q); o=bpy.data.objects.new(nome,me); bpy.context.scene.collection.objects.link(o); return o
    faz('sala',nomes,[bpy.data.materials[n.split('~')[0]] for n in nomes])
    a=faz('alvo',[n for n in nomes if n!='vidro'],None,.0012); w=bpy.data.materials.new('alvo'); w.use_nodes=True; w.node_tree.nodes['Principled BSDF'].inputs['Specular IOR Level'].default_value=0; w.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.8,.8,.8,1); a.data.materials.append(w)
    a.data.color_attributes.new('luz','FLOAT_COLOR','POINT')
    for v in ('visible_diffuse','visible_glossy','visible_transmission','visible_volume_scatter','visible_shadow'): setattr(a,v,False)
def le(): d=np.load(OUT+'/malha.npz'); n=[str(x) for x in d['nomes']]; return n,{x:tuple(d[f'{i}_{k}'] for k in 'pqust') for i,x in enumerate(n)}
def sondas(passo=.32):
    """grade de sondas: em cada ponto, seis quadradinhos que recebem a luz das seis direções"""
    lo=np.array([-5.4,-2.7,.12]); hi=np.array([5.4,16.9,7.8]); n=np.ceil((hi-lo)/passo).astype(int)+1; g=[np.linspace(lo[k],hi[k],n[k]) for k in range(3)]; Z,Y,X=np.meshgrid(g[2],g[1],g[0],indexing='ij'); C=np.stack([X,Y,Z],-1).reshape(-1,3); D=np.array([[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]],float); e=.0006; P=[]
    for d in D: u=np.roll(d,1); v=np.cross(d,u); P.append(C+d*e*2-u*e-v*e*.6); P.append(C+d*e*2+u*e-v*e*.6); P.append(C+d*e*2+v*e)
    P=np.stack(P,1).reshape(-1,3); T=np.arange(len(P)).reshape(-1,3); me=bpy.data.meshes.new('sondas'); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.ravel()); me.loops.add(len(P)); me.loops.foreach_set('vertex_index',T.ravel().astype('i4')); me.polygons.add(len(T)); me.polygons.foreach_set('loop_start',np.arange(0,len(P),3,'i4')); me.uv_layers.new(name='UV'); me.update(); o=bpy.data.objects.new('sondas',me); bpy.context.scene.collection.objects.link(o); me.materials.append(bpy.data.materials['alvo']); me.color_attributes.new('luz','FLOAT_COLOR','POINT')
    for v in ('visible_diffuse','visible_glossy','visible_transmission','visible_volume_scatter','visible_shadow'): setattr(o,v,False)
    json.dump({'n':n.tolist(),'lo':lo.tolist(),'hi':hi.tolist()},open(OUT+'/sondas.json','w')); print('sondas',n,len(C))
def assa(alvo,am,so_sol):
    s=bpy.context.scene; s.render.engine='CYCLES'; c=s.cycles; c.samples=am; c.use_adaptive_sampling=False; c.max_bounces=6; c.diffuse_bounces=5; c.glossy_bounces=2; c.transparent_max_bounces=8; c.sample_clamp_indirect=4; c.caustics_reflective=c.caustics_refractive=False; c.use_denoising=False
    for l in bpy.data.lights:
        if l.type=='SUN': l.angle=0
    for x in bpy.data.objects:
        if x.type=='LIGHT' and x.data.type!='SUN': x.hide_render=so_sol
    if so_sol: s.world.node_tree.nodes['Background'].inputs[1].default_value=0
    b=s.render.bake; b.target='VERTEX_COLORS'; b.use_clear=True; o=bpy.data.objects[alvo]; bpy.context.view_layer.objects.active=o; [x.select_set(x==o) for x in bpy.context.view_layer.objects]
    o.data.color_attributes.active_color=o.data.color_attributes['luz']; bpy.ops.object.bake(type='DIFFUSE',pass_filter={'DIRECT'} if so_sol else {'DIRECT','INDIRECT'},margin=0)
    a=np.empty(len(o.data.vertices)*4,'f4'); o.data.color_attributes['luz'].data.foreach_get('color',a); return a.reshape(-1,4)[:,:3]
if __name__=='__main__':
    q=sys.argv[1]
    if q=='malha': junta_tudo()
    if q=='base':
        import cena,luz; limpa(); cena.monta(); base(*le()); luz.sol((.808,-.525,-.268),20,'#ffab5e',.6); luz.ceuhdr('industrial_sunset_puresky',0,6); sondas(); bpy.ops.wm.save_as_mainfile(filepath=OUT+'/base.blend',compress=False); print('salvo',round(time.time()-T0,1))
    if q=='assa':                                                                    # assa alvo|sondas amostras [sol]
        bpy.ops.wm.open_mainfile(filepath=OUT+'/base.blend'); sol='sol' in sys.argv; a=assa(sys.argv[2],int(sys.argv[3]),sol); np.save(f"{OUT}/luz_{sys.argv[2]}{'_sol' if sol else ''}.npy",a); print('assado',a.shape,a.mean(0),np.isnan(a).sum(),round(time.time()-T0,1))
    if q=='esfera':                                                                  # a luz do Solis sozinha, pra ela subir e descer com o que ele faz: esfera alvo|sondas amostras
        bpy.ops.wm.open_mainfile(filepath=OUT+'/base.blend'); bpy.context.scene.world.node_tree.nodes['Background'].inputs[1].default_value=0
        [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.type=='LIGHT' and not (o.location-V((.15,9.0,2.78))).length<.35]; print('luzes',[(o.name,tuple(round(x,2) for x in o.location),o.data.energy) for o in bpy.data.objects if o.type=='LIGHT'])
        for m in bpy.data.materials:
            if m.use_nodes and m.name.split('.')[0]!='sol':
                for n in m.node_tree.nodes:
                    if n.type=='EMISSION': n.inputs['Strength'].default_value=0
                    if n.type=='BSDF_PRINCIPLED': n.inputs['Emission Strength'].default_value=0
        a=assa(sys.argv[2],int(sys.argv[3]),False); np.save(f'{OUT}/esfera_{sys.argv[2]}.npy',a); print('assado',a.shape,a.mean(0),a.max(0),round(time.time()-T0,1))
