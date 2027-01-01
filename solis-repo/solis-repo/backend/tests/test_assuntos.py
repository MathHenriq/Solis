"""O assunto do pedido, as ferramentas que vão com ele e a trava contra a confirmação falsa (assuntos.py, 31/12/2026)."""
import asyncio
import datetime as dt
import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import agentes, apis, assuntos, banco, cerebros, corpo, main, memoria, ollama, psia, rapidas, roteador
from test_apis import Gravador, _groq_com_reservas, coletar, com_chave, resposta_sse, servico

AGORA = dt.datetime(2026, 12, 31, 14, 0)


@pytest.mark.parametrize('frase, quais', [
    ('treino toda terça e quinta às 19h', {'agenda'}),
    ('cancela o treino do dia 7', {'agenda'}),
    ('o que eu tenho marcado pra semana que vem?', {'agenda'}),
    ('me lembra de pagar a luz dia 5', {'agenda'}),
    ('todo dia às 8h me manda um resumo das notícias de IA', {'horario'}),
    ('quanto tá o dólar?', {'hoje'}),
    ('comi 2 ovos e um pão', {'treino'}),
    ('fiz supino com 40 quilos, 4 séries de 10', {'treino'}),
    ('Eva, monta um plano pra eu aprender SQL', {'planos'}),
    ('cria um agente que revisa textos', {'agentes'}),
    ('cria uma ferramenta que converte quilo em libra', {'oficina'}),
    ('Ed, seja menos grosseiro comigo', {'personalidades'}),
    ('quantos dias faltam pro dia 15 de março?', {'datas'}),
])
def test_o_assunto_do_pedido(frase, quais):
    assert assuntos.do_pedido(frase) == quais


@pytest.mark.parametrize('frase', [
    'quem descobriu o Brasil?', 'me explica regressão linear', 'escreve um email pro cliente', 'como cancelar uma assinatura da netflix?',
    'quero marcar minha posição nesse debate', 'oi', 'anota que eu gosto de café', 'cria uma ferramenta em python que soma',
])
def test_conversa_nao_tem_assunto(frase):
    assert assuntos.do_pedido(frase) == set()


def _corpo(frase, **mais):
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', frase)
    k = corpo.Corpo(c, cerebro='groq', navegar=False)
    k.grupos = assuntos.do_pedido(frase)
    return k


def _nomes(specs):
    return {s['function']['name'].removeprefix(corpo.SOLIS) for s in specs}


def test_so_as_ferramentas_do_assunto_vao_no_pedido():
    k = _corpo('treino toda terça e quinta às 19h')
    specs = asyncio.run(k.especificacoes())
    assert {'marcar_compromisso', 'desmarcar_compromisso', 'criar_lembrete', 'ver_agenda'} <= _nomes(specs)
    assert not {'guardar_ficha', 'lancar', 'Write', 'criar_peca'} & _nomes(specs)
    inteiro = corpo.Corpo(k.conversa, cerebro='groq', navegar=False)
    assert len(json.dumps(specs)) < len(json.dumps(asyncio.run(inteiro.especificacoes()))) / 3


def test_o_cerebro_abre_outro_assunto_quando_precisa():
    k = _corpo('me lembra de pagar a luz dia 5')
    asyncio.run(k.especificacoes())
    assert 'Pronto' in asyncio.run(k.rodar(corpo.MAIS, {'assunto': 'dinheiro'})) and k.kit_mudou
    assert {'lancar', 'criar_lembrete'} <= _nomes(asyncio.run(k.especificacoes()))
    assert 'não existe aqui' in asyncio.run(k.rodar(corpo.MAIS, {'assunto': 'foguete'}))


def test_todo_assunto_aponta_pra_ferramenta_que_existe():
    existem = {f.nome for f in corpo.DO_SOLIS}
    for a in assuntos.ditos():
        assert assuntos.nomes({a}) <= existem, a
    assert (assuntos.GUARDAM | assuntos.DA_AGENDA | assuntos.SO_DADO) <= existem


def test_a_resposta_a_uma_pergunta_do_solis_segue_no_assunto():
    c = banco.nova_conversa()
    def hist(*falas):
        return [{'papel': p, 'texto': t} for p, t in falas]
    eva = hist(('pessoa', 'Eva, monta um plano pra eu aprender SQL'), ('solis', 'Pra quê você quer SQL?'),
               ('pessoa', 'é pra trabalhar com dados, tenho 1 hora por dia de segunda a sexta. pode montar e guardar'))
    assert 'planos' in roteador._assuntos(eva[-1]['texto'], c, eva)
    curta = hist(('pessoa', 'marca treino terça às 19h'), ('solis', 'Marcado.'), ('pessoa', 'e na quinta também'))
    assert 'agenda' in roteador._assuntos(curta[-1]['texto'], c, curta)
    longa = hist(('pessoa', 'marca treino terça às 19h'), ('solis', 'Marcado.'),
                 ('pessoa', 'agora me explica com calma a diferença entre média, mediana e moda, com um exemplo de cada'))
    assert roteador._assuntos(longa[-1]['texto'], c, longa) == set()


# — A trava ——————————————————————————————————————————————————————————————————————————————————

@pytest.mark.parametrize('pedido, resposta, mentiu', [
    ('treino toda terça às 19h', '✅ Lembrete anotado: treino toda terça.', True),
    ('cancela o treino do dia 7', 'Treino do dia 7 foi cancelado.', True),
    ('me lembra de pagar a luz dia 5', 'Pode deixar, te aviso no dia 5.', True),
    ('me lembra de pagar a luz dia 5', 'Não foi anotado: faltou a hora.', False),
    ('treino toda terça às 19h', 'Qual academia?', False),
    ('o que eu tenho na agenda amanhã?', 'O dentista está marcado pras 14h.', False),
    ('me explica média móvel', 'A janela é marcada pelo período.', False),
])
def test_prometeu(pedido, resposta, mentiu):
    assert assuntos.prometeu(pedido, resposta) is mentiu


def _conversar(monkeypatch, texto, resposta, ferramenta=None, aprende=None):
    async def abrir(nome, sistema, prompt, etapas, **k):
        if ferramenta:
            etapas.marcar('ferramenta', ferramenta=corpo.SOLIS + ferramenta, ok=True, alvo='', id='x')

        async def fala():
            yield resposta
        return fala()

    async def extrair(*a, **k):
        return aprende or {'memorias': [], 'tarefas': [], 'compromissos': []}
    monkeypatch.setattr(cerebros, 'abrir', abrir)
    monkeypatch.setattr(roteador, 'escolher', lambda t, voz=False: (t, ['groq'], False))
    monkeypatch.setattr(memoria, 'extrair', extrair)
    c = TestClient(main.app)
    conversa = c.post('/conversas').json()['id']
    r = c.post(f'/conversas/{conversa}/mensagens', json={'texto': texto})
    linhas = [json.loads(l) for l in r.text.splitlines() if l]
    return ''.join(l.get('texto', '') for l in linhas), banco.mensagens(conversa)[-1]['texto'], linhas


def test_o_solis_corrige_a_confirmacao_falsa(monkeypatch):
    dita, guardada, linhas = _conversar(monkeypatch, 'treino toda terça até junho às 19h', 'Lembrete anotado!')
    assert 'isso não ficou anotado' in dita and guardada == dita
    assert any(l.get('etapa') == 'correcao' for l in linhas)


def test_a_confirmacao_verdadeira_fica_como_esta(monkeypatch):
    dita, guardada, _ = _conversar(monkeypatch, 'treino toda terça até junho às 19h', 'Marcado!', ferramenta='marcar_compromisso')
    assert dita == guardada == 'Marcado!'


def test_quem_ja_mexeu_na_agenda_nao_anota_de_novo(monkeypatch):
    """"Cancela o treino do dia 7": o aprendizado lia um treino no dia 7, e o que saiu voltava."""
    _conversar(monkeypatch, 'tira o treino do dia 7', 'Cancelado.', ferramenta='desmarcar_compromisso',
               aprende={'memorias': [], 'tarefas': [], 'compromissos': [{'titulo': 'Treino', 'dia': '2027-01-07', 'hora': '19:00', 'duracao': 0, 'onde': ''}]})
    assert banco.compromissos('2027-01-07', '2027-01-07') == []


def test_pedido_que_e_so_numero_nao_gasta_um_aprendizado():
    assert assuntos.so_dado('comi 2 ovos e um pão', {'anotar_comida'})
    assert not assuntos.so_dado('comi 2 ovos, sou alérgico a camarão', {'anotar_comida'})
    assert not assuntos.so_dado('me lembra do aniversário da minha mãe dia 5', {'criar_lembrete'})
    assert not assuntos.so_dado('oi', set())


@pytest.mark.parametrize('frase, so', [
    ('cria uma ferramenta que converte quilo em libra', True), ('Atlas, compara DuckDB e SQLite pra análise de dados', True),
    ('traduz isso pro inglês: good morning', True), ('Solis, abre o Spotify', True),
    ('monta um plano pra eu correr 10 km', False), ('faz um resumo do meu projeto de vendas', False), ('gosto de café', False),
    ('escreve um e-mail pra Ana. Ela é da equipe de dados.', False), ('lembra que a senha do prédio mudou', False),
    ('cria o arquivo soma.py com uma função que soma dois números', True), ('cria o soma.py. Eu gosto de comentário curto', False),
    ('anota: comprar pão', False), ('sempre que eu pedir um relatório, começa pela conclusão', False), ('Solis, treino toda terça', False),
])
def test_ordem_pro_solis_nao_vira_memoria(frase, so):
    assert memoria.so_ordem(frase) is so


# — Dois pedidos na mesma frase ————————————————————————————————————————————————————————————————

@pytest.mark.parametrize('frase, tipos', [
    ('gastei 50 no mercado e me lembra de pagar a luz amanhã às 10h', ['lancamento', 'lembrete']),
    ('paguei 120 de luz e gastei 30 de uber', ['lancamento', 'lancamento']),
    ('pesei 82 e gastei 30 de uber', ['peso', 'lancamento']),
    ('me lembra de pagar a luz amanhã às 10h e marca dentista sexta às 15h', ['lembrete', 'agenda']),
])
def test_dois_pedidos_que_o_codigo_resolve(frase, tipos):
    assert [r['tipo'] for r in rapidas.responder(frase, AGORA)['varios']] == tipos


@pytest.mark.parametrize('frase', [
    'marca dentista sexta às 15h e me lembra de levar o exame',
    'me lembra de pagar a luz amanhã às 10h e marca dentista semana que vem',
])
def test_com_um_que_e_do_modelo_vai_a_frase_inteira(frase):
    assert rapidas.responder(frase, AGORA) is None


@pytest.mark.parametrize('frase', [
    'comprei pão e paguei 12,90 no cartão', 'gastei 25 e 50 no almoço', 'me avisa às 15h pra ligar pro João e pra Maria',
    'me lembra de comprar pão e leite às 18h',
])
def test_um_pedido_so_continua_um(frase):
    r = rapidas.responder(frase, AGORA)
    assert r and 'varios' not in r


def test_os_dois_pedidos_ficam_guardados():
    c = TestClient(main.app)
    conversa = c.post('/conversas').json()['id']
    r = c.post(f'/conversas/{conversa}/mensagens', json={'texto': 'gastei 50 no mercado e me lembra de ligar pra Ana amanhã às 10h'})
    assert 'R$ 50,00' in r.text and 'Te aviso amanhã às 10h' in r.text
    assert [t['texto'] for t in banco.tarefas_abertas(5)] == ['Ligar pra Ana']


# — Desmarcar ————————————————————————————————————————————————————————————————————————————————

@pytest.mark.parametrize('dito, achados', [
    ('Treino toda terça e quinta', ['Treino']), ('treino das 19h', ['Treino']), ('Reunião com a Bia', ['Reunião com Bia']),
    ('reunião', ['Reunião com Bia', 'Reunião com o orientador']), ('dentista', []),
    ('o compromisso de amanhã', ['Treino', 'Reunião com Bia', 'Reunião com o orientador']),
])
def test_acha_o_compromisso_pelo_jeito_de_falar(dito, achados):
    itens = [{'titulo': t} for t in ('Treino', 'Reunião com Bia', 'Reunião com o orientador')]
    assert [c['titulo'] for c in corpo._os_que_batem(dito, itens)] == achados


# — O limite do minuto ———————————————————————————————————————————————————————————————————————————

def test_pedido_grande_demais_nao_poe_o_servico_de_castigo():
    """31/12/2026: dois modelos no limite do minuto, o terceiro disse 413, e a Groq inteira ficou 30 min de lado."""
    _groq_com_reservas()

    def rota(req):
        if json.loads(req.content)['model'] == 'openai/gpt-oss-120b':
            return httpx.Response(413, text='{"error":{"message":"Request too large for model"}}')
        return httpx.Response(429, text='tokens per minute (TPM)', headers={'retry-after': '20'})
    with pytest.raises(cerebros.CerebroFalhou):
        coletar(apis.responder('groq', 'sis', 'monta uma ficha', Gravador(), servico(rota)))
    assert cerebros.pausa('groq')['ate'] - time.time() <= 60


def test_pagina_grande_demais_no_meio_da_tarefa_e_cortada_e_a_resposta_sai(monkeypatch):
    """O Atlas leu uma página e o pedido passou dos 8.000 tokens da Groq grátis: caía o agente inteiro (31/12/2026)."""
    com_chave()
    tamanhos = []

    def rota(req):
        lido = [m['content'] for m in json.loads(req.content)['messages'] if m['role'] == 'tool']
        if not lido:
            return resposta_sse({'choices': [{'delta': {'tool_calls': [{'index': 0, 'id': 'a', 'function': {
                'name': corpo.WEBFETCH, 'arguments': '{"url": "https://exemplo.org"}'}}]}}]})
        tamanhos.append(len(lido[0]))
        if len(lido[0]) > 8000:
            return httpx.Response(413, text='{"error":{"message":"Request too large for model on tokens per minute (TPM): Limit 8000, Requested 8400, please reduce"}}')
        return resposta_sse({'choices': [{'delta': {'content': 'O DuckDB é colunar.'}}]})

    async def ler(*a, **k):
        return 'https://exemplo.org', 'Exemplo', 'palavra ' * 1250
    monkeypatch.setattr('solis.web.ler', ler)
    k = _corpo('Atlas, compara DuckDB e SQLite')
    k.grupos, k.etapas = {'internet'}, Gravador()
    assert ''.join(coletar(apis.responder('groq', 'sis', 'x', k.etapas, servico(rota), corpo=k))) == 'O DuckDB é colunar.'
    assert tamanhos[0] > 8000 > tamanhos[-1] > 2000 and any(e == 'encurtado' for e, _ in k.etapas.lista)


def test_no_meio_espera_o_primeiro_modelo_que_volta(monkeypatch):
    """O último a recusar estava sem a cota do dia, e o Solis parava no meio com outro livre em 1 s (31/12/2026)."""
    _groq_com_reservas()
    pedidos = []

    def rota(req):
        d = json.loads(req.content)
        agiu = any(m['role'] == 'tool' for m in d['messages'])
        pedidos.append(d['model'])
        if not agiu:
            return resposta_sse({'choices': [{'delta': {'tool_calls': [{'index': 0, 'id': 'a', 'function': {
                'name': corpo.WEBFETCH, 'arguments': '{"url": "https://exemplo.org"}'}}]}}]})
        if d['model'] != pedidos[0]:
            return httpx.Response(429, text='requests per day (RPD)', headers={'retry-after': '3000'})
        if pedidos.count(d['model']) == 2:
            return httpx.Response(429, text='tokens per minute (TPM)', headers={'retry-after': '1'})
        return resposta_sse({'choices': [{'delta': {'content': 'Pronto.'}}]})

    async def ler(*a, **k):
        return 'https://exemplo.org', 'Exemplo', 'curto'
    monkeypatch.setattr('solis.web.ler', ler)
    k = _corpo('Atlas, lê isso')
    k.grupos, k.etapas = {'internet'}, Gravador()
    assert ''.join(coletar(apis.responder('groq', 'sis', 'x', k.etapas, servico(rota), corpo=k))) == 'Pronto.'
    assert pedidos[-1] == pedidos[0] and len(set(pedidos)) == 3 and [e for e, _ in k.etapas.lista if e == 'esperando'] == ['esperando']


def test_recusado_pelo_tamanho_no_meio_espera_o_modelo_em_que_cabe(monkeypatch):
    """01/01/2027, o Raio-X: o último modelo recusou o tamanho, e a tarefa parava com outro livre em 3 s."""
    _groq_com_reservas()
    pedidos = []

    def rota(req):
        d = json.loads(req.content)
        agiu = any(m['role'] == 'tool' for m in d['messages'])
        pedidos.append(d['model'])
        if not agiu:
            return resposta_sse({'choices': [{'delta': {'tool_calls': [{'index': 0, 'id': 'a', 'function': {
                'name': corpo.WEBFETCH, 'arguments': '{"url": "https://exemplo.org"}'}}]}}]})
        if d['model'] != pedidos[0]:
            return httpx.Response(413, text='Request too large for model `q` on tokens per minute (TPM): Limit 8000, Requested 9000, please reduce')
        if pedidos.count(d['model']) == 2:
            return httpx.Response(429, text='tokens per minute (TPM)', headers={'retry-after': '1'})
        return resposta_sse({'choices': [{'delta': {'content': 'Pronto.'}}]})

    async def ler(*a, **k):
        return 'https://exemplo.org', 'Exemplo', 'curto'
    monkeypatch.setattr('solis.web.ler', ler)
    k = _corpo('Atlas, lê isso')
    k.grupos, k.etapas = {'internet'}, Gravador()
    assert ''.join(coletar(apis.responder('groq', 'sis', 'x', k.etapas, servico(rota), corpo=k))) == 'Pronto.'
    assert len(set(pedidos)) == 3 and [e for e, _ in k.etapas.lista if e == 'esperando'] == ['esperando']


def test_resposta_comprida_demais_pro_minuto_sai_em_partes(monkeypatch):
    """31/12/2026, o qwen3.8-27b: 1.000 tokens de resposta por minuto, recusados antes de começar e sem hora pra voltar. Três
    esperas iguais não resolviam; com um teto, passa, e o que faltou vem no pedido seguinte."""
    _groq_com_reservas()
    pedidos, esperas = [], []

    def rota(req):
        d = json.loads(req.content)
        pedidos.append(d)
        if 'max_tokens' not in d:
            return httpx.Response(429, json={'error': {'message': 'Request too large for model `q` in organization `org_x` service tier `on_demand` on output '
                                                       'tokens per minute (OTPM): Limit 1000, Requested 1128. The request\'s expected output tokens exceed...'}})
        if len(pedidos) == 3:
            return httpx.Response(429, text='tokens per minute (OTPM): Please try again in 20s.', headers={'retry-after': '20'})
        fim = len(pedidos) > 3
        return resposta_sse({'choices': [{'delta': {'content': 'fim.' if fim else 'começo e '}, 'finish_reason': 'stop' if fim else 'length'}]})

    async def dormir(s):
        esperas.append(round(s))
    monkeypatch.setattr(apis.asyncio, 'sleep', dormir)
    assert ''.join(coletar(apis.responder('groq', 'sis', 'escreve um programa', Gravador(), servico(rota)))) == 'começo e fim.'
    assert [d.get('max_tokens') for d in pedidos] == [None, 950, 950, 950] and esperas == [20] and len({d['model'] for d in pedidos}) == 1
    assert pedidos[-1]['messages'][-2:] == [{'role': 'assistant', 'content': 'começo e '}, {'role': 'user', 'content': apis.CONTINUA}]


def test_bloco_de_codigo_continuado_termina_fechado():
    """31/12/2026, com a Groq de verdade: a segunda parte trazia o fim do programa sem fechar o bloco."""
    _groq_com_reservas()
    pedacos = iter([('```python\nx = 1\n', 'length'), ('y = 2', 'stop')])

    def rota(req):
        if 'max_tokens' not in json.loads(req.content):
            return httpx.Response(429, json={'error': {'message': 'Request too large for model `q` on output tokens per minute (OTPM): Limit 1000, Requested 1128.'}})
        texto, fim = next(pedacos)
        return resposta_sse({'choices': [{'delta': {'content': texto}, 'finish_reason': fim}]})
    assert ''.join(coletar(apis.responder('groq', 'sis', 'escreve um programa', Gravador(), servico(rota)))) == '```python\nx = 1\ny = 2\n```'


@pytest.mark.parametrize('texto, segundos', [
    ('Rate limit reached... Please try again in 14m24s. Need more', 864), ('Please try again in 4.27s.', 4.27), ('try again in 1h2m3s', 3723),
    ('try again in 350ms', .35), ('try again in 2m', 120), ('sem hora nenhuma', None), ('try again in a while', None),
])
def test_a_hora_do_limite_escrita_na_mensagem(texto, segundos):
    ate = apis._espera_dita(texto)
    assert ate is None if segundos is None else abs(ate - time.time() - segundos) < .5
    with pytest.raises(apis.Limite) as e:
        apis._erro_no_fluxo({'error': {'code': 'rate_limit_exceeded', 'message': texto}})
    assert (e.value.ate is None) == (segundos is None)


@pytest.mark.parametrize('codigo, recusa', [
    (413, 'Request too large for model `q` on tokens per minute (TPM): Limit 8000, Requested {n}, please reduce'),
    (429, 'Request too large for model `q` on input tokens per minute (ITPM): Limit 8000, Requested {n}, please reduce'),
])
def test_conversa_comprida_perde_o_comeco_e_nao_a_resposta(codigo, recusa):
    """Com meia dúzia de respostas compridas, a Groq recusava o pedido em todos os modelos, e a conversa parava de vez (31/12/2026)."""
    _groq_com_reservas()
    vistos = []

    def rota(req):
        texto = json.loads(req.content)['messages'][1]['content']
        n = len(req.content) // 3
        vistos.append(n)
        if n > 8000:
            return httpx.Response(codigo, text=recusa.format(n=n))
        vistos.append(texto)
        return resposta_sse({'choices': [{'delta': {'content': 'Fechado.'}}]})
    falas = [{'id': i, 'papel': 'pessoa' if i % 2 else 'solis', 'texto': f'fala {i:02} ' + 'palavra ' * 450, 'privada': False} for i in range(1, 12)]
    prompt = roteador.prompt_nuvem([], [], None, falas + [{'papel': 'pessoa', 'texto': 'qual ficou melhor?'}], 'qual ficou melhor?')
    g = Gravador()
    assert ''.join(coletar(apis.responder('groq', 'sis', prompt, g, servico(rota)))) == 'Fechado.'
    foi = vistos[-1]
    assert vistos[0] > 8000 and foi.endswith('qual ficou melhor?') and 'fala 11 ' in foi and 'fala 01 ' not in foi and 'não coube' in foi
    assert ('encurtado', {'cerebro': 'groq', 'conversa': True}) in g.lista and not any(e == 'modelo' for e, _ in g.lista)


def test_mensagem_que_nao_cabe_diz_quanto_cabe_e_a_seguinte_passa():
    """31/12/2026: um relatório colado tirava a Groq do ar por um minuto, e o erro mandava olhar o Ollama."""
    _groq_com_reservas()

    def rota(req):
        n = len(req.content) // 4
        if n > 8000:
            return httpx.Response(413, text=f'Request too large for model `q` on tokens per minute (TPM): Limit 8000, Requested {n}, please reduce')
        return resposta_sse({'choices': [{'delta': {'content': 'Oi.'}}]})
    mensagem = 'loja ' * 8000
    with pytest.raises(cerebros.CerebroFalhou) as caiu:
        coletar(apis.responder('groq', 'sis', roteador.prompt_nuvem([], [], None, [], mensagem), Gravador(), servico(rota)))
    assert caiu.value.grande[1] == 8000 and not cerebros.pausa('groq')
    d = main._ninguem_respondeu(roteador.NinguemRespondeu(['groq', 'local'], {'groq': caiu.value, 'local': ollama.OllamaIndisponivel('x')}),
                                False, aberta=True, letras=len(mensagem))
    assert d['erro'] == 'grande_demais' and d['letras'] == 40000 and 25000 <= d['cabem'] <= 32000
    g = Gravador()
    assert ''.join(coletar(apis.responder('groq', 'sis', 'oi', g, servico(rota)))) == 'Oi.' and not any(e == 'modelo' for e, _ in g.lista)


@pytest.mark.parametrize('erro, motivo', [('respondeu 500: {"error": "x"}', 'respondeu 500'), ('ConnectError: [Errno -2]', 'sem conexão com ele')])
def test_o_erro_diz_o_que_houve_com_o_cerebro_escolhido(monkeypatch, erro, motivo):
    _groq_com_reservas()
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'local'])
    e = roteador.NinguemRespondeu(['groq', 'local'], {'groq': cerebros.CerebroFalhou(erro), 'local': ollama.OllamaIndisponivel('x')})
    assert main._ninguem_respondeu(e, False, aberta=True) == {'erro': 'cerebro_falhou', 'cerebro': cerebros.NOMES['groq'], 'motivo': motivo}
    assert main._ninguem_respondeu(e, False)['erro'] == 'ollama_indisponivel'  # o privado não foi pra ninguém: o aviso de sempre


def test_quem_falhou_por_um_pedido_grande_nao_fica_de_lado_e_a_falha_de_rede_dura_pouco(monkeypatch):
    """Pela tela, a Groq ficava 30 minutos de lado nos dois casos: a pausa padrão é a dos CLIs (31/12/2026)."""
    _groq_com_reservas()
    erros = [apis.Lotado('o pedido é grande demais pro limite dele', grande=(9900, 8000)), cerebros.CerebroFalhou('ConnectError: caiu')]

    async def responder(*a, **k):
        raise erros.pop(0)
        yield
    monkeypatch.setattr(apis, 'responder', responder)
    with pytest.raises(apis.Lotado):
        asyncio.run(cerebros.abrir('groq', 'sis', 'x', Gravador()))
    assert not cerebros.pausa('groq')
    with pytest.raises(cerebros.CerebroFalhou):
        asyncio.run(cerebros.abrir('groq', 'sis', 'x', Gravador()))
    assert roteador.ESPERA_DA_VEZ < cerebros.pausa('groq')['ate'] - time.time() < 80


def test_sem_nenhum_cerebro_o_aviso_fala_da_chave_gratis(monkeypatch):
    monkeypatch.setattr(cerebros, 'instalado', lambda nome: False)
    e = roteador.NinguemRespondeu(['local'], {'local': ollama.OllamaIndisponivel('x')})
    assert main._ninguem_respondeu(e, False, aberta=True) == {'erro': 'nenhum_cerebro'}
    assert main._ninguem_respondeu(e, False) == {'erro': 'privado_sem_local', 'no_pc': True}


def test_encurtar_nao_mexe_no_que_ja_e_curto():
    m = [{'role': 'system', 'content': 's' * 9000}, {'role': 'tool', 'content': 'curto'}]
    assert not apis._encurtar(m, 9000, 8000) and m[1]['content'] == 'curto' and len(m[0]['content']) == 9000


@pytest.mark.parametrize('nome, tem, nao_tem', [
    ('Atlas', {'internet'}, {'treino', 'dinheiro', 'terminal'}), ('Nexus', {'arquivos', 'terminal'}, {'treino', 'internet'}), ('Manager', {'agentes'}, {'treino'}),
])
def test_o_agente_leva_so_as_ferramentas_do_oficio(nome, tem, nao_tem):
    levados = agentes.assuntos_de(agentes.achar(nome), 'compara DuckDB e SQLite', None)
    assert tem <= levados and not nao_tem & levados
    assert 'dinheiro' in agentes.assuntos_de(agentes.achar(nome), 'quanto eu gastei esse mês?', None)


@pytest.mark.parametrize('quedas', [1, 3])
def test_sem_mais_ninguem_espera_o_limite_do_minuto(monkeypatch, quedas):
    vezes = []

    async def abrir(nome, *a, **k):
        vezes.append(nome)
        if len(vezes) <= quedas:
            cerebros.pausar(nome, time.time() + 0.2, 'o limite grátis acabou')
            raise cerebros.CerebroFalhou('o limite grátis acabou')

        async def fala():
            yield 'Pronto.'
        return fala()
    monkeypatch.setattr(cerebros, 'abrir', abrir)
    g = Gravador()

    async def tudo():
        fluxo, quem = await roteador.responder(['groq'], '', 1, [], [], [], None, 'oi', g)
        return ''.join([p async for p in fluxo]), quem
    assert asyncio.run(tudo()) == ('Pronto.', 'groq') and vezes == ['groq'] * (quedas + 1)
    assert any(e == 'esperando' for e, _ in g.lista)


def test_pela_voz_nao_espera(monkeypatch):
    async def abrir(nome, *a, **k):
        cerebros.pausar(nome, time.time() + 30, 'o limite grátis acabou')
        raise cerebros.CerebroFalhou('o limite grátis acabou')
    monkeypatch.setattr(cerebros, 'abrir', abrir)
    with pytest.raises(roteador.NinguemRespondeu):
        asyncio.run(roteador.responder(['groq'], '', 1, [], [], [], None, 'oi', Gravador(), voz=True))


def test_o_erro_diz_quem_esta_no_limite_mas_nao_no_privado(monkeypatch):
    monkeypatch.setattr(roteador, '_ordem', lambda: ['groq', 'local'])
    cerebros.pausar('groq', time.time() + 600, 'o limite grátis acabou')
    e = roteador.NinguemRespondeu(['local'], {})
    assert main._ninguem_respondeu(e, False, aberta=True)['erro'] == 'cerebro_de_lado'
    assert main._ninguem_respondeu(e, False) == {'erro': 'privado_sem_local', 'no_pc': True}


# — Fato comum não é desabafo ————————————————————————————————————————————————————————————————————

def test_fato_comum_nao_vai_pra_psia():
    assert not psia.talvez('eu torço pro Palmeiras e estudo análise de dados à noite')
    for f in ('eu uso remédio pra dormir', 'eu moro sozinho desde que ela saiu', 'eu estudo pra não pensar nela', 'eu trabalho com dados e não aguento meu chefe'):
        assert not psia.fato_comum(f), f


def test_nenhum_desabafo_das_frases_de_teste_vira_fato_comum():
    with open('tests/dados/intimo.json', encoding='utf-8') as arq:
        d = json.load(arq)
    assert [f for p in ('ajuste', 'prova', 'prova2', 'prova3') for f in d[p]['intimo'] if psia.fato_comum(f)] == []


# — O que a medição com a Groq de verdade ensinou ————————————————————————————————————————————————————

def test_quem_ja_disse_que_pode_nao_ouve_a_pergunta_de_novo():
    assert 'já deu o sim' in assuntos.lembrete_final({'planos'}, 'tenho 1 hora por dia. pode montar e guardar')
    assert 'já deu o sim' not in assuntos.lembrete_final({'planos'}, 'Eva, monta um plano pra eu aprender SQL')
    assert assuntos.lembrete_final(set(), 'pode montar') == ''


def test_pasta_dita_com_a_palavra_pasta(tmp_path, monkeypatch):
    from solis import agente, automacoes, organizar
    (tmp_path / 'Downloads').mkdir()
    (tmp_path / 'Contas').mkdir()
    pedidos = []
    monkeypatch.setattr(organizar, '_caminho', lambda b, _: pedidos.append(b) or tmp_path / b)
    monkeypatch.setattr(agente, '_dentro', lambda p: True)
    monkeypatch.setattr(organizar, '_proibido', lambda p, destino=False: '')
    a = automacoes.montar({'nome': 'Contas', 'quando': 'arquivo_novo', 'pasta': 'Downloads', 'arquivo': 'pdf',
                           'passos': [{'faz': 'mover', 'texto': 'pasta Contas'}]})
    assert pedidos == ['Downloads', 'Contas'] and a['passos'][0]['texto'] == str(tmp_path / 'Contas')


def test_peca_que_nao_saiu_diz_o_motivo_e_nao_repete(monkeypatch):
    from types import SimpleNamespace

    from solis import oficina

    async def parou(*a, **k):
        return {'conversa': 1, 'estado': 'falhou', 'texto': ''}
    monkeypatch.setattr(oficina, '_desenvolver', parou)
    disse = asyncio.run(oficina.criar_peca({'nome': 'quilo em libra', 'o_que_faz': 'converte'}, SimpleNamespace(conversa=1, marcar=None)))
    assert 'Não chame criar_peca de novo' in disse and 'peca.json' not in disse


def test_o_que_o_solis_esta_fazendo_olha_de_verdade():
    assert 'trabalhando' in assuntos.do_pedido('o que você está fazendo agora?')
    assert 'trabalhando' not in assuntos.do_pedido('o que você acha desse texto?')


def test_ferramenta_que_recusa_nao_conta_como_feita(monkeypatch):
    """"Não marquei: faltou o dia" contava como ok: a tela mostrava o passo certo e a trava acreditava."""
    monkeypatch.setattr(corpo, '_hoje', lambda: AGORA.date())
    k = _corpo('treino toda terça às 19h')
    marcadas = []
    k.etapas = type('E', (), {'marcar': lambda self, e, **d: marcadas.append(d)})()
    asyncio.run(k.especificacoes())
    asyncio.run(k.rodar(corpo.SOLIS + 'marcar_compromisso', {'titulo': 'Treino'}))
    assert marcadas[-1]['ok'] is False and k.confirmacao() == ''
    asyncio.run(k.rodar(corpo.SOLIS + 'marcar_compromisso', {'titulo': 'Treino', 'dia': '2027-01-05', 'hora': '19:00'}))
    assert marcadas[-1]['ok'] is True


@pytest.mark.parametrize('frase, quem', [
    ('Atlas, compara DuckDB e SQLite', 'Atlas'), ('Solis, pede pro Atlas comparar DuckDB e SQLite', 'Atlas'), ('atlas pesquisa sobre DuckDB', 'Atlas'),
    ('o que o Atlas faz?', None), ('Atlas é um bom nome', None), ('muda o Atlas pra ser mais curto', None), ('compara DuckDB e SQLite', None),
])
def test_quem_fala_com_um_agente_e_atendido_por_ele(frase, quem):
    a = agentes.chamado(frase)
    assert (a and a['nome']) == quem
    if quem:
        assert 'agentes' in assuntos.do_pedido(frase) and 'chamar_agente com agente="Atlas"' in assuntos.lembrete_final({'agentes'}, frase)


@pytest.mark.parametrize('disse, recusa', [
    ('Não deu pra criar: Faltou o nome.', True), ('Faltou dizer o que comeu.', True), ('Mande o peso em quilos, como 82,3.', True),
    ('Esse dia ainda não chegou: só dá pra anotar o que já aconteceu.', True), ('Era uma vez só, e a data já passou.', True),
    ('Anotado: pagar a luz, 2027-01-05.', False), ('Na agenda: Treino, toda terça, a partir de 2027-01-05.', False),
    ('Desmarcado: Treino, 2027-01-07. Os outros (toda terça e quinta) continuam.', False), ('Guardado; cada passo virou uma tarefa.', False),
])
def test_recusou(disse, recusa):
    assert assuntos.recusou(disse) is recusa


@pytest.mark.parametrize('um_pedido', [True, False])
def test_guardou_e_o_limite_chegou_responde_com_a_confirmacao(monkeypatch, um_pedido):
    """A automação criada em 1 s esperava mais 48 s só pra dizer que criou. Com dois pedidos, o outro ainda falta: espera."""
    com_chave()
    vezes, esperas = [], []

    def rota(req):
        vezes.append(1)
        if len(vezes) == 1:
            args = json.dumps({'titulo': 'Treino', 'dia': '2027-01-05', 'hora': '19:00'})
            return resposta_sse({'choices': [{'delta': {'tool_calls': [
                {'index': 0, 'id': 'a', 'function': {'name': corpo.SOLIS + 'marcar_compromisso', 'arguments': args}}]}}]})
        return httpx.Response(429, text='tokens per minute (TPM)', headers={'retry-after': '48'})

    async def dormir(s):
        esperas.append(s)
    k = _corpo('treino terça às 19h')
    k.um_pedido, k.etapas = um_pedido, Gravador()
    monkeypatch.setattr(apis.asyncio, 'sleep', dormir)
    monkeypatch.setattr(corpo, '_hoje', lambda: AGORA.date())
    texto = ''.join(coletar(apis.responder('groq', 'sis', 'treino terça às 19h', k.etapas, servico(rota), corpo=k)))
    if um_pedido:
        assert texto == 'Na agenda: Treino, terça (05/01) às 19h.' and esperas == []
    else:
        # O outro pedido ficou faltando: diz o que já está feito e por que parou.
        assert esperas and texto.startswith('\n\nJá ficou feito:\n- Na agenda: Treino') and 'o limite grátis acabou' in texto


def test_o_mesmo_arquivo_lido_de_novo_ocupa_o_pedido_uma_vez_so():
    def leu(id_, caminho, texto, **mais):
        return [{'role': 'assistant', 'content': None, 'tool_calls': [{'id': id_, 'type': 'function', 'function': {'name': 'Read', 'arguments': json.dumps({'file_path': caminho, **mais})}}]},
                {'role': 'tool', 'tool_call_id': id_, 'content': texto}]
    m = [*leu('a', 'limpar.py', 'velha'), *leu('b', 'outro.py', 'outro'), *leu('c', './limpar.py', 'nova'), *leu('d', 'limpar.py', 'um pedaço', offset=40)]
    apis._so_a_ultima_leitura(m)
    assert [x['content'] for x in m if x['role'] == 'tool'] == [apis.LEITURA_VELHA, 'outro', 'nova', 'um pedaço']
