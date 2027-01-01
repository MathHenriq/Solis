"""A mala: o Solis inteiro num arquivo só, trancado com a senha do servidor (31/12/2026).

O Matheus: "quero jogar todas as memórias, e tudo, sendo em nuvem, nada máquina". O juntar.py leva
assunto por assunto e deixa muita coisa de fora (finanças, agentes, automações, treino). A mala leva o
banco inteiro, então o que for criado amanhã também vai, sem ninguém lembrar de incluir. A mesma mala serve
pra três coisas: a mudança do PC pra nuvem, a cópia de todo dia (copia.py) e montar o Solis noutra máquina.

O que vai: o banco (conversas, memórias, agenda, finanças, treino, agentes, automações, planos, Conhecimento,
as chaves das IAs) e os arquivos dele (os anexos, o que o Solis criou, as peças da oficina, as skills).
O que não vai: arquivo com mais de ARQUIVO_MAX, as pastas de FORA (se refazem sozinhas) e as pastas de projeto dele
no PC, que não são do Solis. Fica dito no manifesto o que ficou.

O que é selado: cada computador tem a sua chave (cofre.py), e a do Windows não sai dele. Aqui cada
valor selado é aberto e selado de novo com uma chave que vai dentro da mala; na chegada, com a chave de lá. Em
nenhum momento o privado fica aberto no disco.

A tranca: AES-GCM em pedaços de 1 MB, com a chave tirada da senha pelo scrypt. O número do pedaço e a marca de "é o
último" entram na conta: mala cortada, mexida ou fora de ordem não abre.
"""
import base64
import contextlib
import hashlib
import io
import json
import logging
import os
import re
import secrets
import shutil
import sqlite3
import tarfile
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath, PureWindowsPath

from . import banco, cofre

log = logging.getLogger('solis.mala')

MARCA = b'SOLIS-MALA1\n'
PEDACO = 1024 * 1024
SELO = 16  # o que o AES-GCM acrescenta a cada pedaço
SCRYPT = {'n': 2 ** 15, 'r': 8, 'p': 1, 'maxmem': 64 * 1024 * 1024, 'dklen': 32}
ARQUIVO_MAX = 50 * 1024 * 1024
CODIGO = '/trabalho/codigo'  # os projetos que nasceram no Solis (codigo.py)
FORA = {'.git', 'node_modules', '.venv', 'venv', '__pycache__', 'target', '.next', '.cache'}
_SELADO = re.compile(r'cofre:v[12]:[A-Za-z0-9+/=]+')

# Do PC pra nuvem: o que só faz sentido na máquina de onde saiu.
SO_DA_MAQUINA = ('descansando', 'servidor', 'servidor_usa_pc', 'servidor_ultima', 'casa', 'copia_ultima', 'pastas_autorizadas', 'tela_ligada', 'memoria_tela',
                 'camera_ligada', 'navegador', 'navegador:chave', 'modelo_local', 'vivo', 'quedas_do_solis')
# E o que a nuvem já sabe e não veio de lá: os celulares ligados nos avisos e a placa do PC.
SO_DA_NUVEM = ('push_vapid', 'push_inscricoes', 'acordar_pc', 'batimento')
# As sessões do Claude Code e o "voltar atrás" apontam pra arquivos do PC.
TABELAS_DA_MAQUINA = ('sessoes_claude', 'pontos_volta', 'copias_volta')
CONTAR = ('conversas', 'mensagens', 'memorias', 'tarefas', 'compromissos', 'lancamentos', 'documentos', 'agentes', 'automacoes',
          'planos', 'treino', 'agendadas', 'projetos', 'anexos')


class MalaRuim(ValueError):
    """Em palavras, pra tela: a senha não é essa, o arquivo veio cortado, é de um Solis mais novo..."""


# — A tranca ————————————————————————————————————————————————————————————————————

def _chave(senha: str, sal: bytes) -> bytes:
    return hashlib.scrypt(senha.encode('utf-8'), salt=sal, **SCRYPT)


def _nonce(base: bytes, numero: int, ultimo: bool) -> bytes:
    return base + numero.to_bytes(4, 'big') + bytes([ultimo])


class _Trancar(io.RawIOBase):
    def __init__(self, saida, senha: str):
        sal, self._base = secrets.token_bytes(16), secrets.token_bytes(7)
        self._cifra, self._saida, self._sobra, self._n = cofre.AESGCM(_chave(senha, sal)), saida, bytearray(), 0
        saida.write(MARCA + sal + self._base)

    def writable(self) -> bool:
        return True

    def write(self, dados) -> int:
        self._sobra += dados
        while len(self._sobra) > PEDACO:  # o último pedaço só sai no close, com a marca dele
            self._soltar(bytes(self._sobra[:PEDACO]), False)
            del self._sobra[:PEDACO]
        return len(dados)

    def _soltar(self, pedaco: bytes, ultimo: bool) -> None:
        self._saida.write(self._cifra.encrypt(_nonce(self._base, self._n, ultimo), pedaco, MARCA))
        self._n += 1

    def close(self) -> None:
        if not self.closed:
            self._soltar(bytes(self._sobra), True)
        super().close()


class _Destrancar(io.RawIOBase):
    def __init__(self, entrada, senha: str):
        topo = entrada.read(len(MARCA) + 23)
        if len(topo) != len(MARCA) + 23 or not topo.startswith(MARCA):
            raise MalaRuim('Este arquivo não é uma cópia do Solis.')
        sal, self._base = topo[len(MARCA):-7], topo[-7:]
        self._cifra, self._entrada, self._n = cofre.AESGCM(_chave(senha, sal)), entrada, 0
        self._aberto, self._proximo = b'', entrada.read(PEDACO + SELO)
        self.acabou = False

    def readable(self) -> bool:
        return True

    def _cortada(self, pedaco: bytes) -> bool:
        """O começo abre com a senha, mas não era pra acabar nele."""
        with contextlib.suppress(cofre.InvalidTag, ValueError):
            return bool(self._cifra.decrypt(_nonce(self._base, 0, False), pedaco, MARCA))
        return False

    def readinto(self, destino) -> int:
        while not self._aberto and not self.acabou:
            pedaco, self._proximo = self._proximo, self._entrada.read(PEDACO + SELO)
            self.acabou = not self._proximo
            try:
                self._aberto = self._cifra.decrypt(_nonce(self._base, self._n, self.acabou), pedaco, MARCA)
            except (cofre.InvalidTag, ValueError) as e:
                raise MalaRuim('A senha não abre esta cópia.' if self._n == 0 and not self._cortada(pedaco) else 'A cópia veio cortada ou mexida.') from e
            self._n += 1
        n = min(len(destino), len(self._aberto))
        destino[:n], self._aberto = self._aberto[:n], self._aberto[n:]
        return n


# — O que é selado troca de chave ————————————————————————————————————————————————

def _trocar_selos(c: sqlite3.Connection, abrir, selar) -> tuple[int, int]:
    """Cada valor selado do banco, em qualquer tabela e no meio de qualquer JSON: aberto com uma chave, selado com a outra.
    Devolve quantos trocou e quantos não abriram (ficam como estão: já não abriam antes)."""
    trocados = perdidos = 0

    def um(m: re.Match) -> str:
        nonlocal trocados, perdidos
        aberto = abrir(m[0])
        if aberto is None or aberto == cofre.ILEGIVEL:
            perdidos += 1
            return m[0]
        trocados += 1
        return selar(aberto)

    # Os gatilhos refariam o índice de busca a cada linha, e o que é selado nem entra nele.
    gatilhos = c.execute("SELECT name, sql FROM sqlite_master WHERE type = 'trigger'").fetchall()
    for nome, _ in gatilhos:
        c.execute(f'DROP TRIGGER "{nome}"')
    virtuais = [n for (n,) in c.execute("SELECT name FROM sqlite_master WHERE sql LIKE 'CREATE VIRTUAL%'")]
    for (tabela,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        if tabela.startswith('sqlite_') or any(tabela == v or tabela.startswith(f'{v}_') for v in virtuais):
            continue
        for coluna in [l[1] for l in c.execute(f'PRAGMA table_info("{tabela}")').fetchall()]:
            for rowid, valor in c.execute(f'SELECT rowid, "{coluna}" FROM "{tabela}" WHERE typeof("{coluna}") = \'text\' '
                                          f'AND instr("{coluna}", \'cofre:v\')').fetchall():
                novo = _SELADO.sub(um, valor)
                if novo != valor:
                    c.execute(f'UPDATE "{tabela}" SET "{coluna}" = ? WHERE rowid = ?', (novo, rowid))
    for _, sql in gatilhos:
        c.execute(sql)
    return trocados, perdidos


def _da_mala(chave: bytes):
    """(abrir, selar) com a chave que viaja dentro da mala."""
    cifra = cofre.AESGCM(chave)

    def selar(texto: str) -> str:
        nonce = secrets.token_bytes(12)
        return cofre.PREFIXO_ARQUIVO + base64.b64encode(nonce + cifra.encrypt(nonce, texto.encode('utf-8'), cofre.ENTROPIA)).decode('ascii')

    def abrir(valor: str) -> str | None:
        with contextlib.suppress(cofre.InvalidTag, ValueError):
            dados = base64.b64decode(valor.partition(':v2:')[2])
            return cifra.decrypt(dados[:12], dados[12:], cofre.ENTROPIA).decode('utf-8')
        return None

    return abrir, selar


# — Os arquivos ————————————————————————————————————————————————————————————————————

def _raizes() -> dict[str, Path]:
    from . import skills
    return {'trabalho': banco.pasta() / 'trabalho', 'pecas': banco.pasta() / 'pecas',
            'skills': skills.pasta('claude'), 'skills-codex': skills.pasta('codex')}


def _arquivos(fora: list[str]):
    """(nome dentro da mala, arquivo) de cada arquivo do Solis. O que fica de fora entra em `fora`."""
    for raiz, pasta in _raizes().items():
        for atual, subpastas, nomes in os.walk(pasta):
            # O projeto que nasceu no Solis (codigo.py) leva o histórico do git: fora daqui ele não existe em lugar nenhum.
            do_git = raiz == 'trabalho' and 'codigo' in Path(atual).relative_to(pasta).parts[:1]
            subpastas[:] = sorted(s for s in subpastas if (s not in FORA or s == '.git' and do_git) and not (Path(atual) / s).is_symlink())
            for nome in sorted(nomes):
                p = Path(atual) / nome
                dentro = f'{raiz}/{p.relative_to(pasta).as_posix()}'
                with contextlib.suppress(OSError):
                    if p.is_symlink() or not p.is_file():
                        continue
                    if p.stat().st_size > (10 * ARQUIVO_MAX if do_git and '.git' in p.relative_to(pasta).parts else ARQUIVO_MAX):
                        fora.append(dentro)
                        continue
                    yield dentro, p


def _traduzido(caminho: str, de: str, para: Path) -> str | None:
    """O caminho de um arquivo do Solis na máquina de antes (Windows ou Linux), na de agora. None: não era de lá."""
    Puro = PureWindowsPath if re.match(r'[A-Za-z]:|\\\\', de) else PurePosixPath
    with contextlib.suppress(ValueError):
        resto = Puro(caminho).relative_to(Puro(de))
        if '..' not in resto.parts:
            return str(para.joinpath(*resto.parts))
    return None


def aqui(caminho: str) -> str:
    """Um caminho que ficou escrito numa resposta antiga, de antes da mudança: onde o arquivo mora agora."""
    for de in banco.ajuste('mala_de_onde') or []:
        if novo := _traduzido(caminho, de, banco.pasta()):
            return novo
    return caminho


# — Fazer ——————————————————————————————————————————————————————————————————————

def contagem(c: sqlite3.Connection | None = None) -> dict[str, int]:
    c = c or banco._con()
    ha = {n for (n,) in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    return {t: c.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in CONTAR if t in ha}


def _identidades() -> None:
    """Toda linha ganha a identidade do juntar.py antes de viajar: sem ela, juntar depois da mudança traria tudo em dobro."""
    from . import juntar
    with banco._con() as c:
        for tabela, criada in (('conversas', 'criada'), ('mensagens', 'criada'), ('memorias', 'criada'), ('tarefas', 'criada'), ('compromissos', 'criado')):
            for l in c.execute(f'SELECT id, {criada} FROM {tabela}').fetchall():
                juntar._uid_local(c, tabela, l[0], l[1])


def fazer(destino: Path, senha: str, de: str = 'nuvem') -> dict:
    """Escreve a mala em `destino` e devolve o manifesto. `de`: 'pc' (a mudança) ou 'nuvem' (a cópia de todo dia)."""
    if cofre.AESGCM is None:
        raise MalaRuim('Falta a biblioteca cryptography neste computador.')
    _identidades()
    if de == 'pc':
        from . import codigo
        codigo.anotar_remotos()
    from . import servidores_mcp
    dos_mcp = servidores_mcp.pra_mala()
    chave = secrets.token_bytes(32)
    with tempfile.TemporaryDirectory(prefix='mala-', dir=banco.pasta(), ignore_cleanup_errors=True) as tmp:
        copia = Path(tmp) / 'solis.db'
        with contextlib.closing(sqlite3.connect(copia)) as c:
            banco._con().backup(c)
            c.execute('PRAGMA journal_mode = DELETE')
            c.execute('PRAGMA secure_delete = ON')
            _, selar = _da_mala(chave)
            with c:
                trocados, perdidos = _trocar_selos(c, cofre.abrir, selar)
                # Os servidores MCP moram nos arquivos do Claude Code e do Codex: vão aqui, e quem chega põe de volta (servidores_mcp.chegar).
                if dos_mcp:
                    c.execute("INSERT OR REPLACE INTO ajustes (chave, valor) VALUES ('mcp_na_mala', ?)", (json.dumps(selar(dos_mcp)),))
            contou = contagem(c)
            versao = c.execute('PRAGMA user_version').fetchone()[0]
        fora: list[str] = []
        lista = list(_arquivos(fora))
        manifesto = {'feita': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'de': de, 'banco': versao, 'linhas': contou,
                     'pasta': str(banco.pasta()), 'arquivos': len(lista), 'fora': fora, 'selados': trocados, 'nao_abriram': perdidos,
                     'chave': base64.b64encode(chave).decode('ascii')}
        parcial = destino.with_name(destino.name + '.parcial')
        try:
            with open(parcial, 'wb') as f, _Trancar(f, senha) as tranca, tarfile.open(fileobj=tranca, mode='w|gz', compresslevel=6) as tar:
                topo = json.dumps(manifesto, ensure_ascii=False).encode('utf-8')
                info = tarfile.TarInfo('manifesto.json')
                info.size = len(topo)
                tar.addfile(info, io.BytesIO(topo))
                tar.add(copia, 'solis.db', recursive=False)
                for dentro, p in lista:
                    with contextlib.suppress(FileNotFoundError):  # sumiu enquanto a mala era feita
                        tar.add(p, f'arquivos/{dentro}', recursive=False)
            os.replace(parcial, destino)
        finally:
            parcial.unlink(missing_ok=True)
    log.info('mala feita: %.1f MB, %d arquivos, %d selados, %d de fora', destino.stat().st_size / 1048576, len(lista), trocados, len(fora))
    return {k: v for k, v in manifesto.items() if k != 'chave'} | {'tamanho': destino.stat().st_size}


# — Abrir ——————————————————————————————————————————————————————————————————————

def _ler(arquivo: Path, senha: str, pasta: Path | None) -> dict:
    """Lê a mala até o fim (é o que prova que ela está inteira). Com `pasta`, tira o que tem dentro."""
    manifesto = None
    try:
        with open(arquivo, 'rb') as f, tarfile.open(fileobj=(tranca := _Destrancar(f, senha)), mode='r|gz') as tar:
            for item in tar:
                if item.name == 'manifesto.json':
                    manifesto = json.loads(tar.extractfile(item).read())
                    continue
                if manifesto is None or not item.isreg() or not (item.name == 'solis.db' or item.name.startswith('arquivos/')):
                    raise MalaRuim('A cópia tem algo que não é do Solis.')
                if pasta is None:
                    continue
                alvo = (pasta / item.name).resolve()
                if not alvo.is_relative_to(pasta.resolve()):
                    raise MalaRuim('A cópia tem algo que não é do Solis.')
                alvo.parent.mkdir(parents=True, exist_ok=True)
                with tar.extractfile(item) as de, open(alvo, 'wb') as para:
                    shutil.copyfileobj(de, para)
            while tranca.read(PEDACO):  # o resto, até a marca de "é o último"
                pass
    except (tarfile.TarError, EOFError, OSError, json.JSONDecodeError) as e:
        if isinstance(e, OSError) and e.errno:  # disco cheio, sem permissão: não é a mala
            raise
        raise MalaRuim('A cópia veio cortada ou mexida.') from e
    if manifesto is None:
        raise MalaRuim('A cópia veio vazia.')
    return manifesto


def conferir(arquivo: Path, senha: str) -> dict:
    """O manifesto, se a mala abre com esta senha e está inteira. Senão, MalaRuim."""
    return {k: v for k, v in _ler(arquivo, senha, None).items() if k != 'chave'}


def instalar(arquivo: Path, senha: str, no_pc: bool = False) -> dict:
    """Este Solis passa a ser o da mala. O que estava aqui fica 7 dias num arquivo ao lado (banco.COPIA_DIAS). Quem chama
    reinicia o processo: há coisa do banco antigo na memória. `no_pc`: a volta da nuvem pro PC (casa.voltar)."""
    with tempfile.TemporaryDirectory(prefix='mala-', dir=banco.pasta(), ignore_cleanup_errors=True) as tmp:
        tirada = Path(tmp)
        manifesto = _ler(arquivo, senha, tirada)
        if manifesto['banco'] > len(banco.MIGRACOES):
            raise MalaRuim('A cópia é de um Solis mais novo do que este. Atualize este primeiro.')
        with contextlib.closing(sqlite3.connect(tirada / 'solis.db')) as c:
            c.execute('PRAGMA secure_delete = ON')
            if c.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise MalaRuim('O banco dentro da cópia está danificado.')
            abrir, _ = _da_mala(base64.b64decode(manifesto['chave']))
            with c:
                _, perdidos = _trocar_selos(c, abrir, cofre.selar)
                # A pasta do projeto que nasceu no Solis veio junto; a dos outros, _virar_nuvem tira.
                for tabela, k in (('projetos', 'id'), ('projetos_conversa', 'conversa')):
                    for id_, caminho in c.execute(f'SELECT {k}, pasta FROM {tabela} WHERE pasta IS NOT NULL').fetchall():
                        if novo := _traduzido(caminho, manifesto['pasta'] + CODIGO, Path(str(banco.pasta()) + CODIGO)):
                            c.execute(f'UPDATE {tabela} SET pasta = ? WHERE {k} = ?', (novo, id_))
                if no_pc:
                    _virar_pc(c)
                elif manifesto['de'] == 'pc':
                    _virar_nuvem(c)
                de_onde = {manifesto['pasta'], *(json.loads(l[0]) if (l := c.execute(
                    "SELECT valor FROM ajustes WHERE chave = 'mala_de_onde'").fetchone()) else [])} - {str(banco.pasta())}
                c.execute("INSERT OR REPLACE INTO ajustes (chave, valor) VALUES ('mala_de_onde', ?)", (json.dumps(sorted(de_onde)),))
                for tabela in ('anexos', 'projeto_arquivos'):
                    for id_, caminho in c.execute(f'SELECT id, caminho FROM {tabela}').fetchall():
                        if novo := _traduzido(caminho, manifesto['pasta'], banco.pasta()):
                            c.execute(f'UPDATE {tabela} SET caminho = ? WHERE id = ?', (novo, id_))
            contou = contagem(c)
            raizes = _raizes()
            for p in (tirada / 'arquivos').rglob('*') if (tirada / 'arquivos').is_dir() else ():
                raiz, *resto = p.relative_to(tirada / 'arquivos').parts
                if p.is_file() and resto and raiz in raizes:
                    alvo = raizes[raiz].joinpath(*resto)
                    alvo.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(p, alvo) if p.stat().st_dev == alvo.parent.stat().st_dev else shutil.copyfile(p, alvo)
            vivo = banco._con()
            antes = banco.arquivo().with_name(f'{banco.arquivo().name}.antes-vinda-{time.strftime("%Y%m%d%H%M%S")}')
            with contextlib.closing(sqlite3.connect(antes)) as guardado:
                vivo.backup(guardado)
            # Por dentro do SQLite, e não trocando o arquivo: quem está com o banco aberto vê o velho ou o novo, nunca metade.
            c.backup(vivo)
        banco.usar(banco.arquivo())
    log.warning('a mala de %s entrou: %s', manifesto['feita'], contou)
    return {'linhas': contou, 'arquivos': manifesto['arquivos'], 'nao_abriram': perdidos, 'feita': manifesto['feita']}


def _virar_nuvem(c: sqlite3.Connection) -> None:
    """O banco que era do PC passa a ser o da nuvem."""
    for tabela in TABELAS_DA_MAQUINA:
        c.execute(f'DELETE FROM {tabela}')
    # As pastas de projeto ficam no PC. Guardadas à parte: o Solis daqui não pode achar que trabalha nelas.
    pastas = {}
    for t, k in (('projetos', 'id'), ('projetos_conversa', 'conversa')):
        pastas[t] = {str(id_): p for id_, p in c.execute(f'SELECT {k}, pasta FROM {t} WHERE pasta IS NOT NULL').fetchall()
                     if not _traduzido(p, str(banco.pasta()) + CODIGO, banco.pasta())}
        c.executemany(f'UPDATE {t} SET pasta = NULL WHERE {k} = ?', [(int(i),) for i in pastas[t]])
    c.execute(f'DELETE FROM ajustes WHERE chave IN ({",".join("?" * len(SO_DA_MAQUINA + SO_DA_NUVEM))})', SO_DA_MAQUINA + SO_DA_NUVEM)
    novos = {'pastas_do_pc': json.dumps(pastas, ensure_ascii=False)}
    for chave in SO_DA_NUVEM:
        if l := banco._con().execute('SELECT valor FROM ajustes WHERE chave = ?', (chave,)).fetchone():
            novos[chave] = l[0]
    c.executemany('INSERT OR REPLACE INTO ajustes (chave, valor) VALUES (?, ?)', novos.items())


def _virar_pc(c: sqlite3.Connection) -> None:
    """O banco que era da nuvem volta pro PC: o que é desta máquina fica como estava aqui."""
    for tabela in TABELAS_DA_MAQUINA:
        c.execute(f'DELETE FROM {tabela}')
    if l := c.execute("SELECT valor FROM ajustes WHERE chave = 'pastas_do_pc'").fetchone():
        pastas = json.loads(l[0])
        for tabela, k in (('projetos', 'id'), ('projetos_conversa', 'conversa')):
            # Também o que a nuvem clonou do GitHub: no PC, vale a pasta que já era dele. O clone continua em trabalho/codigo.
            c.executemany(f'UPDATE {tabela} SET pasta = ? WHERE {k} = ?', [(p, int(i)) for i, p in pastas.get(tabela, {}).items()])
    daqui = banco._con().execute(f'SELECT chave, valor FROM ajustes WHERE chave IN ({",".join("?" * len(SO_DA_MAQUINA))})', SO_DA_MAQUINA).fetchall()
    c.execute(f'DELETE FROM ajustes WHERE chave = ? OR chave IN ({",".join("?" * len(SO_DA_MAQUINA))})', ('pastas_do_pc', *SO_DA_MAQUINA))
    c.executemany('INSERT INTO ajustes (chave, valor) VALUES (?, ?)', [tuple(l) for l in daqui])


if __name__ == '__main__':  # python -m solis.mala conferir|instalar ARQUIVO  (a senha em SOLIS_SENHA_DA_MALA ou digitada)
    import getpass
    import sys
    if len(sys.argv) != 3 or sys.argv[1] not in ('conferir', 'instalar'):
        sys.exit('uso: python -m solis.mala conferir|instalar ARQUIVO')
    chave_dele = os.environ.get('SOLIS_SENHA_DA_MALA') or getpass.getpass('A senha da cópia: ')
    try:
        print(json.dumps({'conferir': conferir, 'instalar': instalar}[sys.argv[1]](Path(sys.argv[2]), chave_dele), ensure_ascii=False, indent=1))
    except MalaRuim as erro:
        sys.exit(str(erro))
