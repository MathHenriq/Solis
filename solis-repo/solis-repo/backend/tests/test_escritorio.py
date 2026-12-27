"""O LibreOffice do Solis (solis/escritorio.py): baixar sozinho do site oficial
com o hash conferido, converter sem escrever por cima, recalcular com o voltar
atrás, e as ferramentas pra qualquer cérebro. O LibreOffice de verdade não roda
aqui: o _executar é trocado por um que escreve o arquivo (a medição de verdade,
no PC do Matheus, está no README). O site é um servidor local; a Lixeira, uma
pasta de teste."""
import asyncio
import hashlib
import http.server
import os
import subprocess
import threading
import zipfile
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from solis import agente, aprovacoes, banco, corpo, escritorio, main, organizar, pc

_EXECUTAR = escritorio._executar  # o de verdade (a fixture troca por um de mentira)
_PERFIL_PRONTO = escritorio._perfil_pronto  # idem (a fixture finge o perfil já pronto)

# A planilha como o LibreOffice devolve recalculada: os valores, e dois erros. A
# célula vazia fechada (A2) vem antes de um erro: não pode engolir a seguinte.
RECALCULADA = ('<c r="A1" s="1"><v>10</v></c><c r="A2" s="1"/><c r="B2" t="e"><f>A1/0</f><v>#DIV/0!</v></c>'
               '<c r="C2"><f>A1*2</f><v>20</v></c><c r="D2" s="2" t="e"><f>SOMA(A1)</f><v>#NAME?</v></c>')


def xlsx(p: Path, celulas: str, nome: str = 'Gastos', com_ligacao: bool = True) -> Path:
    """Um .xlsx mínimo, à mão. Com a ligação do workbook, a folha mora num
    arquivo de outro nome (como pode vir de outros programas)."""
    p.parent.mkdir(parents=True, exist_ok=True)
    arquivo = 'worksheets/folha_a.xml' if com_ligacao else 'worksheets/sheet1.xml'
    with zipfile.ZipFile(p, 'w') as z:
        z.writestr('xl/workbook.xml', '<workbook xmlns:r="r"><sheets>'
                   f'<sheet name="{nome}" sheetId="1" r:id="rId3"/></sheets></workbook>')
        if com_ligacao:
            z.writestr('xl/_rels/workbook.xml.rels', '<Relationships><Relationship Id="rId3" Type="worksheet" '
                       f'Target="{arquivo}"/></Relationships>')
        z.writestr('xl/' + arquivo, f'<worksheet><sheetData><row r="1">{celulas}</row></sheetData></worksheet>')
    return p


@pytest.fixture(autouse=True)
def ambiente(tmp_path, monkeypatch):
    """O banco numa subpasta (a pasta dele é do Solis, protegida), as
    ferramentas na pasta do teste, um LibreOffice de mentira e a Lixeira de teste."""
    banco.usar(tmp_path / 'dados' / 'solis.db')
    monkeypatch.setenv('SOLIS_BANCO', str(tmp_path / 'dados' / 'solis.db'))
    monkeypatch.setenv('SOLIS_FERRAMENTAS', str(tmp_path / 'ferramentas'))
    monkeypatch.setenv('SOLIS_SOFFICE', str(tmp_path / 'lo' / 'soffice.com'))
    monkeypatch.setattr(escritorio, '_progresso', None)
    monkeypatch.setattr(escritorio, '_erro', None)
    monkeypatch.setattr(pc, 'pastas', lambda: [])
    aprovacoes._sempre.clear()

    lixeira = tmp_path / '_lixeira'
    lixeira.mkdir()
    contador = iter(range(1, 10_000))

    def pra_lixeira(p, espera=3.0):
        n = next(contador)
        r = lixeira / f'$R{n:06d}{p.suffix}'
        os.replace(p, r)
        (lixeira / f'$I{n:06d}{p.suffix}').write_bytes(b'info')
        return str(r)

    monkeypatch.setattr(organizar, 'pra_lixeira', pra_lixeira)
    monkeypatch.setattr(organizar, '_tem_lixeira', lambda p: True)

    chamadas = []

    def executar(programa, argumentos, prazo=escritorio.CONVERTER_S):
        chamadas.append(argumentos)
        filtro, saida, origem = argumentos[1], Path(argumentos[3]), Path(argumentos[4])
        ext = filtro.split(':', 1)[0]
        destino = saida / f'{origem.stem}.{ext}'
        if origem.suffix == '.xlsx' and ext == 'xlsx':
            xlsx(destino, RECALCULADA)
        else:
            destino.write_bytes(b'convertido ' + origem.read_bytes())
        return f'convert {origem} -> {destino}'

    monkeypatch.setattr(escritorio, '_executar', executar)
    monkeypatch.setattr(escritorio, '_perfil_pronto', lambda programa: None)
    return SimpleNamespace(lixeira=lixeira, chamadas=chamadas)


def conversa(pasta=None):
    c = banco.nova_conversa()
    if pasta:
        banco.guardar_projeto(c, str(pasta), 'pedir')
    banco.adicionar(c, 'pessoa', 'converte aí')
    return c


def contexto(c, projeto, marcas=None):
    marcar = (lambda etapa, **d: marcas.append((etapa, d))) if marcas is not None else None
    return SimpleNamespace(conversa=c, projeto=str(projeto) if projeto else None, marcar=marcar)


def projeto_com(tmp_path, *arquivos) -> Path:
    proj = tmp_path / 'proj'
    proj.mkdir(exist_ok=True)
    for nome in arquivos:
        if nome.endswith('.xlsx'):
            xlsx(proj / nome, '<c r="B2"><f>A1/0</f></c>')  # do openpyxl: a fórmula, sem o valor
        else:
            (proj / nome).write_bytes(b'CARTA')
    return proj


# — Baixar e preparar ————————————————————————————————————————————————————————————

@pytest.fixture
def site(tmp_path):
    raiz = tmp_path / 'site'
    raiz.mkdir()

    class Quieto(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), partial(Quieto, directory=str(raiz)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield SimpleNamespace(raiz=raiz, url=f'http://127.0.0.1:{srv.server_address[1]}/')
    srv.shutdown()
    srv.server_close()


def montar_site(site, versao='26.8.3', corromper=False) -> bytes:
    """A lista de versões (a do servidor é a mesma de pastas do site oficial),
    o MSI e o .sha256 dele."""
    pasta = site.raiz / versao / 'win' / 'x86_64'
    pasta.mkdir(parents=True)
    (site.raiz / '25.8.6').mkdir()
    (site.raiz / 'testing').mkdir()
    msi = b'MSI de mentira ' * 50_000
    nome = f'LibreOffice_{versao}_Win_x86-64.msi'
    (pasta / nome).write_bytes(msi)
    (pasta / (nome + '.sha256')).write_text(f'{hashlib.sha256(b"outro" if corromper else msi).hexdigest()} *{nome}\n')
    return msi


def preparo_de_mentira(site, monkeypatch):
    """O site é o local; o msiexec e o aquecer, de mentira (anotam o que viram)."""
    monkeypatch.delenv('SOLIS_SOFFICE')
    monkeypatch.setattr(escritorio, 'SITE', site.url)
    monkeypatch.setattr(escritorio, 'pode_preparar', lambda: True)
    monkeypatch.setattr(escritorio, '_do_sistema', lambda: None)
    monkeypatch.setattr(escritorio, '_arquivo', lambda v: ('x86_64', f'LibreOffice_{v}_Win_x86-64.msi'))
    visto = SimpleNamespace(extraidos=[], aquecidos=[])

    def extrair(msi, alvo):
        visto.extraidos.append(msi.read_bytes())
        (alvo / 'program').mkdir(parents=True)
        for n in ('soffice.com', 'soffice'):
            (alvo / 'program' / n).write_text('')

    monkeypatch.setattr(escritorio, '_extrair', extrair)
    monkeypatch.setattr(escritorio, '_aquecer', lambda programa: visto.aquecidos.append(programa))
    return visto


def test_acha_a_versao_estavel_mais_nova_na_lista_do_site():
    pagina = ('<a href="../">../</a><a href="25.8.6/">25.8.6/</a><a href="26.8.3/">26.8.3/</a>'
              '<a href="26.10.0/">26.10.0/</a><a href="testing/">testing/</a>')
    assert escritorio.versao_mais_nova(pagina) == '26.10.0'  # pelo número, não pelo texto
    with pytest.raises(escritorio.PrepararFalhou):
        escritorio.versao_mais_nova('<html>em manutenção</html>')


def test_baixa_conferindo_o_hash_e_apaga_se_nao_bater(site, tmp_path):
    dados = os.urandom(3 * 1024 * 1024 + 7)
    (site.raiz / 'lo.msi').write_bytes(dados)
    avisos = []
    destino = tmp_path / 'lo.msi.part'
    escritorio._baixar(site.url + 'lo.msi', destino, hashlib.sha256(dados).hexdigest(), lambda *a: avisos.append(a))
    assert destino.read_bytes() == dados
    assert avisos[-1] == ('baixando', len(dados), len(dados)) and len(avisos) >= 2
    assert [a[1] for a in avisos] == sorted(a[1] for a in avisos)  # a tela vê subir
    with pytest.raises(escritorio.PrepararFalhou, match='hash'):
        escritorio._baixar(site.url + 'lo.msi', destino, '0' * 64, lambda *a: None)
    assert not destino.exists()


@pytest.mark.skipif(os.name != 'nt', reason='baixar sozinho é só no Windows (no Linux, apt)')
def test_prepara_sozinho_do_site_oficial(site, tmp_path, monkeypatch):
    msi = montar_site(site)
    visto = preparo_de_mentira(site, monkeypatch)
    assert escritorio.estado()['pronto'] is False and escritorio.oferecer()
    e = escritorio.preparar()
    assert visto.extraidos == [msi]
    assert e == {'pronto': True, 'onde': 'solis', 'versao': '26.8.3', 'preparando': None, 'erro': None,
                 'pode_preparar': True}
    assert visto.aquecidos == [escritorio.pasta() / 'program' / ('soffice.com' if os.name == 'nt' else 'soffice')]
    # Na pasta das ferramentas fica só o LibreOffice: nem o .part do download, nem o .novo.
    assert [p.name for p in (tmp_path / 'ferramentas').iterdir()] == ['libreoffice']


def test_hash_errado_nao_instala_e_a_tela_ve_o_erro(site, tmp_path, monkeypatch):
    montar_site(site, corromper=True)
    visto = preparo_de_mentira(site, monkeypatch)
    with pytest.raises(escritorio.PrepararFalhou, match='hash'):
        escritorio.preparar()
    e = escritorio.estado()
    assert not e['pronto'] and 'hash' in e['erro'] and e['preparando'] is None
    assert not visto.extraidos and list((tmp_path / 'ferramentas').iterdir()) == []


def test_o_libreoffice_roda_sempre_sem_janela_e_no_perfil_do_solis(monkeypatch):
    """No teste de 06/12, um --version sem isso abriu o LibreOffice na tela."""
    vistos, mortos = [], []

    class Processo:
        pid = 4321

        def __init__(self, cmd, **kw):
            vistos.append((cmd, kw))

        def communicate(self, timeout=None):
            return 'ok', None

        def kill(self):
            mortos.append('kill')

    monkeypatch.setattr(escritorio.subprocess, 'Popen', Processo)
    assert _EXECUTAR(Path('soffice.com'), ['--convert-to', 'pdf', 'x.docx']) == 'ok'
    cmd, kw = vistos[0]
    assert cmd[1] == f'-env:UserInstallation={escritorio._perfil().as_uri()}'
    assert {'--headless', '--norestore', '--nologo', '--nodefault'} <= set(cmd)
    assert cmd[-3:] == ['--convert-to', 'pdf', 'x.docx'] and kw['creationflags'] == escritorio._SEM_JANELA

    # Passou do prazo: fecha a árvore inteira e diz.
    class Travado(Processo):
        def communicate(self, timeout=None):
            if timeout:
                raise subprocess.TimeoutExpired('soffice', timeout)
            return '', None

    monkeypatch.setattr(escritorio.subprocess, 'Popen', Travado)
    monkeypatch.setattr(escritorio.subprocess, 'run', lambda cmd, **kw: mortos.append(cmd))
    with pytest.raises(escritorio.NaoDeu, match='passou de 5 s'):
        _EXECUTAR(Path('soffice.com'), ['--convert-to', 'pdf', 'x.docx'], prazo=5)
    assert mortos == ([['taskkill', '/F', '/T', '/PID', '4321']] if os.name == 'nt' else ['kill'])


def test_sem_perfil_cria_e_liga_o_recalculo_antes_da_primeira_planilha(tmp_path, monkeypatch):
    """O LibreOffice que já estava no PC não passou pelo preparo: a primeira
    planilha sairia sem recalcular (e "nenhuma com erro" sem conferir)."""
    aquecidos = []
    reg = escritorio._perfil() / 'user' / 'registrymodifications.xcu'

    def aquecer(programa):
        aquecidos.append(programa)
        reg.parent.mkdir(parents=True)
        reg.write_text('<oor:items></oor:items>', encoding='utf-8')

    monkeypatch.setattr(escritorio, '_aquecer', aquecer)
    monkeypatch.setattr(escritorio, '_perfil_pronto', _PERFIL_PRONTO)
    proj = projeto_com(tmp_path, 'gastos.xlsx')
    escritorio.recalcular(proj / 'gastos.xlsx', tmp_path)
    escritorio.converter(proj / 'gastos.xlsx', 'pdf')
    assert aquecidos == [escritorio.soffice()]  # uma vez só
    assert 'OOXMLRecalcMode' in reg.read_text(encoding='utf-8')


def test_o_perfil_passa_a_recalcular_ao_abrir_uma_vez_so():
    reg = escritorio._perfil() / 'user' / 'registrymodifications.xcu'
    reg.parent.mkdir(parents=True)
    reg.write_text('<?xml version="1.0"?><oor:items xmlns:oor="x"><item/></oor:items>', encoding='utf-8')
    escritorio._garantir_recalculo()
    escritorio._garantir_recalculo()
    t = reg.read_text(encoding='utf-8')
    assert t.count('OOXMLRecalcMode') == 1 and t.count('"ODFRecalcMode"') == 1 and t.endswith('</oor:items>')


# — Converter e recalcular ———————————————————————————————————————————————————————

def test_converte_ao_lado_sem_escrever_por_cima(tmp_path, ambiente):
    carta = projeto_com(tmp_path, 'carta.docx') / 'carta.docx'
    a = escritorio.converter(carta, 'PDF')
    b = escritorio.converter(carta, '.pdf')
    assert (a.name, b.name) == ('carta.pdf', 'carta (2).pdf')
    assert carta.read_bytes() == b'CARTA' and a.read_bytes() == b'convertido CARTA'
    assert escritorio.converter(carta, 'odt', tmp_path / 'saida') == tmp_path / 'saida' / 'carta.odt'
    assert escritorio.converter(carta, 'docx').name == 'carta (2).docx'
    assert [c[1] for c in ambiente.chamadas] == ['pdf', 'pdf', 'odt', 'docx:MS Word 2007 XML']
    with pytest.raises(escritorio.NaoDeu, match=r'não sei converter pra \.mp3'):
        escritorio.converter(carta, 'mp3')


def test_quando_o_libreoffice_nao_gera_o_arquivo_diz_o_motivo(tmp_path, monkeypatch):
    carta = projeto_com(tmp_path, 'carta.docx') / 'carta.docx'
    monkeypatch.setattr(escritorio, '_executar', lambda *a, **k: 'Error: source file could not be loaded\n')
    with pytest.raises(escritorio.NaoDeu, match='source file could not be loaded'):
        escritorio.converter(carta, 'pdf')
    assert sorted(p.name for p in carta.parent.iterdir()) == ['carta.docx']


def test_confere_as_formulas_e_acha_os_erros(tmp_path):
    p = xlsx(tmp_path / 'a.xlsx', RECALCULADA)
    assert escritorio.conferir_planilha(p) == (3, [('Gastos', 'B2', '#DIV/0!'), ('Gastos', 'D2', '#NAME?')])
    # Sem a ligação do workbook (sheet1.xml) e com o nome escapado no XML.
    p = xlsx(tmp_path / 'b.xlsx', RECALCULADA, nome='Contas &amp; Gastos', com_ligacao=False)
    assert escritorio.conferir_planilha(p)[1][0] == ('Contas & Gastos', 'B2', '#DIV/0!')
    # Sem fórmula com erro; e o que não é .xlsx nem se abre.
    assert escritorio.conferir_planilha(xlsx(tmp_path / 'c.xlsx', '<c r="A1"><f>1+1</f><v>2</v></c>')) == (1, [])
    assert escritorio.conferir_planilha(tmp_path / 'd.ods') == (0, [])


def test_converter_pela_ferramenta_e_o_voltar_atras(tmp_path):
    proj = projeto_com(tmp_path, 'carta.docx')
    c = conversa(proj)
    r = asyncio.run(escritorio.ferramenta('converter_documento', {'caminho': 'carta.docx'}, contexto(c, proj)))
    pdf = proj / 'carta.pdf'
    assert r == f'Pronto: {pdf} (1 KB). O voltar atrás desfaz.' and pdf.exists()
    v = organizar.voltar(banco.operacoes_desde(c, 0))
    assert v['arquivos'] == [str(pdf)] and not v['erros'] and not pdf.exists()
    assert (proj / 'carta.docx').read_bytes() == b'CARTA'


def test_recalcular_diz_os_erros_e_o_voltar_atras_devolve_a_original(tmp_path, ambiente):
    proj = projeto_com(tmp_path, 'gastos.xlsx')
    original = proj / 'gastos.xlsx'
    antes = original.read_bytes()
    c = conversa(proj)
    r = asyncio.run(escritorio.ferramenta('recalcular_planilha', {'caminho': 'gastos.xlsx'}, contexto(c, proj)))
    assert r == (f'Recalculei {original}: 3 fórmulas, 2 com erro: Gastos!B2 = #DIV/0!, Gastos!D2 = #NAME?. '
                 'O original foi pra Lixeira; o voltar atrás desfaz.')
    assert escritorio.conferir_planilha(original)[0] == 3  # no lugar, a recalculada
    assert len(list(ambiente.lixeira.glob('$R*'))) == 1
    v = organizar.voltar(banco.operacoes_desde(c, 0))
    assert not v['erros'] and original.read_bytes() == antes


def test_o_que_nao_da_volta_pro_cerebro_sem_mexer_em_nada(tmp_path):
    proj = projeto_com(tmp_path, 'dados.csv', 'gastos.xlsx')
    c = conversa(proj)

    def pedir(nome, args):
        return asyncio.run(escritorio.ferramenta(nome, args, contexto(c, proj)))

    assert pedir('recalcular_planilha', {'caminho': 'dados.csv'}) == 'Não fiz: recalcular é pra .xlsx e .ods (.csv não)'
    assert pedir('converter_documento', {'caminho': 'nada.docx'}).startswith('Não fiz: não achei o arquivo')
    assert pedir('converter_documento', {'caminho': 'gastos.xlsx', 'formato': 'mp3'}).startswith(
        'Não fiz: não sei converter pra .mp3')
    assert banco.operacoes_desde(c, 0) == []


def test_sem_libreoffice_baixa_no_primeiro_pedido_com_a_etapa(tmp_path, monkeypatch):
    monkeypatch.delenv('SOLIS_SOFFICE')
    monkeypatch.setattr(escritorio, '_do_sistema', lambda: None)
    monkeypatch.setattr(escritorio, 'pode_preparar', lambda: True)

    def preparar():
        monkeypatch.setenv('SOLIS_SOFFICE', str(tmp_path / 'lo' / 'soffice.com'))
        return escritorio.estado()

    monkeypatch.setattr(escritorio, 'preparar', preparar)
    proj = projeto_com(tmp_path, 'carta.docx')
    c, marcas = conversa(proj), []
    r = asyncio.run(escritorio.ferramenta('converter_documento', {'caminho': 'carta.docx', 'formato': 'odt'},
                                          contexto(c, proj, marcas)))
    assert r.startswith(f'Pronto: {proj / "carta.odt"}')
    assert marcas == [('buscando', {'ferramenta': escritorio.PREPARAR, 'alvo': ''})]

    # Sem internet: o cérebro fica sabendo (e diz pro Matheus).
    monkeypatch.delenv('SOLIS_SOFFICE')

    def falha():
        raise escritorio.PrepararFalhou('sem internet')

    monkeypatch.setattr(escritorio, 'preparar', falha)
    r = asyncio.run(escritorio.ferramenta('converter_documento', {'caminho': 'carta.docx'}, contexto(c, proj)))
    assert r == 'Não fiz: não consegui baixar o LibreOffice: sem internet'


# — Cartão e cérebros ————————————————————————————————————————————————————————————

def test_livre_no_lugar_de_trabalho_e_nas_pastas_liberadas_e_cartao_fora(tmp_path, monkeypatch):
    proj, liberada, fora = tmp_path / 'proj', tmp_path / 'Documentos', tmp_path / 'fora'
    for pasta in (proj, liberada, fora):
        pasta.mkdir()
        (pasta / 'carta.docx').write_bytes(b'x')
        xlsx(pasta / 'gastos.xlsx', '')
    monkeypatch.setattr(pc, 'pastas', lambda: [str(liberada)])

    def converter(p, **mais):
        return escritorio.livre('mcp__solis__converter_documento', {'caminho': str(p), **mais}, str(proj))

    def recalcular(p):
        return escritorio.livre('mcp__solis__recalcular_planilha', {'caminho': str(p)}, str(proj))

    assert converter(proj / 'carta.docx') and converter(liberada / 'carta.docx')
    assert not converter(fora / 'carta.docx')
    assert not converter(proj / 'carta.docx', pasta=str(fora))  # o novo iria pra fora: cartão
    assert recalcular(proj / 'gastos.xlsx')
    assert not recalcular(liberada / 'gastos.xlsx')  # salva por cima: livre só no lugar de trabalho
    assert not recalcular(fora / 'gastos.xlsx')

    # Sem projeto, o lugar de trabalho é a pasta de trabalho do Solis, que mora
    # dentro da pasta dele (protegida): é ali que os cérebros criam as planilhas.
    trabalho = agente._pasta_trabalho()
    xlsx(trabalho / 'orcamento.xlsx', '')
    assert escritorio.livre('recalcular_planilha', {'caminho': 'orcamento.xlsx'}, None)
    origem, _ = escritorio._caminhos('recalcular_planilha', {'caminho': 'orcamento.xlsx'}, None)
    assert origem.resolve() == (trabalho / 'orcamento.xlsx').resolve()
    # O resto da pasta do Solis (o banco) continua fora de alcance.
    (banco.pasta() / 'notas.txt').write_text('x', encoding='utf-8')
    with pytest.raises(escritorio.NaoDeu, match='próprio Solis'):
        escritorio._caminhos('converter_documento', {'caminho': str(banco.pasta() / 'notas.txt')}, None)


def test_o_cartao_aparece_so_fora_e_diz_o_que_vai_fazer(tmp_path):
    proj = projeto_com(tmp_path, 'carta.docx')
    fora = xlsx(tmp_path / 'fora' / 'gastos.xlsx', '')
    c = conversa(proj)
    cartoes = []

    def por(tipo, valor):
        if valor[0] == 'aprovacao':
            cartoes.append(valor[1])

    d = asyncio.run(aprovacoes.decidir('mcp__solis__converter_documento', {'caminho': 'carta.docx'}, por,
                                       conversa=c, projeto=str(proj)))
    assert d.ok and not cartoes

    async def pedir():
        tarefa = asyncio.ensure_future(aprovacoes.decidir(
            'mcp__solis__recalcular_planilha', {'caminho': str(fora)}, por, conversa=c, projeto=str(proj)))
        while not cartoes:
            await asyncio.sleep(0.01)
        aprovacoes.responder(cartoes[0]['id'], True)
        return await tarefa

    assert asyncio.run(pedir()).ok
    assert cartoes[0]['alvo'] == 'Recalcular as fórmulas de gastos.xlsx (salva por cima; o original vai pra Lixeira)'
    assert cartoes[0]['entrada'] == str(fora)


def test_as_ferramentas_chegam_a_todo_cerebro_e_somem_onde_nao_ha_libreoffice(monkeypatch):
    import claude_agent_sdk
    from tests.test_corpo_editar import Gravador
    monkeypatch.setattr(claude_agent_sdk, 'create_sdk_mcp_server', lambda name, tools: tools)
    assert escritorio.COMPLETOS <= {f.completo for f in corpo.DO_SOLIS}
    assert escritorio.COMPLETOS == aprovacoes.ESCRITORIO
    assert set(escritorio.NOMES) <= corpo.FORA_DA_VOZ  # pela voz, atrás do mais_ferramentas
    c = conversa()

    def das_apis():
        specs = asyncio.run(corpo.Corpo(c, Gravador(), navegar=False, cerebro='groq').especificacoes())
        return {s['function']['name'] for s in specs}

    def do_claude():
        return {t.name for t in agente._ferramentas_solis(agente._Viva(c, None, None, 'pedir'))}

    assert escritorio.COMPLETOS <= das_apis() and set(escritorio.NOMES) <= do_claude()
    monkeypatch.setattr(escritorio, 'oferecer', lambda: False)
    assert not escritorio.COMPLETOS & das_apis() and not set(escritorio.NOMES) & do_claude()


def test_pela_groq_converte_no_projeto_sem_cartao(tmp_path):
    """De ponta a ponta pelo corpo: a Groq (simulada) pede o PDF da carta do projeto."""
    from tests.test_corpo_editar import rodar
    proj = projeto_com(tmp_path, 'carta.docx')
    c = conversa(proj)
    saida, g, devolvido, vistos = rodar(c, [('mcp__solis__converter_documento', {'caminho': 'carta.docx'})])
    assert saida == 'Pronto.' and devolvido[0].startswith(f'Pronto: {proj / "carta.pdf"}')
    assert not [d for e, d in g.lista if e == 'aprovacao']
    assert 'mcp__solis__converter_documento' in [t['function']['name'] for t in vistos[0]['tools']]
    assert (proj / 'carta.pdf').exists()


def test_configuracoes_ve_e_adianta_o_download(monkeypatch):
    cliente = TestClient(main.app)
    lo = cliente.get('/documentos').json()['libreoffice']
    assert lo['pronto'] and lo['onde'] == 'sistema' and lo['preparando'] is None  # o SOLIS_SOFFICE do teste
    comecou = []
    monkeypatch.setattr(escritorio, 'preparar_no_fundo', lambda: comecou.append(True))
    monkeypatch.setattr(escritorio, 'pode_preparar', lambda: True)
    assert cliente.post('/documentos/libreoffice').status_code == 200 and comecou == [True]
    monkeypatch.setattr(escritorio, 'pode_preparar', lambda: False)
    assert cliente.post('/documentos/libreoffice').status_code == 400
