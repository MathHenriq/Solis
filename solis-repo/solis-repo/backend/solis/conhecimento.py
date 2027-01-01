"""Conhecimento: os arquivos que o Matheus entrega pro Solis ler.

Cada arquivo vira texto, o texto é cortado em trechos, e cada trecho vira um
vetor (busca.indexar_pendentes) — o mesmo caminho das memórias. Na hora de
responder, os trechos mais ligados à mensagem entram no pedido com o nome do
arquivo e a página.

Formatos: PDF (pela pypdf, Python puro), livro .epub (epub.py: cita o capítulo), texto (.md, .txt) e página web (pela
trafilatura, que tira só o conteúdo principal — sem menu, rodapé e anúncio; o
parser HTML da biblioteca padrão traria tudo junto). Página escaneada não tem
texto — é imagem: entra na fila do OCR (ocr.py), que a lê em segundo plano.

O arquivo original não é copiado: fica onde está. O Solis guarda o texto
extraído, que é o que ele usa — a exceção é o PDF com página escaneada, guardado
só até o OCR ler a última.
"""
import hashlib
import io
import re
from pathlib import PurePath
from urllib.parse import unquote, urlsplit

import httpx

from . import banco, epub

TEXTO = {'.md', '.markdown', '.txt'}
PDF = {'.pdf'}
LIVRO = {'.epub'}
TAMANHO_MAX = 50 * 1024 * 1024
PAGINA_MAX = 15 * 1024 * 1024
TIMEOUT_PAGINA = httpx.Timeout(20.0, connect=8.0)
# Nome genérico de cliente: nada que identifique o Matheus vai pro site.
NAVEGADOR = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Solis/0.1'

# Trechos de ~200 palavras, com 40 de sobra entre um e o próximo: uma ideia que
# cai na emenda continua inteira em algum dos dois. ~200 palavras cabem com
# folga no modelo de embeddings e são o bastante pra ter sentido sozinhas.
PALAVRAS = 200
SOBRA = 40


class NaoLeu(Exception):
    """O arquivo não pôde virar texto. A mensagem diz por quê, pra tela."""


def tipo_de(nome: str) -> str | None:
    ext = PurePath(nome).suffix.lower()
    # O livro é guardado como nota com capítulos: a coluna `tipo` só aceita os três de sempre.
    return 'pdf' if ext in PDF else 'nota' if ext in TEXTO | LIVRO else None


def _limpo(texto: str) -> str:
    # Hifenização de fim de linha do PDF ("informa-\nção") e espaços em sobra.
    texto = re.sub(r'(\w)-\n(\w)', r'\1\2', texto)
    return ' '.join(texto.split())


# Menos que isto de texto numa página com imagem = página escaneada. Scanner que
# já faz OCR põe o texto por baixo da imagem: essa página lê direto, sem fila.
TEXTO_MINIMO = 20


def _tem_imagem(pagina) -> bool:
    try:
        return len(pagina.images) > 0
    except Exception:  # recurso quebrado na página: sem imagem que dê pra ler
        return False


def _paginas_pdf(dados: bytes) -> list[tuple[str, bool]]:
    """(texto, é escaneada) de cada página."""
    from pypdf import PdfReader
    from pypdf.errors import PdfReadError

    try:
        leitor = PdfReader(io.BytesIO(dados))
        if leitor.is_encrypted:
            try:
                leitor.decrypt('')  # muitos PDFs "protegidos" abrem sem senha
            except Exception:
                raise NaoLeu('o PDF tem senha') from None
        paginas = []
        for p in leitor.pages:
            texto = p.extract_text() or ''
            paginas.append((texto, len(texto.strip()) < TEXTO_MINIMO and _tem_imagem(p)))
        return paginas
    except NaoLeu:
        raise
    except (PdfReadError, ValueError, KeyError, OSError) as e:
        raise NaoLeu('o PDF está corrompido ou não é um PDF') from e


def _texto(dados: bytes) -> str:
    for codificacao in ('utf-8-sig', 'cp1252'):
        try:
            return dados.decode(codificacao)
        except UnicodeDecodeError:
            continue
    raise NaoLeu('o texto não está em UTF-8 nem em Windows-1252')


def citar(t: dict) -> str:
    """De onde veio um trecho, pra ele conferir no original: o nome com a página, o capítulo ou o endereço."""
    if t.get('url'):
        return f'{t["nome"]}, {t["url"]}'
    if not (n := t.get('pagina')):
        return t['nome']
    if caps := t.get('capitulos'):
        titulo = caps[n - 1] if 0 < n <= len(caps) else ''
        return f'{t["nome"]}, {f"“{titulo}”" if titulo else f"parte {n}"}'
    return f'{t["nome"]}, pág. {n}'


def cortar(texto: str) -> list[str]:
    palavras = texto.split()
    if len(palavras) <= PALAVRAS:
        return [' '.join(palavras)] if palavras else []
    passo = PALAVRAS - SOBRA
    return [' '.join(palavras[i : i + PALAVRAS]) for i in range(0, len(palavras) - SOBRA, passo)]


def ler(nome: str, dados: bytes) -> tuple[str, int | None, list[tuple[int | None, str]], list[int]]:
    """(tipo, páginas, trechos como (página, texto), páginas escaneadas que
    esperam o OCR). NaoLeu se não deu."""
    tipo = tipo_de(nome)
    if tipo is None:
        raise NaoLeu('o Solis lê PDF, livro .epub, .md e .txt')
    if len(dados) > TAMANHO_MAX:
        raise NaoLeu('o arquivo passa de 50 MB')
    if tipo == 'pdf':
        paginas = _paginas_pdf(dados)
        escaneadas = [n for n, (_, imagem) in enumerate(paginas, 1) if imagem]
        trechos = [
            (n, t) for n, (texto, imagem) in enumerate(paginas, 1) if not imagem for t in cortar(_limpo(texto))
        ]
        if not trechos and not escaneadas:
            raise NaoLeu('o PDF não tem texto nem imagem pra ler')
        return tipo, len(paginas), trechos, escaneadas
    if PurePath(nome).suffix.lower() in LIVRO:
        return tipo, *_livro(dados)[1:], []
    trechos = [(None, t) for t in cortar(_limpo(_texto(dados)))]
    if not trechos:
        raise NaoLeu('o arquivo está vazio')
    return tipo, None, trechos, []


def _livro(dados: bytes) -> tuple[dict, int, list[tuple[int | None, str]]]:
    try:
        lido = epub.ler(dados)
    except epub.NaoAbre as e:
        raise NaoLeu(str(e)) from e
    return lido, len(lido['capitulos']), [(n, t) for n, (_, texto) in enumerate(lido['capitulos'], 1) for t in cortar(_limpo(texto))]


def preparar(nome: str, dados: bytes) -> dict:
    """A parte lenta (ler o PDF), sem tocar no banco — pode rodar numa thread.

    O banco NÃO pode ser escrito daqui: a conexão é uma só, e escrever de
    várias threads ao mesmo tempo embaralha as transações (visto ao mandar
    seis arquivos juntos: "cannot commit - no transaction is active", e
    documento guardado sem os trechos)."""
    if PurePath(nome).suffix.lower() in LIVRO and len(dados) <= TAMANHO_MAX:
        livro, paginas, trechos = _livro(dados)
        return {'tipo': 'nota', 'paginas': paginas, 'trechos': trechos, 'escaneadas': [], 'tamanho': len(dados),
                'hash': hashlib.sha256(dados).hexdigest(), 'original': None, 'nome': livro['nome'] or None,
                'capitulos': [titulo for titulo, _ in livro['capitulos']]}
    tipo, paginas, trechos, escaneadas = ler(nome, dados)
    return {'tipo': tipo, 'paginas': paginas, 'trechos': trechos, 'escaneadas': escaneadas,
            'tamanho': len(dados), 'hash': hashlib.sha256(dados).hexdigest(),
            # O PDF fica guardado só se o OCR ainda vai precisar dele.
            'original': dados if escaneadas else None}


def guardar(nome: str, lido: dict, privado: bool = False) -> int:
    """A parte do banco — na mesma thread de todo o resto do servidor."""
    return banco.adicionar_documento(
        lido.get('nome') or nome, lido['tipo'], lido['paginas'], lido['tamanho'], lido['hash'], lido['trechos'], privado,
        url=lido.get('url'), escaneadas=lido.get('escaneadas'), original=lido.get('original'), capitulos=lido.get('capitulos'),
    )


def adicionar(nome: str, dados: bytes, privado: bool = False) -> int:
    """Lê e guarda. Devolve o id. NaoLeu ou banco.Duplicado se não entrou."""
    return guardar(nome, preparar(nome, dados), privado)


# — Página web ————————————————————————————————————————————————————————————————

def _endereco(url: str) -> str:
    url = url.strip()
    if not re.match(r'^https?://', url, re.I):
        # "fastapi.tiangolo.com/tutorial" colado sem o https:// é o mais comum.
        if re.match(r'^[\w-]+(\.[\w-]+)+(/|$)', url):
            url = 'https://' + url
        else:
            raise NaoLeu('o endereço precisa ser de uma página (https://...)')
    return url


async def baixar(url: str, transporte: httpx.AsyncBaseTransport | None = None) -> tuple[str, str, bytes]:
    """(endereço final, tipo do conteúdo, corpo). NaoLeu se não deu."""
    url = _endereco(url)
    try:
        async with httpx.AsyncClient(
            timeout=TIMEOUT_PAGINA, follow_redirects=True, transport=transporte, headers={'User-Agent': NAVEGADOR}
        ) as c:
            async with c.stream('GET', url) as r:
                if r.status_code >= 400:
                    raise NaoLeu(f'o site respondeu {r.status_code}' + (' (precisa de login?)' if r.status_code in (401, 403) else ''))
                corpo = bytearray()
                async for parte in r.aiter_bytes():
                    corpo += parte
                    if len(corpo) > PAGINA_MAX:
                        raise NaoLeu('a página passa de 15 MB')
                return str(r.url), r.headers.get('content-type', ''), bytes(corpo)
    except httpx.HTTPError as e:
        raise NaoLeu('não consegui abrir o endereço (sem internet, ou o site está fora)') from e


def _titulo(texto: str | None) -> str | None:
    # "Background Tasks¶": o ¶ e o # são âncoras de documentação, não título.
    texto = ' '.join((texto or '').split()).strip(' ¶#|-–—')
    return texto[:200] or None


_SEM_SCRIPTS = re.compile(r'<(script|style|svg|noscript)\b[^>]*>.*?</\1\s*>', re.S | re.I)
LEVE_MAX = 1_500_000  # caracteres do HTML (já sem os scripts) que vão pra trafilatura


def preparar_pagina(url: str, tipo_conteudo: str, corpo: bytes) -> tuple[str, dict]:
    """(nome, preparado) — o mesmo `preparado` de preparar(). Roda numa thread."""
    caminho = urlsplit(url)
    if 'pdf' in tipo_conteudo or caminho.path.lower().endswith('.pdf'):
        nome = unquote(PurePath(caminho.path).name) or caminho.netloc
        lido = preparar(nome if nome.lower().endswith('.pdf') else f'{nome}.pdf', corpo)
        return nome, lido
    if 'html' not in tipo_conteudo and 'text/plain' not in tipo_conteudo:
        raise NaoLeu('o endereço não é uma página nem um PDF')

    import trafilatura

    html = corpo.decode('utf-8', errors='replace')
    # Os scripts, estilos e desenhos saem antes (21/11/2026, medido): a trafilatura
    # ignora eles, mas paga pra percorrer — o mesmo texto do g1 em 0,7 s em vez de
    # 2,7 s, e uma página de loja de 3,5 MB levou 40 s. E um teto no que sobra.
    leve = _SEM_SCRIPTS.sub(' ', html)[:LEVE_MAX]
    texto = trafilatura.extract(leve, url=url, include_comments=False, include_tables=True, favor_recall=True)
    trechos = [(None, t) for t in cortar(_limpo(texto or ''))]
    if not trechos:
        raise NaoLeu('não achei texto na página (pode pedir login ou ser montada por JavaScript)')
    # O título pode estar no JSON-LD (um script): no original, se não for enorme.
    meta = trafilatura.extract_metadata(html if len(html) <= LEVE_MAX else leve, default_url=url)
    nome = _titulo(meta.title if meta else None) or f'{caminho.netloc}{caminho.path}'.rstrip('/')
    return nome, {
        'tipo': 'web', 'paginas': None, 'trechos': trechos, 'tamanho': len(corpo),
        # O endereço é a identidade da página (o conteúdo muda com o tempo):
        # a mesma página não entra duas vezes.
        'hash': hashlib.sha256(f'url:{url}'.encode()).hexdigest(), 'url': url,
    }
