"""As regras do projeto (solis/regras.py): CLAUDE.md e AGENTS.md, pra todo cérebro."""
import asyncio
import subprocess

import pytest
from fastapi.testclient import TestClient

from solis import banco, cerebros, corpo, main, ollama, regras, roteador


def escrever(raiz, **arquivos):
    for onde, texto in arquivos.items():
        p = raiz / onde.replace('__', '/').replace('_md', '.md')
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(texto, encoding='utf-8')


@pytest.fixture
def projeto(tmp_path):
    p = tmp_path / 'proj'
    p.mkdir()
    subprocess.run(['git', 'init', '-q'], cwd=p, check=True)
    return p


def caminhos(p):
    return [r['caminho'] for r in regras.do_projeto(str(p))]


# — Achar ———————————————————————————————————————————————————————————————————————————————————————
def test_da_raiz_ate_a_pasta_com_o_que_elas_puxam(projeto):
    escrever(projeto, CLAUDE_md='raiz\n@docs/estilo.md', docs__estilo_md='estilo, e @mais.md.', docs__mais_md='mais')
    escrever(projeto, app__AGENTS_md='do app', outra__CLAUDE_md='de outra pasta')
    assert caminhos(projeto / 'app') == ['../CLAUDE.md', '../docs/estilo.md', '../docs/mais.md', 'AGENTS.md']
    assert caminhos(projeto) == ['CLAUDE.md', 'docs/estilo.md', 'docs/mais.md']


def test_o_que_nao_e_seguido(projeto):
    (projeto.parent / 'segredo.md').write_text('de fora')
    escrever(projeto, x_md='x', y_md='y', CLAUDE_md='@../segredo.md, eu@x.md, `@x.md`, @nao-existe.md\n```\n@y.md\n```\n@~/.ssh/id_rsa')
    assert caminhos(projeto) == ['CLAUDE.md']
    assert regras.do_projeto(None) == regras.do_projeto(str(projeto / 'sumiu')) == []


def test_um_puxa_o_outro_em_circulo(projeto):
    escrever(projeto, CLAUDE_md='a @AGENTS.md', AGENTS_md='b @CLAUDE.md')
    assert caminhos(projeto) == ['CLAUDE.md', 'AGENTS.md']


def test_fora_do_git_so_a_pasta(tmp_path):
    escrever(tmp_path, CLAUDE_md='de cima', dentro__CLAUDE_md='de dentro')
    assert caminhos(tmp_path / 'dentro') == ['CLAUDE.md']


# — Quem recebe o quê ———————————————————————————————————————————————————————————————————————————
def nota(p, cerebro, pedido='', **k):
    return regras.nota(regras.do_projeto(str(p)), cerebro, str(p), pedido, **k)


def test_o_claude_so_recebe_o_que_ele_nao_le(projeto):
    escrever(projeto, AGENTS_md='use tabs')
    assert nota(projeto, 'claude') == ''  # sem CLAUDE.md, o Claude Code lê o AGENTS.md sozinho
    assert 'use tabs' in nota(projeto, 'groq')
    escrever(projeto, CLAUDE_md='commits pequenos')
    assert 'use tabs' in nota(projeto, 'claude') and 'commits' not in nota(projeto, 'claude')
    for c in ('codex', 'groq', 'gemini', 'mistral', 'openrouter', 'local'):
        assert 'use tabs' in nota(projeto, c) and 'commits pequenos' in nota(projeto, c) and str(projeto) in nota(projeto, c)
    escrever(projeto, CLAUDE_md='commits pequenos\n@AGENTS.md')  # um puxa o outro: ele já leu
    assert nota(projeto, 'claude') == ''
    escrever(projeto, CLAUDE_md='use tabs')  # uma cópia
    assert nota(projeto, 'claude') == '' and nota(projeto, 'groq').count('use tabs') == 1


def test_sem_regras_o_codex_ao_menos_sabe_a_pasta(projeto):
    assert str(projeto) in nota(projeto, 'codex') and 'As regras' not in nota(projeto, 'codex')
    assert nota(projeto, 'claude') == '' and regras.nota([], 'groq', None) == ''


def test_chave_escrita_nas_regras_nao_sai_do_pc(projeto):
    chave = 'gsk_' + 'aB3dE5fG7hJ9kL1mN2pQ4rS6tU8vW0xY' + 'z1A2b3C4d5E6f7G8h9J0'
    escrever(projeto, CLAUDE_md=f'# Regras\nuse tabs\nchave: {chave}\ncommits pequenos')
    n = nota(projeto, 'groq')
    assert chave not in n and 'tirou esta linha' in n and 'use tabs' in n and 'commits pequenos' in n


def test_a_regra_de_alguns_arquivos_vai_so_com_o_endereco(projeto):
    escrever(projeto, CLAUDE_md='geral')
    escrever(projeto, **{'.claude__rules__geral_md': 'vale sempre', '.claude__rules__api_md': '---\npaths:\n  - "src/api/**"\n---\nvalide a entrada'})
    n = nota(projeto, 'groq')
    assert 'vale sempre' in n and 'valide a entrada' not in n and '.claude/rules/api.md (só pra src/api/**)' in n


# — Caber no limite ———————————————————————————————————————————————————————————————————————————————
def comprida():
    enche = '\n'.join('Uma linha que explica o módulo, sem regra nenhuma.' for _ in range(30))
    return '\n\n'.join(['# Girassol\nUm programa.', *(f'## Módulo {n}\n{enche}' for n in range(12)), '## Regras de ouro\nNunca use tabs.',
                        '### Banco\nSó pelo banco.py.', '## Relatórios\nToda função começa com rel_.', '## Deploy\n' + enche])


def test_a_comprida_leva_as_regras_e_o_que_o_pedido_cita(projeto):
    escrever(projeto, CLAUDE_md=comprida())
    assert len(comprida()) > 3 * regras.TETO_DE['groq']
    n = nota(projeto, 'groq', 'cria uma função de relatório')
    assert len(n) < regras.TETO_DE['groq'] + 1700
    assert 'Nunca use tabs.' in n and 'Só pelo banco.py.' in n and 'rel_' in n
    # O que ficou de fora vai com o endereço certo.
    linha = int(n.split(', linha ')[1].split(':')[0])
    titulo = n.split(f'linha {linha}: ')[1].split('\n')[0]
    assert comprida().split('\n')[linha - 1] == f'## {titulo}'
    assert 'Deploy' in n and nota(projeto, 'gemini').count('Uma linha que explica') == 13 * 30  # quem tem espaço recebe tudo
    assert len(nota(projeto, 'groq', 'oi', voz=True)) < regras.TETO_VOZ + 1700


def test_uma_secao_so_maior_que_o_limite_vai_pelo_comeco(projeto):
    escrever(projeto, CLAUDE_md='## Regras\nA primeira.\n' + 'linha\n' * 3000)
    n = nota(projeto, 'groq')
    assert 'A primeira.' in n and 'não coube' in n and len(n) < regras.TETO_DE['groq'] + 800


# — No pedido de verdade ————————————————————————————————————————————————————————————————————————
def perguntar(monkeypatch, p, cerebro, texto, voz=False):
    visto = {}

    async def abrir(nome, sistema, prompt, etapas=None, **k):
        visto.update(sistema=sistema, prompt=prompt, corpo=k.get('corpo'))

        async def fluxo():
            yield 'ok'
        return fluxo()

    async def conversar(modelo, historico, *a, **k):
        visto.update(sistema=k['projeto'], corpo=k.get('o_corpo'))

        async def fluxo():
            yield 'ok'
        return fluxo()
    monkeypatch.setattr(cerebros, 'abrir', abrir)
    monkeypatch.setattr(ollama, 'conversar', conversar)
    monkeypatch.setattr(cerebros, 'pausa', lambda n: None)
    c = banco.nova_conversa()
    banco.guardar_projeto(c, str(p) if p else None, 'aceitar')
    m = banco.adicionar(c, 'pessoa', texto)
    asyncio.run(roteador.responder([cerebro], 'qwen3:8b', c, [{'id': m, 'papel': 'pessoa', 'texto': texto, 'privada': False}], [], [], None, texto, voz=voz))
    return visto


@pytest.mark.parametrize('cerebro', ['codex', 'groq', 'gemini', 'mistral', 'openrouter', 'local'])
def test_todo_cerebro_recebe_as_regras(monkeypatch, projeto, cerebro):
    escrever(projeto, CLAUDE_md='Toda função começa com gs_.')
    v = perguntar(monkeypatch, projeto, cerebro, 'cria o soma.py com uma função')
    # Junto do pedido, depois dele: longe, no meio das instruções, a Groq as recebia e não seguia.
    assert 'começa com gs_' in (v['sistema'] if cerebro == 'local' else v['prompt'].split('cria o soma.py com uma função')[-1])
    assert (v['sistema'] + v.get('prompt', '')).count('começa com gs_') == 1
    v = perguntar(monkeypatch, None, cerebro, 'cria o soma.py com uma função')
    assert 'começa com gs_' not in v['sistema'] + v.get('prompt', '')


def test_no_projeto_a_groq_leva_so_as_ferramentas_de_projeto(monkeypatch, projeto):
    def grupos(texto, **k):
        c = perguntar(monkeypatch, projeto, 'groq', texto, **k)['corpo']
        return c.grupos if c else None
    assert grupos('cria o soma.py com uma função que soma') == {'projeto', 'terminal'}
    assert grupos('adiciona validação no login') == {'projeto', 'terminal'}  # antes ia sem ferramenta nenhuma
    assert grupos('apaga o soma.py') == {'projeto', 'terminal', 'arquivos'}
    assert {'agenda', 'projeto'} <= grupos('me lembra de revisar o soma.py amanhã às 10h')
    assert not grupos('o que está escrito na minha tela?')  # os olhos pedem o corpo inteiro
    nomes = {f['function']['name'] for f in asyncio.run(perguntar(monkeypatch, projeto, 'groq', 'cria o soma.py')['corpo'].especificacoes())}
    assert {'Read', 'Write', 'Edit', corpo.MAIS} <= nomes and corpo.SOLIS + 'criar_lembrete' not in nomes


def test_a_pasta_de_dentro_conta_as_regras_dela_antes_de_escrever(projeto, monkeypatch):
    escrever(projeto, CLAUDE_md='geral', caixa__AGENTS_md='Toda função começa com cx_.')
    c = banco.nova_conversa()
    banco.guardar_projeto(c, str(projeto), 'aceitar')
    k = corpo.Corpo(c, cerebro='groq')
    k.editar = True
    entrada = {'file_path': 'caixa/troco.py', 'content': 'def troco(): ...\n'}
    disse = asyncio.run(k.rodar('Write', entrada))
    assert 'começa com cx_' in disse and not (projeto / 'caixa' / 'troco.py').exists()
    asyncio.run(k.rodar('Write', entrada))  # a segunda vale: ele já leu
    assert (projeto / 'caixa' / 'troco.py').exists()
    asyncio.run(k.rodar('Write', {**entrada, 'file_path': 'solta.py'}))
    assert (projeto / 'solta.py').exists()


def test_a_tela_diz_quais_regras_valem(projeto):
    escrever(projeto, AGENTS_md='use tabs')
    c = banco.nova_conversa()
    banco.guardar_projeto(c, str(projeto), 'pedir')
    assert TestClient(main.app).get(f'/conversas/{c}/caderno').json()['regras'] == [{'caminho': 'AGENTS.md', 'letras': 8}]
