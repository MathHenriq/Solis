"""Da vila no Blender pro ao vivo. Aproveita os pedaços já montados (prova.py) e o caminho da casa do lago (../casa/leva.py).
A luz sai em partes que não dependem umas das outras: o céu de cada clima, as lâmpadas da rua e as de dentro das casas. Assim três
climas não pesam três vezes: o sol é ao vivo, a chuva e a noite guardam só a força (o céu delas é quase de uma cor só), e as lâmpadas
servem pra todas.
   leva.py malha norte|sul|rua|amb   (um processo por pedaço, os quatro ao mesmo tempo)   -> p_*.npz e p_*.json
   leva.py junta                     -> tudo.npz: tudo junto por material, cortado onde a luz precisa variar
   leva.py plantas                   -> verde.npz: onde fica cada planta e cada árvore
   leva.py visto                     -> malha.npz: sem o que nunca aparece pra quem anda (visto.c, ~40 s)
   leva.py alvo                      -> alvo.npz: os pontos onde a luz é calculada (malha, sondas, plantas, árvores)
   leva.py assa sol 1 1; leva.py assa dia|chuva|noite|rua|casa 16 1, depois 16 2, 16 3...  -> luz_*.npy: cada rodada soma na anterior
                                        (um de cada vez: cada um usa 12 GB; o dia sai com o sol junto e a embalagem tira o sol)
   leva.py poca                      -> poca.png: onde a água para na rua, o mesmo ruído dos quadros"""
import sys,os,time,json; AQ=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQ,AQ+'/../casa',AQ+'/../galpao']; T0=time.time()
from nucleo import *; import numpy as np, luz, fora, vila, londres; from vila import ZV,YC,LR,CAL,JAR,TR
OUT=AQ+'/out/vivo'; os.makedirs(OUT,exist_ok=True); PARTES=('norte','sul','rua','amb'); FACE=LR+CAL+.09
PULA=('fumaca','chamas','agua','nevoa','serra','velinha'); GRANDE=('rua','terreno'); CLARO=('cort','cupula','leque','claroc','face','vidroac','clara','bulbo','lamp2','lamp3'); LIVRO=3.; DECASA=('cupula','leque','clara','vidroac'); PLACAS=(('abeto','fir_tree_01'),('muda','fir_sapling_medium')); ACESO={}; MOLHA=(); NOVAS=(); PRE='v_'; SO_LUZ=(); LEVES=('amb',); TIROS=900000; LIMITE=12000; CID=os.path.dirname(os.path.abspath(londres.__file__))
def dentro_casa(x,y,z=1):
    """a casa em que o ponto está: 0..6 na fileira de cima, 7..11 na de baixo, 12 o galpão; -1 na rua"""
    if -121.6<x<-103.9 and abs(y-YC)<5.75 and z<17: return 12
    d=abs(y-YC)-FACE
    if not .02<d<8.3: return -1
    for i,(s,a,b) in enumerate(CASAS):
        if s*(y-YC)>0 and a<=x<b: return i
    return -1
def _casas():
    L=[]
    for s,x,F in ((1,-97.6,londres.NORTE),(-1,-93.8,londres.SUL_A),(-1,JAR[1]+.2,londres.SUL_B)):
        for c in F: L.append((s,x,x+c[0])); x+=c[0]
    return L
CASAS=_casas()
def trecho(C): return np.digitize(C[:,0],(-89.5,-71,-46))                            # material pesado sai em quatro pedaços de rua
def rareia(n,a): return a,None                                                         # lugar grande joga fora aqui o capim que nunca se veria
def onde_fica(c,m0,parte):
    """de que casa é a peça, quanto ela está pra dentro da fachada, e se é do alto ou dos fundos (menos pontos de luz)"""
    da=dentro_casa(c.x,c.y,c.z); f=abs(c.y-YC)-FACE; return da,f,c.z>7.2 or (parte=='amb' and m0!='terreno') or da==12 or abs(c.y-YC)>13.2
def passo_da_luz(m0,parte,da,fundo,alto):
    """de quantos em quantos metros a luz é calculada na peça"""
    ps=.2 if m0=='rua' else 1.3 if parte=='amb' and m0[:5]=='pedra' else .62 if alto else .30 if da>=0 and fundo>.4 else .18; return max(ps,.36) if m0 in('piso','forro','reboco','papel') else ps
def leve(me,n,lim,cache={}):
    k=(me.name,lim)
    if k in cache: return cache[k]
    t=bpy.data.objects.new('t',me); bpy.context.scene.collection.objects.link(t); d=t.modifiers.new('d','DECIMATE'); d.ratio=lim/n; dg=bpy.context.evaluated_depsgraph_get(); dg.update(); r=bpy.data.meshes.new_from_object(t.evaluated_get(dg)); bpy.data.objects.remove(t); cache[k]=r; return r
def tris(me,W):
    """cantos dos triângulos no mundo: posição, normal, uv, sorte, mistura de cor e o material de cada triângulo"""
    me.calc_loop_triangles(); nt=len(me.loop_triangles); nl=len(me.loops); lt=np.empty(nt*3,'i4'); me.loop_triangles.foreach_get('loops',lt); pt=np.empty(nt,'i4'); me.loop_triangles.foreach_get('polygon_index',pt); lv=np.empty(nl,'i4'); me.loops.foreach_get('vertex_index',lv); co=np.empty(len(me.vertices)*3); me.vertices.foreach_get('co',co); no=np.empty(nl*3); me.corner_normals.foreach_get('vector',no); uv=np.zeros((nl,2))
    if me.uv_layers: u=me.uv_layers.get('UV') or me.uv_layers[0]; uv=np.empty(nl*2); u.uv.foreach_get('vector',uv); uv=uv.reshape(-1,2)
    mi=np.zeros(len(me.polygons),'i4'); me.polygons.foreach_get('material_index',mi); so=np.full(len(me.polygons),.5); a=me.attributes.get('sorte')
    if a and a.domain=='FACE': a.data.foreach_get('value',so)
    ex=np.zeros((nl,4)); a=me.attributes.get('mix')
    if a: k=np.empty(len(me.vertices)*4); a.data.foreach_get('color',k); ex=k.reshape(-1,4)[lv]
    a=me.attributes.get('beiral')
    if a: k=np.empty(len(a.data)); a.data.foreach_get('value',k); ex[:,0]=k[lv] if a.domain=='POINT' else k if a.domain=='CORNER' else k[np.repeat(np.arange(len(me.polygons)),[p.loop_total for p in me.polygons])]
    W=np.array(W); P=co.reshape(-1,3)[lv[lt]]@W[:3,:3].T+W[:3,3]; Q=no.reshape(-1,3)[lt]@np.linalg.inv(W[:3,:3]); Q/=np.linalg.norm(Q,axis=1,keepdims=True)+1e-12
    if np.linalg.det(W[:3,:3])<0: f=lambda q:q.reshape(-1,3)[:,::-1].reshape(-1); P=P.reshape(-1,3,3)[:,::-1].reshape(-1,3); Q=Q.reshape(-1,3,3)[:,::-1].reshape(-1,3); lt=f(lt)
    return P,Q,uv[lt],np.repeat(so[pt],3),ex[lt],mi[pt]
def malha(parte):
    import exporta as G
    bpy.ops.wm.open_mainfile(filepath=f'{AQ}/out/{PRE}{parte}.blend'); vl=bpy.context.view_layer; vl.update(); dg=bpy.context.evaluated_depsgraph_get(); J={}; S=[]; I={}; Lz=[]; N=[0,0]; cont={}
    for o in vl.objects:
        if o.type=='LIGHT' and o.data.type=='POINT': p=o.matrix_world.translation; Lz.append([o.data.name,*map(float,p),o.data.energy,dentro_casa(p.x,p.y,p.z)])
    for o in list(vl.objects):
        if o.type not in('MESH','FONT') or o.modifiers or o.get('din'): continue
        me=o.data if o.type=='MESH' else bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        if not len(me.polygons): continue
        mt=[m.name if m else 'preto' for m in me.materials] or ['preto']; m0=mt[0]; W=o.matrix_world; nb=me.name.split('.')[0]
        if m0 in PULA or m0.split('.')[0] in PULA: continue
        c=W@(sum((V(b) for b in o.bound_box),V())/8); d=max(o.dimensions); da,fundo,alto=onde_fica(c,m0,parte)
        if nb in('tufo','glicinia','cachos') or m0.startswith('island_tree'):                 # folhagem se repete: vai uma malha e o lugar de cada cópia
            k=nb if nb!='tufo' else me.name
            if k not in I: P,Q,U,so,ex,mi=tris(me,M.Identity(4)); I[k]={'dados':(P,Q,U,mi),'mats':mt,'onde':[]}
            I[k]['onde'].append([list(r) for r in W]); continue
        proprio=m0.split('|')[0] in CAT or m0[:2] in('l#','tr') or m0 in('cort','cupula','leque','claroc','face','vidroac','clara','bulbo','lamp2','lamp3','vidro','rua','terreno','listra','telham',*CLARO); n=sum(len(p.vertices)-2 for p in me.polygons) if len(me.polygons)<3e5 else len(me.polygons)*2; tmp=None
        if not proprio:                                                                        # escaneado: o que está atrás do vidro ou longe leva menos triângulo
            lim=int(700+2600*d) if da>=0 and fundo>.75 else int(1500+6500*d) if da>=0 else int(1700+6000*d); lim=min(lim,LIMITE)
            if parte=='amb': lim=min(lim,3500)
            if m0.startswith('book_'): lim=int(260+900*d)
            if n>lim*1.15: me=leve(me,n,lim)
        if parte in LEVES and m0[:5]=='pedra' and n>160: me=leve(me,n,max(110,int(n*.3)))         # as pedras do lago, vistas da trilha
        longe=m0=='terreno' and nb=='t_longe'
        if proprio and m0 not in('terreno','vidro','vidroc') and d>.25 and not nb=='txt':
            if d>.6 and da!=12 and m0 not in('cort','cupula','leque','rua','laje','piso','forro','reboco'): S.append(np.asarray(tris(me,W)[0],'f4'))   # a forma inteira, pra sombra do sol
            tmp=G.fatia(me,passo_da_luz(m0,parte,da,fundo,alto)); me=tmp or me
        P,Q,U,so,ex,mi=tris(me,W); suf='~fora' if longe else '~alto' if alto else '~in' if da>=0 and fundo>.4 else ''; mm=np.clip(mi,0,len(mt)-1); N[0]+=n; N[1]+=len(mi)
        for k in np.unique(mm):
            s=np.repeat(mm==k,3); q=np.concatenate([P[s],Q[s],U[s],so[s][:,None],ex[s]],1).astype('f4'); nome=mt[k] if '|' in mt[k] else mt[k] if mt[k][:2] in('l#','tr') else mt[k].split('.')[0]; J.setdefault(nome+suf,[]).append(q); cont[nome]=cont.get(nome,0)+len(q)//3
        if tmp: bpy.data.meshes.remove(tmp)
        if o.type=='FONT': bpy.data.meshes.remove(me)
    print(parte,'triângulos',N,'materiais',len(J),'folhagens',len(I),'sombra',sum(len(x)//3 for x in S),round(time.time()-T0,1)); print(sorted(((v,k) for k,v in cont.items()),reverse=True)[:16])
    nomes=sorted(J); np.savez(f'{OUT}/p_{parte}.npz',nomes=np.array(nomes),sombra=np.concatenate(S) if S else np.zeros((0,3),'f4'),**{f'{i}':np.concatenate(J[n]) for i,n in enumerate(nomes)},**{f'I{i}_{q}':x for i,k in enumerate(I) for q,x in zip('pqum',I[k]['dados'])})
    json.dump({'luzes':Lz,'folhagem':[{'n':k,'mats':v['mats'],'onde':v['onde']} for k,v in I.items()]},open(f'{OUT}/p_{parte}.json','w'))
def grupo_de(n):
    """tinta lisa vira um material só, com a cor em cada ponto: menos troca de material a cada quadro"""
    b=n.split('~')[0]; suf=n[len(b):]
    if b[:2]=='l#': c=np.array([min(3,x*2.6+.02) for x in lin(b[1:])])/LIVRO; return 'livros'+suf,c,1.,0.
    if b in CLARO or b not in CAT or CAT[b][0] or b in('terreno','rua'): return n,None,0,0
    _,_,cor,asp,met,var,_=CAT[b]; return ('metal' if met>.8 else 'meio' if met>.2 else 'tinta')+suf,np.array(lin(cor)),asp,var
def solda(A):
    """junta cantos iguais; A: posição 3, normal 3, uv 2, sorte 1, mistura 4"""
    K=np.concatenate([np.round(A[:,:3]*1e4),np.round(A[:,3:6]*50),np.round(A[:,6:8]*2048),np.round(A[:,8:9]*100),np.round(A[:,9:]*255)],1).astype('i4'); K=np.ascontiguousarray(K).view([('',K.dtype)]*13).ravel(); _,ix,inv=np.unique(K,return_index=True,return_inverse=True); T=inv.reshape(-1,3).astype('u4'); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; return A[ix],T
def corta(A,lim):
    """aresta comprida: corta no meio, igual dos dois lados"""
    for _ in range(6):
        p=A[:,:,:3]; e=np.linalg.norm(p-np.roll(p,-1,1),axis=2); c=e>lim
        if not c.any(): break
        f=c.any(1); a=A[f]; k=np.argmax(e[f],1); i=np.arange(len(a)); v0,v1,v2=a[i,k],a[i,(k+1)%3],a[i,(k+2)%3]; m=(v0+v1)/2; A=np.concatenate([A[~f],np.stack([v0,m,v2],1),np.stack([m,v1,v2],1)])
    return A
def junta():
    J={}; S=[]
    for p in PARTES:
        d=np.load(f'{OUT}/p_{p}.npz'); S.append(d['sombra'])
        for i,n in enumerate(d['nomes']):
            A=d[str(i)]; n=str(n); g,c,asp,var=grupo_de(n)
            if c is not None: A=A.copy(); A[:,9:12]=np.sqrt(np.clip(c[None]*(1-var*.7+var*1.2*A[:,8:9]),0,1)); A[:,12]=asp; A[:,8]=.5; A[:,6:8]=A[:,6:8]
            J.setdefault(g,[]).append(A)
    D={}; tv=0
    for n,L in J.items():
        A=np.concatenate(L).reshape(-1,3,13); b,_,suf=n.partition('~'); proprio=b in CAT or b in('tinta','meio','metal','cort','listra')
        if proprio and suf!='fora' and b not in('rua','terreno'): A=corta(A,{'':.26,'in':.5,'alto':.9}[suf])
        A=A.reshape(-1,13); A[:,3:6]/=np.linalg.norm(A[:,3:6],axis=1,keepdims=True)+1e-12; B,T=solda(A); D[n]=(B,T); tv+=len(B)
    nomes=sorted(D); print('vértices',tv,'triângulos',sum(len(D[n][1]) for n in nomes),'materiais',len(nomes),round(time.time()-T0,1)); print(sorted(((len(D[n][0]),n) for n in nomes),reverse=True)[:40])
    s=np.concatenate(S); K=np.round(s*500).astype('i4'); k=np.ascontiguousarray(K).view([('',K.dtype)]*3).ravel(); _,ix,inv=np.unique(k,return_index=True,return_inverse=True); T=inv.reshape(-1,3); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; T=np.unique(T,axis=0); print('sombra',len(ix),len(T))
    np.savez(OUT+'/tudo.npz',nomes=np.array(nomes),sv=s[ix].astype('f4'),st=T.astype('u4'),**{f'{i}_{k}':D[n][j] for i,n in enumerate(nomes) for j,k in enumerate('at')})
def le(arq='malha'): d=np.load(f'{OUT}/{arq}.npz'); n=[str(x) for x in d['nomes']]; return n,{x:(d[f'{i}_a'],d[f'{i}_t']) for i,x in enumerate(n)},d
def olhos():
    """de onde se olha: a rua inteira, o jardim e a trilha. A altura baixa vale pelo reflexo do chão molhado"""
    L=[(x,YC+y,z) for x in np.arange(-101,-46.5,2.3) for y in(-3.9,-2.1,0,2.1,3.9) for z in(1.95,.42)]; c=(JAR[0]+JAR[1])/2; L+=[(c+dx,y,1.9) for dx in(-2.8,0,2.8) for y in(10,7.4,4.6,2,-.6)]
    for (a,b),(e,f) in zip(TR,TR[1:]):
        n=max(1,round(math.hypot(e-a,f-b)/2.2))
        for i in range(n): t=i/n; x,y=a+(e-a)*t,b+(f-b)*t; L+=[(x,y+o,vila.alt(x,y+o)+1.7) for o in(-1.2,1.2)]
    return L
def _malha_np(nome,P,T,N=None):
    me=bpy.data.meshes.new(nome); me.vertices.add(len(P)); me.vertices.foreach_set('co',np.asarray(P,'f4').ravel()); me.loops.add(len(T)*3); me.loops.foreach_set('vertex_index',np.asarray(T).ravel().astype('i4')); me.polygons.add(len(T)); me.polygons.foreach_set('loop_start',np.arange(0,len(T)*3,3,'i4')); me.uv_layers.new(name='UV'); me.update()
    if N is not None: me.normals_split_custom_set_from_vertices(N)
    o=bpy.data.objects.new(nome,me); bpy.context.scene.collection.objects.link(o); return o
def _branco():
    w=bpy.data.materials.new('alvo'); w.use_nodes=True; b=w.node_tree.nodes['Principled BSDF']; b.inputs['Specular IOR Level'].default_value=0; b.inputs['Base Color'].default_value=(.8,.8,.8,1); return w
def _assa(o,passa,am):
    s=bpy.context.scene; s.render.engine='CYCLES'; c=s.cycles; c.samples=am; c.use_adaptive_sampling=False; c.use_denoising=False; b=s.render.bake; b.target='VERTEX_COLORS'; b.use_clear=True; a=o.data.color_attributes.get('luz') or o.data.color_attributes.new('luz','FLOAT_COLOR','POINT'); o.data.color_attributes.active_color=a; bpy.context.view_layer.objects.active=o; [x.select_set(x==o) for x in bpy.context.view_layer.objects]
    bpy.ops.object.bake(type='DIFFUSE',pass_filter=passa,margin=0); v=np.empty(len(o.data.vertices)*4,'f4'); o.data.color_attributes['luz'].data.foreach_get('color',v); return v.reshape(-1,4)[:,:3].copy()
def visto(fios=4):
    """o que nenhum lugar de onde se olha alcança nunca aparece, e não precisa ir pra página (visto.c)"""
    import ctypes,subprocess; so=OUT+'/visto.so'; subprocess.check_call(['gcc','-O3','-march=native','-ffast-math','-shared','-fPIC','-o',so,CID+'/visto.c','-lpthread','-lm'])
    nomes,D,d=le('tudo'); fica=[n for n in nomes if n.split('~')[0] not in('vidro','vidroc') and not n.split('~')[0].endswith('_glass')]; b=0; P=[];T=[]
    for n in fica: a,t=D[n]; P.append(a[:,:3]); T.append(t+b); b+=len(a)
    P=np.ascontiguousarray(np.concatenate(P),'f4'); T=np.ascontiguousarray(np.concatenate(T),'u4'); L=np.array(olhos(),'f4'); v=np.zeros(len(P),'u1'); q=ctypes.c_void_p; ctypes.CDLL(so).visto(P.ctypes.data_as(q),ctypes.c_long(len(P)),T.ctypes.data_as(q),ctypes.c_long(len(T)),L.ctypes.data_as(q),len(L),fios,v.ctypes.data_as(q)); v=v>0; print('olhos',len(L),'pontos',len(P),'vistos',v.mean().round(3),round(time.time()-T0,1),flush=True)
    # um anel de folga: o triângulo que encosta num ponto visto fica, e o vizinho dele também
    k=np.round(P*200).astype('i4'); k=np.ascontiguousarray(k).view([('',k.dtype)]*3).ravel(); _,g=np.unique(k,return_inverse=True); ng=g.max()+1
    for _ in range(2): q=np.zeros(ng,bool); q[g[v]]=1; v=q[g]; t=v[T].any(1); v=v.copy(); v[T[t].ravel()]=1
    f=v[T].all(1); i0=0; R={}; b=0
    for n in nomes:
        a,t=D[n]
        if n in fica: x=f[i0:i0+len(t)]; i0+=len(t); t=t[x]
        if not len(t): continue
        u,inv=np.unique(t,return_inverse=True); R[n]=(a[u],inv.reshape(-1,3).astype('u4'))
    nm=sorted(R); print('fica',sum(len(R[n][0]) for n in nm),'pontos',sum(len(R[n][1]) for n in nm),'triângulos',len(nm),'materiais'); print(sorted(((len(R[n][1]),n) for n in nm),reverse=True)[:44])
    np.savez(OUT+'/malha.npz',nomes=np.array(nm),sv=d['sv'],st=d['st'],**{f'{i}_{k}':R[n][j] for i,n in enumerate(nm) for j,k in enumerate('at')})
def _tiros(k):
    """raios de onde se anda: em que triângulo bate cada um, e se é pela frente ou pelo avesso. Colado não vale: o olho pode ter caído dentro de um vaso"""
    from mathutils.bvhtree import BVHTree; n=TIROS
    d=np.load(OUT+'/malha.npz'); P=[];T=[];b=0
    for i,m in enumerate(d['nomes']):
        a,t=d[f'{i}_a'],d[f'{i}_t']; x=str(m).split('~')[0]; t=t if x not in('vidro','vidroc') and not x.endswith('_glass') else t[:0]; P.append(a[:,:3]); T.append(t+b); b+=len(a)
    P=np.concatenate(P); T=np.concatenate(T); W=BVHTree.FromPolygons(P.tolist(),T.tolist(),all_triangles=True); G=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); L=np.array(olhos()); r=np.random.default_rng(k); C=np.zeros((len(T),2),'i4'); O=L[r.integers(len(L),size=n)]+r.normal(0,.12,(n,3))*(1,1,.5); a=r.uniform(0,2*math.pi,n); e=np.arcsin(r.uniform(-.35,.75,n)); D=np.stack([np.cos(a)*np.cos(e),np.sin(a)*np.cos(e),np.sin(e)],1)
    for o,q in zip(O.tolist(),D.tolist()):
        h=W.ray_cast(o,q)
        if h[2] is not None and h[3]>.7: C[h[2],int(G[h[2]]@q>0)]+=1
    np.save(f'{OUT}/tiros{k}.npy',C)
def vira(fios=4):
    """parede modelada pelo avesso: o Blender mostra os dois lados e a página só o da frente. Quem anda vê o avesso: vira. Guarda os pontos que
    mudaram, pra luz deles ser refeita (assa <parte> <amostras> 0)"""
    import subprocess; pr=[subprocess.Popen([sys.executable,os.path.abspath(sys.argv[0]),'_tiros',str(k)]) for k in range(1,fios+1)]; assert not any(x.wait() for x in pr); C=sum(np.load(f'{OUT}/tiros{k}.npy') for k in range(1,fios+1))
    from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components
    d=dict(np.load(OUT+'/malha.npz')); i0=0; b=0; muda=[]; R=[]
    for i,m in enumerate(d['nomes']):
        a,t=d[f'{i}_a'],d[f'{i}_t']; x=str(m).split('~')[0]; vid=x in('vidro','vidroc') or x.endswith('_glass'); nt=0 if vid else len(t)
        if nt and not('leaves' in x or 'folha' in x or x=='cort'):
            c=C[i0:i0+nt]; _,cc=connected_components(coo_matrix((np.ones(nt*2,'i1'),(np.r_[t[:,0],t[:,1]],np.r_[t[:,1],t[:,2]])),(len(a),)*2),False); n=cc.max()+1; f,v=(np.bincount(cc[t[:,0]],c[:,j],n) for j in(0,1)); av=(v>4*f)&(v>=2); s=av[cc[t[:,0]]]; vv=av[cc]
            if s.any(): t=t.copy(); a=a.copy(); t[s]=t[s][:,::-1]; a[vv,3:6]*=-1; d[f'{i}_a'],d[f'{i}_t']=a,t; muda.append(b+np.flatnonzero(vv)); R.append((int(s.sum()),str(m),int(av.sum()),int(v[av].sum()),int(f[av].sum())))
        i0+=nt; b+=0 if vid else len(a)*(2 if x=='cort' else 1)
    np.savez(OUT+'/malha.npz',**d); np.save(OUT+'/refaz.npy',np.concatenate(muda) if muda else np.zeros(0,int)); print('viradas (triângulos, material, pedaços, vistos pelo avesso, pela frente)',sorted(R,reverse=True)[:30]); print('pontos',sum(map(len,muda)),'avesso antes',int(C[:,1].sum()),'de',int(C.sum()),round(time.time()-T0,1))
def frente():
    """tira o triângulo que está de costas pra todo lugar de onde se olha, inclusive pro reflexo na água (roda depois do vira). Muda a conta dos pontos: antes do alvo"""
    d=dict(np.load(OUT+'/malha.npz')); L=np.array(olhos(),'f4'); L=np.concatenate([L,np.stack([L[:,0],L[:,1],2*fora.AGUA-L[:,2]],1)]); n0=n1=0; R={}
    for i,m in enumerate(d['nomes']):
        a,t=d[f'{i}_a'],d[f'{i}_t']; x=str(m).split('~')[0]; n0+=len(t)
        if not(x in('vidro','vidroc','cort','listra') or x.endswith('_glass') or 'leaves' in x or 'folha' in x):
            P=a[:,:3][t]; G=np.cross(P[:,1]-P[:,0],P[:,2]-P[:,0]); k=np.zeros(len(t),bool)
            for q in np.array_split(np.arange(len(t)),max(1,len(t)//60000)): k[q]=(G[q]@L.T-(G[q]*P[q,0]).sum(1)[:,None]>0).any(1)
            t=t[k]
        n1+=len(t)
        if len(t): u,inv=np.unique(t,return_inverse=True); R[str(m)]=(a[u],inv.reshape(-1,3).astype('u4'))
    nm=sorted(R); np.savez(OUT+'/malha.npz',nomes=np.array(nm),sv=d['sv'],st=d['st'],**{f'{i}_{k}':R[n][j] for i,n in enumerate(nm) for j,k in enumerate('at')}); print('triângulos',n0,'->',n1,'pontos',sum(len(R[n][0]) for n in nm),round(time.time()-T0,1))
def onde(x,y):
    """distância até onde dá pra andar"""
    r=lambda a,b,c,e: math.hypot(max(a-x,x-b,0),max(c-y,y-e,0)); return min(r(-103,-46.6,YC-4.2,YC+4.2),r(JAR[0]+.4,JAR[1]-.4,-1.5,11.6),max(0,vila.dt(x,y)-1.6))
PERTO,MATA=17.,8.                                                                          # capim até aqui; daqui pra longe a árvore é placa
def cresce(): q=random.Random(3); vila.verde(q); vila.mata(q)
def plantas():
    """as mesmas plantas dos quadros (o mesmo sorteio), com a distância de quem anda"""
    D={}; NV={'capim':11,'capim2':5,'flor':5,'samb':3,'pedra2':7}; fora.especie=lambda n,*a,**k: fora.ESP.setdefault(n,n); fora.semeia=lambda n,p: D.setdefault(n,[]).extend(p); limpa(); cresce(); mapa={'abetol':'abeto','mudal':'muda','mudab':'muda','capimb':'capim','junco':'capim'}; R={}
    for n,p in D.items():
        a=np.array([(*x[:6],x[6] if len(x)>6 else 0,x[7] if len(x)>7 else 0,onde(x[0],x[1])) for x in p],'f4'); arv=n[:5]=='abeto' or n[:4]=='muda' or n=='arvoreta'; a=a if arv else a[a[:,8]<PERTO]; R.setdefault(mapa.get(n,n),[]).append(a)
    R={k:np.concatenate(v) for k,v in R.items()}; np.savez(OUT+'/verde.npz',**R); print({k:(len(v),int((v[:,8]<MATA).sum()),int((v[:,8]<60).sum())) for k,v in R.items()},round(time.time()-T0,1))
GRADES=(((-104,YC-7.6,.30),(-45,YC+7.6,8.0),(.8,.62,.77)),((-126,-26,-.6),(24,44,14),(2.5,2.5,2.4)))
CIMA=np.array([[0,0,1],[1,0,0],[-1,0,0],[0,1,0],[0,-1,0]],float); ALT={'abeto':(18.8,14,14.4),'muda':(8.7,7.7,5.75)}
def _tri(C,D,e=.0006):
    """quadradinho que recebe a luz de uma direção"""
    D=np.asarray(D,float); u=np.roll(D,1,-1); v=np.cross(D,u); D,u,v=(np.broadcast_to(x,C.shape) for x in(D,u,v)); return np.stack([C+D*e*2-u*e-v*e*.6,C+D*e*2+u*e-v*e*.6,C+D*e*2+v*e],1)
def alvo():
    """todos os pontos onde a luz é calculada, numa lista só: a malha, o avesso das cortinas, as grades de sondas, as árvores e as moitas"""
    nomes,D,_=le(); P=[];T=[];N=[]; b=0; inf={'malha':[],'grades':[],'arvores':[],'folhagem':[]}
    def poe(p,t,n=None): nonlocal b; P.append(p.astype('f4')); T.append(t.astype('i8')+b); N.append(n if n is not None else np.zeros_like(p)); i=b; b+=len(p); return i
    for n in nomes:
        a,t=D[n]; m=n.split('~')[0]
        if m in('vidro','vidroc') or m.endswith('_glass'): inf['malha'].append([n,-1,len(a),-1]); continue
        i=poe(a[:,:3]+a[:,3:6]*.0012,t,a[:,3:6]); j=poe(a[:,:3]-a[:,3:6]*.0012,t[:,::-1],-a[:,3:6]) if m=='cort' else -1; inf['malha'].append([n,i,len(a),j])
    inf['nmalha']=b; solta=lambda p: poe(p.reshape(-1,3),np.arange(p.size//3).reshape(-1,3))
    for lo,hi,ps in GRADES:
        lo,hi,ps=map(np.array,(lo,hi,ps)); n=np.ceil((hi-lo)/ps).astype(int)+1; g=[np.linspace(lo[k],hi[k],n[k]) for k in range(3)]; Z,Y,X=np.meshgrid(g[2],g[1],g[0],indexing='ij'); C=np.stack([X,Y,Z],-1).reshape(-1,3); i=solta(np.stack([_tri(C,d) for d in np.array([[1,0,0],[-1,0,0],[0,1,0],[0,-1,0],[0,0,1],[0,0,-1]],float)],1)); inf['grades'].append({'n':n.tolist(),'lo':lo.tolist(),'hi':hi.tolist(),'i':i}); print('grade',n,len(C))
    Z=np.load(OUT+'/verde.npz')                                                               # árvore: de cima e dos quatro lados, em três alturas
    for n in('abeto','muda','arvoreta'):
        a=Z[n] if n in Z.files else np.zeros((0,9)); a=a[a[:,8]<60] if n!='arvoreta' else a
        if not len(a): continue
        h=np.array([4.5 if n=='arvoreta' else ALT[n][int(v)%3] for v in a[:,5]])*a[:,4]; r=h*(.17 if n=='abeto' else .26); F=[]
        for t in(.22,.55,.92):
            for d in CIMA: C=a[:,:3]+np.stack([d[0]*r*(1.2-t),d[1]*r*(1.2-t),h*(t+.04*d[2])],1); F.append(_tri(C,d))
        inf['arvores'].append([n,solta(np.stack(F,1)),len(a)])
    for tree in(0,1):                                                                          # moita de flor: um ponto acima e quatro em volta; a árvore do jardim, isso em três alturas
        for p in PARTES:
            J=json.load(open(f'{OUT}/p_{p}.json'))['folhagem']; d=np.load(f'{OUT}/p_{p}.npz')
            for k,f in enumerate(J):
                if tree and not f['mats'][0].startswith('island'): continue
                q=d[f'I{k}_p']; lo,hi=q.min(0),q.max(0); c=(lo+hi)/2; F=[]; tr=(.45,.75,1.0) if tree else (1,)
                for W in f['onde']:
                    W=np.array(W)
                    for z in tr:
                        for x in CIMA: l=c+(hi-lo)/2*x*(1.06 if x[2]==0 else 1.1); l[2]=l[2] if not tree else lo[2]+(hi[2]-lo[2])*z+.1*x[2]; w=W[:3,:3]@l+W[:3,3]; n=W[:3,:3]@x; F.append(_tri(w[None],n/np.linalg.norm(n))[0])
                inf['folhagem'].append([p,k,'island' if tree else f['n'],solta(np.array(F)),len(f['onde']),len(tr)])
    P=np.concatenate(P); T=np.concatenate(T).astype('u4'); N=np.concatenate(N); np.savez(OUT+'/alvo.npz',p=P,t=T,n=N); json.dump(inf,open(OUT+'/alvo.json','w')); print('pontos',len(P),'da malha',inf['nmalha'],'triângulos',len(T))
def assa(parte,am,semente=1):
    """a cena inteira dos quadros, com o clima pedido; só o que acende muda. Cada rodada (semente) soma na anterior"""
    import quadro,clima; quadro.junta(','.join(f'{AQ}/out/{PRE}{p}.blend' for p in(*PARTES,*SO_LUZ))); clima.neblina=lambda *a,**k:None; clima.chuva=lambda *a,**k:None; lamp=parte in('rua','casa'); K={}
    clima.aplica({'dia':'sol','sol':'sol','rua':'noite','casa':'noite'}.get(parte,parte)); s=bpy.context.scene; c=s.cycles; s.render.engine='CYCLES'; c.use_light_tree=True; c.max_bounces=6; c.diffuse_bounces=5; c.glossy_bounces=2; c.transmission_bounces=4; c.transparent_max_bounces=12; c.sample_clamp_indirect=5; c.caustics_reflective=c.caustics_refractive=False; s.render.use_simplify=True; c.texture_limit_render='512'
    for p in PARTES:
        for n,x,y,z,w,i in json.load(open(f'{OUT}/p_{p}.json'))['luzes']: K[p,n]=(w,i)
    if parte=='dia':                                                                          # o sol da foto do céu está a 1 grau do chão e só faria chuvisco: quem faz sombra é o sol da cena
        for x in s.world.node_tree.nodes:
            if x.type=='TEX_ENVIRONMENT': im=x.image; q=np.empty(im.size[0]*im.size[1]*4,'f4'); im.pixels.foreach_get(q); im.pixels.foreach_set(np.minimum(q,8)); im.update()
    ac=0
    for l in bpy.data.lights:
        if l.type=='SUN': l.angle=0; l.energy*=parte in('dia','sol'); continue
        w,i=K.get((os.path.basename(l.library.filepath)[len(PRE):-6],l.name),(0,-1)); l.energy=w if lamp and (i>=0)==(parte=='casa') else 0; ac+=l.energy>0
    for m in bpy.data.materials:
        if not m.use_nodes or lamp and (m.name.split('.')[0] in DECASA)==(parte=='casa'): continue
        for n in m.node_tree.nodes:
            if n.type in('EMISSION','BSDF_PRINCIPLED'): e=n.inputs['Strength' if n.type=='EMISSION' else 'Emission Strength']; [m.node_tree.links.remove(x) for x in list(e.links)]; e.default_value=0
    if lamp or parte=='sol': s.world.node_tree.nodes['Background'].inputs[1].default_value=0
    d=dict(np.load(OUT+'/alvo.npz')); so=np.load(OUT+'/refaz.npy') if semente==0 else None                       # semente 0: só os pontos que mudaram
    if so is not None: k=np.full(len(d['p']),-1); k[so]=np.arange(len(so)); t=k[d['t']]; d={'p':d['p'][so],'n':d['n'][so],'t':t[(t>=0).all(1)]}
    o=_malha_np('alvo',d['p'],d['t']); n=d['n'].copy(); t=d['t']; z=(np.abs(n).sum(1)==0); fn=np.cross(d['p'][t[:,1]]-d['p'][t[:,0]],d['p'][t[:,2]]-d['p'][t[:,0]]); fn/=np.linalg.norm(fn,axis=1,keepdims=True)+1e-20; q=np.zeros_like(n); q[t[:,0]]=fn; q[t[:,1]]=fn; q[t[:,2]]=fn; n[z]=q[z]; o.data.normals_split_custom_set_from_vertices(n); o.data.materials.append(_branco()); [setattr(o,k,False) for k in('visible_diffuse','visible_glossy','visible_transmission','visible_volume_scatter','visible_shadow')]
    print(parte,'lâmpadas acesas',ac,'pontos',len(d['p']),round(time.time()-T0,1),flush=True)
    c.seed=semente; v=_assa(o,{'DIRECT'} if parte=='sol' else {'DIRECT','INDIRECT'},am); f=f'{OUT}/luz_{parte}.npy'; C=f'{OUT}/luz.json'; J=json.load(open(C)) if os.path.exists(C) else {};
    if so is not None: L=np.load(f); print('refeito',parte,len(so),'antes',L[so].mean(0).round(3),'agora',v.mean(0).round(3),round(time.time()-T0,1)); L[so]=v; np.save(f,L); return
    k=J.get(parte,0) if os.path.exists(f) and semente>1 else 0
    if k: v=(np.load(f)*k+v*am)/(k+am)
    np.save(f,v.astype('f4')); J[parte]=k+am; json.dump(J,open(C,'w')); print('assado',parte,J[parte],v.shape,v.mean(0).round(3),v.max(0).round(1),int(np.isnan(v).sum()),round(time.time()-T0,1))
def poca(W=2048,H=224):
    """a água da rua: o ruído de onde o chão afunda, tirado do mesmo material dos quadros"""
    limpa(); s=bpy.context.scene; x0,x1,y0,y1=-103.4,-46.6,YC-LR,YC+LR; X=x0+(np.arange(W)+.5)/W*(x1-x0); Y=y0+(np.arange(H)+.5)/H*(y1-y0); g=np.stack(np.meshgrid(X,Y),-1).reshape(-1,2); P=np.concatenate([g,np.zeros((len(g),1))],1); i=(np.arange(H-1)[:,None]*W+np.arange(W-1)).ravel(); T=np.concatenate([np.stack([i,i+1,i+W+1],1),np.stack([i,i+W+1,i+W],1)]); o=_malha_np('p',P,T); u=o.data.uv_layers['UV']; u.uv.foreach_set('vector',g[T.ravel()].astype('f4').ravel())
    m=bpy.data.materials.new('p'); m.use_nodes=True; n=m.node_tree.nodes; l=m.node_tree.links; uv=n.new('ShaderNodeUVMap'); uv.uv_map='UV'; z=n.new('ShaderNodeTexNoise'); z.inputs['Scale'].default_value=.42; z.inputs['Detail'].default_value=4; l.new(uv.outputs[0],z.inputs[0]); e=n.new('ShaderNodeEmission'); l.new(z.outputs['Fac'],e.inputs[0]); l.new(e.outputs[0],next(x for x in n if x.type=='OUTPUT_MATERIAL').inputs[0]); o.data.materials.append(m)
    s.render.engine='CYCLES'; s.cycles.samples=1; b=s.render.bake; b.target='VERTEX_COLORS'; a=o.data.color_attributes.new('luz','FLOAT_COLOR','POINT'); o.data.color_attributes.active_color=a; bpy.context.view_layer.objects.active=o; o.select_set(True); bpy.ops.object.bake(type='EMIT',margin=0); v=np.empty(len(P)*4,'f4'); o.data.color_attributes['luz'].data.foreach_get('color',v); v=v.reshape(H,W,4)[...,0]; print('ruído',v.min(),v.max(),v.mean()); from PIL import Image; Image.fromarray((np.clip((v-.2)/.6,0,1)*255+.5).astype('u1')).save(OUT+'/poca.png')
if __name__=='__main__':
    a=sys.argv[1:]; globals()[a[0]](*[int(x) if x.isdigit() else x for x in a[1:]])
