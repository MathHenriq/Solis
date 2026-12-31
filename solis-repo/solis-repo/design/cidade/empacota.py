"""Junta malha, luz e plantas no formato que a placa de vídeo lê direto: empacota.py malha plantas sondas ceus lut copia
A luz de cada ponto: o dia com cor; da chuva e da noite só a força (o céu delas é de uma cor só); das lâmpadas da rua e das casas a força, com a cor média."""
import json,os,sys,importlib.util; import numpy as np
AQ=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[AQ,AQ+'/../casa',AQ+'/../galpao']; V=AQ+'/out/vivo'; D=AQ+'/vivo/dados'; os.makedirs(D,exist_ok=True); cwd=os.getcwd(); sp=importlib.util.spec_from_file_location('ge',AQ+'/../galpao/empacota.py'); E=importlib.util.module_from_spec(sp); sp.loader.exec_module(E); os.chdir(cwd)
MAX={'dia':24.,'chuva':8.,'noite':3.,'lamp':64.}; PARTES=('dia','chuva','noite','rua','casa'); LUMA=E.LUMA; import leva; b3=lambda P: np.stack([P[:,0],P[:,2],-P[:,1]],1)
def luzes():
    # RASCUNHO=1 completa com um cinza o que ainda não foi calculado, só pra testar a página
    f=lambda k:f'{V}/luz_{k}.npy'; tem={k:np.load(f(k)).astype('f4') for k in(*PARTES,'sol') if os.path.exists(f(k))}
    if len(tem)<6 and not os.environ.get('RASCUNHO'): raise SystemExit('falta luz: '+str([k for k in(*PARTES,'sol') if k not in tem]))
    if 'dia' in tem and 'sol' in tem: tem['dia']=np.maximum(tem['dia']-tem['sol'],0)                       # o sol direto é ao vivo
    n=len(np.load(V+'/alvo.npz')['p']); return {k:tem.get(k,np.full((n,3),{'dia':.6,'chuva':.5,'noite':.12,'rua':.25,'casa':.3,'sol':0}[k],'f4')) for k in(*PARTES,'sol')}
def quant(P,Q,U):
    U=U-np.floor(U.min(0)); lo=P.min(0); tam=max((P.max(0)-lo).max(),1e-3); ul=U.min(0); ut=max((U.max(0)-ul).max(),1e-4); p=np.zeros((len(P),4),'u2'); p[:,:3]=np.round((P-lo)/tam*65535); q=np.zeros((len(P),4),'i1'); q[:,:3]=np.round(Q*127); return p,q,np.round((U-ul)/ut*65535).astype('u2'),{'lo':lo.tolist(),'tam':float(tam),'ul':ul.tolist(),'ut':float(ut)}
raiz=lambda x,m: (np.round(np.sqrt(np.clip(x/m,0,1))*4095)*16).astype('u2')
def tons(L,n):
    """a cor média do céu de chuva e do da noite, já que cada ponto só guarda a força"""
    r={}
    for k in('chuva','noite'): c=np.median(L[k][:n][(L[k][:n]@LUMA)>=np.percentile(L[k][:n]@LUMA,60)],0); r[k]=(c/(c@LUMA)).round(4).tolist()
    a=(L['rua']+L['casa'])[:n]; c=a[(a@LUMA)>.1].mean(0) if (a@LUMA).max()>.1 else np.array([1.6,.9,.35]); r['lamp']=(c/(c@LUMA)).round(4).tolist(); return r
def tapa(G,e,n):
    """O ponto da parede que fica atrás de uma peça colada nela (a folha da janela, uma placa) não vê céu nenhum, mas pega a lâmpada inteira de quem está colado, e a claridade vaza
    em volta. Reconhece pelo céu que falta ali e sobra no vizinho, cresce pra dentro da peça, e troca a luz de lâmpada pela dos vizinhos de fora."""
    c=G['chuva']@LUMA; me=np.bincount(e[:,0],c[e[:,1]],n)/np.maximum(np.bincount(e[:,0],minlength=n),1); ent=(c<me*.06)&(me>.01)
    for _ in range(8): ent|=(c<.003)&(np.bincount(e[:,0],ent[e[:,1]].astype('f4'),n)>0)
    if not ent.any(): return
    for k in('rua','casa'):
        bom=~ent; x=G[k]
        for _ in range(12):
            w=bom[e[:,1]].astype('f4'); sw=np.bincount(e[:,0],w,n); novo=~bom&(sw>0)
            if not novo.any(): break
            x[novo]=np.stack([np.bincount(e[:,0],x[e[:,1],q]*w,n) for q in range(3)],1)[novo]/sw[novo,None]; bom=bom|novo
def _uma(i):
    """uma malha pronta: os trechos dela e os bytes"""
    d,inf,M,L=_uma.dados; n,i0,nv,av=inf['malha'][i]; neg=0; A,T=d[f'{i}_a'],d[f'{i}_t']; P,Q,U,Z,X=A[:,:3],A[:,3:6],A[:,6:8],A[:,8],A[:,9:]; m=M[n]; C={}; W=[]; J=[]
    if i0<0: C={k:np.zeros((nv,3),'f4') for k in PARTES}
    else:
        G={k:L[k][i0:i0+nv]+(L['sol'][i0:i0+nv] if k=='dia' and '~fora' in n else 0) for k in PARTES}
        if av>=0: G={k:.38*v+.62*L[k][av:av+nv] for k,v in G.items()}                                      # a cortina junta o que bate na frente com o que passa de trás
        e=np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]); e=np.concatenate([e,e[:,::-1]]); e=e[(Q[e[:,0]]*Q[e[:,1]]).sum(1)>.7]; k=np.ascontiguousarray(np.concatenate([np.round(P*1e4),np.round(Q*8)],1).astype('i4')).view([('',np.int32)]*6).ravel(); _,g=np.unique(k,return_inverse=True); ng=g.max()+1; ct=np.bincount(g,minlength=ng); PG=np.stack([np.bincount(g,P[:,c],ng)/ct for c in range(3)],1)
        G={k:np.stack([np.bincount(g,a[:,c],ng)/ct for c in range(3)],1) for k,a in G.items()}; tapa(G,g[e],ng)
        for k,x in G.items(): x,q=E.limpa_luz(x,g[e],PG,ng,len(P)>60); C[k]=x[g].astype('f4'); neg+=q if k=='chuva' else 0
    if 'uv' in m and 'terreno' not in m:
        U=U/m['uv'][0]
        if m['uv'][1]: U=np.stack([-U[:,1],U[:,0]],1)
    l=np.zeros((nv,4),'u2'); l[:,:3]=raiz(C['dia'],MAX['dia']); l[:,3]=raiz(C['chuva']@LUMA,MAX['chuva']); r=np.zeros((nv,4),'u2'); r[:,0]=raiz(C['noite']@LUMA,MAX['noite']); r[:,1]=raiz(C['rua']@LUMA,MAX['lamp']); r[:,2]=raiz(C['casa']@LUMA,MAX['lamp'])
    c=C['rua']+C['casa']; c=c/np.maximum(c@LUMA,1e-5)[:,None]; h=np.zeros((nv,4),'u1'); h[:,0]=np.round(np.clip(c[:,0]/3,0,1)*255); h[:,1]=np.round(np.clip(c[:,2],0,1)*255); h[:,2]=np.round(np.clip(Z,0,1)*255); L4=[l,r,h]
    if m.get('pinta') or 'terreno' in m or m.get('musgo'): L4.append(np.round(np.clip(X,0,1)*255).astype('u1'))
    # material pesado sai em trechos de rua, pra não desenhar o que está atrás de quem anda
    zo=leva.trecho(P[T].mean(1)) if len(T)>14000 and 'terreno' not in m else np.zeros(len(T),int)
    for k in range(4):
        t=T[zo==k]
        if not len(t): continue
        v,t=np.unique(t,return_inverse=True); p,q,u,f=quant(b3(P[v]),b3(Q[v]),U[v]); B=[p,q,u]+[x[v] for x in L4]; W+=[a.tobytes() for a in(*B,t.astype('u4'))]; J.append({'n':n+(f'|{k}' if zo.any() else ''),'v':len(v),'t':t.size//3,**f,'m':m,'s':[a.dtype.itemsize*a.shape[1] for a in B]})
    return J,b''.join(W),neg,nv
def malha():
    import multiprocessing as mp; d=dict(np.load(V+'/malha.npz')); inf=json.load(open(V+'/alvo.json')); L=luzes(); _uma.dados=(d,inf,json.load(open(V+'/materiais.json'))['casa'],L); W=open(V+'/bruto.bin','wb'); J=[]; neg=b=0
    with mp.get_context('fork').Pool(int(os.environ.get('FIOS',4))) as q:
        for j,w,g,n in q.imap(_uma,range(len(inf['malha']))): J+=j; W.write(w); neg+=g; b+=n
    p,_,_,f=quant(b3(d['sv']),np.zeros((len(d['sv']),3)),np.zeros((len(d['sv']),2))); W.write(p.tobytes()); W.write(d['st'].astype('u4').tobytes()); J.append({'n':'sombra','v':len(p),'t':len(d['st']),**f,'m':{'sombra':1},'s':[8]}); W.close(); json.dump(J,open(V+'/bruto.json','w')); import leva; t=tons(L,inf['nmalha'])
    json.dump({'max':MAX,'tom':t,'casas':[list(c) for c in leva.CASAS]},open(V+'/geral.json','w')); print(len(J),'malhas',b,'pontos; enterrados',neg,t)
BASE={'abeto':0,'muda':3,'arvoreta':6}
def _quat(R):
    """giro do Blender -> three (x, z, -y, w)"""
    from mathutils import Matrix; q=Matrix(R.tolist()).to_quaternion(); return [q.x,q.z,-q.y,q.w]
def _euler(a):
    from mathutils import Euler; q=Euler((float(a[6]),float(a[7]),float(a[3]))).to_quaternion(); return [q.x,q.z,-q.y,q.w]
USA={'capim':[0,1,2,3,5,8],'capim2':[1,2,3,4],'flor':[0,2,3]}
def plantas():
    import leva; sys.path.insert(0,AQ+'/../casa'); import plantas as PL; from scipy.spatial import cKDTree
    M=json.load(open(V+'/materiais.json'))['plantas']; L=luzes(); inf=json.load(open(V+'/alvo.json')); Z=np.load(V+'/verde.npz'); dm=np.load(V+'/malha.npz'); W=open(V+'/bruto_v.bin','wb'); J=[]; I={}; pos=[]; rest=[]; mata=[]; y={k:L[k]@LUMA for k in PARTES}; sp=importlib.util.spec_from_file_location('ce',AQ+'/../casa/empacota.py'); CE=importlib.util.module_from_spec(sp); sp.loader.exec_module(CE)
    def grava(nome,P,Q,U,T,m,h,ext=None):
        p,q,u,f=quant(b3(P),b3(Q),U); B=[p,q,u]+([ext] if ext is not None else [])
        for a in(*B,T.astype('u4')): W.write(a.tobytes())
        J.append({'n':nome,'v':len(P),'t':len(T),**f,'m':m,'s':[a.dtype.itemsize*a.shape[1] for a in B],'h':float(h)})
    for arq in('abeto','muda','capim'):
        N=np.load(f'{V}/plantas_{arq}.npz')
        for i,j in enumerate(json.load(open(f'{V}/plantas_{arq}.json'))):
            if j['esp'] not in Z.files or j['esp'] in USA and j['var'] not in USA[j['esp']]: continue
            P,Q,U,T=(N[f'{i}_{k}'] for k in 'pqut')
            if 'grass' in j['mat']: T=T[~CE.preto(j['mat'],U[T])]
            grava(f"{j['esp']}|{j['var']}|{j['nivel']}|{j['mat']}",P,Q,U,T,M[j['mat']],j['h'])
    def poe(nome,P,R,E): I[nome]=[sum(len(x) for x in pos),len(P),(R.shape[1]+E.shape[1])]; pos.append(P); rest.append(np.concatenate([R,E],1))
    # capim: a luz do chão em volta, do lado claro (o ponto debaixo da moita é sombra dela mesma); pedra grande tapa mais chão, e olha mais longe
    ch=[(n,i0,nv) for n,i0,nv,_ in inf['malha'] if n.startswith('terreno') and '~fora' not in n]; idx=np.concatenate([np.arange(i,i+n) for _,i,n in ch]); PT=np.concatenate([dm[f'{[x[0] for x in inf["malha"]].index(n)}_a'][:,:2] for n,_,_ in ch]); kd=cKDTree(PT); Y=np.concatenate([L['dia'],*[y[k][:,None] for k in PARTES[1:]]],1)
    for n in('capim','capim2','flor','samb','pedra2',*leva.NOVAS):
        a,fica=leva.rareia(n,Z[n]); _,q=kd.query(a[:,:2],k=80 if n in leva.NOVAS else 8); X=np.percentile(Y[idx[q]],85 if n in leva.NOVAS else 80,1); v=a[:,5].astype(int); v=np.array([USA[n][k%len(USA[n])] for k in v]) if n in USA else v
        if fica is not None: v=v+.01+.48*fica                                                  # em que distância a moita some, junto da variação (verde.js)
        poe(n,b3(a[:,:3]),np.concatenate([a[:,4:5],np.array([_euler(x) for x in a]),v[:,None]],1),np.concatenate([X,np.full((len(a),1),.72)],1)); print(n,len(a))
    ia,ca=inf['arvores'][0][1:]; topo=(ia+np.arange(ca)[:,None]*45+30+np.arange(3)).ravel(); cla=y['chuva'][topo]>np.percentile(y['chuva'][topo],85); aberto={k:float(np.median((L[k][topo]@LUMA)[cla])) for k in('dia','chuva')}; nk=(np.median(L['noite'][topo][cla],0)/max(aberto['chuva'],1e-4)).round(4).tolist(); print('luz em campo aberto',aberto,'noite/chuva',nk)
    for n,i,c in inf['arvores']:
        a=Z[n]; a=a[a[:,8]<60] if n!='arvoreta' else a; f=lambda t:np.arange(c)[:,None]*45+t*15+np.arange(15); X=[]
        for t in range(3):
            ii=(i+f(t)).ravel(); S={k:L[k][ii] for k in PARTES}; g={k:v.reshape(c,5,3,3).mean(2) for k,v in S.items()}; s=(g['dia'][:,1:]@LUMA).mean(1)+(g['chuva'][:,1:]@LUMA).mean(1); tt=(g['dia'][:,0]+g['chuva'][:,0])@LUMA; m=lambda k:(g[k]@LUMA).max(1)*.5+(g[k]@LUMA).mean(1)*.5; X.append(np.stack([*g['dia'][:,0].T,g['chuva'][:,0]@LUMA,g['noite'][:,0]@LUMA,m('rua'),m('casa'),np.clip(s/np.maximum(tt,1e-4),.15,1.6)],1))
        perto=a[:,8]<leva.MATA if n!='arvoreta' else np.ones(len(a),bool); R=np.concatenate([a[:,4:5],np.array([_euler(x) for x in a]),a[:,5:6]],1); poe(n,b3(a[perto][:,:3]),R[perto],np.concatenate(X,1)[perto]); print(n,len(a),'com folha de verdade',int(perto.sum()))
        if n in[x[0] for x in leva.PLACAS]:
            # a placa: quanto de luz chega em cada um dos quatro lados, nas três alturas, comparado com uma árvore sozinha no campo (a da foto)
            lado={}
            for k in('dia','chuva'):
                G=np.stack([L[k][(i+f(t)).ravel()].reshape(c,5,3,3).mean(2)@LUMA for t in range(3)],1); so=np.percentile(G[:,2],92,0); r=np.minimum(G/np.maximum(so,1e-4),1.4); lado[k]=(r[:,:,:1]*.3+r[:,:,1:]*.7)**(2 if k=='dia' else 1); print('  ',k,'sozinha',so.round(3),'lados (+x -x +y -y), de baixo pra cima',lado[k].mean(0).round(2).tolist())
            for k in range(len(a)): mata.append([*b3(a[k:k+1,:3])[0],a[k,4],BASE[n]+int(a[k,5])%3+(10 if perto[k] else 0),*lado['dia'][k].ravel(),*lado['chuva'][k].ravel(),*[float(X[t][k,5]+X[t][k,6]) for t in range(3)]])
            lg=a[:,8]>35
            for x in Z[n][Z[n][:,8]>=60]: mata.append([*b3(x[None,:3])[0],x[4],BASE[n]+int(x[5])%3,*lado['dia'][lg].mean(0).ravel(),*lado['chuva'][lg].mean(0).ravel(),0,0,0])
    CORES=None; vistos={}
    altas={(x[0],x[1]) for x in inf['folhagem'] if x[5]==3}
    for p,k,nome,i,c,alt in[x for x in inf['folhagem'] if x[5]==3 or (x[0],x[1]) not in altas]:                                                   # tufos, trepadeira e as duas árvores do jardim
        d=np.load(f'{V}/p_{p}.npz'); f=json.load(open(f'{V}/p_{p}.json'))['folhagem'][k]; P,Q,U,mi=(d[f'I{k}_{q}'] for q in 'pqum'); esp=f"{'ilha' if nome.startswith('island') else 'tufo'}{p}{k}"; mats=f['mats']; W4=np.array(f['onde']); esc=np.abs(np.linalg.det(W4[:,:3,:3]))**(1/3); rng=np.random.default_rng(3)
        if esp.startswith('ilha'):
            for q,mn in enumerate(mats):
                s=np.repeat(mi==q,3); mn=mn.split('.')[0]
                if not s.any(): continue
                # cada folha é um pedaço solto da malha
                p_,q_,u_=P[s],Q[s],U[s]; kk=np.ascontiguousarray(np.round(p_*1e4).astype('i4')).view([('',np.int32)]*3).ravel(); _,vi=np.unique(kk,return_inverse=True); from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components; t3=vi.reshape(-1,3); e=np.concatenate([t3[:,:2],t3[:,1:]]); _,cc=connected_components(coo_matrix((np.ones(len(e),'i1'),(e[:,0],e[:,1])),(vi.max()+1,)*2),False); cc=cc[t3[:,0]]
                for nv,(af,am) in enumerate(((240000,14000),(60000,4500))):
                    r=PL.solda(*PL.rareia(p_,q_,u_,cc,af,False,rng)) if 'leaves' in mn else PL.simples(p_,q_,u_,am); grava(f'{esp}|0|{nv}|{mn}',*r,M[mn],P[:,2].max()); print('  ',mn,len(p_)//3,'->',len(r[3]))
        else:
            from nucleo import CAT,lin; londres_ok()
            c3=np.array([np.sqrt(lin(CAT[m.split('.')[0]][2])) for m in mats]); ex=np.concatenate([c3[np.clip(mi,0,len(mats)-1)],np.ones((len(mi),1))],1).repeat(3,0); 
            for nv,fr in enumerate((1,.34) if len(P)>2400 else (1,)):
                a,b_,u_,e_=P,Q,U,ex
                if fr<1:                                                                     # de longe, uma folha em cada três, maior
                    kk=np.ascontiguousarray(np.round(P*1e4).astype('i4')).view([('',np.int32)]*3).ravel(); _,vi=np.unique(kk,return_inverse=True); from scipy.sparse import coo_matrix; from scipy.sparse.csgraph import connected_components; t3=vi.reshape(-1,3); e=np.concatenate([t3[:,:2],t3[:,1:]]); nc,cc=connected_components(coo_matrix((np.ones(len(e),'i1'),(e[:,0],e[:,1])),(vi.max()+1,)*2),False); cc=np.repeat(cc[t3[:,0]],3); fica=(rng.random(nc)<fr)[cc]; w=np.bincount(cc,minlength=nc); C=np.stack([np.bincount(cc,P[:,x],nc)/w for x in range(3)],1)[cc]; pet=(mi>=4).repeat(3); a=(C+(P-C)*np.where(pet,1.75,1.45)[:,None]+Q*np.where(pet,.02,0)[:,None])[fica]; b_,u_,e_=Q[fica],U[fica],ex[fica]
                A=np.concatenate([a,b_,u_,np.zeros((len(a),1)),e_],1).astype('f4'); B,T=leva.solda(A); grava(f'{esp}|0|{nv}|tufo',B[:,:3],B[:,3:6],B[:,6:8],T,{'folha':1,'k':.35,'pinta':1},P[:,2].max(),np.round(B[:,9:]*255).astype('u1'))
        E_=[]
        for t in range(alt): ii=(i+(np.arange(c)[:,None]*alt*15+t*15+np.arange(15))).ravel(); g={q:L[q][ii].reshape(c,5,3,3).mean(2) for q in PARTES}; l_=(g['dia'][:,1:]+g['chuva'][:,1:])@LUMA; pm=.3 if esp.startswith('tufo') else 1; s=l_.mean(1)*pm+l_.max(1)*(1-pm); tt=(g['dia'][:,0]+g['chuva'][:,0])@LUMA; m=lambda q:(g[q]@LUMA).max(1)*.5+(g[q]@LUMA).mean(1)*.5; E_.append(np.stack([*g['dia'][:,0].T,g['chuva'][:,0]@LUMA,g['noite'][:,0]@LUMA,m('rua'),m('casa'),np.clip(s/np.maximum(tt,1e-4),.15,2.6)],1))
        poe(esp,b3(W4[:,:3,3]),np.concatenate([esc[:,None],np.array([_quat(w[:3,:3]/e) for w,e in zip(W4,esc)]),np.zeros((c,1))],1),np.concatenate(E_,1))
    W.close(); json.dump(J,open(V+'/bruto_v.json','w')); o=0; buf=[]
    for n,a,b_ in zip(I,pos,rest): I[n].append(o); x=a.astype('f4').tobytes(); r=b_.astype('f2').tobytes(); r+=b'\0'*(-len(r)%4); buf+=[x,r]; o+=len(x)+len(r)
    open(D+'/verde.bin','wb').write(b''.join(buf)); np.array(mata,'f4').tofile(D+'/mata.bin'); pj=json.load(open(V+'/placas_vila.json')) if os.path.exists(V+'/placas_vila.json') else {'J':json.load(open(V+'/placas.json')),'foto':{'sol':4,'chuva':4}}; json.dump({'i':I,'placas':pj['J'],'foto':pj['foto'],'nk':nk,'aberto':aberto,'mata':len(mata)},open(D+'/verde.json','w')); print('placas',len(mata),'verde',o/1e6,'MB; malhas',len(J),sum(j['t'] for j in J))
def londres_ok():
    import londres; londres._pintas()
def sondas():
    inf=json.load(open(V+'/alvo.json')); L=luzes(); S=[]
    for q,j in enumerate(inf['grades']):
        nx,ny,nz=j['n']; n=nx*ny*nz; f=lambda k:L[k][j['i']:j['i']+n*18].reshape(-1,3,3).mean(1).reshape(nz,ny,nx,6,3); a=np.concatenate([f('dia')]+[(f(k)@LUMA)[...,None] for k in PARTES[1:]],-1); lum=(a[...,:3].sum(-1)+a[...,3]).mean(3); ruim=lum<.02*np.median(lum); print('sondas',j['n'],'enterradas',ruim.mean().round(3))
        for _ in range(4):
            t=np.zeros_like(a); c=np.zeros(lum.shape)
            for ax in range(3):
                for d in(1,-1): r=np.roll(ruim,d,ax); t+=np.roll(a,d,ax)*(~r)[...,None,None]; c+=~r
            ok=ruim&(c>0); a[ok]=t[ok]/c[ok][:,None,None]; ruim=ruim&~ok
        b=a.copy()
        for ax in range(3): r=np.moveaxis(b,ax,0); g=np.concatenate([r[:1],r,r[-1:]]); b=np.moveaxis((g[:-2]+2*r+g[2:])/4,0,ax)
        a=a*.5+b*.5; a=np.concatenate([a,a.mean(3,keepdims=True)],3); a=np.moveaxis(a,3,0); S.append(a[...,:4].astype('f2').tobytes()); S.append(np.concatenate([a[...,4:],a[...,:1]*0],-1).astype('f2').tobytes())
    open(D+'/sondas.bin','wb').write(b''.join(S)); json.dump([{k:v for k,v in g.items() if k!='i'} for g in inf['grades']],open(D+'/sondas.json','w')); print('sondas',sum(map(len,S))/1e6,'MB')
def ceus():
    """os três céus, só da linha do horizonte pra cima"""
    import bpy; import clima; F={}
    for n in('sol','chuva','noite'):
        ceu,giro,f,sat,s,k,ex,nev,ch,pc,mol,wb=clima.FASES[n]; giro=clima.rumo(ceu)[0]-s[0] if giro is None else giro; im=bpy.data.images.load(f'{AQ}/../galpao/hd/{ceu}.hdr',check_existing=True); w,h=im.size; a=np.empty(w*h*4,'f4'); im.pixels.foreach_get(a); a=a.reshape(h,w,4); l0=int(h*.46); a=a[l0:]; a[...,:3]=np.minimum(a[...,:3],60); mx=a[...,:3].max(2,keepdims=True); a[...,:3]=mx-(mx-a[...,:3])*sat
        o=bpy.data.images.new('c',w,h-l0,float_buffer=True); o.pixels.foreach_set(np.maximum(a,0).ravel()); o.file_format='HDR'; o.filepath_raw=f'{D}/ceu_{n}.hdr'; o.save(); F[n]={'giro':giro,'forca':f,'sol':s,'lamp':k,'expo':ex,'nevoa':nev,'chuva':ch,'poca':pc,'molhado':mol,'wb':wb,'v0':l0/h}
    json.dump(F,open(V+'/fases.json','w')); print(F)
def lut():
    """a película dos quadros (AgX, contraste médio-alto), uma tabela 48³ pra cada clima, com o branco dele"""
    from nucleo import bpy; import clima; N=48; t=np.linspace(0,1,N); x=2**(-12+t*18); x[0]=0; B,G,R=np.meshgrid(x,x,x,indexing='ij'); a=np.stack([R,G,B,np.ones_like(R)],-1).reshape(N*N,N,4)[::-1]; s=bpy.context.scene; O=[]
    for n in('sol','chuva','noite'):
        wb=clima.FASES[n][-1]; i=bpy.data.images.new('l',N,N*N,float_buffer=True,alpha=False); i.colorspace_settings.name='Linear Rec.709'; i.pixels.foreach_set(a.astype('f4').ravel()); i.update(); v=s.view_settings; v.view_transform='AgX'; v.look='AgX - Medium High Contrast'; v.exposure=0; v.use_white_balance=bool(wb); v.white_balance_temperature=wb or 6500; f=s.render.image_settings; f.file_format='PNG'; f.color_depth='16'; f.color_mode='RGB'
        i.save_render(V+'/lut.png',scene=s); j=bpy.data.images.load(V+'/lut.png'); j.colorspace_settings.name='Non-Color'; p=np.empty(N*N*N*4,'f4'); j.pixels.foreach_get(p); p=p.reshape(N*N,N,4)[::-1].reshape(N,N,N,4); print(n,wb,p[20,20,20],p[30,30,30]); O.append((p*65535+.5).clip(0,65535).astype('u2').tobytes()); bpy.data.images.remove(j)
    open(D+'/lut.bin','wb').write(b''.join(O))
def copia():
    import shutil; os.path.exists(V+'/poca.png') and shutil.copy(V+'/poca.png',D)
    a=json.load(open(V+'/anda.json')); shutil.copy(V+'/anda.bin',D); mais=json.load(open(V+'/extra.json')) if os.path.exists(V+'/extra.json') else {}; json.dump({**a,**mais,**json.load(open(V+'/geral.json')),'fases':json.load(open(V+'/fases.json'))},open(D+'/anda.json','w'))
if __name__=='__main__':
    for x in sys.argv[1:]: globals()[x]()
