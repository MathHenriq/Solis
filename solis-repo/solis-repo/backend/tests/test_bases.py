"""A base de cada um (bases.py) e o livro .epub (epub.py), 01/01/2027."""
import asyncio
import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from solis import agentes, assuntos, banco, bases, busca, conhecimento, corpo, epub, main, ollama, roteador
from solis.olhos import Contexto
from tests.test_conhecimento import pdf_com

ENCHE = ' '.join(f'palavra{i}' for i in range(40))
HTML = '<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml"><head><title>x</title><style>p{{}}</style></head><body>{}</body></html>'


def livro(capitulos: list[tuple[str, str]], drm: str = '', com_indice: bool = True, opf_extra: str = '') -> bytes:
    """Um .epub de verdade, pequeno: (título no índice, o corpo em HTML)."""
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, 'w') as z:
        z.writestr('mimetype', 'application/epub+zip')
        z.writestr('META-INF/container.xml', '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles>'
                   '<rootfile full-path="OPS/livro.opf" media-type="application/oebps-package+xml"/></rootfiles></container>')
        if drm:
            z.writestr('META-INF/encryption.xml', f'<encryption xmlns="urn:x"><EncryptedData><EncryptionMethod Algorithm="{drm}"/></EncryptedData></encryption>')
        itens = ''.join(f'<item id="c{i}" href="texto/cap%20{i}.xhtml" media-type="application/xhtml+xml"/>' for i in range(len(capitulos)))
        ordem = ''.join(f'<itemref idref="c{i}"/>' for i in range(len(capitulos)))
        z.writestr('OPS/livro.opf', f'<package xmlns="http://www.idpf.org/2007/opf" xmlns:dc="http://purl.org/dc/elements/1.1/">{opf_extra}<metadata>'
                   f'<dc:title>Força e hábito</dc:title><dc:creator>Fulana de Tal</dc:creator></metadata><manifest>{itens}'
                   + ('<item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>' if com_indice else '')
                   + f'</manifest><spine>{ordem}</spine></package>')
        if com_indice:
            z.writestr('OPS/nav.xhtml', HTML.format('<nav>' + ''.join(f'<a href="texto/cap%20{i}.xhtml#a">{t}</a>' for i, (t, _) in enumerate(capitulos) if t) + '</nav>'))
        for i, (_, corpo_) in enumerate(capitulos):
            z.writestr(f'OPS/texto/cap {i}.xhtml', HTML.format(corpo_))
    return saida.getvalue()


@pytest.fixture(autouse=True)
def sem_vetores(monkeypatch):
    async def fora(modelo, textos):
        raise ollama.OllamaIndisponivel('fora')
    monkeypatch.setattr(ollama, 'embeddings', fora)


def por(nome: str, *paginas: str, de: set[str] | None = None, privado: bool = False) -> int:
    id_ = conhecimento.adicionar(nome, pdf_com(*paginas), privado)
    if de:
        banco.guardar_bases(id_, de)
    return id_


def rodar(f, args, conversa=None, privado=False, cerebro='groq'):
    return asyncio.run(f(args, Contexto(conversa=conversa, privado=privado, cerebro=cerebro)))


# --- o livro -------------------------------------------------------------------
def test_o_epub_vira_capitulos_com_titulo_e_sem_a_capa():
    r = epub.ler(livro([('Capa', '<img src="a.png"/>'), ('O começo', f'<h1>1</h1><p>O treino &amp; a cabe&ccedil;a. {ENCHE}</p><script>x()</script>'),
                        ('', f'<p>Continua aqui. {ENCHE}</p>')]))
    assert r['nome'] == 'Força e hábito, Fulana de Tal'
    assert [t for t, _ in r['capitulos']] == ['O começo']
    texto = r['capitulos'][0][1]
    assert 'O treino & a cabeça.' in texto and 'Continua aqui.' in texto and 'x()' not in texto


def test_sem_indice_o_titulo_e_o_do_texto():
    r = epub.ler(livro([('', f'<h2>Sobre <i>dormir</i></h2><p>{ENCHE}</p>')], com_indice=False))
    assert r['capitulos'][0][0] == 'Sobre dormir'


def test_livro_com_drm_ou_estragado_diz_por_que():
    with pytest.raises(epub.NaoAbre, match='DRM'):
        epub.ler(livro([('A', ENCHE)], drm='http://www.w3.org/2001/04/xmlenc#aes128-cbc'))
    assert epub.ler(livro([('A', f'<p>{ENCHE}</p>')], drm='http://www.idpf.org/2008/embedding'))['capitulos']  # só a fonte embaralhada
    with pytest.raises(epub.NaoAbre, match='estragado'):
        epub.ler(b'nada a ver')
    with pytest.raises(epub.NaoAbre, match='estragado'):
        epub.ler(livro([('A', ENCHE)], opf_extra='<!ENTITY a "b">'))
    with pytest.raises(conhecimento.NaoLeu, match='DRM'):
        conhecimento.preparar('a.epub', livro([('A', ENCHE)], drm='x'))


def test_livro_enorme_por_dentro_e_recusado(monkeypatch):
    monkeypatch.setattr(epub, 'TUDO_MAX', 2000)
    with pytest.raises(epub.NaoAbre, match='grande demais'):
        epub.ler(livro([('A', f'<p>{ENCHE}</p>'), ('B', f'<p>{ENCHE * 5}</p>')]))


def test_o_livro_guardado_cita_o_capitulo_e_sela_os_titulos():
    id_ = conhecimento.adicionar('x.epub', livro([('Sono', f'<p>Dormir cedo ajuda a recuperar. {ENCHE}</p>'), ('Comida', f'<p>Prato colorido. {ENCHE}</p>')]))
    d = banco.documentos()[0]
    assert (d['nome'], d['paginas'], d['livro'], d['tipo']) == ('Força e hábito, Fulana de Tal', 2, True, 'nota')
    _, trechos = asyncio.run(busca.contexto('dormir cedo ajuda a recuperar', 0))
    assert ollama._fonte(trechos[0]) == 'Força e hábito, Fulana de Tal, “Sono”'
    banco.marcar_documento_privado(id_, True)
    assert 'Sono' not in banco._con().execute('SELECT titulos FROM capitulos').fetchone()[0]
    assert banco.documentos_curtos()[0]['capitulos'] == ['Sono', 'Comida']
    banco.marcar_documento_privado(id_, False)
    assert 'Sono' in banco._con().execute('SELECT titulos FROM capitulos').fetchone()[0]


# --- de quem é ------------------------------------------------------------------
def test_cada_um_le_a_propria_base_e_o_que_e_de_todos():
    a = banco.criar_agente('Coach', 'Treinador', 'Ajuda no treino.', equipe='ed')
    do_ed = por('ed.pdf', 'agachamento pesado com barra', de={'ed'})
    do_coach = por('coach.pdf', 'agachamento leve com barra', de={f'a{a["id"]}'})
    geral = por('geral.pdf', 'agachamento comum com barra')
    def quais(quem):
        return {t['documento'] for t in asyncio.run(busca.contexto('agachamento com barra', 0, quem=quem))[1]}
    assert quais(None) == {do_ed, do_coach, geral}
    assert quais({'ed'}) == {do_ed, geral}
    assert quais({'eva'}) == {geral}
    assert quais(bases.de_quem_responde(None, a)) == {do_ed, do_coach, geral}  # o da equipe do Ed lê a base do Ed


def test_quem_responde_sai_da_conversa():
    a = banco.criar_agente('Coach', 'Treinador', 'Ajuda no treino.')
    c = banco.nova_conversa()
    assert bases.de_quem_responde(c) is None
    banco.guardar_personalidade(c, 'eva')
    assert bases.de_quem_responde(c) == {'eva'}
    d = banco.nova_conversa()
    banco.abrir_vez(a['id'], d, None)
    assert bases.de_quem_responde(d) == {f'a{a["id"]}'}


def test_a_base_dele_vem_primeiro_e_com_piso_mais_baixo():
    dele = por('dele.pdf', *(f'corrida de rua parte {n}' for n in range(6)), de={'ed'})
    outras = [por(f'o{n}.pdf', f'corrida de rua outra {n}') for n in range(4)]
    de = banco.documento_do_trecho(None)
    pontos = [(i, 0.9 if d in outras else 0.42) for i, d in de.items()]
    pontos.sort(key=lambda p: -p[1])
    escolhidos = [de[i] for i in bases.escolher(pontos, {'ed'}, 4, 0.5)]
    assert escolhidos[:4] == [dele] * 4 and len(escolhidos) == 6
    assert dele not in [de[i] for i in bases.escolher(pontos, None, 4, 0.5)]  # o Solis usa o piso de sempre


def test_a_nota_e_a_ferramenta_vao_so_pra_quem_tem_base():
    c = banco.nova_conversa()
    banco.guardar_personalidade(c, 'ed')
    assert bases.nota(bases.de_quem_responde(c)) == '' and 'fontes' not in roteador._assuntos('tudo certo?', c, [])
    por('Treino de força.pdf', 'supino', de={'ed'})
    por('Diário.pdf', 'segredo', de={'ed'}, privado=True)
    nota = bases.nota(bases.de_quem_responde(c))
    assert 'Treino de força.pdf' in nota and 'Diário' not in nota
    assert 'fontes' in roteador._assuntos('tudo certo?', c, [])
    a = banco.criar_agente('Coach', 'Treinador', 'Ajuda.', equipe='ed')
    assert 'fontes' in agentes.assuntos_de(a, 'monta um plano')


def test_apagar_o_agente_devolve_a_base_pra_todos():
    a = banco.criar_agente('Coach', 'Treinador', 'Ajuda no treino.')
    por('a.pdf', 'texto', de={f'a{a["id"]}'})
    banco.apagar_agente(a['id'])
    assert banco.bases() == {} and len(banco.documentos()) == 1


# --- a ferramenta -----------------------------------------------------------------
def test_consultar_procura_le_as_paginas_e_lista():
    c = banco.nova_conversa()
    por('Manual do sono.pdf', 'a rotina da noite comeca cedo', 'a luz azul atrapalha o sono', 'o cafe da tarde tambem')
    achou = rodar(bases.consultar, {'busca': 'luz azul sono'}, c)
    assert '[Manual do sono.pdf, pág. 2]' in achou and 'luz azul atrapalha' in achou and 'FONTE' in achou
    lido = rodar(bases.consultar, {'fonte': 'manual do sono', 'pagina': 2}, c)
    assert 'luz azul' in lido and 'cafe da tarde' in lido and 'rotina da noite' not in lido
    assert 'Manual do sono.pdf (3 páginas)' in rodar(bases.consultar, {}, c)
    assert 'Não achei a fonte' in rodar(bases.consultar, {'fonte': 'outro', 'busca': 'x'}, c)
    assert 'Nada sobre' in rodar(bases.consultar, {'busca': 'foguete espacial'}, c)


def test_ler_para_no_limite_e_diz_onde_continuar(monkeypatch):
    monkeypatch.setattr(bases, 'LER_MAX', 60)
    por('m.pdf', 'primeira pagina com algum texto dentro', 'segunda pagina com algum texto dentro')
    assert 'peça pagina=2' in rodar(bases.consultar, {'fonte': 'm.pdf'})


def test_a_base_dos_outros_e_o_privado_nao_saem():
    c = banco.nova_conversa()
    banco.guardar_personalidade(c, 'eva')
    por('ed.pdf', 'carga maxima do treino', de={'ed'})
    por('exame.pdf', 'resultado do exame de sangue', privado=True)
    lista = rodar(bases.consultar, {}, c, cerebro='openrouter')
    assert 'ed.pdf' not in lista and 'exame' not in lista
    assert 'Nada sobre' in rodar(bases.consultar, {'busca': 'exame de sangue'}, c, cerebro='openrouter')
    assert 'exame.pdf' in rodar(bases.consultar, {'busca': 'exame de sangue'}, c, cerebro='local')


def test_guardar_pela_conversa(monkeypatch, tmp_path):
    monkeypatch.setattr(main, 'no_fundo', lambda t: t.close())
    c = banco.nova_conversa()
    anexo = asyncio.run(main._guardar_anexo(pdf_com('dormir bem'), 'Sono.pdf'))
    assert rodar(bases.guardar, {'fonte': anexo['caminho'], 'de_quem': 'do Ed'}, c) == 'Guardei "Sono.pdf" na base de Ed.'
    assert list(banco.bases().values()) == [{'ed'}]
    assert rodar(bases.guardar, {'fonte': 'sono', 'de_quem': 'Eva'}, c).endswith('na base de Eva.')
    assert list(banco.bases().values()) == [{'ed', 'eva'}]
    assert 'não conheço' in rodar(bases.guardar, {'fonte': 'sono', 'de_quem': 'Beltrano'}, c)
    assert 'não achei' in rodar(bases.guardar, {'fonte': '/etc/passwd'}, c)


def test_so_guarda_o_endereco_que_ele_mandou(monkeypatch):
    monkeypatch.setattr(main, 'no_fundo', lambda t: t.close())
    async def baixar(url):
        return url, 'text/html', b''
    monkeypatch.setattr(conhecimento, 'baixar', baixar)
    monkeypatch.setattr(conhecimento, 'preparar_pagina', lambda *a: ('Página', {**conhecimento.preparar('a.txt', b'um texto'), 'url': a[0]}))
    c = banco.nova_conversa()
    banco.adicionar(c, 'solis', 'Achei https://exemplo.com/x')
    assert 'ele mesmo mandou' in rodar(bases.guardar, {'fonte': 'https://exemplo.com/x'}, c)
    banco.adicionar(c, 'pessoa', 'guarda https://exemplo.com/x pra mim')
    assert rodar(bases.guardar, {'fonte': 'https://exemplo.com/x'}, c) == 'Guardei "Página" no Conhecimento.'


@pytest.mark.parametrize('frase, sim', [
    ('o que o livro fala sobre sono?', True), ('em que página está isso?', True), ('põe esse PDF na base do Ed', True),
    ('que fontes você tem?', True), ('marca dentista sexta às 15h', False), ('abre a página do banco', False), ('bom dia', False)])
def test_quando_a_ferramenta_vai(frase, sim):
    assert ('fontes' in assuntos.do_pedido(frase)) is sim


def test_toda_ferramenta_da_base_esta_no_corpo():
    assert {'consultar_fontes', 'guardar_fonte'} <= {f.nome for f in corpo.DO_SOLIS}
    assert corpo.do_modulo('fontes') == {'consultar_fontes', 'guardar_fonte'}


# --- as rotas ---------------------------------------------------------------------
def test_as_rotas():
    a = banco.criar_agente('Coach', 'Treinador', 'Ajuda no treino.')
    dono = f'a{a["id"]}'
    with TestClient(main.app) as c:
        assert {'id': dono, 'nome': 'Coach'} in c.get('/conhecimento/donos').json()['donos']
        assert c.post('/conhecimento?nome=a.pdf&dono=a999', content=pdf_com('oi')).status_code == 400
        d = c.post(f'/conhecimento?nome=a.pdf&dono={dono}', content=pdf_com('oi')).json()['documento']
        assert d['donos'] == [dono]
        # O mesmo arquivo na base de outro: passa a ser dos dois, em vez de "já existe".
        assert c.post('/conhecimento?nome=a.pdf&dono=ed', content=pdf_com('oi')).json()['documento']['donos'] == [dono, 'ed']
        assert c.post('/conhecimento?nome=a.pdf', content=pdf_com('oi')).status_code == 409
        assert next(x for x in c.get('/agentes').json()['agentes'] if x['id'] == a['id'])['base'] == [{'id': d['id'], 'nome': 'a.pdf'}]
        assert c.put(f'/conhecimento/{d["id"]}/donos', json={'donos': []}).json()['documento']['donos'] == []
        assert c.put('/conhecimento/999/donos', json={'donos': []}).status_code == 404
        assert c.put(f'/conhecimento/{d["id"]}/donos', json={'donos': ['ninguem']}).status_code == 400
