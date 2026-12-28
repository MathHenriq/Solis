"""O caderno do projeto (solis/caderno.py), num repositório de verdade."""
import asyncio
import subprocess

import pytest
from fastapi.testclient import TestClient

from solis import agente, agentes, aprovacoes, banco, caderno, cerebros, corpo, main, olhos, roteador


def git(p, *a):
    subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *a], cwd=p, check=True, capture_output=True)


@pytest.fixture
def projeto(tmp_path):
    p = tmp_path / 'proj'
    (p / 'back').mkdir(parents=True)
    (p / 'front').mkdir()
    (p / 'back' / 'a.py').write_text('1\n')
    (p / 'front' / 'b.ts').write_text('1\n')
    git(p, 'init', '-q')
    git(p, 'add', '-A')
    git(p, 'commit', '-qm', 'x')
    caderno._visto.clear()
    return p


def conversa(p, modo='pedir'):
    c = banco.nova_conversa()
    banco.guardar_projeto(c, str(p), modo)
    return c


def test_a_foto_ve_o_que_mudou_ate_o_que_virou_commit(projeto):
    (projeto / 'front' / 'b.ts').write_text('1\nantes\n')  # já estava mudado: não é desta resposta
    antes = caderno.foto(str(projeto))
    assert caderno.mudou(antes, caderno.foto(str(projeto))) == []
    (projeto / 'novo.py').write_text('1\n2\n')
    assert caderno.mudou(antes, caderno.foto(str(projeto))) == [{'caminho': 'novo.py', 'mais': 2, 'menos': 0}]
    (projeto / 'back' / 'a.py').write_text('1\n2\n')
    git(projeto, 'add', 'back')
    git(projeto, 'commit', '-qm', 'y')
    assert [a['caminho'] for a in caderno.mudou(antes, caderno.foto(str(projeto)))] == ['back/a.py', 'novo.py']


def test_fora_do_git(tmp_path):
    (tmp_path / 'x.txt').write_text('1')
    (tmp_path / 'node_modules').mkdir()
    antes = caderno.foto(str(tmp_path))
    (tmp_path / 'node_modules' / 'z.js').write_text('1')
    (tmp_path / 'x.txt').write_text('12')
    assert [a['caminho'] for a in caderno.mudou(antes, caderno.foto(str(tmp_path)))] == ['x.txt']


def fazer(p, c, cerebro, arquivo, estado='feito', **nota):
    antes = caderno.foto(str(p))
    if nota:
        asyncio.run(caderno.anotar(nota, olhos.Contexto(conversa=c)))
    (p / arquivo).write_text(f'{cerebro} {c} {nota}\n')
    return caderno.fechar(antes, c, cerebro, estado, 'faz o login', 'Pronto, fiz o login.')


def test_a_passagem_de_bastao(projeto):
    c = conversa(projeto)
    assert 'está vazio' in caderno.nota(c, 'groq')
    assert fazer(projeto, c, 'claude', 'back/a.py', 'caiu', feito='a rota', por_que='JWT é mais simples', falta='a tela')['arquivos'] == 1
    n = caderno.nota(conversa(projeto / 'front'), 'groq')  # outra conversa, numa subpasta: o mesmo caderno
    for t in ('Claude, caiu no meio', 'faz o login', 'back/a.py (+1 −1)', 'JWT é mais simples', 'Falta: a tela', 'pegando o trabalho de Claude, que não terminou'):
        assert t in n
    assert caderno.tem_trabalho(c)
    fazer(projeto, c, 'groq', 'front/b.ts')
    assert not caderno.tem_trabalho(c)
    assert 'pegando o trabalho' not in caderno.nota(c, 'groq')


def test_o_claude_so_recebe_de_novo_o_que_nao_viu(projeto):
    c = conversa(projeto)
    fazer(projeto, c, 'groq', 'back/a.py')
    banco.guardar_sessao_claude(c, 's1')
    assert 'Groq' in caderno.nota(c, 'claude') and caderno.nota(c, 'claude') == ''
    fazer(projeto, c, 'claude', 'back/a.py')
    assert caderno.nota(c, 'claude') == ''  # o que ele mesmo fez aqui, ele sabe
    fazer(projeto, conversa(projeto), 'codex', 'novo.py')
    assert 'novo.py' in caderno.nota(c, 'claude')
    caderno.esquecer(c, 'claude')
    assert caderno.nota(c, 'claude')


def test_sem_mudanca_nao_anota_e_o_privado_nao_vaza(projeto):
    c = conversa(projeto)
    assert caderno.fechar(caderno.foto(str(projeto)), c, 'groq', 'feito', 'oi', 'oi') is None
    banco.adicionar(c, 'pessoa', 'segredo', privada=True)
    fazer(projeto, c, 'local', 'back/a.py')
    e = banco.caderno(caderno.chave(str(projeto)))[0]
    assert e['pedido'] == e['resumo'] == '' and e['arquivos']


def test_apagar_a_conversa_leva_o_que_foi_dito(projeto):
    c = conversa(projeto)
    fazer(projeto, c, 'groq', 'back/a.py', feito='a rota')
    banco.apagar_conversa(c)
    e = banco.caderno(caderno.chave(str(projeto)))[0]
    assert (e['pedido'], e['resumo'], e['conversa'], e['feito']) == ('', '', None, 'a rota')


def test_o_que_o_agente_chamado_fez_nao_conta_pra_quem_chamou(projeto):
    dele = conversa(projeto)
    antes = caderno.foto(str(projeto))
    fazer(projeto, conversa(projeto), 'gemini', 'front/b.ts')
    assert caderno.fechar(antes, dele, 'claude', 'feito', 'x', 'y') is None


def test_fora_da_parte_pede_o_cartao_mesmo_aceitando_edicoes(projeto):
    c = conversa(projeto, 'aceitar')
    banco.guardar_caderno_do_projeto(caderno.chave(str(projeto)), partes=caderno.limpar_partes(
        [{'quem': 'Claude', 'caminhos': ['back']}, {'quem': 'Nexus', 'caminhos': 'front, *.css'}, {'quem': '', 'caminhos': ['x']}]))

    async def editar(arquivo, cerebro, conv=c):
        pedidos = []

        def por(_, e):
            pedidos.append(e)
            if e[0] == 'aprovacao':
                aprovacoes.responder(e[1]['id'], False)
        d = await aprovacoes.decidir('Write', {'file_path': str(projeto / arquivo), 'content': 'x'}, por, conversa=conv,
                                     projeto=str(projeto), modo='aceitar', cerebro=cerebro)
        return d.ok, next((e[1].get('da_parte') for e in pedidos if e[0] == 'aprovacao'), None)
    assert asyncio.run(editar('back/a.py', 'claude')) == (True, None)
    assert asyncio.run(editar('back/a.py', 'groq')) == (False, {'dono': 'Claude', 'caminho': 'back/a.py'})
    assert asyncio.run(editar('LEIA.md', 'groq')) == (True, None)  # sem dono
    do_nexus = conversa(projeto, 'aceitar')
    banco.abrir_vez(agentes.achar('Nexus')['id'], do_nexus, None)
    assert asyncio.run(editar('front/b.ts', 'groq', do_nexus)) == (True, None)
    # Por um comando não dá pra barrar: aparece no fim.
    assert fazer(projeto, c, 'claude', 'front/b.ts')['fora'] == [{'caminho': 'front/b.ts', 'dono': 'Nexus'}]
    assert 'Claude (você): back' in caderno.nota(c, 'claude')


def test_as_ferramentas_so_aparecem_com_pasta(projeto):
    def nomes(c):
        return {s['function']['name'] for s in asyncio.run(corpo.Corpo(c, navegar=False, cerebro='groq').especificacoes())}
    c = conversa(projeto)
    assert 'mcp__solis__anotar_no_caderno' in nomes(c)
    assert not {'mcp__solis__anotar_no_caderno', 'mcp__solis__dividir_projeto'} & nomes(banco.nova_conversa())
    assert 'Dividido' in asyncio.run(caderno.dividir({'partes': [{'quem': 'groq', 'caminhos': ['back']}]}, olhos.Contexto(conversa=c)))
    assert 'não há caderno' in asyncio.run(caderno.anotar({'feito': 'x'}, olhos.Contexto(conversa=banco.nova_conversa())))


def test_o_agente_trabalha_na_pasta_de_quem_chamou_com_a_ia_pedida(projeto, monkeypatch):
    c, vistos = conversa(projeto, 'aceitar'), []

    async def responder(ordem, modelo, conv, *a, **k):
        vistos.append((ordem[0], banco.projeto_da_conversa(conv)))
        (projeto / 'back' / 'a.py').write_text('feito pelo agente\n')

        async def fluxo():
            yield 'Pronto.'
        return fluxo(), ordem[0]
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'gemini'])
    monkeypatch.setattr(cerebros, 'disponivel', lambda n: True)
    monkeypatch.setattr(roteador, 'responder', responder)
    asyncio.run(agentes.chamar({'agente': 'Nexus', 'pedido': 'faz', 'cerebro': 'Gemini'}, olhos.Contexto(conversa=c)))
    assert vistos[0][0] == 'gemini' and vistos[0][1]['pasta'] == str(projeto) and vistos[0][1]['modo'] == 'aceitar'
    e = banco.caderno(caderno.chave(str(projeto)))[0]
    assert (e['cerebro'], e['agente'], [a['caminho'] for a in e['arquivos']]) == ('gemini', 'Nexus', ['back/a.py'])


def test_as_rotas(projeto):
    c = conversa(projeto)
    with TestClient(main.app) as cliente:
        r = cliente.put(f'/conversas/{c}/caderno', json={'plano': '1. x', 'partes': [{'quem': 'Groq', 'caminhos': ['back']}]}).json()
        assert r['plano'] == '1. x' and r['partes'] == [{'quem': 'groq', 'caminhos': ['back'], 'papel': ''}]
        assert cliente.get(f'/conversas/{banco.nova_conversa()}/caderno').json() == {'pasta': None}
