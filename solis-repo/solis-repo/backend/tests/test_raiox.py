"""O Raio-X (raiox.py), a entrevista (entrevista.py) e os selos (selos.py)."""
import asyncio
import json

from pathlib import Path

import pytest

from solis import aprovacoes, banco, caderno, cerebros, corpo, entrevista, estilos, mesa, olhos, raiox, roteador, selos


@pytest.fixture
def projeto(tmp_path):
    def escrever(nome, texto):
        p = tmp_path / nome
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto)
    escrever('package.json', json.dumps({'dependencies': {'react': '1'}, 'scripts': {'dev': 'vite'}}))
    escrever('requirements.txt', 'fastapi==1\npandas>=2\nnao-conheco\n')
    escrever('src/telas/a.tsx', "import { b } from '../api/b';\nconst x = 1;\n")
    escrever('src/api/b.ts', "fetch('https://api.groq.com/x'); process.env.GROQ_KEY\n" * 5)
    escrever('servidor/app/main.py', 'from . import banco\nfrom app import regras\n')
    escrever('servidor/app/banco.py', 'x = 1\n')
    escrever('servidor/regras.py', 'x = 1\n')
    escrever('tests/test_a.py', "u = 'https://so-no-teste.com'\n")
    escrever('README.md', '# Loja\nVende pão.\n')
    escrever('node_modules/z/i.js', 'x\n' * 999)
    return tmp_path


def test_olhar(projeto):
    r = raiox.olhar(str(projeto))
    partes = {p['pasta']: p for p in r['partes']}
    assert 'node_modules' not in ' '.join(partes) and partes['tests']['tipo'] == 'os testes'
    assert {p['nome'] for p in r['pecas']} == {'React', 'FastAPI', 'pandas'}
    assert r['comandos'] == [{'comando': 'npm run dev', 'roda': 'vite'}]
    assert r['servicos'] == ['api.groq.com'] and r['variaveis'] == ['GROQ_KEY']  # o do teste não conta
    assert r['linhas_de_teste'] == 1
    t = raiox.em_texto(r)
    assert 'FastAPI (o servidor)' in t and 'os testes' in t


def test_quem_usa_quem():
    todos = {'src/telas/a.tsx', 'src/api/b.ts', 'back/app/main.py', 'back/app/banco.py', 'back/app/x/__init__.py'}
    assert raiox._importados('src/telas/a.tsx', "import b from '../api/b'\nimport r from 'react'", todos, 'TypeScript') == {'src/api/b.ts'}
    assert raiox._importados('back/app/main.py', 'from . import banco, nada\nfrom app import x\nimport os', todos, 'Python') == {
        'back/app/banco.py', 'back/app/x/__init__.py'}


def test_abre_a_pasta_que_tem_quase_tudo():
    g = raiox._partes([f'repo/src/{p}/{i}.ts' for p in ('a', 'b', 'c', 'd') for i in range(5)] + ['repo/x.md'])
    assert set(g) == {'repo/src/a', 'repo/src/b', 'repo/src/c', 'repo/src/d', 'repo'}


def test_a_explicacao_guarda_e_corta_o_inventado(projeto, monkeypatch):
    (projeto / 'servidor' / 'app' / 'banco.py').write_text('K = "gsk_' + 'x7Kq2Lm9Zt4Rw8Pd3Vb6Nc1Hf5Jg0Sy7Tu2Ae9Xo4Mi8Qk' + '"\n' + 'x = 1\n' * 40)
    visto = {}

    async def alguem(funcao, sistema, prompt):
        visto['p'] = prompt
        return json.dumps({'resumo': 'Uma loja.', 'partes': {'tests': 'Confere.', 'inventada': 'x'},
                           'comece_por': [{'arquivo': 'README.md', 'por_que': 'y'}, {'arquivo': 'nao/existe.py'}]}), 'groq'
    monkeypatch.setattr(mesa, 'alguem', alguem)
    e = asyncio.run(raiox.explicar(raiox.olhar(str(projeto))))
    assert e['partes'] == {'tests': 'Confere.'} and [c['arquivo'] for c in e['comece_por']] == ['README.md']
    assert 'gsk_' not in visto['p'] and 'Vende pão' in visto['p']
    assert raiox.guardada(str(projeto.resolve())) == e


def test_alguem_vai_pra_proxima(monkeypatch):
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'gemini'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda n: True)

    async def perguntar(nome, s, p):
        if nome == 'groq':
            raise cerebros.CerebroFalhou('cota')
        return 'oi'
    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    assert asyncio.run(mesa.alguem('raiox', '', '')) == ('oi', 'gemini')


# — A entrevista ———————————————————————————————————————————————————————————————————
def decidir(nome, entrada, conversa, modo='entrevistar', aprova=True, projeto=None):
    cartoes = []

    def por(_, e):
        if e[0] == 'aprovacao':
            cartoes.append(e[1])
            aprovacoes.responder(e[1]['id'], aprova)
    d = asyncio.run(aprovacoes.decidir(nome, entrada, por, conversa=conversa, modo=modo, projeto=projeto))
    return d, cartoes


def test_na_entrevista_nada_e_escrito_ate_aprovar(tmp_path):
    c = banco.nova_conversa()
    banco.guardar_projeto(c, str(tmp_path), 'entrevistar')
    assert 'no máximo 5 perguntas' in entrevista.nota(c)
    for nome, e in (('Write', {'file_path': 'a.py', 'content': 'x'}), ('PowerShell', {'command': 'npm init'}), ('Bash', {'command': 'ls'})):
        d, cartoes = decidir(nome, e, c, projeto=str(tmp_path))
        assert not d.ok and 'entrevista' in d.mensagem and not cartoes
    d, [cartao] = decidir('mcp__solis__aprovar_especificacao', {'especificacao': 'Um app de treino'}, c)
    assert d.ok and cartao['entrada'] == 'Um app de treino'
    marcas = []
    r = asyncio.run(entrevista.aprovar({'especificacao': 'Um app de treino'}, olhos.Contexto(conversa=c, marcar=lambda e, **k: marcas.append((e, k)))))
    assert 'agora construa' in r.lower() and marcas == [('modo', {'modo': 'pedir'})]
    assert banco.caderno_do_projeto(caderno.chave(str(tmp_path)))['plano'] == 'Um app de treino'
    # A resposta em andamento ainda acha que é entrevista: o banco manda, e o cartão volta a ser o de sempre.
    d, cartoes = decidir('Write', {'file_path': 'a.py', 'content': 'x'}, c, projeto=str(tmp_path))
    assert d.ok and len(cartoes) == 1 and entrevista.nota(c) == ''


def test_a_ferramenta_so_existe_na_entrevista():
    def nomes(c):
        return {s['function']['name'] for s in asyncio.run(corpo.Corpo(c, navegar=False, cerebro='groq').especificacoes())}
    c = banco.nova_conversa()
    assert 'mcp__solis__aprovar_especificacao' not in nomes(c)
    banco.guardar_projeto(c, None, 'entrevistar')
    assert 'mcp__solis__aprovar_especificacao' in nomes(c)


def test_os_selos_dizem_o_estado_de_verdade(monkeypatch):
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda n: True)
    c = {f['id']: f for f in asyncio.run(selos.catalogo())}
    assert c['conversa']['pronta'] and c['conselho']['falta'] == 'Precisa de duas IAs no ar' and c['guardiao']['pronta']
    assert not c['camera']['pronta'] or c['camera']['falta'] is None
    assert all(f['selos'] and f['como'] and f['icone'] for f in c.values())


def test_o_estilo_didatico_existe():
    assert any(e['id'] == 'didatico' for e in estilos.listar()['estilos'])


def test_todo_cartao_de_ferramenta_tem_um_icone_que_existe():
    """O do Telegram pedia um 'celular' que o front não desenhava, e o cartão saía sem nada (01/01/2027)."""
    desenhados = (Path(__file__).parents[2] / 'src' / 'components' / 'icons.tsx').read_text('utf-8')
    assert [c[0] for c in selos.CATALOGO if f"  '{c[3]}':" not in desenhados] == []


def test_raio_x_acha_o_projeto_pelo_nome(projeto):
    """01/01/2027: "faz o raio-x do projeto Conversor" pedia o caminho da pasta."""
    banco.criar_projeto('Conversor', pasta=str(projeto))
    banco.criar_projeto('Outro')
    assert 'TypeScript' in asyncio.run(raiox.ferramenta({'pasta': 'Conversor'}, olhos.Contexto()))
    assert 'ainda não tem pasta' in asyncio.run(raiox.ferramenta({'pasta': 'outro'}, olhos.Contexto()))
    assert '"Conversor"' in asyncio.run(raiox.ferramenta({'pasta': '/nao/existe'}, olhos.Contexto()))


def test_entrevista_respondida_vira_especificacao():
    """01/01/2027: a Groq respondia às respostas dele com as mesmas perguntas."""
    c = banco.nova_conversa()
    banco.guardar_modo(c, 'entrevistar')
    assert entrevista.nota(c) == entrevista.NOTA
    banco.adicionar(c, 'pessoa', 'quero guardar as conversões')
    banco.adicionar(c, 'solis', '1. **Onde guardar?**\n a) no navegador\n\n2. **Quantas?**')
    assert entrevista.nota(c) == entrevista.RESPONDIDA
    banco.guardar_modo(c, 'pedir')
    assert entrevista.nota(c) == ''
