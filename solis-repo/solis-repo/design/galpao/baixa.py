"""Baixa tudo que o galpão usa (Poly Haven, CC0; fontes do Google Fonts, OFL), a partir de lista.txt. Só o que falta.
python baixa.py [outra lista, ex.: ../casa/lista.txt]"""
import json,os,sys,time,urllib.request as u
from concurrent.futures import ThreadPoolExecutor as T
os.chdir(os.path.dirname(os.path.abspath(__file__))); UA={'User-Agent':'blender-scene-fetch/1.0'}; PH='https://api.polyhaven.com/files/'
def pega(url,dst=None):
    for k in range(4):
        try:
            b=u.urlopen(u.Request(url,headers=UA),timeout=60).read()
            if dst: os.makedirs(os.path.dirname(dst),exist_ok=True); open(dst,'wb').write(b)
            return b
        except Exception as e: err=e; time.sleep(1.5*(k+1))
    raise err
def modelo(a):
    n,r=a.split(':') if ':' in a else (a,'1k')
    if os.path.exists(f'pm/{n}/ok'): return
    f=json.loads(pega(PH+n))['gltf']; r=r if r in f else sorted(f)[0]; g=f[r]['gltf']; pega(g['url'],f'pm/{n}/{n}.gltf')
    for k,v in g.get('include',{}).items(): pega(v['url'],f'pm/{n}/{k}')
    open(f'pm/{n}/ok','w').write(r)
def textura(n):
    f=json.loads(pega(PH+n))
    for k,s in (('Diffuse','diff'),('Rough','rough'),('nor_gl','nor'),('Displacement','disp')):
        d=f'ph/{n}/{n}_{s}_2k.jpg'
        if k in f and '2k' in f[k] and not os.path.exists(d): pega(f[k]['2k']['jpg']['url'],d)
def hdri(n):
    if not os.path.exists(f'hd/{n}.hdr'): pega(json.loads(pega(PH+n))['hdri']['2k']['hdr']['url'],f'hd/{n}.hdr')
def fonte(x):
    n,p=x.split()
    if not os.path.exists(f'fontes/{n}.ttf'): pega('https://raw.githubusercontent.com/google/fonts/main/'+p,f'fontes/{n}.ttf')
def um(l):
    k,x=l.split(' ',1)
    try: globals()[k](x)
    except Exception as e: print('FALHOU',l,e); return 1
    return 0
if __name__=='__main__':
    L=open(sys.argv[1] if len(sys.argv)>1 else 'lista.txt').read().split('\n'); t=time.time()
    with T(12) as e: f=sum(e.map(um,[l for l in L if l.strip()]))
    print(len(L)-1,'itens,',f,'falhas,',round(time.time()-t),'s')
