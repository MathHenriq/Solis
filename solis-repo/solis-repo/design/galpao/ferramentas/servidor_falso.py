"""O servidor de verdade do Solis com um cérebro de mentira: POST /teste/{passo} faz o Atlas andar pelas etapas de um pedido. Só pra teste."""
import asyncio,os,sys,tempfile
os.environ['SOLIS_BANCO']=os.path.join(tempfile.mkdtemp(),'solis.db'); sys.path.insert(0,sys.argv[1]); os.environ['SOLIS_GALPAO']=os.environ['SOLIS_CASA']=sys.argv[2]
from contextlib import asynccontextmanager
import uvicorn
from solis import agentes,banco,cerebros,main,olhos,roteador
@asynccontextmanager
async def nada(_a): yield
main.app.router.lifespan_context=nada; banco.usar(__import__('pathlib').Path(os.environ['SOLIS_BANCO'])); roteador._ordem=lambda:['groq']; cerebros.disponivel=lambda n:True
fila=asyncio.Queue()
async def responder(ordem,modelo,conversa,historico,memorias,trechos,resumo,mensagem,etapas,voz=False,notas='',agente=False):
    async def fluxo():
        etapas.marcar('cerebro',cerebro='groq'); n=0
        while True:
            p=await fila.get(); n+=1
            if p=='fim': break
            if p=='pesquisa': etapas.marcar('ferramenta',ferramenta='WebSearch',alvo='vozes em português',ok=True,id=str(n))
            if p=='escreve': etapas.marcar('ferramenta',ferramenta='Write',alvo='relatorio.md',ok=True,id=str(n))
            if p=='aprova': etapas.marcar('aprovacao',id='c',ferramenta='Write',resumo='salvar relatorio.md')
        etapas.marcar('aprovacao_resposta',id='c',permitido=True); yield 'Pronto.'
    return fluxo(),'groq'
roteador.responder=responder
async def nada2(*a,**k): return None
main._depois=nada2; tarefas=set()
@main.app.post('/teste/{passo}')
async def teste(passo:str):
    if passo=='comeca': t=asyncio.create_task(agentes.chamar({'agente':'Atlas','pedido':'Comparar duas vozes'},olhos.Contexto(conversa=None))); tarefas.add(t)
    else: await fila.put(passo)
    return {'ok':True}
@main.app.post('/teste/memoria')
async def guarda(corpo:dict): banco.adicionar_memoria(corpo['texto'],corpo['tema'],False,banco.nova_conversa(),privada=corpo.get('privada',False)); return {'ok':True}
r=main.app.router.routes; r[:0]=[r.pop(),r.pop()]; uvicorn.run(main.app,port=int(sys.argv[3]),log_level='error')
