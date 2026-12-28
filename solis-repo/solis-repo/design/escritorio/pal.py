import os; T=os.path.join(os.path.dirname(os.path.abspath(__file__)),'tex','')
def base():
    t=lambda n,e=1.6:{'c':'#000000','r':.25,'e':e,'img':T+n+'.png'}
    i=lambda n:{'c':'#ffffff','r':.6,'img':T+n+'.png'}
    return {
 'parede':{'c':'#efe6da','r':.8},'paredefora':{'c':'#d9cbb8','r':.8},'base':{'c':'#c9b8a2','r':.6},'topo':{'c':'#fffaf2','r':.6},
 'piso':{'c':'#c08a57','r':.38,'proc':'taco'},'pisoclaro':{'c':'#d8b48a','r':.4,'proc':'taco'},'concreto':{'c':'#b9b3aa','r':.45,'proc':'concreto'},
 'tapete':{'c':'#33506b','r':.95,'proc':'tapete'},'tapete2':{'c':'#c9713f','r':.95,'proc':'tapete'},'tapete3':{'c':'#3f6b5a','r':.95,'proc':'tapete'},'tapete4':{'c':'#e8ddcb','r':.95,'proc':'tapete'},'tapete5':{'c':'#5a4a80','r':.95,'proc':'tapete'},'tapete6':{'c':'#c9713f','r':.95,'proc':'tapete'},'tapetemouse':{'c':'#2a2f3d','r':.9},
 'madeira':{'c':'#b97a45','r':.42,'proc':'madeira'},'gaveta':{'c':'#f3ede4','r':.5},'metal':{'c':'#4a4d55','r':.32,'m':.9},'metalescuro':{'c':'#23262e','r':.4,'m':.8},'ouro':{'c':'#e8b04a','r':.22,'m':1},'preto':{'c':'#17191f','r':.42},
 'destaque':{'c':'#f29a38','r':.45},'ceramica':{'c':'#f7f4ee','r':.18,'coat':.6},'vaso':{'c':'#e9e2d6','r':.55},'terra':{'c':'#3a2a20','r':1},'folha':{'c':'#3f8f4f','r':.42,'sss':.1},'folha2':{'c':'#66ad55','r':.42,'sss':.1},'cesto':{'c':'#d8b27c','r':.8},'cafe':{'c':'#2b1408','r':.1},
 'tecladobase':{'c':'#e6e2da','r':.5},'tecla':{'c':'#fbf9f5','r':.45},'papel':{'c':'#fffdf8','r':.8},'estofado':{'c':'#3c4a63','r':.85,'sheen':.3},'sofa':{'c':'#d9764a','r':.85,'sheen':.4},'almofada':{'c':'#f4dfb8','r':.9,'sheen':.3},
 'livro1':'#c8483b','livro2':'#2f6ea8','livro3':'#e6b13d','livro4':'#3b7d62','livro5':'#ede3d0','livro6':'#5b4585',
 'vidro':{'c':'#dff1f2','r':.04,'proc':'vidro'},'lampada':{'c':'#ffd9a0','e':9},'led1':{'c':'#3dff9e','e':5},'led2':{'c':'#3da5ff','e':5},'led3':{'c':'#ffb03d','e':5},'racki':{'c':'#0c0e13','r':.5},
 'tela_codigo':t('codigo'),'tela_term':t('terminal'),'tela_graf':t('grafico',1.0),'tela_web':t('web',.9),'tela_doc':t('doc',.9),'tela_ok':t('ok',2),'tela_missoes':t('missoes',1.9),'tela_rede':t('rede',2),'tela_testes':t('testes',2),
 'quadro':i('quadro'),'sol':i('sol'),'arte1':i('arte1'),'arte2':i('arte2'),
 'olho':{'c':'#17130f','r':.12,'coat':.6},'brilho':{'c':'#ffffff','e':1.2},'bochecha':{'c':'#e8795f','r':.6,'a':.45},'tenis':{'c':'#f6f3ee','r':.5},'sola':{'c':'#d5cdc0','r':.7},
 'cor_manager':{'c':'#f0ab33','r':.8,'sheen':.35},'cor_atlas':{'c':'#3f82f2','r':.8,'sheen':.35},'cor_nexus':{'c':'#8f5cf5','r':.8,'sheen':.35},'cor_athena':{'c':'#26b586','r':.8,'sheen':.35},'cor_sentinel':{'c':'#ee5a4d','r':.8,'sheen':.35},
 'calca_manager':'#2c3242','calca_atlas':'#d9c7a5','calca_nexus':'#2b2f3a','calca_athena':'#e8dfcf','calca_sentinel':'#33456b',
 'cabelo_manager':{'c':'#1c1512','r':.45},'cabelo_atlas':{'c':'#a4562a','r':.5},'cabelo_nexus':{'c':'#231a1c','r':.42},'cabelo_athena':{'c':'#1b1210','r':.5},'cabelo_sentinel':{'c':'#d9a352','r':.5},
}
