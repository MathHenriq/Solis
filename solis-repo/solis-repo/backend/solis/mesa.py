"""A mesa: várias IAs no mesmo pedido (docs/AGENTES.md, 5; docs/IDEIAS.md; 28/12/2026).

**O Conselho** (pra decidir): cada uma propõe sozinha, sem ver as outras; depois lê as
propostas das outras sem saber de quem são, critica e revê a sua, em rodadas; no fim, uma
delas escreve a síntese. Para quando todas concordam ou no limite de rodadas. Concordar não
é autorização: quem escolhe é ele, e o que ele marcar vira o plano.

**A Arena** (pra medir): a mesma tarefa em 2 ou 3, lado a lado, com o tempo e os tokens. O
voto é às cegas: os nomes só aparecem depois. Sem isso ele votaria na marca, e o placar
mediria a fama de cada uma, não a resposta.

As IAs respondem só com texto, sem as ferramentas do Solis: aqui se compara o que cada uma
pensa, e uma proposta não pode mexer no PC. O que é privado não entra: a mesa é na nuvem.
"""
from __future__ import annotations

import asyncio
import json
import logging
import random
import re
import time
from typing import Callable

from . import avisos, banco, busca, cerebros, consumo, marcacao, ollama

log = logging.getLogger('solis.mesa')

LUGARES = 3           # quantas IAs na mesa
RODADAS_MAX = 2       # rodadas de crítica depois das propostas
PRAZO_S = 150         # de cada fala
PEDIDO_MAX = 8000
FALA_MAX = 12000      # o que uma lê da outra
LETRAS = 'ABC'
ESPERAS = 3           # quantas vezes uma IA espera o limite do minuto dela pra falar
VOTOS_PRO_PLACAR = 5  # com menos, a porcentagem engana

modelo_local: Callable[[], 'asyncio.Future[str]'] | None = None  # o main põe
_rodando: dict[int, asyncio.Task] = {}

SISTEMA = ('Você é uma das IAs de uma mesa que ajuda uma pessoa. Responda em português do Brasil, direto, sem elogios e sem dizer '
           'qual modelo você é. Diga o que é fato e o que é suposição sua; não invente fonte nem número.')
# Na Arena ele compara a resposta como ela sairia no dia a dia: com a regra da mesa, tudo vinha com "**Fato:**" na frente.
SISTEMA_ARENA = ('Você ajuda uma pessoa no dia a dia. Responda em português do Brasil, direto, sem elogios e sem dizer qual modelo você é. '
                 'Não invente fonte nem número.')
PROPOR = ('Proponha a sua resposta, sozinho: os outros da mesa ainda não falaram.\n'
          'Traga: a recomendação, o porquê, os riscos dela e o que faria você mudar de ideia. No máximo 400 palavras.')
CRITICAR = ('Estas são as propostas da mesa. A sua é a Proposta {minha}.\n\n{propostas}\n\n'
            'Aponte as falhas e as contradições das outras e o que elas têm de melhor que a sua. Depois reescreva a sua proposta com '
            'o que aprendeu. Não concorde por educação: se a sua continua melhor, defenda com argumento. No máximo 400 palavras.\n'
            'Termine com uma linha só: "VEREDITO: CONCORDO" (as propostas já recomendam a mesma coisa), "VEREDITO: EM PARTE" ou '
            '"VEREDITO: DISCORDO".')
SINTESE = ('Uma mesa de IAs discutiu o pedido abaixo. Escreva a síntese pra pessoa que vai decidir, sem esconder divergência.\n\n'
           'Pedido: {pedido}\n\n{propostas}\n\n'
           'Responda só com um JSON, sem texto em volta:\n'
           '{{"convergem": ["o que todas recomendam"], "ideias": [{{"de": "A", "texto": "ideia boa que só essa proposta trouxe"}}], '
           '"divergencias": ["onde discordam, e o argumento de cada lado"], "riscos": ["risco"], "recomendacao": "a recomendação final, '
           'em um parágrafo", "decisao_dele": "o que só a pessoa pode decidir, ou vazio"}}')
PLANO = ('Pedido: {pedido}\n\nDepois de ouvir várias propostas, a pessoa escolheu isto:\n{escolhas}\n\n'
         'Escreva o plano só com o que ela escolheu: os passos na ordem, o que fica pronto em cada um, e como saber que deu certo. '
         'Se duas escolhas brigam entre si, diga antes dos passos. No máximo 500 palavras.')


class Nao(Exception):
    """O motivo, dito pra ele."""


def lugares() -> list[dict]:
    """Quem pode sentar, na ordem dele: os ligados e no ar. O Codex responde de uma vez só, e serve."""
    return [{'nome': c, 'rotulo': cerebros.NOMES[c], 'online': c != 'local'}
            for c in _ordem() if c == 'local' or cerebros.disponivel(c)]


def cadeiras() -> list[dict]:
    """Quem pode sentar à mesa. Com uma IA online só, os modelos dela sentam separados ("groq|openai/gpt-oss-20b"): são modelos
    diferentes, com limites separados, e a mesa funciona com uma chave grátis (medido em 01/01/2027: só com a Groq, não abria)."""
    ha = lugares()
    online = [l for l in ha if l['online']]
    if len(online) != 1:
        return ha
    from . import apis
    c = online[0]['nome']
    modelos = apis.modelos_separados(c)[:LUGARES]
    if len(modelos) < 2:
        return ha
    return [{'nome': f'{c}|{m}', 'rotulo': rotulo(f'{c}|{m}'), 'online': True} for m in modelos] + [l for l in ha if not l['online']]


def rotulo(cadeira: str) -> str:
    """"Groq · gpt-oss-20b", ou só o nome da IA."""
    from . import apis
    nome, _, modelo = cadeira.partition('|')
    return cerebros.NOMES.get(nome, nome) + (f' · {apis.curto(nome, modelo)}' if modelo else '')


def _ordem() -> list[str]:
    from . import roteador  # aqui dentro: roteador → corpo → mesa
    return roteador._ordem()


def _escolher(pedidos: list[str] | None) -> list[str]:
    ha = [l['nome'] for l in cadeiras()]
    if pedidos:
        quais = [c for c in dict.fromkeys(pedidos) if c in ha][:LUGARES]
    else:
        # O local entra só pra completar a dupla: é o mais fraco e ocupa a placa.
        online = [c for c in ha if c != 'local']
        quais = online[:LUGARES] if len(online) >= 2 else ha[:LUGARES]
    if len(quais) < 2:
        raise Nao('A mesa precisa de pelo menos duas IAs no ar. Ligue mais uma em Configurações → Cérebros.')
    return quais


async def perguntar(nome: str, sistema: str, prompt: str, modelo: str | None = None) -> str:
    """Uma fala inteira de uma IA, sem ferramentas. `modelo`: só desta vez, no lugar do de sempre."""
    if nome == 'claude':
        fluxo = cerebros.claude_sem_ferramentas(sistema, prompt, **({'modelo': modelo} if modelo else {}))
    elif nome == 'codex':
        fluxo = cerebros.codex(sistema, prompt, **({'modelo': modelo} if modelo else {}))
    elif nome == 'local':
        modelo = modelo or (await modelo_local() if modelo_local else '')
        if not modelo:
            raise cerebros.CerebroFalhou('nenhum modelo local instalado')
        fluxo = await ollama.conversar(modelo, [{'papel': 'pessoa', 'texto': prompt}], projeto='\n\n' + sistema)
    else:
        from . import apis
        fluxo = apis.responder(nome, sistema, prompt, **({'qual': modelo} if modelo else {}))
    fluxo = marcacao.sem_marcacao(fluxo)
    try:
        async with asyncio.timeout(PRAZO_S):
            texto = ''.join([p async for p in fluxo]).strip()
    except TimeoutError as e:
        raise cerebros.CerebroFalhou(f'passou de {PRAZO_S} s') from e
    finally:
        fechar = getattr(fluxo, 'aclose', None)
        if fechar:
            await fechar()
    if not texto:
        raise cerebros.CerebroFalhou('não respondeu nada')
    return texto


async def _esperar_a_vez(nomes: list[str]) -> str | None:
    """Espera a primeira que está só no limite do minuto, e diz qual. None se nenhuma volta logo."""
    from . import roteador
    volta = roteador._volta_logo(nomes)
    if volta and (p := cerebros.pausa(volta)):
        await asyncio.sleep(max(0.0, p['ate'] - time.time()) + .2)
    return volta


async def _so_este(nome: str, modelo: str, respondeu: str | None) -> bool:
    """No limite do minuto, o serviço responde com outro modelo: aqui não vale, a mesa compara modelos. Espera o certo voltar e
    diz se dá pra tentar de novo."""
    from . import apis
    falta = apis._lotados.get((nome, modelo), 0) - time.time()
    if falta > apis.ESPERA_NO_MEIO_MAX:
        return False
    log.info('a mesa: pedi o %s e respondeu o %s', modelo, respondeu)
    await asyncio.sleep(max(falta, 1.0) + .2)
    return True


async def _fala(funcao: str, cadeira: str, prompt: str) -> dict:
    """{'texto' ou 'erro', 'segundos', 'entrada', 'saida', 'usd', 'modelo'}. Nunca levanta: quem falha não derruba a mesa."""
    contas: list[dict] = []
    r: dict = {}
    nome, _, modelo = cadeira.partition('|')
    with consumo.como(funcao, contar=contas):
        for vez in range(ESPERAS + 1):
            t0 = time.monotonic()
            try:
                r = {'texto': await perguntar(nome, SISTEMA_ARENA if funcao == 'arena' else SISTEMA, prompt, **({'modelo': modelo} if modelo else {}))}
                respondeu = contas[-1]['modelo'] if contas else None
                if not modelo or respondeu in (None, modelo):
                    break
                r = {'erro': 'o limite grátis deste modelo acabou'}
                if vez == ESPERAS or not await _so_este(nome, modelo, respondeu):
                    break
            except Exception as e:  # noqa: BLE001
                log.warning('a mesa: %s não falou (%s)', nome, e)
                r = {'erro': (str(e) or type(e).__name__)[:200]}
                # No limite do minuto ela espera e fala; antes saía da mesa no meio do debate. O tempo da fala não conta a espera.
                if vez == ESPERAS or not await _esperar_a_vez([nome]):
                    break

    def soma(campo):
        v = [c[campo] for c in contas if c[campo] is not None]
        return sum(v) if v else None
    return {**r, 'segundos': round(time.monotonic() - t0, 1), 'entrada': soma('entrada'), 'saida': soma('saida'), 'usd': soma('usd'),
            'modelo': next((c['modelo'] for c in contas if c['modelo']), None)}


def _propostas(falas: list[dict]) -> str:
    return '\n\n'.join(f'--- Proposta {f["letra"]} ---\n{f["texto"][:FALA_MAX]}' for f in falas)


_VEREDITO = re.compile(r'\n?[*_ ]*VEREDITO[*_ ]*:\s*[*_ ]*(CONCORDO|EM PARTE|DISCORDO)[*_. ]*\s*$', re.I)


def _separar(texto: str) -> tuple[str, str]:
    m = _VEREDITO.search(texto)
    return (texto[:m.start()].strip(), m.group(1).lower()) if m else (texto, 'em parte')


async def alguem(funcao: str, sistema: str, prompt: str | Callable[[str], str]) -> tuple[str, str]:
    """(a resposta, quem respondeu): a primeira IA da ordem dele que conseguir. Nao se nenhuma.
    `prompt` pode ser uma conta que recebe o nome da IA: numa cabe mais texto que noutra."""
    with consumo.como(funcao):
        fila = [l['nome'] for l in lugares()]
        esperas, todas = 0, _ordem()
        while fila or (esperas < ESPERAS and (volta := await _esperar_a_vez(todas))):
            if not fila:
                fila, esperas = [volta], esperas + 1
            nome = fila.pop(0)
            try:
                return await perguntar(nome, sistema, prompt(nome) if callable(prompt) else prompt), nome
            except Exception as e:  # noqa: BLE001 — a próxima tenta
                log.info('%s: %s não respondeu (%s)', funcao, nome, e)
    raise Nao('Nenhuma IA respondeu agora. Veja em Configurações → Cérebros.')


def so_o_json(texto: str) -> dict | None:
    """O JSON da resposta, mesmo com cerca de código ou uma frase em volta."""
    ini, fim = texto.find('{'), texto.rfind('}')
    if ini < 0 or fim <= ini:
        return None
    try:
        d = json.loads(texto[ini:fim + 1])
    except json.JSONDecodeError:
        return None
    return d if isinstance(d, dict) else None


def ler_json(texto: str) -> dict | None:
    """A síntese, com os campos no lugar."""
    d = so_o_json(texto)
    if d is None:
        return None

    def lista(k):
        v = d.get(k)
        return [str(x).strip() for x in (v if isinstance(v, list) else [v] if v else []) if str(x).strip()]
    ideias = []
    for i in d.get('ideias') if isinstance(d.get('ideias'), list) else []:
        if isinstance(i, dict) and str(i.get('texto') or '').strip():
            ideias.append({'de': re.sub(r'(?i)proposta\s*', '', str(i.get('de') or '')).strip()[:1].upper(), 'texto': str(i['texto']).strip()})
        elif isinstance(i, str) and i.strip():
            ideias.append({'de': '', 'texto': i.strip()})
    r = {'convergem': lista('convergem'), 'ideias': ideias, 'divergencias': lista('divergencias'), 'riscos': lista('riscos'),
         'recomendacao': str(d.get('recomendacao') or '').strip(), 'decisao_dele': str(d.get('decisao_dele') or '').strip()}
    return r if r['recomendacao'] or r['convergem'] else None


async def _conselho(id_: int, pedido: str, d: dict) -> str:
    def guardar():
        banco.guardar_mesa(id_, 'rodando', d)

    async def todos(prompt_de) -> list[dict]:
        falas = await asyncio.gather(*[_fala('conselho', x['nome'], prompt_de(x)) for x in d['quem'] if not x.get('fora')])
        vivos = [x for x in d['quem'] if not x.get('fora')]
        for x, f in zip(vivos, falas):
            if 'erro' in f:
                x['fora'] = f['erro']
        return [{**f, 'letra': x['letra']} for x, f in zip(vivos, falas)]

    # O que ele já contou ao Solis e tem a ver, menos o privado.
    try:
        sabe = [m['texto'] for m in await busca.memorias_parecidas(pedido, 8) if not m.get('privada')]
    except Exception:  # noqa: BLE001 — sem a busca, a mesa funciona do mesmo jeito
        sabe = []
    base = f'Pedido: {pedido}' + ('\n\nO que se sabe da pessoa (use só se ajudar):\n- ' + '\n- '.join(sabe) if sabe else '')
    d['fase'] = 'propondo'
    guardar()
    d['rodadas'] = [await todos(lambda x: f'{base}\n\n{PROPOR}')]
    atuais = [f for f in d['rodadas'][0] if 'texto' in f]
    if not atuais:
        d['motivo'] = 'nenhuma IA respondeu'
        return 'falhou'
    for n in range(d['max'] if len(atuais) > 1 else 0):
        d['fase'] = f'debatendo {n + 1}'
        guardar()
        propostas = _propostas(atuais)
        falas = await todos(lambda x: f'{base}\n\n' + CRITICAR.format(minha=x['letra'], propostas=propostas))
        for f in falas:
            if 'texto' in f:
                f['texto'], f['veredito'] = _separar(f['texto'])
        d['rodadas'].append(falas)
        novas = {f['letra']: f for f in falas if 'texto' in f}
        # Quem caiu no meio fica com a proposta que já tinha feito.
        atuais = [novas.get(f['letra'], f) for f in atuais]
        if novas and all(f['veredito'] == 'concordo' for f in novas.values()):
            break
    vereditos = [f.get('veredito') for f in d['rodadas'][-1] if 'texto' in f]
    d['consenso'] = ('sozinha' if len(atuais) < 2 else 'consenso' if vereditos and all(v == 'concordo' for v in vereditos)
                     else 'nenhum' if any(v == 'discordo' for v in vereditos) else 'parcial')
    d['fase'] = 'sintetizando'
    guardar()
    for x in d['quem']:
        if x.get('fora'):
            continue
        s = await _fala('conselho', x['nome'], SINTESE.format(pedido=pedido, propostas=_propostas(atuais)))
        if 'texto' in s:
            d['sintese'] = ler_json(s['texto']) or {'recomendacao': s['texto'], 'convergem': [], 'ideias': [], 'divergencias': [],
                                                    'riscos': [], 'decisao_dele': ''}
            d['sintese']['por'] = x['nome']
            d['conta_sintese'] = {k: s[k] for k in ('entrada', 'saida', 'usd', 'segundos')}
            break
    else:
        d['motivo'] = 'as propostas ficaram prontas, mas ninguém conseguiu escrever a síntese'
    return 'feito'


async def _arena(id_: int, pedido: str, d: dict) -> str:
    async def uma(x):
        x.update(await _fala('arena', x['nome'], f'Pedido: {pedido}'))
        banco.guardar_mesa(id_, 'rodando', d)
    await asyncio.gather(*[uma(x) for x in d['quem']])
    if sum('texto' in x for x in d['quem']) < 2:
        d['motivo'] = 'menos de duas responderam: não há o que comparar'
        return 'falhou'
    return 'feito'


async def _rodar(id_: int, avisar: bool) -> None:
    m = banco.mesa(id_)
    d, estado = m['dados'], 'falhou'
    try:
        estado = await (_conselho if m['tipo'] == 'conselho' else _arena)(id_, m['pedido'], d)
    except asyncio.CancelledError:
        estado = 'parou'
        raise
    except Exception:
        log.exception('a mesa %s falhou', id_)
        d['motivo'] = 'algo quebrou no meio'
    finally:
        _rodando.pop(id_, None)
        d.pop('fase', None)
        banco.guardar_mesa(id_, estado, d)
    if avisar:
        texto = (d.get('sintese') or {}).get('recomendacao') if m['tipo'] == 'conselho' else 'As respostas estão lado a lado, esperando o seu voto.'
        nome = 'O Conselho' if m['tipo'] == 'conselho' else 'A Arena'
        if estado == 'feito':
            await avisos.mostrar(f'{nome} terminou', ' '.join((texto or d.get('motivo') or '').split())[:160], f'mesa-{id_}', inteiro=texto or '')
        else:
            await avisos.mostrar(f'{nome} não terminou', str(d.get('motivo') or 'Algo quebrou no meio.')[:160], f'mesa-{id_}', tipo='falha')


def abrir(tipo: str, pedido: str, quem: list[str] | None = None, rodadas: int = 1, avisar: bool = True) -> dict:
    pedido = pedido.strip()[:PEDIDO_MAX]
    if not pedido:
        raise Nao('Escreva o que a mesa deve responder.')
    nomes = _escolher(quem)
    if tipo == 'arena':
        random.shuffle(nomes)  # a letra não pode dizer quem é
    d = {'quem': [{'nome': n, 'letra': LETRAS[i]} for i, n in enumerate(nomes)]}
    if tipo == 'conselho':
        d['max'] = max(0, min(RODADAS_MAX, rodadas))
    m = banco.abrir_mesa(tipo, pedido, d)
    _rodando[m['id']] = asyncio.create_task(_rodar(m['id'], avisar))
    return m


def parar(id_: int) -> bool:
    t = _rodando.get(id_)
    return bool(t and t.cancel())


def na_tela(m: dict) -> dict:
    """Rodando de verdade só com a tarefa viva neste servidor. Na Arena sem voto, os nomes
    ficam no servidor: escondidos só na tela, bastaria olhar a resposta."""
    estado = 'interrompida' if m['estado'] == 'rodando' and m['id'] not in _rodando else m['estado']
    d = m['dados']
    if m['tipo'] == 'arena' and 'voto' not in d and estado in ('rodando', 'feito'):
        d = {**d, 'quem': [{k: v for k, v in x.items() if k in ('letra', 'texto', 'erro')} for x in d['quem']]}
    return {**m, 'estado': estado, 'dados': d}


def votar(id_: int, voto: str) -> dict:
    """A letra da melhor, ou "empate"."""
    m = banco.mesa(id_)
    if not m or m['tipo'] != 'arena' or m['estado'] != 'feito':
        raise Nao('Essa rodada não está esperando voto.')
    if voto != 'empate' and voto not in {x['letra'] for x in m['dados']['quem'] if 'texto' in x}:
        raise Nao('Vote numa das respostas, ou empate.')
    if 'voto' in m['dados']:
        raise Nao('Você já votou nesta: depois de ver os nomes, o voto não muda.')
    m['dados']['voto'] = voto
    banco.guardar_mesa(id_, m['estado'], m['dados'])
    return na_tela(banco.mesa(id_))


def placar() -> list[dict]:
    """Por IA: quantas vezes jogou, ganhou e empatou, o tempo e os tokens medianos. A taxa só
    aparece com VOTOS_PRO_PLACAR votos: 1 de 1 não é 100% de nada."""
    import statistics
    contas: dict[str, dict] = {}
    for m in banco.mesas('arena', 1000):
        if 'voto' not in m['dados']:
            continue
        for x in m['dados']['quem']:
            if 'texto' not in x:
                continue
            c = contas.setdefault(x['nome'], {'jogos': 0, 'vitorias': 0, 'empates': 0, 's': [], 't': []})
            c['jogos'] += 1
            c['vitorias'] += m['dados']['voto'] == x['letra']
            c['empates'] += m['dados']['voto'] == 'empate'
            c['s'].append(x['segundos'])
            if x.get('saida') is not None:
                c['t'].append(x['saida'] + (x.get('entrada') or 0))
    return sorted(({'nome': n, 'jogos': c['jogos'], 'vitorias': c['vitorias'], 'empates': c['empates'],
                    'taxa': round(100 * c['vitorias'] / c['jogos']) if c['jogos'] >= VOTOS_PRO_PLACAR else None,
                    'segundos': round(statistics.median(c['s']), 1), 'tokens': round(statistics.median(c['t'])) if c['t'] else None}
                   for n, c in contas.items()), key=lambda c: (-c['vitorias'] / c['jogos'], -c['jogos']))


def previsao(tipo: str, quantas: int, rodadas: int, letras: int) -> dict:
    """Antes de rodar: quantos pedidos e mais ou menos quantos tokens. Com 3 mesas já feitas,
    a mediana delas; antes disso, a conta pelo tamanho (uma fala de 400 palavras ≈ 700 tokens)."""
    import statistics
    pedidos = quantas if tipo == 'arena' else quantas * (1 + rodadas) + 1
    feitas = []
    for m in banco.mesas(tipo, 30):
        d = m['dados']
        falas = d['quem'] if tipo == 'arena' else [f for r in d.get('rodadas', []) for f in r] + [d.get('conta_sintese') or {}]
        total = [(f.get('entrada') or 0) + (f.get('saida') or 0) for f in falas if f.get('saida') is not None]
        if m['estado'] == 'feito' and total:
            feitas.append(sum(total) / len(total))
    if len(feitas) >= 3:
        return {'pedidos': pedidos, 'tokens': round(statistics.median(feitas) * pedidos), 'base': 'as suas últimas mesas'}
    fala, pergunta = 700, 250 + letras // 4
    if tipo == 'arena':
        t = quantas * (pergunta + fala)
    else:
        t = quantas * (pergunta + fala) + rodadas * quantas * (pergunta + quantas * fala + fala) + pergunta + quantas * fala + fala
    return {'pedidos': pedidos, 'tokens': t, 'base': 'uma estimativa pelo tamanho'}


async def plano(id_: int, escolhas: list[str], nota: str = '') -> dict:
    m = banco.mesa(id_)
    if not m or m['tipo'] != 'conselho' or not m['dados'].get('sintese'):
        raise Nao('Esse conselho não tem síntese pra virar plano.')
    linhas = [f'- {e.strip()}' for e in escolhas if e.strip()] + ([f'- Nas palavras da pessoa: {nota.strip()}'] if nota.strip() else [])
    if not linhas:
        raise Nao('Marque o que entra no plano.')
    for x in sorted(m['dados']['quem'], key=lambda x: x['nome'] != m['dados']['sintese'].get('por')):
        r = await _fala('conselho', x['nome'], PLANO.format(pedido=m['pedido'], escolhas='\n'.join(linhas)))
        if 'texto' in r:
            m['dados']['plano'] = {'texto': r['texto'], 'escolhas': escolhas, 'nota': nota, 'por': x['nome']}
            banco.guardar_mesa(id_, m['estado'], m['dados'])
            return na_tela(banco.mesa(id_))
    raise Nao('Nenhuma IA da mesa respondeu agora. Tente daqui a pouco.')


_CONSENSO = {'consenso': 'As IAs chegaram a um consenso.', 'parcial': 'Consenso parcial: concordam na direção, com divergências.',
             'nenhum': 'Sem consenso: há divergências que quem decide é você.', 'sozinha': 'Só uma IA respondeu: não houve debate.'}


def em_texto(m: dict) -> str:
    d = m['dados']
    s = d.get('sintese')
    if not s:
        return f'O Conselho não terminou: {d.get("motivo") or "parou no meio"}.'
    nome = {x['letra']: rotulo(x['nome']) for x in d['quem']}
    partes = [_CONSENSO.get(d.get('consenso'), ''), f'**Recomendação:** {s["recomendacao"]}']
    for titulo, itens in (('Onde concordam', s['convergem']), ('Só uma trouxe', [f'{i["texto"]} ({nome.get(i["de"], "uma delas")})' for i in s['ideias']]),
                          ('Onde discordam', s['divergencias']), ('Riscos', s['riscos'])):
        if itens:
            partes.append(f'**{titulo}**\n' + '\n'.join(f'- {i}' for i in itens))
    if s['decisao_dele']:
        partes.append(f'**Só você decide:** {s["decisao_dele"]}')
    return '\n\n'.join(p for p in partes if p)


# — A ferramenta (corpo.py) ——————————————————————————————————————————————————————
DESCRICAO = ('Reúne o Conselho: 2 ou 3 IAs diferentes propõem em separado, criticam as propostas umas das outras e devolvem a síntese, com '
             'as divergências. Leva de 1 a 3 minutos e gasta vários pedidos: use só quando o usuário pedir o conselho, a opinião de várias '
             'IAs ou uma mesa redonda.')
PARAMETROS = {'type': 'object', 'required': ['pergunta'], 'properties': {
    'pergunta': {'type': 'string', 'description': 'A decisão ou o problema, completo: a mesa não vê esta conversa.'}}}
QUANDO = re.compile(r'(?i)\b(?:o|ao|pro|do|no) conselho\b|re[úu]n[ae] .{0,12}conselho|mesa redonda|v[áa]rias ias|outras ias|todas as ias|debat\w+ (entre|com)|opini[ãa]o d[aeo]s? (outr|v[áa]ri)')


async def ferramenta(args: dict, ctx) -> str:
    from . import agentes
    if agentes.laco is not None and agentes.laco.is_running() and agentes.laco is not asyncio.get_running_loop():
        return await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(_ferramenta(args, ctx), agentes.laco))
    return await _ferramenta(args, ctx)


async def _ferramenta(args: dict, ctx) -> str:
    from . import agentes
    if ctx.conversa is not None and banco.tem_privada(ctx.conversa):
        return 'Esta conversa tem algo privado, e o Conselho é na nuvem. Peça ao usuário pra abrir o Conselho na tela Agentes com o que pode sair.'
    voz = ctx.conversa in agentes.pela_voz
    try:
        m = abrir('conselho', str(args.get('pergunta') or ''), avisar=voz)
    except Nao as e:
        return str(e)
    if voz:
        return 'O Conselho começou agora, no fundo. Diga ao usuário, em uma frase, que ele recebe um aviso quando acabar e que o resultado fica em Agentes → Conselho.'
    t = _rodando.get(m['id'])
    try:
        if t:
            await asyncio.shield(t)
    except asyncio.CancelledError:
        if not t.cancelled():  # pararam a resposta: a mesa para junto (e não a mesa, pela tela)
            parar(m['id'])
            raise
    return em_texto(banco.mesa(m['id'])) + '\n\n(O debate inteiro fica em Agentes → Conselho.)'
