"""O que está escrito no lugar: a lousa, os cadernos, as telas dos monitores velhos. Nada de dado inventado como real: são estudos."""
from PIL import Image,ImageDraw,ImageFont,ImageFilter; import random,math,numpy as np,glob
q=random.Random(5)
def fonte(t,mono=False):
    for f in (glob.glob('/usr/share/fonts/**/*Mono*.ttf',recursive=True) if mono else [])+glob.glob('/usr/share/fonts/**/*DejaVuSans.ttf',recursive=True)+glob.glob('/usr/share/fonts/**/*.ttf',recursive=True): return ImageFont.truetype(f,t)
    return ImageFont.load_default(t)
def treme(d,pts,cor,w):
    p=[]
    for (a,b),(c,e) in zip(pts,pts[1:]):
        n=max(2,int(math.hypot(c-a,e-b)/14))
        for i in range(n): p.append((a+(c-a)*i/n+q.uniform(-1.3,1.3),b+(e-b)*i/n+q.uniform(-1.3,1.3)))
    p.append(pts[-1]); d.line(p,fill=cor,width=w,joint='curve')
def escreve(d,p,t,f,cor,meio=False):
    """giz: Caveat, e a letra grega que ela não tem sai da DejaVu Serif em itálico"""
    tem=set(map(chr,range(32,383)))|set('·²ŷ−'); g=ImageFont.truetype(glob.glob('/usr/share/fonts/**/DejaVuSerif-Italic.ttf',recursive=True)[0] if glob.glob('/usr/share/fonts/**/DejaVuSerif-Italic.ttf',recursive=True) else '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',int(f.size*.62)); x,y=p
    if meio: w=sum(d.textlength(c,f if c in tem else g) for c in t); x-=w/2; y-=f.size*.6
    for c in t: k=f if c in tem else g; d.text((x,y+(0 if c in tem else f.size*.17)),c,font=k,fill=cor); x+=d.textlength(c,k)
def lousa():
    W,H=2400,1400; g=Image.new('RGB',(W,H),'#1d2521'); a=np.asarray(g).astype('f4'); n=np.random.default_rng(3)
    for s,k in ((90,9),(30,5)): a+=np.asarray(Image.fromarray((n.random((H//s,W//s))*255).astype('uint8')).resize((W,H),3)).astype('f4')[...,None]/255*k*2.2
    g=Image.fromarray(a.clip(0,255).astype('uint8')); ap=Image.new('L',(W,H)); d=ImageDraw.Draw(ap)
    for _ in range(26): x,y=q.randint(0,W),q.randint(0,H); d.line([(x,y),(x+q.randint(-600,600),y+q.randint(-160,160))],fill=q.randint(14,34),width=q.randint(60,150))
    g=Image.composite(Image.new('RGB',(W,H),'#8d958f'),g,ap.filter(ImageFilter.GaussianBlur(28)))
    t=Image.new('RGBA',(W,H)); d=ImageDraw.Draw(t); B=(236,234,222,225); A=(240,196,92,230); Z=(140,190,214,220); V=(226,128,108,220); f=ImageFont.truetype('fontes/Caveat.ttf',82); f2=ImageFont.truetype('fontes/Caveat.ttf',60)
    treme(d,[(120,620),(860,620)],B,6); treme(d,[(150,660),(150,150)],B,6)                                           # a curva normal
    treme(d,[(170+i*8,610-430*math.exp(-((i-42)/15)**2/2)) for i in range(84)],A,8); treme(d,[(506,610),(506,170)],Z,4)
    for i in range(50,66): treme(d,[(170+i*8,612),(170+i*8,614-430*math.exp(-((i-42)/15)**2/2))],V,3)
    escreve(d,(540,150),'μ',f,Z); escreve(d,(640,470),'p < 0,05 ?',f2,V)
    escreve(d,(120,730),'P(A|B) = P(B|A)·P(A) / P(B)',f,B); treme(d,[(118,832),(900,836)],A,5)
    treme(d,[(120,1290),(860,1290)],B,6); treme(d,[(150,1320),(150,880)],B,6)                                          # regressão
    for _ in range(34): x=q.uniform(170,830); y=1250-(x-150)*.46+q.gauss(0,34); d.ellipse([x-7,y-7,x+7,y+7],fill=B)
    treme(d,[(160,1245),(845,925)],V,7); escreve(d,(190,890),'y = β0 + β1x + ε',f2,V)
    cx,cy=1420,520; P=[(cx+300*math.cos(k*math.tau/5-1.57),cy+300*math.sin(k*math.tau/5-1.57)) for k in range(5)]        # o Solis e a equipe
    for k,(x,y) in enumerate(P): treme(d,[(cx,cy),(x,y)],B,5); treme(d,[(x,y),P[(k+1)%5]],Z,3)
    for (x,y),nm in zip(P,('gerente','pesquisa','código','docs','revisão')): d.ellipse([x-52,y-52,x+52,y+52],fill=(29,37,33,255),outline=B,width=6); escreve(d,(x,y+76),nm,f2,B,True)
    d.ellipse([cx-86,cy-86,cx+86,cy+86],fill=(29,37,33,255),outline=A,width=9)
    for k in range(16): a=k*math.tau/16; treme(d,[(cx+100*math.cos(a),cy+100*math.sin(a)),(cx+134*math.cos(a),cy+134*math.sin(a))],A,6)
    escreve(d,(1880,140),'hoje',f,A); treme(d,[(1878,240),(2020,236)],A,5)
    for k,(s,ok) in enumerate((('ouvir melhor',1),('memória → rede',1),('andar 2',0),('andar 3',0),('dormir',0))):
        y=260+k*84; treme(d,[(1880,y),(1924,y),(1924,y+44),(1880,y+44),(1880,y)],B,5); escreve(d,(1950,y-4),s,f2,B)
        if ok: treme(d,[(1886,y+20),(1902,y+38),(1940,y-12)],A,8)
    escreve(d,(1130,1010),'∂L/∂w = (ŷ − y)·x',f,B); escreve(d,(1130,1115),'w ← w − η ∇L',f,B); treme(d,[(1125,1212),(1600,1206)],V,5); escreve(d,(1850,1010),'E = Σ(ŷ−y)²',f,Z)
    treme(d,[(1720,1290),(1800,1210),(1880,1260),(1960,1130),(2060,1160),(2180,1020+90)],Z,6)
    r=np.asarray(t).copy(); r[...,3]=(r[...,3]*(.55+.45*n.random((H,W)))).astype('uint8'); g.paste(Image.fromarray(r).filter(ImageFilter.GaussianBlur(.8)),(0,0),Image.fromarray(r[...,3]).filter(ImageFilter.GaussianBlur(.8))); g.save('tex/lousa.png')
def crt(nome,cor,f):
    W,H=640,480; i=Image.new('RGB',(W,H),'#030405'); d=ImageDraw.Draw(i); f(d,cor); a=np.asarray(i).astype('f4'); b=np.asarray(i.filter(ImageFilter.GaussianBlur(5))).astype('f4'); a=a+b*.7; a[::3]*=.55
    y,x=np.mgrid[-1:1:480j,-1:1:640j]; a*=(1-.45*(x**4+y**4))[...,None]; Image.fromarray(a.clip(0,255).astype('uint8')).save(f'tex/crt_{nome}.png')
def telas():
    F=fonte(19,True); FG=fonte(30,True)
    def term(d,c):
        for k,s in enumerate(['solis> ouvindo','  voz ........... pronta','  memoria ....... pronta','  agentes ....... 5 em descanso','','solis> agenda hoje','  nada marcado','','solis> _']): d.text((44,50+k*38),s,font=F,fill=c)
    def onda(d,c):
        for x in range(0,640,64): d.line([(x,0),(x,480)],fill='#0b2a1c')
        for y in range(0,480,48): d.line([(0,y),(640,y)],fill='#0b2a1c')
        d.line([(x,240+110*math.sin(x/26)*math.exp(-((x-320)/170)**2)+18*math.sin(x/7)) for x in range(0,640,2)],fill=c,width=4)
    def barras(d,c):
        for k,h in enumerate((90,150,120,210,180,260,230,300)): d.rectangle([60+k*66,410-h,104+k*66,410],fill=c)
        d.line([(50,412),(600,412)],fill=c,width=3); d.text((56,34),'uso por dia (exemplo)',font=F,fill=c)
    def rede(d,c):
        r=random.Random(9); P=[(r.randint(60,580),r.randint(60,420)) for _ in range(26)]
        for a in P:
            for b in sorted(P,key=lambda z:math.hypot(z[0]-a[0],z[1]-a[1]))[1:4]: d.line([a,b],fill='#24506a',width=2)
        for x,y in P: s=r.choice((4,6,9)); d.ellipse([x-s,y-s,x+s,y+s],fill=c)
    def codigo(d,c):
        r=random.Random(4); y=36
        while y<440:
            x=40+r.choice((0,28,56,56,84))
            for _ in range(r.randint(1,4)): w=r.randint(30,130); d.rectangle([x,y,x+w,y+9],fill=r.choice([c,'#d9a24a','#5e8fb0','#8f8f86'])); x+=w+12
            y+=24
    def relogio(d,c):
        d.text((320,200),'17:42',font=fonte(150,True),fill=c,anchor='mm'); d.text((320,330),'dom  27',font=FG,fill=c,anchor='mm')
    def sol(d,c):
        for k in range(24): a=k*math.tau/24; L=170 if k%2 else 200; d.line([(320+110*math.cos(a),240+110*math.sin(a)),(320+L*math.cos(a),240+L*math.sin(a))],fill=c,width=5)
        d.ellipse([235,155,405,325],outline=c,width=7)
    for n,c,f in (('term','#ffb454',term),('onda','#58f0a0',onda),('barras','#ffb454',barras),('rede','#8fd0ff',rede),('codigo','#c9d6cf',codigo),('relogio','#ff8a4a',relogio),('sol','#ffcf7a',sol)): crt(n,c,f)
def caderno():
    W,H=1500,1050; i=Image.new('RGB',(W,H),'#e6dcc0'); d=ImageDraw.Draw(i)
    for y in range(90,1010,34): d.line([(40,y),(W-40,y)],fill='#c3bda6',width=2)
    c='#28324a'; r=random.Random(2)
    for lado in (70,820):
        y=100
        while y<960:
            if r.random()<.17: treme(d,[(lado+60,y+150),(lado+60,y+10),(lado+60,y+150),(lado+420,y+150)],c,6); treme(d,[(lado+70+k*17,y+140-110*math.exp(-((k-10)/4)**2/2)) for k in range(21)],'#a4442e',6); y+=188; continue
            x=lado; f=lado+r.randint(330,590)
            while x<f: w=r.randint(18,74); treme(d,[(x+k*7,y+18+r.uniform(-9,7)) for k in range(max(2,w//7))],c,5); x+=w+17
            y+=34
    d.rectangle([W//2-9,0,W//2+9,H],fill='#a99f85'); i.save('tex/caderno.png')
def tapete():
    W,H=1536,1024; y,x=np.mgrid[0:H,0:W]; b=np.minimum(np.minimum(x,W-1-x),np.minimum(y,H-1-y)); u=np.abs(((x-W/2)%128)-64); v=np.abs(((y-H/2)%128)-64); los=u+v; cx=np.abs(x-W/2)/W*2; cy=np.abs(y-H/2)/H*2
    a=np.zeros((H,W,3)); P=[np.array([int(c[i:i+2],16) for i in (1,3,5)]) for c in ('#6b1f1c','#1d2a3f','#b28a4c','#c9b48a','#3c1613')]
    a[:]=P[0]; a[(los<20)]=P[2]; a[(los>=20)&(los<30)]=P[4]; a[(los>54)&(los<64)]=P[1]; med=(cx*1.05+cy*.8); a[med<.62]=P[1]; a[(med<.62)&(los<26)]=P[3]; a[(med<.62)&(np.abs(med-.58)<.02)]=P[2]; a[(med<.3)]=P[0]; a[(med<.3)&(los<22)]=P[2]
    fx=(b<150)&(b>30); a[fx]=P[1]; m=((x//32+y//32)%2==0)&(b>66)&(b<114); a[m]=P[0]; k=((x%96-48)**2+(y%96-48)**2<330)&(b>50)&(b<130); a[k]=P[3]
    for l in (30,44,136,150): a[np.abs(b-l)<4]=P[2]
    a[b<22]=P[3]; n=np.random.default_rng(1); a*=(.78+.3*n.random((H,W)))[...,None]; g=np.asarray(Image.fromarray((n.random((12,18))*255).astype('uint8')).resize((W,H),3))/255; a=a*(.72+.4*g)[...,None]
    Image.fromarray(a.clip(0,255).astype('uint8')).filter(ImageFilter.GaussianBlur(.7)).save('tex/tapete.png')
if __name__=='__main__': lousa(); telas(); caderno(); tapete()
