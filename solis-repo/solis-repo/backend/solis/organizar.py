"""Mover, renomear, copiar e apagar arquivos e pastas, pra qualquer cérebro: as
ferramentas mcp__solis__mover_arquivos, copiar_arquivos e apagar_arquivos
(PLANO.md: "Mover, renomear, copiar; apagar sempre pra Lixeira").

- Sempre com o cartão (aprovacoes.ARQUIVOS), com a lista inteira do que muda;
  várias de uma vez num cartão só ("organiza os meus downloads").
- Conferido ANTES do cartão (`recusa`): a origem existe, o destino não (nunca
  escreve por cima), nada de pasta do Windows, dos programas, da raiz de um
  disco, da pasta do usuário inteira ou do próprio Solis.
- Apagar vai pra Lixeira do Windows (dá pra restaurar pelo Explorer também).
  Numa unidade sem Lixeira (pendrive, rede), apagar seria pra sempre: não apaga.
- Tudo entra no voltar atrás da conversa (banco.operacoes_volta, `voltar`): o
  movido volta, a cópia vai pra Lixeira, o apagado sai da Lixeira pro lugar."""
from __future__ import annotations

import os
import shutil
import struct
import time
from pathlib import Path

ITENS_MAX = 200
NOMES = ('mover_arquivos', 'copiar_arquivos', 'apagar_arquivos')
COMPLETOS = {'mcp__solis__' + n for n in NOMES}
_TIPO = {'mover_arquivos': 'mover', 'copiar_arquivos': 'copiar', 'apagar_arquivos': 'apagar'}

_ITENS = {'type': 'array', 'items': {'type': 'object', 'required': ['de', 'para'], 'properties': {
    'de': {'type': 'string', 'description': 'O caminho de hoje (absoluto, ou como listar_pasta mostra).'},
    'para': {'type': 'string', 'description': 'O caminho novo, com o nome. Se for uma pasta que já existe, vai pra '
                                              'dentro dela com o mesmo nome.'}}}}
ESPECIFICACOES = {
    'mover_arquivos': (
        'Move ou renomeia arquivos e pastas do PC (renomear é mover pro mesmo lugar com outro nome). Vários de uma '
        'vez num pedido só: o Matheus aprova a lista inteira num cartão. Nunca escreve por cima: se o destino já '
        'existe, escolha outro nome. Cria as pastas que faltarem no caminho. O voltar atrás desfaz.',
        {'type': 'object', 'required': ['itens'], 'properties': {'itens': _ITENS}}),
    'copiar_arquivos': (
        'Copia arquivos e pastas do PC (vários de uma vez). Nunca escreve por cima. Pede a aprovação do Matheus.',
        {'type': 'object', 'required': ['itens'], 'properties': {'itens': _ITENS}}),
    'apagar_arquivos': (
        'Manda arquivos e pastas pra Lixeira do Windows (nunca apaga pra sempre; dá pra restaurar). Vários de uma '
        'vez. Pede a aprovação do Matheus.',
        {'type': 'object', 'required': ['caminhos'], 'properties': {
            'caminhos': {'type': 'array', 'items': {'type': 'string'},
                         'description': 'Os caminhos (absolutos, ou como listar_pasta mostra).'}}}),
}


class NaoDeu(Exception):
    """O pedido não pode ser feito: a mensagem vai pro modelo (e o cartão nem aparece)."""


# — Os caminhos ——————————————————————————————————————————————————————————————————

def _caminho(bruto, projeto: str | None) -> Path:
    """Absoluto; ou "Documentos/x.pdf" (como o listar_pasta mostra, a partir de
    uma pasta autorizada); ou a partir da pasta do projeto (a de trabalho do
    Solis sem projeto), como no Write. Sem seguir atalho: mover um atalho move
    o atalho, não o que ele aponta."""
    from . import agente, pc
    t = str(bruto or '').strip().strip('"')
    if not t:
        raise NaoDeu('Faltou um caminho.')
    p = Path(os.path.expandvars(t)).expanduser()
    if not p.is_absolute():
        primeiro, _, resto = t.replace('\\', '/').partition('/')
        raiz = next((Path(r) for r in pc.pastas() if Path(r).name.lower() == primeiro.lower()), None)
        p = (raiz / resto) if raiz is not None else agente._base(projeto) / p
    return Path(os.path.abspath(p))


def _protegidas() -> list[Path]:
    from . import banco
    env = os.environ
    nomes = [env.get('SystemRoot') or env.get('windir'), env.get('ProgramFiles'), env.get('ProgramFiles(x86)'),
             env.get('ProgramW6432'), env.get('ProgramData')]
    lista = [Path(n) for n in nomes if n]
    # O próprio Solis: o banco (e o que mora ao lado dele) e o código do servidor.
    lista += [banco.pasta(), Path(__file__).resolve().parents[1]]
    return [Path(os.path.abspath(p)) for p in lista]


def _igual_ou_dentro(p: Path, pasta: Path) -> bool:
    a, b = os.path.normcase(str(p)), os.path.normcase(str(pasta))
    return a == b or a.startswith(b.rstrip('\\/') + os.sep)


def _proibido(p: Path, destino: bool = False) -> str | None:
    """Por que o Solis não mexe aqui (None: pode). `destino`: a pasta onde algo
    vai entrar (pôr um arquivo na raiz do disco ou na pasta do usuário pode;
    mexer nelas inteiras, não)."""
    if '$recycle.bin' in os.path.normcase(str(p)):
        return 'é a Lixeira'
    if not destino and os.path.normcase(str(p)) == os.path.normcase(p.anchor):
        return 'é a raiz de um disco'
    if not destino and _igual_ou_dentro(Path(os.path.abspath(Path.home())), p):
        return 'é a sua pasta de usuário inteira (ou acima dela)'
    for q in _protegidas():
        if _igual_ou_dentro(p, q):
            return 'é uma pasta do Windows, dos programas ou do próprio Solis'
        if not destino and _igual_ou_dentro(q, p):
            return 'tem dentro uma pasta do Windows, dos programas ou do próprio Solis'
    return None


def _pares(nome: str, entrada: dict) -> list[tuple[str, str | None]]:
    """[(de, para)] do jeito que o modelo mandou (a lista, ou um só)."""
    if nome == 'apagar_arquivos':
        lista = entrada.get('caminhos') or entrada.get('caminho') or entrada.get('itens') or []
        if isinstance(lista, str):
            lista = [lista]
        return [((i.get('de') or i.get('caminho')) if isinstance(i, dict) else i, None) for i in lista]
    lista = entrada.get('itens') or []
    if isinstance(lista, dict):
        lista = [lista]
    if not lista and (entrada.get('de') or entrada.get('origem')):
        lista = [entrada]
    return [(i.get('de') or i.get('origem'), i.get('para') or i.get('destino')) for i in lista if isinstance(i, dict)]


def conferir(nome: str, entrada: dict, projeto: str | None = None) -> list[tuple[Path, Path | None]]:
    """[(origem, destino final)] prontos pra fazer, ou NaoDeu com o porquê."""
    nome = nome.removeprefix('mcp__solis__')
    pares = _pares(nome, entrada)
    if not pares:
        raise NaoDeu('Faltou a lista do que mexer.')
    if len(pares) > ITENS_MAX:
        raise NaoDeu(f'São {len(pares)} itens: no máximo {ITENS_MAX} por pedido. Divida em partes.')
    saida: list[tuple[Path, Path | None]] = []
    destinos: set[str] = set()
    for de, para in pares:
        o = _caminho(de, projeto)
        if not os.path.lexists(o):
            raise NaoDeu(f'Não existe: {o}.')
        if motivo := _proibido(o):
            raise NaoDeu(f'Não mexo em {o}: {motivo}.')
        if nome == 'apagar_arquivos':
            if not _tem_lixeira(o):
                raise NaoDeu(f'{o.anchor} não tem Lixeira (pendrive ou rede): apagar ali é pra sempre, e o Solis só '
                             'manda pra Lixeira. Diga ao Matheus que, se quiser, ele apaga.')
            saida.append((o, None))
            continue
        if not para:
            raise NaoDeu(f'Faltou pra onde vai {o.name}.')
        d = _caminho(para, projeto)
        # Só a caixa das letras muda ("relatorio" → "Relatorio"): no Windows é o
        # mesmo caminho, e renomear assim vale (copiar, não).
        so_a_caixa = os.path.normcase(str(d)) == os.path.normcase(str(o)) and str(d) != str(o)
        if d.is_dir() and not so_a_caixa and os.path.normcase(str(d)) != os.path.normcase(str(o)):
            d = d / o.name
        if os.path.normcase(str(d)) == os.path.normcase(str(o)) and not (so_a_caixa and nome == 'mover_arquivos'):
            raise NaoDeu(f'{o.name} já está em {o.parent}.')
        if not so_a_caixa and os.path.lexists(d):
            raise NaoDeu(f'Já existe {d}: o Solis não escreve por cima. Escolha outro nome, ou apague o que está lá '
                         'antes (vai pra Lixeira).')
        if o.is_dir() and not so_a_caixa and _igual_ou_dentro(d, o):
            raise NaoDeu(f'Não dá pra pôr a pasta {o.name} dentro dela mesma.')
        if motivo := _proibido(d.parent, destino=True):
            raise NaoDeu(f'Não ponho nada em {d.parent}: {motivo}.')
        chave = os.path.normcase(str(d))
        if chave in destinos:
            raise NaoDeu(f'Dois itens iriam pro mesmo lugar: {d}.')
        destinos.add(chave)
        saida.append((o, d))
    return saida


def recusa(nome: str, entrada: dict, projeto: str | None = None) -> str | None:
    """Antes do cartão: por que não dá (None: pode pedir)."""
    try:
        conferir(nome, entrada, projeto)
    except NaoDeu as e:
        return str(e)
    except (OSError, ValueError, TypeError) as e:
        return f'Não deu: {e}.'
    return None


# — O cartão ——————————————————————————————————————————————————————————————————————

def _tamanho(p: Path, limite: int = 5000) -> tuple[int, int, bool]:
    """(bytes, arquivos, passou do limite de arquivos olhados)."""
    if not p.is_dir():
        try:
            return p.stat().st_size, 1, False
        except OSError:
            return 0, 1, False
    total = n = 0
    for raiz, _, arquivos in os.walk(p):
        for a in arquivos:
            n += 1
            if n > limite:
                return total, n, True
            try:
                total += os.path.getsize(os.path.join(raiz, a))
            except OSError:
                pass
    return total, n, False


def _bytes(n: int) -> str:
    for unidade, base in (('GB', 1 << 30), ('MB', 1 << 20), ('KB', 1 << 10)):
        if n >= base:
            return f'{n / base:.1f} {unidade}'.replace('.', ',')
    return f'{n} bytes'


def _itens_texto(n: int) -> str:
    return '1 item' if n == 1 else f'{n} itens'


def descrever(nome: str, entrada: dict, projeto: str | None = None) -> tuple[str, str]:
    """(o resumo do cartão, a lista do que muda, uma linha por item)."""
    nome = nome.removeprefix('mcp__solis__')
    pares = conferir(nome, entrada, projeto)
    linhas = []
    total = arquivos = 0
    mais = False
    for o, d in pares:
        b, n, passou = _tamanho(o)
        total, arquivos, mais = total + b, arquivos + n, mais or passou
        pasta = f' (pasta, {n}{"+" if passou else ""} arquivos)' if o.is_dir() else ''
        linhas.append(f'{o}{pasta} → {d}' if d is not None else f'{o}{pasta}')
    peso = f' ({_bytes(total)}{" ou mais" if mais else ""})' if total else ''
    if nome == 'apagar_arquivos':
        um = pares[0][0].name
        resumo = f'Mandar {um if len(pares) == 1 else _itens_texto(len(pares))} pra Lixeira{peso}'
    else:
        verbo = 'Mover' if nome == 'mover_arquivos' else 'Copiar'
        pastas = {d.parent for _, d in pares}
        if nome == 'mover_arquivos' and all(o.parent == d.parent for o, d in pares):
            o, d = pares[0]
            resumo = (f'Renomear {o.name} para {d.name}' if len(pares) == 1
                      else f'Renomear {_itens_texto(len(pares))} em {o.parent}')
        elif len(pastas) == 1:
            o = pares[0][0]
            resumo = f'{verbo} {o.name if len(pares) == 1 else _itens_texto(len(pares))} pra {next(iter(pastas))}{peso}'
        else:
            resumo = f'{verbo} {_itens_texto(len(pares))}{peso}'
    return resumo, '\n'.join(linhas)


def alvo(nome: str, entrada: dict) -> str:
    """O passo na conversa, sem olhar o disco (depois de mover, a origem já não
    existe): "rascunho.txt → final.txt", "3 itens → Trabalho", "foto.jpg"."""
    nome = nome.removeprefix('mcp__solis__')
    pares = [(str(de or '').replace('\\', '/').rstrip('/'), str(para or '').replace('\\', '/').rstrip('/'))
             for de, para in _pares(nome, entrada)]
    if not pares:
        return ''

    def base(t: str) -> str:
        return t.rsplit('/', 1)[-1]

    if nome == 'apagar_arquivos':
        return base(pares[0][0]) if len(pares) == 1 else _itens_texto(len(pares))
    if len(pares) == 1:
        return f'{base(pares[0][0])} → {base(pares[0][1])}'
    # Vários: a pasta de destino, se é uma só ("Trabalho", ou a de cada item
    # quando o para traz o nome do arquivo junto).
    pastas = {base(para) if base(para) != base(de) and '.' not in base(para) else base(para.rsplit('/', 1)[0])
              for de, para in pares if '/' in para}
    return _itens_texto(len(pares)) + (f' → {next(iter(pastas))}' if len(pastas) == 1 else '')


# — A Lixeira do Windows ———————————————————————————————————————————————————————————

def _tem_lixeira(p: Path) -> bool:
    """Só os discos do PC (fixos) têm Lixeira; pendrive e rede apagam pra sempre."""
    if os.name != 'nt':
        return False
    import ctypes
    return ctypes.windll.kernel32.GetDriveTypeW(str(Path(p.anchor))) == 3  # DRIVE_FIXED


def _lixo_do_windows(p: Path) -> None:
    """Pra Lixeira, pelo SHFileOperation (o mesmo do Delete no Explorer). Se não
    couber na Lixeira, o Windows pergunta antes de apagar pra sempre
    (FOF_WANTNUKEWARNING): sem a pergunta, ele apagaria calado."""
    import ctypes
    from ctypes import wintypes

    class OP(ctypes.Structure):
        _fields_ = [('hwnd', wintypes.HWND), ('wFunc', wintypes.UINT), ('pFrom', wintypes.LPCWSTR),
                    ('pTo', wintypes.LPCWSTR), ('fFlags', ctypes.c_ushort), ('fAnyOperationsAborted', wintypes.BOOL),
                    ('hNameMappings', ctypes.c_void_p), ('lpszProgressTitle', wintypes.LPCWSTR)]

    op = OP(None, 3, str(p) + '\0', None, 0x40 | 0x10 | 0x4 | 0x400 | 0x4000, False, None, None)
    r = ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op))
    if r != 0 or op.fAnyOperationsAborted:
        raise OSError(f'o Windows não mandou pra Lixeira (código {r})')


def _ler_info(arquivo: Path) -> tuple[str, float] | None:
    """O $I da Lixeira: (o caminho de onde veio, quando foi apagado, em epoch)."""
    try:
        dados = arquivo.read_bytes()
        versao, _, ft = struct.unpack_from('<qqq', dados, 0)
        if versao == 2:
            n = struct.unpack_from('<i', dados, 24)[0]
            caminho = dados[28:28 + 2 * n].decode('utf-16-le')
        else:
            caminho = dados[24:24 + 520].decode('utf-16-le')
        return caminho.split('\0', 1)[0], (ft - 116444736000000000) / 1e7
    except (OSError, struct.error, UnicodeDecodeError):
        return None


def _achar_na_lixeira(original: Path, desde: float) -> Path | None:
    """O $R que o Windows criou pra `original`, apagado de `desde` em diante."""
    raiz = Path(original.anchor) / '$Recycle.Bin'
    achados: list[tuple[float, Path]] = []
    try:
        pastas = [q for q in raiz.iterdir() if q.is_dir()]
    except OSError:
        return None
    alvo = os.path.normcase(str(original))
    for pasta in pastas:
        try:
            infos = list(pasta.glob('$I*'))
        except OSError:
            continue
        for i in infos:
            lido = _ler_info(i)
            if lido and os.path.normcase(lido[0]) == alvo and lido[1] >= desde - 5:
                r = i.with_name('$R' + i.name[2:])
                if os.path.lexists(r):
                    achados.append((lido[1], r))
    return max(achados)[1] if achados else None


def pra_lixeira(p: Path, espera: float = 3.0) -> str:
    """Manda pra Lixeira; devolve o lugar dele lá ($R...), pro voltar atrás. Numa
    pasta, o Windows escreve o $I uns 10 a 50 ms depois de voltar (medido em
    02/12/2026): por isso procura de novo até `espera` segundos."""
    antes = time.time()
    _lixo_do_windows(p)
    if os.path.lexists(p):
        raise OSError('continua no lugar')
    limite = time.monotonic() + espera
    while True:
        r = _achar_na_lixeira(p, antes)
        if r or time.monotonic() >= limite:
            return str(r) if r else ''
        time.sleep(0.05)


def da_lixeira(guardado: str, original: Path) -> None:
    """Tira da Lixeira e põe de volta onde estava (e some da lista da Lixeira)."""
    r = Path(guardado)
    if not guardado or not os.path.lexists(r):
        raise OSError('não está mais na Lixeira (foi esvaziada ou restaurada)')
    original.parent.mkdir(parents=True, exist_ok=True)
    os.replace(r, original)
    info = r.with_name('$I' + r.name[2:])
    try:
        info.unlink()
    except OSError:
        pass


# — Fazer e desfazer ——————————————————————————————————————————————————————————————

def _pastas_novas(d: Path) -> list[str]:
    """As pastas que faltam até `d` (criadas aqui; o voltar atrás tira se vazias)."""
    faltam = []
    p = d
    while not p.exists() and p.parent != p:
        faltam.append(str(p))
        p = p.parent
    d.mkdir(parents=True, exist_ok=True)
    return faltam


def fazer(nome: str, entrada: dict, conversa: int | None = None, projeto: str | None = None) -> str:
    """Faz e conta, item por item (um que falha não desfaz os outros)."""
    from . import banco
    nome = nome.removeprefix('mcp__solis__')
    tipo = _TIPO[nome]
    pares = conferir(nome, entrada, projeto)
    feitos, erros = [], []
    for o, d in pares:
        try:
            extra: dict = {}
            if tipo == 'apagar':
                extra['lixeira'] = pra_lixeira(o)
            else:
                extra['pastas'] = _pastas_novas(d.parent)
                if tipo == 'mover':
                    shutil.move(str(o), str(d))
                elif o.is_dir():
                    shutil.copytree(o, d, symlinks=True)
                else:
                    shutil.copy2(o, d)
        except OSError as e:
            erros.append(f'{o}: {e.strerror or e}')
            continue
        feitos.append(f'{o} → {d}' if d is not None else str(o))
        if conversa is not None:
            banco.guardar_operacao(conversa, tipo, str(o), str(d) if d is not None else None, extra)
    verbo = {'mover': 'Movi', 'copiar': 'Copiei', 'apagar': 'Mandei pra Lixeira'}[tipo]
    partes = []
    if feitos:
        partes.append(f'{verbo} {_itens_texto(len(feitos))}:\n' + '\n'.join(feitos))
    if erros:
        partes.append(f'Não consegui {_itens_texto(len(erros))}:\n' + '\n'.join(erros))
    if conversa is not None:
        banco.registrar_acao(conversa, nome, entrada, f'{verbo.lower()} {len(feitos)}, falharam {len(erros)}',
                             not erros)
    return '\n'.join(partes) + ('\nO voltar atrás desfaz.' if feitos else '')


def _tirar_pastas(pastas: list[str]) -> None:
    for p in pastas:  # da mais funda pra mais rasa
        try:
            os.rmdir(p)
        except OSError:
            break


def voltar(operacoes: list[dict], simular: bool = False) -> dict:
    """Desfaz da última pra primeira (banco.operacoes_desde). O mesmo formato do
    voltar das edições (editar.voltar): {arquivos, mais, menos, erros}."""
    arquivos: list[str] = []
    erros: list[str] = []
    for op in operacoes:
        o = Path(op['origem'])
        d = Path(op['destino']) if op.get('destino') else None
        extra = op.get('extra') or {}
        try:
            if op['tipo'] == 'mover':
                if not os.path.lexists(d):
                    raise OSError(f'não está mais em {d}')
                if os.path.lexists(o) and os.path.normcase(str(o)) != os.path.normcase(str(d)):
                    raise OSError('já tem outro no lugar de antes')
                if not simular:
                    o.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(d), str(o))
                    _tirar_pastas(extra.get('pastas') or [])
                arquivos.append(str(o))
            elif op['tipo'] == 'copiar':
                if os.path.lexists(d):
                    if not simular:
                        pra_lixeira(d, espera=0)  # a cópia não volta: não precisa esperar o $I
                        _tirar_pastas(extra.get('pastas') or [])
                    arquivos.append(str(d))
            elif op['tipo'] == 'apagar':
                if os.path.lexists(o):
                    raise OSError('já tem outro no lugar')
                guardado = extra.get('lixeira') or ''
                if not guardado or not os.path.lexists(guardado):
                    raise OSError('não está mais na Lixeira (foi esvaziada ou restaurada)')
                if not simular:
                    da_lixeira(guardado, o)
                arquivos.append(str(o))
        except OSError as e:
            erros.append(f'{o}: {e.strerror or e}')
    return {'arquivos': arquivos, 'mais': 0, 'menos': 0, 'erros': erros}


