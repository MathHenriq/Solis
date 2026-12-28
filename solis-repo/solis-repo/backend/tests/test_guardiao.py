"""O Guardião antes de publicar (solis/guardiao.py). As chaves daqui são inventadas,
montadas em pedaços pra nenhum verificador (nem o Guardião) achar chave neste arquivo."""
import asyncio
import base64
import json
import subprocess

import pytest
from fastapi.testclient import TestClient

from solis import aprovacoes, banco, corpo, guardiao, main, pc
from solis.olhos import Contexto

GROQ = 'gsk' + '_' + 'aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3zA5bC7dE9fG1hJ3kL5m'
def jwt(papel):
    meio = base64.urlsafe_b64encode(json.dumps({'role': papel, 'iss': 'supabase'}).encode()).decode().rstrip('=')
    return f'eyJhbGciOiJIUzI1NiJ9.{meio}.abcdefghijklmnop'


def por(raiz, nome, texto):
    p = raiz / nome
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding='utf-8')


def g(raiz, *args):
    subprocess.run(['git', '-C', str(raiz), '-c', 'user.name=t', '-c', 'user.email=t@t', *args], check=True, capture_output=True)


def achados(raiz):
    return [(a['nivel'], a['tipo'], a['arquivo'], a['linha']) for a in guardiao.conferir(raiz)['achados']]


@pytest.mark.parametrize('linha', [
    f"const k = '{GROQ}'", 'x = "sk-' + 'ant-api03-' + 'a1B2c3D4' * 5 + '"', 'AKIA' + 'Q3EXWZ7RT5MNB2VC', 'ghp' + '_' + 'a1B2c3D4e5F6' * 3,
    '-----BEGIN ' + 'PRIVATE KEY-----', f"createClient(url, '{jwt('service_role')}')", 'postgres://' + 'dono:Zk9wq2Lm@db.abc.supabase.co:5432/x',
    'NEXT_PUBLIC_' + 'SUPABASE_SERVICE_ROLE_KEY=x',
])
def test_chaves_de_verdade_sao_graves_e_nao_saem_inteiras(tmp_path, linha):
    por(tmp_path, 'src/a.ts', '\n' + linha + '\n')
    r = guardiao.conferir(tmp_path)
    assert achados(tmp_path) == [('grave', 'chave', 'src/a.ts', 2)]
    assert GROQ[:12] not in guardiao.texto(r) and 'Zk9wq2Lm' not in guardiao.texto(r)


@pytest.mark.parametrize('nome,linha', [
    ('a.ts', f"createClient(url, '{jwt('anon')}')"),  # a chave anon é pública mesmo
    ('a.py', "senha = os.environ['SENHA']"), ('a.py', "password = 'changeme123'"), ('a.py', "api_key = '${API_KEY_AQUI}'"),
    ('.env.example', 'GROQ_API_KEY=gsk_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx'), ('a.py', 'postgres://user:password@localhost/x'),
    ('a.css', '.sk-carregando-a-tela-de-entrada-com-animacao-suave { }'),
])
def test_o_que_nao_e_vazamento(tmp_path, nome, linha):
    por(tmp_path, nome, linha)
    assert [a for a in achados(tmp_path) if a[0] == 'grave'] == []


def test_env_no_git_e_o_ignorado(tmp_path):
    g(tmp_path, 'init', '-q')
    por(tmp_path, '.env', f'K={GROQ}')
    assert achados(tmp_path) == [('grave', 'env', '.env', None)]
    por(tmp_path, '.gitignore', '.env\n')
    assert achados(tmp_path) == []


def test_chave_que_saiu_do_arquivo_mas_ficou_no_commit(tmp_path):
    g(tmp_path, 'init', '-q')
    por(tmp_path, 'a.py', f"K = '{GROQ}'\n")
    g(tmp_path, 'add', '-A'), g(tmp_path, 'commit', '-qm', 'um')
    por(tmp_path, 'a.py', 'K = 1\n')
    g(tmp_path, 'commit', '-qam', 'dois')
    a, = guardiao.conferir(tmp_path)['achados']
    assert a['commit'] and a['nivel'] == 'grave' and 'que ainda não subiu' in guardiao.texto(guardiao.conferir(tmp_path))


def test_rls(tmp_path):
    por(tmp_path, 'supabase/migrations/1_a.sql', '-- create table comentada (id int);\ncreate table if not exists public.perfis (id uuid);\n'
        'CREATE TABLE "pedidos" (id int);\ncreate table rascunho (id int);\ncreate table private.x (id int);\ncreate temp table t (id int);')
    por(tmp_path, 'supabase/migrations/2_b.sql', 'alter table perfis enable row level security;\ndrop table rascunho;\n'
        'create policy "todos" on perfis for insert with check (true);\ncreate policy ler on perfis for select using (true);')
    r = guardiao.conferir(tmp_path)['achados']
    assert [(a['nivel'], a['o_que'], a['linha']) for a in r] == [
        ('grave', 'A tabela pedidos está sem RLS', 3), ('atencao', 'A política "todos" deixa qualquer um escrever (true)', 3)]


def test_sql_sem_supabase_nao_cobra_rls(tmp_path):
    por(tmp_path, 'db/a.sql', 'create table x (id int);')
    assert achados(tmp_path) == []


def test_portas_e_configuracao(tmp_path):
    por(tmp_path, 'docker-compose.yml', 'services:\n  db:\n    ports:\n      - "5432:5432"\n  cache:\n    ports:\n      - "127.0.0.1:6379:6379"\n  site:\n    ports:\n      - "80:80"\n')
    por(tmp_path, 'app.py', 'app.run(debug=True)\n# requests.get(u, verify=False)\nrequests.get(u, verify=False)\n')
    por(tmp_path, 'tests/test_x.py', 'requests.get(u, verify=False)\n')
    assert achados(tmp_path) == [('grave', 'porta', 'docker-compose.yml', 4), ('atencao', 'config', 'app.py', 1), ('atencao', 'config', 'app.py', 3)]


@pytest.mark.parametrize('comando,publica', [
    ('git push', True), ('git add -A && git commit -m "x" && git push -u origin main', True), ('npx vercel --prod', True), ('npm publish', True),
    ('gh pr create --fill', True), ('git push --dry-run', False), ('git status', False), ('echo push', False), ('git log --oneline', False),
    ('vercel logs', False), ('npm run build', False),
])
def test_o_que_publica(tmp_path, comando, publica):
    assert (guardiao.onde_publica(comando, tmp_path) is not None) is publica


def test_a_pasta_do_comando(tmp_path):
    (tmp_path / 'site').mkdir()
    assert guardiao.onde_publica('cd site && git push', tmp_path) == tmp_path / 'site'
    assert guardiao.onde_publica('git -C site push', tmp_path) == tmp_path / 'site'


def _pedir(tmp_path, conversa, resposta):
    """Um git push pelo cartão, com o Matheus respondendo `resposta`."""
    vistos = []

    def etapa(tipo, valor=None):
        vistos.append(valor)
        if valor[0] == 'aprovacao':
            asyncio.get_running_loop().call_soon(aprovacoes.responder, valor[1]['id'], resposta[0], resposta[1])
    d = asyncio.run(aprovacoes.decidir('Bash', {'command': 'git push'}, etapa, projeto=str(tmp_path), conversa=conversa))
    return d, [v[1] for v in vistos if v[0] == 'aprovacao']


def test_o_sempre_nao_passa_por_cima_do_grave(tmp_path):
    c = banco.nova_conversa()
    _, cartoes = _pedir(tmp_path, c, (True, True))
    assert cartoes[0]['guardiao']['graves'] == 0
    assert _pedir(tmp_path, c, (True, False))[1] == []  # aprovado sempre: sem cartão
    por(tmp_path, 'a.py', f"K = '{GROQ}'")
    d, cartoes = _pedir(tmp_path, c, (False, False))
    assert cartoes[0]['guardiao']['graves'] == 1 and d.ok is False if hasattr(d, 'ok') else cartoes


def test_o_push_da_tela_para_no_grave(tmp_path, monkeypatch):
    remoto, casa = tmp_path / 'r.git', tmp_path / 'p'
    subprocess.run(['git', 'init', '-q', '--bare', str(remoto)], check=True)
    casa.mkdir()
    g(casa, 'init', '-q'), g(casa, 'remote', 'add', 'origin', str(remoto))
    por(casa, 'a.py', f"K = '{GROQ}'")
    g(casa, 'add', '-A'), g(casa, 'commit', '-qm', 'um')
    monkeypatch.setattr(main, '_pasta_git', lambda c: str(casa))
    c, conversa = TestClient(main.app), banco.nova_conversa()
    r = c.post(f'/conversas/{conversa}/git/push')
    assert r.status_code == 409 and r.json()['guardiao']['graves'] == 1
    assert c.post(f'/conversas/{conversa}/git/push?mesmo_assim=true').status_code == 200


def test_a_ferramenta_so_nas_pastas_autorizadas(tmp_path, monkeypatch):
    por(tmp_path, 'a.py', f"K = '{GROQ}'")
    monkeypatch.setattr(pc, 'pastas', lambda: [])
    ctx = Contexto(marcar=lambda *a, **k: None, privado=False, tiradas=[], conversa=None, projeto=None)
    assert 'não está entre as autorizadas' in asyncio.run(guardiao.ferramenta({'pasta': str(tmp_path)}, ctx))
    monkeypatch.setattr(pc, 'pastas', lambda: [str(tmp_path)])
    assert 'GRAVE · a.py:1' in asyncio.run(guardiao.ferramenta({'pasta': str(tmp_path)}, ctx))


# — as ferramentas de assunto certo só vão quando a conversa fala delas ——————————
def nomes(o_corpo):
    return {s['function']['name'].removeprefix('mcp__solis__') for s in asyncio.run(o_corpo.especificacoes())}


def test_a_ferramenta_vai_pelo_assunto():
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'oi, tudo bem?')
    o = corpo.Corpo(c, navegar=False, cerebro='groq')
    assert 'conferir_projeto' not in nomes(o) and 'mais_ferramentas' in nomes(o)
    assert 'o Guardião' in asyncio.run(o.rodar(corpo.MAIS, {}))
    assert 'conferir_projeto' in nomes(o) and 'mais_ferramentas' not in nomes(o)
    banco.adicionar(c, 'pessoa', 'confere a segurança desse projeto')
    assert 'conferir_projeto' in nomes(corpo.Corpo(c, navegar=False, cerebro='groq'))
