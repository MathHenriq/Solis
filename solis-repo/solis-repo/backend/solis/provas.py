"""O Argos mede os modelos (01/01/2027): acerto, tempo e custo de cada um, por tipo de tarefa.

O pedido dele: um agente que compara os melhores modelos e o custo médio por tarefa, explicando conforme ele entende mais.

- **Nas tarefas dele, e não num ranking da internet.** O ranking público diz quem é melhor em geral, e um modelo novo pode ter
  treinado com as perguntas dele. Aqui são dez tipos de tarefa que o Solis faz (provas_tarefas.py), com números novos a cada vez e
  a resposta certa calculada em código.
- **Devagar.** As provas entram numa fila e saem uma de cada vez, com espaço entre elas e um teto por dia por modelo: medir não
  pode gastar a cota de que ele precisa pra conversar. Com uma resposta dele em andamento, a fila espera.
- **Só afirma o que dá pra afirmar.** Com poucas provas, 3 de 3 não prova nada. O intervalo de Wilson diz entre quanto e quanto o
  acerto pode estar; enquanto dois intervalos se cruzam, é empate, e no empate ganha o mais barato (ou o mais rápido).
- **A explicação sobe de nível.** Um conceito novo por vez, na ordem em que um ajuda a entender o outro. Ele diz "entendi" ou pede
  mais fundo, e a tela passa a mostrar o que ele já sabe ler.

O custo é o de tabela: quanto aquela prova custaria pagando por uso. Na cota grátis e na assinatura ele não paga por ela, e a tela
diz isso."""
from __future__ import annotations

import asyncio
import logging
import math
import random
import re
import statistics
import time
from datetime import date, datetime, timedelta, timezone

import httpx

from . import banco, catalogo, cerebros, consumo, mesa
from .provas_tarefas import TIPOS, prova, simples

log = logging.getLogger('solis.provas')

NOME = 'Argos'
SISTEMA = 'Responda exatamente no formato pedido, sem explicação e sem texto em volta.'
VEZES, VEZES_MAX, MODELOS_MAX = 2, 5, 6
# Entre uma prova e outra do mesmo cérebro, em segundos, e o teto por dia de cada modelo. A Groq grátis tem 100 pedidos por dia e
# 8.000 tokens por minuto em cada modelo; a OpenRouter, 50 pedidos no total. PROVISÓRIO: um terço da cota do dia, no máximo.
ESPACO = {'groq': 20, 'gemini': 20, 'openrouter': 20, 'mistral': 6, 'claude': 5, 'codex': 5, 'local': 1}
POR_DIA = {'groq': 30, 'gemini': 20, 'openrouter': 15, 'mistral': 60, 'claude': 40, 'codex': 40, 'local': 1000}
TENTA_MAX = 3
MINIMO = 8      # provas de um tipo, pra dizer qual é o melhor nele
Z = 1.96        # 95% de confiança
PRECOS = 'https://openrouter.ai/api/v1/models'  # pública, sem chave
PRECOS_DIAS = 7
_transporte: httpx.AsyncBaseTransport | None = None  # nos testes
ocupado = lambda: False  # noqa: E731 — o main põe: há uma resposta dele em andamento
_ultima: dict[str, float] = {}    # cérebro → quando saiu a última prova dele
_de_lado: dict[str, float] = {}   # cérebro|modelo → até quando o serviço pediu pra esperar (relógio do sistema)


class Nao(ValueError):
    """O que não dá, dito pra ele."""


# — pedir a medida ———————————————————————————————————————————————————————————————————
async def quem_da() -> list[dict]:
    """Os cérebros ligados, com os modelos de cada um."""
    saida = []
    for l in mesa.lugares():
        modelos = await catalogo.de(l['nome'])
        padrao = catalogo.padrao(l['nome'])
        ids = [m['id'] for m in modelos]
        if padrao and padrao not in ids:
            modelos = [{'id': padrao, 'rotulo': padrao}, *modelos]
        # O Codex sem lista mede o da conta.
        saida.append({'cerebro': l['nome'], 'nome': l['rotulo'], 'padrao': padrao, 'modelos': modelos or [{'id': '', 'rotulo': 'o da sua conta'}]})
    return saida


def chave(cerebro: str, modelo: str) -> str:
    return f'{cerebro}|{modelo}'


async def sugeridos() -> list[dict]:
    """Sem ele escolher: o modelo que cada cérebro dele usa hoje, e o segundo de quem é grátis."""
    saida = []
    for q in await quem_da():
        if q['cerebro'] == 'local' and saida:
            continue
        primeiro = q['padrao'] or q['modelos'][0]['id']
        saida.append({'cerebro': q['cerebro'], 'modelo': primeiro})
        if q['cerebro'] == 'groq':
            saida += [{'cerebro': 'groq', 'modelo': m['id']} for m in q['modelos'] if m['id'] != primeiro][:1]
    return saida[:MODELOS_MAX]


async def medir(modelos: list[dict] | None = None, tipos: list[str] | None = None, vezes: int = VEZES) -> dict:
    """Põe as provas na fila. As mesmas sementes pra todos: cada um responde às mesmas perguntas."""
    modelos = [{'cerebro': m['cerebro'], 'modelo': m.get('modelo') or ''} for m in modelos or await sugeridos()][:MODELOS_MAX]
    tipos = [t for t in dict.fromkeys(tipos or TIPOS) if t in TIPOS]
    vezes = max(1, min(VEZES_MAX, int(vezes or VEZES)))
    if not modelos:
        raise Nao('Nenhuma IA ligada pra medir. Ligue uma em Configurações → Cérebros.')
    if not tipos:
        raise Nao('Escolha pelo menos um tipo de tarefa.')
    for m in modelos:
        if m['cerebro'] not in cerebros.NOMES or (m['modelo'] and not catalogo.nome_valido(m['modelo'])):
            raise Nao('Não conheço esse modelo.')
    if banco.provas_na_fila():
        raise Nao('Já tem uma medida na fila. Espere acabar, ou pare ela.')
    # A ímpar é a difícil (provas_tarefas.prova): uma de cada, a difícil primeiro, que é a que separa os modelos.
    sementes = [random.randrange(1, 10 ** 8) * 2 + (i % 2 == 0) for i in range(vezes)]
    linhas = [(m['cerebro'], m['modelo'], t, s) for s in sementes for t in tipos for m in modelos]
    rodada = banco.nova_rodada(linhas)
    return {'rodada': rodada, 'provas': len(linhas), **previsao(modelos, len(tipos) * vezes)}


def previsao(modelos: list[dict], de_cada: int) -> dict:
    """Quanto demora, pelo espaço entre as provas e o teto do dia. Cérebros diferentes andam intercalados."""
    por: dict[str, int] = {}
    dias = 1
    for m in modelos:
        por[m['cerebro']] = por.get(m['cerebro'], 0) + de_cada
        dias = max(dias, math.ceil(de_cada / POR_DIA.get(m['cerebro'], 30)))
    return {'de_cada': de_cada, 'minutos': max(1, math.ceil(max(n * max(ESPACO.get(c, 20), 5) for c, n in por.items()) / 60)), 'dias': dias}


# — rodar ————————————————————————————————————————————————————————————————————————————
async def uma(linha: dict) -> None:
    """Uma prova, do pedido à nota. A falha do serviço não conta como erro do modelo: tenta de novo, e depois sai da conta."""
    from . import apis
    p = prova(linha['tipo'], linha['semente'])
    contas: list[dict] = []
    t0 = time.monotonic()
    try:
        with consumo.como('provas', contar=contas):
            texto = await mesa.perguntar(linha['cerebro'], SISTEMA, p.pedido, linha['modelo'] or None)
    except Exception as e:  # noqa: BLE001
        log.info('prova %s em %s não saiu: %s', linha['tipo'], linha['modelo'], e)
        k = chave(linha['cerebro'], linha['modelo'])
        if isinstance(e, apis.Limite):
            # O limite do serviço não é falha: a prova espera a hora que ele disse.
            _de_lado[k] = min(e.ate or time.time() + 600, time.time() + 86400)
            return
        _de_lado[k] = time.time() + 60
        tentou = linha['tentou'] + 1
        banco.guardar_prova(linha['id'], 'fila' if tentou < TENTA_MAX else 'falhou', porque=(str(e) or type(e).__name__)[:200], tentou=tentou)
        return
    def soma(campo):
        v = [c[campo] for c in contas if c[campo] is not None]
        return sum(v) if v else None
    serviu = next((c['modelo'] for c in contas if c['modelo']), None)
    if linha['cerebro'] not in ('claude', 'codex', 'local') and linha['modelo'] and serviu and serviu != linha['modelo']:
        # Outro entrou no lugar (o pedido estava no limite ou lotado): a nota seria de outro modelo.
        _de_lado[chave(linha['cerebro'], linha['modelo'])] = time.time() + 600
        banco.guardar_prova(linha['id'], 'fila' if linha['tentou'] + 1 < TENTA_MAX else 'falhou', porque=f'quem respondeu foi {serviu}', tentou=linha['tentou'] + 1)
        return
    try:
        certa, porque = p.conferir(texto)
    except Exception:  # noqa: BLE001 — uma resposta torta é erro do modelo, não da prova
        log.exception('a conferência de %s quebrou', linha['tipo'])
        certa, porque = False, 'não deu pra ler a resposta'
    banco.guardar_prova(linha['id'], 'certa' if certa else 'errada', resposta=texto[:4000], porque='' if certa else porque[:300],
                        segundos=round(time.monotonic() - t0, 2), entrada=soma('entrada'), saida=soma('saida'), usd=soma('usd'), serviu=serviu)


def _proxima() -> dict | None:
    """A próxima da fila que pode ir agora: o cérebro no ar, com o espaço dado e sem passar do teto do dia."""
    hoje = _de_hoje()
    for l in banco.provas_na_fila():
        c = l['cerebro']
        if time.monotonic() - _ultima.get(c, -1e9) < ESPACO.get(c, 20):
            continue
        if c != 'local' and not cerebros.disponivel(c):
            continue
        k = chave(c, l['modelo'])
        if hoje.get(k, 0) >= POR_DIA.get(c, 30) or time.time() < _de_lado.get(k, 0):
            continue
        return l
    return None


def _de_hoje() -> dict[str, int]:
    """Nas últimas 24 horas: a conta da Groq é corrida, não vira à meia-noite."""
    return banco.provas_desde((datetime.now(timezone.utc) - timedelta(days=1)).isoformat(timespec='seconds'))


async def andar() -> bool:
    """Uma prova da fila, se der. True se andou."""
    if ocupado() or not (l := _proxima()):
        return False
    _ultima[l['cerebro']] = time.monotonic()
    await uma(l)
    _ultima[l['cerebro']] = time.monotonic()
    if not banco.provas_na_fila():
        await _acabou()
    return True


async def _acabou() -> None:
    from . import avisos
    try:
        await precos()
        await avisos.mostrar(NOME, em_uma_frase(), f'provas:{date.today()}', 'trabalho')
    except Exception:  # noqa: BLE001 — a medida está guardada; o aviso é o de menos
        log.exception('o aviso da medida não saiu')


async def vigiar(cada_s: float = 5.0) -> None:
    while True:
        try:
            andou = await andar()
        except asyncio.CancelledError:
            raise
        except Exception:  # noqa: BLE001
            log.exception('a fila das provas tropeçou')
            andou = False
        await asyncio.sleep(1.0 if andou else cada_s)


# — o preço ——————————————————————————————————————————————————————————————————————————
# O que muda no nome do modelo entre o serviço e a tabela da OpenRouter.
_PREFIXO = {'gemini': 'google/', 'mistral': 'mistralai/', 'codex': 'openai/'}


async def precos() -> dict:
    """{modelo: [entrada, saída]}, em dólar por milhão de tokens. Da lista pública da OpenRouter, uma vez por semana."""
    g = banco.ajuste('provas:precos') or {}
    if time.time() - g.get('quando', 0) < PRECOS_DIAS * 86400:
        return g['de']
    try:
        async with httpx.AsyncClient(timeout=20, transport=_transporte) as c:
            r = await c.get(PRECOS)
            r.raise_for_status()
            de = {}
            for m in r.json()['data']:
                try:
                    p = [round(float(m['pricing'][k]) * 1e6, 4) for k in ('prompt', 'completion')]
                except (KeyError, TypeError, ValueError):
                    continue
                if min(p) >= 0 and any(p):
                    de[m['id']] = p
        if de:
            banco.guardar_ajuste('provas:precos', {'quando': time.time(), 'de': de})
            return de
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
        log.info('a tabela de preços não veio: %s', e)
    return g.get('de') or {}


def preco(cerebro: str, modelo: str, tabela: dict) -> list[float] | None:
    """O preço de tabela do modelo. None: não achei, e a tela diz isso em vez de chutar."""
    if cerebro == 'local':
        return [0.0, 0.0]
    nome = re.sub(r':free$', '', modelo)
    tentativas = [nome, _PREFIXO.get(cerebro, '') + nome]
    # "llama-3.3-70b-versatile" é o nome da Groq pro "meta-llama/llama-3.3-70b-instruct".
    if cerebro == 'groq' and nome.startswith('llama'):
        tentativas.append('meta-llama/' + re.sub(r'-(versatile|instant)$', '-instruct', nome))
    for t in tentativas:
        if t in tabela:
            return tabela[t]
    return None


def custo(l: dict, tabela: dict) -> float | None:
    """Quanto a prova custaria pagando por uso. O Claude e a OpenRouter dizem o próprio custo; o resto sai da tabela."""
    if l['usd']:
        return l['usd']
    p = preco(l['cerebro'], l['modelo'] or l['serviu'] or '', tabela)
    if p is None or l['entrada'] is None or l['saida'] is None:
        return None
    return (l['entrada'] * p[0] + l['saida'] * p[1]) / 1e6


# — a conta ——————————————————————————————————————————————————————————————————————————
def intervalo(certas: int, n: int) -> tuple[int, int]:
    """Entre quantos por cento e quantos o acerto de verdade pode estar (Wilson, 95%): com poucas provas, é largo."""
    if not n:
        return 0, 100
    p, d = certas / n, 1 + Z * Z / n
    meio, lado = (p + Z * Z / (2 * n)) / d, Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0, round(100 * (meio - lado))), min(100, round(100 * (meio + lado)))


def _conta(linhas: list[dict], tabela: dict) -> dict:
    certas, n = sum(l['estado'] == 'certa' for l in linhas), len(linhas)
    de, ate = intervalo(certas, n)
    custos = [c for l in linhas if (c := custo(l, tabela)) is not None]
    tokens = [l['entrada'] + l['saida'] for l in linhas if l['entrada'] is not None and l['saida'] is not None]
    return {'certas': certas, 'n': n, 'de': de, 'ate': ate, 'segundos': round(statistics.median(l['segundos'] for l in linhas), 1),
            # Por mil tarefas: uma só dá um número com tantos zeros que não diz nada.
            'por_mil': round(1000 * statistics.mean(custos), 4) if len(custos) == n else None,
            'tokens': round(statistics.median(tokens)) if tokens else None}


def veredito(modelos: list[dict]) -> dict:
    """De uma lista de contas: quem usar, e por quê. 'cedo', 'melhor' ou 'empate'."""
    bons = [m for m in modelos if m['n'] >= MINIMO and not m.get('parcial')]
    if len(bons) < 2:
        return {'tipo': 'cedo', 'quem': None}
    topo = max(bons, key=lambda m: (m['certas'] / m['n'], m['n']))
    juntos = [m for m in bons if m['ate'] >= topo['de']]
    if juntos == [topo]:
        return {'tipo': 'melhor', 'quem': topo['chave']}
    # No empate, o mais barato; sem o preço de todos, o mais rápido.
    por_preco = all(m['por_mil'] is not None for m in juntos)
    quem = min(juntos, key=(lambda m: (m['por_mil'], m['segundos'])) if por_preco else (lambda m: m['segundos']))
    return {'tipo': 'empate', 'quem': quem['chave'], 'por': 'preço' if por_preco else 'tempo', 'entre': [m['chave'] for m in juntos]}


def relatorio() -> dict:
    """Tudo que já foi medido, por tipo e no total, e o que a tela pode mostrar no nível dele."""
    tabela = (banco.ajuste('provas:precos') or {}).get('de') or {}
    linhas = [l for l in banco.provas_feitas() if l['tipo'] in TIPOS]
    grupos: dict[tuple, list[dict]] = {}
    for l in linhas:
        for t in ('', l['tipo']):
            grupos.setdefault((t, chave(l['cerebro'], l['modelo'])), []).append(l)

    def um(tipo: str) -> list[dict]:
        saida = []
        for (t, k), ls in grupos.items():
            if t == tipo:
                c, m = k.split('|', 1)
                serviu = next((l['serviu'] for l in ls if l['serviu']), '')
                saida.append({'chave': k, 'cerebro': c, 'modelo': m, 'nome': _nome(c, m, serviu), **_conta(ls, tabela)})
        return sorted(saida, key=lambda m: (-m['certas'] / m['n'], m['por_mil'] if m['por_mil'] is not None else 1e9, m['segundos']))
    geral = um('')
    # O total só compara quem fez os mesmos tipos: quem só fez SQL não disputa com quem fez os dez.
    fez = {m['chave']: frozenset(l['tipo'] for l in grupos[('', m['chave'])]) for m in geral}
    todos = max(fez.values(), key=len, default=frozenset())
    for m in geral:
        m['parcial'] = fez[m['chave']] != todos
    tipos = [{'id': t.id, 'nome': t.nome, 'mede': t.mede, 'serve': t.serve, 'modelos': ms, 'veredito': veredito(ms),
              'erros': [{'nome': _nome(l['cerebro'], l['modelo'], l['serviu']), 'porque': l['porque']} for l in linhas if l['tipo'] == t.id and l['estado'] == 'errada'][-4:]}
             for t in TIPOS.values() if (ms := um(t.id))]
    fila = banco.provas_na_fila()
    return {'geral': geral, 'veredito': veredito(geral), 'tipos': tipos, 'fila': len(fila), 'minimo': MINIMO,
            'feitas': banco.ultima_rodada(), 'espera': _espera(fila, _de_hoje() if fila else {}), 'precos': bool(tabela), **licao(geral)}


def _espera(fila: list[dict], hoje: dict) -> str:
    """Por que a fila não anda, se não anda."""
    if not fila:
        return ''
    faltam = {(l['cerebro'], l['modelo']) for l in fila}
    if all(hoje.get(chave(c, m), 0) >= POR_DIA.get(c, 30) for c, m in faltam):
        return 'Chegou no teto do dia, pra não gastar a cota que você usa. O resto sai sozinho, conforme ela volta.'
    if all((c != 'local' and not cerebros.disponivel(c)) or time.time() < _de_lado.get(chave(c, m), 0) for c, m in faltam):
        return 'Esperando a IA voltar do limite.'
    return ''


def _nome(cerebro: str, modelo: str, serviu: str | None = '') -> str:
    from . import apis
    de = cerebros.NOMES.get(cerebro, cerebro)
    m = modelo or serviu or ''
    return f'{de} ({apis.curto(cerebro, m) if cerebro in apis.PROVEDORES else m})' if m else de


def em_uma_frase() -> str:
    r = relatorio()
    v, nomes = r['veredito'], {m['chave']: m['nome'] for m in r['geral']}
    if v['tipo'] == 'melhor':
        return f'Terminei a medida: {nomes[v["quem"]]} acertou mais que os outros, no geral. Os detalhes estão em Agentes, Provas.'
    if v['tipo'] == 'empate':
        return (f'Terminei a medida: {len(v["entre"])} modelos empataram no acerto, e o mais {"barato" if v["por"] == "preço" else "rápido"} é {nomes[v["quem"]]}. '
                'Os detalhes estão em Agentes, Provas.')
    return 'Terminei a medida, mas ainda há poucas provas pra dizer quem é melhor. O que saiu está em Agentes, Provas.'


# — a explicação que sobe de nível ———————————————————————————————————————————————————————
# (o conceito, o nome, três textos: em uma frase, com um exemplo, a conta). Na ordem em que um ajuda o outro.
CONCEITOS: list[tuple[str, str, tuple[str, str, str]]] = [
    ('acerto', 'O acerto', (
        'Cada prova tem uma resposta certa. "7 de 10" quer dizer que ele acertou sete das dez que fez.',
        'Quem diz se está certo é um código, e não outra IA. Uma IA julgando outra prefere o próprio jeito de escrever, e a nota muda de um dia pro outro.',
        'Acerto = certas ÷ feitas. A prova em que o serviço caiu não entra: ela mediria a internet, e não o modelo.')),
    ('amostra', 'Poucas provas enganam', (
        'Acertar 3 de 3 não é ser perfeito: pode ter sido sorte. Por isso o Argos espera 8 provas antes de dizer quem é melhor.',
        'Jogue uma moeda três vezes: em uma a cada oito pessoas, dá cara nas três. Ninguém diria que a moeda só tem cara.',
        'A chance de acertar n seguidas sabendo só metade é 0,5ⁿ: 12,5% com 3, e 0,4% com 8.')),
    ('intervalo', 'Entre quanto e quanto', (
        'O acerto medido é um palpite sobre o acerto de verdade. A faixa do lado diz onde ele provavelmente está.',
        'Com 8 de 10, a faixa vai de 49% a 94%. Com 80 de 100, de 71% a 87%. O número do meio é o mesmo; o que muda é quanto dá pra confiar nele.',
        'É o intervalo de Wilson com 95% de confiança. Ele serve pra amostra pequena: a conta mais comum (p ± 1,96·√(p(1−p)/n)) daria "100% a 100%" em 3 de 3.')),
    ('empate', 'O empate', (
        'Quando as faixas de dois modelos se cruzam, não dá pra dizer que um é melhor. O Argos chama de empate.',
        '9 de 10 parece melhor que 7 de 10, mas as faixas são 60% a 98% e 40% a 89%. Com mais provas, a diferença pode sumir ou se confirmar.',
        'Faixas que não se cruzam é um critério exigente: às vezes a diferença já existe e ele ainda diz empate. Erra pro lado de não afirmar.')),
    ('mediana', 'O tempo do meio', (
        'O tempo mostrado é o da prova do meio: metade demorou menos, metade demorou mais.',
        'Com os tempos 1, 1, 2, 2 e 30 segundos, a média dá 7,2 e a mediana dá 2. Uma resposta que travou puxa a média, e a mediana não.',
        'Pra tempo de resposta, a mediana (P50) diz o normal. Quem cuida de sistema olha também o P95: o tempo que só 5% dos pedidos passam.')),
    ('token', 'O token', (
        'O modelo não lê palavras: lê pedaços, os tokens. Em português, 100 palavras dão uns 130 a 180.',
        'O que você manda conta, e o que ele responde também. O modelo que "pensa" antes de responder gasta tokens que você nem vê.',
        'Cada modelo corta o texto do próprio jeito, então o mesmo texto dá contagens diferentes. Por isso o Argos usa a conta que o serviço devolve.')),
    ('custo', 'O preço por mil tarefas', (
        'É quanto custariam mil tarefas iguais pagando por uso. Na cota grátis e na assinatura, você não paga isso.',
        'Uma tarefa custa fração de centavo, e ninguém compara 0,00021 com 0,00034. Por mil dá pra comparar: US$ 0,21 e US$ 0,34.',
        'Custo = entrada × preço da entrada + saída × preço da saída. A saída costuma custar de 3 a 5 vezes mais: resposta curta economiza mais que pergunta curta.')),
    ('beneficio', 'Custo contra acerto', (
        'O melhor modelo é o mais barato entre os que acertam o bastante pra aquela tarefa.',
        'Se um acerta 98% por US$ 15 e outro 95% por US$ 0,30, depende do erro: num gasto anotado errado você corrige em segundos; num contrato, não.',
        'Custo por acerto = custo ÷ taxa de acerto. Quem perde em preço e em acerto pra um mesmo rival está fora: o resto é a fronteira de Pareto.')),
    ('por_tipo', 'Bom em quê', (
        'O total esconde: um modelo pode ser o melhor no geral e ruim em SQL. Olhe o tipo de tarefa que você vai dar pra ele.',
        'O total ainda depende de quais provas entraram. Com cinco de código e uma de português, ele seria quase uma nota de código.',
        'É o paradoxo de Simpson quando vai ao extremo: um modelo ganha em cada tipo e perde no total, porque fez mais provas dos tipos difíceis. Por isso o total só compara quem fez os mesmos tipos.')),
    ('decorado', 'Por que não usar o ranking da internet', (
        'As perguntas dos rankings ficam na internet, e os modelos novos treinam com a internet. Parte da nota é memória.',
        'As provas do Argos nascem com números novos a cada medida. O modelo pode conhecer o tipo de pergunta, mas não a resposta.',
        'Chama contaminação. Um sinal é a nota cair muito quando se trocam só os nomes e os números da mesma pergunta.')),
]
_IDS = [c[0] for c in CONCEITOS]


def sabe() -> list[str]:
    return [c for c in banco.ajuste('provas:sabe') or [] if c in _IDS]


def licao(geral: list[dict]) -> dict:
    """O conceito de agora, e o que ele já entendeu (a tela mostra a faixa, os tokens e o preço conforme ele aprende a ler)."""
    ja = sabe()
    proximo = next((c for c in CONCEITOS if c[0] not in ja), None) if geral else None
    return {'sabe': ja, 'licao': {'id': proximo[0], 'nome': proximo[1], 'textos': list(proximo[2]), 'quantos': len(CONCEITOS), 'em': len(ja) + 1} if proximo else None,
            'ja_visto': [{'id': c[0], 'nome': c[1], 'textos': list(c[2])} for c in CONCEITOS if c[0] in ja]}


def entendeu(conceito: str, sim: bool = True) -> list[str]:
    if conceito not in _IDS:
        raise Nao('Não conheço esse conceito.')
    ja = [c for c in sabe() if c != conceito] + ([conceito] if sim else [])
    banco.guardar_ajuste('provas:sabe', sorted(ja, key=_IDS.index))
    return sabe()


# — pela conversa ———————————————————————————————————————————————————————————————————————
def em_texto(r: dict | None = None, tipo: str | None = None) -> str:
    """O relatório pro cérebro contar: só o que foi medido, e o que ele já entende."""
    r = r or relatorio()
    if not r['geral']:
        return 'Nada medido ainda.' + (f' Há {r["fila"]} provas na fila.' if r['fila'] else ' Diga isso e ofereça medir. Medir gasta a cota grátis: medir_modelos só quando ele pedir.')

    def linha(m):
        usd = '' if m['por_mil'] is None else ', de graça (roda no PC)' if not m['por_mil'] else f', US$ {m["por_mil"]:.2f} por mil tarefas (preço de tabela)'
        return f'- {m["nome"]}: {m["certas"]} de {m["n"]} (faixa de {m["de"]}% a {m["ate"]}%), {m["segundos"]:g} s{usd}'

    def conclusao(v, ms):
        nomes = {m['chave']: m['nome'] for m in ms}
        return {'cedo': f'Conclusão: é cedo pra dizer (precisa de {MINIMO} provas em pelo menos dois modelos).',
                'melhor': f'Conclusão: {nomes.get(v["quem"])} é melhor, com folga.',
                'empate': f'Conclusão: empate entre {", ".join(nomes[k] for k in v.get("entre", []))}; pelo {v.get("por")}, {nomes.get(v["quem"])}.'}[v['tipo']]
    partes = []
    if not tipo:
        partes.append('No geral:\n' + '\n'.join(linha(m) for m in r['geral']) + '\n' + conclusao(r['veredito'], r['geral']))
    for t in r['tipos']:
        if not tipo or t['id'] == tipo:
            partes.append(f'{t["nome"]} ({t["serve"]}):\n' + '\n'.join(linha(m) for m in t['modelos']) + '\n' + conclusao(t['veredito'], t['modelos'])
                          + (''.join(f'\n  erro de {e["nome"]}: {e["porque"]}' for e in t['erros'][-2:]) if tipo else ''))
    if r['fila']:
        partes.append(f'Ainda na fila: {r["fila"]} provas. {r["espera"]}'.strip())
    nomes = {c[0]: c[1] for c in CONCEITOS}
    como = ('Como contar: ele já entende ' + (', '.join(nomes[c] for c in r['sabe']) if r['sabe'] else 'só o básico') + '. ')
    if r['licao']:
        como += (f'Explique no máximo um conceito novo, este: {r["licao"]["nome"]}: {r["licao"]["textos"][0]} Se ele pedir mais fundo: {r["licao"]["textos"][1]} '
                 'Os outros que ele não conhece, não use. Quando ele disser que entendeu, chame ver_provas com entendeu.')
    return '\n\n'.join(partes) + '\n\n' + como + ' O preço é o de tabela: na cota grátis e na assinatura ele não paga por tarefa. Diga só o que está aqui.'


def _tipos_ditos(dito) -> list[str] | None:
    """"sql, código" → os ids. Nada reconhecido: todos."""
    partes = [simples(p) for p in (dito if isinstance(dito, list) else re.split(r'[,;]| e ', str(dito or '')))]
    return [t.id for t in TIPOS.values() if any(p and (p == t.id or p in simples(t.nome) or simples(t.nome) in p) for p in partes)] or None


async def _medir(args: dict, ctx) -> str:
    escolhidos = []
    for dito in [d.strip() for d in re.split(r'[,;]', str(args.get('modelos') or '')) if d.strip()]:
        achado = await _achar(dito)
        if achado is None:
            return f'Não medi nada: não achei o modelo "{dito}". Os que dá pra medir: ' + '; '.join(
                f'{q["nome"]}: {", ".join(m["rotulo"] for m in q["modelos"][:6])}' for q in await quem_da()) + '.'
        escolhidos.append(achado)
    try:
        r = await medir(escolhidos or None, _tipos_ditos(args.get('tipos')), args.get('vezes') or VEZES)
    except Nao as e:
        return f'Não medi nada: {e}'
    tempo = f'uns {r["minutos"]} minutos' if r['dias'] == 1 else f'uns {r["dias"]} dias (há um teto por dia, pra não gastar a cota dele)'
    return f'Pus {r["provas"]} provas na fila. Leva {tempo}, no fundo, e chega um aviso no fim. Os resultados saem em Agentes, Provas.'


async def _achar(dito: str) -> dict | None:
    """"o gpt-oss da Groq", "haiku", "gemini" → o cérebro e o modelo."""
    limpo = simples(dito)
    todos = await quem_da()
    de = next((q for q in todos if simples(q['cerebro']) in limpo.split() or simples(q['nome']) in limpo), None)
    resto = re.sub(r'\b(?:o|a|d[oae]|no|na|modelo)\b', ' ', limpo)
    if de:
        resto = resto.replace(simples(de['nome']), ' ').replace(de['cerebro'], ' ')
        if not resto.strip():
            return {'cerebro': de['cerebro'], 'modelo': de['padrao'] or de['modelos'][0]['id']}
    for q in [de] if de else todos:
        for m in q['modelos']:
            if m['id'] and all(p in simples(m['id'] + ' ' + m['rotulo']) for p in re.findall(r'[\w.-]+', resto)):
                return {'cerebro': q['cerebro'], 'modelo': m['id']}
    return None


async def _ver(args: dict, ctx) -> str:
    if c := str(args.get('entendeu') or '').strip():
        alvo = next((i for i, n, _ in CONCEITOS if simples(c) in (i, simples(n))), None) or (licao([{}])['licao'] or {}).get('id')
        if alvo:
            entendeu(alvo)
    tipos = _tipos_ditos(args.get('tipo')) if args.get('tipo') else None
    from . import boletim
    return '\n\n'.join(x for x in (boletim.em_texto(), em_texto(tipo=tipos[0] if tipos else None)) if x)


QUANDO = re.compile(
    r'\bbenchmarks?\b|\bargos\b|\b(?:compar|med(?:e|i|ir)|test|avali)\w*\b.{0,30}\b(?:modelos?|ias|cérebros?|cerebros?)\b'
    r'|\b(?:qual|que|melhor|melhores|mais barat[oa]|mais r(?:á|a)pid[oa])\b.{0,25}\b(?:modelos?|ia)\b.{0,40}\b(?:pra|para|melhor|barat|r(?:á|a)pid|custa|usar|acert)'
    r'|\bcusto (?:m(?:é|e)dio )?por tarefa\b|\bresultado das provas\b', re.I)

_T = {'type': 'string'}
FERRAMENTAS = [
    ('medir_modelos', 'O Argos mede os modelos: dá as mesmas provas (conta, SQL, tirar dados de um texto, escolher ferramenta, seguir instrução, não inventar, lógica, código, '
     'não cair em golpe, português) a cada um e guarda o acerto, o tempo e o custo. Roda no fundo. Só quando ele pedir. modelos: separados por vírgula ("gpt-oss-120b da Groq, '
     'haiku"); vazio, os que ele usa. tipos: vazio, todos. vezes: quantas provas de cada tipo, de 1 a 5.',
     {'type': 'object', 'properties': {'modelos': _T, 'tipos': _T, 'vezes': {'type': 'integer'}}, 'required': []}, _medir),
    ('ver_provas', 'O que o Argos já mediu: qual modelo é melhor em cada tipo de tarefa, o tempo e o custo por tarefa. Use antes de responder qual modelo usar. tipo: só um deles '
     '(ex.: "sql"). entendeu: o conceito que ele acabou de dizer que entendeu.',
     {'type': 'object', 'properties': {'tipo': _T, 'entendeu': _T}, 'required': []}, _ver),
]
