"""A ligação (ligacao.py), com um CallMeBot e uma Twilio de mentira que guardam o que receberam."""
import asyncio
import datetime as dt
import json
from urllib.parse import parse_qs

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import assuntos, avisos, banco, corpo, ligacao, main, olhos

MOSTRAR = avisos.mostrar  # o de verdade: o conftest troca por um falso
SID, TOKEN = 'AC' + '0' * 32, 'tokenDeMentira'
CAMPOS = {'sid': SID, 'token': TOKEN, 'de': '+55 11 4000-0000', 'numero': '(11) 91234-5678'}
DE_DIA = dt.datetime(2026, 12, 31, 14, 0)


class Operadoras:
    def __init__(self):
        self.telegram, self.twilio, self.volta = [], [], '<html><style>.error{}</style><p>Call done</p></html>'
        self.ficou, self.erro, self.tipo = ['completed'], None, 'Full'

    def __call__(self, r: httpx.Request) -> httpx.Response:
        if r.url.host == 'api.callmebot.com':
            self.telegram.append(dict(r.url.params))
            return httpx.Response(200, text=self.volta)
        assert r.url.host == 'api.twilio.com' and r.headers['authorization'].startswith('Basic ')
        if self.erro:
            return httpx.Response(self.erro[1], json={'code': self.erro[0], 'message': 'The number +5511912345678 is wrong'})
        if r.method == 'POST':
            self.twilio.append({k: v[0] for k, v in parse_qs(r.content.decode()).items()})
            return httpx.Response(201, json={'sid': 'CA1', 'status': 'queued'})
        if '/Calls/' in r.url.path:
            return httpx.Response(200, json={'status': self.ficou.pop(0) if len(self.ficou) > 1 else self.ficou[0]})
        return httpx.Response(200, json={'type': self.tipo, 'status': 'active'})


@pytest.fixture
def fora(monkeypatch):
    o = Operadoras()
    monkeypatch.setattr(ligacao, '_transporte', httpx.MockTransport(o))
    monkeypatch.setattr(ligacao, '_ligou', {})
    monkeypatch.setattr(ligacao, 'DE_NOVO', 0)
    dormir = asyncio.sleep
    monkeypatch.setattr(ligacao.asyncio, 'sleep', lambda s: dormir(0))
    return o


@pytest.fixture
def telegram(fora):
    asyncio.run(ligacao.ligar_operadora('telegram', {'usuario': 'https://t.me/fulano_teste'}))
    return fora


@pytest.fixture
def twilio(fora):
    asyncio.run(ligacao.ligar_operadora('twilio', CAMPOS))
    return fora


def nao_ligou(coro) -> str:
    with pytest.raises(ligacao.NaoLigou) as e:
        asyncio.run(coro)
    return str(e.value)


def avisar(*a, agora=DE_DIA):
    """O aviso sozinho, até o fim. Devolve se a ligação saiu."""
    async def rodar():
        t = ligacao.avisar(*a, agora=agora)
        if t:
            await asyncio.wait({t})
        return t is not None
    return asyncio.run(rodar())


# — As operadoras —————————————————————————————————————————————————————————————————————————————
def test_telegram_liga_em_portugues_e_guarda_selado(telegram):
    assert asyncio.run(ligacao.ligar('A loja caiu: erro 502.')) == 'tocou'
    p = telegram.telegram[0]
    assert p['user'] == '@fulano_teste' and p['lang'].startswith('pt-BR') and p['text'] == 'Aqui é o Solis. A loja caiu: erro 502.' and p['cc'] == 'missed'
    assert 'fulano' not in json.dumps(banco.ajuste('ligacao'))
    e = ligacao.estado()
    assert e['ligado'] and e['operadora'] == 'telegram' and e['operadoras']['telegram']['pra'] == '@fulano_teste' and e['no_mes'] == 1
    assert not e['operadoras']['twilio']['ligado']


def test_telegram_sem_autorizar_diz_o_que_fazer(telegram):
    telegram.volta = 'User @fulano_teste has not authorized CallMeBot. Please send /start'
    assert '@CallMeBot_txtbot' in nao_ligou(ligacao.ligar('oi')) and ligacao.estado()['erro']
    telegram.volta = 'Error: user @fulano_teste not found'
    assert 'fulano' not in nao_ligou(ligacao.ligar('oi'))
    assert 'nome de usuário' in nao_ligou(ligacao.ligar_operadora('telegram', {'usuario': '11 91234-5678'}))


def test_twilio_confere_a_conta_e_manda_a_fala_no_pedido(twilio):
    twilio.ficou = ['ringing', 'in-progress', 'completed']
    assert asyncio.run(ligacao.ligar('Tom & Jerry <caiu>')) == 'atendeu'
    p = twilio.twilio[0]
    assert p['To'] == '+5511912345678' and p['From'] == '+551140000000' and 'language="pt-BR"' in p['Twiml'] and 'Tom &amp; Jerry' in p['Twiml']
    guardado, e = json.dumps(banco.ajuste('ligacao')), json.dumps(ligacao.estado())
    assert TOKEN not in guardado and '5511912345678' not in guardado and TOKEN not in e and SID not in e and 'final 5678' in e


@pytest.mark.parametrize('codigo, http, diz', [(20003, 401, 'Auth Token'), (21215, 400, 'marque Brazil'), (21219, 400, 'Verified Caller IDs'), (99, 400, 'recusou: The number … is wrong')])
def test_twilio_explica_a_recusa_sem_mostrar_o_numero(twilio, codigo, http, diz):
    twilio.erro = (codigo, http)
    texto = nao_ligou(ligacao.ligar('oi'))
    assert diz in texto and '912345678' not in texto


def test_twilio_recusada_ao_ligar_nao_guarda_e_conta_de_teste_e_dita(fora):
    fora.erro = (20003, 401)
    nao_ligou(ligacao.ligar_operadora('twilio', CAMPOS))
    assert not ligacao.ligado()
    assert 'Account SID' in nao_ligou(ligacao.ligar_operadora('twilio', {**CAMPOS, 'sid': 'errado'}))
    assert 'campos' in nao_ligou(ligacao.ligar_operadora('twilio', {'sid': SID}))
    fora.erro, fora.tipo = None, 'Trial'
    assert asyncio.run(ligacao.ligar_operadora('twilio', CAMPOS))['operadoras']['twilio']['teste']


def test_trocar_entre_a_gratis_e_a_paga_e_desligar(telegram):
    asyncio.run(ligacao.ligar_operadora('twilio', CAMPOS))
    assert ligacao.estado()['operadora'] == 'twilio'
    ligacao.escolher('telegram')
    asyncio.run(ligacao.ligar('oi'))
    assert len(telegram.telegram) == 1 and not telegram.twilio
    ligacao.desligar('telegram')
    assert ligacao.estado()['operadora'] == 'twilio' and ligacao.ligado()
    ligacao.desligar('twilio')
    assert not ligacao.ligado()
    ligacao.escolher('twilio')  # a que não está ligada não vira a escolhida
    assert not ligacao.ligado()


# — A frase ———————————————————————————————————————————————————————————————————————————————————
def test_a_frase_e_falada_curta_e_sem_chave():
    f = ligacao.falada('**Pronto.** Veja https://www.exemplo.com/a/b?c=1\n- um\n- dois\nchave gsk_' + 'aB3dE5fG7hJ9kL1mN2pQ4rS6tU8vW0xYz1A2b3C4d5E6f7G8h9J0')
    assert '*' not in f and 'https' not in f and 'exemplo.com' in f and 'aB3dE5' not in f and f.startswith('Aqui é o Solis. ')
    longa = ligacao.falada('palavra ' * 100)
    assert len(longa) <= ligacao.FRASE_MAX and longa.endswith('O resto está no Solis.')


# — Quando liga sozinho ———————————————————————————————————————————————————————————————————————
def test_so_liga_pelo_que_ele_escolheu_e_nao_de_noite(telegram):
    assert avisar('caiu', '1', 'A loja caiu') and not avisar('agenda', 'c', 'Reunião')
    noite = dt.datetime(2026, 12, 31, 23, 0)
    assert not avisar('caiu', '2', 'x', agora=noite) and not avisar('caiu', '2', 'x', agora=dt.datetime(2026, 12, 31, 6, 59))
    ligacao.escolher(quais=['agenda', 'inventado'], de_noite=True)
    assert avisar('agenda', 'c', 'Reunião', agora=noite) and not avisar('caiu', '3', 'x')
    assert ligacao.estado()['escolhidos'] == ['agenda'] and len(telegram.telegram) == 2


def test_o_mesmo_motivo_nao_liga_de_novo_e_ha_um_teto(telegram, monkeypatch):
    assert avisar('caiu', '1', 'caiu') and not avisar('caiu', '1', 'caiu de novo') and avisar('caiu', '2', 'outro')
    monkeypatch.setattr(ligacao, 'TETO_DIA', 2)
    assert not avisar('caiu', '3', 'terceiro')
    assert asyncio.run(ligacao.ligar('ele pediu')) == 'tocou'  # o teto é só do que vai sozinho


def test_nao_atendeu_liga_mais_uma_vez_e_deixa_a_nota(twilio):
    twilio.ficou = ['no-answer']
    assert avisar('caiu', '1', 'A loja caiu')
    assert len(twilio.twilio) == 2 and 'duas vezes' in banco.notas_novas()[0]['texto']


def test_ocupado_e_depois_atendeu(twilio):
    twilio.ficou = ['busy', 'completed']
    assert avisar('caiu', '1', 'x') and len(twilio.twilio) == 2 and banco.notas_novas() == []


def test_a_recusa_vira_nota_e_nao_derruba_ninguem(twilio):
    twilio.erro = (20003, 401)
    assert avisar('caiu', '1', 'x')
    assert 'Não consegui te ligar' in banco.notas_novas()[0]['texto']


def test_desligada_nao_liga(fora):
    assert not avisar('caiu', '1', 'x') and 'Configurações' in nao_ligou(ligacao.ligar('oi'))


def test_o_aviso_do_site_que_caiu_manda_e_liga(telegram, monkeypatch):
    async def nada(*a, **k):
        return 0
    monkeypatch.setattr(avisos.push, 'enviar', nada)
    monkeypatch.setattr(ligacao, 'de_noite', lambda agora: False)

    async def rodar():
        await MOSTRAR('Solis · Vigia', 'A loja caiu: erro 502.', 't', tipo='falha', liga=('caiu', '7'))
        await MOSTRAR('Tarefa agendada: Notícias', 'Nenhum cérebro respondeu.', 't', tipo='falha', liga=('falhou', 'agendada-1'))
        await MOSTRAR('Atlas', 'Terminei.', 't')
        while ligacao._tarefas:
            await asyncio.wait(set(ligacao._tarefas))
    asyncio.run(rodar())
    assert [p['text'] for p in telegram.telegram] == ['Aqui é o Solis. A loja caiu: erro 502.',
                                                      'Aqui é o Solis. Tarefa agendada: Notícias. Nenhum cérebro respondeu.']


# — A ferramenta e a conversa —————————————————————————————————————————————————————————————————
def _contexto(conversa, privado=False):
    return olhos.Contexto(marcar=lambda *a, **k: None, privado=privado, tiradas=[], conversa=conversa, projeto=None)


def test_a_ferramenta_liga_so_pra_ele_e_segura_o_privado(telegram):
    f = corpo._POR_NOME['mcp__solis__me_ligar']
    assert set(f.parametros['properties']) == {'recado'}  # nenhum número é aceito
    c = banco.nova_conversa()
    assert 'saindo' in asyncio.run(f.rodar({'recado': 'Hora de sair'}, _contexto(c)))
    banco.adicionar(c, 'pessoa', 'segredo', privada=True)
    assert 'privado' in asyncio.run(f.rodar({'recado': 'x'}, _contexto(c))) and len(telegram.telegram) == 1


def test_a_ferramenta_conta_quando_nao_deu(telegram):
    f = corpo._POR_NOME['mcp__solis__me_ligar']
    telegram.volta = 'User has not authorized, please send /start'
    saida = asyncio.run(f.rodar({'recado': 'oi'}, _contexto(banco.nova_conversa())))
    assert saida.startswith('Não liguei') and assuntos.recusou(saida)


@pytest.mark.parametrize('frase, quais', [
    ('me liga às 7h pra eu acordar', {'ligacao', 'horario'}), ('Solis, me liga agora', {'ligacao'}),
    ('Ligar para o usuário e dizer: bom dia', {'ligacao'}), ('Ligue pro usuário com o recado', {'ligacao'}), ('Fazer uma ligação para o usuário', {'ligacao'}),
    ('me manda no zap amanhã às 8h o que eu tenho', {'whatsapp', 'horario'}), ('o que vocês fizeram hoje?', {'diario'}), ('me dá o resumo do dia', {'diario'})])
def test_os_assuntos_do_pedido(frase, quais):
    assert quais <= assuntos.do_pedido(frase)
    assert {'me_ligar'} <= assuntos.nomes({'ligacao'}) and {'resumo_do_dia'} <= assuntos.nomes({'diario'})


@pytest.mark.parametrize('frase', ['liga o pc', 'eu me ligo nisso', 'qual o resumo desse artigo?'])
def test_o_que_nao_e_pedido_de_ligacao(frase):
    assert not assuntos.do_pedido(frase) & {'ligacao', 'diario'}


@pytest.mark.parametrize('pedido, segundos, esperado', [
    ('arruma o teste e me liga quando terminar', 5, (True, True)), ('me manda no whatsapp assim que ficar pronto', 5, (True, False)),
    ('compara isso', 5, (False, False)), ('compara isso', 400, (True, False)), ('me liga quando o jogo terminar', 5, (False, False)),
    ('me liga às 7h', 5, (False, False))])
def test_quando_o_fim_da_resposta_avisa(pedido, segundos, esperado):
    assert main.avisa_no_fim(pedido, segundos) == esperado


def test_a_promessa_que_nao_vai_sair_e_corrigida(fora):
    assert 'ainda não está ativada' in main._nao_foi('me liga quando terminar', 'Pode deixar, te ligo no fim.', set())
    assert 'Nem o WhatsApp nem o Telegram' in main._nao_foi('me manda no zap quando terminar', 'Certo.', set())
    assert 'não saiu' in main._nao_foi('me liga agora', 'Estou te ligando!', set())
    assert main._nao_foi('me liga agora', 'Estou te ligando!', {'me_ligar'}) == '' == main._nao_foi('oi', 'Oi!', set())


@pytest.mark.parametrize('pedido, fica', [
    ('escreve um poema curto e me liga quando terminar', 'escreve um poema curto'), ('Arruma o teste. Me manda no zap assim que acabar.', 'Arruma o teste'),
    ('me avisa no whatsapp quando terminar de comparar X e Y', 'me avisa no whatsapp quando terminar de comparar X e Y'), ('compara isso', 'compara isso')])
def test_o_recado_nao_repete_o_pedido_de_avisar(pedido, fica):
    limpo = main._ME_AVISA.sub('', pedido, count=1).strip() or pedido
    assert limpo == fica


def test_o_fim_da_resposta_manda_a_resposta_e_liga(telegram, monkeypatch):
    idos = []

    async def mostrar(titulo, texto, tag, **k):
        idos.append((titulo, texto, k))
        return True
    monkeypatch.setattr(avisos, 'mostrar', mostrar)
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'arruma e me liga quando terminar')
    m = banco.adicionar(c, 'solis', 'Arrumei os dois testes.')

    async def rodar():
        await main._contar_o_fim(c, 'arruma e me liga quando terminar', {'mensagem': m}, True, True)
        while ligacao._tarefas:
            await asyncio.wait(set(ligacao._tarefas))
    asyncio.run(rodar())
    titulo, texto, k = idos[0]
    assert k['so_longe'] and k['tipo'] == 'trabalho' and k['inteiro'].endswith('Arrumei os dois testes.') and telegram.telegram[0]['text'] == 'Aqui é o Solis. Terminei "arruma".'
    banco.adicionar(c, 'pessoa', 'segredo meu', privada=True)
    asyncio.run(main._contar_o_fim(c, 'segredo meu', {}, True, False))
    assert 'segredo' not in str(idos[1])


def test_as_rotas(fora):
    c = TestClient(main.app)
    assert c.get('/avisos/ligacao').json()['ligado'] is False
    r = c.post('/avisos/ligacao', json={'operadora': 'telegram', 'campos': {'usuario': 'x'}})
    assert r.status_code == 400 and 'nome de usuário' in r.json()['motivo']
    assert c.post('/avisos/ligacao', json={'operadora': 'telegram', 'campos': {'usuario': '@fulano_teste'}}).json()['ligado']
    fora.volta = 'has not authorized, please send /start'
    assert c.post('/avisos/ligacao/testar').status_code == 400
    fora.volta = 'ok'
    r = c.post('/avisos/ligacao/testar').json()
    assert r['ficou'] == 'tocou' and r['no_mes'] == 1 and r['erro'] == ''
    assert c.put('/avisos/ligacao', json={'de_noite': True, 'escolhidos': ['caiu']}).json()['de_noite'] is True
    assert c.delete('/avisos/ligacao/telegram').json()['ligado'] is False
    assert c.post('/avisos/ligacao', json={'operadora': 'x'}).status_code == 400
