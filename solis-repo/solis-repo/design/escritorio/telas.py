from PIL import Image, ImageDraw, ImageFont, ImageFilter
import random, math, sys
F='/usr/share/fonts/opentype/inter/'; f=lambda n,t='Inter-Medium': ImageFont.truetype(F+t+'.otf',n); mono=lambda n: ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',n)
W,H=1024,594
def nova(c,w=W,h=H): i=Image.new('RGB',(w,h),c); return i,ImageDraw.Draw(i)
def codigo():
    i,d=nova('#0f1424'); d.rectangle((0,0,170,H),fill='#0b0f1c'); R=random.Random(4); C=['#ff9e64','#7aa2f7','#9ece6a','#bb9af7','#c0caf5','#565f89','#2ac3de']
    for k in range(15): d.rounded_rectangle((24+(k%3>0)*18,30+k*36,24+(k%3>0)*18+R.randint(50,100),42+k*36),6,fill='#3a4468')
    d.rounded_rectangle((170,190,W,220),0,fill='#1a2140')
    for k in range(19):
        x=235+R.choice([0,0,34,34,68,102]); d.rectangle((192,24+k*30,208,34+k*30),fill='#2b3355')
        for _ in range(R.randint(1,6)):
            w=R.randint(24,120); 
            if x+w>W-40: break
            d.rounded_rectangle((x,22+k*30,x+w,36+k*30),6,fill=R.choice(C)); x+=w+14
    i.save('tex/codigo.png')
def terminal():
    i,d=nova('#0a0d14'); R=random.Random(2); y=20
    for t,c in [('$ npm test','#e8ecf5'),('  1690 passed','#5ee0a0'),('  19 skipped','#8892a8'),('$ git push','#e8ecf5'),('  main -> main','#7aa2f7'),('$ build','#e8ecf5')]:
        d.text((26,y),t,font=mono(42),fill=c); y+=62
    for k in range(6): d.rounded_rectangle((26,y+20+k*28,26+R.randint(160,820),y+32+k*28),5,fill='#29324a')
    i.save('tex/terminal.png')
def grafico():
    i,d=nova('#f7f8fc'); d.text((40,28),'Pesquisa',font=f(40,'Inter-Bold'),fill='#1a2140'); R=random.Random(7)
    pts=[(40+k*60,420-120*math.sin(k/3)-k*9+R.randint(-18,18)) for k in range(11)]; d.polygon([(40,520)]+pts+[(640,520)],fill='#d7e4ff'); d.line(pts,fill='#3f7cf4',width=9,joint='curve')
    for p in pts[::2]: d.ellipse((p[0]-10,p[1]-10,p[0]+10,p[1]+10),fill='#3f7cf4')
    for k,h in enumerate([120,210,160,270,330]): d.rounded_rectangle((700+k*60,520-h,740+k*60,520),8,fill=['#f2b441','#3f7cf4','#2fbf8f','#9b6bff','#f26b5e'][k])
    for k in range(3): d.rounded_rectangle((700,110+k*30,700+[240,180,210][k],124+k*30),6,fill='#c9d0e0')
    i.save('tex/grafico.png')
def web():
    i,d=nova('#ffffff'); d.rectangle((0,0,W,64),fill='#e9edf5'); d.rounded_rectangle((120,14,800,50),18,fill='#fff')
    for k,c in enumerate(['#f26b5e','#f2b441','#2fbf8f']): d.ellipse((24+k*28,24,42+k*28,42),fill=c)
    d.rounded_rectangle((40,100,420,360),14,fill='#4c8df6'); d.ellipse((160,150,300,290),fill='#ffd479'); d.rounded_rectangle((460,104,930,140),8,fill='#22283a')
    for k in range(7): d.rounded_rectangle((460,170+k*30,[960,900,940,880,950,720,600][k],182+k*30),6,fill='#bcc4d6')
    for k in range(3): d.rounded_rectangle((40+k*320,400,330+k*320,560),14,fill=['#dfe9ff','#ffeccc','#dcf5ea'][k])
    i.save('tex/web.png')
def doc():
    i,d=nova('#dfe4ee'); d.rectangle((210,30,810,H),fill='#fff'); d.rounded_rectangle((260,80,620,110),6,fill='#1f2a44'); R=random.Random(3)
    for k in range(13):
        if k in (5,): d.rounded_rectangle((260,140+k*32,480,158+k*32),6,fill='#2fbf8f'); continue
        d.rounded_rectangle((260,144+k*32,R.randint(600,760),156+k*32),5,fill='#b9c2d3')
    i.save('tex/doc.png')
def ok():
    i,d=nova('#101a1c'); 
    for k in range(6):
        y=40+k*90; c='#f26b5e' if k==3 else '#3ddc97'; d.rounded_rectangle((50,y,110,y+60),14,fill=c)
        if k!=3: d.line([(64,y+32),(76,y+44),(98,y+18)],fill='#fff',width=8)
        else: d.line([(66,y+16),(94,y+44)],fill='#fff',width=8); d.line([(94,y+16),(66,y+44)],fill='#fff',width=8)
        d.rounded_rectangle((150,y+12,150+[620,480,700,560,520,660][k],y+30),8,fill='#4b6066'); d.rounded_rectangle((150,y+40,150+[300,380,260,420,310,280][k],y+50),5,fill='#2c3c40')
    i.save('tex/ok.png')
def missoes(nome='missoes',bg='#121833',cart='#1d2650',txt='#e9eeff'):
    i,d=nova(bg,1800,1000); d.text((60,44),'Missões de hoje',font=f(64,'Inter-Bold'),fill=txt); R=random.Random(5)
    for c,t in enumerate(['Na fila','Fazendo','Conferindo','Pronto']):
        x=60+c*428; d.text((x,160),t,font=f(36,'Inter-SemiBold'),fill='#8f9dcc')
        for k in range([3,3,2,4][c]):
            y=225+k*185; d.rounded_rectangle((x,y,x+390,y+160),22,fill=cart); cor=R.choice(['#f2b441','#4c8df6','#9b6bff','#2fbf8f','#f26b5e']); d.ellipse((x+24,y+24,x+72,y+72),fill=cor)
            d.rounded_rectangle((x+92,y+32,x+R.randint(240,350),y+48),8,fill='#a9b6e6'); d.rounded_rectangle((x+92,y+58,x+R.randint(180,300),y+68),5,fill='#56639a')
            d.rounded_rectangle((x+24,y+118,x+366,y+130),6,fill='#0f1530'); d.rounded_rectangle((x+24,y+118,x+24+[60,R.randint(120,260),300,342][c],y+130),6,fill=cor)
    i.save(f'tex/{nome}.png')
def quadros():
    # o sol do Solis no horizonte
    i=Image.new('RGB',(900,900)); 
    for y in range(900):
        t=y/900; a,b=((28,30,74),(242,130,80)) if t<.62 else ((40,38,90),(20,20,54)); k=t/.62 if t<.62 else (t-.62)/.38; ImageDraw.Draw(i).line((0,y,900,y),fill=tuple(int(p+(q-p)*k**1.4) for p,q in zip(a,b)))
    d=ImageDraw.Draw(i); d.pieslice((270,380,630,740),180,360,fill='#ffe2a6')
    for k in range(6): d.rounded_rectangle((450-180+k*24,580+k*34,450+180-k*24,588+k*34),4,fill='#ffc27a')
    i.save('tex/sol.png')
    i,d=nova('#f4efe4',700,900); 
    for c,b in [('#f2b441',(80,90,430,440)),('#4c8df6',(300,300,640,640)),('#f26b5e',(120,480,420,780))]: d.ellipse(b,fill=c)
    d.rectangle((330,560,600,800),fill='#1f2a44'); i.save('tex/arte1.png')
    i,d=nova('#1f3a4c',900,600); d.ellipse((560,90,730,260),fill='#f7d694'); d.polygon([(0,480),(260,190),(470,430),(640,250),(900,500),(900,600),(0,600)],fill='#2f6d78'); d.polygon([(0,540),(330,380),(620,520),(900,420),(900,600),(0,600)],fill='#153040'); i.save('tex/arte2.png')
    i,d=nova('#fbfbf9',1500,900); R=random.Random(9)
    def cx(x,y,t,c): d.rounded_rectangle((x,y,x+260,y+110),20,outline=c,width=7); d.text((x+130,y+55),t,font=f(40),fill=c,anchor='mm')
    cx(80,120,'pedido','#4c8df6'); cx(460,120,'Gerente','#c98a12'); cx(840,60,'Atlas','#4c8df6'); cx(840,230,'Nexus','#7a4be0'); cx(1180,140,'Sentinel','#e0483a')
    for a,b in [((340,175),(455,175)),((720,165),(835,120)),((720,190),(835,280)),((1100,115),(1175,180)),((1100,285),(1175,215))]: d.line([a,b],fill='#333c55',width=6); d.ellipse((b[0]-9,b[1]-9,b[0]+9,b[1]+9),fill='#333c55')
    for k in range(5): d.line([(90,440+k*60),(90+R.randint(260,560),436+k*60)],fill='#46506b',width=8)
    for k in range(6): x,y=800+(k%3)*210,440+(k//3)*210; d.rectangle((x,y,x+170,y+170),fill=['#ffe08a','#bfe3ff','#ffc9c2','#d5f5c8','#e4d4ff','#ffe08a'][k]); [d.line([(x+20,y+40+j*32),(x+R.randint(90,145),y+40+j*32)],fill='#55607a',width=6) for j in range(3)]
    i.save('tex/quadro.png')
    # mapa da pesquisa: pontos ligados
    i,d=nova('#0d1a33',1500,900); P=[(R.randint(80,1420),R.randint(80,820)) for _ in range(46)]
    for a in P:
        for b in sorted(P,key=lambda q:(q[0]-a[0])**2+(q[1]-a[1])**2)[1:4]: d.line([a,b],fill='#2d5fa8',width=4)
    for k,p in enumerate(P): r=R.choice([10,14,22,30]); d.ellipse((p[0]-r,p[1]-r,p[0]+r,p[1]+r),fill=['#7db4ff','#ffd479','#4c8df6'][k%3])
    i.save('tex/rede.png')
    # câmeras da conferência
    i,d=nova('#0b1416',1500,900)
    for k in range(6):
        x,y=30+(k%3)*490,30+(k//3)*430; d.rounded_rectangle((x,y,x+460,y+400),18,fill='#13282c'); 
        for j in range(6): d.rounded_rectangle((x+30,y+40+j*52,x+R.randint(150,420),y+62+j*52),9,fill='#2a5f5a' if j%3 else '#3ddc97')
        d.ellipse((x+400,y+350,x+430,y+380),fill='#f26b5e' if k==4 else '#3ddc97')
    i.save('tex/testes.png')
for g in (codigo,terminal,grafico,web,doc,ok,missoes,quadros): g()
