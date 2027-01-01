"""O Raio-X do projeto (docs/IDEIAS.md, "Funções para quem cria"; 28/12/2026): abre uma pasta e
explica o que cada parte faz, com que ferramentas, como roda, do que precisa e quem usa quem.

Em duas camadas, porque a confiança nelas é diferente:
- **o que está no arquivo** (`olhar`): linguagens, tamanho, dependências, comandos, serviços e
  as ligações entre as pastas, lidos em código. Sem IA e sem rede;
- **a explicação em palavras** (`explicar`): uma IA escreve o que cada parte faz a partir desse
  resumo, do LEIA-ME e do começo dos maiores arquivos. É a única parte que sai do PC, e pode errar.
"""
from __future__ import annotations

import json
import logging
import posixpath
import re
from collections import Counter
from pathlib import Path

from . import banco, guardiao

log = logging.getLogger('solis.raiox')

PARTES_MAX = 14
LINGUAGENS = {
    'py': 'Python', 'ts': 'TypeScript', 'tsx': 'TypeScript', 'js': 'JavaScript', 'jsx': 'JavaScript', 'mjs': 'JavaScript', 'cjs': 'JavaScript',
    'rs': 'Rust', 'go': 'Go', 'java': 'Java', 'kt': 'Kotlin', 'cs': 'C#', 'php': 'PHP', 'rb': 'Ruby', 'c': 'C', 'h': 'C', 'cpp': 'C++',
    'css': 'CSS', 'scss': 'CSS', 'html': 'HTML', 'vue': 'Vue', 'svelte': 'Svelte', 'sql': 'SQL', 'ps1': 'PowerShell', 'sh': 'Shell',
    'md': 'Texto', 'ipynb': 'Notebook', 'r': 'R', 'dart': 'Dart', 'swift': 'Swift',
}
CODIGO = set(LINGUAGENS.values()) - {'Texto', 'HTML', 'CSS'}
# O que cada dependência conhecida faz, dito pra quem não programa.
PECAS = {
    'react': ('React', 'desenha as telas'), 'vue': ('Vue', 'desenha as telas'), 'svelte': ('Svelte', 'desenha as telas'),
    'next': ('Next.js', 'telas e servidor juntos'), 'vite': ('Vite', 'monta as telas'), 'tailwindcss': ('Tailwind', 'o estilo das telas'),
    '@tauri-apps/api': ('Tauri', 'transforma o site num programa'), 'tauri': ('Tauri', 'transforma o site num programa'),
    'electron': ('Electron', 'transforma o site num programa'), 'express': ('Express', 'o servidor'), 'fastapi': ('FastAPI', 'o servidor'),
    'flask': ('Flask', 'o servidor'), 'django': ('Django', 'o servidor'), 'streamlit': ('Streamlit', 'o painel'),
    'sqlalchemy': ('SQLAlchemy', 'conversa com o banco de dados'), 'prisma': ('Prisma', 'conversa com o banco de dados'),
    'psycopg': ('Postgres', 'o banco de dados'), 'psycopg2': ('Postgres', 'o banco de dados'), 'pg': ('Postgres', 'o banco de dados'),
    '@supabase/supabase-js': ('Supabase', 'banco de dados e login na nuvem'), 'supabase': ('Supabase', 'banco de dados e login na nuvem'),
    'firebase': ('Firebase', 'banco de dados e login na nuvem'), 'pandas': ('pandas', 'trata as tabelas'), 'numpy': ('NumPy', 'as contas'),
    'polars': ('Polars', 'trata as tabelas'), 'duckdb': ('DuckDB', 'consulta arquivos com SQL'), 'matplotlib': ('Matplotlib', 'os gráficos'),
    'plotly': ('Plotly', 'os gráficos'), 'seaborn': ('Seaborn', 'os gráficos'), 'recharts': ('Recharts', 'os gráficos'),
    'scikit-learn': ('scikit-learn', 'aprende com os dados'), 'torch': ('PyTorch', 'roda modelos de IA'), 'openai': ('OpenAI', 'fala com a IA'),
    'anthropic': ('Anthropic', 'fala com a IA'), '@anthropic-ai/sdk': ('Anthropic', 'fala com a IA'), 'claude-agent-sdk': ('Agent SDK', 'comanda o Claude Code'),
    'faster-whisper': ('Whisper', 'transcreve a fala'), 'opencv-python': ('OpenCV', 'lê a câmera'), 'playwright': ('Playwright', 'controla o navegador'),
    '@playwright/mcp': ('Playwright', 'controla o navegador'), 'stripe': ('Stripe', 'cobra no cartão'), 'pytest': ('pytest', 'os testes'),
    'vitest': ('Vitest', 'os testes'), 'jest': ('Jest', 'os testes'),
}
TIPOS = [(r'(^|/)(tests?|__tests__|spec|e2e)$', 'os testes'), (r'(^|/)docs?$', 'a documentação'), (r'(^|/)\.github$', 'os robôs do GitHub'),
         (r'(^|/)(assets|public|static|images?|img|fonts?|icons?)$', 'imagens e arquivos parados'), (r'(^|/)(scripts?|tools?)$', 'os utilitários'),
         (r'(^|/)(components?)$', 'os pedaços das telas'), (r'(^|/)(pages|views|screens|telas)$', 'as telas'), (r'(^|/)(migrations?)$', 'as mudanças do banco')]
_HOST = re.compile(r'(?:https?|wss?)://([a-z0-9.-]+\.[a-z]{2,})', re.I)
_ENV = re.compile(r'(?:process\.env\.|import\.meta\.env\.|os\.environ(?:\.get)?[\[(]\s*[\'"]|os\.getenv\(\s*[\'"])([A-Z][A-Z0-9_]{2,})')
_IMPORT_JS = re.compile(r'''(?:from|import|require\()\s*['"](\.{1,2}/[^'"]+)['"]''')
_IMPORT_PY = re.compile(r'^\s*(?:from\s+(\.*[\w.]*)\s+import\s+([\w, ]+)|import\s+([\w.]+))', re.M)
_SEM_VALOR = re.compile(r'(^|\.)(w3\.org|example\.(com|org)|localhost|schema\.org|github\.com|githubusercontent\.com|npmjs\.com|npmjs\.org|pypi\.org)$')


def _partes(arquivos: list[str], linhas: dict[str, int] | None = None) -> dict[str, list[str]]:
    """As pastas que contam a história: abre a que sozinha tem quase tudo, até caber na tela."""
    peso = linhas.get if linhas else (lambda a, _=0: 1)
    total = sum(peso(a, 0) for a in arquivos)

    def quanto(l):
        return sum(peso(a, 0) for a in l)
    grupos: dict[str, list[str]] = {}
    for a in arquivos:
        grupos.setdefault(a.split('/')[0] if '/' in a else '.', []).append(a)
    fechadas = {'.'}
    while True:
        # Abre a maior que ainda pesa mais de 20%; se só ela pesa, abre também (um "src" sozinho não explica nada).
        maior = max((g for g in grupos if g not in fechadas), key=lambda g: quanto(grupos[g]), default=None)
        if maior is None or (quanto(grupos[maior]) <= 0.2 * total and len(grupos) > 3):
            break
        fechadas.add(maior)
        dentro: dict[str, list[str]] = {}
        for a in grupos[maior]:
            resto = a[len(maior) + 1:]
            dentro.setdefault(f'{maior}/{resto.split("/")[0]}' if '/' in resto else maior, []).append(a)
        # As pastas miúdas ficam juntas na de cima, e a lista cabe na tela.
        vagas = PARTES_MAX - len(grupos)
        abrem = sorted((g for g in dentro if g != maior and quanto(dentro[g]) >= 0.02 * total), key=lambda g: -quanto(dentro[g]))[:max(0, vagas)]
        if not abrem:
            continue
        resto_ = [a for g, l in dentro.items() if g not in abrem for a in l]
        del grupos[maior]
        if resto_:
            grupos[maior] = resto_
        grupos.update({g: dentro[g] for g in abrem})
    return grupos


def _dependencias(raiz: Path, arquivos: list[str]) -> tuple[dict, dict]:
    """({nome da peça: o que faz}, {comando: o que roda})."""
    nomes, comandos = [], {}
    for a in arquivos:
        base = a.rsplit('/', 1)[-1].lower()
        if a.count('/') > 3:
            continue
        texto = guardiao._ler(raiz, a) if base in ('package.json', 'pyproject.toml', 'cargo.toml') or re.match(r'requirements.*\.txt$', base) else None
        if texto is None:
            continue
        if base == 'package.json':
            try:
                d = json.loads(texto)
            except json.JSONDecodeError:
                continue
            nomes += list({**(d.get('dependencies') or {}), **(d.get('devDependencies') or {})})
            onde = '' if '/' not in a else f' (em {posixpath.dirname(a)})'
            for k, v in (d.get('scripts') or {}).items():
                if len(comandos) < 12:
                    comandos[f'npm run {k}{onde}'] = str(v)[:120]
        else:
            nomes += re.findall(r'^\s*[\'"]?([A-Za-z][\w.-]*)', texto, re.M)
    vistas = {}
    for n in nomes:
        if p := PECAS.get(n.lower().split('[')[0]):
            vistas[p[0]] = p[1]
    return vistas, comandos


def olhar(pasta: str) -> dict:
    raiz = Path(pasta).resolve()
    arquivos, _ = guardiao._arquivos(raiz)
    todos, linhas, linguas = set(arquivos), {}, Counter()
    hosts, envs, importa = Counter(), set(), {}
    for a in arquivos:
        lingua = LINGUAGENS.get(a.rsplit('.', 1)[-1].lower() if '.' in a else '')
        if not lingua:
            continue
        texto = guardiao._ler(raiz, a)
        if texto is None:
            continue
        linhas[a] = len(texto.splitlines())
        linguas[lingua] += linhas[a]
        if lingua not in CODIGO:
            continue
        teste = re.search(r'(^|/)(tests?|__tests__)/|\.(test|spec)\.|(^|/)test_', a)
        if not teste:
            hosts.update({h.lower() for h in _HOST.findall(texto) if not _SEM_VALOR.search(h.lower())})
            envs.update(_ENV.findall(texto))
        importa[a] = _importados(a, texto, todos, lingua)
    grupos = _partes(arquivos, linhas)
    de = {a: g for g, l in grupos.items() for a in l}
    ligacoes = Counter((de[a], de[b]) for a, alvos in importa.items() for b in alvos if de[a] != de[b])
    pecas, comandos = _dependencias(raiz, arquivos)
    partes = []
    for g, l in grupos.items():
        meu = Counter()
        for a in l:
            if a in linhas:
                meu[LINGUAGENS[a.rsplit('.', 1)[-1].lower()]] += linhas[a]
        partes.append({'pasta': g, 'arquivos': len(l), 'linhas': sum(meu.values()), 'lingua': meu.most_common(1)[0][0] if meu else None,
                       'tipo': next((t for p, t in TIPOS if re.search(p, g.lower())), 'as configurações e o começo' if g == '.' else None),
                       'maiores': sorted((a for a in l if a in linhas), key=lambda a: -linhas[a])[:3],
                       'usa': [{'pasta': b, 'vezes': n} for (x, b), n in ligacoes.most_common() if x == g][:5]})
    partes.sort(key=lambda p: -p['linhas'])
    testes = sum(n for a, n in linhas.items() if re.search(r'(^|/)(tests?|__tests__)/|\.(test|spec)\.|(^|/)test_', a))
    return {'raiz': str(raiz), 'nome': raiz.name, 'arquivos': len(arquivos), 'inteiro': len(arquivos) < guardiao.ARQUIVOS_MAX,
            'linhas': sum(linhas.values()), 'linhas_de_teste': testes,
            'linguagens': [{'nome': n, 'linhas': q} for n, q in linguas.most_common(8)], 'partes': partes,
            'pecas': [{'nome': n, 'faz': f} for n, f in pecas.items()], 'comandos': [{'comando': c, 'roda': r} for c, r in comandos.items()],
            'servicos': [h for h, _ in hosts.most_common(15)], 'variaveis': sorted(envs)[:30]}


def _importados(a: str, texto: str, todos: set[str], lingua: str) -> set[str]:
    """Os arquivos do próprio projeto que este importa."""
    pasta, achados = posixpath.dirname(a), set()
    if lingua == 'Python':
        for de_, nomes, solto in _IMPORT_PY.findall(texto):
            modulo = de_ or solto
            pontos = len(modulo) - len(modulo.lstrip('.'))
            if pontos:
                base = pasta
                for _ in range(pontos - 1):
                    base = posixpath.dirname(base)
                bases = [base]
            else:
                # Sem ponto: a raiz do código pode ser qualquer pasta acima.
                bases, b = [''], pasta
                while b:
                    bases.append(b)
                    b = posixpath.dirname(b)
            meio = modulo.lstrip('.').replace('.', '/')
            finais = [meio] if meio else []
            finais += [posixpath.join(meio, n.strip()) for n in nomes.split(',') if n.strip()]
            for b in bases:
                for f in finais:
                    for c in (posixpath.join(b, f) + '.py', posixpath.join(b, f, '__init__.py')):
                        if c in todos and c != a:
                            achados.add(c)
    else:
        for rel in _IMPORT_JS.findall(texto):
            alvo = posixpath.normpath(posixpath.join(pasta, rel))
            for fim in ('', '.ts', '.tsx', '.js', '.jsx', '.mjs', '.vue', '.svelte', '.css', '/index.ts', '/index.tsx', '/index.js'):
                if alvo + fim in todos:
                    achados.add(alvo + fim)
                    break
    return achados


# — A explicação ———————————————————————————————————————————————————————————————————
SISTEMA = ('Você explica projetos de programação pra quem está aprendendo. Português do Brasil, frases curtas, sem jargão solto: se usar um termo '
           'técnico, diga o que é na mesma frase. Só afirme o que o material mostra; o que for dedução, diga "parece".')
PEDIDO = ('Explique este projeto. O material foi lido do próprio código:\n\n{material}\n\nResponda só com um JSON:\n'
          '{{"resumo": "o que o projeto faz e pra quem, em até 3 frases", "caminho": "o que acontece quando alguém usa, do clique até a '
          'resposta, em até 4 frases", "partes": {{"<a pasta, igual ao material>": "o que ela faz e o que para de funcionar sem ela, em até 2 '
          'frases"}}, "comece_por": [{{"arquivo": "caminho", "por_que": "uma frase"}}]}}')


def _material(r: dict) -> str:
    raiz = Path(r['raiz'])
    leia = next((n for n in ('README.md', 'LEIA-ME.md', 'readme.md', 'README.txt') if (raiz / n).is_file()), None)
    t = [json.dumps({k: r[k] for k in ('nome', 'linhas', 'linguagens', 'pecas', 'comandos', 'servicos')}, ensure_ascii=False)]
    if leia:
        t.append('O LEIA-ME:\n' + (guardiao._ler(raiz, leia) or '')[:2500])
    for p in r['partes'][:PARTES_MAX]:
        comecos = []
        for a in p['maiores'][:2]:
            # A chave que estiver escrita no arquivo não vai junto.
            texto = guardiao._ler(raiz, a) or ''
            comecos.append(f'{a}:\n{"(tem uma chave: não incluído)" if guardiao.chaves_no_texto(texto, a) else texto[:450]}')
        t.append(f'Pasta {p["pasta"]} ({p["arquivos"]} arquivos, {p["linhas"]} linhas, usa {", ".join(u["pasta"] for u in p["usa"]) or "nenhuma outra"})\n'
                 + '\n'.join(comecos))
    return '\n\n'.join(t)[:16000]


async def explicar(r: dict) -> dict:
    """{'resumo', 'caminho', 'partes', 'comece_por', 'por'}. mesa.Nao se ninguém respondeu."""
    import asyncio
    from . import mesa
    texto, quem = await mesa.alguem('raiox', SISTEMA, PEDIDO.format(material=await asyncio.to_thread(_material, r)))
    d = mesa.so_o_json(texto) or {}
    pastas = {p['pasta'] for p in r['partes']}
    partes = d.get('partes') if isinstance(d.get('partes'), dict) else {}
    achados = {a for p in r['partes'] for a in p['maiores']}
    raiz = Path(r['raiz'])
    e = {'resumo': str(d.get('resumo') or ('' if d else texto[:1500])), 'caminho': str(d.get('caminho') or ''), 'por': quem,
         'partes': {k: str(v) for k, v in partes.items() if k in pastas},
         # Um arquivo que não existe é invenção: não aparece.
         'comece_por': [{'arquivo': str(c['arquivo']), 'por_que': str(c.get('por_que') or '')} for c in d.get('comece_por') or []
                        if isinstance(c, dict) and c.get('arquivo') and (c['arquivo'] in achados or (raiz / str(c['arquivo'])).is_file())][:5]}
    banco.guardar_ajuste(f'raiox:{r["raiz"]}', e)
    return e


def guardada(raiz: str) -> dict | None:
    return banco.ajuste(f'raiox:{raiz}')


def em_texto(r: dict) -> str:
    t = [f'{r["nome"]}: {r["arquivos"]} arquivos, {r["linhas"]} linhas ({r["linhas_de_teste"]} de teste).',
         'Linguagens: ' + ', '.join(f'{x["nome"]} {round(100 * x["linhas"] / max(1, r["linhas"]))}%' for x in r['linguagens'][:5]) + '.']
    if r['pecas']:
        t.append('Peças: ' + '; '.join(f'{p["nome"]} ({p["faz"]})' for p in r['pecas']) + '.')
    if r['comandos']:
        t.append('Comandos: ' + '; '.join(c['comando'] for c in r['comandos']) + '.')
    if r['servicos']:
        t.append('Fala com: ' + ', '.join(r['servicos'][:10]) + '.')
    for p in r['partes']:
        t.append(f'- {p["pasta"]}: {p["arquivos"]} arquivos, {p["linhas"]} linhas' + (f', {p["tipo"]}' if p['tipo'] else '')
                 + (f'; usa {", ".join(u["pasta"] for u in p["usa"])}' if p['usa'] else '') + (f'; os maiores: {", ".join(p["maiores"])}' if p['maiores'] else ''))
    return '\n'.join(t)


PEQUENO, PEQUENO_LETRAS = 600, 6000
DESCRICAO = ('O Raio-X de um projeto: lê uma pasta de código e devolve as partes, as linguagens, as peças, como roda e quem usa quem. Use quando o '
             'usuário quiser entender um projeto. Com isso em mãos, explique em palavras simples; leia um arquivo antes de afirmar o que ele faz.')
PARAMETROS = {'type': 'object', 'required': [], 'properties': {
    'pasta': {'type': 'string', 'description': 'O nome do projeto, ou a pasta. Vazio: o projeto desta conversa.'}}}
QUANDO = re.compile(r'(?i)raio.?x|(explic|entend|como funciona|o que (faz|tem|é)).{0,60}(projeto|pasta|c[óo]digo|sistema|reposit)|(projeto|c[óo]digo).{0,40}(explic|entend)')


def pede(mensagem: str, conversa: int | None) -> bool:
    """"Como funciona o sistema solar?" não é um projeto: fora do nome, só com uma pasta na conversa."""
    if re.search(r'(?i)raio.?x d[aeo]', mensagem):
        return True
    return bool(QUANDO.search(mensagem)) and conversa is not None and bool(banco.projeto_da_conversa(conversa)['pasta'])


async def ferramenta(args: dict, ctx) -> str:
    import asyncio

    from . import agente, construir
    pasta = str(args.get('pasta') or '').strip()
    projeto = banco.projeto_da_conversa(ctx.conversa)['pasta'] if ctx.conversa is not None else None
    if not pasta:
        pasta = projeto or ''
    if not pasta or not Path(pasta).is_dir():
        try:  # "o raio-x do projeto Conversor": ele fala o nome, não a pasta
            pasta = projeto = construir.achar(Path(pasta).name, ctx.conversa)['pasta'] or ''
        except construir.Qual as e:
            return f'Não achei essa pasta, e {e}.'
        if not pasta or not Path(pasta).is_dir():
            return 'Esse projeto ainda não tem pasta neste computador.'
    if not agente._dentro(pasta, projeto):
        return f'{pasta} não está nas pastas que o usuário liberou. Peça pra ele liberar em Ferramentas → Arquivos, ou abrir como projeto.'
    r = await asyncio.to_thread(olhar, pasta)
    if r['linhas'] <= PEQUENO:  # cabe ver o começo dos arquivos: em 01/01/2027 a Groq inventou o que cada um fazia
        return em_texto(r) + '\n\nO começo dos arquivos:\n' + (await asyncio.to_thread(_material, r))[:PEQUENO_LETRAS]
    return em_texto(r) + '\n\n[Isto é só o que dá pra contar e medir. O que um arquivo faz, leia com Read antes de dizer; o que não leu, diga que não leu.]'
