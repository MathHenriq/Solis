"""O LibreOffice do Solis (06/12/2026): converter documentos (Word, Excel,
PowerPoint, PDF, texto) e recalcular planilhas, pra qualquer cérebro.
docs/PARIDADE.md: "Falta o LibreOffice (recalcular fórmula e converter pra PDF)".

- **Nada manual** (o Solis vai ser vendido): na primeira vez que um cérebro
  precisa, o Solis baixa sozinho o LibreOffice do site oficial
  (download.documentfoundation.org, o hash conferido) e extrai na pasta dele,
  pela instalação administrativa do MSI: sem administrador, sem janela, nada
  instalado no Windows. Configurações → Documentos mostra e deixa adiantar.
  Se o PC já tem o LibreOffice instalado, usa esse.
- **Medido em 06/12/2026 neste PC** (26.8.3, 359 MB): baixar 33 s, extrair
  129 s, 1,2 GB na pasta; a primeira conversão leva 25 s (cria o perfil, por
  isso é feita logo depois de extrair); depois, Word → PDF ~4 s e recalcular
  uma planilha 3,5 s.
- **Sempre sem janela** (--headless) e com o perfil próprio do Solis (o
  LibreOffice do Matheus nem é tocado): no teste, um `--version` sem isso abriu
  o LibreOffice de verdade na tela.
- **Recalcular sem macro:** o perfil manda recalcular as fórmulas ao abrir
  (OOXMLRecalcMode e ODFRecalcMode = sempre); salvar de novo grava os valores.
  Uma planilha criada por código (openpyxl, as skills) vem com as fórmulas sem
  valor: no celular, na prévia do Drive e no WhatsApp aparece vazio.
- **Converter nunca escreve por cima** ("relatorio (2).pdf"). Recalcular salva
  por cima, com o original na Lixeira. O voltar atrás desfaz os dois
  (organizar.voltar: o novo vai pra Lixeira, o original volta)."""
from __future__ import annotations

import asyncio
import hashlib
import html
import logging
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

from . import documentos

log = logging.getLogger('solis.escritorio')

SITE = 'https://download.documentfoundation.org/libreoffice/stable/'
BAIXAR_S = 1800        # prazo do download inteiro (359 MB; medido 33 s numa fibra)
EXTRAIR_S = 900        # prazo do msiexec /a (medido 129 s)
CONVERTER_S = 180      # prazo de uma conversão (medido ~4 s; a primeira, 25 s)
TAMANHO_MAX = 200 * 1024 * 1024
_SEM_JANELA = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

# O que entra e o que sai. O filtro de cada saída: o nome que o LibreOffice
# entende no --convert-to (o PDF escolhe sozinho: Writer, Calc ou Impress).
ENTRA = {'.doc', '.docx', '.odt', '.rtf', '.txt', '.html', '.htm', '.xls', '.xlsx', '.ods', '.csv', '.ppt', '.pptx',
         '.odp'}
SAI = {
    'pdf': 'pdf',
    'docx': 'docx:MS Word 2007 XML',
    'odt': 'odt',
    'rtf': 'rtf',
    'txt': 'txt:Text (encoded):UTF8',
    'html': 'html',
    'xlsx': 'xlsx:Calc MS Excel 2007 XML',
    'ods': 'ods',
    'csv': 'csv:Text - txt - csv (StarCalc):44,34,76,1',
    'pptx': 'pptx:Impress MS PowerPoint 2007 XML',
    'odp': 'odp',
}
# Recalcular: só as planilhas que o LibreOffice salva de volta sem perder nada
# que importa (o .xlsm perderia as macros; o .xls é antigo demais pra valer).
RECALCULA = {'.xlsx': 'xlsx:Calc MS Excel 2007 XML', '.ods': 'ods'}

_RECALCULAR_AO_ABRIR = ''.join(
    f'<item oor:path="/org.openoffice.Office.Calc/Formula/Load"><prop oor:name="{n}" oor:op="fuse">'
    '<value>0</value></prop></item>' for n in ('OOXMLRecalcMode', 'ODFRecalcMode'))


class PrepararFalhou(Exception):
    """Não deu pra baixar ou extrair o LibreOffice (o motivo)."""


class NaoDeu(Exception):
    """A conversão ou o recálculo não pode ser feito: a mensagem vai pro cérebro."""


# — Onde está ————————————————————————————————————————————————————————————————————

def pasta() -> Path:
    """O LibreOffice do Solis: %APPDATA%/Solis/ferramentas/libreoffice."""
    return documentos.pasta() / 'libreoffice'


def _perfil() -> Path:
    return documentos.pasta() / 'libreoffice-perfil'


def _do_sistema() -> Path | None:
    if os.name == 'nt':
        for base in (os.environ.get('ProgramFiles'), os.environ.get('ProgramFiles(x86)')):
            if base and (Path(base) / 'LibreOffice' / 'program' / 'soffice.com').exists():
                return Path(base) / 'LibreOffice' / 'program' / 'soffice.com'
        return None
    achado = shutil.which('soffice') or shutil.which('libreoffice')
    return Path(achado) if achado else None


def soffice() -> Path | None:
    """O programa (no Windows, o soffice.com, que responde no console): o
    SOLIS_SOFFICE, o do Solis, ou o instalado no PC."""
    if os.environ.get('SOLIS_SOFFICE'):
        return Path(os.environ['SOLIS_SOFFICE'])
    if os.name == 'nt':  # a cópia do Solis só existe no Windows (no Linux é o apt)
        meu = pasta() / 'program' / 'soffice.com'
        if meu.exists():
            return meu
    return _do_sistema()


def oferecer() -> bool:
    """As ferramentas aparecem pros cérebros: no Windows (baixa sozinho) ou onde
    já existe o LibreOffice (o servidor Linux com ele instalado)."""
    return pode_preparar() or soffice() is not None


def pode_preparar() -> bool:
    """Baixar e extrair sozinho: no Windows (no Linux do servidor, apt install libreoffice)."""
    return os.name == 'nt'


# — Preparar (baixar e extrair) ——————————————————————————————————————————————————

_trava = threading.Lock()
_progresso: dict | None = None
_erro: str | None = None


def estado() -> dict:
    """{'pronto', 'onde': 'solis'|'sistema'|None, 'versao', 'preparando': {fase,
    feito, total}|None, 'erro', 'pode_preparar'}"""
    s = soffice()
    onde = None if s is None else ('solis' if pasta() in s.parents else 'sistema')
    versao = None
    if onde == 'solis':
        try:
            versao = (pasta() / 'versao.txt').read_text(encoding='utf-8').strip() or None
        except OSError:
            pass
    return {'pronto': s is not None, 'onde': onde, 'versao': versao,
            'preparando': dict(_progresso) if _progresso else None, 'erro': _erro, 'pode_preparar': pode_preparar()}


def _ler(url: str, prazo: float = 30) -> bytes:
    with urlopen(Request(url, headers={'User-Agent': 'Solis'}), timeout=prazo) as r:
        return r.read()


def versao_mais_nova(pagina: str) -> str:
    """A versão estável mais nova na lista do site ("26.8.3/")."""
    versoes = {v for v in re.findall(r'href="(\d+\.\d+\.\d+)/"', pagina)}
    if not versoes:
        raise PrepararFalhou('o site do LibreOffice não listou nenhuma versão')
    return max(versoes, key=lambda v: tuple(int(n) for n in v.split('.')))


def _arquivo(versao: str) -> tuple[str, str]:
    """(a pasta da arquitetura no site, o nome do MSI)."""
    import platform
    if platform.machine().lower() in ('arm64', 'aarch64'):
        return 'aarch64', f'LibreOffice_{versao}_Win_aarch64.msi'
    return 'x86_64', f'LibreOffice_{versao}_Win_x86-64.msi'


def _baixar(url: str, destino: Path, esperado: str, avisar) -> None:
    """Baixa em pedaços, contando o hash no caminho; o hash errado apaga tudo."""
    h = hashlib.sha256()
    t0 = time.monotonic()
    with urlopen(Request(url, headers={'User-Agent': 'Solis'}), timeout=60) as r, open(destino, 'wb') as f:
        total = int(r.headers.get('Content-Length') or 0)
        feito = 0
        while True:
            pedaco = r.read(1024 * 1024)
            if not pedaco:
                break
            f.write(pedaco)
            h.update(pedaco)
            feito += len(pedaco)
            avisar('baixando', feito, total)
            if time.monotonic() - t0 > BAIXAR_S:
                raise PrepararFalhou(f'o download passou de {BAIXAR_S // 60} minutos')
    if h.hexdigest() != esperado:
        destino.unlink(missing_ok=True)
        raise PrepararFalhou('o arquivo baixado não bate com o hash do site oficial (apaguei)')


def _extrair(msi: Path, alvo: Path) -> None:
    """A instalação administrativa: só desempacota os arquivos (sem administrador,
    sem registro, sem atalho). Medido: 129 s, código 0, nenhuma janela."""
    alvo.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(['msiexec', '/a', str(msi), '/qn', f'TARGETDIR={alvo}'], capture_output=True,
                           timeout=EXTRAIR_S, creationflags=_SEM_JANELA)
    except subprocess.TimeoutExpired as e:
        raise PrepararFalhou(f'extrair passou de {EXTRAIR_S // 60} minutos') from e
    if r.returncode != 0:
        raise PrepararFalhou(f'o msiexec terminou com o código {r.returncode}')
    for copia in alvo.glob('*.msi'):  # a instalação administrativa deixa uma cópia do MSI (359 MB)
        copia.unlink(missing_ok=True)


def _aquecer(programa: Path) -> None:
    """A primeira vez cria o perfil (25 s, medido): feito aqui, e não no pedido
    do Matheus. E o perfil passa a recalcular as fórmulas ao abrir."""
    with tempfile.TemporaryDirectory(prefix='solis-lo-') as d:
        txt = Path(d) / 'aquecer.txt'
        txt.write_text('Solis', encoding='utf-8')
        _executar(programa, ['--convert-to', 'pdf', '--outdir', d, str(txt)])
    _garantir_recalculo()


def _garantir_recalculo() -> None:
    reg = _perfil() / 'user' / 'registrymodifications.xcu'
    try:
        texto = reg.read_text(encoding='utf-8')
    except OSError:
        return
    if 'OOXMLRecalcMode' not in texto and '</oor:items>' in texto:
        reg.write_text(texto.replace('</oor:items>', _RECALCULAR_AO_ABRIR + '</oor:items>'), encoding='utf-8')


def preparar() -> dict:
    """Baixa a versão estável mais nova do site oficial, confere o hash, extrai
    na pasta do Solis e aquece o perfil. Síncrono (asyncio.to_thread); dois
    pedidos juntos esperam o mesmo preparo."""
    global _progresso, _erro
    if not pode_preparar():
        raise PrepararFalhou('aqui o Solis não baixa o LibreOffice sozinho (no Linux: apt install libreoffice)')
    if not _trava.acquire(blocking=False):
        with _trava:  # outro pedido já está preparando: espera ele
            pass
        if soffice() is None:
            raise PrepararFalhou(_erro or 'o preparo de antes não deu certo')
        return estado()
    try:
        _erro = None

        def avisar(fase: str, feito: int = 0, total: int = 0) -> None:
            global _progresso
            _progresso = {'fase': fase, 'feito': feito, 'total': total}

        avisar('procurando')
        versao = versao_mais_nova(_ler(SITE).decode('utf-8', 'replace'))
        arq, nome = _arquivo(versao)
        url = f'{SITE}{versao}/win/{arq}/{nome}'
        esperado = _ler(url + '.sha256').decode('ascii', 'replace').split()[0].lower()
        if not re.fullmatch(r'[0-9a-f]{64}', esperado):
            raise PrepararFalhou('o site não deu o hash do arquivo')
        base = documentos.pasta()
        base.mkdir(parents=True, exist_ok=True)
        msi = base / (nome + '.part')
        log.info('escritorio: baixando o LibreOffice %s', versao)
        _baixar(url, msi, esperado, avisar)
        avisar('extraindo')
        novo = base / 'libreoffice.novo'
        shutil.rmtree(novo, ignore_errors=True)
        try:
            _extrair(msi, novo)
        finally:
            msi.unlink(missing_ok=True)
        programa = novo / 'program' / 'soffice.com'
        if not programa.exists():
            shutil.rmtree(novo, ignore_errors=True)
            raise PrepararFalhou('extraiu, mas o soffice não apareceu')
        (novo / 'versao.txt').write_text(versao, encoding='utf-8')
        velho = pasta()
        if velho.exists():
            shutil.rmtree(velho, ignore_errors=True)
        novo.rename(velho)
        avisar('aquecendo')
        _aquecer(soffice() or programa)
        log.info('escritorio: LibreOffice %s pronto em %s', versao, velho)
        _progresso = None
        return estado()
    except PrepararFalhou as e:
        _erro = str(e)
        raise
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        _erro = f'não deu pra preparar o LibreOffice ({e})'
        raise PrepararFalhou(_erro) from e
    finally:
        _progresso = None
        _trava.release()


def preparar_no_fundo() -> None:
    """O botão de Configurações: começa e volta (a tela acompanha pelo estado)."""
    def rodar():
        try:
            preparar()
        except PrepararFalhou as e:
            log.info('escritorio: %s', e)
    if not _trava.locked():
        threading.Thread(target=rodar, daemon=True).start()


# — Rodar o LibreOffice ——————————————————————————————————————————————————————————

_uso = threading.Lock()  # um de cada vez: dois no mesmo perfil brigam


def _executar(programa: Path, argumentos: list[str], prazo: float = CONVERTER_S) -> str:
    """Sempre sem janela e no perfil do Solis. Passou do prazo: mata a árvore."""
    cmd = [str(programa), f'-env:UserInstallation={_perfil().as_uri()}', '--headless', '--norestore', '--nologo',
           '--nodefault', '--nofirststartwizard', *argumentos]
    with _uso:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8',
                             errors='replace', creationflags=_SEM_JANELA)
        try:
            saida, _ = p.communicate(timeout=prazo)
        except subprocess.TimeoutExpired as e:
            if os.name == 'nt':
                subprocess.run(['taskkill', '/F', '/T', '/PID', str(p.pid)], capture_output=True,
                               creationflags=_SEM_JANELA)
            else:
                p.kill()
            p.communicate()
            raise NaoDeu(f'o LibreOffice passou de {prazo:.0f} s e foi fechado') from e
    return saida or ''


def _livre(p: Path) -> Path:
    """O nome que ainda não existe: "relatorio.pdf", "relatorio (2).pdf"..."""
    if not p.exists():
        return p
    n = 2
    while (p.parent / f'{p.stem} ({n}){p.suffix}').exists():
        n += 1
    return p.parent / f'{p.stem} ({n}){p.suffix}'


def _perfil_pronto(programa: Path) -> None:
    """O perfil com o recálculo ligado antes de abrir a planilha. Sem ele (o
    LibreOffice que já estava no PC, ou o perfil apagado), a primeira planilha
    sairia sem recalcular e o Solis diria "nenhuma com erro" sem conferir."""
    if (_perfil() / 'user' / 'registrymodifications.xcu').exists():
        _garantir_recalculo()
    else:
        _aquecer(programa)


def _rodar_conversao(origem: Path, filtro: str, saida: Path) -> Path:
    programa = soffice()
    if programa is None:
        raise NaoDeu('o LibreOffice não está no PC')
    _perfil_pronto(programa)
    texto = _executar(programa, ['--convert-to', filtro, '--outdir', str(saida), str(origem)])
    feito = saida / (origem.stem + '.' + filtro.split(':', 1)[0])
    if not feito.exists():
        motivo = (texto.strip().splitlines() or ['o LibreOffice não gerou o arquivo'])[-1][:200]
        raise NaoDeu(f'não converteu {origem.name}: {motivo}')
    return feito


def converter(origem: Path, formato: str, pasta_destino: Path | None = None) -> Path:
    """Converte e devolve o arquivo novo (ao lado do original, ou na pasta dada),
    sem nunca escrever por cima."""
    formato = formato.lower().lstrip('.')
    if formato not in SAI:
        raise NaoDeu(f'não sei converter pra .{formato} (sei: {", ".join(sorted(SAI))})')
    destino_pasta = pasta_destino or origem.parent
    with tempfile.TemporaryDirectory(prefix='solis-lo-') as d:
        feito = _rodar_conversao(origem, SAI[formato], Path(d))
        destino_pasta.mkdir(parents=True, exist_ok=True)
        final = _livre(destino_pasta / (origem.stem + '.' + formato))
        shutil.move(str(feito), str(final))
    return final


def recalcular(arquivo: Path, pasta_temp: Path) -> Path:
    """A planilha recalculada, numa pasta temporária (quem chama troca pela original)."""
    filtro = RECALCULA.get(arquivo.suffix.lower())
    if not filtro:
        raise NaoDeu(f'recalcular é pra .xlsx e .ods ({arquivo.suffix or "sem extensão"} não)')
    return _rodar_conversao(arquivo, filtro, pasta_temp)


# Uma célula: a vazia vem fechada (<c r="A2" s="1"/>) e não pode engolir a seguinte.
_CELULA = re.compile(r'<c\b([^>]*?)(?:/>|>(.*?)</c>)', re.S)


def _folhas(z: zipfile.ZipFile) -> list[tuple[str, str]]:
    """[(o nome da folha, o arquivo dela no zip)], pela ligação do workbook
    (o r:id → o Target do workbook.xml.rels); sem ela, sheet1, sheet2..."""
    livro = z.read('xl/workbook.xml').decode('utf-8', 'replace')
    try:
        rels = z.read('xl/_rels/workbook.xml.rels').decode('utf-8', 'replace')
    except KeyError:
        rels = ''
    alvos = {}
    for rel in re.findall(r'<Relationship\b[^>]*>', rels):
        i, alvo = re.search(r'Id="([^"]*)"', rel), re.search(r'Target="([^"]*)"', rel)
        if i and alvo:
            t = alvo.group(1)
            alvos[i.group(1)] = t.lstrip('/') if t.startswith('/') else 'xl/' + t
    folhas = []
    for n, folha in enumerate(re.findall(r'<sheet\b[^>]*>', livro), 1):
        nome = re.search(r'name="([^"]*)"', folha)
        rid = re.search(r'r:id="([^"]*)"', folha)
        alvo = alvos.get(rid.group(1)) if rid else None
        folhas.append((html.unescape(nome.group(1)) if nome else f'Folha{n}', alvo or f'xl/worksheets/sheet{n}.xml'))
    return folhas


def conferir_planilha(arquivo: Path) -> tuple[int, list[tuple[str, str, str]]]:
    """(quantas fórmulas, [(folha, célula, erro)]) de um .xlsx salvo com os valores."""
    if arquivo.suffix.lower() != '.xlsx':
        return 0, []
    formulas, erros = 0, []
    with zipfile.ZipFile(arquivo) as z:
        for nome, caminho in _folhas(z):
            try:
                folha = z.read(caminho).decode('utf-8', 'replace')
            except KeyError:
                continue
            for atributos, dentro in _CELULA.findall(folha):
                if '<f' not in dentro:
                    continue
                formulas += 1
                if re.search(r'\bt="e"', atributos):
                    celula = re.search(r'\br="([A-Z]+\d+)"', atributos)
                    valor = re.search(r'<v>(.*?)</v>', dentro, re.S)
                    erros.append((nome, celula.group(1) if celula else '?',
                                  html.unescape(valor.group(1)) if valor else '#ERRO'))
    return formulas, erros


# — As ferramentas (corpo.py), pra qualquer cérebro ——————————————————————————————

CONVERTER = 'mcp__solis__converter_documento'
PREPARAR = 'mcp__solis__preparar_libreoffice'  # só a etapa do primeiro download, não uma ferramenta
RECALCULAR = 'mcp__solis__recalcular_planilha'
NOMES = ('converter_documento', 'recalcular_planilha')
COMPLETOS = {CONVERTER, RECALCULAR}

ESPECIFICACOES = {
    'converter_documento': (
        'Converte um documento (Word, Excel, PowerPoint, OpenDocument, RTF, texto, HTML) pra PDF ou entre esses '
        'formatos, pelo LibreOffice. O novo fica ao lado do original, sem escrever por cima.',
        {'type': 'object', 'required': ['caminho'], 'properties': {
            'caminho': {'type': 'string', 'description': 'O documento.'},
            'formato': {'type': 'string', 'description': 'pdf (padrão), docx, odt, rtf, txt, html, xlsx, ods, csv, '
                                                         'pptx ou odp.'},
            'pasta': {'type': 'string', 'description': 'Onde pôr o novo, se não ao lado.'}}}),
    'recalcular_planilha': (
        'Recalcula as fórmulas de uma planilha .xlsx ou .ods e salva com os valores (o original vai pra Lixeira), '
        'e diz quais dão erro. Use depois de criar ou editar planilha com fórmulas por código: sem isso ela aparece '
        'vazia no celular e na prévia.',
        {'type': 'object', 'required': ['caminho'], 'properties': {
            'caminho': {'type': 'string', 'description': 'A planilha.'}}}),
}


def _caminhos(nome: str, entrada: dict, projeto: str | None) -> tuple[Path, Path | None]:
    """(o arquivo, a pasta de destino quando dada), conferidos antes de tudo."""
    from . import organizar
    try:
        origem = organizar._caminho(entrada.get('caminho'), projeto)
        destino = organizar._caminho(entrada['pasta'], projeto) if str(entrada.get('pasta') or '').strip() else None
    except organizar.NaoDeu as e:
        raise NaoDeu(str(e)) from e
    if not origem.is_file():
        raise NaoDeu(f'não achei o arquivo {origem}')
    if origem.suffix.lower() not in ENTRA:
        raise NaoDeu(f'não sei abrir {origem.suffix or "arquivo sem extensão"} (abro: {", ".join(sorted(ENTRA))})')
    if origem.stat().st_size > TAMANHO_MAX:
        raise NaoDeu(f'{origem.name} passa de {TAMANHO_MAX // 2**20} MB')
    for p, e_destino in ((origem, False), (destino or origem.parent, True)):
        # A pasta de trabalho do Solis mora dentro da dele (protegida): é ali que
        # os cérebros sem projeto criam as planilhas, e converter ou recalcular
        # o que está nela pode.
        motivo = None if _no_trabalho(p) else organizar._proibido(p, destino=e_destino)
        if motivo:
            raise NaoDeu(f'{p}: {motivo}')
    if nome == 'recalcular_planilha' and origem.suffix.lower() not in RECALCULA:
        raise NaoDeu(f'recalcular é pra .xlsx e .ods ({origem.suffix} não)')
    return origem, destino


def _no_trabalho(p: Path) -> bool:
    from . import agente
    try:
        base = agente._pasta_trabalho().resolve()
        return Path(os.path.abspath(p)).resolve().is_relative_to(base)
    except OSError:
        return False


def livre(nome: str, entrada: dict, projeto: str | None = None) -> bool:
    """Sem cartão? Converter dentro das pastas liberadas (o novo nunca escreve por
    cima); recalcular, dentro do lugar de trabalho (onde os cérebros criam as
    planilhas). Fora disso, o cartão (aprovacoes.decidir)."""
    from . import agente
    nome = nome.removeprefix('mcp__solis__')
    try:
        origem, destino = _caminhos(nome, entrada, projeto)
    except NaoDeu:
        return True  # vai dar errado de qualquer jeito: o erro volta pro cérebro, sem cartão à toa
    if nome == 'recalcular_planilha':
        return agente._no_projeto(str(origem), str(agente._base(projeto)))
    return agente._dentro(str(origem), projeto) and agente._dentro(str(destino or origem.parent), projeto)


def detalhe(nome: str, entrada: dict, projeto: str | None = None) -> str:
    """Embaixo do cartão: o caminho inteiro (e, quando dada, a pasta de destino)."""
    try:
        origem, destino = _caminhos(nome.removeprefix('mcp__solis__'), entrada, projeto)
    except NaoDeu:
        return str(entrada.get('caminho') or '')
    return f'{origem} → {destino}' if destino else str(origem)


def resumo(nome: str, entrada: dict) -> str:
    alvo = Path(str(entrada.get('caminho') or '')).name or 'o documento'
    if nome.removeprefix('mcp__solis__') == 'recalcular_planilha':
        return f'Recalcular as fórmulas de {alvo} (salva por cima; o original vai pra Lixeira)'
    return f'Converter {alvo} pra .{str(entrada.get("formato") or "pdf").lower().lstrip(".")}'


async def _pronto(ctx) -> None:
    """Sem o LibreOffice: baixa agora (uma vez só), com a etapa na conversa."""
    if soffice() is not None:
        return
    if not pode_preparar():
        raise NaoDeu('o LibreOffice não está instalado aqui (no Linux: apt install libreoffice)')
    marcar = getattr(ctx, 'marcar', None)
    if marcar:  # "Baixando o LibreOffice (uma vez só)…" na conversa (etapas.ts)
        marcar('buscando', ferramenta=PREPARAR, alvo='')
    try:
        await asyncio.to_thread(preparar)
    except PrepararFalhou as e:
        raise NaoDeu(f'não consegui baixar o LibreOffice: {e}') from e


def _tamanho(p: Path) -> str:
    n = p.stat().st_size
    return f'{n / 2**20:.1f} MB' if n >= 2**20 else f'{max(1, round(n / 1024))} KB'


async def ferramenta(nome: str, args: dict, ctx) -> str:
    """converter_documento e recalcular_planilha, com o voltar atrás da conversa."""
    from . import banco, organizar
    conversa, projeto = getattr(ctx, 'conversa', None), getattr(ctx, 'projeto', None)
    try:
        origem, destino = await asyncio.to_thread(_caminhos, nome, args, projeto)
        await _pronto(ctx)
        if nome == 'converter_documento':
            final = await asyncio.to_thread(converter, origem, str(args.get('formato') or 'pdf'), destino)
            if conversa is not None:
                banco.guardar_operacao(conversa, 'copiar', str(origem), str(final), {'pastas': []})
                banco.registrar_acao(conversa, nome, args, f'convertido em {final}', True)
            return f'Pronto: {final} ({_tamanho(final)}). O voltar atrás desfaz.'
        with tempfile.TemporaryDirectory(prefix='solis-lo-') as d:
            novo = await asyncio.to_thread(recalcular, origem, Path(d))
            formulas, erros = await asyncio.to_thread(conferir_planilha, novo)
            lixeira = await asyncio.to_thread(organizar.pra_lixeira, origem)
            shutil.move(str(novo), str(origem))
        if conversa is not None:
            banco.guardar_operacao(conversa, 'apagar', str(origem), None, {'lixeira': lixeira})
            banco.guardar_operacao(conversa, 'copiar', str(origem), str(origem), {'pastas': []})
            banco.registrar_acao(conversa, nome, args, f'recalculado: {formulas} fórmulas, {len(erros)} com erro', True)
        texto = f'Recalculei {origem}'
        if origem.suffix.lower() == '.xlsx':
            texto += f': {formulas} fórmula{"s" if formulas != 1 else ""}'
            if erros:
                lista = ', '.join(f'{f}!{c} = {e}' for f, c, e in erros[:20])
                texto += f', {len(erros)} com erro: {lista}' + (' (e mais)' if len(erros) > 20 else '')
            else:
                texto += ', nenhuma com erro'
        return texto + '. O original foi pra Lixeira; o voltar atrás desfaz.'
    except (NaoDeu, OSError) as e:
        return f'Não fiz: {e}'
