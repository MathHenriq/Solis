"""O Guardião antes de publicar (docs/IDEIAS.md, "Construção segura"; docs/AGENTES.md, o
Sentinel; 28/12/2026): lê um projeto e aponta o que não pode ir pra internet — chave exposta,
.env no git, tabela do Supabase sem RLS, porta aberta. Em código, sem IA e sem rede: nada do
projeto sai do PC, e o que ele diz é o que está no arquivo, com a linha.

Onde entra:
- no cartão de um comando que publica (git push, vercel, npm publish...), de qualquer
  cérebro, e nem o "Sempre este comando" passa por cima de algo grave;
- no Push da tela, que para e mostra antes de enviar;
- pela conversa: "confere a segurança desse projeto" (a ferramenta conferir_projeto).

Dois níveis: `grave` é o que vaza ou abre assim que publicar; `atencao` depende do caso.
Não achar nada não é garantia de segurança, e o texto diz isso.
"""
from __future__ import annotations

import base64
import json
import re
import subprocess
import time
from pathlib import Path

from . import git

ARQUIVOS_MAX, BYTES_MAX, TEMPO_S = 6000, 1_000_000, 12.0
PULA = {'node_modules', '.git', '.venv', 'venv', '__pycache__', 'dist', 'build', '.next', 'target', '.cache',
        'vendor', 'coverage', '.idea', 'bin', 'obj', 'site-packages'}
BINARIO = {'.png', '.jpg', '.jpeg', '.gif', '.webp', '.ico', '.pdf', '.zip', '.gz', '.exe', '.dll', '.woff', '.woff2', '.ttf',
           '.mp3', '.mp4', '.wav', '.onnx', '.db', '.sqlite', '.lock', '.map', '.svg'}
TRAVAS = {'package-lock.json', 'pnpm-lock.yaml', 'yarn.lock', 'poetry.lock', 'cargo.lock', 'uv.lock'}

# As chaves pelo formato que o serviço usa: quase não há falso positivo.
CHAVES = [
    ('da Anthropic', r'sk-ant-[A-Za-z0-9_-]{20,}'),
    ('da OpenRouter', r'sk-or-v1-[a-f0-9]{40,}'),
    ('da OpenAI', r'sk-(?:proj-|svcacct-)?(?!ant-|or-)[A-Za-z0-9_-]{32,}'),
    ('da Groq', r'gsk_[A-Za-z0-9]{40,}'),
    ('do GitHub', r'(?:ghp|gho|ghs|ghr)_[A-Za-z0-9]{36}|github_pat_[A-Za-z0-9_]{50,}'),
    ('da AWS', r'(?:AKIA|ASIA)[0-9A-Z]{16}'),
    ('da Stripe (de verdade)', r'(?:sk|rk)_live_[A-Za-z0-9]{20,}'),
    ('secreta do Supabase', r'sb_secret_[A-Za-z0-9_-]{20,}'),
    ('do Slack', r'xox[abprs]-[A-Za-z0-9-]{20,}'),
    ('do Mercado Pago', r'APP_USR-\d{10,}-\d{6}-[a-f0-9]{32}-\d+'),
    ('de um bot do Telegram', r'\b\d{8,10}:AA[A-Za-z0-9_-]{33}\b'),
    ('privada (arquivo de certificado ou SSH)', r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
]
_CHAVE = [(n, re.compile(r'(?<![A-Za-z0-9_-])' + p if p[0] not in '\\-' else p)) for n, p in CHAVES]
_GOOGLE = re.compile(r'(?<![A-Za-z0-9_-])AIza[0-9A-Za-z_-]{35}')
_JWT = re.compile(r'eyJ[A-Za-z0-9_-]{10,}\.(eyJ[A-Za-z0-9_-]{10,})\.[A-Za-z0-9_-]{10,}')
_BANCO = re.compile(r'\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|amqp)://[^\s:/@\'"]+:([^\s@\'"]{4,})@([^\s/\'":]+)')
_SENHA = re.compile(r'(?i)\b[\w-]*(?:senha|password|passwd|secret|api_?key|access_?token|auth_?token|private_?key)[\w-]*[\'"]?\s*(?:=|:|=>)\s*[\'"]([^\'"\s]{8,})[\'"]')
_DE_MENTIRA = re.compile(r'(?i)(example|exemplo|change|troque|your|sua?_|seu_|xxx|\*\*\*|<|\$\{|\{\{|process\.env|os\.environ|placeholder|dummy|fake|falsa|test|senha|password|secret|\.\.\.)')
_PUBLICA = re.compile(r'\b((?:NEXT_PUBLIC|VITE|REACT_APP|EXPO_PUBLIC|PUBLIC|NUXT_PUBLIC)_\w*(?:SECRET|SERVICE_ROLE|PRIVATE|PASSWORD)\w*)\b')
_CODIGO = {'.js', '.jsx', '.ts', '.tsx', '.py', '.mjs', '.cjs', '.vue', '.svelte', '.php', '.rb', '.go', '.java', '.cs', '.rs', '.kt'}
_SOLTAS = [
    (re.compile(r'\bverify\s*=\s*False\b|rejectUnauthorized\s*:\s*false|NODE_TLS_REJECT_UNAUTHORIZED[\'"]?\]?\s*=\s*[\'"]?0'),
     'A conferência do certificado (https) está desligada',
     'Quem estiver no meio da rede consegue ler e trocar o que passa.', 'Tire essa opção; se o certificado falha, conserte o certificado.'),
    (re.compile(r'(?:\.run|uvicorn\.run|serve|listen)\([^)\n]*[\'"]0\.0\.0\.0[\'"]|--host[= ]0\.0\.0\.0'),
     'O servidor aceita conexão de qualquer máquina (0.0.0.0)',
     'No seu PC, qualquer aparelho da rede entra; num servidor sem firewall, a internet inteira.',
     'Use 127.0.0.1 se só o próprio computador precisa; num container é o normal, desde que a porta não seja publicada.'),
    (re.compile(r'\.run\([^)\n]*debug\s*=\s*True|^\s*DEBUG\s*=\s*True\b'),
     'O modo de depuração está ligado', 'Um erro mostra o código e as configurações pra quem estiver olhando; no Flask, deixa rodar comandos.',
     'Ligue só no seu PC, por uma variável de ambiente.'),
]
_CORS = re.compile(r'(?i)allow_origins\s*=\s*\[\s*[\'"]\*[\'"]|Access-Control-Allow-Origin[\'"]?\s*[,:]\s*[\'"]\*|origin\s*:\s*[\'"]\*[\'"]')
_CREDENCIAIS = re.compile(r'(?i)allow_credentials\s*=\s*True|Allow-Credentials[\'"]?\s*[,:]\s*[\'"]?true|credentials\s*:\s*true')
PORTAS_DE_BANCO = {'5432': 'Postgres', '3306': 'MySQL', '27017': 'MongoDB', '6379': 'Redis', '9200': 'Elasticsearch', '1433': 'SQL Server'}

PUBLICAR = re.compile(
    r'(?:^|[;&|(\n]\s*|\s)(?:git\s+(?:-C\s+(?P<c>"[^"]+"|\S+)\s+)?push|gh\s+(?:pr\s+create|repo\s+create|release\s+create)|(?:npx\s+)?vercel(?!\s+(?:logs|ls|env|login|whoami|--version))'
    r'|(?:npx\s+)?netlify\s+deploy|(?:npx\s+)?firebase\s+deploy|(?:npx\s+)?wrangler\s+(?:deploy|publish)|(?:npm|pnpm|yarn)\s+publish|npm\s+run\s+deploy'
    r'|fly(?:ctl)?\s+deploy|railway\s+up|docker\s+push|twine\s+upload|(?:npx\s+)?supabase\s+(?:db\s+push|functions\s+deploy))\b')


def _mascarar(valor: str) -> str:
    """O começo basta pra achar a chave no arquivo; o resto não aparece em lugar nenhum."""
    return valor[:6] + '…' if len(valor) > 12 else '…'


def _arquivos(raiz: Path) -> tuple[list[str], bool]:
    """(os que podem ser publicados, se veio do git). No git: os que ele segue e os novos
    que ele não ignora — o que está no .gitignore não vai a lugar nenhum."""
    try:
        r = subprocess.run(['git', '-C', str(raiz), 'ls-files', '-co', '--exclude-standard', '-z'], capture_output=True, timeout=20,
                           creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if r.returncode == 0:
            return sorted({p for p in r.stdout.decode('utf-8', 'replace').split('\0') if p})[:ARQUIVOS_MAX], True
    except (OSError, subprocess.TimeoutExpired):
        pass
    achados: list[str] = []
    pilha = [raiz]
    while pilha and len(achados) < ARQUIVOS_MAX:
        try:
            itens = sorted(pilha.pop().iterdir())
        except OSError:
            continue
        for p in itens:
            if p.is_dir() and not p.is_symlink():
                if p.name.lower() not in PULA:
                    pilha.append(p)
            elif p.is_file():
                achados.append(p.relative_to(raiz).as_posix())
    return achados[:ARQUIVOS_MAX], False


def _ler(raiz: Path, nome: str) -> str | None:
    p = raiz / nome
    if p.suffix.lower() in BINARIO or p.name.lower() in TRAVAS:
        return None
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size > BYTES_MAX:
            return None
        dados = p.read_bytes()
    except OSError:
        return None
    return None if b'\0' in dados[:4000] else dados.decode('utf-8', 'replace')


def _achado(nivel: str, tipo: str, onde: str, linha: int | None, o_que: str, por_que: str, como: str) -> dict:
    return {'nivel': nivel, 'tipo': tipo, 'arquivo': onde, 'linha': linha, 'o_que': o_que, 'por_que': por_que, 'como': como}


_TROCAR = 'Troque a chave no site do serviço (a antiga já pode ter sido copiada), ponha a nova numa variável de ambiente e o arquivo dela no .gitignore.'


def sem_chaves(texto: str) -> str:
    """O texto que vai sair do PC, sem as linhas com chave ou senha."""
    ruins = {a['linha'] for a in chaves_no_texto(texto, '')}
    return texto if not ruins else '\n'.join(
        '[o Solis tirou esta linha: tem uma chave ou senha nela]' if n in ruins else linha for n, linha in enumerate(texto.splitlines(), 1))


def chaves_no_texto(texto: str, onde: str, primeira: int = 1) -> list[dict]:
    achados = []
    exemplo = bool(re.search(r'(?i)(\.example|\.sample|\.md$|test|spec|fixture|mock)', onde))
    for n, linha in enumerate(texto.splitlines(), primeira):
        if len(linha) > 5000:
            linha = linha[:5000]
        achou = False
        for servico, r in _CHAVE:
            if m := r.search(linha):
                # Chave de verdade mistura maiúscula e número; uma classe de CSS (".sk-carregando-…"), não.
                if servico == 'da OpenAI' and not (re.search(r'\d', m.group(0)) and re.search(r'[A-Z]', m.group(0))):
                    continue
                if len(set(m.group(0))) < 10 or re.search(r'(?i)x{6}|example|exemplo', m.group(0)):
                    continue
                achados.append(_achado('grave', 'chave', onde, n, f'Uma chave {servico} está escrita no arquivo ({_mascarar(m.group(0))})',
                                       'Quem abrir o projeto usa a sua conta, e a conta chega pra você.', _TROCAR))
                achou = True
                break
        if achou:
            continue
        if m := _JWT.search(linha):
            try:
                dados = json.loads(base64.urlsafe_b64decode(m.group(1) + '=' * (-len(m.group(1)) % 4)))
            except (ValueError, TypeError):
                dados = {}
            if isinstance(dados, dict) and dados.get('role') == 'service_role':
                achados.append(_achado('grave', 'chave', onde, n, 'A chave service_role do Supabase está escrita no arquivo',
                                       'Ela ignora o RLS: com ela se lê e se apaga o banco inteiro.', _TROCAR))
                continue
        if (m := _BANCO.search(linha)) and not _DE_MENTIRA.search(m.group(1)) and m.group(2) not in ('localhost', '127.0.0.1', 'db', 'host') \
                and not exemplo:
            achados.append(_achado('grave', 'chave', onde, n, f'O endereço de um banco com a senha junto ({m.group(2)})',
                                   'Quem ler o arquivo entra no banco.', 'Troque a senha do banco e leia o endereço de uma variável de ambiente.'))
        elif m := _GOOGLE.search(linha):
            achados.append(_achado('atencao', 'chave', onde, n, f'Uma chave do Google está escrita no arquivo ({_mascarar(m.group(0))})',
                                   'Se for a do Firebase no site, é pública por natureza; se for do Gemini ou do Maps, gasta a sua conta.',
                                   'Confira de qual serviço é e, no Google Cloud, limite os sites e as APIs que ela aceita.'))
        elif (m := _SENHA.search(linha)) and not exemplo and not _DE_MENTIRA.search(m.group(1)) and len(set(m.group(1))) >= 6 \
                and Path(onde).suffix.lower() not in ('.sql', '.css', '.html', '.txt'):
            achados.append(_achado('atencao', 'chave', onde, n, 'Parece uma senha escrita no código', 'Fica no histórico do git pra sempre.',
                                   'Se for de verdade, troque e leia de uma variável de ambiente.'))
        if m := _PUBLICA.search(linha):
            achados.append(_achado('grave', 'chave', onde, n, f'{m.group(1)} vai junto com o site',
                                   'O que começa com esse prefixo é copiado pro JavaScript que o navegador baixa: qualquer visitante lê.',
                                   'Tire o prefixo e use só no servidor (uma rota ou função).'))
    return achados


_NOME = r'(?:"?(?P<esq>\w+)"?\.)?"?(?P<nome>\w+)"?'
_CRIA = re.compile(rf'\bcreate\s+(?!temp)(?:unlogged\s+)?table\s+(?:if\s+not\s+exists\s+)?{_NOME}', re.I)
_APAGA = re.compile(rf'\bdrop\s+table\s+(?:if\s+exists\s+)?{_NOME}', re.I)
_RLS = re.compile(rf'\balter\s+table\s+(?:if\s+exists\s+)?(?:only\s+)?{_NOME}\s+(?P<o>enable|disable|force)\s+row\s+level\s+security', re.I)
_POLITICA = re.compile(r'\bcreate\s+policy\s+(?P<p>"[^"]+"|\w+)\s+on\s+(?P<resto>[^;]*)', re.I | re.S)


def _sem_comentario(sql: str) -> str:
    sql = re.sub(r'/\*.*?\*/', lambda m: re.sub(r'[^\n]', ' ', m.group(0)), sql, flags=re.S)
    return re.sub(r'--[^\n]*', lambda m: ' ' * len(m.group(0)), sql)


def tabelas_sem_rls(arquivos: list[tuple[str, str]]) -> list[dict]:
    """As migrações na ordem do nome (é a ordem em que rodam): o que vale é o estado no fim."""
    tabelas: dict[str, dict] = {}
    achados = []
    for nome, bruto in sorted(arquivos):
        sql = _sem_comentario(bruto)
        passos = sorted([(m.start(), 'cria', m) for m in _CRIA.finditer(sql)] + [(m.start(), 'apaga', m) for m in _APAGA.finditer(sql)]
                        + [(m.start(), 'rls', m) for m in _RLS.finditer(sql)], key=lambda x: x[0])
        for onde, o_que, m in passos:
            if (m.group('esq') or 'public').lower() != 'public':
                continue  # auth, storage, private: a API do Supabase não mostra
            t = m.group('nome').lower()
            if o_que == 'cria':
                tabelas.setdefault(t, {'arquivo': nome, 'linha': sql.count('\n', 0, onde) + 1, 'rls': False})
            elif o_que == 'apaga':
                tabelas.pop(t, None)
            elif t in tabelas and m.group('o').lower() != 'force':
                tabelas[t]['rls'] = m.group('o').lower() == 'enable'
        for m in _POLITICA.finditer(sql):
            resto = ' '.join(m.group('resto').lower().split())
            para = re.search(r'\bfor (select|insert|update|delete|all)\b', resto)
            if (para is None or para.group(1) != 'select') and re.search(r'(using|with check) \( ?true ?\)', resto) and 'service_role' not in resto:
                achados.append(_achado('atencao', 'rls', nome, sql.count('\n', 0, m.start()) + 1,
                                       f'A política {m.group("p")} deixa qualquer um escrever (true)', 'A tabela tem RLS, mas esta regra aceita todo mundo.',
                                       'Troque o true pela condição de dono, ex.: auth.uid() = user_id.'))
    return [_achado('grave', 'rls', t['arquivo'], t['linha'], f'A tabela {n} está sem RLS',
                    'No Supabase, a chave pública do site lê e escreve em toda tabela sem RLS: qualquer visitante vê tudo.',
                    f'alter table public.{n} enable row level security; e uma política dizendo quem vê o quê.')
            for n, t in tabelas.items() if not t['rls']] + achados


def _portas(nome: str, texto: str) -> list[dict]:
    achados = []
    for n, linha in enumerate(texto.splitlines(), 1):
        m = re.match(r'\s*-\s*[\'"]?(?:0\.0\.0\.0:)?(\d+):(\d+)(?:/tcp)?[\'"]?\s*(?:#.*)?$', linha)
        if m and m.group(2) in PORTAS_DE_BANCO:
            achados.append(_achado('grave', 'porta', nome, n, f'O {PORTAS_DE_BANCO[m.group(2)]} fica aberto pra fora, na porta {m.group(1)}',
                                   'O Docker abre a porta por cima do firewall do Linux: num servidor, a internet inteira chega no banco.',
                                   f'Use "127.0.0.1:{m.group(1)}:{m.group(2)}", ou tire a linha se só os outros containers usam.'))
    return achados


def _nao_enviados(raiz: Path) -> list[dict]:
    """A chave que entrou num commit e saiu no seguinte continua no histórico que vai subir."""
    try:
        r = git._git(str(raiz), 'log', '--no-color', '--format=%x00%h', '-p', '-U0', '--no-ext-diff', '-n', '60', 'HEAD', '--not', '--remotes')
    except git.GitFalhou:
        return []
    achados, commit, arquivo, vistos = [], '', '', set()
    for linha in r[:8_000_000].splitlines():
        if linha.startswith('\0'):
            commit = linha[1:]
        elif linha.startswith('+++ b/'):
            arquivo = linha[6:]
        elif linha.startswith('+') and not linha.startswith('+++'):
            for a in chaves_no_texto(linha[1:], arquivo):
                if a['nivel'] == 'grave' and (arquivo, a['o_que']) not in vistos:
                    vistos.add((arquivo, a['o_que']))
                    achados.append({**a, 'linha': None, 'commit': commit})
    return achados


def conferir(pasta: str | Path) -> dict:
    """{'raiz', 'olhados', 'inteiro', 'achados': [...], 'graves'}, os graves primeiro."""
    comeco = time.monotonic()
    raiz = Path(pasta).resolve()
    if not raiz.is_dir():
        raise ValueError('a pasta não existe')
    nomes, do_git = _arquivos(raiz)
    achados: list[dict] = []
    sqls: list[tuple[str, str]] = []
    supabase, olhados, inteiro = False, 0, len(nomes) < ARQUIVOS_MAX
    for nome in nomes:
        if time.monotonic() - comeco > TEMPO_S:
            inteiro = False
            break
        base = nome.rsplit('/', 1)[-1].lower()
        if re.fullmatch(r'\.env(\.(?!example|sample|template|exemplo)[\w.-]+)?', base):
            achados.append(_achado('grave', 'env', nome, None, f'O {base} vai junto com o projeto',
                                   'É onde ficam as chaves e senhas.' + (' O git não está ignorando ele.' if do_git else ''),
                                   'Ponha .env no .gitignore' + (f' e rode git rm --cached {nome}.' if do_git else ' antes de criar o repositório.')))
            continue  # o conteúdo é chave mesmo: um achado basta
        texto = _ler(raiz, nome)
        if texto is None:
            continue
        olhados += 1
        supabase = supabase or nome.startswith('supabase/') or '/supabase/' in nome or 'supabase' in texto and base in ('package.json', 'requirements.txt', 'pyproject.toml')
        achados += chaves_no_texto(texto, nome)
        fim = Path(nome).suffix.lower()
        if fim == '.sql':
            sqls.append((nome, texto))
        elif 'compose' in base and fim in ('.yml', '.yaml'):
            achados += _portas(nome, texto)
        elif fim in _CODIGO and not re.search(r'(?i)(^|/)(tests?|__tests__|spec)/|\.(test|spec)\.', nome):
            for n, linha in enumerate(texto.splitlines(), 1):
                for r, o_que, por_que, como in _SOLTAS:
                    if len(linha) < 1000 and not linha.lstrip().startswith(('#', '//', '*')) and r.search(linha):
                        achados.append(_achado('atencao', 'config', nome, n, o_que, por_que, como))
            if (m := _CORS.search(texto)) and _CREDENCIAIS.search(texto):
                achados.append(_achado('atencao', 'config', nome, texto.count('\n', 0, m.start()) + 1,
                                       'Qualquer site pode chamar esta API com o login do usuário (CORS com * e credenciais)',
                                       'Uma página maliciosa aberta em outra aba age no lugar dele.', 'Liste só os endereços do seu site.'))
    if supabase:
        achados += tabelas_sem_rls(sqls)
    if do_git:
        no_arquivo = {(a['arquivo'], a['o_que']) for a in achados}
        achados += [a for a in _nao_enviados(raiz) if (a['arquivo'], a['o_que']) not in no_arquivo]
    achados.sort(key=lambda a: a['nivel'] != 'grave')
    return {'raiz': str(raiz), 'olhados': olhados, 'inteiro': inteiro, 'achados': achados,
            'graves': sum(a['nivel'] == 'grave' for a in achados)}


def _onde(a: dict) -> str:
    return a['arquivo'] + (f':{a["linha"]}' if a['linha'] else '') + (f' (no commit {a["commit"]}, que ainda não subiu)' if a.get('commit') else '')


def texto(r: dict, limite: int = 25) -> str:
    """Pro cérebro e pro cartão."""
    if not r['achados']:
        fim = 'nada do que o Guardião procura' if r['inteiro'] else 'nada, mas o projeto é grande e ele não leu tudo'
        return (f'{r["olhados"]} arquivos lidos: {fim}. Ele procura chaves expostas, .env, tabelas do Supabase sem RLS, portas e '
                'configurações abertas; não é uma garantia de que o projeto é seguro.')
    linhas = [f'{"GRAVE" if a["nivel"] == "grave" else "Atenção"} · {_onde(a)}\n  {a["o_que"]}. {a["por_que"]}\n  Como resolver: {a["como"]}'
              for a in r['achados'][:limite]]
    mais = len(r['achados']) - limite
    return (f'{r["olhados"]} arquivos lidos{"" if r["inteiro"] else " (o projeto é grande: não li tudo)"}. Graves: {r["graves"]}; atenção: {len(r["achados"]) - r["graves"]}.\n\n'
            + '\n'.join(linhas) + (f'\n… e mais {mais}.' if mais > 0 else ''))


def onde_publica(comando: str, base: str | Path) -> Path | None:
    """A pasta de um comando que publica; None se ele não publica nada."""
    m = PUBLICAR.search(comando or '')
    if not m or re.search(r'--dry-run', comando):
        return None
    pasta = Path(base)
    destino = m.group('c')
    if not destino:
        antes = re.findall(r'(?:^|[;&|\n]\s*)(?:cd|Set-Location|pushd)\s+("[^"]+"|\'[^\']+\'|[^\s;&|]+)', comando[:m.end()])
        destino = antes[-1] if antes else None
    if destino:
        pasta = pasta / Path(destino.strip('"\'')).expanduser()
    return pasta if pasta.is_dir() else Path(base)


DESCRICAO = ('O Guardião: confere a segurança de um projeto antes de publicar, sem mudar nada: chaves e senhas expostas, .env no git, '
             'tabelas do Supabase sem RLS, portas e configurações abertas, cada uma com o arquivo, a linha e como resolver. Use quando '
             'o usuário pedir pra conferir, revisar a segurança ou publicar um projeto.')
PARAMETROS = {'type': 'object', 'required': [], 'properties': {
    'pasta': {'type': 'string', 'description': 'O caminho do projeto (vazio = a pasta de projeto desta conversa).'}}}
QUANDO = re.compile(r'(?i)seguran|public|deploy|subir|vazou|vazand|expost|rls|guardi|sentinel|vercel|no ar\b|repositorio|repositório')


async def ferramenta(args: dict, ctx) -> str:
    import asyncio
    from . import agente
    pasta = str(args.get('pasta') or '').strip()
    if not pasta and not ctx.projeto:
        return 'Qual projeto? Diga o caminho da pasta, ou escolha a pasta de projeto na conversa.'
    alvo = Path(pasta) if pasta else Path(ctx.projeto)
    if not alvo.is_absolute():
        alvo = agente._base(ctx.projeto) / alvo
    if not agente._dentro(str(alvo), ctx.projeto):
        return 'Essa pasta não está entre as autorizadas. O usuário libera em Ferramentas → Arquivos.'
    try:
        return texto(await asyncio.to_thread(conferir, alvo))
    except ValueError as e:
        return f'Não deu: {e}.'
