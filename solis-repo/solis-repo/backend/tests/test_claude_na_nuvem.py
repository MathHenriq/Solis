"""O Claude respondendo no servidor com a assinatura dele: o token do `claude setup-token` (cerebros.CLAUDE_NUVEM)."""
import sqlite3
import time
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from solis import banco, cerebros, main, uso

INSTALADO = cerebros.instalado  # o de verdade: o conftest desliga os cérebros em cada teste
TOKEN = 'sk-ant-oat01-de-mentira'
SENHA = 'senha-do-servidor-de-teste-123456'


@pytest.fixture
def servidor(monkeypatch, tmp_path):
    monkeypatch.setenv('SOLIS_SERVIDOR', '1')
    monkeypatch.setenv('SOLIS_TOKEN', SENHA)
    monkeypatch.setattr(cerebros.Path, 'home', lambda: tmp_path / 'casa')  # sem login nenhum nela
    monkeypatch.setattr(cerebros, '_executavel', lambda nome: '/bin/claude' if nome == 'claude' else None)
    monkeypatch.setattr(cerebros, 'instalado', INSTALADO)
    return TestClient(main.app, headers={'Authorization': f'Bearer {SENHA}'})


def do_claude(r):
    return next(c for c in r.json()['cerebros'] if c['nome'] == 'claude')


def test_o_token_entra_selado_e_so_o_cli_recebe(servidor, monkeypatch):
    assert do_claude(servidor.get('/cerebros'))['instalado'] is False  # há o CLI, falta a conta
    perguntou = []

    async def confere(token):
        perguntou.append(token)
    monkeypatch.setattr(cerebros, 'conferir_token_do_claude', confere)
    r = servidor.put('/cerebros/claude/chave', json={'chave': f' {TOKEN[:12]}\n{TOKEN[12:]} '})  # o terminal quebra a linha
    c = do_claude(r)
    assert perguntou == [TOKEN] and c['instalado'] and c['token']['vale_ate'] == (date.today() + timedelta(days=365)).isoformat()
    assert TOKEN not in r.text
    assert cerebros.ambiente_do_claude() == {'CLAUDE_CODE_OAUTH_TOKEN': TOKEN}
    assert TOKEN not in str(sqlite3.connect(banco.arquivo()).execute('SELECT valor FROM ajustes').fetchall())
    assert do_claude(servidor.delete('/cerebros/claude/chave'))['instalado'] is False


def test_chave_da_api_e_token_recusado_nao_entram(servidor, monkeypatch):
    async def recusa(_):
        raise cerebros.CerebroFalhou('401 OAuth access token is invalid.')
    monkeypatch.setattr(cerebros, 'conferir_token_do_claude', recusa)
    r = servidor.put('/cerebros/claude/chave', json={'chave': 'sk-ant-api03-essa-cobra-a-parte'})
    assert r.status_code == 400 and 'setup-token' in r.json()['detalhe']
    r = servidor.put('/cerebros/claude/chave', json={'chave': TOKEN})
    assert r.status_code == 400 and '401' in r.json()['detalhe'] and cerebros.token_do_claude() is None


def test_no_pc_o_token_nao_e_usado():
    cerebros.guardar_token_do_claude(TOKEN)
    assert cerebros.ambiente_do_claude() == {}
    assert TestClient(main.app).put('/cerebros/claude/chave', json={'chave': TOKEN}).status_code == 404


def test_a_cota_vem_das_respostas_se_o_usage_nao_diz(monkeypatch):
    monkeypatch.setattr(uso, '_ditas', {})
    monkeypatch.setattr(uso, '_cache', {'quando': 0.0, 'dados': None})

    async def sem_permissao():
        return {'plano': None, 'texto': 'Usage is not available'}
    monkeypatch.setattr(uso, '_perguntar', sem_permissao)
    import asyncio
    with pytest.raises(uso.UsoIndisponivel):
        asyncio.run(uso.ler())
    logo = int(time.time()) + 3600
    uso.anotar(SimpleNamespace(rate_limit_type='five_hour', status='allowed_warning', utilization=0.83, resets_at=logo))
    uso.anotar(SimpleNamespace(rate_limit_type='seven_day', status='rejected', utilization=None, resets_at=int(time.time()) - 5))  # já voltou
    uso.anotar(SimpleNamespace(rate_limit_type='outra', status='allowed', utilization=0.1, resets_at=logo))
    r = asyncio.run(uso.ler())
    assert [(c['tipo'], c['usado']) for c in r['cotas']] == [('sessao', 83)] and r['cotas'][0]['volta']
