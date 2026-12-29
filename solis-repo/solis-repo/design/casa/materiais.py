"""Os materiais da casa ao vivo, com as mesmas contas do galpão (../galpao/texturas.py): cor aplicada no escaneado, tamanho pelo tamanho do objeto."""
import json,os,re,sys,importlib.util; AQ=os.path.dirname(os.path.abspath(__file__)); OUT=AQ+'/out/vivo'; GA=os.path.abspath(AQ+'/../galpao'); sys.path[:0]=[AQ,GA]
from nucleo import *; import casa,dentro,fora; import numpy as np; from PIL import Image; from concurrent.futures import ThreadPoolExecutor
import types; sys.modules.setdefault('letreiro',types.ModuleType('letreiro')); sp=importlib.util.spec_from_file_location('tx',GA+'/texturas.py'); T=importlib.util.module_from_spec(sp); sp.loader.exec_module(T)
T.OUT=OUT+'/tex'; os.makedirs(T.OUT,exist_ok=True); T.CAT=CAT; g=T.guarda; ab=T.abre
CAT.update({'negro':(None,1,'#15161c',.22,1,0,{}),'claro':(None,1,'#9fc3c4',.18,1,0,{}),'seco':(None,1,'#7a5a38',.9,0,.2,{})}); T.LUZ.update({'velinha':('#ffb050',60),'lampada':('#ffd6a0',30)}); T.GR.update({'tora':2048,'pinus':2048,'tabuao':2048,'telha':1024,'toraf':1024})
TINTA={'grass_medium_01':(1.30,1.38,.74),'grass_medium_02':(1.30,1.36,.78),'shrub_03':(1,1,.8),'fern_02':(1,1.05,.7),'tree_small_02_leaves':(1.15,1.05,.7)}
def q2(pid,k): return f'ph/{pid}/{pid}_{k}_2k.jpg'
def terreno():
    d={'terreno':1,'rough':.92,'t':[],'uvs':[]}
    for i,(p,t,c) in enumerate((('forrest_ground_01',2.2,(.50,.64,.34)),('brown_mud_leaves_01',2.0,(.85,.80,.72)),('river_small_rocks',1.7,(.85,.83,.80)),('forest_leaves_02',2.6,(.62,.56,.46)))):
        d['t'].append([g(f'chao{i}_c',T.cor(q2(p,'diff'),2048 if i in(0,2) else 1024,c)),g(f'chao{i}_n',lambda p=p:ab(q2(p,'nor'),1024).convert('RGB'))]); d['uvs'].append(t)
    return d
def mat_(n):
    b=n.split('~')[0]
    if b=='terreno': return terreno()
    if b=='serra': return {'cor':[.030,.045,.032],'rough':1}
    if b.startswith('tr#'): return {'cor':lin(b[2:]),'rough':.98,'var':.2,'liso':1,'uv':[1,0],'trama':1}
    if b.startswith('l#') : return T.mat(b)
    if re.fullmatch(r'et\d+',b): return {'papel':int(b[2:]),'rough':.9}
    if b=='pagina': return {'papel':12,'rough':.9}
    if b=='anel': return {'anel':1,'rough':.8,'cor':lin('#6b4526'),'cor2':lin('#c79a63')}
    if b=='telham': d=T.mat('telha'); d['musgo']=g('moss_c',T.cor(q2('moss_wood','diff'),1024,(.55,.55,.55),.72)); return d
    if b=='cortina': return {'cor':[.66,.56,.42],'rough':.95,'passa':[.80,.66,.46],'k':.45,'liso':1,'pano':1}
    if b=='cupula': return {'cor':[.7,.6,.45],'rough':1,'passa':[.82,.68,.48],'k':.5,'dentro':[x*2.6 for x in lin('#ffb067')]}
    if b=='brasa': return {'brasa':1,'cor':[.012,.010,.009],'rough':.9}
    d=T.mat(n)
    if d.get('folha') or b.split('.')[0] in TINTA: d['folha']=1; d['k']=.35; d.pop('alfa',None)                # nestes modelos a folha é recortada na malha, e não na imagem
    if b.split('.')[0] in TINTA: d['cor']=TINTA[b.split('.')[0]]
    if 'flame' in b: d['emite']=[x*40 for x in lin('#ffb050')]
    return d
CORTA=('celandine_01','dandelion_01','nettle_plant'); SANGRA=('grass_medium_01','grass_medium_02','fir_sapling_medium_twigs','tree_small_02_leaves')
def sangra(i,corta):
    """nestas fotos o que não é planta vem preto: a cor da folha escorre pra fora do contorno, e onde a malha não é recortada o preto vira transparente"""
    from scipy import ndimage; a=np.asarray(i.convert('RGB')); v=a.max(2)>=16; v=ndimage.binary_opening(v,iterations=1)|(a.max(2)>=40); x=ndimage.distance_transform_edt(~v,return_distances=False,return_indices=True); c=a[x[0],x[1]]
    return Image.fromarray(np.dstack([c,(ndimage.gaussian_filter(v.astype('f4'),.6)*255).astype('u1')]) if corta else c)
if __name__=='__main__':
    N=[str(x) for x in np.load(OUT+'/malha.npz')['nomes']]; PL=sorted({j['mat'] for f in('abeto','muda','capim') for j in json.load(open(f'{OUT}/plantas_{f}.json'))}); M_={n:mat_(n) for n in N}; V_={}
    for n in PL:
        d=mat_(n)
        if any(x in n for x in('twig','leaves','grass','shrub','celandine','dandelion','fern','nettle')): d['folha']=1; d['k']=.35; d.pop('alfa',None)
        if n in CORTA: d['alfa']='corte'
        V_[n]=d
    for k,(n,f) in enumerate(T.TAREFA):
        for x in CORTA+SANGRA:
            if n==x+'_c': T.TAREFA[k]=(n,lambda f=f,x=x: sangra(f(),x in CORTA))
    def faz(x):
        n,f=x
        try: i=f(); i.save(f'{T.OUT}/{n}.png',compress_level=1); return n,i.size,i.mode
        except Exception as e: print('ERRO',n,repr(e)); return n,(0,0),''
    with ThreadPoolExecutor(4) as e: R=list(e.map(faz,T.TAREFA))
    json.dump({'casa':M_,'plantas':V_},open(OUT+'/materiais.json','w'),indent=0); px=sum(a*b for _,(a,b),_ in R); print(len(M_),'materiais',len(R),'texturas',round(px*1.33/1e6),'MB na placa comprimidas'); print({k:(v.get('alfa'),v.get('cor'),v.get('map')) for k,v in V_.items()}); print([k for k,v in M_.items() if v.get('alfa')])
