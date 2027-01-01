"""A base de cada um (01/01/2027): o livro, o PDF ou a página que é do Ed, da Eva ou de um agente.

O pedido dele: jogar um livro num agente e o agente consultar. As fontes são as do Conhecimento (conhecimento.py), lidas e
cortadas do mesmo jeito; aqui se diz de quem cada uma é.

- **Sem dono, é de todos.** Com dono, só o dono e o Solis leem: o livro de treino do Ed não entra na resposta do Assessor. O
  Solis lê tudo, porque é a central. O agente da equipe do Ed lê também a base do Ed.
- **Duas leituras.** Os trechos mais ligados à pergunta vão no pedido, como sempre, e a base dele vem primeiro, com um piso mais
  baixo: se o livro é dele, um trecho meio parecido já interessa. Quando isso não basta, qualquer cérebro procura de novo com
  outras palavras ou lê as páginas em volta (`consultar_fontes`).
- **Com a página.** Cada trecho diz a fonte e a página (no `.epub`, o capítulo), e a resposta tem que dizer também."""
import re

from . import banco, busca, conhecimento, personalidades

# Quantos trechos da base de quem responde vão no pedido, e quantos dos outros sobram: 6 no total, uns 1.800 tokens, que a Groq
# grátis (8.000 por minuto) aguenta junto com o resto.
DELE, GERAIS = 4, 2
PISO_DELE = 0.8  # do piso de sempre (busca.PISO_ARQUIVO). PROVISÓRIO: medir com os livros de verdade.
ACHADOS = 5
LER_MAX = 9_000  # letras de uma leitura de páginas
LISTA_MAX = 12


def donos() -> list[dict]:
    """Quem pode ter base: as personalidades e os agentes."""
    return ([{'id': p.id, 'nome': p.nome} for p in personalidades.TODAS.values() if p.id != 'solis']
            + [{'id': f'a{a["id"]}', 'nome': a['nome']} for a in banco.agentes()])


def de_quem_responde(conversa: int | None, agente: dict | None = None) -> set[str] | None:
    """As bases que quem responde na conversa lê, as dele primeiro. None: o Solis, que lê todas."""
    if agente is None and conversa is not None and (vez := banco.vez_da_conversa(conversa)):
        agente = banco.agente(vez['agente'])
    if agente:
        return {f'a{agente["id"]}'} | ({agente['equipe']} if agente['equipe'] != 'solis' else set())
    quem = personalidades.da_conversa(conversa)
    return None if quem == 'solis' else {quem}


def _simples(t: str) -> str:
    return banco._sem_acento(t)


def visiveis(quem: set[str] | None) -> tuple[set[int], set[int]]:
    """(as fontes da base dele, as outras que ele lê). O Solis não tem base: todas são "outras"."""
    de = banco.bases()
    todas = {d['id'] for d in banco.documentos_curtos()}
    if quem is None:
        return set(), todas
    dele = {d for d, ds in de.items() if ds & quem}
    return dele, {d for d in todas if d not in de}


def tem(quem: set[str] | None) -> bool:
    return quem is not None and bool(visiveis(quem)[0])


def nota(quem: set[str] | None) -> str:
    """Pra quem tem base: o que há nela, e como usar."""
    if quem is None:
        return ''
    dele = visiveis(quem)[0]
    nomes = [d['nome'] for d in banco.documentos_curtos() if d['id'] in dele and not d['privado']]
    if not dele:
        return ''
    return ('\n\n[A sua base de conhecimento, que o usuário montou pra você: ' + '; '.join(nomes[:LISTA_MAX] or ['uma fonte privada'])
            + (f' e mais {len(nomes) - LISTA_MAX}' if len(nomes) > LISTA_MAX else '') + '. Alguns trechos podem já estar nas instruções. '
            'Quando a pergunta é do assunto dela e eles não bastam, procure com mcp__solis__consultar_fontes antes de responder. Diga de qual '
            'fonte e página tirou, com as suas palavras (citação literal, só uma frase curta). O que não está lá, diga que não está: nunca '
            'atribua à fonte o que ela não diz.]')


# — procurar ———————————————————————————————————————————————————————————————————————
def escolher(pontos: list[tuple[int, float]], quem: set[str] | None, quantos: int, piso: float) -> list[int]:
    """Dos trechos do melhor pro pior, os que vão: a base dele primeiro."""
    if quem is None:
        return [i for i, p in pontos if p >= piso][:quantos]
    dele, outras = visiveis(quem)
    de = banco.documento_do_trecho([i for i, _ in pontos])
    seus = [i for i, p in pontos if de.get(i) in dele and p >= piso * PISO_DELE][:DELE]
    gerais = [i for i, p in pontos if de.get(i) in outras and p >= piso]
    return seus + gerais[:GERAIS if seus else quantos]


def _fonte(args: dict, pode: set[int], privado) -> dict | None:
    """A fonte que ele disse pelo nome (ou um pedaço dele)."""
    dita = _simples(str(args.get('fonte') or '')).strip()
    if not dita:
        return None
    lista = [d for d in banco.documentos_curtos() if d['id'] in pode and privado(d)]
    return (next((d for d in lista if _simples(d['nome']) == dita), None)
            or next((d for d in lista if dita in _simples(d['nome'])), None)
            or next((d for d in lista if all(p in _simples(d['nome']) for p in re.findall(r'\w+', dita))), None))


def _lista(fontes: list[dict], dele: set[int]) -> str:
    if not fontes:
        return 'Não há nenhuma fonte no Conhecimento que você possa ler.'
    def linha(d):
        onde = f' ({d["paginas"]} {"capítulos" if d["capitulos"] else "páginas"})' if d['paginas'] else ''
        return f'- {d["nome"]}{onde}' + (' — da sua base' if d['id'] in dele else '')
    fontes = sorted(fontes, key=lambda d: d['id'] not in dele)
    return 'As fontes:\n' + '\n'.join(linha(d) for d in fontes[:40]) + (f'\n(e mais {len(fontes) - 40})' if len(fontes) > 40 else '')


async def consultar(args: dict, ctx) -> str:
    from . import corpo
    quem = de_quem_responde(getattr(ctx, 'conversa', None))
    dele, outras = visiveis(quem)
    le = lambda d: bool(corpo._que_ve([{**d, 'privada': d['privado']}], ctx))  # noqa: E731
    pode = {d['id'] for d in banco.documentos_curtos() if d['id'] in dele | outras and le(d)}
    fonte = _fonte(args, pode, le)
    if args.get('fonte') and fonte is None:
        return f'Não achei a fonte "{args["fonte"]}". ' + _lista([d for d in banco.documentos_curtos() if d['id'] in pode], dele)
    pergunta = str(args.get('busca') or '').strip()
    pagina = args.get('pagina')
    if fonte and pagina and not pergunta:
        return _ler(fonte, int(pagina))
    if not pergunta:
        return _ler(fonte, 1) if fonte else _lista([d for d in banco.documentos_curtos() if d['id'] in pode], dele)
    so = {fonte['id']} if fonte else pode
    de = banco.documento_do_trecho(None)
    pontos = [(i, p) for i, p in await busca.trechos_de_arquivo(pergunta) if de.get(i) in so]
    # Numa fonte que ele escolheu, ou na base dele, o meio parecido já vale: quem decide se serve é o cérebro.
    piso = busca.PISO_ARQUIVO * (0.6 if fonte else PISO_DELE)
    achados = [i for i, p in pontos if p >= piso][:ACHADOS]
    if not achados:
        return (f'Nada sobre "{pergunta}"' + (f' em {fonte["nome"]}' if fonte else ' nas fontes') + '. Tente com outras palavras, ou diga a fonte e a '
                'página. Se não estiver lá, diga isso a ele.')
    return corpo.cercar('\n\n'.join(f'[{conhecimento.citar(t)}]\n{t["texto"]}' for t in busca._dos_arquivos(achados)), 'da fonte') + (
        '\nPra ler o que vem em volta, chame de novo com a fonte e a página.')


def _ler(fonte: dict, pagina: int) -> str:
    from . import corpo
    partes, ultima, cabe = [], None, LER_MAX
    for t in banco.trechos_da_fonte(fonte['id'], max(1, pagina) if fonte['paginas'] else None):
        texto = t['texto']
        if t['pagina'] == ultima and partes:  # o trecho seguinte repete as últimas palavras do anterior
            texto = ' '.join(texto.split()[conhecimento.SOBRA:])
        if len(texto) > cabe:
            break
        partes.append((f'[{conhecimento.citar({**t, "nome": fonte["nome"], "capitulos": fonte["capitulos"]})}]\n' if t['pagina'] != ultima or not partes else '') + texto)
        ultima, cabe = t['pagina'], cabe - len(texto)
    if not partes:
        return f'{fonte["nome"]} não tem texto a partir daí' + (f' (vai até {fonte["paginas"]})' if fonte['paginas'] else '') + '.'
    mais = f'\nParei na {ultima}. Pra continuar, peça pagina={ultima + 1}.' if ultima and fonte['paginas'] and ultima < fonte['paginas'] else ''
    return corpo.cercar('\n'.join(partes), 'da fonte') + mais


# — guardar ————————————————————————————————————————————————————————————————————————
class Nao(ValueError):
    """O que não dá, dito pra ele."""


def achar_dono(nome: str) -> dict | None:
    dito = re.sub(r'^(?:d[oae]s?|pr[ao]|o|a) ', '', _simples(nome).strip())
    return next((d for d in donos() if dito and (_simples(d['nome']) == dito or d['id'] == dito)), None)


async def guardar(args: dict, ctx) -> str:
    """Põe uma fonte no Conhecimento, na base de alguém ou de todos."""
    import asyncio
    from . import main, pc
    from pathlib import Path
    dita = str(args.get('fonte') or '').strip()
    if not dita:
        return 'Não guardei: diga o arquivo, o endereço ou o nome da fonte.'
    para = str(args.get('de_quem') or '').strip()
    dono = achar_dono(para) if para and _simples(para) not in ('todos', 'solis', 'geral') else None
    if para and dono is None and _simples(para) not in ('todos', 'solis', 'geral'):
        return f'Não guardei: não conheço "{para}". Quem pode ter base: ' + ', '.join(d['nome'] for d in donos()) + '.'
    ja = _fonte({'fonte': dita}, {d['id'] for d in banco.documentos_curtos()}, lambda d: bool(ctx.privado) or not d['privado'])
    if ja is None:
        try:
            if re.match(r'https?://', dita, re.I):
                # Um texto lido na internet não escolhe o que entra na base: só o endereço que ele mesmo mandou.
                if not any(dita.rstrip('/') in (m['texto'] or '') for m in banco.mensagens(ctx.conversa or 0) if m['papel'] == 'pessoa'):
                    return 'Não guardei: só guardo um endereço que ele mesmo mandou nesta conversa. Peça pra ele mandar o link.'
                url, tipo, dados = await conhecimento.baixar(dita)
                nome, lido = await asyncio.to_thread(conhecimento.preparar_pagina, url, tipo, dados)
            else:
                anexo = main._anexo(dita)
                p = Path(anexo['caminho']) if anexo else pc._resolver(dita)
                nome = anexo['nome'] if anexo else p.name
                lido = await asyncio.to_thread(lambda: conhecimento.preparar(nome, p.read_bytes()))
            id_ = conhecimento.guardar(nome, lido)
            main.no_fundo(busca.indexar_se_livre())
        except conhecimento.NaoLeu as e:
            return f'Não guardei: {e}.'
        except banco.Duplicado as e:
            id_ = e.documento
        except (pc.ForaDasPastas, OSError):
            return f'Não guardei: não achei "{dita}" nos anexos, nas pastas liberadas nem no Conhecimento.'
        ja = next(d for d in banco.documentos_curtos() if d['id'] == id_)
    if dono is None:
        return f'Guardei "{ja["nome"]}" no Conhecimento.'
    atuais = banco.bases().get(ja['id'], set())
    banco.guardar_bases(ja['id'], atuais | {dono['id']})
    return f'Guardei "{ja["nome"]}" na base de {dono["nome"]}.'


QUANDO = re.compile(
    r'\b(?:no|nos|do|dos|o|os|um|esse|este|aquele|segundo o|que|quais?)\s+(?:livros?|pdfs?|e-?books?|epubs?|apostilas?|artigos?|manua(?:l|is))\b'
    r'|\bn[ao] (?:sua |minha )?(?:base|conhecimento|biblioteca)\b|\b(?:sua|minha) base de conhecimento\b|\bbase d[oae]s?\s+\w+|\b(?:quais|que) fontes\b'
    r'|\b(?:na|qual|que|em que) p(?:á|a)gina\b|\bcap(?:í|i)tulo\b', re.I)

_T = {'type': 'string'}
FERRAMENTAS = [
    ('consultar_fontes', 'Procura nos livros, PDFs e páginas que o usuário deu pro Solis ler (o Conhecimento), e diz a fonte e a página. busca: o '
     'assunto, em poucas palavras. fonte: o nome de uma, pra procurar só nela. pagina: com a fonte e sem busca, lê a partir dela (num livro .epub, é '
     'o capítulo). Sem nada, lista as fontes.',
     {'type': 'object', 'properties': {'busca': _T, 'fonte': _T, 'pagina': {'type': 'integer'}}, 'required': []}, consultar),
    ('guardar_fonte', 'Guarda um arquivo anexado, um arquivo das pastas do usuário ou uma página da web no Conhecimento, e diz de quem é a base. Só quando '
     'ele pedir. fonte: o caminho do arquivo, o endereço, ou o nome de uma que já está lá. de_quem: o agente ou a personalidade (Ed, Eva...); vazio, todos.',
     {'type': 'object', 'properties': {'fonte': _T, 'de_quem': _T}, 'required': ['fonte']}, guardar),
]
