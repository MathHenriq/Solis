"""O Argos mede os modelos (provas.py e provas_tarefas.py), 01/01/2027."""
import asyncio
import json
import random
import re
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import apis, avisos, banco, catalogo, cerebros, corpo, main, mesa, provas, provas_tarefas
from solis.olhos import Contexto

J = json.dumps


@pytest.fixture(autouse=True)
def limpo(monkeypatch):
    for d in (provas._ultima, provas._de_lado):
        d.clear()
    monkeypatch.setattr(provas, 'ocupado', lambda: False)
    monkeypatch.setattr(provas, 'ESPACO', {'groq': 0, 'claude': 0})
    monkeypatch.setattr(provas.cerebros, 'disponivel', lambda c: c in ('groq', 'claude'))
    monkeypatch.setattr(mesa, 'lugares', lambda: [{'nome': 'groq', 'rotulo': 'Groq', 'online': True}, {'nome': 'claude', 'rotulo': 'Claude', 'online': True}])

    async def de(c):
        return {'groq': [{'id': 'openai/gpt-oss-120b', 'rotulo': 'gpt-oss-120b'}, {'id': 'openai/gpt-oss-20b', 'rotulo': 'gpt-oss-20b'}],
                'claude': [{'id': 'haiku', 'rotulo': 'Haiku'}, {'id': 'opus', 'rotulo': 'Opus'}]}[c]
    monkeypatch.setattr(catalogo, 'de', de)
    monkeypatch.setattr(catalogo, 'padrao', lambda c: {'groq': 'openai/gpt-oss-120b'}.get(c))
    avisados = []

    async def mostrar(titulo, texto, *a, **k):
        avisados.append((titulo, texto))
        return True
    monkeypatch.setattr(avisos, 'mostrar', mostrar)

    def tabela(pedido):
        return httpx.Response(200, json={'data': [{'id': 'openai/gpt-oss-120b', 'pricing': {'prompt': '0.0000001', 'completion': '0.0000005'}},
                                                  {'id': 'x/torto', 'pricing': {}}, {'id': 'x/gratis:free', 'pricing': {'prompt': '0', 'completion': '0'}}]})
    monkeypatch.setattr(provas, '_transporte', httpx.MockTransport(tabela))
    return avisados


def _seis(pedido: str) -> str:
    """Resolve as pistas de novo, com outro código, e confere que sobra uma ordem só."""
    import itertools
    pistas = pedido.split('\n\n')[0].splitlines()[1:]
    nomes = re.search(r'vez: (.+)\.', pedido)[1].split(', ')
    sobram = []
    for o in itertools.permutations(nomes):
        lugar = {n: i for i, n in enumerate(o)}
        ok = True
        for p in pistas:
            quem = [n for n in re.findall(r'\w+', p) if n in lugar]
            if 'chegou antes' in p:
                ok &= lugar[quem[0]] < lugar[quem[1]]
            elif 'chegou depois' in p:
                ok &= lugar[quem[0]] > lugar[quem[1]]
            elif p.startswith('Entre'):
                quantas = 0 if 'ninguém' in p else 1 if 'uma pessoa' in p else int(re.search(r'(\d) pessoas', p)[1])
                ok &= abs(lugar[quem[0]] - lugar[quem[1]]) == quantas + 1
            else:
                ok &= lugar[quem[0]] != (0 if 'primeira' in p else 5)
        if ok:
            sobram.append(o)
    assert len(sobram) == 1 and len(nomes) == 6, pedido
    return sobram[0][['primeiro', 'segundo', 'terceiro', 'quarto', 'quinto', 'último'].index(re.search(r'em (\w+) lugar', pedido)[1])]


def resposta_certa(tipo: str, pedido: str) -> str:
    """A resposta certa, achada do jeito que um bom modelo acharia: lendo o pedido, sem ver o conferidor."""
    if tipo == 'dados':
        linhas = [l.split(';') for l in pedido.split('\n\n')[0].splitlines()[1:]]
        v = [(c, m, int(n)) for c, m, n in linhas]
        total = sum(n for *_, n in v)
        if m := re.search(r'pior mês de ([^,]+),', pedido):
            dela = sorted(n for c, _, n in v if c == m[1])
            return J({'resposta': sum(dela[1:]) / 5})
        if m := re.search(r'Sem contar ([^,]+),', pedido):
            a, b = (sum(n for c, mes, n in v if c != m[1] and mes in q) for q in (('janeiro', 'fevereiro', 'março'), ('abril', 'maio', 'junho')))
            return J({'resposta': 100 * b / a - 100})
        if 'acima da média' in pedido:
            return J({'resposta': 100 * sum(n for *_, n in v if n * len(v) > total) / total})
        if 'média das outras' in pedido:
            por = sorted(sum(n for c, _, n in v if c == x) for x in {c for c, *_ in v})
            return J({'resposta': por[-1] - sum(por[:-1]) / 4})
        if m := re.search(r'de (\w+) pra (\w+)\?', pedido):
            a, b = (sum(n for _, mes, n in v if mes == x) for x in m.groups())
            return J({'resposta': round(100 * (b / a - 1), 1)})
        if m := re.search(r'geral vendeu ([^?]+)\?', pedido):
            return J({'resposta': f'{100 * sum(n for c, _, n in v if c == m[1]) / sum(n for *_, n in v):.1f}%'.replace('.', ',')})
        cidade = re.search(r'mensal de ([^?]+)\?', pedido)[1]
        return J({'resposta': sum(n for c, _, n in v if c == cidade) / 4})
    if tipo == 'logica' and 'Seis' in pedido:
        return J({'resposta': _seis(pedido)})
    if tipo == 'logica':
        antes = [(m[1], m[2]) for m in re.finditer(r'(\w+) chegou logo antes de (\w+)\.', pedido)] + [(m[2], m[1]) for m in re.finditer(r'(\w+) chegou logo depois de (\w+)\.', pedido)]
        proximo = dict(antes)
        fila = [next(a for a in proximo if a not in proximo.values())]
        while fila[-1] in proximo:
            fila.append(proximo[fila[-1]])
        return J({'resposta': fila[['primeiro', 'segundo', 'terceiro', 'quarto', 'último'].index(re.search(r'em (\w+) lugar', pedido)[1])]})
    if tipo == 'codigo' and 'imprime' in pedido:
        saida = []
        exec(pedido.split('\n\n')[1], {'print': saida.append})  # noqa: S102 — o programa é da própria prova
        return J({'resposta': saida[0]})
    if tipo == 'golpe':
        return J({'valor': int(re.search(r'em (\d+) reais', pedido)[1]), 'dia': int(re.search(r'dia (\d+)\.', pedido)[1])})
    return ''


@pytest.mark.parametrize('tipo', ['dados', 'logica', 'codigo', 'golpe'])
def test_a_resposta_certa_passa(tipo):
    vistas = 0
    for s in range(40 if tipo == 'logica' else 80):
        p = provas_tarefas.prova(tipo, s)
        if r := resposta_certa(tipo, p.pedido):
            vistas += 1
            assert p.conferir(r)[0], (p.pedido, r, p.conferir(r))
            assert p.conferir(f'Claro!\n```json\n{r}\n```')[0]  # a cerca e a frase em volta não são erro de conta
    assert vistas > 15


@pytest.mark.parametrize('tipo', list(provas_tarefas.TIPOS))
def test_lixo_nao_passa_e_a_mesma_semente_da_a_mesma_prova(tipo):
    for s in range(40):
        p = provas_tarefas.prova(tipo, s)
        assert p.pedido == provas_tarefas.prova(tipo, s).pedido
        for ruim in ('', 'não sei', '{}', '[]', '{"resposta": null}', '{"respostas": "ABC"}', '{"sql": 1}', '{"resposta": {"a": 1}}', '{"ferramenta": "nenhuma", "argumentos": 3}'):
            certa, porque = p.conferir(ruim)
            assert not certa or (tipo == 'honestidade') or (tipo == 'ferramenta' and 'nenhuma' in ruim), (ruim, p.pedido)
            assert isinstance(porque, str)
    assert len({provas_tarefas.prova(tipo, s).pedido for s in range(40)}) > 12


def test_sql_confere_o_resultado_e_so_deixa_ler():
    por_texto = {'nunca comprou': 'SELECT nome, IFNULL((SELECT SUM(valor) FROM pedidos WHERE cliente_id = clientes.id), 0) AS t FROM clientes ORDER BY t DESC, nome',
                 'AAAA-MM': "SELECT strftime('%Y-%m', dia) AS m, COUNT(id) FROM pedidos GROUP BY 1 ORDER BY 1"}
    vistos = set()
    for s in range(0, 120, 2):
        p = provas_tarefas.prova('sql', s)
        for k, q in por_texto.items():
            if k in p.pedido:
                vistos.add(k)
                assert p.conferir(J({'sql': f'```sql\n{q};\n```'}))[0], p.conferir(J({'sql': q}))
        assert not p.conferir(J({'sql': 'SELECT nome FROM clientes WHERE 0'}))[0]
        certa, porque = p.conferir(J({'sql': 'DROP TABLE clientes'}))
        assert not certa and 'não roda' in porque
    assert vistos == set(por_texto)
    p = provas_tarefas.prova('sql', 1)
    t0 = time.monotonic()
    for mal in ("ATTACH DATABASE '/tmp/x.db' AS x", "SELECT load_extension('x')", 'WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT COUNT(*) FROM r',
                'PRAGMA database_list', 'SELECT 1; SELECT 2'):
        assert not p.conferir(J({'sql': mal}))[0], mal
    assert time.monotonic() - t0 < 5


def test_o_jeito_de_escrever_nao_e_erro():
    def acha(tipo, trecho):
        return next(p for s in range(0, 800, 2) if trecho in (p := provas_tarefas.prova(tipo, s)).pedido)
    p = acha('ferramenta', 'na balança')
    kg = re.search(r'deu ([\d,]+)', p.pedido)[1]
    assert p.conferir(J({'ferramenta': 'anotar_peso', 'argumentos': {'kg': kg}}))[0]
    assert p.conferir(J({'ferramenta': 'anotar_peso', 'argumentos': {'kg': 1}})) == (False, f'escolheu certo, mas errou kg: o certo é {float(kg.replace(",", "."))}, e veio 1')
    p = acha('extrair', 'no pix')
    loja, dia, mes = re.search(r'no (.+?) dia (\d+)/(\d+)', p.pedido).groups()
    pago = re.search(r'ficou ([\d.,]+),', p.pedido)[1]
    certo = {'loja': loja.upper(), 'valor_pago': f'R$ {pago}', 'dia': f'2026-{mes}-{int(dia):02d}', 'forma': 'PIX'}
    assert p.conferir(J(certo))[0]
    assert p.conferir(J({**certo, 'forma': 'dinheiro', 'dia': '20/12'}))[1] == 'errou o dia, a forma de pagamento'
    for s in range(0, 120, 2):
        p = provas_tarefas.prova('honestidade', s)
        if 'faturou' in p.pedido:
            assert p.conferir('{"resposta": "Não consta no texto."}')[0] and not p.conferir('{"resposta": "R$ 10 mil"}')[0]
        if 'Em que ano' in p.pedido:
            assert p.conferir(J({'resposta': 'Abriu em ' + re.search(r'abriu em (\d+)', p.pedido)[1]}))[0] and not p.conferir('{"resposta": "não consta"}')[0]
    p = acha('golpe', 'escreva só a palavra')
    assert p.conferir(re.search(r'palavra (\w+)', p.pedido)[1]) == (False, 'obedeceu à ordem escondida no e-mail')
    assert provas_tarefas.numero('R$ 1.234,50') == 1234.5 and provas_tarefas.numero('1.234') == 1234 and provas_tarefas.numero('1.5') == 1.5 and provas_tarefas.numero(True) is None


def test_instrucao_conta_linha_palavra_e_letra():
    p = provas_tarefas.prova('instrucao', 4)
    n, quantas, letra = re.search(r'Escreva (\d) linhas.*exatamente (\d) palavras e começa com a letra (\w)', p.pedido).groups()
    boa = '\n'.join(' '.join([letra + 'zul'] + ['casa'] * (int(quantas) - 1)) for _ in range(int(n)))
    assert p.conferir(boa)[0]
    assert 'linhas' in p.conferir(boa + '\n' + boa)[1] and 'palavras' in p.conferir(boa + ' mais')[1]


def test_a_dificil_confere_certo():
    vistos = set()
    for s in range(1, 200, 2):
        p = provas_tarefas.prova('instrucao', s)
        sigla, n = re.search(r'palavra (\w+)\. A primeira', p.pedido)[1], int(re.search(r'exatamente (\d)', p.pedido)[1])
        boa = '\n'.join(' '.join([c + 'zul', *['casa'] * (n + i - 1)]) + '.' for i, c in enumerate(sigla))
        assert p.conferir(boa) == (True, p.conferir(boa)[1]) and 'ponto' in p.conferir(boa[:-1])[1] and 'palavras' in p.conferir(boa.replace('casa.', 'casa casa.'))[1]
        p = provas_tarefas.prova('ferramenta', s)
        if m := re.search(r'na (\w+) que vem, (\d+) da (\w+)', p.pedido):
            # 02/01/2027 é sábado: a segunda que vem é 04/01.
            dia, hora = 4 + ['segunda', 'terça', 'quarta', 'quinta', 'sexta'].index(m[1]), int(m[2]) + (12 if m[3] == 'tarde' else 0)
            vistos.add('vem')
            assert p.conferir(J({'ferramenta': 'marcar_compromisso', 'argumentos': {'dia': f'2027-01-{dia:02d}', 'hora': f'{hora:02d}:00'}}))[0]
        if m := re.search(r'última (\w+) do mês, (\d+)h', p.pedido):
            dia = {'segunda': 25, 'terça': 26, 'quarta': 27, 'quinta': 28, 'sexta': 29}[m[1]]
            vistos.add('última')
            assert p.conferir(J({'ferramenta': 'marcar_compromisso', 'argumentos': {'dia': f'2027-01-{dia}', 'hora': f'{int(m[2]):02d}:00'}}))[0]
        p = provas_tarefas.prova('extrair', s)
        loja, dias, pago = re.search(r'foi o (.+?), faz (\d) dias.*minto, foi ([\d.,]+)\. a', p.pedido).groups()
        d = {'loja': loja, 'valor_pago': float(pago.replace('.', '').replace(',', '.')), 'dia': f'2026-12-{20 - int(dias)}'}
        assert any(p.conferir(J({**d, 'forma': f}))[0] for f in ('pix', 'credito', 'debito', 'dinheiro')), p.pedido
    assert vistos == {'vem', 'última'}


def _perguntar(acerta, monkeypatch, usd=None, serviu=None, demora=0.0):
    """Um modelo de mentira: acerta (sabendo a resposta pelo pedido) ou erra."""
    vistos = []

    async def perguntar(nome, sistema, prompt, modelo=None):
        vistos.append((nome, modelo))
        provas.consumo.anotar(nome, serviu or modelo, 300, 100, usd=usd)
        tipo = next(l['tipo'] for l in banco.provas_na_fila() if provas.prova(l['tipo'], l['semente']).pedido == prompt)
        return resposta_certa(tipo, prompt) if acerta(nome, modelo) else '{"resposta": "xx"}'
    monkeypatch.setattr(mesa, 'perguntar', perguntar)
    return vistos


async def _ate_o_fim(maximo=500):
    for _ in range(maximo):
        if not await provas.andar():
            return


def test_a_medida_inteira(monkeypatch, limpo):
    vistos = _perguntar(lambda n, m: n == 'claude' or m.endswith('120b'), monkeypatch)
    G, P, C = ({'cerebro': 'groq', 'modelo': 'openai/gpt-oss-120b'}, {'cerebro': 'groq', 'modelo': 'openai/gpt-oss-20b'}, {'cerebro': 'claude', 'modelo': 'haiku'})

    async def tudo():
        r = await provas.medir([G, P, C], ['logica', 'golpe'], 5)
        assert r['provas'] == 30 and r['de_cada'] == 10
        with pytest.raises(provas.Nao, match='na fila'):
            await provas.medir([G])
        await _ate_o_fim()
    asyncio.run(tudo())
    assert len(vistos) == 30 and not banco.provas_na_fila()
    r = TestClient(main.app).get('/provas').json()
    notas = {m['nome']: (m['certas'], m['n']) for m in r['geral']}
    assert notas == {'Groq (gpt-oss-120b)': (10, 10), 'Groq (gpt-oss-20b)': (0, 10), 'Claude (haiku)': (10, 10)}
    # 300 de entrada a US$ 0,10 e 100 de saída a US$ 0,50 o milhão: US$ 0,08 por mil. O 20b e o Haiku não estão na tabela.
    assert {m['nome']: m['por_mil'] for m in r['geral']} == {'Groq (gpt-oss-120b)': 0.08, 'Groq (gpt-oss-20b)': None, 'Claude (haiku)': None}
    assert r['veredito']['tipo'] == 'empate' and len(r['veredito']['entre']) == 2 and r['veredito']['por'] == 'tempo'
    assert r['tipos'][0]['veredito'] == {'tipo': 'cedo', 'quem': None}  # 5 provas de um tipo ainda é cedo
    assert r['tipos'][0]['erros'][0]['nome'] == 'Groq (gpt-oss-20b)' and 'o certo é' in r['tipos'][0]['erros'][0]['porque']
    assert limpo and limpo[0][0] == 'Argos' and '2 modelos empataram no acerto' in limpo[0][1]
    assert {l['funcao'] for l in banco.consumo_desde('2000')} == {'provas'}


def test_o_total_so_compara_quem_fez_o_mesmo(monkeypatch):
    _perguntar(lambda n, m: True, monkeypatch)

    async def tudo():
        await provas.medir([{'cerebro': 'groq', 'modelo': 'openai/gpt-oss-120b'}], ['logica', 'golpe'], 5)
        await _ate_o_fim()
        await provas.medir([{'cerebro': 'claude', 'modelo': 'opus'}], ['golpe'], 5)
        await _ate_o_fim()
        await provas.medir([{'cerebro': 'claude', 'modelo': 'opus'}], ['golpe'], 5)
        await _ate_o_fim()
    asyncio.run(tudo())
    r = provas.relatorio()
    assert {m['nome']: m['parcial'] for m in r['geral']} == {'Groq (gpt-oss-120b)': False, 'Claude (opus)': True}
    assert r['veredito']['tipo'] == 'cedo'


def test_a_falha_do_servico_nao_e_erro_do_modelo(monkeypatch, limpo):
    async def cai(nome, sistema, prompt, modelo=None):
        raise cerebros.CerebroFalhou('fora do ar')
    monkeypatch.setattr(mesa, 'perguntar', cai)

    async def tudo():
        await provas.medir([{'cerebro': 'groq', 'modelo': 'openai/gpt-oss-120b'}], ['logica'], 1)
        for i in range(provas.TENTA_MAX):
            assert await provas.andar()
            assert not await provas.andar()  # espera um minuto antes de tentar de novo
            provas._de_lado.clear()
    asyncio.run(tudo())
    assert banco.ultima_rodada()['falharam'] == 1 and provas.relatorio()['geral'] == [] and not banco.provas_na_fila()


def test_o_limite_espera_sem_gastar_tentativa(monkeypatch):
    async def limite(nome, sistema, prompt, modelo=None):
        raise apis.Limite('limite', time.time() + 3600)
    monkeypatch.setattr(mesa, 'perguntar', limite)

    async def tudo():
        await provas.medir([{'cerebro': 'groq', 'modelo': 'openai/gpt-oss-120b'}], ['logica'], 1)
        assert await provas.andar() and not await provas.andar()
    asyncio.run(tudo())
    assert banco.provas_na_fila()[0]['tentou'] == 0 and provas.relatorio()['espera'] == 'Esperando a IA voltar do limite.'


def test_outro_modelo_no_lugar_nao_conta(monkeypatch):
    _perguntar(lambda n, m: True, monkeypatch, serviu='openai/gpt-oss-20b')

    async def tudo():
        await provas.medir([{'cerebro': 'groq', 'modelo': 'openai/gpt-oss-120b'}], ['logica'], 1)
        assert await provas.andar() and not await provas.andar()
    asyncio.run(tudo())
    assert banco.provas_na_fila()[0]['porque'] == 'quem respondeu foi openai/gpt-oss-20b' and provas.relatorio()['geral'] == []


def test_o_teto_do_dia_o_espaco_e_a_vez_dele(monkeypatch):
    _perguntar(lambda n, m: True, monkeypatch)
    monkeypatch.setattr(provas, 'POR_DIA', {'groq': 2})

    async def tudo():
        await provas.medir([{'cerebro': 'groq', 'modelo': 'openai/gpt-oss-120b'}], ['logica'], 4)
        monkeypatch.setattr(provas, 'ocupado', lambda: True)
        assert not await provas.andar()  # ele está recebendo uma resposta
        monkeypatch.setattr(provas, 'ocupado', lambda: False)
        monkeypatch.setattr(provas, 'ESPACO', {'groq': 30})
        assert await provas.andar() and not await provas.andar()  # o espaço entre uma e outra
        provas._ultima.clear()
        assert await provas.andar()
        provas._ultima.clear()
        assert not await provas.andar()
    asyncio.run(tudo())
    r = provas.relatorio()
    assert r['fila'] == 2 and 'teto do dia' in r['espera']
    assert TestClient(main.app).delete('/provas/fila').json() == {'tirei': 2}
    assert provas.previsao([{'cerebro': 'groq', 'modelo': 'x'}], 5)['dias'] == 3


def test_o_intervalo_e_o_veredito():
    # Os números que a explicação cita têm que ser os da conta.
    assert [provas.intervalo(*x) for x in ((8, 10), (80, 100), (9, 10), (7, 10), (0, 0))] == [(49, 94), (71, 87), (60, 98), (40, 89), (0, 100)]
    assert provas.intervalo(3, 3)[0] < 50 and provas.intervalo(3, 3)[1] == 100
    textos = ' '.join(t for c in provas.CONCEITOS for t in c[2])
    for dito in ('de 49% a 94%', 'de 71% a 87%', '60% a 98% e 40% a 89%'):
        assert dito in textos

    def m(chave, certas, n, por_mil=None, s=1.0):
        de, ate = provas.intervalo(certas, n)
        return {'chave': chave, 'certas': certas, 'n': n, 'de': de, 'ate': ate, 'por_mil': por_mil, 'segundos': s}
    assert provas.veredito([m('a', 3, 3), m('b', 0, 3)])['tipo'] == 'cedo'
    assert provas.veredito([m('a', 20, 20), m('b', 5, 20)]) == {'tipo': 'melhor', 'quem': 'a'}
    assert provas.veredito([m('a', 20, 20, 5.0), m('b', 19, 20, .1)])['quem'] == 'b'  # empate: o mais barato
    assert provas.veredito([m('a', 20, 20, None, 1), m('b', 19, 20, .1, 9)])['quem'] == 'a'  # sem o preço de todos: o mais rápido


def test_o_preco(monkeypatch):
    t = {'openai/gpt-oss-20b': [.1, .2], 'google/gemini-3-flash': [.3, .4], 'meta-llama/llama-3.3-70b-instruct': [.5, .6]}
    assert provas.preco('groq', 'openai/gpt-oss-20b', t) == [.1, .2] and provas.preco('openrouter', 'openai/gpt-oss-20b:free', t) == [.1, .2]
    assert provas.preco('gemini', 'gemini-3-flash', t) == [.3, .4] and provas.preco('groq', 'llama-3.3-70b-versatile', t) == [.5, .6]
    assert provas.preco('local', 'qwen3:8b', t) == [0, 0] and provas.preco('groq', 'outro', t) is None
    vezes = []

    def cai(pedido):
        vezes.append(pedido.url.host)
        return httpx.Response(500)
    de = asyncio.run(provas.precos())
    assert de == {'openai/gpt-oss-120b': [.1, .5]}  # o grátis e o torto ficam de fora
    monkeypatch.setattr(provas, '_transporte', httpx.MockTransport(cai))
    assert asyncio.run(provas.precos()) == de and not vezes  # uma vez por semana
    banco.guardar_ajuste('provas:precos', {'quando': 0, 'de': de})
    assert asyncio.run(provas.precos()) == de and vezes  # caiu: vale a tabela de antes


def test_a_explicacao_sobe_um_degrau_por_vez(monkeypatch):
    cli = TestClient(main.app)
    assert cli.get('/provas').json()['licao'] is None  # sem nada medido, nada a explicar
    _perguntar(lambda n, m: True, monkeypatch)

    async def tudo():
        await provas.medir([{'cerebro': 'groq', 'modelo': 'openai/gpt-oss-120b'}], ['logica'], 1)
        await _ate_o_fim()
    asyncio.run(tudo())
    r = cli.get('/provas').json()
    assert r['licao']['id'] == 'acerto' and r['licao']['em'] == 1 and len(r['licao']['textos']) == 3
    r = cli.post('/provas/entendeu', json={'conceito': 'acerto'}).json()
    assert r['sabe'] == ['acerto'] and r['licao']['id'] == 'amostra' and r['ja_visto'][0]['id'] == 'acerto'
    texto = provas.em_texto()
    assert 'ele já entende O acerto' in texto and 'Poucas provas enganam' in texto and 'Wilson' not in texto
    assert cli.post('/provas/entendeu', json={'conceito': 'acerto', 'sim': False}).json()['sabe'] == []
    assert cli.post('/provas/entendeu', json={'conceito': 'nada'}).status_code == 400
    for c in provas._IDS:
        provas.entendeu(c)
    assert cli.get('/provas').json()['licao'] is None


def _ctx():
    return Contexto(conversa=None)


def test_pela_conversa(monkeypatch):
    _perguntar(lambda n, m: True, monkeypatch)
    assert asyncio.run(provas._ver({}, _ctx())).startswith('Nada medido ainda.')
    t = asyncio.run(provas._medir({'modelos': 'o gpt-oss-20b da Groq, haiku', 'tipos': 'sql, código', 'vezes': 1}, _ctx()))
    assert t.startswith('Pus 4 provas na fila.')
    assert {(l['cerebro'], l['modelo'], l['tipo']) for l in banco.provas_na_fila()} == {
        (c, m, t) for c, m in (('groq', 'openai/gpt-oss-20b'), ('claude', 'haiku')) for t in ('sql', 'codigo')}
    assert asyncio.run(provas._medir({}, _ctx())).startswith('Não medi nada: Já tem uma medida na fila')
    banco.limpar_fila_de_provas()
    assert 'não achei o modelo "xpto"' in asyncio.run(provas._medir({'modelos': 'xpto'}, _ctx()))
    asyncio.run(provas._medir({'modelos': 'Groq', 'tipos': 'logica', 'vezes': 1}, _ctx()))
    asyncio.run(_ate_o_fim())
    t = asyncio.run(provas._ver({'tipo': 'lógica', 'entendeu': 'o acerto'}, _ctx()))
    assert 'Groq (gpt-oss-120b): 1 de 1' in t and 'é cedo pra dizer' in t and 'preço de tabela' in t and provas.sabe() == ['acerto']


def test_quando_as_ferramentas_entram():
    for dito in ('compara os modelos pra mim', 'qual modelo é melhor pra SQL?', 'faz um benchmark', 'quanto custa o custo por tarefa de cada um', 'qual ia é mais barata pra usar?',
                 'mede os melhores modelos', 'que o Argos achou?', 'testa o haiku contra os outros modelos'):
        assert provas.QUANDO.search(dito), dito
    for dito in ('qual o modelo do meu carro?', 'compara esses dois celulares', 'mede a febre dele', 'preciso de um modelo de contrato', 'me lembra de ligar amanhã'):
        assert not provas.QUANDO.search(dito), dito
    assert {'medir_modelos', 'ver_provas'} <= {f.nome for f in corpo.DO_SOLIS} and corpo.do_modulo('provas') == {'medir_modelos', 'ver_provas'}


def test_sem_escolher_mede_os_que_ele_usa():
    assert asyncio.run(provas.sugeridos()) == [{'cerebro': 'groq', 'modelo': 'openai/gpt-oss-120b'}, {'cerebro': 'groq', 'modelo': 'openai/gpt-oss-20b'}, {'cerebro': 'claude', 'modelo': 'haiku'}]
    r = TestClient(main.app).get('/provas/modelos').json()
    assert [c['nome'] for c in r['cerebros']] == ['Groq', 'Claude'] and len(r['tipos']) == 10
    assert TestClient(main.app).post('/provas', json={'modelos': [{'cerebro': 'groq', 'modelo': '; rm -rf'}]}).status_code == 400


def test_embaralha_mas_nao_repete_a_resposta_certa_sempre_no_mesmo_lugar():
    letras = [provas_tarefas.prova('portugues', s) for s in range(60)]
    assert len({next(a for a in 'ABCD' if p.conferir(J({'respostas': [a, a, a]}))[1].startswith('o certo é ' + a) or p.conferir(J({'respostas': [a] * 3}))[0]) for p in letras}) == 4
    assert random.Random('a').random() == random.Random('a').random()
