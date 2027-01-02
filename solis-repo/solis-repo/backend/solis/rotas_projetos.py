"""As rotas da aba Projetos: o código de cada um (codigo.py), as entregas (entregas.py), o GitHub (github.py) e o que espera ele."""
from __future__ import annotations

import asyncio
import time
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel

from . import agentes, aprovacoes, banco, cerebros, codigo, entregas, github, historico, modelos_projeto, previa, retrato

rotas = APIRouter()


def _erro(e: Exception, codigo_http: int = 400) -> JSONResponse:
    m = str(e)
    return JSONResponse({'erro': 'nao_deu', 'motivo': m[:1].upper() + m[1:] + ('' if m.endswith(('.', '?', '!')) else '.')}, status_code=codigo_http)


def _sem_projeto() -> JSONResponse:
    return JSONResponse({'erro': 'projeto_inexistente'}, status_code=404)


# — O projeto e o código dele ———————————————————————————————————————————————————————————————————————
def _conta(todas: list[dict]) -> dict:
    return {'andando': sum(e['estado'] in entregas.VIVAS for e in todas), 'rever': sum(e['estado'] == 'revisao' for e in todas),
            'paradas': sum(e['estado'] == 'parada' for e in todas), 'propostas': sum(e['estado'] == 'proposta' for e in todas),
            'prontas': sum(e['estado'] == 'pronta' for e in todas)}


def pra_tela(e: dict) -> dict:
    """Uma entrega na lista: o que ela é, como está e por quê."""
    agora = e['estado'] == 'fila' and [{'id': x['id'], 'titulo': x['titulo'], 'estado': x['estado']} for x in entregas.espera_por(e)] or []
    quem = banco.agente(e['agente']) if e['agente'] else None
    o = banco.ordem_da_entrega(e['id'])
    return {**{k: e[k] for k in ('id', 'projeto', 'titulo', 'pedido', 'pronta_quando', 'estado', 'motivo', 'volta', 'cerebro', 'modelo', 'so_ele', 'corrida',
                                 'conversa', 'feita_por', 'conferida', 'commit_final', 'tentativas', 'criada', 'atualizada', 'depende')},
            'agente': {'id': quem['id'], 'nome': quem['nome']} if quem else None, 'fase': entregas.fase(e['id']) if e['estado'] == 'fazendo' else '',
            'espera_por': agora, 'ordem': {'agendada': o['agendada'], 'nome': o['nome'], 'fim': o['fim']} if o else None}


class Zero(BaseModel):
    nome: str
    objetivo: str = ''
    modelo: str = ''


class Repo(BaseModel):
    repo: str
    projeto: int | None = None


class Combinado(BaseModel):
    objetivo: str = ''
    preparar: str = ''
    conferir: str = ''


class Mandar(BaseModel):
    mesmo_assim: bool = False
    nome: str = ''


@rotas.get('/projetos/resumo')
async def resumo_dos_projetos():
    """Todos os projetos com quantas entregas andam, esperam ele ou terminaram."""
    por: dict[int, list[dict]] = {}
    for e in banco.entregas():
        por.setdefault(e['projeto'], []).append(e)
    return {'projetos': [{**p, 'entregas': _conta(por.get(p['id'], [])), 'objetivo': banco.combinado(p['id'])['objetivo']} for p in banco.projetos()]}


@rotas.get('/projetos/modelos')
async def ver_modelos():
    return {'modelos': modelos_projeto.lista()}


@rotas.post('/projetos/do-zero')
async def projeto_do_zero(corpo: Zero):
    try:
        return await asyncio.to_thread(modelos_projeto.comecar, corpo.nome, corpo.objetivo, corpo.modelo)
    except codigo.NaoDeu as e:
        return _erro(e)


@rotas.post('/projetos/do-github')
async def projeto_do_github(corpo: Repo):
    projeto = banco.projeto(corpo.projeto) if corpo.projeto else None
    if corpo.projeto and not projeto:
        return _sem_projeto()
    try:
        return await codigo.do_github(corpo.repo, projeto)
    except codigo.NaoDeu as e:
        return _erro(e)


@rotas.get('/projetos/{projeto}/codigo')
async def ver_codigo(projeto: int):
    p = banco.projeto(projeto)
    if not p:
        return _sem_projeto()
    return {**await asyncio.to_thread(codigo.estado, p), 'combinado': banco.combinado(projeto), 'licoes': banco.licoes('projeto', projeto), 'previa': await asyncio.to_thread(previa.endereco, f'p{projeto}')}


@rotas.put('/projetos/{projeto}/combinado')
async def guardar_combinado(projeto: int, corpo: Combinado):
    if not banco.projeto(projeto):
        return _sem_projeto()
    return banco.guardar_combinado(projeto, corpo.objetivo.strip()[:4000], ' '.join(corpo.preparar.split())[:400], ' '.join(corpo.conferir.split())[:400])


@rotas.delete('/projetos/{projeto}/licoes/{licao}')
async def tirar_licao(projeto: int, licao: int):
    return {'ok': banco.tirar_licao('projeto', projeto, licao)}


@rotas.get('/projetos/{projeto}/pasta')
async def ver_pasta(projeto: int, pasta: str = '', busca: str = ''):
    p = banco.projeto(projeto)
    try:
        return await asyncio.to_thread(codigo.arquivos, p, pasta, busca) if p else _sem_projeto()
    except codigo.NaoDeu as e:
        return _erro(e)


@rotas.get('/projetos/{projeto}/pasta/arquivo')
async def ver_arquivo(projeto: int, caminho: str):
    p = banco.projeto(projeto)
    try:
        return await asyncio.to_thread(codigo.ler, p, caminho) if p else _sem_projeto()
    except codigo.NaoDeu as e:
        return _erro(e)


async def _no_codigo(projeto: int, acao) -> dict | JSONResponse:
    p = banco.projeto(projeto)
    if not p:
        return _sem_projeto()
    try:
        r = await acao(p)
    except codigo.NaoDeu as e:
        return _erro(e)
    if isinstance(r, dict) and 'guardiao' in r:
        return JSONResponse({'erro': 'guardiao', 'motivo': 'O Guardião achou algo grave.', 'guardiao': r['guardiao']}, status_code=409)
    return {**(r or {}), 'codigo': await asyncio.to_thread(codigo.estado, banco.projeto(projeto))}


@rotas.post('/projetos/{projeto}/ligar-git')
async def ligar_git(projeto: int):
    return await _no_codigo(projeto, lambda p: asyncio.to_thread(codigo.ligar_git, p))


@rotas.post('/projetos/{projeto}/mandar')
async def mandar(projeto: int, corpo: Mandar):
    return await _no_codigo(projeto, lambda p: codigo.mandar(p, corpo.mesmo_assim))


@rotas.post('/projetos/{projeto}/trazer')
async def trazer(projeto: int):
    return await _no_codigo(projeto, codigo.trazer)


@rotas.post('/projetos/{projeto}/no-github')
async def por_no_github(projeto: int, corpo: Mandar):
    return await _no_codigo(projeto, lambda p: codigo.por_no_github(p, corpo.nome, corpo.mesmo_assim))


@rotas.get('/projetos/{projeto}/conversas')
async def conversas_do_projeto(projeto: int):
    dele = set(banco.conversas_do_projeto(projeto))
    return {'conversas': [c for c in banco.conversas(limite=2000) if c['id'] in dele][:30]}


@rotas.post('/projetos/{projeto}/conversas')
async def conversa_no_projeto(projeto: int):
    """Uma conversa nova que já nasce no projeto."""
    if not banco.projeto(projeto):
        return _sem_projeto()
    id_ = banco.nova_conversa()
    banco.guardar_projeto(id_, None, 'pedir', projeto)
    return {'id': id_}


@rotas.get('/previa/{alvo}/{assinatura}/{caminho:path}', include_in_schema=False)
async def ver_previa(alvo: str, assinatura: str, caminho: str = ''):
    if not previa.confere(alvo, assinatura) or not (r := await asyncio.to_thread(previa.arquivo, alvo, caminho)):
        return Response('Não achei.', status_code=404, media_type='text/plain', headers=previa.CABECALHOS)
    return Response(r[0], media_type=r[1], headers=previa.CABECALHOS)


# — As entregas —————————————————————————————————————————————————————————————————————————————————————
class NovaEntrega(BaseModel):
    projeto: int
    pedido: str
    titulo: str = ''
    pronta_quando: str = ''
    agente: int | None = None
    cerebro: str | None = None
    modelo: str | None = None
    so_ele: bool = False
    depende: list[int] = []
    # Dois ou mais cérebros fazem a mesma coisa, e ele fica com a melhor.
    corrida: list[str] = []
    ja: bool = True


class MudaEntrega(BaseModel):
    titulo: str | None = None
    pedido: str | None = None
    pronta_quando: str | None = None
    agente: int | None = None
    cerebro: str | None = None
    modelo: str | None = None
    so_ele: bool | None = None
    depende: list[int] | None = None


class Comentario(BaseModel):
    arquivo: str
    linha: int | None = None
    # O que ele apontou na página, no lugar da linha: '<button> "Comprar" (main > button)'.
    elemento: str = ''
    texto: str


class Devolver(BaseModel):
    texto: str = ''
    comentarios: list[Comentario] = []


class Descartar(BaseModel):
    # Por que não serviu: fica guardado, e a próxima parecida recebe (historico.py).
    motivo: str = ''


class Pergunta(BaseModel):
    pergunta: str


class Planejar(BaseModel):
    pedido: str


@rotas.get('/entregas')
async def listar_entregas(projeto: int | None = None):
    return {'entregas': [pra_tela(e) for e in banco.entregas(projeto)], 'ao_mesmo_tempo': entregas.ao_mesmo_tempo()}


@rotas.post('/entregas')
async def nova_entrega(corpo: NovaEntrega):
    if not banco.projeto(corpo.projeto):
        return _sem_projeto()
    try:
        feitas = entregas.criar(corpo.projeto, corpo.pedido, corpo.titulo, corpo.pronta_quando, agente=corpo.agente, cerebro=corpo.cerebro, modelo=corpo.modelo,
                                so_ele=corpo.so_ele, depende=corpo.depende, corrida=corpo.corrida, estado='fila' if corpo.ja else 'proposta')
    except entregas.NaoDeu as e:
        return _erro(e)
    return {'entregas': [pra_tela(e) for e in feitas]}


@rotas.get('/entregas/{id_}')
async def ver_entrega(id_: int):
    """A entrega com os arquivos que mudaram. O diff de cada um vem à parte."""
    e = banco.entrega(id_)
    if not e:
        return JSONResponse({'erro': 'entrega_inexistente'}, status_code=404)
    try:
        arquivos = await asyncio.to_thread(entregas.mudancas, e)
    except Exception:  # noqa: BLE001 — a cópia pode estar sendo criada ou apagada agora
        arquivos = []
    return {**pra_tela(e), 'arquivos': arquivos, 'previa': await asyncio.to_thread(previa.endereco, f'e{id_}'), 'fotos': retrato.quais(id_),
            'parecidas': historico.pra_tela(e), 'esforco': banco.esforco_da_conversa(e['conversa']) if e['conversa'] else None}


@rotas.get('/entregas/{id_}/foto/{qual}')
async def foto_da_entrega(id_: int, qual: Literal['antes', 'depois']):
    """O print da página antes ou depois dela (retrato.py)."""
    if not (p := retrato.caminho(id_, qual)).is_file():
        return JSONResponse({'erro': 'sem_foto'}, status_code=404)
    return Response(await asyncio.to_thread(p.read_bytes), media_type='image/png', headers={'Cache-Control': 'no-store'})


@rotas.get('/entregas/{id_}/diff')
async def diff_da_entrega(id_: int, arquivo: str):
    from .git import GitFalhou
    e = banco.entrega(id_)
    if not e:
        return JSONResponse({'erro': 'entrega_inexistente'}, status_code=404)
    try:
        return {'diff': await asyncio.to_thread(entregas.diff, e, arquivo, 200_000)}
    except (GitFalhou, entregas.NaoDeu) as erro:
        return _erro(erro)


@rotas.put('/entregas/{id_}')
async def mudar_entrega(id_: int, corpo: MudaEntrega):
    e = banco.entrega(id_)
    if not e:
        return JSONResponse({'erro': 'entrega_inexistente'}, status_code=404)
    if e['estado'] in ('fazendo', *entregas.FECHADAS):
        return _erro(entregas.NaoDeu('ela está andando: pare antes de mudar' if e['estado'] == 'fazendo' else 'ela já está fechada'))
    novo = corpo.model_dump(exclude_unset=True)
    if 'pedido' in novo and not (novo['pedido'] or '').strip():
        return _erro(entregas.NaoDeu('faltou o pedido'))
    if novo.get('cerebro') and novo['cerebro'] not in cerebros.NOMES:
        return _erro(entregas.NaoDeu('não conheço esse cérebro'))
    if novo.get('agente') is not None and not banco.agente(novo['agente']):
        return _erro(entregas.NaoDeu('o agente não existe'))
    if 'depende' in novo:
        # Só as criadas antes: assim nunca há volta.
        novo['depende'] = [d for d in novo['depende'] or [] if d < id_ and (x := banco.entrega(d)) and x['projeto'] == e['projeto']]
    for k, maximo in (('titulo', entregas.TITULO_MAX), ('pedido', entregas.PEDIDO_MAX), ('pronta_quando', entregas.PRONTA_MAX)):
        if k in novo:
            novo[k] = (novo[k] or '').strip()[:maximo]
    if not novo.get('titulo', 'x'):
        novo['titulo'] = entregas._titulo_de(novo.get('pedido') or e['pedido'])
    return pra_tela(banco.mudar_entrega(id_, **novo))


async def _na_entrega(id_: int, acao) -> dict | JSONResponse:
    if not banco.entrega(id_):
        return JSONResponse({'erro': 'entrega_inexistente'}, status_code=404)
    try:
        r = acao()
        return pra_tela(await r if asyncio.iscoroutine(r) else r)
    except entregas.NaoDeu as e:
        return _erro(e, 409)


@rotas.post('/entregas/{id_}/comecar')
async def comecar(id_: int):
    return await _na_entrega(id_, lambda: entregas.comecar(id_))


@rotas.post('/entregas/{id_}/parar')
async def parar(id_: int):
    return await _na_entrega(id_, lambda: entregas.parar(id_))


@rotas.post('/entregas/{id_}/devolver')
async def devolver(id_: int, corpo: Devolver):
    return await _na_entrega(id_, lambda: entregas.devolver(id_, corpo.texto, [c.model_dump() for c in corpo.comentarios]))


@rotas.post('/entregas/{id_}/desfazer')
async def desfazer(id_: int):
    return await _na_entrega(id_, lambda: entregas.desfazer(id_))


@rotas.post('/entregas/{id_}/recado')
async def recado(id_: int, corpo: Devolver):
    return await _na_entrega(id_, lambda: entregas.recado(id_, corpo.texto))


@rotas.post('/entregas/{id_}/aceitar')
async def aceitar(id_: int):
    return await _na_entrega(id_, lambda: entregas.aceitar(id_))


@rotas.post('/entregas/{id_}/descartar')
async def descartar(id_: int, corpo: Descartar | None = None):
    return await _na_entrega(id_, lambda: entregas.descartar(id_, ' '.join((corpo.motivo if corpo else '').split())[:300]))


@rotas.post('/entregas/{id_}/pergunta')
async def perguntar(id_: int, corpo: Pergunta):
    """"Por que você fez assim?", a uma entrega de agora ou de meses atrás. Não muda nada nela."""
    if not banco.entrega(id_):
        return JSONResponse({'erro': 'entrega_inexistente'}, status_code=404)
    try:
        return await historico.perguntar(id_, corpo.pergunta)
    except entregas.NaoDeu as e:
        return _erro(e, 409)


@rotas.post('/projetos/{projeto}/planejar')
async def planejar(projeto: int, corpo: Planejar):
    """Uma IA divide o objetivo em entregas. Nada começa até ele mandar."""
    try:
        return {'entregas': [pra_tela(e) for e in await entregas.planejar(projeto, corpo.pedido)]}
    except entregas.NaoDeu as e:
        return _erro(e)


class Ritmo(BaseModel):
    ao_mesmo_tempo: int


@rotas.put('/entregas-ritmo')
async def ritmo(corpo: Ritmo):
    banco.guardar_ajuste('entregas_ao_mesmo_tempo', max(1, min(6, corpo.ao_mesmo_tempo)))
    return {'ao_mesmo_tempo': entregas.ao_mesmo_tempo()}


# — O que espera ele, de todos os lugares ——————————————————————————————————————————————————————————————
def o_que_espera() -> list[dict]:
    """Cartões abertos, entregas pra rever ou paradas, propostas, e a Arena sem voto. O mais urgente primeiro: o que segura um trabalho."""
    fora: list[dict] = []
    nomes = {p['id']: p['nome'] for p in banco.projetos()}
    for id_, c in list(aprovacoes._abertos.items()):
        conversa = c.get('conversa')
        privada = conversa is not None and banco.tem_privada(conversa)
        vez = banco.vez_da_conversa(conversa) if conversa is not None else None
        quem = agentes.rotulo(banco.agente(vez['agente'])) if vez and banco.agente(vez['agente']) else None
        fora.append({'tipo': 'cartao', 'id': id_, 'conversa': conversa, 'titulo': 'Um pedido numa conversa privada' if privada else c.get('resumo') or 'O Solis pede o seu ok',
                     'quem': quem, 'desde': c['desde'], **({} if privada else {'detalhe': str(c.get('alvo') or '')[:300]})})
    propostas: dict[int, list[dict]] = {}
    for e in banco.entregas(estados=('revisao', 'parada', 'proposta')):
        if e['estado'] == 'proposta':
            propostas.setdefault(e['projeto'], []).append(e)
            continue
        if e['estado'] == 'parada' and e['motivo'] == 'você parou':
            continue
        c = e['conferida'] or {}
        fora.append({'tipo': e['estado'], 'id': e['id'], 'projeto': e['projeto'], 'titulo': e['titulo'], 'quem': nomes.get(e['projeto']), 'quando': e['atualizada'],
                     'detalhe': e['motivo'] if e['estado'] == 'parada' else c.get('resumo') or '', 'pronta': bool(c.get('pronta'))})
    for projeto, lista in propostas.items():
        fora.append({'tipo': 'proposta', 'id': projeto, 'projeto': projeto, 'titulo': lista[0]['titulo'] if len(lista) == 1 else f'{len(lista)} entregas propostas',
                     'quem': nomes.get(projeto), 'quando': lista[-1]['criada'], 'detalhe': '' if len(lista) == 1 else '; '.join(e['titulo'] for e in lista[:4])})
    for m in banco.mesas('arena', 20):
        if m['estado'] == 'feito' and 'voto' not in m['dados']:
            fora.append({'tipo': 'arena', 'id': m['id'], 'titulo': ' '.join(m['pedido'].split())[:120], 'quem': 'Arena', 'quando': m['criada'], 'detalhe': ''})
    return fora


@rotas.get('/precisa-de-voce')
async def precisa_de_voce():
    return {'itens': o_que_espera(), 'agora': time.time()}


# — O GitHub ————————————————————————————————————————————————————————————————————————————————————————
class Token(BaseModel):
    token: str


class Copia(BaseModel):
    repo: str
    senha: str = ''


async def _no_github(acao) -> dict | JSONResponse:
    try:
        return await acao or github.pra_tela()
    except github.NaoDeu as e:
        return _erro(e)


@rotas.get('/github')
async def ver_github():
    return github.pra_tela()


@rotas.put('/github')
async def ligar_github(corpo: Token):
    async def faz():
        await github.ligar(corpo.token)
    return await _no_github(faz())


@rotas.delete('/github')
async def desligar_github():
    github.desligar()
    return github.pra_tela()


@rotas.get('/github/repositorios')
async def repositorios():
    async def faz():
        return {'repositorios': await github.repositorios()}
    return await _no_github(faz())


@rotas.put('/github/copia')
async def ligar_copia(corpo: Copia):
    """Liga a segunda cópia e já manda a primeira: se algo está errado, ele sabe agora."""
    async def faz():
        antes = github.copia()
        await github.ligar_copia(corpo.repo, corpo.senha)
        try:
            await github.mandar_copia()
        except github.NaoDeu:
            banco.guardar_ajuste(github.COPIA, antes) if antes else github.desligar_copia()
            raise
    return await _no_github(faz())


@rotas.post('/github/copia')
async def copiar_agora():
    async def faz():
        await github.mandar_copia()
    return await _no_github(faz())


@rotas.delete('/github/copia')
async def desligar_copia():
    github.desligar_copia()
    return github.pra_tela()


@rotas.post('/github/copia/buscar')
async def buscar_copia(corpo: Copia):
    """Baixa a cópia mais nova de lá pra este PC, pra "Restaurar" usar."""
    async def faz():
        return await github.buscar_copia(corpo.repo, corpo.senha)
    return await _no_github(faz())
