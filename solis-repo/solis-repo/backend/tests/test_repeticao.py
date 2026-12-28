"""O compromisso que se repete (repeticao.py): a frase, os dias e as mudanças."""
import datetime as dt

import pytest

from solis import repeticao as r

TER = '2026-12-29'  # terça


@pytest.mark.parametrize('frase, dito', [
    ('toda terça às 19h tenho treino', 'toda terça'),
    ('Tenho inglês toda terça e quinta às 20h', 'toda terça e quinta'),
    ('toda segunda, quarta e sexta tem academia', 'toda segunda, quarta e sexta'),
    ('treino às terças e quintas', 'toda terça e quinta'),
    ('todas as segundas-feiras às 9h', 'toda segunda'),
    ('todo sábado e domingo', 'todo sábado e domingo'),
    ('todo fim de semana', 'todo sábado e domingo'),
    ('reunião de segunda a sexta às 9h', 'dias úteis'),
    ('daily todo dia útil', 'dias úteis'),
    ('todo dia às 7h tomo remédio', 'todo dia'),
    ('todo dia 7h', 'todo dia'),
    ('todos os dias', 'todo dia'),
    ('todo dia 10 tenho reunião', 'todo dia 10'),
    ('dia 5 de cada mês', 'todo dia 5'),
    ('terapia terça sim, terça não', 'a cada 2 semanas, na terça'),
    ('a cada 15 dias na quinta', 'a cada 2 semanas, na quinta'),
    ('a cada três semanas', 'a cada 3 semanas, na terça'),
    ('toda semana', 'toda terça'),
    ('toda semana na sexta', 'toda sexta'),
    ('todo mês', 'todo dia 29'),
    ('todo ano', 'todo ano'),
    ('toda primeira segunda do mês', 'toda primeira segunda do mês'),
    ('todo último sábado do mês', 'todo último sábado do mês'),
])
def test_a_frase_vira_regra_e_volta(frase, dito):
    regra = r.ler(frase, TER)
    assert r.dizer(regra) == dito
    assert r.ler(dito, TER) == regra


@pytest.mark.parametrize('frase', [
    'terça às 19h tenho treino', 'na terça e na quinta tenho reunião', 'trabalhei o dia todo', 'todo o dia',
    'todo mundo vai na segunda', 'toda hora ele liga', 'a segunda reunião do mês', 'reunião dia 10', '',
])
def test_o_que_nao_repete(frase):
    assert r.ler(frase, TER) is None


def test_ate_quando():
    hoje = dt.date(2026, 12, 28)
    assert r.ate_dito('toda terça até 30/06', hoje) == '2027-06-30'
    assert r.ate_dito('toda terça até junho', hoje) == '2027-06-30'
    assert r.ate_dito('toda terça até 15 de março', hoje) == '2027-03-15'
    assert r.ate_dito('até o fim do ano', hoje) == '2026-12-31'
    assert r.ate_dito('das 9h até as 10h', hoje) is None


def test_os_dias():
    def dias(frase, desde, de, ate, **k):
        return r.dias_entre(r.ler(frase, desde), desde, k.get('fim'), k.get('sem', []), de, ate)
    assert dias('toda terça e quinta', TER, '2026-12-01', '2027-01-08') == [TER, '2026-12-31', '2027-01-05', '2027-01-07']
    assert dias('a cada 2 semanas', TER, TER, '2027-01-31') == [TER, '2027-01-12', '2027-01-26']
    assert dias('todo dia 31', '2027-01-31', '2027-01-01', '2027-04-30') == ['2027-01-31', '2027-02-28', '2027-03-31', '2027-04-30']
    assert dias('toda primeira segunda do mês', TER, TER, '2027-03-31') == ['2027-01-04', '2027-02-01', '2027-03-01']
    assert dias('todo último sábado do mês', TER, TER, '2027-02-28') == ['2027-01-30', '2027-02-27']
    assert dias('todo ano', '2028-02-29', '2029-01-01', '2029-12-31') == ['2029-02-28']
    assert dias('todo dia', TER, TER, '2027-01-02', fim='2026-12-31', sem=['2026-12-30']) == [TER, '2026-12-31']


def test_o_comeco_e_a_mudanca_de_dia():
    assert r.primeira(r.ler('toda terça'), '2026-12-30') == '2027-01-05'
    assert r.primeira(r.ler('a cada 2 semanas na terça'), '2026-12-30') == '2027-01-05'
    assert r.dizer(r.acompanhar(r.ler('toda terça'), TER, '2026-12-30')) == 'toda quarta'
    assert r.dizer(r.acompanhar(r.ler('todo dia 10'), '2027-01-10', '2027-01-12')) == 'todo dia 12'
    assert r.dizer(r.acompanhar(r.ler('toda terça e quinta'), TER, '2026-12-30')) == 'toda terça e quinta'
