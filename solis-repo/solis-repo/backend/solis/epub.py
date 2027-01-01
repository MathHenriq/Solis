"""O livro .epub, lido com a biblioteca padrão: é um .zip com páginas HTML e um índice.

A `página` de um .epub não existe (o texto corre conforme a tela), então o que se cita é o capítulo. O livro comprado com
proteção contra cópia (DRM) vem com o texto cifrado: diz que não dá, em vez de guardar lixo."""
import io
import posixpath
import re
import zipfile
from html.parser import HTMLParser
from urllib.parse import unquote
from xml.etree import ElementTree

# Um zip pequeno pode abrir num texto enorme: os tetos valem sobre o que sai dele.
PARTE_MAX = 10 * 1024 * 1024
TUDO_MAX = 60 * 1024 * 1024
PARTES_MAX = 3000
CURTO = 25  # palavras: a capa, a página em branco e a dos direitos não viram capítulo
# Fonte embaralhada não é DRM: o texto continua aberto.
_SO_FONTE = ('http://www.idpf.org/2008/embedding', 'http://ns.adobe.com/pdf/enc#RC')
_BLOCO = {'p', 'div', 'br', 'li', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'tr', 'td', 'th', 'section', 'blockquote', 'pre', 'hr', 'dt', 'dd', 'figcaption'}


class NaoAbre(ValueError):
    pass


class _Texto(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes, self.titulo, self._fora, self._no_titulo = [], '', 0, False

    def handle_starttag(self, tag, attrs):
        if tag in ('script', 'style', 'head', 'svg'):
            self._fora += 1
        elif tag in _BLOCO:
            self.partes.append('\n')
        if tag in ('h1', 'h2', 'h3') and not self.titulo:
            self._no_titulo = True

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'head', 'svg'):
            self._fora = max(0, self._fora - 1)
        elif tag in _BLOCO:
            self.partes.append('\n')
        if tag in ('h1', 'h2', 'h3'):
            self._no_titulo = False

    def handle_startendtag(self, tag, attrs):
        if tag in _BLOCO:
            self.partes.append('\n')

    def handle_data(self, data):
        if self._fora:
            return
        self.partes.append(data)
        if self._no_titulo:
            self.titulo += data


def _xml(dados: bytes):
    # Uma entidade definida no próprio arquivo serve pra inflar ("bilhão de risadas"), e livro nenhum precisa dela.
    if b'<!ENTITY' in dados[:20000]:
        raise NaoAbre('o livro parece estragado')
    try:
        return ElementTree.fromstring(dados)
    except ElementTree.ParseError as e:
        raise NaoAbre('o livro parece estragado') from e


def _nome(tag) -> str:
    return tag.rsplit('}', 1)[-1] if isinstance(tag, str) else ''


def _achar(raiz, nome: str) -> list:
    return [e for e in raiz.iter() if _nome(e.tag) == nome]


def ler(dados: bytes) -> dict:
    """{'nome': título e autor, 'capitulos': [(título, texto)]}."""
    try:
        z = zipfile.ZipFile(io.BytesIO(dados))
    except zipfile.BadZipFile as e:
        raise NaoAbre('o livro parece estragado') from e
    gasto = 0

    def abrir(nome: str) -> bytes | None:
        nonlocal gasto
        try:
            info = z.getinfo(nome)
        except KeyError:
            return None
        gasto += info.file_size
        if info.file_size > PARTE_MAX or gasto > TUDO_MAX:
            raise NaoAbre('o livro é grande demais pra ler')
        try:
            return z.read(info)
        except (zipfile.BadZipFile, RuntimeError, OSError, EOFError, NotImplementedError) as e:
            raise NaoAbre('o livro parece estragado') from e

    if cifra := abrir('META-INF/encryption.xml'):
        if any(m.get('Algorithm') not in _SO_FONTE for d in _achar(_xml(cifra), 'EncryptedData') for m in d if _nome(m.tag) == 'EncryptionMethod'):
            raise NaoAbre('o livro tem proteção contra cópia (DRM), e o texto vem cifrado')
    onde = abrir('META-INF/container.xml')
    raizes = _achar(_xml(onde), 'rootfile') if onde else []
    opf = raizes[0].get('full-path') if raizes else next((n for n in z.namelist() if n.endswith('.opf')), None)
    pacote = abrir(opf) if opf else None
    if not pacote:
        raise NaoAbre('o livro parece estragado')
    raiz, pasta = _xml(pacote), posixpath.dirname(opf)
    itens = {i.get('id'): i for i in _achar(raiz, 'item')}

    def caminho(href: str, de: str = pasta) -> str:
        return posixpath.normpath(posixpath.join(de, unquote(href.split('#')[0])))

    titulos = _indice(itens, raiz, caminho, abrir)
    capitulos = []
    for ref in _achar(raiz, 'itemref')[:PARTES_MAX]:
        item = itens.get(ref.get('idref'))
        if item is None or 'html' not in (item.get('media-type') or 'html') or 'nav' in (item.get('properties') or '').split():
            continue
        arquivo = caminho(item.get('href') or '')
        pagina = abrir(arquivo)
        if pagina is None:
            continue
        leitor = _Texto()
        leitor.feed(pagina.decode('utf-8-sig', errors='replace'))
        texto = re.sub(r'[ \t\r\f\v\xa0]+', ' ', ''.join(leitor.partes))
        titulo = ' '.join((titulos.get(arquivo) or leitor.titulo).split())[:120]
        if len(texto.split()) < CURTO:
            continue
        # O capítulo cortado em vários arquivos: o pedaço sem título é continuação do anterior.
        if not titulo and capitulos:
            capitulos[-1] = (capitulos[-1][0], capitulos[-1][1] + '\n' + texto)
        else:
            capitulos.append((titulo, texto))
    if not capitulos:
        raise NaoAbre('o livro não tem texto pra ler')
    meta = lambda nome: ' '.join(next((e.text for e in _achar(raiz, nome) if e.text), '').split())  # noqa: E731
    return {'nome': ', '.join(x for x in (meta('title')[:150], meta('creator')[:80]) if x), 'capitulos': capitulos}


def _indice(itens: dict, raiz, caminho, abrir) -> dict[str, str]:
    """O título de cada arquivo, pelo índice do livro (o nav do EPUB 3, ou o .ncx do 2)."""
    achados: dict[str, str] = {}
    for item in itens.values():
        tipo, do_nav = item.get('media-type') or '', 'nav' in (item.get('properties') or '').split()
        if not do_nav and 'ncx' not in tipo:
            continue
        arquivo = caminho(item.get('href') or '')
        dados = abrir(arquivo)
        if not dados:
            continue
        aqui = posixpath.dirname(arquivo)
        if do_nav:
            pares = re.findall(r'<a\b[^>]*\bhref="([^"]+)"[^>]*>(.*?)</a>', dados.decode('utf-8', errors='replace'), re.S | re.I)
        else:
            pares = [((next((c.get('src') for c in p if _nome(c.tag) == 'content'), None) or ''),
                      next((t.text or '' for lab in p if _nome(lab.tag) == 'navLabel' for t in lab), '')) for p in _achar(_xml(dados), 'navPoint')]
        for href, nome in pares:
            if href:
                leitor = _Texto()
                leitor.feed(nome)
                achados.setdefault(caminho(href, aqui), ' '.join(''.join(leitor.partes).split()))
    return achados
