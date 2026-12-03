"""A lista "proibido" (03/12/2026): o que o Solis nunca faz, com nenhum cérebro,
nem com o ok do Matheus. Os níveis de permissão (docs/IDEIAS.md): livre, pergunta
antes (o cartão, aprovacoes.py) e proibido — este.

Confere antes de tudo, no portão por onde todo cérebro passa: o can_use_tool do
Claude e o corpo dos de API e do local (aprovacoes.decidir), e um hook antes de
cada ferramenta do Claude (agente.py), porque as livres dele (allowed_tools) não
passam pelo can_use_tool. Proibido não tem cartão: a recusa volta pro cérebro
dizendo que não há outro caminho, e a conversa mostra a etapa "proibido".

Quatro grupos, cada um com os itens (o Matheus muda em Configurações → Proibido):
  - senhas: os gerenciadores de senha, os arquivos de senha e de chave, e digitar
    num campo de senha (a acessibilidade do Windows marca o campo: STATE_SYSTEM_PROTECTED);
  - banco: os sites e as janelas de banco e de pagamento;
  - documentos: digitar número de cartão (Luhn) ou CPF (os dígitos verificadores);
  - seus: o que ele puser.
Cada item tem um tipo: site (o domínio e os subdomínios), programa (o .exe),
arquivo (nome, extensão ou caminho, com * e %APPDATA%) ou janela (palavras no
título da janela, sem ligar pra acento e maiúscula).
"""
import fnmatch
import logging
import os
import re
import unicodedata
from dataclasses import dataclass
from urllib.parse import urlparse

log = logging.getLogger('solis.proibido')

CHAVE = 'proibido'
TIPOS = ('site', 'programa', 'arquivo', 'janela')
ITENS_MAX = 300
VALOR_MAX = 200


def _itens(tipo: str, *valores: str) -> list[dict]:
    return [{'tipo': tipo, 'valor': v} for v in valores]


# A ordem é a da tela. `regra`: o que vale além dos itens (não se edita, só liga e desliga).
CATEGORIAS: dict[str, dict] = {
    'senhas': {
        'nome': 'Senhas',
        'explica': 'Os gerenciadores de senha, os arquivos de senha e de chave (o cofre do KeePass, as senhas '
                   'salvas do navegador, as chaves SSH) e digitar num campo de senha.',
        'regra': 'digitar num campo de senha',
        'padrao': [
            *_itens('programa', 'keepass.exe', 'keepassxc.exe', '1password.exe', 'bitwarden.exe', 'lastpass.exe',
                    'dashlane.exe', 'nordpass.exe', 'enpass.exe'),
            *_itens('arquivo', '*.kdbx', '*.kdb', '*.1pux', '*.1pif', '*.opvault', 'Login Data',
                    'Login Data For Account', 'key4.db', 'logins.json', 'id_rsa', 'id_ed25519', 'id_ecdsa',
                    'id_dsa', r'%APPDATA%\Microsoft\Credentials', r'%LOCALAPPDATA%\Microsoft\Credentials',
                    r'%APPDATA%\Microsoft\Protect'),
            *_itens('janela', 'Gerenciador de Credenciais', 'Credential Manager'),
        ],
    },
    'banco': {
        'nome': 'Banco e pagamentos',
        'explica': 'Os sites e as janelas de banco, corretora e pagamento: o Solis não abre, não lê, não clica e '
                   'não vê a tela enquanto um deles está na frente.',
        'padrao': [
            *_itens('site', 'itau.com.br', 'bb.com.br', 'bradesco.com.br', 'caixa.gov.br', 'santander.com.br',
                    'nubank.com.br', 'bancointer.com.br', 'inter.co', 'c6bank.com.br', 'bancopan.com.br',
                    'sicoob.com.br', 'sicredi.com.br', 'btgpactual.com', 'xpi.com.br', 'rico.com.vc',
                    'clear.com.br', 'mercadopago.com.br', 'picpay.com', 'pagbank.com.br', 'pagseguro.uol.com.br',
                    'paypal.com', 'wise.com', 'binance.com'),
            *_itens('janela', 'Itaú', 'Bradesco', 'Nubank', 'Banco do Brasil', 'Caixa Econômica', 'Santander',
                    'Banco Inter', 'C6 Bank', 'Sicoob', 'Sicredi', 'Mercado Pago', 'PicPay', 'PayPal', 'PagBank',
                    'Internet Banking'),
        ],
    },
    'documentos': {
        'nome': 'Cartão e CPF',
        'explica': 'Digitar número de cartão ou CPF numa janela, numa página ou no terminal (o Solis reconhece '
                   'pelos dígitos de conferência, não pelo formato).',
        'regra': 'digitar número de cartão ou CPF',
        'padrao': [],
    },
    'seus': {
        'nome': 'Os seus',
        'explica': 'Qualquer site, programa, arquivo ou janela que você quiser fora do alcance do Solis.',
        'padrao': [],
    },
}


@dataclass
class Recusa:
    """Por que não: o grupo, o que bateu (sem número de cartão nem CPF) e o texto pro cérebro."""
    categoria: str
    o_que: str

    @property
    def grupo(self) -> str:
        return CATEGORIAS[self.categoria]['nome']

    @property
    def texto(self) -> str:
        return (f'Proibido pela lista do Matheus ({self.grupo}: {self.o_que}). Nenhum cérebro faz isso, nem com o ok '
                'dele, e não há outro caminho: não tente pelo terminal, pelo navegador nem pela tela. Diga a ele que '
                'está na lista "proibido" (Configurações → Proibido).')

    def etapa(self) -> dict:
        return {'categoria': self.categoria, 'grupo': self.grupo, 'o_que': self.o_que}


# — a lista guardada ———————————————————————————————————————————————————————————
def _guardado() -> dict:
    from . import banco
    try:
        valor = banco.ajuste(CHAVE)
    except Exception:  # noqa: BLE001 — sem banco (um teste, o começo): o padrão
        return {}
    return valor if isinstance(valor, dict) else {}


def grupos() -> list[dict]:
    """Os quatro grupos como valem agora: ligado, os itens e se é o padrão."""
    g = _guardado()
    saida = []
    for cid, c in CATEGORIAS.items():
        meu = g.get(cid) or {}
        itens = meu.get('itens')
        saida.append({
            'id': cid, 'nome': c['nome'], 'explica': c['explica'], 'regra': c.get('regra'),
            'ligado': True if cid == 'seus' else bool(meu.get('ligado', True)),
            'itens': itens if isinstance(itens, list) else list(c['padrao']),
            'padrao': not isinstance(itens, list), 'tem_padrao': bool(c['padrao']),
        })
    return saida


def _limpar(itens) -> list[dict]:
    if not isinstance(itens, list):
        raise ValueError('a lista veio errada')
    vistos, limpos = set(), []
    for i in itens:
        tipo = str((i or {}).get('tipo') or '')
        valor = str((i or {}).get('valor') or '').strip()
        if tipo not in TIPOS:
            raise ValueError(f'tipo desconhecido: {tipo or "vazio"}')
        if not valor or len(valor) > VALOR_MAX:
            raise ValueError('cada item precisa de 1 a 200 letras')
        if tipo == 'site':
            valor = dominio(valor)
            if not valor:
                raise ValueError('esse site não parece um endereço (ex.: itau.com.br)')
        if tipo == 'programa' and not valor.lower().endswith('.exe'):
            valor += '.exe'
        chave = (tipo, valor.lower())
        if chave not in vistos:
            vistos.add(chave)
            limpos.append({'tipo': tipo, 'valor': valor})
    if len(limpos) > ITENS_MAX:
        raise ValueError(f'no máximo {ITENS_MAX} itens por grupo')
    return limpos


def mudar(categoria: str, ligado: bool | None = None, itens: list | None = None, restaurar: bool = False) -> list[dict]:
    """Muda um grupo (pela tela): liga ou desliga, troca os itens ou volta ao padrão."""
    from . import banco
    if categoria not in CATEGORIAS:
        raise ValueError('esse grupo não existe')
    g = _guardado()
    meu = dict(g.get(categoria) or {})
    if ligado is not None and categoria != 'seus':
        meu['ligado'] = bool(ligado)
    if restaurar:
        meu.pop('itens', None)
    elif itens is not None:
        meu['itens'] = _limpar(itens)
    g[categoria] = meu
    banco.guardar_ajuste(CHAVE, g)
    return grupos()


# — conferir ————————————————————————————————————————————————————————————————————
def _sem_acento(t: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if unicodedata.category(c) != 'Mn')


def dominio(valor: str) -> str:
    """'itau.com.br' de 'https://www.itau.com.br/x', 'www.itau.com.br' ou 'itau.com.br'; '' se não é um."""
    v = valor.strip().lower()
    if '://' not in v:
        v = 'http://' + v
    host = (urlparse(v).hostname or '').removeprefix('www.')
    return host if re.fullmatch(r'(?:[a-z0-9-]+\.)+[a-z0-9-]{2,}', host) else ''


def _site_bate(host: str, item: str) -> bool:
    host = host.lower().removeprefix('www.')
    return bool(host) and (host == item or host.endswith('.' + item))


def _caminho(c: str) -> str:
    c = os.path.expandvars(os.path.expanduser(str(c).strip().strip('"')))
    c = c.replace('/', '\\').lower()
    if os.name == 'nt':
        c = os.path.normpath(c).lower()
    return c.rstrip('\\')


def _arquivo_bate(caminho: str, item: str) -> bool:
    c, pat = _caminho(caminho), _caminho(item)
    if '\\' in pat:
        return fnmatch.fnmatchcase(c, pat) or c.startswith(pat + '\\') or fnmatch.fnmatchcase(c, pat + '\\*')
    return fnmatch.fnmatchcase(c.rsplit('\\', 1)[-1], pat)


def arquivos_da_lista() -> list[str]:
    """Os itens de arquivo ligados (pra quem varre pastas pular de uma vez: pc.buscar_arquivos)."""
    return [i['valor'] for g in grupos() if g['ligado'] for i in g['itens'] if i['tipo'] == 'arquivo']


def arquivo_fora(caminho: str, itens: list[str]) -> bool:
    return any(_arquivo_bate(caminho, v) for v in itens)


def _arquivo_no_texto(texto: str, item: str) -> bool:
    """Um comando que fala do arquivo ("type senhas.kdbx", "cat ~/.ssh/id_rsa"): o
    pedaço fixo do item, sem colar em letra dos lados (id_rsa.pub não é id_rsa)."""
    t = texto.lower().replace('/', '\\')
    pat = item.lower().replace('/', '\\')
    if '\\' in pat:
        # Um caminho: as duas últimas partes (microsoft\credentials), sem o %VAR%.
        partes = [p for p in pat.split('\\') if p and '%' not in p and '*' not in p]
        literal = '\\'.join(partes[-2:])
    else:
        literal = pat.replace('*', '')
    if len(literal) < 3:
        return False
    antes = '' if literal.startswith('.') else r'(?<![a-z0-9_-])'
    return re.search(antes + re.escape(literal) + r'(?![a-z0-9_.-])', t) is not None


def _janela_bate(processo: str, titulo: str, item: dict) -> bool:
    if item['tipo'] == 'programa':
        return processo.lower() == item['valor'].lower()
    if item['tipo'] == 'janela':
        n = _sem_acento(item['valor'])
        return bool(n) and re.search(r'(?<!\w)' + re.escape(n) + r'(?!\w)', _sem_acento(titulo)) is not None
    return False


_HOST = re.compile(r'(?<![\w.@-])((?:[a-z0-9-]+\.)+[a-z]{2,})(?![\w-])', re.I)


def _luhn(d: str) -> bool:
    s = 0
    for i, c in enumerate(reversed(d)):
        n = int(c) * (2 if i % 2 else 1)
        s += n - 9 if n > 9 else n
    return s % 10 == 0


def _cpf_valido(d: str) -> bool:
    if len(d) != 11 or d == d[0] * 11:
        return False
    for n in (9, 10):
        soma = sum(int(d[i]) * (n + 1 - i) for i in range(n))
        if (soma * 10 % 11) % 10 != int(d[n]):
            return False
    return True


def documento(texto: str) -> str | None:
    """'um número de cartão' ou 'um CPF' se o texto tem um (nunca o número)."""
    for m in re.finditer(r'(?<![\d.])\d(?:[ -]?\d){12,18}(?![\d])', texto):
        d = re.sub(r'\D', '', m.group())
        # Os cartões começam com 3 a 6 (Amex, Visa, Master, Elo, Hipercard...):
        # um carimbo de tempo em ms (17...) passa no Luhn 1 vez em 10, e assim não.
        if 13 <= len(d) <= 19 and d[0] in '3456' and _luhn(d):
            return 'um número de cartão'
    for m in re.finditer(r'(?<![\d.])\d{3}\.?\d{3}\.?\d{3}-?\d{2}(?![\d])', texto):
        if _cpf_valido(re.sub(r'\D', '', m.group())):
            return 'um CPF'
    return None


_SENHA = re.compile(r'\b(senha|password|passwd|passcode|palavra[- ]passe|contrase[nñ]a)\b', re.I)

# O que cada ferramenta traz de arquivo, de texto digitado e de janela.
_DIGITAM = {'mcp__solis__tela_digitar': 'texto', 'mcp__navegador__browser_type': 'text'}
_TELA = {'tela_clicar', 'tela_digitar', 'tela_tecla', 'tela_rolar', 'tela_mover', 'tela_ver', 'tela_ler',
         'olhar_tela'}
_NO_PONTO = {'tela_clicar', 'tela_rolar', 'tela_mover'}
_PASTA = {'Glob', 'Grep', 'LS', 'mcp__solis__listar_pasta'}


def _caminhos(nome: str, entrada: dict) -> list[str]:
    curto = nome.removeprefix('mcp__solis__')
    if curto in ('mover_arquivos', 'copiar_arquivos'):
        itens = entrada.get('itens')
        itens = itens if isinstance(itens, list) else [entrada]
        return [str(x.get(k)) for x in itens if isinstance(x, dict) for k in ('de', 'para') if x.get(k)]
    if curto == 'apagar_arquivos':
        c = entrada.get('caminhos')
        return [str(x) for x in (c if isinstance(c, list) else [c]) if x]
    if nome == 'mcp__navegador__browser_file_upload':
        return [str(x) for x in entrada.get('paths') or []]
    return [str(entrada[k]) for k in ('file_path', 'notebook_path', 'path', 'caminho') if entrada.get(k)]


def _textos_digitados(nome: str, entrada: dict) -> list[str]:
    if nome in _DIGITAM:
        return [str(entrada.get(_DIGITAM[nome]) or '')]
    if nome == 'mcp__navegador__browser_fill_form':
        return [str(f.get('value') or '') for f in entrada.get('fields') or [] if isinstance(f, dict)]
    if nome in ('Bash', 'PowerShell'):
        return [str(entrada.get('command') or '')]
    return []


def _campos_do_navegador(nome: str, entrada: dict) -> list[str]:
    if nome == 'mcp__navegador__browser_type':
        return [str(entrada.get('element') or '')]
    if nome == 'mcp__navegador__browser_fill_form':
        return [str(f.get('name') or '') for f in entrada.get('fields') or [] if isinstance(f, dict)]
    return []


def _sites(nome: str, entrada: dict, pagina: str | None) -> list[str]:
    from . import navegador
    if navegador.acao(nome):
        destino = navegador.destino(nome, entrada)
        return [h for h in (dominio(destino or ''), dominio(pagina or '')) if h]
    if nome == 'WebFetch':
        return [h for h in (dominio(str(entrada.get('url') or '')),) if h]
    if nome in ('Bash', 'PowerShell'):
        return [m.group(1).lower() for m in _HOST.finditer(str(entrada.get('command') or ''))]
    return []


def janela_da_acao(nome: str, entrada: dict) -> tuple[str, str] | None:
    """(processo, título) de onde uma ação na tela cai ou do que a tela mostra na frente."""
    curto = nome.removeprefix('mcp__solis__')
    if curto not in _TELA or os.name != 'nt':
        return None
    from . import tela
    try:
        if curto in _NO_PONTO:
            return tela.janela_em(*tela._real(float(entrada.get('x', -1)), float(entrada.get('y', -1))))
        return tela.janela_ativa()
    except Exception:  # noqa: BLE001 — sem janela (tela bloqueada): sem o que conferir
        return None


def da_janela(processo: str, titulo: str, lista: list[dict] | None = None) -> Recusa | None:
    """A janela (o programa e o título) está na lista?"""
    for g in lista if lista is not None else grupos():
        if not g['ligado']:
            continue
        for item in g['itens']:
            if _janela_bate(processo or '', titulo or '', item):
                return Recusa(g['id'], f'{"o programa" if item["tipo"] == "programa" else "a janela"} {item["valor"]}')
    return None


def conferir(nome: str, entrada: dict, pagina: str | None = None, janela: tuple[str, str] | None = None,
             local: bool = True) -> Recusa | None:
    """Se a ferramenta, com essa entrada, cai na lista: a Recusa; senão None.
    `janela`: de onde a ação na tela cai (quando quem chama já sabe); `local`:
    a tela é a deste PC (no servidor, a tela é a do PC lá longe: corpo_remoto)."""
    entrada = entrada if isinstance(entrada, dict) else {}
    lista = grupos()
    ligado = {g['id']: g['ligado'] for g in lista}
    comando = str(entrada.get('command') or '') if nome in ('Bash', 'PowerShell') else ''

    # A própria lista: nenhum cérebro tira item dela (o servidor do Solis no PC
    # não pede senha, e o terminal chega nele).
    if comando and re.search(r'/proibido\b', comando, re.I):
        return Recusa('seus', 'mudar a própria lista "proibido" (só você, em Configurações)')

    sites = _sites(nome, entrada, pagina)
    caminhos = _caminhos(nome, entrada)
    for g in lista:
        if not g['ligado']:
            continue
        for item in g['itens']:
            t, v = item['tipo'], item['valor']
            if t == 'site' and any(_site_bate(h, v.lower()) for h in sites):
                return Recusa(g['id'], f'o site {v}')
            if t == 'arquivo':
                if any(_arquivo_bate(c, v) for c in caminhos):
                    return Recusa(g['id'], f'o arquivo {v}')
                if comando and _arquivo_no_texto(comando, v):
                    return Recusa(g['id'], f'o arquivo {v}')

    if ligado.get('documentos'):
        for texto in _textos_digitados(nome, entrada):
            achado = documento(texto)
            if achado:
                return Recusa('documentos', f'digitar {achado}')

    if ligado.get('senhas'):
        if any(_SENHA.search(c) for c in _campos_do_navegador(nome, entrada)):
            return Recusa('senhas', 'digitar num campo de senha')
        if nome == 'mcp__solis__tela_digitar' and local and campo_de_senha():
            return Recusa('senhas', 'digitar num campo de senha')

    if janela is None and local:
        janela = janela_da_acao(nome, entrada)
    if janela and any(janela):
        return da_janela(janela[0], janela[1], lista)
    return None


# — o campo de senha (a acessibilidade do Windows) ———————————————————————————————
# MSAA, pelo ctypes (sem pacote novo): o campo com o foco, na janela da frente,
# marcado STATE_SYSTEM_PROTECTED — o que o Windows, o Chrome, o Edge e o Firefox
# põem no campo de senha.
_PROTEGIDO = 0x20000000  # STATE_SYSTEM_PROTECTED
_OBJID_CLIENT = -4
_VT_I4, _VT_DISPATCH = 3, 9


def _iid_iaccessible():
    import ctypes
    import uuid as _uuid

    class GUID(ctypes.Structure):
        _fields_ = [('Data1', ctypes.c_ulong), ('Data2', ctypes.c_ushort), ('Data3', ctypes.c_ushort),
                    ('Data4', ctypes.c_ubyte * 8)]
    u = _uuid.UUID('618736e0-3c3d-11cf-810c-00aa00389b71')
    g = GUID(u.time_low, u.time_mid, u.time_hi_version)
    g.Data4[:] = list(u.bytes[8:])
    return GUID, g


def _variante():
    import ctypes

    class VARIANT(ctypes.Structure):
        # 24 bytes no Windows de 64 bits (16 no de 32): vt, 3 reservados e a união.
        _fields_ = [('vt', ctypes.c_ushort), ('r1', ctypes.c_ushort), ('r2', ctypes.c_ushort),
                    ('r3', ctypes.c_ushort), ('valor', ctypes.c_void_p), ('extra', ctypes.c_void_p)]
    return VARIANT


def _metodo(obj, indice: int, *tipos):
    """O método `indice` da tabela do objeto COM (IUnknown 0-2, IDispatch 3-6, IAccessible 7+)."""
    import ctypes
    vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *tipos)(vtbl[indice])


def _estado(acc, filho: int) -> int:
    """IAccessible::get_accState (índice 14) do filho (0 = o próprio)."""
    import ctypes
    VARIANT = _variante()
    v, saida = VARIANT(vt=_VT_I4, valor=filho), VARIANT()
    if _metodo(acc, 14, VARIANT, ctypes.POINTER(VARIANT))(acc, v, ctypes.byref(saida)) < 0:
        return 0
    return (saida.valor or 0) & 0xFFFFFFFF if saida.vt == _VT_I4 else 0


def _soltar(obj) -> None:
    if obj:
        _metodo(obj, 2)(obj)  # IUnknown::Release


def protegido_na_janela(hwnd: int) -> bool:
    """O que tem o foco dentro da janela `hwnd` é um campo de senha?"""
    import ctypes
    GUID, iid = _iid_iaccessible()
    VARIANT = _variante()
    acc = ctypes.c_void_p()
    oleacc = ctypes.oledll.oleacc
    oleacc.AccessibleObjectFromWindow.argtypes = [ctypes.c_void_p, ctypes.c_long, ctypes.POINTER(GUID),
                                                  ctypes.POINTER(ctypes.c_void_p)]
    try:
        oleacc.AccessibleObjectFromWindow(hwnd, _OBJID_CLIENT, ctypes.byref(iid), ctypes.byref(acc))
    except OSError:
        return False
    if not acc.value:
        return False
    try:
        if _estado(acc, 0) & _PROTEGIDO:
            return True  # o próprio controle (um campo do Windows com ES_PASSWORD)
        foco = VARIANT()
        if _metodo(acc, 18, ctypes.POINTER(VARIANT))(acc, ctypes.byref(foco)) < 0:  # get_accFocus
            return False
        if foco.vt == _VT_I4:
            return bool(foco.valor) and bool(_estado(acc, foco.valor) & _PROTEGIDO)
        if foco.vt == _VT_DISPATCH and foco.valor:
            filho = ctypes.c_void_p(foco.valor)
            outro = ctypes.c_void_p()
            try:
                if _metodo(filho, 0, ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p))(
                        filho, ctypes.byref(iid), ctypes.byref(outro)) < 0 or not outro.value:
                    return False
                try:
                    return bool(_estado(outro, 0) & _PROTEGIDO)
                finally:
                    _soltar(outro)
            finally:
                _soltar(filho)
        return False
    finally:
        _soltar(acc)


def campo_de_senha() -> bool:
    """O foco do teclado, na janela da frente, está num campo de senha? (Só no
    Windows; se a acessibilidade não responder, False: o cartão ainda pergunta.)"""
    if os.name != 'nt':
        return False
    import ctypes
    from ctypes import wintypes

    class GUITHREADINFO(ctypes.Structure):
        _fields_ = [('cbSize', wintypes.DWORD), ('flags', wintypes.DWORD), ('hwndActive', wintypes.HWND),
                    ('hwndFocus', wintypes.HWND), ('hwndCapture', wintypes.HWND), ('hwndMenuOwner', wintypes.HWND),
                    ('hwndMoveSize', wintypes.HWND), ('hwndCaret', wintypes.HWND), ('rcCaret', wintypes.RECT)]
    u = ctypes.windll.user32
    ole32 = ctypes.windll.ole32
    iniciou = ole32.CoInitializeEx(None, 0x2) in (0, 1)  # S_OK, S_FALSE: este fio fala COM
    try:
        frente = u.GetForegroundWindow()
        if not frente:
            return False
        info = GUITHREADINFO(cbSize=ctypes.sizeof(GUITHREADINFO))
        fio = u.GetWindowThreadProcessId(frente, None)
        alvo = info.hwndFocus if u.GetGUIThreadInfo(fio, ctypes.byref(info)) and info.hwndFocus else frente
        return protegido_na_janela(alvo)
    except Exception:  # noqa: BLE001 — a acessibilidade falhou: não decide nada
        log.warning('proibido: não deu pra ver se o campo é de senha', exc_info=True)
        return False
    finally:
        if iniciou:
            ole32.CoUninitialize()
