"""As imagens da casa: a página do caderno e as etiquetas dos assuntos. Nada pessoal aqui: a primeira página espera por ele."""
import os; os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)),'../galpao'))       # fontes e texturas ficam junto das do galpão
from PIL import Image,ImageDraw,ImageFont,ImageFilter; import random,math,os
F=lambda n,t:ImageFont.truetype(f'fontes/{n}.ttf',t); q=random.Random(4); os.makedirs('tex',exist_ok=True)
ASSUNTOS=['família','gente','trabalho','sono','medos','sonhos','hábitos','o que faz bem','conquistas','dias difíceis','música','lugares']
def papel(w,h,c=(233,221,194)):
    im=Image.new('RGB',(w,h),c); r=Image.effect_noise((w//3,h//3),26).resize((w,h),3).convert('L'); r2=Image.effect_noise((w//60,h//60),60).resize((w,h),3); im=Image.composite(im,Image.new('RGB',(w,h),tuple(int(x*.86) for x in c)),r.point(lambda v:min(255,int(150+v*.6)))); return Image.composite(im,Image.new('RGB',(w,h),tuple(int(x*.90) for x in c)),r2.point(lambda v:min(255,int(110+v*.9))))
def letra(d,x,y,t,f,cor=(38,34,48)):
    for c in t: d.text((x,y+q.uniform(-1.6,1.6)),c,font=f,fill=tuple(v+q.randrange(14) for v in cor)); x+=d.textlength(c,font=f)+q.uniform(-.4,.8)
W,H=1700,1200; im=papel(W,H); d=ImageDraw.Draw(im)
for p in (0,W//2):
    for k in range(17): y=170+k*58; d.line([(p+70,y),(p+W//2-70,y)],fill=(196,186,168),width=2)
letra(d,110,96,'o que eu aprendi sobre você',F('Caveat',66)); letra(d,110,240,'(a primeira página espera por nós)',F('Caveat',50),(96,84,78)); letra(d,W//2+110,96,'o que você corrigiu',F('Caveat',66))
s=Image.new('L',(W,H),0); ImageDraw.Draw(s).rectangle([W//2-50,0,W//2+50,H],fill=120); im=Image.composite(Image.new('RGB',(W,H),(120,100,76)),im,s.filter(ImageFilter.GaussianBlur(34))); im.save('tex/pagina.png')
for i,a in enumerate(ASSUNTOS):
    e=papel(420,120,(226,212,180)); d=ImageDraw.Draw(e); d.rectangle([7,7,412,112],outline=(120,92,58),width=3); f=F('Caveat',74 if len(a)<10 else 62); d.text(((420-d.textlength(a,font=f))/2,12 if len(a)<10 else 20),a,font=f,fill=(44,36,40)); e.save(f'tex/et_{i}.png')
