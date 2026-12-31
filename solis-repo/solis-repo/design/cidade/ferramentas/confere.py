"""A página contra os quadros aprovados, por número e lado a lado.
   python confere.py folha.jpg quadro.jpg=pagina.png [quadro=pagina ...]
Pra cada par: quanto a página está mais clara (em pontos de exposição), a cor (vermelho e azul contra o verde), o contraste, o detalhe fino, e o pedaço da imagem que mais diverge.
O quadro tem grão e a página é menor, então as duas são reduzidas ao mesmo tamanho antes. LIMITES são PROVISÓRIOS, tirados da vila, que o Matheus aprovou (sol: luz -0,18, detalhe +0,44, pior pedaço -0,48; chuva: -0,10, +0,36, -0,76): acima deles a linha sai marcada, e quem decide é o olho na folha."""
import sys,numpy as np; from PIL import Image,ImageDraw
LIMITES={'luz':.35,'verm':.12,'azul':.12,'contr':.25,'det':.50,'canto':.90}; W,H=640,360; GX,GY=8,5
lin=lambda a:np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
def abre(f): im=Image.open(f).convert('RGB').resize((W,H),Image.LANCZOS); return im,lin(np.asarray(im,np.float32)/255)
def mede(a):
    y=a@np.array([.2126,.7152,.0722],np.float32); l=np.log2(y+.004); g=np.hypot(np.diff(l,axis=0)[:,:-1],np.diff(l,axis=1)[:-1]); m=a.reshape(-1,3).mean(0)
    return {'luz':float(l.mean()),'verm':float(np.log2(m[0]/m[1])),'azul':float(np.log2(m[2]/m[1])),'contr':float(l.std()),'det':float(np.log2(g.mean()+1e-6)),'bl':l[:H//GY*GY,:W//GX*GX].reshape(GY,H//GY,GX,W//GX).mean((1,3))}
def compara(q,p):
    a,b=mede(q),mede(p); d={k:b[k]-a[k] for k in('luz','verm','azul','contr','det')}; r=b['bl']-a['bl']; j,i=np.unravel_index(np.abs(r).argmax(),r.shape); d['canto']=float(r[j,i]); return d,(int(i),int(j)),r
if __name__=='__main__':
    sai,pares=sys.argv[1],[x.rsplit('=',1) for x in sys.argv[2:]]; F=Image.new('RGB',(W*2+12,(H+30)*len(pares)),(18,18,18)); D=ImageDraw.Draw(F); ruim=0
    print(f"{'par':26}"+''.join(f'{k:>8}' for k in LIMITES)+'  onde')
    for n,(q,p) in enumerate(pares):
        iq,q_=abre(q); ip,p_=abre(p); d,(i,j),r=compara(q_,p_); y=n*(H+30); F.paste(iq,(0,y+28)); F.paste(ip,(W+12,y+28)); fora=[k for k in LIMITES if abs(d[k])>LIMITES[k]]; ruim+=bool(fora); nome=q.split('/')[-1].split('.')[0]
        t=f'{nome:26}'+''.join(f"{d[k]:+7.2f}{'*' if k in fora else ' '}" for k in LIMITES)+f'  coluna {i+1} de {GX}, linha {j+1} de {GY}'; print(t); D.text((4,y+8),'quadro aprovado: '+nome,fill=(220,220,220)); D.text((W+16,y+8),'pagina   '+'  '.join(f'{k} {d[k]:+.2f}' for k in LIMITES),fill=(255,190,120) if fora else (150,220,150))
        for x0 in(0,W+12): D.rectangle((x0+i*W//GX,y+28+j*H//GY,x0+(i+1)*W//GX,y+28+(j+1)*H//GY),outline=(255,140,60) if 'canto' in fora else (90,90,90))
    F.save(sai,quality=90); print(f'{ruim} de {len(pares)} fora do limite; folha em {sai}')
