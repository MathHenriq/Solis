"""Materiais do ao vivo: aplica a cor nos escaneados, escolhe o tamanho pelo tamanho do objeto e escreve materiais.json."""
import json,os,re,sys,ast
import numpy as np
from PIL import Image
from concurrent.futures import ThreadPoolExecutor as T
AQUI=os.path.dirname(os.path.abspath(__file__)); os.chdir(AQUI); OUT='out/vivo/tex'; os.makedirs(OUT,exist_ok=True)
src=open('nucleo.py').read(); lin=None; ns={}; exec(src[src.index('def lin(h)'):src.index('# nome: (id')],ns); lin=ns['lin']; exec(src[src.index('CAT={'):src.index('MATS={}')],ns); CAT=ns['CAT']
CAT.update({'vidrop':(None,1,'#141a1e',.06,0,0,{}),'pedra':(None,1,'#a89a84',.9,0,.1,{}),'miolo':(None,1,'#cdbd97',.9,0,.15,{}),'tijolo3':('red_bricks_04',2.5,'',.9,0,0,{'t':(1.0,.95,.9),'sat':.6}),'tijolo4':('brick_wall_006',3.0,'',.9,0,0,{'t':(1.0,.9,.78),'sat':.55})})
exec(re.search(r'^CAT\.update\(.*$',open('tec.py').read(),re.M)[0]); CAT['cafe']=(None,1,'#1c0e07',.12,0,0,{})
LUZ={'lampada':('#ffc58a',38),'sol':('#ffb052',30),'vidroq2':('#ffb45e',1.6),'botao':('#ffb45e',3),'led':('#ff7a30',25)}
FOTO={'tapete':('tapete.png',.97,1024),'tapete2':('tapete.png',.97,1024),'caderno':('caderno.png',.85,2048),'lousa':('lousa.png',.86,2048),'mostrador':('mostrador.png',.4,1024),'letreiro':('letreiro.png',.95,2048)}
LEDS=json.load(open('out/vivo/leds.json'))
TELA={'ultra':2560,'rede':1280,'numeros':1280,'registro':720,'sol2':512,'impr':800}                     # telas com imagem; as outras são desenhadas ao vivo
GR={'tijolo':2048,'piso':2048,'forro':2048,'tampo':2048,'viga':1024}
PH={}; dim=json.load(open('dim.json'))
for a in os.listdir('pm'):
    p=f'pm/{a}/{a}.gltf'
    if os.path.exists(p):
        g=json.load(open(p))
        for m in g.get('materials',[]): PH.setdefault(m['name'],(a,g,m))
def s2l(x): return np.where(x<=.04045,x/12.92,((x+.055)/1.055)**2.4)
def l2s(x): x=np.clip(x,0,1); return np.where(x<=.0031308,x*12.92,1.055*x**(1/2.4)-.055)
def abre(p,t): i=Image.open(p); return i.resize((t,int(i.height*t/i.width)) if i.width>t else i.size,3)
FEITO={}; TAREFA=[]
def guarda(nome,f):
    if nome not in FEITO: FEITO[nome]=1; TAREFA.append((nome,f))
    return nome
def cor(p,t,mul=None,sat=1,rampa=None,val=None):
    def f():
        i=abre(p,t); al=i.getchannel('A') if i.mode in('RGBA','LA') else None; a=s2l(np.asarray(i.convert('RGB')).astype('f4')/255)
        if rampa: w=(a@np.array([.2126,.7152,.0722])); k=np.clip((w-rampa[2])/(rampa[3]-rampa[2]),0,1)[...,None]; a=np.array(lin(rampa[0]))*(1-k)+np.array(lin(rampa[1]))*k
        if sat!=1: s=l2s(a); 
        if sat!=1: mx=a.max(2,keepdims=True); a=mx-(mx-a)*sat                       # como o nó de matiz e saturação do Blender
        if mul: a=a*np.array(mul)
        r=Image.fromarray((l2s(a)*255+.5).astype('uint8'))
        if al: r.putalpha(al)
        return r
    return f
def arm(rough,met,t,asp=1,metal=None,junto=None):
    def f():
        if junto: a=np.asarray(abre(junto,t).convert('RGB')).astype('f4'); return Image.fromarray(np.dstack([np.full(a.shape[:2],255),a[...,1],a[...,2]*met]).astype('uint8'))
        r=np.clip(np.asarray(abre(rough,t).convert('L')).astype('f4')*asp,0,255); return Image.fromarray(np.dstack([np.full(r.shape,255),r,np.full(r.shape,255*met)]).astype('uint8'))
    return f
def mat(n):
    b=n.split('~')[0]; tin=None
    if '|' in b: b,x=b.split('|',1); tin=ast.literal_eval(x)
    if b.startswith('l#'): return {'map':guarda('livro_c',cor('ph/fabric_leather_02/fabric_leather_02_diff_2k.jpg',512,None,0)),'arm':guarda('livro_a',arm('ph/fabric_leather_02/fabric_leather_02_rough_2k.jpg',0,512)),'nor':guarda('livro_n',lambda:abre('ph/fabric_leather_02/fabric_leather_02_nor_2k.jpg',512).convert('RGB')),'cor':[min(3,x*2.6+.02) for x in lin(b[1:])],'uv':[.35,0],'var':.5}
    if b in LEDS: return {'emite':LEDS[b],'cor':[0,0,0],'rough':1}
    if b[:2]=='t_' and b[2:] in TELA: return {'tela':b[2:],'map':guarda(b,lambda:abre(f'tex/{b}.png',TELA[b[2:]]).convert('RGB')),'cor':[0,0,0],'rough':.08}
    if b in('fume','vidroagua'): return {'alfa':'vidro'}
    if b=='trama': return {'cor':[.012,.012,.013],'rough':.7,'opaco':.72,'liso':1}
    if b in LUZ: return {'emite':[x*LUZ[b][1] for x in lin(LUZ[b][0])],'cor':[0,0,0],'rough':1}
    if b.startswith('t_'): return {'tela':b[2:],'cor':[0,0,0],'rough':.08}
    if b in FOTO: a,r,t=FOTO[b]; d={'map':guarda('f_'+a[:-4],lambda:abre('tex/'+a,t)),'rough':r}; return {**d,'alfa':'mistura'} if b=='letreiro' else d
    if b=='vidro' or b=='vidroc': return {'vidro':1}
    if b=='cupula': return {'cor':lin('#c9a878'),'rough':1,'emite':[x*2.2 for x in lin('#ffb067')]}
    if b in CAT:
        pid,tam,c,asp,met,var,ex=CAT[b]; d={'metal':met,'var':var,'uv':[tam,ex.get('rot',0)],'rough':asp}
        if ex.get('mac'): d['mac']=ex['mac']
        if ex.get('dupla'): d['dupla']=1
        if not pid: return {**d,'cor':lin(c),'liso':1}
        t=GR.get(b,1024); q=f'ph/{pid}/{pid}'; k=b
        return {**d,'map':guarda('c_'+k,cor(q+'_diff_2k.jpg',t,ex.get('t'),ex.get('sat',1))),'arm':guarda('a_'+k,arm(q+'_rough_2k.jpg',met,t//2,ex.get('asp',1))),'nor':guarda('n_'+pid+('' if t==1024 else f'_{t}'),lambda:abre(q+'_nor_2k.jpg',t).convert('RGB'))}
    nn=re.sub(r'\.\d+$','',b)
    if nn not in PH: print('sem material',n); return {'cor':[.5,.5,.5]}
    a,g,m=PH[nn]; p=m.get('pbrMetallicRoughness',{}); D=dim[a]; mx=max(D[1][k]-D[0][k] for k in range(3)); mx=.3 if a in('chemistry_set','office_notepads','stationery_supplies','tea_set_01') else mx; t=512 if mx<=.13 else 1024 if mx<=1.45 or a.startswith(('fern','pachira','dutch','modular')) else 2048
    img=lambda x:f"pm/{a}/"+g['images'][g['textures'][x['index']]['source']]['uri']; d={'rough':p.get('roughnessFactor',1),'metal':p.get('metallicFactor',1)}; c=p.get('baseColorFactor',[1,1,1,1]); suf='' if not tin else '_'+str(abs(hash(str(tin)))%9973)
    if 'baseColorTexture' in p:
        if tin and isinstance(tin[0],str): d['map']=guarda(nn+'_c_'+re.sub(r'\W','',str(tin))[:18],cor(img(p['baseColorTexture']),t,rampa=tin))
        else:
            d['map']=guarda(nn+'_c',cor(img(p['baseColorTexture']),t))
            if tin: d['cor']=list(tin)
    else: d['cor']=c[:3]
    if 'metallicRoughnessTexture' in p: d['arm']=guarda(nn+'_a',arm(None,p.get('metallicFactor',1),max(512,t//2),junto=img(p['metallicRoughnessTexture']))); d['rough']=1
    if 'normalTexture' in m: d['nor']=guarda(nn+'_n',lambda:abre(img(m['normalTexture']),t).convert('RGB'))
    if m.get('alphaMode')=='MASK': d['alfa']='corte'
    if m.get('alphaMode')=='BLEND' or 'glass' in nn and 'baseColorTexture' not in p or 'KHR_materials_transmission' in m.get('extensions',{}): d['alfa']='vidro'
    if 'emissiveFactor' in m or 'emissiveTexture' in m: d['emite']=[2,1.4,.8] if 'flame' in nn else [.0,.0,.0]
    if a in('fern_02','potted_plant_01','potted_plant_02','potted_plant_04','pachira_aquatica_01') and 'pot' not in nn.split('_')[-1:]: d['folha']=1
    return d
if __name__=='__main__':
    N=[str(x) for x in np.load('out/vivo/malha.npz')['nomes']]; M={n:mat(n) for n in N}
    def faz(x):
        n,f=x
        try: i=f(); i.save(f'{OUT}/{n}.png',compress_level=1); return n,i.size,i.mode
        except Exception as e: print('ERRO',n,repr(e)); return n,(0,0),''
    with T(4) as e: R=list(e.map(faz,TAREFA))
    json.dump(M,open('out/vivo/materiais.json','w'),indent=0); px=sum(a*b for _,(a,b),_ in R); print(len(M),'materiais',len(R),'texturas',round(px*1.33/1e6),'MB na placa comprimidas;',round(px*4*1.33/1e6),'MB sem comprimir')
    print({k:v for k,v in M.items() if v.get('alfa') or v.get('emite')}.keys())
