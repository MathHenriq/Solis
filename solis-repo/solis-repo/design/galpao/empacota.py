"""Junta malha + luz assada + reflexos num formato que a placa de vídeo lê direto. empacota.py malha | reflexos | sondas"""
import json,os,re,sys,struct
import numpy as np
AQUI=os.path.dirname(os.path.abspath(__file__)); os.chdir(AQUI); V='out/vivo'; D='vivo/dados'; os.makedirs(D,exist_ok=True); LMAX=64.
LIMPA={'ruido':float(os.environ.get('RUIDO','.16')),'passadas':int(os.environ.get('PASSADAS','14'))}
def limpa_luz(G,e,PG,ng,grande):
    """tira o ruído do cálculo (média com vizinhos parecidos) e preenche o que ficou preto por estar enterrado"""
    negros=0
    w=1/(np.linalg.norm(PG[e[:,0]]-PG[e[:,1]],axis=1)+.004)
    for it in range(3):
        s=np.stack([np.bincount(e[:,0],G[e[:,1],c]*w,ng) for c in range(3)],1); sw=np.bincount(e[:,0],w,ng); me=np.where(sw[:,None]>0,s/np.maximum(sw,1e-9)[:,None],G); lg=G.mean(1); lm=me.mean(1); preto=lg<lm*.18; estouro=lg>lm*3; negros=preto.sum() if it==0 else negros
        pe=np.where(preto|estouro,1,.42)[:,None]; G=G*(1-pe)+me*pe
    # limpeza final: média com os vizinhos da mesma superfície, só entre valores que diferem menos que o ruído (sombra de contato fica)
    PS=LIMPA['passadas'] if grande else 0
    for it in range(PS):
        lg=G.mean(1)+1e-4; r=(np.log(lg[e[:,0]])-np.log(lg[e[:,1]]))/LIMPA['ruido']; W2=w*np.exp(-np.minimum(r*r,30)); sw=np.bincount(e[:,0],W2,ng)+np.maximum(np.bincount(e[:,0],w,ng)*.25,1e-9)
        G=(np.stack([np.bincount(e[:,0],G[e[:,1],c]*W2,ng) for c in range(3)],1)+G*(sw-np.bincount(e[:,0],W2,ng))[:,None])/sw[:,None]
    return G,negros
LUMA=np.array([.2126,.7152,.0722],'f4'); EMAX=24.                              # esfera do Solis: luz sozinha, guardada em 8 bits (raiz quarta)
def malha():
    d=np.load(V+'/malha.npz'); nomes=[str(x) for x in d['nomes']]; M=json.load(open(V+'/materiais.json')); A=np.load(V+'/luz_alvo.npy').astype('f4'); f=V+'/luz_alvo_sol.npy'; B=np.load(f).astype('f4') if os.path.exists(f) else A*0; assert len(A)==len(B); C=np.load(V+'/esfera_alvo.npy').astype('f4'); assert len(C)==len(A)
    i0=0; W=open(V+'/bruto.bin','wb'); J=[]; negros=0
    for i,n in enumerate(nomes):
        P,Q,U,Z,T=(d[f'{i}_{k}'] for k in 'pqust'); b=n.split('~')[0]; m=M[n]; fora='~fora' in n
        if b!='vidro': L=A[i0:i0+len(P)]; S=B[i0:i0+len(P)]; X=C[i0:i0+len(P)]; i0+=len(P)
        else: L=S=X=np.zeros((len(P),3),'f4')
        L=np.maximum(L if fora else L-S,0)
        E=np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]); E=np.concatenate([E,E[:,::-1]])                  # vizinhos com a mesma direção: média limpa o ruído; o que ficou preto por estar enterrado puxa dos vizinhos
        E=E[(Q[E[:,0]]*Q[E[:,1]]).sum(1)>.7]
        # vértices repetidos no mesmo lugar (costura de textura) contam como um só
        k=np.ascontiguousarray(np.concatenate([np.round(P*1e4),np.round(Q*8)],1).astype('i4')).view([('',np.int32)]*6).ravel(); _,g=np.unique(k,return_inverse=True); ng=g.max()+1; ct=np.bincount(g,minlength=ng); G=np.stack([np.bincount(g,L[:,c],ng)/ct for c in range(3)],1); e=g[E]; PG=np.stack([np.bincount(g,P[:,c],ng)/ct for c in range(3)],1)
        G,q=limpa_luz(G,e,PG,ng,len(P)>60); negros+=q; F=np.stack([np.bincount(g,X[:,c],ng)/ct for c in range(3)],1); F,_=limpa_luz(F,e,PG,ng,len(P)>60); X=F[g]@LUMA
        L=G[g]
        if 'uv' in m:                                                                                           # azulejo e giro já entram na coordenada
            U=U/m['uv'][0]
            if m['uv'][1]: U=np.stack([-U[:,1],U[:,0]],1)
        U=U-np.floor(U.min(0)); P3=np.stack([P[:,0],P[:,2],-P[:,1]],1); Q3=np.stack([Q[:,0],Q[:,2],-Q[:,1]],1)
        lo=P3.min(0); tam=max((P3.max(0)-lo).max(),1e-3); ul=U.min(0); ut=max((U.max(0)-ul).max(),1e-4)
        p=np.zeros((len(P),4),'u2'); p[:,:3]=np.round((P3-lo)/tam*65535); q=np.zeros((len(P),4),'i1'); q[:,:3]=np.round(Q3*127); u=np.round((U-ul)/ut*65535).astype('u2'); l=np.zeros((len(P),4),'u2'); l[:,:3]=np.round(np.sqrt(np.clip(L/LMAX,0,1))*4095)*16; l[:,3]=np.round(np.clip(Z,0,1)*255)*256+np.round(np.clip(X/EMAX,0,1)**.25*255)
        for a in (p,q,u,l,T.astype('u4')): W.write(a.tobytes())
        J.append({'n':n,'v':len(P),'t':len(T),'lo':lo.tolist(),'tam':float(tam),'ul':ul.tolist(),'ut':float(ut),'m':m})
    W.close(); json.dump(J,open(V+'/bruto.json','w')); print(len(J),'malhas; enterrados',negros)
    json.dump({**json.load(open(V+'/anda.json')),'lmax':LMAX,'emax':EMAX},open(D+'/anda.json','w'))
def hdr(p):
    b=open(p,'rb').read(); k=b.index(b'\n\n'); r=b[k+2:]; j=r.index(b'\n'); x=r[:j].split(); H,Wd=int(x[1]),int(x[3]); r=np.frombuffer(r[j+1:],'u1'); o=np.zeros((H,Wd,4),'u1'); q=0
    for y in range(H):
        assert r[q]==2 and r[q+1]==2; q+=4
        for c in range(4):
            x=0
            while x<Wd:
                n=int(r[q]); q+=1
                if n>128: o[y,x:x+n-128,c]=r[q]; q+=1; x+=n-128
                else: o[y,x:x+n,c]=r[q:q+n]; q+=n; x+=n
    e=o[...,3].astype('f4'); return o[...,:3].astype('f4')*np.where(e>0,2.**(e-136),0)[...,None]
def dirs(w,h): u=(np.arange(w)+.5)/w; v=(np.arange(h)+.5)/h; a,b=np.meshgrid((u-.5)*2*np.pi,(.5-v)*np.pi); return np.stack([np.cos(b)*np.cos(a),np.sin(b),np.cos(b)*np.sin(a)],-1).astype('f4')      # three.js: u = atan(z,x)/2pi + .5
def menor(i,w,h): H,Wd,_=i.shape; return i.reshape(h,H//h,w,Wd//w,3).mean((1,3))
RUG=[.13,.26,.42,.62,.82,1.0]
def reflexos():
    N=[]; F=[]
    for k in ('sala','baixo','cima'):
        i=hdr(f'{V}/pano_{k}.hdr'); N.append(np.minimum(i,60)); out=[]
        for r in RUG:
            w,h=(256,128) if r<.2 else (128,64); s=menor(i,w,h); R=dirs(256,128).reshape(-1,3) if r<.2 else dirs(128,64).reshape(-1,3); L=dirs(w,h).reshape(-1,3); dw=np.repeat(np.cos((.5-(np.arange(h)+.5)/h)*np.pi),w); a2=r**4; o=np.zeros((len(R),3),'f4'); s=s.reshape(-1,3)
            for c in range(0,len(R),4096):
                nl=R[c:c+4096]@L.T; nh2=np.clip((1+nl)/2,0,1); D_=a2/((nh2*(a2-1)+1)**2); g=D_*np.maximum(nl,0)*dw; o[c:c+4096]=g@s/g.sum(1,keepdims=True)
            o=o.reshape(-1,w if r<.2 else 128,3); o=o if r<.2 else np.repeat(np.repeat(o,2,0),2,1)
            if r>=.2: o=(o+np.roll(o,1,1)+np.roll(o,-1,1))/3; o[1:-1]=(o[:-2]+o[1:-1]+o[2:])/3
            out.append(o)
        F.append(np.stack(out)); print(k,i.mean(),[round(float(x.mean()),3) for x in out])
    meio=lambda a: np.concatenate([a,np.ones((*a.shape[:-1],1),'f4')],-1).astype('f2')
    meio(np.stack(N)).tofile(D+'/refl0.bin'); meio(np.concatenate(F)).tofile(D+'/refl1.bin')
def sondas():
    j=json.load(open(V+'/sondas.json')); nx,ny,nz=j['n']; a=np.load(V+'/luz_sondas.npy').reshape(-1,3,3).mean(1).reshape(nz,ny,nx,6,3); s=np.load(V+'/luz_sondas_sol.npy').reshape(-1,3,3).mean(1).reshape(nz,ny,nx,6,3); a=np.maximum(a-s,0); f=np.load(V+'/esfera_sondas.npy').reshape(-1,3,3).mean(1).reshape(nz,ny,nx,6,3)@LUMA; a=np.concatenate([a,f[...,None]],-1)          # o 4º canal é a luz do Solis sozinha
    lum=a[...,:3].mean((3,4)); ruim=lum<.012; print('sondas enterradas',ruim.mean())
    for _ in range(4):                                                                                          # dentro da parede: puxa das vizinhas
        s=np.zeros_like(a); c=np.zeros(lum.shape)
        for ax in range(3):
            for d in (1,-1): r=np.roll(ruim,d,ax); s+=np.roll(a,d,ax)*(~r)[...,None,None]; c+=~r
        ok=ruim&(c>0); a[ok]=s[ok]/c[ok][:,None,None]; ruim=ruim&~ok
    b=a.copy()                                                                                                 # passa-baixa leve contra o ruído
    for ax in range(3): b=(np.roll(b,1,ax)+2*b+np.roll(b,-1,ax))/4
    a=a*.5+b*.5; med=a.mean(3,keepdims=True); a=np.concatenate([a,med],3)                                       # 7 volumes: +x −x +y −y +z −z média (eixos do Blender)
    a=np.moveaxis(a,3,0).astype('f2'); a.tofile(D+'/sondas.bin'); json.dump(j,open(D+'/sondas.json','w')); print(a.shape,a[...,:3].mean())
def copia():
    import shutil,glob
    shutil.copy(V+'/lut.bin',D+'/lut.bin'); shutil.copy('hd/industrial_sunset_puresky.hdr',D+'/ceu.hdr'); os.makedirs('vivo/lib',exist_ok=True)
    for f in glob.glob('ferramentas/node_modules/three/examples/jsm/libs/basis/*.wasm'): shutil.copy(f,'vivo/lib/')
if __name__=='__main__':
    for x in sys.argv[1:]: globals()[x]()
