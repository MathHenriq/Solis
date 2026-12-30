"""as legendas por cima da vista aérea: python planta.py aerea.jpg saida.html. As posições vêm da mesma câmera 'm' do quadro.py"""
import sys,math,os
C,A,MM=(-48,-108,54),(-49,-2,2),32; W,H=1600,900
def n(v): L=math.sqrt(sum(x*x for x in v)); return [x/L for x in v]
def cx(a,b): return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]
F=n([A[i]-C[i] for i in range(3)]); R=n(cx(F,[0,0,1])); U=cx(R,F); k=MM/36*W
def px(p): d=[p[i]-C[i] for i in range(3)]; z=sum(d[i]*F[i] for i in range(3)); return W/2+k*sum(d[i]*R[i] for i in range(3))/z,H/2-k*sum(d[i]*U[i] for i in range(3))/z
#   ponto no mundo      onde fica o texto (px)   título              legenda                                     alinhamento
L=[((-104.5,16,17.5),(150,70),'O galpão','o janelão olha a rua inteira','start'),((-74,20.6,10.5),(470,120),'A vila','equipe na oficina, agente principal em cima','start'),
 ((-75.8,8,1),(560,640),'O jardim','a rua se abre pro lago','start'),((-27,9.5,1),(985,640),'A trilha','um lampião a cada quatro metros','start'),((0,3.5,7.6),(1240,150),'A casa da PSIA','no mesmo mundo, a pé','start')]
s=''
for p,(x,y),t,l,al in L:
    a,b=px(p); topo=y<b; s+=f'<path d="M{x+2} {y+(38 if topo else -34)} L{x+2} {(b-0) if abs(a-x)<4 else (y+62 if topo else y-58)} L{a:.0f} {b:.0f}"/><circle cx="{a:.0f}" cy="{b:.0f}" r="4.5"/><text class="t" x="{x}" y="{y}">{t}</text><text class="l" x="{x}" y="{y+26}">{l}</text>'
f='file://'+os.path.abspath(sys.argv[3] if len(sys.argv)>3 else 'fontes'); im='file://'+os.path.abspath(sys.argv[1])
open(sys.argv[2],'w').write(f'''<!doctype html><meta charset="utf-8"><style>@font-face{{font-family:PF;src:url({f}/PlayfairDisplaySC.ttf)}}body{{margin:0;background:#000}}svg{{display:block}}.t{{font:34px PF;fill:#ffe6bd}}.l{{font:17px system-ui,sans-serif;fill:#e9e2d4}}text{{paint-order:stroke;stroke:#0a1018;stroke-width:5px;stroke-linejoin:round}}path{{fill:none;stroke:#ffd79a;stroke-width:1.4;opacity:.85}}circle{{fill:#ffd79a}}</style>
<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}"><image href="{im}" width="{W}" height="{H}"/><rect width="{W}" height="{H}" fill="#0a1018" opacity=".08"/>{s}</svg>''')
for q in L: print(q[2],[round(v) for v in px(q[0])])
