"""Junta malha, luz, plantas e reflexos no formato que a placa de vídeo lê direto: empacota.py malha plantas sondas reflexos copia"""
import json,os,sys,importlib.util; import numpy as np
AQ=os.path.dirname(os.path.abspath(__file__)); V=AQ+'/out/vivo'; D=AQ+'/vivo/dados'; os.makedirs(D,exist_ok=True); cwd=os.getcwd(); sp=importlib.util.spec_from_file_location('ge',AQ+'/../galpao/empacota.py'); E=importlib.util.module_from_spec(sp); sp.loader.exec_module(E); os.chdir(cwd)
DMAX,LMAX,FMAX=24.,64.,24.; LUMA=E.LUMA; b3=lambda P: np.stack([P[:,0],P[:,2],-P[:,1]],1)
def luzes(alvo):
    # RASCUNHO=1 completa o que ainda não foi assado com um cinza, só pra testar a página
    sol=np.load(f'{V}/luz_{alvo}_sol.npy').astype('f4'); f=lambda k:f'{V}/luz_{alvo}_{k}.npy'; L={k:np.load(f(k)).astype('f4') if os.path.exists(f(k)) or not os.environ.get('RASCUNHO') else sol*(k=='dia')+(.35 if k=='dia' else .02) for k in('dia','lamp','fogo')}; L['sol']=sol; return L
def quant(P,Q,U):
    U=U-np.floor(U.min(0)); lo=P.min(0); tam=max((P.max(0)-lo).max(),1e-3); ul=U.min(0); ut=max((U.max(0)-ul).max(),1e-4); p=np.zeros((len(P),4),'u2'); p[:,:3]=np.round((P-lo)/tam*65535); q=np.zeros((len(P),4),'i1'); q[:,:3]=np.round(Q*127); return p,q,np.round((U-ul)/ut*65535).astype('u2'),{'lo':lo.tolist(),'tam':float(tam),'ul':ul.tolist(),'ut':float(ut)}
def macio(P,G,r):
    """de longe a malha é larga: vale a média da luz em volta, senão cada ponto cai no sol ou na sombra e vira listra"""
    from scipy.spatial import cKDTree; t=cKDTree(P[:,:2]); q=t.query_ball_point(P[:,:2],r,workers=4); return np.stack([G[i].mean(0) for i in q])
def tapa_sol(a,n,Z):
    """árvore de longe que fica entre o sol e uma de perto: entra com a malha inteira, pra fazer sombra"""
    m=json.load(open(V+'/mascara.json')); b=lambda v:np.array([v[0],-v[2],v[1]]); c,u=b(m['c']),b(m['u']); d=np.array([.5565,.7948,-.2419]); X=np.concatenate([Z[k][Z[k][:,8]<15][:,:3]+[0,0,h] for k in('abeto','muda','arvoreta') for h in(1,4,8,12)])
    r=[]
    for x in a: w=X-x[:3]; t=w@d; r.append((x[:3]-c)@d>-1 and x[8]>=15 and bool(((t>0)&(abs(w@u)<4*x[4])&(X[:,2]+t*.2493-x[2]<(18 if n=='abeto' else 8)*x[4])).any()))
    return np.array(r)
def malha():
    d=np.load(V+'/malha.npz'); nomes=[str(x) for x in d['nomes']]; M=json.load(open(V+'/materiais.json'))['casa']; L=luzes('alvo'); i0=0; from scipy.spatial import cKDTree; Z=np.load(V+'/verde.npz'); capim=cKDTree(np.concatenate([Z['capim'][:,:2],Z['capim2'][:,:2]])); W=open(V+'/bruto.bin','wb'); J=[]; neg=0
    for i,n in enumerate(nomes):
        P,Q,U,Z,X,T=(d[f'{i}_{k}'] for k in 'pqusxt'); m=M[n]; vid=n in('vidro','vidroc'); C={}
        if vid: C={k:np.zeros((len(P),3),'f4') for k in('dia','lamp','fogo')}
        else:
            A={k:L[k][i0:i0+len(P)]+(L['sol'][i0:i0+len(P)] if k=='dia' and '~fora' in n else 0) for k in('dia','lamp','fogo')}; i0+=len(P); e=np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]); e=np.concatenate([e,e[:,::-1]]); e=e[(Q[e[:,0]]*Q[e[:,1]]).sum(1)>.7]
            k=np.ascontiguousarray(np.concatenate([np.round(P*1e4),np.round(Q*8)],1).astype('i4')).view([('',np.int32)]*6).ravel(); _,g=np.unique(k,return_inverse=True); ng=g.max()+1; ct=np.bincount(g,minlength=ng); PG=np.stack([np.bincount(g,P[:,c],ng)/ct for c in range(3)],1)
            for k,a in A.items(): G=np.stack([np.bincount(g,a[:,c],ng)/ct for c in range(3)],1); G,q=E.limpa_luz(G,g[e],PG,ng,len(P)>60) if '~fora' not in n else (macio(PG,G,9. if k=='dia' else 6.),0); C[k]=G[g]; neg+=q if k=='dia' else 0
            if n=='terreno': c=np.array([len(x) for x in capim.query_ball_point(P[:,:2],.30,workers=4)]); C={k:v*(1-.62*np.minimum(1,c/9))[:,None].astype('f4') for k,v in C.items()}; print('capim por 30 cm',c.mean(),c.max())       # o chão no meio do capim é escuro
        if 'uv' in m and 'terreno' not in m:
            U=U/m['uv'][0]
            if m['uv'][1]: U=np.stack([-U[:,1],U[:,0]],1)
        p,q,u,inf=quant(b3(P),b3(Q),U); l=np.zeros((len(P),4),'u2'); l[:,:3]=np.round(np.sqrt(np.clip(C['dia']/DMAX,0,1))*4095)*16; y=C['lamp']@LUMA; l[:,3]=np.round(np.sqrt(np.clip(y/LMAX,0,1))*4095)*16
        h=np.zeros((len(P),4),'u1'); y=np.maximum(y,1e-5)[:,None]; c=C['lamp']/y; h[:,0]=np.round(np.clip(c[:,0]/3,0,1)*255); h[:,1]=np.round(np.clip(c[:,2],0,1)*255); h[:,2]=np.round(np.clip(C['fogo']@LUMA/FMAX,0,1)**.25*255); h[:,3]=np.round(np.clip(Z,0,1)*255); B=[p,q,u,l,h]
        if n.startswith('terreno') or n=='telham' or '~cad' in n: B.append(np.round(np.clip(X,0,1)*255).astype('u1'))
        for a in (*B,T.astype('u4')): W.write(a.tobytes())
        J.append({'n':n,'v':len(P),'t':len(T),**inf,'m':m,'s':[a.dtype.itemsize*a.shape[1] for a in B]})
    W.close(); json.dump(J,open(V+'/bruto.json','w')); f=L['fogo'][(L['fogo']@LUMA)>.05]; cf=(f.mean(0)/(f.mean(0)@LUMA)).tolist() if len(f) else [2.1,.74,.15]; json.dump({**json.load(open(V+'/anda.json')),'dmax':DMAX,'lmax':LMAX,'fmax':FMAX,'corfogo':cf,'mascara':json.load(open(V+'/mascara.json'))},open(D+'/anda.json','w')); print(len(J),'malhas; enterrados',neg,'cor do fogo',cf)
USA={'capim':[0,1,2,3,5,8],'capim2':[1,2,3,4],'flor':[0,2,3],'dente':[0,2,4],'urtiga':[0,4]}; TETO=lambda x:x[2]>1.9
_F={}
def preto(mat,u):
    """triângulos que caem só na parte vazia da foto"""
    from PIL import Image
    if mat not in _F: import glob; _F[mat]=np.asarray(Image.open(glob.glob(f'{AQ}/../galpao/pm/{mat}/textures/*diff*')[0]).convert('RGB')).max(2)
    t=_F[mat]; h,w=t.shape; n=0
    for a,b in((1/3,1/3),(.6,.2),(.2,.6),(.2,.2),(.45,.45),(.1,.45),(.45,.1)): c=u[:,0]*(1-a-b)+u[:,1]*a+u[:,2]*b; n=n+(t[((1-c[:,1]%1)*(h-1)).astype(int),((c[:,0]%1)*(w-1)).astype(int)]<14)
    return n>=5
def plantas():
    """as malhas de cada planta e onde fica cada uma, com a luz que chega ali"""
    M=json.load(open(V+'/materiais.json'))['plantas']; W=open(V+'/bruto_v.bin','wb'); J=[]; Z=np.load(V+'/verde.npz'); inf=json.load(open(V+'/sondas.json')); L=luzes('sondas'); n0=inf['total']*18; pl=lambda k:L[k][n0:].reshape(-1,6,3); Lx={k:(pl(k)[:,:3].mean(1),pl(k)[:,3:].mean(1)) for k in L}; ONDE={}; aberto=None
    todas=Lx['dia'][0]+Lx['sol'][0]; aberto=np.percentile(todas@LUMA,99.5); print('luz em campo aberto',aberto)
    for arq in('abeto','muda','capim'):
        N=np.load(f'{V}/plantas_{arq}.npz')
        for i,j in enumerate(json.load(open(f'{V}/plantas_{arq}.json'))):
            if j['esp'] in USA and j['var'] not in USA[j['esp']]: continue
            P,Q,U,T=(N[f'{i}_{k}'] for k in 'pqut')
            if 'grass' in j['mat']: T=T[~preto(j['mat'],U[T])]
            p,q,u,f=quant(b3(P),b3(Q),U); 
            for a in(p,q,u,T.astype('u4')): W.write(a.tobytes())
            J.append({'n':f"{j['esp']}|{j['var']}|{j['nivel']}|{j['mat']}",'v':len(P),'t':len(T),**f,'m':M[j['mat']],'s':[8,4,4],'h':j['h']})
    W.close(); json.dump(J,open(V+'/bruto_v.json','w')); O=[]; I={}; mata=[]
    from scipy.spatial import cKDTree; aj=next((i,Z[n]) for n,i,c in inf['plantas'] if n=='capim'); y=Lx['dia'][0][aj[0]:aj[0]+len(aj[1])]@LUMA; ac=np.where(y>.3*np.median(y))[0]; viz=cKDTree(aj[1][ac][:,:2]); print('moitas sem luz própria',len(y)-len(ac))   # a referência é o capim que recebeu luz: o que nasceu dentro de uma pedra não conta
    for n,i,c in inf['plantas']:
        if n in('pedra','pedra2','galho'):                                   # a sonda da pedra cai dentro dela: vale a luz do capim em volta
            _,q=viz.query(Z[n][:,:2],k=6)
            for k in Lx:
                for f in(0,1): a=Lx[k][f]; a[i:i+len(Z[n])]=np.maximum(a[i:i+len(Z[n])],a[aj[0]+ac[q]].max(1)*1.25)
        elif n not in('abeto','muda','arvoreta'):                    # a que nasceu colada numa pedra ficaria preta: não passa de 70% da luz do capim vizinho pra baixo
            _,q=viz.query(Z[n][:,:2],k=6)
            for k in Lx:
                for f in(0,1): a=Lx[k][f]; a[i:i+len(Z[n])]=np.maximum(a[i:i+len(Z[n])],np.median(a[aj[0]+ac[q]],1)*.7)
        a=Z[n]; arv=n in('abeto','muda','arvoreta'); b=[]; tapa=tapa_sol(a,n,Z) if arv else None
        for k,x in enumerate(a):
            v=int(x[5]); v=USA[n][v%len(USA[n])] if n in USA else v; e=[]
            for t in range(3 if arv else 1): r=i+(k*3+t if arv else k); e+=[*Lx['dia'][0][r],*Lx['dia'][1][r],float(Lx['lamp'][0][r]@LUMA)]
            if arv and n!='arvoreta': f=[min(1.4,float((Lx['dia'][0][i+k*3+t]+Lx['sol'][0][i+k*3+t]*(.25+.75*(t>0)))@LUMA)/aberto) for t in range(3)]; longe=x[8]>=15 and not tapa[k]; mata.append([x[0],x[2],-x[1],x[4],(0 if n=='abeto' else 3)+v%3+(0 if longe else 10),*f])                   # +10: a de perto, que só o reflexo da água usa
            if not(arv and n!='arvoreta' and longe): b.append([x[0],x[2],-x[1],x[3],x[4],v,x[6],x[7],x[8],*e])
        b=np.array(b,'f4'); I[n]=[len(O and np.concatenate(O)),len(b),b.shape[1] if len(b) else 0]; O.append(b.ravel()); print(n,len(b))
    np.concatenate(O).astype('f4').tofile(D+'/verde.bin'); np.array(mata,'f4').tofile(D+'/mata.bin'); json.dump({'i':I,'placas':json.load(open(V+'/placas.json')),'mata':len(mata)},open(D+'/verde.json','w')); print('longe',len(mata))
def sondas():
    inf=json.load(open(V+'/sondas.json')); L=luzes('sondas'); S=[]
    for q,j in enumerate(inf['grades']):
        nx,ny,nz=j['n']; n=nx*ny*nz; s=j['i']*18; g=lambda k:L[k][s:s+n*18].reshape(-1,3,3).mean(1).reshape(nz,ny,nx,6,3); a=np.concatenate([g('dia'),g('lamp')@LUMA[:,None],g('fogo')@LUMA[:,None]],-1); lum=a.sum(-1).mean(3); ruim=lum<(.02 if q==0 else .03); print('sondas',j['n'],'enterradas',ruim.mean().round(3))
        for _ in range(4):
            t=np.zeros_like(a); c=np.zeros(lum.shape)
            for ax in range(3):
                for d in(1,-1): r=np.roll(ruim,d,ax); t+=np.roll(a,d,ax)*(~r)[...,None,None]; c+=~r
            ok=ruim&(c>0); a[ok]=t[ok]/c[ok][:,None,None]; ruim=ruim&~ok
        b=a.copy()
        for ax in range(3):
            r=np.moveaxis(b,ax,0); f=np.concatenate([r[:1],r,r[-1:]]); b=np.moveaxis((f[:-2]+2*r+f[2:])/4,0,ax)
        a=a*.5+b*.5; a=np.concatenate([a,a.mean(3,keepdims=True)],3); a=np.moveaxis(a,3,0); S.append(a[...,:4].astype('f2').tobytes()); S.append(a[...,4].astype('f2').tobytes() if q==0 else b'')
    open(D+'/sondas.bin','wb').write(b''.join(S)); json.dump(inf['grades'],open(D+'/sondas.json','w'))
def reflexos():
    N=[];F=[]
    for k in('sala','cima','fora'):
        i=np.minimum(E.hdr(f'{V}/pano_{k}.hdr'),60); N.append(i); out=[]
        for r in E.RUG:
            w,h=(256,128) if r<.2 else(128,64); s=E.menor(i,w,h); R=(E.dirs(256,128) if r<.2 else E.dirs(128,64)).reshape(-1,3); Ld=E.dirs(w,h).reshape(-1,3); dw=np.repeat(np.cos((.5-(np.arange(h)+.5)/h)*np.pi),w); a2=r**4; o=np.zeros((len(R),3),'f4'); s=s.reshape(-1,3)
            for c in range(0,len(R),4096): nl=R[c:c+4096]@Ld.T; g=a2/((np.clip((1+nl)/2,0,1)*(a2-1)+1)**2)*np.maximum(nl,0)*dw; o[c:c+4096]=g@s/g.sum(1,keepdims=True)
            o=o.reshape(-1,w if r<.2 else 128,3); o=o if r<.2 else np.repeat(np.repeat(o,2,0),2,1)
            if r>=.2: o=(o+np.roll(o,1,1)+np.roll(o,-1,1))/3; o[1:-1]=(o[:-2]+o[1:-1]+o[2:])/3
            out.append(o)
        F.append(np.stack(out)); print(k,i.mean())
    m=lambda a:np.concatenate([a,np.ones((*a.shape[:-1],1),'f4')],-1).astype('f2'); m(np.stack(N)).tofile(D+'/refl0.bin'); m(np.concatenate(F)).tofile(D+'/refl1.bin')
def copia():
    import shutil,glob; from PIL import Image,ImageFilter; G=AQ+'/../galpao'; shutil.copy(V+'/lut.bin',D); Image.open(V+'/mascara.png').filter(ImageFilter.GaussianBlur(2.2)).save(D+'/mascara.png'); shutil.copy(G+'/fontes/Caveat.ttf',D+'/caveat.ttf'); shutil.copy(G+'/hd/kloppenheim_06_puresky.hdr',D+'/ceu.hdr')
    e=np.load(V+'/efeitos.npz'); J={}
    for n in('chamas','fumaca'): J[n]={'p':b3(e[n+'_p']).ravel().round(4).tolist(),'u':e[n+'_u'].ravel().round(4).tolist(),'s':e[n+'_s'].round(4).tolist(),'b':b3(e[n+'_b']).ravel().round(4).tolist(),'t':e[n+'_t'].ravel().tolist()}
    json.dump(J,open(D+'/efeitos.json','w')); os.makedirs(AQ+'/vivo/lib',exist_ok=True); [shutil.copy(f,AQ+'/vivo/lib/') for f in glob.glob(G+'/vivo/lib/basis*')]
if __name__=='__main__':
    for x in sys.argv[1:]: globals()[x]()
