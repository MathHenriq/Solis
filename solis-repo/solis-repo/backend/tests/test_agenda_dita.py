"""A agenda dita, lida em código (agenda_dita.py, 31/12/2026)."""
import asyncio
import datetime as dt

import pytest
from fastapi.testclient import TestClient

from solis import agenda_dita, assuntos, banco, corpo, fala, main, rapidas, repeticao

AGORA = dt.datetime(2026, 12, 31, 14, 0)  # uma quinta


@pytest.fixture
def agenda():
    banco.adicionar_compromisso('Treino', '2027-01-05', '19:00', repete=repeticao.ler('toda terça e quinta', '2027-01-05'))
    banco.adicionar_compromisso('Reunião com a Bia', '2027-01-06', '10:00')
    banco.adicionar_compromisso('Reunião com o orientador', '2027-01-08', '14:00')
    banco.adicionar_compromisso('Dentista', '2027-01-15', '15:00', privado=True)
    banco.adicionar_tarefa('Pagar a conta de luz', '2027-01-05')
    banco.adicionar_tarefa('Ligar pro João', '2027-01-04', '09:00')


def dizer(frase: str) -> str | None:
    r = rapidas.responder(frase, AGORA)
    if r and r.get('faz'):
        r['faz'](None)
    return r and r['texto']


def na_agenda(de='2026-12-31', ate='2027-12-31') -> list[tuple]:
    return [(c['titulo'], c['dia'], c['hora']) for c in banco.compromissos(de, ate)]


@pytest.mark.parametrize('frase, titulo, dia, hora', [
    ('marca reunião com a Bia quarta às 10h', 'Reunião com a Bia', '2027-01-06', '10:00'),
    ('Solis, marca dentista sexta que vem às 15h', 'Dentista', '2027-01-08', '15:00'),
    ('coloca na agenda dentista dia 12 às 14h30', 'Dentista', '2027-01-12', '14:30'),
    ('agenda call com o João Pedro amanhã às 9 da manhã', 'Call com o João Pedro', '2027-01-01', '09:00'),
    ('reunião com o João amanhã às 3 da tarde', 'Reunião com o João', '2027-01-01', '15:00'),
    ('marca jantar hoje às 20h', 'Jantar', '2026-12-31', '20:00'),
    ('marca prova de estatística 15/02 às 8h', 'Prova de estatística', '2027-02-15', '08:00'),
    ('marca aniversário da minha mãe dia 20 de março', 'Aniversário da minha mãe', '2027-03-20', None),
    ('marca reunião com a Bia segunda às 10h e meia', 'Reunião com a Bia', '2027-01-04', '10:30'),
    ('marca consulta com o Dr. Paulo dia 5 às 11h', 'Consulta com o Dr. Paulo', '2027-01-05', '11:00'),
    ('pode marcar almoço com o Pedro depois de amanhã ao meio-dia?', 'Almoço com o Pedro', '2027-01-02', '12:00'),
])
def test_marca(frase, titulo, dia, hora):
    dito = dizer(frase)
    assert na_agenda() == [(titulo, dia, hora)]
    assert dito.startswith('Na agenda: ') and (dia == '2026-12-31' or f'({dia[8:]}/{dia[5:7]})' in dito)


def test_marca_o_que_se_repete():
    assert dizer('inglês toda quarta às 18h30') == 'Na agenda: inglês, toda quarta às 18h30, a partir de quarta (06/01).'
    assert [c['dia'] for c in banco.compromissos('2027-01-01', '2027-01-20')] == ['2027-01-06', '2027-01-13', '2027-01-20']


@pytest.mark.parametrize('frase', [
    'marca reunião com a Bia', 'marca reunião com a Bia semana que vem', 'reunião com o João amanhã às 15h foi cancelada', 'quero marcar minha posição nesse debate amanhã',
    'fui no dentista sexta às 15h', 'marca reunião das 14h às 16h sexta', 'marca reunião sexta às 10h e manda o link pra Bia', 'treino toda terça até junho às 19h',
    'marca dia 32 dentista às 10h', 'anota que eu gosto de café amanhã', 'marca no calendário a viagem de 10 a 15 de janeiro', 'dentista sexta às 15h?', 'marca almoço hoje ao meio-dia',
    'marca uma reunião de 30 minutos com a Bia amanhã às 10h', 'marca uma call com ele amanhã às 10h, ele prefere de manhã',
    'cancela a assinatura da netflix', 'cancela a reunião', 'apaga o treino de terça', 'muda de assunto', 'muda a reunião pra sexta', 'passa a reunião com a Bia pra ontem',
    'terminei o livro', 'já paguei o mercado', 'o que eu tenho de roupa pra lavar?', 'quando é a reunião com a Bia?', 'o que eu tenho dia 45?',
])
def test_o_que_nao_se_le_inteiro_vai_pro_cerebro(agenda, frase):
    antes = na_agenda()
    assert dizer(frase) is None and na_agenda() == antes


@pytest.mark.parametrize('frase, dito', [
    ('o que eu tenho marcado pra semana que vem?', 'Semana que vem: terça (05/01), treino às 19h; quarta (06/01), reunião com a Bia às 10h; quinta (07/01), treino às 19h; '
                                                   'sexta (08/01), reunião com o orientador às 14h.'),
    ('o que eu tenho quarta?', 'Quarta (06/01) você tem reunião com a Bia às 10h.'),
    ('o que eu tenho marcado essa semana?', 'Até domingo: nada na agenda.'),
    ('tenho alguma coisa sexta?', 'Nada na agenda amanhã.'),
    ('qual a minha agenda de terça?', 'Terça (05/01) você tem treino às 19h.'),
])
def test_ver(agenda, frase, dito):
    assert dizer(frase) == dito


def test_ver_o_que_e_privado_sai_selado(agenda):
    assert rapidas.responder('o que eu tenho dia 15?', AGORA)['privada']


def test_cancela(agenda):
    assert dizer('cancela a reunião com a Bia') == 'Desmarcado: reunião com a Bia, quarta (06/01) às 10h.'
    assert dizer('cancela o treino do dia 7') == 'Desmarcado: treino, quinta (07/01) às 19h. Os outros (toda terça e quinta) continuam.'
    assert na_agenda(ate='2027-01-12') == [('Treino', '2027-01-05', '19:00'), ('Reunião com o orientador', '2027-01-08', '14:00'), ('Treino', '2027-01-12', '19:00')]
    dizer('cancela todos os treinos')
    assert not [t for t, _, _ in na_agenda() if t == 'Treino']


def test_so_ler_nao_mexe_em_nada(agenda):
    antes = na_agenda()
    rapidas.responder('cancela a reunião com a Bia', AGORA), rapidas.responder('marca jantar hoje às 20h', AGORA)
    assert na_agenda() == antes


def test_remarca(agenda):
    assert dizer('passa a reunião com a Bia pra quinta às 11h') == 'Remarcado: reunião com a Bia, agora quinta (07/01) às 11h.'
    assert dizer('muda o treino de terça pra quarta') == 'Remarcado: treino, agora quarta (06/01) às 19h. Os outros (toda terça e quinta) continuam como estavam.'
    assert na_agenda(ate='2027-01-07') == [('Treino', '2027-01-06', '19:00'), ('Reunião com a Bia', '2027-01-07', '11:00'), ('Treino', '2027-01-07', '19:00')]


def test_marcar_de_novo_nao_duplica_e_avisa_o_que_bate_no_horario(agenda):
    assert dizer('marca reunião com a Bia quarta às 10h') == 'Já está na agenda: reunião com a Bia, quarta (06/01) às 10h.'
    assert dizer('marca café com o Léo quarta às 10h').endswith('Nesse horário você já tem reunião com a Bia.')


def test_tarefas(agenda):
    assert dizer('risca a conta de luz') == 'Feito: pagar a conta de luz. Risquei da lista.'
    banco.adicionar_tarefa('Renovar a CNH')
    assert dizer('já renovei a CNH') == 'Risquei da lista: renovar a CNH.' and dizer('já liguei pra Bia') is None
    assert dizer('cancela o lembrete de ligar pro João') == 'Apaguei: ligar pro João.'
    assert banco.tarefas_abertas(9) == []


def test_ja_paguei_risca_e_oferece_o_gasto(agenda):
    assert dizer('já paguei a luz') == 'Risquei da lista: pagar a conta de luz. Se quiser lançar o gasto, me diz o valor.'
    assert dizer('já paguei a conta de luz') is None  # riscada, não há mais do que falar


def test_dois_pedidos_de_agenda():
    r = rapidas.responder('marca dentista sexta que vem às 15h e me lembra de levar o exame sexta que vem às 14h', AGORA)
    assert [x['tipo'] for x in r['varios']] == ['agenda', 'lembrete']


def test_na_conversa_guarda_e_responde_sem_cerebro(monkeypatch):
    with TestClient(main.app, client=('127.0.0.1', 5000)) as c:
        conversa = c.post('/conversas').json()['id']
        amanha = dt.date.today() + dt.timedelta(days=1)
        r = c.post(f'/conversas/{conversa}/mensagens', json={'texto': 'marca reunião com a Bia amanhã às 10h', 'voz': True})
        assert 'Na agenda: reunião com a Bia, amanhã' in r.text
        assert na_agenda(ate=amanha.isoformat()) == [('Reunião com a Bia', amanha.isoformat(), '10:00')]


# — Pelo cérebro ————————————————————————————————————————————————————————————————————————————————————————————————

def usar(nome: str, **args) -> str:
    f = next(f for f in corpo.DO_SOLIS if f.nome == nome)
    return asyncio.run(f.rodar(args, None) if f.contexto else f.rodar(args))


def test_o_modelo_nao_marca_no_passado():
    """A Groq mandou "quarta" como 03/01/2026, e a reunião foi parar um ano atrás."""
    ontem = (dt.date.today() - dt.timedelta(days=362)).isoformat()
    for saida in (usar('marcar_compromisso', titulo='Reunião', dia=ontem, hora='10:00', onde=''), usar('criar_lembrete', texto='Pagar', dia=ontem, hora='')):
        assert 'já passou' in saida and assuntos.recusou(saida)
    assert banco.compromissos('2020-01-01', '2030-01-01') == [] and banco.tarefas_abertas(9) == []


def test_o_modelo_remarca_e_mexe_nas_tarefas():
    d = [(dt.date.today() + dt.timedelta(days=n)).isoformat() for n in (3, 4)]
    dito = agenda_dita.dia_dito(d[1], dt.date.today())
    banco.adicionar_compromisso('Reunião com a Bia', d[0], '10:00')
    banco.adicionar_tarefa('Pagar a conta de luz', d[0]), banco.adicionar_tarefa('Ligar pro João')
    assert usar('remarcar_compromisso', titulo='reunião Bia', novo_dia=d[1], nova_hora='11:00') == f'Remarcado: Reunião com a Bia, agora {dito} às 11h.'
    assert [(c['dia'], c['hora']) for c in banco.compromissos(d[0], d[1])] == [(d[1], '11:00')]
    assert assuntos.recusou(usar('remarcar_compromisso', titulo='reunião Bia'))
    assert usar('mudar_tarefa', texto='conta de luz', acao='adiar', dia=d[1]) == f'Adiada: Pagar a conta de luz, pra {dito}.'
    assert usar('mudar_tarefa', texto='conta de luz', acao='concluir') == 'Feito: Pagar a conta de luz. Risquei da lista.'
    assert assuntos.recusou(usar('mudar_tarefa', texto='academia', acao='concluir'))
    assert [t['texto'] for t in banco.tarefas_abertas(9)] == ['Ligar pro João']


@pytest.mark.parametrize('texto, dito', [
    ('Na agenda: reunião com a Bia, quarta (06/01) às 10h.', 'Na agenda: reunião com a Bia, quarta, 6 de janeiro às 10h.'),
    ('Fica para 01/02/2027.', 'Fica para primeiro de fevereiro de 2027.'), ('Use 1/2 xícara de leite.', 'Use 1/2 xícara de leite.'),
])
def test_a_data_na_voz(texto, dito):
    assert fala.limpar(texto) == dito
