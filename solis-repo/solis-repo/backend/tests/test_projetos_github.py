"""O código dos projetos (codigo.py), o GitHub (github.py) e as rotas da aba Projetos. O git é o de verdade, com um repositório
de fora numa pasta; a API do GitHub é de mentira."""
import asyncio
import json
import subprocess
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import aprovacoes, banco, codigo, entregas, git, github, main, mala, nuvem, previa

TOKEN = 'github_pat_' + 'a' * 40


def g(pasta, *args):
    return subprocess.run(['git', '-C', str(pasta), *args], check=True, capture_output=True, text=True).stdout.strip()


class GitHub:
    """Repositórios, lançamentos e arquivos, como a API responde."""
    def __init__(self):
        self.repos = {'ele/cofre': {'private': True, 'escreve': True, 'vazio': False, 'lancamentos': {}}, 'ele/site': {'private': False, 'escreve': True, 'vazio': False, 'lancamentos': {}}}
        self.proximo, self.corta, self.pedidos, self.criados, self.prs = 1, False, [], [], []

    def __call__(self, r: httpx.Request) -> httpx.Response:
        self.pedidos.append((r.method, r.url.path))
        if r.headers.get('authorization') != f'Bearer {TOKEN}':
            return httpx.Response(401, json={'message': 'Bad credentials'})
        partes = r.url.path.strip('/').split('/')
        if r.url.path == '/user':
            return httpx.Response(200, json={'login': 'ele'})
        if r.url.path == '/user/repos':
            if r.method == 'POST':
                d = json.loads(r.content)
                self.criados.append(d)
                self.repos[f'ele/{d["name"]}'] = {'private': d['private'], 'escreve': True, 'vazio': True, 'lancamentos': {}}
                return httpx.Response(201, json={'full_name': f'ele/{d["name"]}'})
            return httpx.Response(200, json=[{'full_name': n, 'private': x['private'], 'pushed_at': '2027-01-01', 'permissions': {'push': x['escreve']}} for n, x in self.repos.items()])
        repo = self.repos.get('/'.join(partes[1:3]))
        if repo is None:
            return httpx.Response(404, json={'message': 'Not Found'})
        resto = partes[3:]
        if not resto:
            return httpx.Response(200, json={'private': repo['private'], 'permissions': {'push': repo['escreve']}, 'default_branch': 'main'})
        if resto == ['pulls']:
            self.prs.append(json.loads(r.content))
            return httpx.Response(201, json={'html_url': 'https://github.com/ele/site/pull/1'})
        if resto[0] == 'contents':
            repo['vazio'] = False
            return httpx.Response(201, json={})
        if resto == ['releases'] and r.method == 'POST':
            if repo['vazio']:
                return httpx.Response(422, json={'message': 'Repository is empty.'})
            d, self.proximo = json.loads(r.content), self.proximo + 1
            repo['lancamentos'][self.proximo] = {'id': self.proximo, 'tag_name': d['tag_name'], 'assets': []}
            return httpx.Response(201, json={'id': self.proximo})
        if resto == ['releases']:
            return httpx.Response(200, json=[{**x, 'assets': [{k: v for k, v in a.items() if k != 'dados'} for a in x['assets']]} for x in repo['lancamentos'].values()])
        if resto[:2] == ['releases', 'assets']:
            a = next(a for x in repo['lancamentos'].values() for a in x['assets'] if a['id'] == int(resto[2]))
            return httpx.Response(200, content=a['dados'])
        if resto[0] == 'releases' and resto[2:] == ['assets']:
            self.proximo += 1
            dados = r.content[:-1] if self.corta else r.content
            repo['lancamentos'][int(resto[1])]['assets'].append({'id': self.proximo, 'name': r.url.params['name'], 'dados': dados})
            return httpx.Response(201, json={'size': len(dados)})
        if resto[0] == 'releases' and r.method == 'DELETE':
            repo['lancamentos'].pop(int(resto[1]))
            return httpx.Response(204)
        return httpx.Response(204 if r.method == 'DELETE' else 404, json=None if r.method == 'DELETE' else {'message': 'x'})


@pytest.fixture
def hub(monkeypatch):
    h = GitHub()
    monkeypatch.setattr(github, '_transporte', httpx.MockTransport(h))
    return h


@pytest.fixture
def cliente():
    return TestClient(main.app)


@pytest.fixture
def no_github(monkeypatch, tmp_path):
    """O github.com destes testes é uma pasta: o git troca o endereço."""
    fora = tmp_path / 'hub'
    fora.mkdir()
    config = tmp_path / 'gitconfig'
    config.write_text(f'[url "{fora.as_posix()}/"]\n\tinsteadOf = https://github.com/\n[user]\n\tname = Ele\n\temail = ele@exemplo.com\n[init]\n\tdefaultBranch = main\n')
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', str(config))

    def repo(nome, com=True):
        p = fora / f'{nome}.git'
        p.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(p)], check=True)
        if com:
            t = tmp_path / 'semente'
            subprocess.run(['git', 'clone', '-q', str(p), str(t)], check=True, capture_output=True)
            (t / 'app.py').write_text('x = 1\n')
            g(t, 'add', '-A')
            g(t, 'commit', '-qm', 'a primeira')
            g(t, 'push', '-q', 'origin', 'HEAD:main')
        return p
    return repo


# — O token ————————————————————————————————————————————————————————————————————————————————————————
def test_o_token_e_conferido_guardado_selado_e_so_vai_nos_comandos_da_rede(hub, cliente, monkeypatch):
    assert 'parece um token' in cliente.put('/github', json={'token': 'abc'}).json()['motivo']
    assert 'não aceitou' in cliente.put('/github', json={'token': 'ghp_' + 'b' * 36}).json()['motivo'] and github.token() is None
    assert cliente.put('/github', json={'token': f' {TOKEN} '}).json()['quem'] == 'ele'
    assert TOKEN not in json.dumps(banco.ajuste('chave:github')) and github.token() == TOKEN
    vistos = []
    monkeypatch.delenv('GIT_CONFIG_COUNT', raising=False)
    real = subprocess.run
    monkeypatch.setattr(git.subprocess, 'run', lambda cmd, **k: vistos.append((cmd, k['env'])) or real(cmd, **k))
    for args in (['status'], ['-c', 'a.b=c', 'fetch'], ['push'], ['commit', '-m', 'push']):
        try:
            git._git('/', *args)
        except git.GitFalhou:
            pass
    assert ['extraheader' in e.get('GIT_CONFIG_KEY_0', '') for _, e in vistos] == [False, True, True, False]
    assert all(TOKEN not in ' '.join(c) for c, _ in vistos) and vistos[1][1]['GIT_CONFIG_KEY_0'] == 'http.https://github.com/.extraheader'
    assert cliente.delete('/github').json()['quem'] is None


@pytest.mark.parametrize('texto, certo', [('dono/nome', 'dono/nome'), ('https://github.com/dono/nome.git', 'dono/nome'), ('git@github.com:dono/no.me.git', 'dono/no.me'),
                                          ('https://x:y@github.com/dono/nome/', 'dono/nome'), ('https://gitlab.com/dono/nome', None), ('../etc', None), ('dono/..', None),
                                          ('--upload-pack=x/y', None), ('nome', None), ('', None)])
def test_o_endereco(texto, certo):
    assert github.do_endereco(texto) == certo


# — De onde o projeto vem ——————————————————————————————————————————————————————————————————————————————
def test_do_zero_nasce_com_git_e_pronto_pra_entrega(cliente):
    p = cliente.post('/projetos/do-zero', json={'nome': 'Loja de Bolos', 'objetivo': 'Vender bolo.'}).json()
    pasta = Path(p['pasta'])
    assert pasta == codigo.pasta() / 'loja-de-bolos' and g(pasta, 'log', '--format=%s') == 'Começo do projeto' and '.env' in (pasta / '.gitignore').read_text()
    c = cliente.get(f'/projetos/{p["id"]}/codigo').json()
    assert c['git'] and c['guardado'] and c['ramo'] == 'main' and not c['origin'] and c['combinado']['objetivo'] == 'Vender bolo.' and c['sem_guardar'] == 0
    assert entregas._pasta_do_projeto(p)
    outro = cliente.post('/projetos/do-zero', json={'nome': 'Loja de Bolos'}).json()
    assert Path(outro['pasta']).name == 'loja-de-bolos-2' and cliente.post('/projetos/do-zero', json={'nome': ' '}).status_code == 400


def test_ligar_o_git_numa_pasta_que_ja_existe(cliente, tmp_path):
    (tmp_path / 'app').mkdir()
    (tmp_path / 'app' / 'a.py').write_text('x')
    (tmp_path / 'app' / '.env').write_text('CHAVE=1')
    p = banco.criar_projeto('App', '', str(tmp_path / 'app'))
    assert cliente.get(f'/projetos/{p["id"]}/codigo').json()['git'] is False
    r = cliente.post(f'/projetos/{p["id"]}/ligar-git').json()
    assert r['codigo']['git'] and g(tmp_path / 'app', 'ls-files').split() == ['.gitignore', 'a.py']  # o .env ficou de fora
    assert 'já usa o git' in cliente.post(f'/projetos/{p["id"]}/ligar-git').json()['motivo']


def test_se_nao_der_a_pasta_volta_a_ser_a_que_era(cliente, tmp_path, monkeypatch):
    (tmp_path / 'app').mkdir()
    (tmp_path / 'app' / 'video.bin').write_bytes(b'0' * 2000)
    monkeypatch.setattr(codigo, 'ARQUIVO_GRANDE', 1000)
    p = banco.criar_projeto('App', '', str(tmp_path / 'app'))
    assert 'video.bin' in cliente.post(f'/projetos/{p["id"]}/ligar-git').json()['motivo']
    assert [x.name for x in (tmp_path / 'app').iterdir()] == ['video.bin']


def test_do_github_e_de_volta(cliente, no_github, hub):
    fora = no_github('ele/site')
    p = cliente.post('/projetos/do-github', json={'repo': 'https://github.com/ele/site'}).json()
    pasta = Path(p['pasta'])
    assert (pasta / 'app.py').read_text() == 'x = 1\n' and banco.ajuste(f'remoto:{p["id"]}') == 'ele/site'
    # Uma mudança aqui: manda. O token não está ligado, o "GitHub" é uma pasta.
    (pasta / 'app.py').write_text('x = 2\n')
    g(pasta, 'commit', '-qam', 'dois')
    c = cliente.get(f'/projetos/{p["id"]}/codigo').json()
    assert c['repo'] == 'ele/site' and c['a_frente'] == 1
    assert cliente.post(f'/projetos/{p["id"]}/mandar', json={}).json()['codigo']['a_frente'] == 0
    assert g(fora, 'log', '--format=%s', 'main').splitlines()[0] == 'dois'
    # Uma mudança lá: traz.
    outro = pasta.parent / 'outro'
    subprocess.run(['git', 'clone', '-q', str(fora), str(outro)], check=True, capture_output=True)
    (outro / 'b.py').write_text('b')
    g(outro, 'add', '-A')
    g(outro, 'commit', '-qm', 'tres')
    g(outro, 'push', '-q')
    assert cliente.post(f'/projetos/{p["id"]}/trazer').json()['trouxe'] == 1 and (pasta / 'b.py').exists()
    assert cliente.post(f'/projetos/{p["id"]}/trazer').json()['trouxe'] == 0
    # Dos dois lados: não mistura sozinho.
    for onde, nome in ((outro, 'c'), (pasta, 'd')):
        (onde / nome).write_text(nome)
        g(onde, 'add', '-A')
        g(onde, 'commit', '-qm', nome)
    g(outro, 'push', '-q')
    assert 'Trazer' in cliente.post(f'/projetos/{p["id"]}/mandar', json={}).json()['motivo']
    assert 'junta' in cliente.post(f'/projetos/{p["id"]}/trazer').json()['motivo'] and (pasta / 'd').exists()


def test_o_projeto_do_pc_ganha_pasta_na_nuvem(cliente, no_github):
    no_github('ele/site')
    p = banco.criar_projeto('Site', 'instruções', None)
    r = cliente.post('/projetos/do-github', json={'repo': 'ele/site', 'projeto': p['id']}).json()
    assert r['id'] == p['id'] and r['instrucoes'] == 'instruções' and Path(r['pasta']).is_dir()
    r = cliente.post('/projetos/do-github', json={'repo': 'ele/nao-ha'})
    assert r.status_code == 400 and 'ligue o GitHub' in r.json()['motivo'] and not (codigo.pasta() / 'nao-ha').exists()


def test_por_no_github_cria_privado_e_o_guardiao_ve_antes(cliente, no_github, hub):
    github_ligado()
    p = cliente.post('/projetos/do-zero', json={'nome': 'Novo'}).json()
    pasta = Path(p['pasta'])
    (pasta / 'config.py').write_text('CHAVE = "sk-ant-api03-' + 'Ab1' * 30 + '"\n')
    g(pasta, 'add', '-A')
    g(pasta, 'commit', '-qm', 'com chave')
    r = cliente.post(f'/projetos/{p["id"]}/no-github', json={})
    assert r.status_code == 409 and r.json()['guardiao']['graves'] and not hub.criados
    fora = no_github('ele/novo', com=False)
    r = cliente.post(f'/projetos/{p["id"]}/no-github', json={'mesmo_assim': True}).json()
    assert r['repo'] == 'ele/novo' and hub.criados[0]['private'] is True and g(fora, 'log', '-1', '--format=%s', 'main') == 'com chave'
    assert r['codigo']['repo'] == 'ele/novo' and r['codigo']['upstream'] == 'origin/main'


def test_pull_request_pela_api(cliente, no_github, hub):
    github_ligado()
    no_github('ele/site')
    p = cliente.post('/projetos/do-github', json={'repo': 'ele/site'}).json()
    with pytest.raises(github.NaoDeu, match='crie um ramo'):
        asyncio.run(github.abrir_pr(p['pasta']))
    g(p['pasta'], 'checkout', '-qb', 'novo')
    (Path(p['pasta']) / 'z').write_text('z')
    g(p['pasta'], 'add', '-A')
    g(p['pasta'], 'commit', '-qm', 'o z')
    assert asyncio.run(github.abrir_pr(p['pasta']))['url'].endswith('/pull/1')
    assert hub.prs[0] == {'title': 'o z', 'head': 'novo', 'base': 'main', 'body': '- o z'}


def github_ligado():
    asyncio.run(github.ligar(TOKEN))


# — A segunda cópia ————————————————————————————————————————————————————————————————————————————————
def test_a_copia_vai_trancada_so_pra_repositorio_privado_e_volta(cliente, hub, monkeypatch):
    github_ligado()
    banco.adicionar(banco.nova_conversa(), 'pessoa', 'uma frase que não pode aparecer')
    assert cliente.get('/github').json() == {'quem': 'ele', 'copia': None, 'pede_senha': True}
    assert 'é público' in cliente.put('/github/copia', json={'repo': 'ele/site', 'senha': 'uma senha comprida'}).json()['motivo']
    assert 'pelo menos 12' in cliente.put('/github/copia', json={'repo': 'ele/cofre', 'senha': 'curta'}).json()['motivo'] and github.copia() is None
    hub.repos['ele/cofre']['vazio'] = True
    r = cliente.put('/github/copia', json={'repo': 'https://github.com/ele/cofre', 'senha': 'uma senha comprida'}).json()
    assert r['copia']['repo'] == 'ele/cofre' and r['copia']['tamanho'] > 1000 and 'senha' not in r['copia']
    guardado = next(a for x in hub.repos['ele/cofre']['lancamentos'].values() for a in x['assets'])
    assert guardado['dados'].startswith(mala.MARCA) and 'não pode aparecer'.encode() not in guardado['dados']
    # De volta, noutro PC: confere a senha e vira a última daqui.
    assert 'motivo' in cliente.post('/github/copia/buscar', json={'repo': 'ele/cofre', 'senha': 'outra senha qualquer'}).json()
    r = cliente.post('/github/copia/buscar', json={'repo': 'ele/cofre', 'senha': 'uma senha comprida'}).json()
    assert r['linhas']['mensagens'] == 1 and Path(banco.ajuste('copia_ultima')['arquivo']).is_file()


def test_a_copia_cortada_nao_conta_e_as_velhas_ficam(hub, monkeypatch):
    github_ligado()
    asyncio.run(github.ligar_copia('ele/cofre', 'uma senha comprida'))
    from datetime import datetime
    for d in range(1, 10):
        asyncio.run(github.mandar_copia(datetime(2027, 1, d, 3)))
    la = hub.repos['ele/cofre']['lancamentos']
    assert sorted(x['tag_name'][6:16] for x in la.values()) == [f'2027-01-0{d}' for d in range(3, 10)]
    hub.corta = True
    with pytest.raises(github.NaoDeu, match='cortada'):
        asyncio.run(github.mandar_copia(datetime(2027, 1, 10, 3)))
    assert len(la) == github.GUARDAR and github.copia()['dia'] == '2027-01-09' and 'cortada' in github.copia()['erro']
    assert not list(banco.pasta().glob('copia-*'))


def test_no_servidor_a_senha_e_a_dele(hub, monkeypatch):
    github_ligado()
    monkeypatch.setattr(nuvem, 'ligado', lambda: True)
    monkeypatch.setattr(nuvem, 'token', lambda: 'a senha do servidor, comprida')
    asyncio.run(github.ligar_copia('ele/cofre'))
    asyncio.run(github.mandar_copia())
    assert 'senha' not in github.copia()
    dados = next(a['dados'] for x in hub.repos['ele/cofre']['lancamentos'].values() for a in x['assets'])
    (banco.pasta() / 'x.mala').write_bytes(dados)
    assert mala.conferir(banco.pasta() / 'x.mala', 'a senha do servidor, comprida')


# — A mudança leva o que nasceu aqui ————————————————————————————————————————————————————————————————————
def test_o_projeto_que_nasceu_no_solis_viaja_com_o_git(cliente, tmp_path, monkeypatch):
    daqui = codigo.do_zero('Loja')
    (tmp_path / 'do-pc').mkdir()
    do_pc = banco.criar_projeto('Do PC', '', str(tmp_path / 'do-pc'))
    destino = tmp_path / 'tudo.mala'
    mala.fazer(destino, 'uma senha comprida', de='pc')
    import shutil
    shutil.rmtree(codigo.pasta())
    mala.instalar(destino, 'uma senha comprida')
    assert g(banco.projeto(daqui['id'])['pasta'], 'log', '--format=%s') == 'Começo do projeto' and g(banco.projeto(daqui['id'])['pasta'], 'status', '--porcelain') == ''
    assert banco.projeto(do_pc['id'])['pasta'] is None and cliente.get(f'/projetos/{do_pc["id"]}/codigo').json()['do_pc'] == str(tmp_path / 'do-pc')


# — As rotas das entregas ————————————————————————————————————————————————————————————————————————————
def test_as_rotas_das_entregas(cliente):
    p = codigo.do_zero('Loja')
    r = cliente.post('/entregas', json={'projeto': p['id'], 'pedido': 'Cria a página. Com o preço.', 'ja': False}).json()['entregas'][0]
    assert r['estado'] == 'proposta' and r['titulo'] == 'Cria a página'
    assert cliente.put(f'/entregas/{r["id"]}', json={'titulo': '', 'pedido': 'Cria o rodapé', 'cerebro': 'groq'}).json()['titulo'] == 'Cria o rodapé'
    assert cliente.put(f'/entregas/{r["id"]}', json={'pedido': ' '}).status_code == 400 and cliente.put(f'/entregas/{r["id"]}', json={'cerebro': 'x'}).status_code == 400
    assert cliente.get('/precisa-de-voce').json()['itens'][0]['tipo'] == 'proposta'
    assert cliente.post(f'/entregas/{r["id"]}/comecar').json()['estado'] == 'fila'
    assert cliente.post(f'/entregas/{r["id"]}/aceitar').status_code == 409
    assert cliente.get(f'/entregas/{r["id"]}').json()['arquivos'] == []
    duas = cliente.post('/entregas', json={'projeto': p['id'], 'pedido': 'x', 'corrida': ['claude', 'codex']}).json()['entregas']
    assert len(duas) == 2
    lista = cliente.get(f'/entregas?projeto={p["id"]}').json()
    assert len(lista['entregas']) == 3 and lista['ao_mesmo_tempo'] == 2
    assert cliente.get('/projetos/resumo').json()['projetos'][0]['entregas'] == {'andando': 3, 'rever': 0, 'paradas': 0, 'propostas': 0, 'prontas': 0}
    assert cliente.post(f'/entregas/{r["id"]}/parar').json()['estado'] == 'parada'
    assert [i for i in cliente.get('/precisa-de-voce').json()['itens']] == []  # foi ele quem parou
    assert cliente.post('/entregas', json={'projeto': 99, 'pedido': 'x'}).status_code == 404 and cliente.get('/entregas/99').status_code == 404
    assert cliente.put(f'/projetos/{p["id"]}/combinado', json={'objetivo': 'o', 'conferir': 'npm  test'}).json()['conferir'] == 'npm test'
    assert cliente.delete(f'/projetos/{p["id"]}').json()['ok'] and banco.entregas(p['id']) == [] and Path(p['pasta']).is_dir()


def test_o_cartao_aberto_aparece_em_precisa_de_voce_e_some_com_a_resposta(cliente):
    c = banco.nova_conversa()

    async def vai():
        t = asyncio.create_task(aprovacoes.decidir('Bash', {'command': 'ls'}, lambda *a: None, conversa=c))
        await asyncio.sleep(0.05)
        r = cliente.get('/precisa-de-voce').json()['itens']
        cliente.post(f'/aprovacoes/{r[0]["id"]}', json={'aprovar': True})
        await t
        return r, cliente.get('/precisa-de-voce').json()['itens']
    antes, depois = asyncio.run(vai())
    assert antes[0]['tipo'] == 'cartao' and antes[0]['conversa'] == c and depois == []


# — A prévia ———————————————————————————————————————————————————————————————————————————————————————
def test_a_previa_abre_fechada_e_so_o_que_e_da_pagina(cliente, monkeypatch):
    p = codigo.do_zero('Loja')
    pasta = Path(p['pasta'])
    assert cliente.get(f'/projetos/{p["id"]}/codigo').json()['previa'] is None
    (pasta / 'dist' / 'assets').mkdir(parents=True)
    (pasta / 'dist' / 'index.html').write_text('<link href="/assets/a.css"><script src=\'/assets/a.js\'></script><a href="//fora.com">')
    (pasta / 'dist' / 'assets' / 'a.css').write_text('b{background:url(/assets/f.png)}')
    (pasta / 'dist' / '.env').write_text('CHAVE=1')
    (pasta / 'segredo.txt').write_text('x')
    onde = cliente.get(f'/projetos/{p["id"]}/codigo').json()['previa']
    monkeypatch.setenv('SOLIS_SERVIDOR', '1')
    monkeypatch.setenv('SOLIS_TOKEN', 't' * 40)
    r = cliente.get(onde)  # sem o cookie: a assinatura basta
    assert r.status_code == 200 and r.headers['content-security-policy'].startswith('sandbox allow-scripts') and 'allow-same-origin' not in r.headers['content-security-policy']
    assert r.text.removesuffix(previa.APONTAR.decode()) == '<link href="./assets/a.css"><script src=\'./assets/a.js\'></script><a href="//fora.com">'
    assert cliente.get(onde + 'assets/a.css').text == 'b{background:url(../assets/f.png)}' and cliente.get(onde + 'sobre').text == r.text
    for ruim in ('.env', '../segredo.txt', '%2e%2e/segredo.txt', '..%2fsegredo.txt', 'assets/nao.js'):
        assert cliente.get(onde + ruim).status_code in (401, 404) and 'x' != cliente.get(onde + ruim).text
    assert r.text.count("solis:'apontado'") == 1 and 'parent===window' in r.text  # o que aponta, só na página e parado fora do Solis
    assert cliente.get(f'/previa/p{p["id"]}/{"0" * 32}/').status_code == 404
    assert cliente.get(onde.replace(f'/p{p["id"]}/', '/p99/')).status_code == 404


def test_a_conversa_nasce_no_projeto(cliente):
    p = codigo.do_zero('Loja')
    id_ = cliente.post(f'/projetos/{p["id"]}/conversas').json()['id']
    assert banco.projeto_da_conversa(id_)['pasta'] == p['pasta'] and cliente.get(f'/projetos/{p["id"]}/conversas').json()['conversas'] == []
    banco.adicionar(id_, 'pessoa', 'oi')
    assert [c['id'] for c in cliente.get(f'/projetos/{p["id"]}/conversas').json()['conversas']] == [id_]


def test_um_modelo_nasce_dividido_com_as_regras_e_nada_comeca(cliente):
    from solis import modelos_projeto
    assert [m['id'] for m in cliente.get('/projetos/modelos').json()['modelos']] == list(modelos_projeto.MODELOS)
    sem = cliente.post('/projetos/do-zero', json={'nome': 'Vendas', 'modelo': 'painel'})
    assert sem.status_code >= 400 and banco.projetos() == []
    assert cliente.post('/projetos/do-zero', json={'nome': 'Vendas', 'objetivo': 'x', 'modelo': 'foguete'}).status_code >= 400
    for chave, m in modelos_projeto.MODELOS.items():
        p = cliente.post('/projetos/do-zero', json={'nome': f'Um {chave}', 'objetivo': 'Ver as vendas do mês.', 'modelo': chave}).json()
        todas = sorted(banco.entregas(p['id']), key=lambda e: e['id'])
        assert [e['titulo'] for e in todas] == [e[0] for e in m['entregas']] and {e['estado'] for e in todas} == {'proposta'}
        assert [e['depende'] for e in todas] == [[]] + [[todas[i]['id']] for i in range(len(todas) - 1)]
        assert banco.projeto(p['id'])['instrucoes'] == m['instrucoes'] and banco.combinado(p['id'])['conferir'] == m['conferir']
        assert all(e['pronta_quando'] for e in todas)


def test_pela_conversa_o_projeto_ja_nasce_dividido():
    import asyncio
    from types import SimpleNamespace

    from solis import construir
    ctx = SimpleNamespace(conversa=None)
    r = asyncio.run(construir._criar_projeto({'nome': 'Vendas', 'objetivo': 'Ver as vendas do mês.', 'modelo': 'painel'}, ctx))
    assert 'dividido em 4 entregas' in r and '1. Ler e limpar os dados' in r and 'Nenhuma começou' in r
    assert 'Não criei' in asyncio.run(construir._criar_projeto({'nome': 'Outro', 'modelo': 'site'}, ctx))
