"""Os materiais da vila ao vivo, com as contas da casa do lago (../casa/materiais.py); aqui só o que a vila tem de seu."""
import json,os,re,sys,importlib.util; AQ=os.path.dirname(os.path.abspath(__file__)); OUT=AQ+'/out/vivo'; sys.path[:0]=[AQ,AQ+'/../casa',AQ+'/../galpao']
import numpy as np; from PIL import Image; from concurrent.futures import ThreadPoolExecutor
sp=importlib.util.spec_from_file_location('mc',AQ+'/../casa/materiais.py'); C=importlib.util.module_from_spec(sp); sp.loader.exec_module(C); from nucleo import *; import vila,londres,leva; T=C.T; g=T.guarda; T.OUT=OUT+'/tex'; os.makedirs(T.OUT,exist_ok=True); T.CAT=CAT
T.GR.update({'tijolo':2048,'tijoloa':2048,'tijoloe':1024,'rubro':512,'laje':2048,'meiofio':1024,'seixo':1024,'ardosia':1024,'forro':1024,'piso':1024,'tampo':1024,'viga':1024,'nogueira':512,'reboco':512,'papel':512,'tora':1024,'pinus':1024,'toraf':512})
for a,gl in {v[0]:v[1] for v in T.PH.values()}.items():                                    # o tamanho de cada modelo decide o tamanho da foto
    if a not in T.dim: A=[gl['accessors'][p['attributes']['POSITION']] for m in gl['meshes'] for p in m['primitives']]; T.dim[a]=[[min(x['min'][k] for x in A) for k in range(3)],[max(x['max'][k] for x in A) for k in range(3)]]
ACESO={'bulbo':('#ffbf73',42,'rua',.55),'lamp2':('#ffc98a',30,'casa',.55),'lamp3':('#ffc583',45,'rua',.55),'claroc':('#ffe0b0',5,'rua',5),'face':('#ffe9c4',3.2,'rua',3.2),'street_lamp_01_glass':('#ffc27c',9,'rua',.05),'cupula':('#ffc98c',5.5,'casa',5.5),'leque':('#ffb765',3.2,'casa',3.2),'vidroac':('#ffb765',2.2,'casa',2.2),'clara':('#e9a857',2.0,'casa',2.0),**leva.ACESO}
MOLHA=('rua','laje','meiofio','seixo','ardosia','CoffeeCart_01','planter_box_03',*leva.MOLHA)
def rua():
    """o tijolo da rua: na aspereza vai junto a altura de cada tijolo, que decide onde a água entra"""
    p='worn_brick_floor'; q=lambda k:f'ph/{p}/{p}_{k}_2k.jpg'
    def arm(): a=[np.asarray(T.abre(q(k),1024).convert('L')) for k in('disp','rough')]; return Image.fromarray(np.dstack([a[0],a[1],a[1]*0]))
    return {'rua':1,'uv':[2.1,0],'map':g('rua_c',T.cor(q('diff'),2048,(1.05,.92,.86))),'arm':g('rua_a',arm),'nor':g('rua_n',lambda:T.abre(q('nor'),2048).convert('RGB'))}
def mat_(n):
    b=n.split('~')[0]
    if b=='rua': d=rua()
    elif b=='cort': d={'cort':1,'cor':list(lin('#f0e2c4')),'rough':1}
    elif b in ACESO: c,f,p,dia=ACESO[b]; d={'emite':[x*f for x in lin(c)],'parte':p,'dia':dia/f,'cor':[0,0,0]}
    elif b in('tinta','meio','metal'): d={'pinta':1,'cor':[1,1,1],'metal':{'tinta':0,'meio':.5,'metal':1}[b],'liso':1,'rough':.4}
    elif b=='livros': d={**T.mat('l#808080'),'pinta':3}; d.pop('cor',None); d.pop('var',None)
    else: d=C.mat_(n)
    if any(b.startswith(x) for x in MOLHA): d['molha']=1
    return d
if __name__=='__main__':
    N=[str(x) for x in np.load(OUT+'/malha.npz')['nomes']]; F=sorted({m.split('.')[0] for p in leva.PARTES for f in json.load(open(f'{OUT}/p_{p}.json'))['folhagem'] for m in f['mats'] if m.startswith('island')}); PL=sorted({j['mat'] for f in('abeto','muda','capim') for j in json.load(open(f'{OUT}/plantas_{f}.json')) if j['esp'] in(*[x[0] for x in leva.PLACAS],'capim','capim2','flor','samb','pedra2',*leva.NOVAS)})+F; M_={}; V_={}
    for n in N: M_[n]=mat_(n)
    for n in PL:
        d=C.mat_(n)
        if any(x in n for x in('twig','leaves','grass','celandine','fern')): d['folha']=1; d['k']=.35 if 'island' not in n else .04; d.pop('alfa',None)
        if n in C.CORTA: d['alfa']='corte'
        V_[n]=d
    for k,(n,f) in enumerate(T.TAREFA):
        for x in C.CORTA+C.SANGRA:
            if n==x+'_c': T.TAREFA[k]=(n,lambda f=f,x=x: C.sangra(f(),x in C.CORTA))
    def faz(x):
        n,f=x
        try: i=f(); i.save(f'{T.OUT}/{n}.png',compress_level=1); return n,i.size,i.mode
        except Exception as e: print('ERRO',n,repr(e)); return n,(0,0),''
    with ThreadPoolExecutor(4) as e: R=list(e.map(faz,T.TAREFA))
    json.dump({'casa':M_,'plantas':V_},open(OUT+'/materiais.json','w'),indent=0); px=sum(a*b for _,(a,b),_ in R); print(len(M_),'materiais',len(R),'texturas',round(px*1.33/1e6),'MB na placa comprimidas'); print('cor de reserva:',[k for k,v in M_.items() if v.get('cor')==[.5,.5,.5]]); print('transparente:',{k:v.get('alfa') for k,v in M_.items() if v.get('alfa')},'folha',[k for k,v in M_.items() if v.get('folha')]); print({k:{q:w for q,w in v.items() if q!='nor'} for k,v in V_.items()})
