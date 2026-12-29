"""Da casa no Blender pro ao vivo, pelo mesmo caminho do galpão (../galpao/exporta.py): junta por material, corta em pedaços pequenos e
calcula a luz em cada ponto. Aqui a luz sai em três partes, porque cada uma se mexe sozinha: o dia (céu e o que o sol espalha), as
lâmpadas e o fogo.
   leva.py malha                          -> out/vivo/malha.npz
   leva.py plantas                        -> onde fica cada planta e cada árvore perto (verde.npz)
   leva.py base                           -> base.blend: a casa junta, o terreno e a mata, pronta pra calcular
   leva.py assa dia|sol|lamp|fogo alvo|sondas amostras"""
import sys,os,time,json; AQ=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQ,AQ+'/../galpao']; T0=time.time()
from nucleo import *; import numpy as np, exporta as G, luz, fora, casa, dentro
OUT=AQ+'/out/vivo'; G.OUT=OUT; os.makedirs(OUT,exist_ok=True)
PASSO={'telham':9,'telha':.34,'tabuao':.17,'deck':.2,'tora':.17,'toraf':.2,'pinus':.17,'lenha':.4,'cortina':.12,'tampo2':.12,'vidro':.6,'papel':9,'latao':9,'ferro':.3,'mel':.3,'aco':9,'calafeto':.3}
PULA=('fumaca','chamas','agua','nevoa'); SOL=(235,14,11,'#ffc081'); CEU=('kloppenheim_06_puresky',88,1.8); LAMP=1.4; FOGO=(-3.6,3.4)
def soldireto():
    a,e=math.radians(SOL[0]),math.radians(SOL[1]); return V((-math.cos(a)*math.cos(e),-math.sin(a)*math.cos(e),-math.sin(e)))
def ambiente(ang=.6): luz.sol(tuple(soldireto()),SOL[2],SOL[3],ang); luz.ceuhdr(*CEU)
def malha():
    limpa(); dentro.CHEIA=True; casa.monta(); dentro.monta(); fora.terreno(); fora.montanhas(); bpy.context.view_layer.update(); print('monta',round(time.time()-T0,1)); J={}; N=0
    json.dump({'fogo':[list(o.matrix_world.translation) for o in bpy.context.view_layer.objects if o.get('din')=='chama'],'lampadas':[[*o.location,o.data.energy] for o in bpy.data.objects if o.type=='LIGHT']},open(OUT+'/pontos.json','w'))
    for o in list(bpy.context.view_layer.objects):
        if o.type!='MESH' or not len(o.data.polygons) or o.modifiers: continue
        mt=[m.name if m else 'preto' for m in o.data.materials] or ['preto']; m0=mt[0]
        if m0 in PULA: continue
        chao=m0=='terreno'; longe=m0=='serra' or o.name=='terreno_longe'; proprio=(m0 in CAT or m0 in PASSO or m0[:2] in('l#','et')) and not chao; me=o.data if proprio or chao or longe else G.leve(o); novo=None
        if proprio and max(o.dimensions)>.25 and PASSO.get(m0,.16)<9: novo=G.fatia(me,PASSO.get(m0,.16)); me=novo or me
        me.calc_loop_triangles(); nt=len(me.loop_triangles); nl=len(me.loops)
        if not nt: continue
        lt=np.empty(nt*3,'i4'); me.loop_triangles.foreach_get('loops',lt); pt=np.empty(nt,'i4'); me.loop_triangles.foreach_get('polygon_index',pt); lv=np.empty(nl,'i4'); me.loops.foreach_get('vertex_index',lv); co=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',co); co=co.reshape(-1,3); no=np.empty(nl*3); me.corner_normals.foreach_get('vector',no); no=no.reshape(-1,3); uv=np.zeros((nl,2))
        if me.uv_layers: u=me.uv_layers.get('UV') or me.uv_layers[0]; uv=np.empty(nl*2); u.uv.foreach_get('vector',uv); uv=uv.reshape(-1,2)
        mi=np.zeros(len(me.polygons),'i4'); me.polygons.foreach_get('material_index',mi); so=np.full(len(me.polygons),.5); a=me.attributes.get('sorte')
        if a and a.domain=='FACE': a.data.foreach_get('value',so)
        ex=np.zeros((nl,4)); a=me.attributes.get('mix')
        if a: k=np.empty(len(me.vertices)*4); a.data.foreach_get('color',k); ex=k.reshape(-1,4)[lv]
        a=me.attributes.get('beiral')
        if a: k=np.empty(len(a.data)); a.data.foreach_get('value',k); ex[:,0]=k[lv] if a.domain=='POINT' else k if a.domain=='CORNER' else k[np.repeat(np.arange(len(me.polygons)),[p.loop_total for p in me.polygons])]
        if 'cad' in o: ex[:,0]=(o['cad'][0]+1)/255; ex[:,1]=o['cad'][1]/255
        W=np.array(o.matrix_world); P=co[lv[lt]]@W[:3,:3].T+W[:3,3]; NI=np.linalg.inv(W[:3,:3]); Q=no[lt]@NI; Q/=np.linalg.norm(Q,axis=1,keepdims=True)+1e-12
        if np.linalg.det(W[:3,:3])<0: P=P.reshape(-1,3,3)[:,::-1].reshape(-1,3); Q=Q.reshape(-1,3,3)[:,::-1].reshape(-1,3); lt=lt.reshape(-1,3)[:,::-1].reshape(-1)
        mm=np.clip(mi[pt],0,len(mt)-1); suf='~fora' if longe else '~cad' if 'cad' in o else ''
        for k in np.unique(mm): s=np.repeat(mm==k,3); J.setdefault(mt[k]+suf,[]).append((P[s],Q[s],uv[lt][s],np.repeat(so[pt],3)[s],ex[lt][s]))
        N+=nt
        if novo: bpy.data.meshes.remove(novo)
    print('junta',N,len(J),round(time.time()-T0,1)); D={}; tv=0
    for n,L in J.items():
        A=np.concatenate([np.concatenate([x[0],x[1],x[2],x[3][:,None],x[4]],1) for x in L]).reshape(-1,3,13); b=n.split('~')[0]
        if b not in PASSO and '~' not in n and b!='terreno':                                        # aresta comprida: corta no meio, igual dos dois lados
            for _ in range(5):
                p=A[:,:,:3]; e=np.linalg.norm(p-np.roll(p,-1,1),axis=2); c=e>.24
                if not c.any(): break
                f=c.sum(1); a=A[f>0]; k=np.argmax(np.where(c[f>0],e[f>0],0),1); i=np.arange(len(a)); v0,v1,v2=a[i,k],a[i,(k+1)%3],a[i,(k+2)%3]; m=(v0+v1)/2; A=np.concatenate([A[f==0],np.stack([v0,m,v2],1),np.stack([m,v1,v2],1)])
        A=A.reshape(-1,13); A[:,3:6]/=np.linalg.norm(A[:,3:6],axis=1,keepdims=True)+1e-12
        K=np.concatenate([np.round(A[:,:3]*2e4),np.round(A[:,3:6]*60),np.round(A[:,6:8]*4096),np.round(A[:,8:9]*200),np.round(A[:,9:]*255)],1).astype('i4'); K=np.ascontiguousarray(K).view([('',K.dtype)]*13).ravel(); _,ix,inv=np.unique(K,return_index=True,return_inverse=True); T=inv.reshape(-1,3).astype('u4'); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; B=A[ix].astype('f4'); D[n]=(B[:,:3],B[:,3:6],B[:,6:8],B[:,8],B[:,9:],T); tv+=len(ix)
    nomes=sorted(D); print('vértices',tv,'triângulos',sum(len(D[n][5]) for n in nomes),round(time.time()-T0,1)); print(sorted(((len(D[n][0]),n) for n in nomes),reverse=True)[:24])
    np.savez(OUT+'/malha.npz',nomes=np.array(nomes),**{f'{i}_{k}':D[n][j] for i,n in enumerate(nomes) for j,k in enumerate('pqusxt')})
def le(): d=np.load(OUT+'/malha.npz'); n=[str(x) for x in d['nomes']]; return n,{x:tuple(d[f'{i}_{k}'] for k in 'pqusxt') for i,x in enumerate(n)}
MATA_PERTO=15.                                                                            # daqui pra longe a árvore é placa
PERTO=23.; ONDE=lambda x,y: math.hypot(max(0,abs(x)-6),max(0,y-6,-y-9))                             # distância até onde dá pra andar
def plantas():
    """as mesmas plantas dos quadros (o mesmo sorteio), separadas em perto, com folha de verdade, e longe, que é placa"""
    D={}; fora.especie=lambda n,*a,**k: fora.ESP.setdefault(n,type('E',(),{'objects':range({'flor':5,'dente':5,'urtiga':6,'pedra2':7,'galho':3}.get(n,1))})()); fora.semeia=lambda n,p: D.setdefault(n,[]).extend(p); q=random.Random(3); limpa(); fora.chaoverde(q); fora.floresta(q); dentro.CHEIA=True
    dentro.telhado_vivo(); R={}; mapa={'junco':'capim','capimt':'capim','abetol':'abeto','mudal':'muda'}
    for n,p in D.items():
        a=np.array([(x[0],x[1],x[2],x[3],x[4],x[5],x[6] if len(x)>6 else 0,x[7] if len(x)>7 else 0,ONDE(x[0],x[1])) for x in p],'f4'); R.setdefault(mapa.get(n,n),[]).append(a)
    R={k:np.concatenate(v) for k,v in R.items()}; np.savez(OUT+'/verde.npz',**R); print({k:(len(v),int((v[:,8]<PERTO).sum()),int((v[:,8]<10).sum())) for k,v in R.items()},round(time.time()-T0,1))
def pontos_luz():
    """onde medir a luz das plantas: um ponto por moita, três alturas por árvore"""
    Z=np.load(OUT+'/verde.npz'); P=[]; I=[]; H={0:18.8,1:14,2:14.4}; HM={0:8.7,1:7.7,2:5.75}
    for n in sorted(Z.files):
        a=Z[n]; i=len(P)
        if n in('abeto','muda','arvoreta'):
            for x in a:
                h=(H if n=='abeto' else HM)[int(x[5])%3]*x[4] if n!='arvoreta' else 4.5*x[4]; d=V((-x[0],-x[1]-3)); r=h*(.17 if n=='abeto' else .26); d=d/(d.length+1e-6)*r
                for t in (.22,.55,.92): P.append((x[0]+d.x*(1.25-t),x[1]+d.y*(1.25-t),x[2]+h*t))
        else: P+=[(x[0],x[1],x[2]+.09) for x in a]
        I.append((n,i,len(P)-i))
    return np.array(P,'f4'),I
def base():
    limpa(); dentro.CHEIA=True; casa.monta(); dentro.monta(); nomes,D=le()
    for o in list(bpy.data.objects):
        if o.type in('MESH','EMPTY') and not (o.data and o.data.materials and o.data.materials[0] and o.data.materials[0].name.split('.')[0] in ('chamas',)): bpy.data.objects.remove(o)
    fora.mat_chao(); fora.montanhas(); [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.name.startswith('serra')]; fora.agua()
    D4={n:(d[0],d[1],d[2],d[3],d[5]) for n,d in D.items()}; Cad=[n for n in nomes if '~cad' in n]; Casa=[n for n in nomes if '~cad' not in n]
    mats=bpy.data.materials
    def faz(nome,L,com,off=0):
        P=np.concatenate([D4[n][0]+D4[n][1]*off for n in L]); Q=np.concatenate([D4[n][1] for n in L]); U=np.concatenate([D4[n][2] for n in L]); S=np.concatenate([D4[n][3] for n in L]); X=np.concatenate([D[n][4] for n in L]); b=np.cumsum([0]+[len(D4[n][0]) for n in L]); T=np.concatenate([D4[n][4]+b[i] for i,n in enumerate(L)]); mi=np.concatenate([np.full(len(D4[n][4]),i) for i,n in enumerate(L)])
        me=bpy.data.meshes.new(nome); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.ravel()); me.loops.add(len(T)*3); me.loops.foreach_set('vertex_index',T.ravel().astype('i4')); me.polygons.add(len(T)); me.polygons.foreach_set('loop_start',np.arange(0,len(T)*3,3,'i4')); [me.uv_layers.new(name=x).uv.foreach_set('vector',U[T.ravel()].ravel()) for x in ('UV','UVMap')]
        if com: me.attributes.new('sorte','FLOAT','POINT').data.foreach_set('value',S); me.attributes.new('beiral','FLOAT','POINT').data.foreach_set('value',X[:,0]); me.color_attributes.new('mix','FLOAT_COLOR','POINT').data.foreach_set('color',X.ravel()); [me.color_attributes.new(c,'FLOAT_COLOR','POINT').data.foreach_set('color',np.ones(len(P)*4,'f4')) for c in ('Color','Color.001')]; [me.materials.append(mats[n.split('~')[0]]) for n in L]; me.polygons.foreach_set('material_index',mi.astype('i4'))
        me.update(); me.validate(); me.normals_split_custom_set_from_vertices(Q); o=bpy.data.objects.new(nome,me); bpy.context.scene.collection.objects.link(o); return o
    faz('casa',Casa,1); a=faz('alvo',[n for n in nomes if n not in('vidro','vidroc')],0,.0012); w=mats.new('alvo'); w.use_nodes=True; b=w.node_tree.nodes['Principled BSDF']; b.inputs['Specular IOR Level'].default_value=0; b.inputs['Base Color'].default_value=(.8,.8,.8,1); a.data.materials.append(w); a.data.color_attributes.new('luz','FLOAT_COLOR','POINT')
    # sondas: uma grade fina na casa e na varanda, outra larga no terreno, e um ponto por planta
    E=[]; inf=[]
    for lo,hi,ps in (((-4.05,-2.9,.60),(4.05,6.85,5.9),.34),((-24,-19,-.6),(24,15,10),1.5)):
        lo,hi=np.array(lo),np.array(hi); n=np.ceil((hi-lo)/ps).astype(int)+1; g=[np.linspace(lo[k],hi[k],n[k]) for k in range(3)]; Z,Y,X=np.meshgrid(g[2],g[1],g[0],indexing='ij'); inf.append({'n':n.tolist(),'lo':lo.tolist(),'hi':hi.tolist(),'i':sum(len(e) for e in E)}); E.append(np.stack([X,Y,Z],-1).reshape(-1,3))
    PL,I=pontos_luz(); C=np.concatenate(E); json.dump({'grades':inf,'total':len(C),'plantas':I},open(OUT+'/sondas.json','w')); e=.0006; Dr=np.array([[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]],float); P=[]
    for d in Dr: u=np.roll(d,1); v=np.cross(d,u); P+=[C+d*e*2-u*e-v*e*.6,C+d*e*2+u*e-v*e*.6,C+d*e*2+v*e]
    P=np.stack(P,1).reshape(-1,3); d=np.array([0,0,1.]); F=[]
    for d in ((0,0,1.),(0,-.8,.6)): d=np.array(d); u=np.array([1.,0,0]); v=np.cross(d,u); F+=[PL-u*e-v*e*.6,PL+u*e-v*e*.6,PL+v*e]                   # planta: de cima e de quem olha do lago
    P=np.concatenate([P,np.stack(F,1).reshape(-1,3)]); me=bpy.data.meshes.new('sondas'); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.ravel()); me.loops.add(len(P)); me.loops.foreach_set('vertex_index',np.arange(len(P),dtype='i4')); me.polygons.add(len(P)//3); me.polygons.foreach_set('loop_start',np.arange(0,len(P),3,'i4')); me.uv_layers.new(name='UV'); me.update(); s=bpy.data.objects.new('sondas',me); bpy.context.scene.collection.objects.link(s); me.materials.append(w); me.color_attributes.new('luz','FLOAT_COLOR','POINT'); print('sondas',[x['n'] for x in inf],len(C),'plantas',len(PL))
    for o in (a,s): [setattr(o,k,False) for k in ('visible_diffuse','visible_glossy','visible_transmission','visible_volume_scatter','visible_shadow')]
    # a mata que tapa o céu e o sol, com as árvores leves
    Z=np.load(OUT+'/verde.npz')
    for esp,arq,nv in (('abeto','abeto',1),('muda','muda',1),('arvoreta','muda',0),('pedra','capim',0)):
        M_=np.load(f'{OUT}/plantas_{arq}.npz'); JJ=json.load(open(f'{OUT}/plantas_{arq}.json')); src=fora.especie(esp,'x',tinta=None); MT={m.name.split('.')[0]:m for o in src.objects for m in o.data.materials}; cl=bpy.data.collections.new('L_'+esp); bpy.context.scene.collection.children.link(cl)
        for v in range(9):
            L=[(i,j) for i,j in enumerate(JJ) if j['esp']==esp and j['var']==v and j['nivel']==nv]
            if not L: continue
            P=np.concatenate([M_[f'{i}_p'] for i,_ in L]); U=np.concatenate([M_[f'{i}_u'] for i,_ in L]); b=np.cumsum([0]+[j['v'] for _,j in L]); T=np.concatenate([M_[f'{i}_t']+b[k] for k,(i,_) in enumerate(L)]); me=bpy.data.meshes.new(f'L_{esp}_{v}'); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.ravel()); me.loops.add(len(T)*3); me.loops.foreach_set('vertex_index',T.ravel().astype('i4')); me.polygons.add(len(T)); me.polygons.foreach_set('loop_start',np.arange(0,len(T)*3,3,'i4')); me.uv_layers.new(name='UVMap').uv.foreach_set('vector',U[T.ravel()].ravel()); [me.color_attributes.new(c,'FLOAT_COLOR','POINT').data.foreach_set('color',np.ones(len(P)*4,'f4')) for c in ('Color','Color.001')]; [me.materials.append(MT[j['mat']]) for _,j in L]; me.polygons.foreach_set('material_index',np.concatenate([np.full(j['t'],k,'i4') for k,(_,j) in enumerate(L)])); me.polygons.foreach_set('use_smooth',[True]*len(T)); me.update(); me.validate(); cl.objects.link(bpy.data.objects.new(f'L_{esp}_{v:02d}',me))
        bpy.context.view_layer.layer_collection.children['L_'+esp].exclude=True; fora.ESP[esp]=cl; bpy.data.collections.remove(src); fora.semeia(esp,[tuple(map(float,x[:5]))+(int(x[5])%max(1,len(cl.objects)),float(x[6]),float(x[7])) for x in Z[esp]])
    ambiente(0)
    for o in bpy.data.objects:
        if o.type=='LIGHT' and o.data.type=='POINT': o.data.energy*=LAMP
    bpy.data.orphans_purge(do_recursive=True); bpy.ops.wm.save_as_mainfile(filepath=OUT+'/base.blend',compress=False); print('salvo',round(time.time()-T0,1))
def assa(luz_,alvo,am):
    bpy.ops.wm.open_mainfile(filepath=OUT+'/base.blend'); s=bpy.context.scene; s.render.engine='CYCLES'; c=s.cycles; c.samples=am; c.use_adaptive_sampling=False; c.max_bounces=6; c.diffuse_bounces=5; c.glossy_bounces=2; c.transparent_max_bounces=12; c.sample_clamp_indirect=4; c.caustics_reflective=c.caustics_refractive=False; c.use_denoising=False
    if luz_ in('lamp','fogo'): s.world.node_tree.nodes['Background'].inputs[1].default_value=0
    if luz_=='sol': s.world.node_tree.nodes['Background'].inputs[1].default_value=0
    for o in list(bpy.data.objects):
        if o.type!='LIGHT': continue
        f=o.data.type=='POINT' and math.hypot(o.location.x-FOGO[0],o.location.y-FOGO[1])<.45 and o.location.z<1.4; t='sol' if o.data.type=='SUN' else 'fogo' if f else 'lamp'
        if not (t==luz_ or luz_=='dia' and t=='sol'): bpy.data.objects.remove(o)
    print('luzes',[(o.name,o.data.type) for o in bpy.data.objects if o.type=='LIGHT'])
    for m in bpy.data.materials:                                                                  # quem brilha só brilha na sua parte
        if not m.use_nodes: continue
        k='fogo' if m.name.split('.')[0] in('chamas','brasa') else 'lamp'
        if k==luz_: continue
        for n in m.node_tree.nodes:
            if n.type in('EMISSION','BSDF_PRINCIPLED'):
                e=n.inputs['Strength' if n.type=='EMISSION' else 'Emission Strength']; [m.node_tree.links.remove(l) for l in list(e.links)]; e.default_value=0
    if luz_ in('dia','sol','lamp'): [bpy.data.objects.remove(o) for o in list(bpy.data.objects) if o.type=='MESH' and o.data.materials and o.data.materials[0] and o.data.materials[0].name.split('.')[0]=='chamas']
    b=s.render.bake; b.target='VERTEX_COLORS'; b.use_clear=True; o=bpy.data.objects[alvo]; bpy.context.view_layer.objects.active=o; [x.select_set(x==o) for x in bpy.context.view_layer.objects]; o.data.color_attributes.active_color=o.data.color_attributes['luz']
    def passa(q,am):
        c.samples=am; bpy.ops.object.bake(type='DIFFUSE',pass_filter=q,margin=0); a=np.empty(len(o.data.vertices)*4,'f4'); o.data.color_attributes['luz'].data.foreach_get('color',a); return a.reshape(-1,4)[:,:3].copy()
    # o dia sai sem o sol direto, que é ao vivo: o que rebate (sol e céu) mais o céu direto. Subtrair o sol depois sobra luz onde a sombra é furada
    if luz_=='dia': a=passa({'INDIRECT'},am); [bpy.data.objects.remove(x) for x in list(bpy.data.objects) if x.type=='LIGHT']; a=a+passa({'DIRECT'},max(am,64))
    else: a=passa({'DIRECT'} if luz_=='sol' else {'DIRECT','INDIRECT'},am)
    np.save(f'{OUT}/luz_{alvo}_{luz_}.npy',a); print('assado',luz_,alvo,am,a.shape,a.mean(0).round(3),a.max(0).round(1),int(np.isnan(a).sum()),round(time.time()-T0,1))
def efeitos():
    """o que se mexe não entra na luz calculada: as chamas, as brasas do sopro e a fumaça vão como folhas soltas"""
    limpa(); dentro.lareira(); dentro.fumaca(); bpy.context.view_layer.update(); R={}
    for nome in('chamas','fumaca'):
        P=[];U=[];S=[];T=[];B=[];b=0
        for o in bpy.data.objects:
            if o.type!='MESH' or not o.data.materials or o.data.materials[0].name!=nome: continue
            me=o.data; me.calc_loop_triangles(); W=o.matrix_world; a=me.attributes.get('sorte'); so=a.data[0].value if a else .5; u=me.uv_layers[0].data; base=W.translation
            for l in me.loops: P.append(W@me.vertices[l.vertex_index].co); U.append(u[l.index].uv[:]); S.append(so); B.append(base[:])
            T+=[[b+i for i in t.loops] for t in me.loop_triangles]; b+=len(me.loops)
        R.update({nome+'_p':np.array(P,'f4'),nome+'_u':np.array(U,'f4'),nome+'_s':np.array(S,'f4'),nome+'_b':np.array(B,'f4'),nome+'_t':np.array(T,'u4')}); print(nome,len(P),len(T))
    np.savez(OUT+'/efeitos.npz',**R)
def mascara(N=1024,larg=44.,alt_=26.):
    """a sombra das árvores de longe, com a borda macia do sol: um plano virado pro sol, antes do terreiro"""
    bpy.ops.wm.open_mainfile(filepath=OUT+'/base.blend'); nomes,D=le(); fora.ESP.clear(); Z=np.load(OUT+'/verde.npz')
    for o in list(bpy.data.objects):
        if o.type=='LIGHT' and o.data.type!='SUN' or o.type=='MESH' and not o.name.startswith('L_'): bpy.data.objects.remove(o)
    d=soldireto(); u=V((0,0,1)).cross(d).normalized(); v=d.cross(u); c=V((0,-3,3))-d*22
    for n in ('terreno~fora','serra~fora'): p,q_,u_,s_,x_,t_=D[n]; me=bpy.data.meshes.new(n); me.from_pydata(p.tolist(),[],t_.tolist()); bpy.context.scene.collection.objects.link(bpy.data.objects.new(n,me))
    for esp in('abeto','muda'):
        fora.ESP[esp]=bpy.data.collections['L_'+esp]; fora.semeia(esp,[tuple(map(float,x[:5]))+(int(x[5])%3,float(x[6]),float(x[7])) for x in Z[esp] if x[8]>=MATA_PERTO])
    g=[c+u*((i+.5)/N-.5)*larg+v*((j+.5)/(N//2)-.5)*alt_ for j in range(N//2) for i in range(N)]; P=np.array([p[:] for p in g],'f4'); i=np.arange(N//2-1)[:,None]*N+np.arange(N-1); i=i.ravel(); F=np.stack([i,i+1,i+N+1,i+N],1); me=bpy.data.meshes.new('m'); me.from_pydata(P.tolist(),[],F.tolist()); me.uv_layers.new(name='UV'); o=bpy.data.objects.new('mascara',me); bpy.context.scene.collection.objects.link(o)
    if me.polygons[0].normal.dot(-d)<0: me.flip_normals()
    w=bpy.data.materials.new('alvo'); w.use_nodes=True; b=w.node_tree.nodes['Principled BSDF']; b.inputs['Specular IOR Level'].default_value=0; b.inputs['Base Color'].default_value=(.8,.8,.8,1); me.materials.append(w); me.color_attributes.new('luz','FLOAT_COLOR','POINT'); [setattr(o,k,False) for k in ('visible_diffuse','visible_shadow')]
    for l in bpy.data.lights:
        if l.type=='SUN': l.angle=math.radians(.7)
    s=bpy.context.scene; s.world.node_tree.nodes['Background'].inputs[1].default_value=0; s.render.engine='CYCLES'; k=s.cycles; k.samples=24; k.use_adaptive_sampling=False; k.transparent_max_bounces=24; k.use_denoising=False; b=s.render.bake; b.target='VERTEX_COLORS'; bpy.context.view_layer.objects.active=o; [x.select_set(x==o) for x in bpy.context.view_layer.objects]; me.color_attributes.active_color=me.color_attributes['luz']; bpy.ops.object.bake(type='DIFFUSE',pass_filter={'DIRECT'},margin=0)
    a=np.empty(len(me.vertices)*4,'f4'); me.color_attributes['luz'].data.foreach_get('color',a); a=a.reshape(N//2,N,4)[...,0]; cheio=SOL[2]/math.pi; print('sol livre',a.max(),cheio,'médio',(a/cheio).mean()); m=np.clip(a/cheio,0,1); from PIL import Image; Image.fromarray((m*255+.5).astype('u1')).save(OUT+'/mascara.png'); b3=lambda q:[q[0],q[2],-q[1]]
    json.dump({'c':b3(c),'u':b3(u),'v':b3(v),'larg':larg,'alt':alt_},open(OUT+'/mascara.json','w')); print('mascara',round(time.time()-T0,1))
if __name__=='__main__':
    q=sys.argv[1]
    if q=='assa': assa(sys.argv[2],sys.argv[3],int(sys.argv[4]))
    else: globals()[q]()
