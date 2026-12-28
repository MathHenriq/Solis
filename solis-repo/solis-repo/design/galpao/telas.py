"""O que aparece nos monitores do galpão, tirado do próprio repositório: código, módulos e quem usa quem, linhas, testes e o registro.
Nada é inventado. python telas.py escreve tex/t_*.png (precisa do Node com o Playwright; CHROMIUM=caminho usa outro navegador)."""
import subprocess,json,os,re,html,math,random,collections,shutil
G=os.path.dirname(os.path.abspath(__file__)); R=os.path.abspath(G+'/../..')
os.makedirs(G+'/out/telas',exist_ok=True); os.makedirs(G+'/tex',exist_ok=True)
# ---- os dados
f=subprocess.run(['git','ls-files'],cwd=R,capture_output=True,text=True).stdout.split('\n'); C=collections.Counter(); P=collections.Counter(); T={}
for x in f:
    e=os.path.splitext(x)[1]
    if e in('.py','.ts','.tsx','.rs','.md','.js','.css') and 'galpao/vivo/dados' not in x:
        try: n=sum(1 for _ in open(f'{R}/{x}',encoding='utf8'))
        except Exception: continue
        C[e]+=n; p=x.split('/'); P[p[0]+('/'+p[1] if p[0] in('backend','src') and len(p)>2 else '')]+=n
        if x.startswith('backend/tests/test_'): T[p[-1][5:-3]]=open(f'{R}/{x}').read().count('\ndef test_')+open(f'{R}/{x}').read().count('\nasync def test_')
imp=collections.defaultdict(set); mods={os.path.basename(x)[:-3] for x in f if x.startswith('backend/solis/') and x.endswith('.py')}
for x in f:
    if x.startswith('backend/solis/') and x.endswith('.py'):
        a=os.path.basename(x)[:-3]; t=open(f'{R}/{x}').read()
        for m in re.findall(r'^\s*(?:from [\w.]* import ([\w, ]+)|import ([\w, ]+))',t,re.M):
            for w in re.split(r'[, ]+',' '.join(m)):
                if w in mods and w!=a: imp[a].add(w)
log=subprocess.run(['git','log','-26','--format=%h|%s'],cwd=R,capture_output=True,text=True).stdout.strip().split('\n')
D={'ling':C.most_common(),'pasta':P.most_common(9),'testes':sorted(T.items(),key=lambda x:-x[1])[:14],'nt':len(T),'grafo':{k:sorted(v) for k,v in imp.items()},'mods':sorted(mods),'log':log,'codigo':open(f'{R}/backend/solis/lugar.py').read().split('\n')[:64] if os.path.exists(f'{R}/backend/solis/lugar.py') else [],'dia':subprocess.run(['git','log','-1','--format=%ad','--date=format:%d/%m/%Y'],cwd=R,capture_output=True,text=True).stdout.strip()}
os.chdir(G+'/out/telas')
# ---- as telas
B='''<!doctype html><meta charset=utf8><style>*{box-sizing:border-box;margin:0}body{background:#0b0c0e;color:#d9d4c8;font:22px Inter,"DejaVu Sans",sans-serif;width:%dpx;height:%dpx;overflow:hidden}.m{font-family:"JetBrains Mono","DejaVu Sans Mono",monospace}h1{font-size:30px;font-weight:600;color:#f2ead8;letter-spacing:.01em}h2{font-size:19px;font-weight:500;color:#8f897b}.am{color:#ffb454}.ci{color:#7fd0d6}.ve{color:#9fcf8a}.ro{color:#e58d72}.li{color:#c3a6e0}</style>'''
def cor(l):
    l=html.escape(l,quote=False)
    if l.lstrip().startswith('#'): return f'<span style="color:#7d776a">{l}</span>'
    l=re.sub(r'(&quot;.*?&quot;|"[^"]*"|\'[^\']*\')',r'<i style="color:#a8cf8d;font-style:normal">\1</i>',l); l=re.sub(r'\b(def|async|await|return|if|else|for|in|import|from|not|and|or|class|try|except|with|as|None|True|False|lambda|while)\b',r'<b style="color:#ffb454;font-weight:500">\1</b>',l); return l
def codigo(arq,a,n): return '\n'.join(f'<span style="color:#4a473f">{i+a:>4} </span> '+cor(l[:104]) for i,l in enumerate(open(f'{R}/backend/solis/{arq}').read().split('\n')[a-1:a-1+n]))
def ln(x): return f'{x:,}'.replace(',','.')
# 1. ultrawide 32:9: código, conversa e agentes
arvore=''.join(f'<div style="padding:5px 0 5px 26px;color:{"#f2ead8" if m=="lugar" else "#8f897b"};{"background:#1d1b17;border-left:3px solid #ffb454;padding-left:23px" if m=="lugar" else ""}">{m}.py</div>' for m in D['mods'][36:66])
ag=[('Manager','divide a missão entre os outros'),('Atlas','pesquisa e compara'),('Nexus','constrói e testa'),('Athena','organiza o que foi aprendido'),('Sentinel','confere a segurança')]
u=B%(3840,1080)+f'''<div style="display:grid;grid-template-columns:330px 1330px 1180px 1000px;height:1080px;grid-template-rows:1080px;overflow:hidden">
<div style="background:#0e0f11;border-right:1px solid #1f1f1f;padding:26px 0;font-size:20px" class=m><div style="padding:0 26px 16px;color:#ffb454">solis</div>{arvore}</div>
<div style="padding:22px 0 0 20px;border-right:1px solid #1f1f1f;overflow:hidden;min-width:0"><div class=m style="font-size:19px;color:#8f897b;padding-bottom:14px">backend / solis / <span style="color:#f2ead8">lugar.py</span></div><pre class=m style="font-size:23px;line-height:1.5">{codigo('lugar.py',1,34)}</pre></div>
<div style="padding:44px 90px;position:relative"><h1>Solis</h1><h2 style="margin-top:6px">conversa</h2>
<div style="margin-top:300px;text-align:center"><svg width=230 height=230 viewBox="-115 -115 230 230"><g fill=none stroke="#ffb454"><circle r=104 stroke-width=2.2 opacity=.9 /><ellipse rx=104 ry=38 stroke-width=2 transform="rotate(23)" opacity=.75 /><ellipse rx=96 ry=30 stroke-width=2 transform="rotate(-52)" opacity=.6 /><ellipse rx=88 ry=60 stroke-width=1.6 transform="rotate(80)" opacity=.45 /></g><circle r=30 fill="#ffd08a"/><circle r=46 fill="#ffb454" opacity=.22 /></svg><div style="font-size:42px;color:#f2ead8;margin-top:34px">Olá, Matheus.</div></div>
<div style="position:absolute;left:90px;right:90px;bottom:54px;border:1px solid #2c2a26;border-radius:22px;padding:28px 32px;color:#7d776a;font-size:24px;background:#111214">Fale ou escreva</div></div>
<div style="padding:44px 60px;border-left:1px solid #1f1f1f;background:#0d0e10"><h1>Agentes</h1><h2 style="margin-top:6px">quem está fazendo o quê</h2>{''.join(f'<div style="display:flex;gap:26px;align-items:center;padding:30px 0;border-bottom:1px solid #1d1d1d"><div style="width:16px;height:16px;border-radius:9px;border:2px solid #6d675a"></div><div><div style="font-size:27px;color:#f2ead8">{a}</div><div style="color:#8f897b;font-size:20px;margin-top:5px">{b}</div></div><div style="margin-left:auto;color:#6d675a;font-size:20px">parado</div></div>' for a,b in ag)}
<div style="margin-top:44px;color:#8f897b;font-size:20px">nenhuma missão agora</div></div></div>'''
open('ultra.html','w').write(u)
# 2. a rede: os 97 módulos do servidor e quem usa quem (força calculada aqui)
N=D['mods']; ix={m:i for i,m in enumerate(N)}; E=[(ix[a],ix[b]) for a,v in D['grafo'].items() for b in v if a in ix and b in ix and a!='main']; g=[0]*len(N)
for a,b in E: g[a]+=1; g[b]+=1
q=random.Random(5); P=[[q.uniform(-1,1)*600,q.uniform(-1,1)*380] for _ in N]
for it in range(420):
    F=[[0,0] for _ in N]; t=26*(1-it/420)+1
    for i in range(len(N)):
        for j in range(i):
            dx,dy=P[i][0]-P[j][0],P[i][1]-P[j][1]; d=math.hypot(dx,dy)+.1; f=21000/d/d; F[i][0]+=dx*f/d*1.0; F[i][1]+=dy*f/d; F[j][0]-=dx*f/d; F[j][1]-=dy*f/d
        F[i][0]-=P[i][0]*.012; F[i][1]-=P[i][1]*.026
    for a,b in E: dx,dy=P[b][0]-P[a][0],P[b][1]-P[a][1]; d=math.hypot(dx,dy)+.1; f=(d-120)*.010/ (1+.08*max(g[a],g[b])); F[a][0]+=dx/d*f*6; F[a][1]+=dy/d*f*6; F[b][0]-=dx/d*f*6; F[b][1]-=dy/d*f*6
    for i in range(len(N)): m=math.hypot(*F[i])+.01; k=min(m,t)/m; P[i][0]=max(-1160,min(1160,P[i][0]+F[i][0]*k)); P[i][1]=max(-560,min(560,P[i][1]+F[i][1]*k))
top=sorted(range(len(N)),key=lambda i:-g[i])[:16]; X=sorted(abs(a[0]) for a in P); Y=sorted(abs(a[1]) for a in P); kx,ky=1080/X[-5],560/Y[-4]; P=[(max(-1180,min(1180,a*kx)),max(-610,min(610,b*ky))) for a,b in P]
CX=[]
def nome(i):
    """o nome em cima do ponto; se bater em outro nome, embaixo; se ainda bater, fica sem"""
    r=3.7*math.sqrt(g[i]); w=len(N[i])*21/2+8
    for y in (P[i][1]-18-r,P[i][1]+44+r):
        x=P[i][0]; k=(x-w,y-34,x+w,y+10)
        if not any(k[0]<c[2] and c[0]<k[2] and k[1]<c[3] and c[1]<k[3] for c in CX): CX.append(k); return f'<text x={x:.0f} y={y:.0f} text-anchor=middle fill="#e9e2d2" font-size=38 paint-order=stroke stroke="#0b0c0e" stroke-width=7>{N[i]}</text>'
    return ''
r=B%(2560,1440)+f'<div style="position:absolute;left:70px;top:56px"><h1 style="font-size:64px">Rede</h1><h2 style="font-size:38px;margin-top:8px">{len(N)} partes do servidor, {len(E)} ligações</h2></div><svg width=2560 height=1440 viewBox="-1280 -720 2560 1440">'+''.join(f'<line x1={P[a][0]:.0f} y1={P[a][1]:.0f} x2={P[b][0]:.0f} y2={P[b][1]:.0f} stroke="#ffb454" stroke-opacity={min(.8,.17+.0204*min(20,min(g[a],g[b]))):.2f} stroke-width=3.4 />' for a,b in E)+''.join(f'<circle cx={P[i][0]:.0f} cy={P[i][1]:.0f} r={8.7+3.7*math.sqrt(g[i]):.1f} fill="{"#ffb454" if i in top else "#7fd0d6"}" stroke="#0b0c0e" stroke-width=3 />' for i in range(len(N)))+''.join(nome(i) for i in top)+'</svg>'
open('rede.html','w').write(r)
# 3. o tamanho do Solis (barras) e os testes por arquivo
pas=D['pasta']; mx=pas[0][1]; te=D['testes']; mt=te[0][1]; tot=sum(n for _,n in D['ling'])
v=B%(1820,1024)+f'''<div style="padding:44px 60px"><h1 style="font-size:40px;display:flex;justify-content:space-between">O Solis em números<span style="font-weight:400;font-size:28px;color:#8f897b">{D['dia']}</span></h1><div style="display:flex;gap:120px;margin:26px 0 34px">{''.join(f'<div><div style="font-size:78px;color:#f2ead8;font-weight:600">{a}</div><div style="color:#8f897b;font-size:25px">{b}</div></div>' for a,b in ((ln(tot),'linhas'),(D['nt'],'arquivos de teste'),(len(N),'partes no servidor')))}</div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:40px"><div><h2 style="font-size:26px;margin-bottom:24px">linhas por pasta</h2>{''.join(f'<div style="display:flex;align-items:center;gap:22px;margin:17px 0;font-size:28px"><div style="width:250px;text-align:right;color:#b8b1a2">{a}</div><div style="height:47px;width:{n/mx*409:.0f}px;background:#ffb454;border-radius:0 5px 5px 0"></div><div style="color:#8f897b">{ln(n)}</div></div>' for a,n in pas)}</div>
<div><h2 style="font-size:26px;margin-bottom:24px">testes por arquivo, os maiores</h2>{''.join(f'<div style="display:flex;align-items:center;gap:22px;margin:17px 0;font-size:28px"><div style="width:300px;text-align:right;color:#b8b1a2">{a}</div><div style="height:47px;width:{n/mt*347:.0f}px;background:#7fd0d6;border-radius:0 5px 5px 0"></div><div style="color:#8f897b">{n}</div></div>' for a,n in te[:9])}</div></div></div>'''
open('numeros.html','w').write(v)
# 4. em pé: registro do git
t=B%(1080,1920)+f'<div class=m style="padding:48px 44px;font-size:24px;line-height:1.5"><div class=am>matheus@solis <span style="color:#8f897b">~/solis</span> $ git log --oneline</div>'+''.join(f'<div style="display:flex;gap:18px;margin-top:13px"><span class=ci>{a}</span><span style="color:#c9c3b4">{html.escape(b[:118])}</span></div>' for a,b in (l.split('|',1) for l in D['log'][:20]))+'<div class=am style="margin-top:26px">matheus@solis <span style="color:#8f897b">~/solis</span> $ <span style="background:#ffb454;color:#ffb454">_</span></div></div>'
open('registro.html','w').write(t)
# 5. osciloscópio, impressora e tablet
W=[ (x,260-150*math.sin(x/1280*math.tau*3)*math.exp(-((x-640)/520)**2)-38*math.sin(x/1280*math.tau*21)*math.exp(-((x-700)/300)**2)) for x in range(60,1230,3)]
open('osc.html','w').write(B%(1280,760)+'<svg width=1280 height=760 style="background:#04080a">'+''.join(f'<line x1={60+i*117} y1=30 x2={60+i*117} y2=490 stroke="#17343a" />' for i in range(11))+''.join(f'<line x1=60 y1={30+i*57.5} x2=1230 y2={30+i*57.5} stroke="#17343a"/>' for i in range(9))+f'<polyline points="{" ".join(f"{x},{y:.0f}" for x,y in W)}" fill=none stroke="#ffd34d" stroke-width=5 /><polyline points="{" ".join(f"{x},{y*.5+240:.0f}" for x,y in W)}" fill=none stroke="#4fe0ea" stroke-width=4 /><g font-size=30 fill="#cfe9ea"><text x=60 y=560 fill="#ffd34d">CH1 500 mV</text><text x=360 y=560 fill="#4fe0ea">CH2 1 V</text><text x=640 y=560>M 2 ms</text><text x=60 y=640 fill="#8aa5a7">microfone da sala, sinal de teste</text></g></svg>')
open('impr.html','w').write(B%(800,480)+'<div style="padding:40px"><h1 style="font-size:40px">anel da esfera</h1><div style="font-size:30px;color:#8f897b;margin:16px 0 40px">peça de demonstração</div><div style="height:26px;background:#24221e;border-radius:13px"><div style="height:26px;width:62%;background:#ffb454;border-radius:13px"></div></div><div style="display:flex;justify-content:space-between;font-size:34px;margin-top:40px"><span>62%</span><span class=ci>215 °C</span><span class=ro>60 °C</span></div></div>')
open('sol2.html','w').write('''<!doctype html><body style="margin:0;background:#0b0c0e;width:820px;height:1200px;display:grid;place-items:center"><svg width=620 height=620 viewBox="-115 -115 230 230"><g fill=none stroke="#ffb454"><circle r=104 stroke-width=2.2 opacity=.9 /><ellipse rx=104 ry=38 stroke-width=2 transform="rotate(23)" opacity=.75 /><ellipse rx=96 ry=30 stroke-width=2 transform="rotate(-52)" opacity=.6 /><ellipse rx=88 ry=60 stroke-width=1.6 transform="rotate(80)" opacity=.45 /></g><circle r=30 fill="#ffd08a"/><circle r=46 fill="#ffb454" opacity=.22 /></svg>''')
open('foto.cjs','w').write("const {chromium}=require('playwright');(async()=>{const b=await chromium.launch({executablePath:process.env.CHROMIUM||undefined});for(const [n,w,h] of [['ultra',3840,1080],['rede',2560,1440],['numeros',1820,1024],['registro',1080,1920],['osc',1280,760],['impr',800,480],['sol2',820,1200]]){const p=await b.newPage({viewport:{width:w,height:h}});await p.goto('file://'+__dirname+'/'+n+'.html');await p.screenshot({path:__dirname+'/t_'+n+'.png'});await p.close()}await b.close()})()")
subprocess.run(['node','foto.cjs'],check=True)
for n in ('ultra','rede','numeros','registro','osc','impr','sol2'): shutil.copy(f't_{n}.png',G+'/tex/')
