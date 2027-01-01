"""O Conhecimento em rede e o bibliotecário (docs/VISAO.md, "um segundo cérebro visual"; 28/12/2026).

A rede não guarda nada: é montada na hora com o que o banco já sabe. Quem liga duas coisas:
- **tema**: a memória e o assunto dela;
- **origem**: a memória e a conversa de onde ela veio;
- **projeto**: a conversa e o projeto dela;
- **nome**: um nome próprio citado em mais de uma memória (pessoa, empresa, ferramenta);
- **parecida**: o sentido, pelos vetores da busca. São as ligações que ninguém escreveu.

O bibliotecário só **propõe** (memória repetida, tema escrito de dois jeitos, memória solta em
"Geral"): quem arruma é o clique dele. Juntar duas memórias marca a antiga como substituída, como
quando algo muda: ela continua no banco. Tudo aqui é conta, sem IA e sem gastar cota."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict
from difflib import SequenceMatcher

import numpy as np

from . import banco, busca

# Acima disto a tela não anda bem, e ninguém lê: ficam as memórias mais novas.
MAX_MEMORIAS = 700
# Ligações por sentido. Os pisos dependem do modelo dos vetores: PROVISÓRIO, medir com as memórias dele.
VIZINHAS = 2
PISO_PARECIDA = 0.55
PISO_REPETIDA = 0.93
PROPOSTAS_MAX = 12
SOLTAS = ('geral', '')
DEIXADAS = 'bibliotecario:deixadas'

_NOME = re.compile(r"(?<![\w.])[A-ZÀ-Ý][\w'’-]*[a-zà-ÿ0-9][\w'’-]*(?:\s+(?:d[aeo]s?\s+)?[A-ZÀ-Ý][\w'’-]+)*")
# Começam com maiúscula e não são nome de ninguém.
_COMUNS = set('segunda terca quarta quinta sexta sabado domingo janeiro fevereiro marco abril maio junho julho agosto '
              'setembro outubro novembro dezembro natal deus solis usuario brasil'.split())


class Nao(ValueError):
    """O que não dá, dito pra ele."""


def _chave(texto: str) -> str:
    plano = unicodedata.normalize('NFD', texto.lower())
    return ' '.join(''.join(c for c in plano if unicodedata.category(c) != 'Mn').split())


def _tema(texto: str) -> str:
    """O mesmo tema escrito de outro jeito dá a mesma chave: "Finanças" e "financa"."""
    return ' '.join(p[:-1] if len(p) > 3 and p.endswith('s') else p for p in _chave(texto).split())


# — os nomes ———————————————————————————————————————————————————————————————————
def nomes(textos: list[str]) -> list[set[str]]:
    """Os nomes próprios de cada texto, só os que aparecem em mais de um.

    A primeira palavra da frase tem maiúscula de qualquer jeito: ela só vale como nome
    se aparecer também no meio de alguma frase."""
    from . import pessoa
    dele = _chave(pessoa.nome() or '')
    achados, no_meio = [], set()
    for texto in textos:
        deste = {}
        for m in _NOME.finditer(texto):
            chave = _chave(m.group())
            if chave in _COMUNS or chave == dele or len(chave) < 3:
                continue
            deste.setdefault(chave, m.group())
            if not re.search(r'(?:^|[.!?:"“]\s*)$', texto[:m.start()]):
                no_meio.add(chave)
        achados.append(deste)
    vezes = Counter(c for deste in achados for c in deste)
    como = {c: escrito for deste in achados for c, escrito in deste.items()}
    return [{como[c] for c in deste if vezes[c] > 1 and c in no_meio} for deste in achados]


# — a rede —————————————————————————————————————————————————————————————————————
def _vetores_de(tipo: str, ids: set[int]) -> dict[int, np.ndarray]:
    return {r: np.frombuffer(b, dtype=np.float32) for r, b in banco.vetores(tipo) if r in ids}


def _dos_documentos() -> dict[int, np.ndarray]:
    """Um vetor por arquivo: a média dos trechos dele."""
    soma: dict[int, list[np.ndarray]] = defaultdict(list)
    for documento, vetor in banco.vetores_por_documento():
        soma[documento].append(np.frombuffer(vetor, dtype=np.float32))
    saida = {}
    for d, vs in soma.items():
        media = np.mean(vs, axis=0)
        norma = float(np.linalg.norm(media))
        if norma:
            saida[d] = media / norma
    return saida


def _parecidas(vetores: dict[str, np.ndarray]) -> list[tuple[str, str, float]]:
    """As VIZINHAS mais próximas de cada um, acima do piso; cada par uma vez."""
    ids = list(vetores)
    if len(ids) < 2 or len({v.shape for v in vetores.values()}) != 1:
        return []
    m = np.stack([vetores[i] for i in ids])
    sims = m @ m.T
    np.fill_diagonal(sims, -1)
    pares = {}
    for i, linha in enumerate(sims):
        for j in np.argsort(linha)[::-1][:VIZINHAS]:
            if linha[j] >= PISO_PARECIDA:
                pares[tuple(sorted((ids[i], ids[int(j)])))] = float(linha[j])
    return [(a, b, s) for (a, b), s in pares.items()]


def montar(privado: bool = True, cerebro: str = '') -> dict:
    """`{nos, ligacoes, total}`. Sem `privado`, só o que o `cerebro` que pediu pode ler (psia.pode_ler)."""
    from . import psia
    le = privado or psia.ve_privado(cerebro)
    todas = [m for m in banco.memorias_com_origem() if privado or psia.pode_ler(m, cerebro, False)]
    memorias = todas[:MAX_MEMORIAS]
    documentos = [d for d in banco.documentos() if le or not d['privado']]
    nos: dict[str, dict] = {}
    ligacoes: list[dict] = []

    def ligar(a: str, b: str, tipo: str, forca: float = 1.0) -> None:
        ligacoes.append({'de': a, 'para': b, 'tipo': tipo, 'forca': round(forca, 2)})

    citados = nomes([m['texto'] for m in memorias])
    for m, seus in zip(memorias, citados):
        eu = f'm{m["id"]}'
        nos[eu] = {'id': eu, 'tipo': 'memoria', 'nome': m['texto'], 'quando': m['criada'], 'privado': m['privada'],
                   'conversa': m['conversa'], 'ref': m['id']}
        tema = m['tema'].strip() or 'Geral'
        t = f't:{_tema(tema)}'
        nos.setdefault(t, {'id': t, 'tipo': 'tema', 'nome': tema})
        ligar(eu, t, 'tema')
        for nome in seus:
            n = f'n:{_chave(nome)}'
            nos.setdefault(n, {'id': n, 'tipo': 'nome', 'nome': nome})
            ligar(eu, n, 'nome')
    for d in documentos:
        eu = f'd{d["id"]}'
        nos[eu] = {'id': eu, 'tipo': 'arquivo', 'nome': d['nome'], 'quando': d['criado'], 'privado': d['privado'], 'ref': d['id']}

    # As conversas: só as que ensinaram algo ou são de um projeto. As outras seriam pontos soltos.
    projetos = {p['id']: p for p in banco.projetos()}
    do_projeto = {c: p for p in projetos for c in banco.conversas_do_projeto(p)}
    origem = {m['conversa'] for m in memorias if m['conversa'] is not None}
    for c in banco.titulos_das_conversas(origem | set(do_projeto)):
        if c['privada'] and not (privado or psia.le_conversa(c['id'], cerebro, False, c['titulo'])):
            continue
        eu = f'c{c["id"]}'
        nos[eu] = {'id': eu, 'tipo': 'conversa', 'nome': c['titulo'], 'quando': c['criada'], 'privado': c['privada'],
                   'conversa': c['id'], 'ref': c['id']}
        if (p := do_projeto.get(c['id'])) is not None:
            pj = f'p{p}'
            nos.setdefault(pj, {'id': pj, 'tipo': 'projeto', 'nome': projetos[p]['nome'], 'ref': p})
            ligar(eu, pj, 'projeto')
    for m in memorias:
        if f'c{m["conversa"]}' in nos:
            ligar(f'm{m["id"]}', f'c{m["conversa"]}', 'origem')

    vetores = {f'm{i}': v for i, v in _vetores_de('memoria', {m['id'] for m in memorias}).items()}
    vetores |= {f'd{i}': v for i, v in _dos_documentos().items() if f'd{i}' in nos}
    for a, b, s in _parecidas(vetores):
        ligar(a, b, 'parecida', s)
    return {'nos': list(nos.values()), 'ligacoes': ligacoes, 'total': len(todas), 'com_sentido': bool(vetores)}


# — o bibliotecário ————————————————————————————————————————————————————————————
def propostas() -> list[dict]:
    """O que dá pra arrumar, do mais certo pro menos. Cada uma com um id estável: a
    que ele mandou deixar assim não volta."""
    memorias = banco.memorias()
    por_id = {m['id']: m for m in memorias}
    saida: list[dict] = []

    # 1. O mesmo tema escrito de dois jeitos.
    escritos: dict[str, Counter] = defaultdict(Counter)
    for m in memorias:
        escritos[_tema(m['tema'] or 'Geral')][m['tema'] or 'Geral'] += 1
    grupos = [[c] for c in escritos]
    for i, a in enumerate(grupos):
        for b in grupos[i + 1:]:
            if a and b and len(a[0]) > 5 and SequenceMatcher(None, a[0], b[0]).ratio() >= 0.88:
                a.extend(b)
                b.clear()
    for grupo in grupos:
        jeitos = sum((escritos[c] for c in grupo), Counter())
        if len(jeitos) > 1:
            fica = jeitos.most_common(1)[0][0]
            outros = sorted(t for t in jeitos if t != fica)
            saida.append({'id': 'tema:' + '|'.join(sorted(jeitos)), 'tipo': 'temas', 'fica': fica, 'outros': outros,
                          'texto': f'O tema "{fica}" também está escrito como {", ".join(chr(34) + o + chr(34) for o in outros)}.'})

    # 2. A mesma coisa guardada duas vezes: as mesmas palavras, ou o mesmo sentido.
    vetores = _vetores_de('memoria', set(por_id))
    pares: dict[tuple[int, int], None] = {}
    vistos: dict[str, int] = {}
    for m in sorted(memorias, key=lambda m: m['id']):
        igual = re.sub(r'\W+', ' ', _chave(m['texto'])).strip()
        if igual in vistos:
            pares[(vistos[igual], m['id'])] = None
        vistos[igual] = m['id']
    ids = sorted(vetores)
    if len(ids) > 1 and len({v.shape for v in vetores.values()}) == 1:
        matriz = np.stack([vetores[i] for i in ids])
        a, b = np.where(np.triu(matriz @ matriz.T, 1) >= PISO_REPETIDA)
        for x, y in zip(a, b):
            velha, nova = por_id[ids[int(x)]], por_id[ids[int(y)]]
            # Um número diferente é outro fato: "pesa 82" e "pesa 80" são quase iguais no sentido.
            if re.findall(r'\d+', velha['texto']) == re.findall(r'\d+', nova['texto']):
                pares[(velha['id'], nova['id'])] = None
    usadas: set[int] = set()
    for velha, nova in pares:
        # Privada com aberta não se junta: a que sobra mudaria quem pode ler.
        if {velha, nova} & usadas or por_id[velha]['privada'] != por_id[nova]['privada']:
            continue
        usadas |= {velha, nova}
        saida.append({'id': f'repetida:{velha}:{nova}', 'tipo': 'repetidas', 'velha': velha, 'nova': nova,
                      'texto': f'"{por_id[velha]["texto"]}" e "{por_id[nova]["texto"]}" parecem a mesma coisa.'})

    # 3. Memória em "Geral" no meio de outras de um mesmo tema.
    com_tema = [i for i in ids if _tema(por_id[i]['tema']) not in SOLTAS]
    if len(com_tema) >= 3 and len({v.shape for v in vetores.values()}) == 1:
        matriz = np.stack([vetores[i] for i in com_tema])
        for i in ids:
            if _tema(por_id[i]['tema']) in SOLTAS and i not in usadas:
                sims = matriz @ vetores[i]
                perto = [por_id[com_tema[int(j)]]['tema'] for j in np.argsort(sims)[::-1][:3] if sims[j] >= PISO_PARECIDA]
                if len(perto) == 3 and len({_tema(t) for t in perto}) == 1:
                    saida.append({'id': f'solta:{i}:{_tema(perto[0])}', 'tipo': 'solta', 'memoria': i, 'tema': perto[0],
                                  'texto': f'"{por_id[i]["texto"]}" está em Geral e parece ser de {perto[0]}.'})

    deixadas = set(banco.ajuste(DEIXADAS) or [])
    return [p for p in saida if p['id'] not in deixadas][:PROPOSTAS_MAX]


def _achar(id_: str) -> dict:
    p = next((p for p in propostas() if p['id'] == id_), None)
    if p is None:
        raise Nao('Isso já mudou: a lista foi refeita.')
    return p


def arrumar(id_: str) -> None:
    p = _achar(id_)
    if p['tipo'] == 'temas':
        banco.trocar_tema(p['outros'], p['fica'])
    elif p['tipo'] == 'repetidas':
        banco.substituir_memoria(p['velha'], p['nova'])
    else:
        banco.tema_da_memoria(p['memoria'], p['tema'])


def deixar(id_: str) -> None:
    _achar(id_)
    banco.guardar_ajuste(DEIXADAS, [*(banco.ajuste(DEIXADAS) or []), id_][-500:])


# — pra qualquer cérebro ———————————————————————————————————————————————————————
QUANDO = re.compile(
    r'\b(ligad[oa]s? (a|com|ao|à)|liga(ç|c)(ão|ao|ões|oes)|se liga|relacionad|tem a ver com|conex(ão|ao|ões|oes)|'
    r'conhecimento em rede|segundo c(é|e)rebro|bibliotec(á|a)ri|(arruma|organiza)r? (a |as |o )?(minhas? )?(mem(ó|o)ria|conhecimento))', re.I)
PARTES = {'memoria': 'Memórias', 'arquivo': 'Arquivos', 'conversa': 'Conversas', 'projeto': 'Projetos', 'tema': 'Temas', 'nome': 'Nomes'}


def ligado_a(assunto: str, privado: bool = False, cerebro: str = '') -> str:
    """O que está a até dois passos do que bate com `assunto`, em texto."""
    r = montar(privado, cerebro)
    nos = {n['id']: n for n in r['nos']}
    procurado = _chave(assunto)
    achados = {i for i, n in nos.items() if procurado and procurado in _chave(n['nome'])}
    if not achados:
        return f'Nada guardado com "{assunto}".'
    vizinhos = defaultdict(set)
    for l in r['ligacoes']:
        # O tema junta gente demais: por ele, só se o próprio tema foi o procurado.
        if l['tipo'] != 'tema' or l['para'] in achados:
            vizinhos[l['de']].add(l['para'])
            vizinhos[l['para']].add(l['de'])
    perto = set().union(*(vizinhos[i] for i in achados)) - achados
    linhas = []
    for titulo, ids in (('Fala disso', achados), ('Ligado a isso', perto)):
        for tipo, rotulo in PARTES.items():
            do_tipo = [nos[i]['nome'] for i in sorted(ids) if nos[i]['tipo'] == tipo][:12]
            if do_tipo:
                linhas.append(f'{titulo} — {rotulo}: ' + '; '.join(do_tipo))
    return '\n'.join(linhas)


async def _ver_ligacoes(args: dict, ctx) -> str:
    if str(args.get('assunto') or '').strip():
        return ligado_a(str(args['assunto']).strip(), bool(ctx.privado), getattr(ctx, 'cerebro', ''))
    n = len(propostas())
    return (f'O bibliotecário achou {n} {"coisa" if n == 1 else "coisas"} pra arrumar na memória. Ele vê e decide uma por uma em '
            'Conhecimento, na aba Rede.') if n else 'A memória está arrumada: nada repetido, nem tema em dobro.'


FERRAMENTA = ('ver_ligacoes', 'O que se liga a um assunto, pessoa, empresa ou projeto no que o Solis guarda: memórias, arquivos, conversas e projetos. '
              'Sem assunto, diz se há memória repetida ou desarrumada.',
              {'type': 'object', 'properties': {'assunto': {'type': 'string', 'description': 'Uma palavra ou um nome: "Power BI".'}}, 'required': []}, _ver_ligacoes)
