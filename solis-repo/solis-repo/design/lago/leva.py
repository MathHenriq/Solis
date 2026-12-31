"""Do lago no Blender pro ao vivo: o mesmo caminho da vila (../cidade/leva.py), com o que o lago tem de seu no lugar do que era da rua.
O prédio, as casas, a praça e a casa da PSIA são pedaços separados: casa nova é um pedaço novo, e só a luz em volta dela se refaz.
   for p in predio casas praca chao psia; do python leva.py malha $p; done; depois junta, visto, vira, plantas, alvo e assa, como na vila"""
import sys,os; A_=os.path.dirname(os.path.abspath(__file__)); sys.path[:0]=[A_,A_+'/../cidade',A_+'/../casa',A_+'/../galpao']
exec(compile(open(A_+'/../cidade/leva.py').read().split("if __name__=='__main__':")[0],'cidade/leva.py','exec'),globals())
import lago,casa,clima,quadro as _q; from lago import LOTES,PREDIO,margem,no_lote,beira,ANEL
clima.FASES.update(sol=_q.FASES['tarde'],noite=_q.FASES['azul']); _c=clima.FASES['chuva']; clima.FASES['chuva']=(*_c[:7],.005,*_c[8:])                            # as horas do lago são as dos quadros aprovados: a tarde e a hora azul
PRE='l_'; PARTES=('predio','casas','praca','chao','psia'); SO_LUZ=('verde','mata'); LEVES=('psia',); TIROS=2500000; LIMITE=6500; MATA=9.
CLARO+=('janacesa','solzinho','letreiro','capsula','tela0','tela1','velinha_'); DECASA+=('janacesa','face','tela0','tela1')
CASAS=[(round(L[0],3),round(L[1],3),round(L[2],5),L[3],L[4]-.5 if i==0 else L[4]) for i,L in enumerate(LOTES)]+[(0,0,-math.pi/2+math.pi,2*casa.HX,casa.FD)]     # o prédio, as cinco e a da PSIA: frente (x, y), rumo da terra, largura e fundo
TETO=(27.,9.,9.,9.,9.,9.,6.9)
PLACAS+=(('arvoreta','tree_small_02'),); NOVAS=('pedra',); MOLHA=('deck',)
ACESO={'janacesa':('#ffb765',2.6,'casa',2.6),'face':('#ffd79a',.85,'casa',.85),'tela0':('#6fd0ff',2.4,'casa',2.4),'tela1':('#ffb45e',2.4,'casa',2.4),'clara':('#ffb866',1.1,'casa',1.1),'solzinho':('#ffbe6a',60,'rua',40),'letreiro':('#ffc988',3.2,'rua',2.4),'capsula':('#ffbf73',14,'rua',10)}
def trecho(C):
    """material pesado sai em quatro pedaços de margem: norte (a PSIA), sul (o prédio), oeste e leste"""
    a=np.degrees(np.arctan2(C[:,1]-lago.fora.C[1],C[:,0]-lago.fora.C[0]))%360; return np.where((a>45)&(a<=140),0,np.where((a>140)&(a<=250),1,np.where((a>250)&(a<=291),2,3)))
def rareia(n,a):
    """de longe a página só desenha uma parte do capim (verde.js: 7,5 metros dividido pela distância). O que não entra nem do ponto mais perto onde se pisa fica de fora"""
    if n not in('capim','capim2'): return a,None
    from scipy.spatial import cKDTree; j=json.load(open(OUT+'/anda.json')); H=np.fromfile(OUT+'/anda.bin','<i2').reshape(j['ny'],j['nx']); y,x=np.nonzero(H[::4,::4]>-32768); d,_=cKDTree(np.stack([j['x0']+x*.4,j['y0']+y*.4],1)).query(a[:,:2]); s=(np.arange(len(a))*.6180339887)%1; k=(s<np.clip(7.5/np.maximum(d-.5,.1),.16,1))&(d<68); return a[k],s[k]
def fundo_de(x,y):
    """a casa mais perto e quanto o ponto está pra dentro dela (negativo: do lado de fora)"""
    m=(-1e9,-1)
    for i,(bx,by,a,w,p) in enumerate(CASAS): u,v=no_lote(x,y,(bx,by,a)); f=min(w/2-abs(u),v,p-v); m=max(m,(f,i,v))
    return m
def dentro_casa(x,y,z=1): f,i,_=fundo_de(x,y); return i if f>.03 and z<TETO[i] else -1
def onde_fica(c,m0,parte):
    f,i,v=fundo_de(c.x,c.y); da=i if f>.03 and c.z<TETO[i] else -1; return da,f,parte in('predio','casas') and (c.z>7.6 or v>3.2) and not(i==0 and v<.5)
def passo_da_luz(m0,parte,da,fundo,alto):
    if parte=='predio': return .30 if da<0 and not alto else .95 if fundo>3 else .55
    ps=.75 if alto else .32 if da>=0 and fundo>.4 else .20; ps=.9 if parte=='psia' and m0[:5]=='pedra' else .3 if parte in('psia','praca') else ps; return max(ps,.4) if m0 in('piso','forro','reboco','papel') else ps
def pontos_do_anel(passo=2.4):
    P=ANEL+ANEL[:1]; s=0; L=[]
    for (a,b),(c,d) in zip(P,P[1:]):
        n=math.hypot(c-a,d-b); k=s
        while k<n: t=k/n; L.append((a+(c-a)*t,b+(d-b)*t,(d-b)/n,-(c-a)/n)); k+=passo
        s=k-n
    return L
def olhos():
    """de onde se olha: a volta do lago, dos dois lados do caminho, a praça, os píeres e a porta de cada casa"""
    L=[]
    for i,(x,y,nx,ny) in enumerate(pontos_do_anel()):
        o=(-1.6,2.4)[i%2]; L.append((x+nx*o,y+ny*o,lago.alt(x+nx*o,y+ny*o)+1.7))
        if i%3==0: L.append((x-nx*2.6,y-ny*2.6,.15))                                          # rente à água: o que o reflexo mostra
    for bx,by,a,w,p in CASAS:
        for u in(-w*.45,0,w*.45):
            for v in(-1.6,-4.6): L.append((bx+u*math.sin(a)+v*math.cos(a),by-u*math.cos(a)+v*math.sin(a),1.85))
    x,y,a=beira(PREDIO[0],.9); return L+[(x+t*(6-x)/60,y+t*(-50-y)/60,.6+1.1) for t in(1,4,7)]+[(-3.6*t/8,-8-t*.7,1.6) for t in(0,3,6,8)]+[(0,-3,1.9),(-2.5,-1.4,2.2),(2.5,-1.4,2.2)]
def onde(x,y): d=margem(x,y); return max(0,.3-d,d-9)
def cresce(): lago.verde(random.Random(3)); lago.mata(random.Random(3))
GRADES=(((-2,-110,.2),(28,-88,27.5),(1.25,1.25,1.7)),((-70,-132,-1),(84,20,29),(3.2,3.2,3.0)))
if __name__=='__main__':
    a=sys.argv[1:]; globals()[a[0]](*[int(x) if x.isdigit() else x for x in a[1:]])
