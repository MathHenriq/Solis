"""O pedido que se repete vira proposta de skill (solis/repetidos.py)."""
import datetime as dt
import json
import random
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from solis import banco, main, notas, repetidos, skills

DADOS = json.loads((Path(__file__).parent / 'dados' / 'repetidos.json').read_text(encoding='utf-8'))
AGORA = dt.datetime(2027, 1, 20, 9, 0)


@pytest.fixture(autouse=True)
def sem_skills(monkeypatch):
    monkeypatch.setattr(skills, 'listar', lambda: [])


def conta(texto: str, dia: int = 1, conversa: int | None = None, etapas: list | None = None, privada: bool = False, resposta: str = 'Pronto: **assim**.') -> int:
    c = conversa or banco.nova_conversa()
    m = banco.adicionar(c, 'pessoa', texto, criada=f'2027-01-{dia:02d}T12:00:00+00:00', privada=privada)
    r = banco.adicionar(c, 'solis', resposta)
    if etapas:
        banco.guardar_etapas(r, etapas)
    return m


def tres(i: int = 0, **k) -> list[int]:
    return [conta(t, dia, **k) for dia, t in enumerate(DADOS['repete'][i], 3)]


def test_acha_so_o_que_se_repete():
    """Cinco pedidos explicados três vezes cada, no meio de 21 que não se repetem."""
    falas = [{'texto': t, 'grupo': k, 'criada': f'2027-01-{d:02d}'} for k, g in enumerate(DADOS['repete']) for d, t in enumerate(g, 1)]
    falas += [{'texto': t, 'grupo': None, 'criada': f'2027-01-{i % 9 + 1:02d}'} for i, t in enumerate(DADOS['nao_repete'])]
    for semente in range(5):
        random.Random(semente).shuffle(falas)
        achados = repetidos.grupos([{**f, 'conversa': i} for i, f in enumerate(falas)])
        assert all(len({f['grupo'] for f in g}) == 1 for g in achados) and sorted(g[0]['grupo'] for g in achados) == [0, 1, 2, 3, 4]


def test_propoe_uma_vez_com_a_citacao_e_o_botao():
    tres()
    assert notas.checar(AGORA) >= 1
    with TestClient(main.app) as c:
        n = next(x for x in c.get('/notas').json()['notas'] if x['chave'].startswith('skill:'))
        assert '3 vezes' in n['texto'] and 'capítulo' not in n['texto'] and n['citacao'] == DADOS['repete'][0][2] and n['acao'] == 'Criar a skill'
        texto = c.get(f'/notas/{n["id"]}/pedido').json()['texto']
        assert texto.startswith('Transforma isto numa skill') and all(t in texto for t in DADOS['repete'][0]) and 'Pronto: **assim**' in texto
        assert skills.QUANDO.search(texto)
        banco.ver_nota(n['id'])
        conta(DADOS['repete'][0][0], 15)
        assert not repetidos.notas(AGORA + dt.timedelta(hours=7))  # "Ok, vi" é um não, e pedir de novo não insiste
        outra = next(iter(banco._con().execute("SELECT id FROM notas WHERE chave NOT LIKE 'skill:%'")), None)
        assert outra is None or c.get(f'/notas/{outra[0]}/pedido').status_code == 404
        assert c.get('/notas/9999/pedido').status_code == 404


def test_o_que_nao_vira_proposta(monkeypatch):
    uso = [{'etapa': 'ferramenta', 'ferramenta': 'mcp__solis__agendar_tarefa', 'ok': True}]
    c = banco.nova_conversa()
    for dia, t in enumerate(DADOS['repete'][0], 3):
        conta(t, dia, conversa=c)            # insistiu na mesma conversa
    tres(1, privada=True)                     # privado
    tres(2, etapas=uso)                       # uma ferramenta já fez
    for t in DADOS['repete'][3]:
        conta(t, 5)                           # tudo no mesmo dia
    for dia, t in enumerate(DADOS['repete'][4], 1):
        banco.adicionar(banco.nova_conversa(), 'pessoa', t, criada=f'2026-10-{dia:02d}T12:00:00+00:00')  # velho
    assert repetidos.notas(AGORA) == []
    tres(0)
    monkeypatch.setattr(skills, 'listar', lambda: [{'nome': 'resumo-de-estatistica', 'descricao': 'Resume um capítulo do livro de estatística em tópicos, com exemplo em Python.'}])
    assert repetidos.notas(AGORA + dt.timedelta(hours=7)) == []


def test_confere_de_tempos_em_tempos():
    assert repetidos.notas(AGORA) == []
    tres()
    assert repetidos.notas(AGORA + dt.timedelta(hours=1)) == []
    assert repetidos.notas(AGORA + dt.timedelta(hours=7))


def test_a_conversa_que_virou_privada_leva_a_proposta():
    ids = tres()
    notas.checar(AGORA)
    for m in ids:
        banco.marcar_privada(m)
    with TestClient(main.app) as c:
        assert not [x for x in c.get('/notas').json()['notas'] if x['chave'].startswith('skill:')]
    assert repetidos.pedido('skill:1') is None
    assert 'estatística' not in json.dumps([banco.ajuste(repetidos.AJUSTE), [dict(l) for l in banco._con().execute('SELECT texto FROM notas')]], ensure_ascii=False)
