"""O WhatsApp (whatsapp.py), com uma Meta de mentira que guarda o que recebeu."""
import asyncio
import datetime as dt
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import assuntos, avisos, banco, corpo, main, olhos, whatsapp

MOSTRAR = avisos.mostrar  # o de verdade: o conftest troca por um falso
CHAVE = 'EAAchaveDeMentira'
NOVE, SEM_NOVE = '5511912345678', '551112345678'


class Meta:
    def __init__(self):
        self.enviadas, self.modelos, self.erro, self.aceita = [], [], None, None
        self.nasce = 'APPROVED'

    def __call__(self, r: httpx.Request) -> httpx.Response:
        assert r.url.host == 'graph.facebook.com' and r.headers['authorization'] == f'Bearer {CHAVE}'
        if self.erro:
            return self.recusa(*self.erro)
        fim = r.url.path.rsplit('/', 1)[-1]
        if fim == 'message_templates':
            if r.method == 'POST':
                d = json.loads(r.content)
                self.modelos.append({'name': d['name'], 'language': d['language'], 'category': d['category'], 'status': self.nasce})
                self.corpo = d['components'][0]
            return httpx.Response(200, json=self.modelos[-1] if r.method == 'POST' else {'data': self.modelos})
        if fim == 'messages':
            d = json.loads(r.content)
            if self.aceita and d['to'] != self.aceita:
                return self.recusa(131030, 'Recipient phone number not in allowed list')
            self.enviadas.append(d)
            return httpx.Response(200, json={'contacts': [{'wa_id': d['to']}], 'messages': [{'id': 'x'}]})
        return httpx.Response(200, json={'display_phone_number': '+1 555 000 0000', 'id': fim})

    @staticmethod
    def recusa(codigo, texto):
        return httpx.Response(400, json={'error': {'code': codigo, 'message': texto}})

    @property
    def textos(self):
        return [[p['text'] for p in d['template']['components'][0]['parameters']] for d in self.enviadas]


@pytest.fixture
def meta(monkeypatch):
    m = Meta()
    monkeypatch.setattr(whatsapp, '_transporte', httpx.MockTransport(m))
    monkeypatch.setattr(whatsapp, '_da_conversa', set())
    return m


@pytest.fixture
def ligado(meta):
    asyncio.run(whatsapp.ligar(CHAVE, '111', '222', '(11) 91234-5678'))
    return meta


def nao_foi(coro) -> str:
    with pytest.raises(whatsapp.NaoFoi) as e:
        asyncio.run(coro)
    return str(e.value)


# — Ligar ———————————————————————————————————————————————————————————————————————————————————————
def test_ligar_confere_guarda_selado_e_cria_o_modelo(ligado):
    guardado = json.dumps(banco.ajuste('whatsapp'))
    assert CHAVE not in guardado and NOVE not in guardado  # selados no cofre
    e = whatsapp.estado()
    assert e['ligado'] and e['numero'] == '5678' and e['modelo'] == 'APPROVED' and CHAVE not in json.dumps(e) and NOVE not in json.dumps(e)
    assert [m['name'] for m in ligado.modelos] == ['solis_aviso']
    # O que a Meta exige do modelo: a lacuna não abre nem fecha o texto, e cada uma tem um exemplo.
    texto = ligado.corpo['text']
    assert not texto.startswith('{{') and not texto.endswith('}}') and len(ligado.corpo['example']['body_text'][0]) == texto.count('{{') == 2
    asyncio.run(whatsapp.ligar(CHAVE, '111', '222', NOVE))
    assert len(ligado.modelos) == 1  # já existia


def test_chave_recusada_nao_e_guardada(meta):
    meta.erro = (190, 'Error validating access token')
    assert 'venceu' in nao_foi(whatsapp.ligar(CHAVE, '111', '222', NOVE))
    assert not whatsapp.ligado()


@pytest.mark.parametrize('dito, certo', [('(11) 91234-5678', NOVE), ('+55 11 91234-5678', NOVE), ('011 91234-5678', NOVE), ('+1 555 010 0000 1', '155501000001')])
def test_o_numero(dito, certo):
    assert whatsapp.numero_certo(dito) == certo


def test_numero_incompleto_e_a_outra_forma():
    with pytest.raises(whatsapp.NaoFoi):
        whatsapp.numero_certo('91234-5678')
    assert whatsapp.outra_forma(NOVE) == '5511' + '12345678' and whatsapp.outra_forma('551187654321') == '5511987654321'
    assert whatsapp.outra_forma('551132345678') == '' == whatsapp.outra_forma('15550100000')  # fixo, e de outro país


# — O texto ————————————————————————————————————————————————————————————————————————————————————
def test_a_lista_vira_uma_linha():
    t = whatsapp.numa_linha('## Hoje\n\n- **Reunião** às 15h\n- Treino\n\n1. Um\n2. Dois\n\nFim.\nVeja [aqui](https://a.b/c).')
    assert t == 'Hoje • *Reunião* às 15h • Treino • 1. Um • 2. Dois • Fim. Veja aqui (https://a.b/c).'
    assert whatsapp.numa_linha('  recuado\n\ttab    e    espaços') == 'recuado • tab e espaços'


def test_texto_comprido_vai_em_partes_e_o_resto_fica_no_solis():
    frases = ' '.join(f'Esta é a frase número {n}.' for n in range(70))
    partes = whatsapp.em_partes(frases)
    assert len(partes) == 3 and all(len(p) <= whatsapp.PARTE and p.endswith('.') for p in partes) and ' '.join(partes) == frases
    enorme = whatsapp.em_partes('palavra ' * 2000)
    assert len(enorme) == whatsapp.PARTES_MAX and enorme[-1].endswith('(o resto está no Solis)') and len(enorme[-1]) <= whatsapp.PARTE
    assert len(whatsapp.em_partes('x' * 1000)) == 2
    assert len(whatsapp.CORPO) + whatsapp.PARTE + whatsapp.TITULO_MAX + 6 <= 1024


def test_mandar(ligado):
    assert asyncio.run(whatsapp.mandar('- um\n- dois\nchave: ' + 'gsk_' + 'aB3dE5fG7hJ9kL1mN2pQ4rS6tU8vW0xYz1A2b3C4d5E6f7G8h9J0', 'Lista')) == 1
    d = ligado.enviadas[0]
    assert d['to'] == NOVE and d['type'] == 'template' and d['template']['name'] == 'solis_aviso' and d['template']['language'] == {'code': 'pt_BR'}
    assert ligado.textos[0][0] == 'Lista' and ligado.textos[0][1].startswith('um • dois') and 'gsk_' not in ligado.textos[0][1]
    assert whatsapp.estado()['no_mes'] == 1


def test_o_numero_na_lista_sem_o_nono_digito(ligado):
    ligado.aceita = SEM_NOVE
    assert asyncio.run(whatsapp.mandar('a. ' * 400)) == 2
    assert [d['to'] for d in ligado.enviadas] == [SEM_NOVE] * 2
    asyncio.run(whatsapp.mandar('de novo'))
    assert ligado.enviadas[-1]['to'] == SEM_NOVE  # ficou guardado


# — O teste ————————————————————————————————————————————————————————————————————————————————————
def test_com_o_modelo_em_revisao_o_teste_vai_em_ingles_e_o_aviso_espera(meta):
    meta.nasce = 'PENDING'
    asyncio.run(whatsapp.ligar(CHAVE, '111', '222', NOVE))
    assert asyncio.run(whatsapp.testar())['em_ingles'] and meta.enviadas[0]['template']['name'] == 'hello_world'
    assert 'revisando' in nao_foi(whatsapp.mandar('oi'))
    assert whatsapp.estado()['erro'] == ''  # esperar não é defeito
    meta.modelos[0]['status'] = 'APPROVED'
    assert asyncio.run(whatsapp.mandar('oi')) == 1  # descobre sozinho que foi aprovado


def test_nao_chegou_tenta_a_outra_forma(ligado):
    asyncio.run(whatsapp.testar())
    asyncio.run(whatsapp.testar(outra=True))
    assert [d['to'] for d in ligado.enviadas] == [NOVE, SEM_NOVE]


# — Os avisos ——————————————————————————————————————————————————————————————————————————————————
@pytest.fixture
def avisar(monkeypatch):
    async def windows(*a):
        return False
    monkeypatch.setattr(avisos, '_windows', windows)
    return lambda *a, **k: asyncio.run(MOSTRAR(*a, **k))


def test_o_aviso_vai_inteiro_e_so_o_que_ele_escolheu(ligado, avisar):
    assert avisar('Bom dia', 'cort…', 't', inteiro='O texto inteiro.')
    assert ligado.textos == [['Bom dia', 'O texto inteiro.']]
    whatsapp.escolher(['agenda', 'inventado'])
    assert not avisar('Bom dia', 'x', 't') and avisar('Reunião', 'Às 15h', 't', tipo='agenda')
    assert whatsapp.estado()['escolhidos'] == ['agenda'] and len(ligado.enviadas) == 2


def test_desligado_nada_sai(meta, avisar):
    assert not avisar('Bom dia', 'x', 't') and meta.enviadas == []


def test_a_chave_venceu_para_de_tentar_e_ele_fica_sabendo(ligado, avisar):
    ligado.erro = (190, 'expired')
    assert not avisar('a', 'x', 't')
    assert 'venceu' in whatsapp.estado()['erro'] and 'venceu' in banco.notas_novas()[0]['texto']
    ligado.erro = None
    assert not avisar('b', 'x', 't') and ligado.enviadas == []  # parado: não insiste a cada 30 s
    asyncio.run(whatsapp.testar())  # o teste que passa solta
    assert avisar('c', 'x', 't')


def test_trocar_so_a_chave(ligado, avisar):
    whatsapp.escolher(['trabalho'])
    ligado.erro = (190, 'expired')
    avisar('a', 'x', 't')
    ligado.erro = None
    e = asyncio.run(whatsapp.ligar(CHAVE, '', '', ''))
    assert e['numero'] == '5678' and e['escolhidos'] == ['trabalho'] and not e['erro']
    assert avisar('b', 'x', 't')  # solta sozinho


def test_a_meta_fora_do_ar_nao_derruba_o_aviso_nem_para(ligado, avisar, monkeypatch):
    def cai(r):
        raise httpx.ConnectError('sem rede')
    monkeypatch.setattr(whatsapp, '_transporte', httpx.MockTransport(cai))
    assert not avisar('a', 'x', 't') and banco.notas_novas() == []
    monkeypatch.setattr(whatsapp, '_transporte', httpx.MockTransport(ligado))
    assert avisar('a', 'x', 't')


def test_o_teto_do_dia_vale_pros_sozinhos(ligado, avisar, monkeypatch):
    monkeypatch.setattr(whatsapp, 'TETO_DIA', 2)
    assert [avisar('a', 'x', 't') for _ in range(3)] == [True, True, False]
    assert asyncio.run(whatsapp.mandar('ele pediu')) == 1
    d = banco.ajuste('whatsapp')
    d['mandadas']['dia']['de'] = (dt.date.today() - dt.timedelta(days=1)).isoformat()
    banco.guardar_ajuste('whatsapp', d)
    assert avisar('a', 'x', 't')


def test_o_cartao_de_uma_conversa_privada_nao_conta_o_que_e(sem_aviso_de_verdade):
    c = banco.nova_conversa()
    asyncio.run(avisos.esperando('Ed', 'Mover exame.pdf', c))
    banco.adicionar(c, 'pessoa', 'é segredo', privada=True)
    asyncio.run(avisos.esperando('Ed', 'Mover exame.pdf', c))
    assert [('exame' in m['texto']) for m in sem_aviso_de_verdade] == [True, False]


# — A ferramenta ———————————————————————————————————————————————————————————————————————————————
def pedir(texto, conversa=None, privado=False):
    f = corpo._POR_NOME['mcp__solis__mandar_no_whatsapp']
    return asyncio.run(f.rodar({'texto': texto, 'titulo': 'Agenda'}, olhos.Contexto(conversa=conversa, privado=privado)))


def test_a_ferramenta_manda_e_o_aviso_do_fim_nao_repete(ligado, avisar):
    c = banco.nova_conversa()
    assert pedir('Treino às 19h', c) == 'Mandado no WhatsApp do usuário.'
    assert not avisar('Tarefa agendada: agenda', 'x', 't', conversa=c)
    assert ligado.textos == [['Agenda', 'Treino às 19h']]


def test_a_ferramenta_nao_manda_o_privado(ligado):
    c = banco.nova_conversa()
    banco.adicionar(c, 'pessoa', 'isso é segredo', privada=True)
    assert pedir('qualquer coisa', c).startswith('Não mandei')
    assert pedir('o exame deu normal', privado=True).startswith('Não mandei')  # o modelo do PC lê o que é privado
    assert ligado.enviadas == [] and pedir('dentista às 15h').startswith('Mandado')


def test_sem_ligar_a_ferramenta_diz_onde_liga(meta):
    assert 'Configurações → Celular e servidor' in pedir('oi')


@pytest.mark.parametrize('frase, sim', [
    ('me manda isso no whats', True), ('manda no meu zap a agenda de amanhã', True), ('Todo dia às 7h me envia no WhatsApp o resumo', True),
    ('no whatsapp, me manda as tarefas', True), ('me avisa no zap quando acabar', True),
    ('o que é o whatsapp business?', False), ('manda um e-mail pro João', False), ('o whats caiu hoje?', False)])
def test_quando_a_ferramenta_entra(frase, sim):
    assert ('whatsapp' in assuntos.do_pedido(frase)) is sim


@pytest.mark.parametrize('resposta, feitas, fingiu', [
    ('Pronto, mandei no seu WhatsApp.', set(), True), ('A agenda foi enviada!', set(), True),
    ('Pronto, mandei no seu WhatsApp.', {'mandar_no_whatsapp'}, False), ('Não mandei: o WhatsApp está desligado.', set(), False),
    ('Combinado: mando todo dia às 7h.', {'agendar_tarefa'}, False), ('Quer que eu mande agora?', set(), False)])
def test_dizer_que_mandou_sem_mandar_e_corrigido(resposta, feitas, fingiu):
    assert assuntos.fingiu_mandar('me manda minha agenda no whats', resposta, feitas) is fingiu
    assert not assuntos.fingiu_mandar('manda um e-mail pro João', resposta, feitas)


def test_a_conversa_mostra_a_recusa_como_recusa(meta):
    etapas = []

    class E:
        def marcar(self, nome, **d):
            etapas.append((nome, d))
    k = corpo.Corpo(banco.nova_conversa(), etapas=E(), cerebro='groq')
    assert asyncio.run(k.rodar('mcp__solis__mandar_no_whatsapp', {'texto': 'oi'})).startswith('Não mandei')
    assert [d['ok'] for n, d in etapas if n == 'ferramenta'] == [False]


# — As rotas ———————————————————————————————————————————————————————————————————————————————————
def test_as_rotas(meta):
    c = TestClient(main.app)
    assert c.get('/avisos/whatsapp').json()['ligado'] is False
    r = c.post('/avisos/whatsapp', json={'chave': CHAVE, 'telefone': '111', 'conta': '222', 'numero': '123'})
    assert r.status_code == 400 and 'DDD' in r.json()['motivo']
    assert c.post('/avisos/whatsapp', json={'chave': CHAVE, 'telefone': '111', 'conta': '222', 'numero': NOVE}).json()['ligado']
    assert c.post('/avisos/whatsapp/testar').json()['em_ingles'] is False
    assert c.put('/avisos/whatsapp', json={'escolhidos': ['ok']}).json()['escolhidos'] == ['ok']
    assert c.delete('/avisos/whatsapp').json() == {'ligado': False, 'quais': whatsapp.QUAIS}
    assert banco.ajuste('whatsapp') is None
