import json,os,html
from PIL import Image,ImageFilter,ImageChops
import numpy as np
E=[('maquete','Maquete','Dia claro, madeira e móveis de brinquedo caro. Lê-se tudo de relance: quem está na mesa, quem anda, quem espera.','Cada sala tem o seu ofício: telescópio na pesquisa, servidores no desenvolvimento, bancada na conferência.','Luz calculada uma vez no Blender e guardada em textura. O navegador só mostra. Já funciona aqui embaixo.'),
('noite','Noite','O mesmo prédio depois do expediente. Cada sala acende na cor do agente, e o Solis é a luz do centro.','Funciona como painel: sala acesa é trabalho em andamento, sala apagada é agente parado.','Um segundo jogo de luz sobre o mesmo prédio. A passagem do dia pra noite é uma mistura entre os dois.'),
('orbita','Órbita','Uma estação com uma cápsula por agente, ligada ao núcleo, com o sol nascendo atrás do planeta.','É a que mais conversa com o tema espacial e com o horizonte do Solis. Agente novo é uma cápsula nova.','Cápsulas com luz pronta. O planeta vira uma imagem de fundo, e o vidro e o brilho são feitos na hora.'),
('fabrica','Fábrica','A “fábrica do Solis” ao pé da letra: o pedido entra pelo funil, passa de mão em mão na esteira e sai no caminhão.','É a única que mostra o trabalho, e não só quem trabalha. Cada pacote é uma parte real da missão.','Luz pronta no cenário. Pacotes, braços e engrenagens se movem só quando há tarefa andando.'),
('cobertura','Cobertura','Você dentro do escritório, na altura dos olhos, com a cidade no fim da tarde.','O mais cinematográfico. Serve melhor como tela de abertura ou de descanso do que como painel.','O mais pesado: piso que reflete e luz mudando pedem cálculo na hora. Com câmera parada, a luz pronta resolve.'),
('porcelana','Porcelana','Tudo branco, e só quem está trabalhando ganha cor. Aqui: Manager, Atlas e Nexus na ativa, Athena e Sentinel parados.','É a mais elegante como informação. A cor não enfeita, ela responde “quem está trabalhando?”.','O mesmo prédio com outra pintura. A cor entra por cima da luz pronta quando o estado muda.'),
('pixel','Pixel','O mesmo 3D desenhado pequeno, com contorno e poucas cores, como um jogo antigo.','Tem o charme dos escritórios em pixel art que já existem, mas com câmera que gira.','Um filtro sobre qualquer um dos outros. Dá pra ligar aqui embaixo.')]
TAB=[('Maquete','Luz pronta','Leve','Já anda nesta página'),('Noite','Luz pronta, segundo jogo','Leve','Já anda nesta página'),('Pixel','Filtro sobre a cena','Leve','Já anda nesta página'),('Porcelana','Luz pronta, com cor por estado','Leve','A troca de cor por agente'),('Fábrica','Luz pronta, com peças móveis','Médio','A esteira ligada a tarefas reais'),('Órbita','Luz pronta, com vidro e brilho na hora','Médio','O vidro e o planeta sem perder o efeito'),('Cobertura','Luz na hora, ou câmera parada','Pesado','Se a sua placa de vídeo dá conta')]
def brilho(i,k):
    a=np.asarray(i).astype(float)/255; l=a.max(-1,keepdims=True); q=Image.fromarray((np.clip((l-.72)/.28,0,1)*a*255).astype('uint8')); s=0
    for r,p in ((6,.5),(22,.4),(70,.45)): s=s+np.asarray(q.filter(ImageFilter.GaussianBlur(r*i.width/1920))).astype(float)/255*p
    return Image.fromarray((np.clip(1-(1-a)*(1-np.clip(s*k,0,1)),0,1)*255).astype('uint8'))
art,mini='',''
for n,nome,a,b,c in E:
    i=Image.open(f'out/{n}.png').convert('RGB'); 
    if n in('noite','orbita','cobertura'): i=brilho(i,{'noite':.95,'orbita':.8,'cobertura':.45}[n])
    i.save(f'site/img/{n}.webp',quality=90 if n!='pixel' else 95,lossless=n=='pixel'); i.resize((360,240),Image.LANCZOS if n!='pixel' else Image.BOX).save(f'site/img/{n}-p.webp',quality=84)
    f='#%02x%02x%02x'%tuple(np.median(np.asarray(i)[:, :6].reshape(-1,3),0).astype(int)); P=json.load(open(f'out/{n}.png.json')); L=[[k,x,1-y] for k,(x,y) in P.items() if .04<x<.96 and .03<y<.98]
    L.sort(key=lambda q:-q[2])
    for j,p in enumerate(L):
        for q in L[:j]:
            if abs(p[1]-q[1])<.16 and abs(p[2]-q[2])<.036: p[2]=q[2]-.04
    tags=''.join(f'<span class="tag" style="left:{x*100:.1f}%;top:{y*100:.1f}%">{html.escape(k)}</span>' for k,x,y in L)
    pr=' fetchpriority="high"' if n=='maquete' else ' loading="lazy"'; est=' style="image-rendering:pixelated"' if n=='pixel' else ''
    art+=f'<article><div class="palco" style="--f:{f}"><div class="foto"><img src="img/{n}.webp" width="1920" height="1280" alt="{html.escape(nome)}: {html.escape(a)}"{pr}{est}>{tags}</div></div><div class="band" style="padding-block:0"><div class="in ficha"><div><h2>{nome}</h2><p>{a}</p></div><div><h3>O que entrega</h3><p>{b}</p></div><div><h3>Como replicar</h3><p>{c}</p></div></div></div></article>'
    mini+=f'<button type="button" aria-pressed="{"true" if n=="maquete" else "false"}"><img src="img/{n}-p.webp" alt="">{nome}</button>'
A=['vivo/predio.glb','vivo/gente.glb']+[f'vivo/{x}-{m}.webp' for x in('fixo','fundo') for m in('dia','noite')]+[f'vivo/{x}.webp' for x in('codigo','terminal','grafico','web','doc','ok','missoes','quadro','arte1')]
arq=[[x,os.path.getsize('site/'+x)] for x in A]; mb=sum(x[1] for x in arq)/1048576
s=open('pagina.html').read()
for k,v in {'__ARTIGOS__':art,'__MINIS__':mini,'__ARQ__':json.dumps(arq),'__MB__':f'{mb:.0f}','__TABELA__':''.join('<tr><th>'+'</th><td>'.join(t[:2])+''.join(f'</td><td>{x}' for x in t[2:])+'</td></tr>' for t in TAB)}.items(): s=s.replace(k,v)
open('site/index.html','w').write(s); print(round(mb,1),'MB ao vivo')
