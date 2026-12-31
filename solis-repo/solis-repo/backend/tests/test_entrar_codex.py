"""O login do Codex no servidor (entrar_codex.py), com um Codex de mentira que escreve o que o de verdade escreve."""
import os
import stat
import sys
import time

import pytest
from fastapi.testclient import TestClient

from solis import cerebros, entrar_codex, main

INSTALADO = cerebros.instalado
SENHA = 'senha-do-servidor-de-teste-123456'
# O texto e as cores do codex-rs/login/src/device_code_auth.rs (31/12/2026).
CODEX = '''#!{python}
import os, sys, time
if sys.argv[1:] != ['login', '--device-auth']: sys.exit('argumentos errados: ' + ' '.join(sys.argv[1:]))
modo = os.environ['CODEX_MENTIRA']
if modo == 'recusa':
    print('Error logging in with device code: device code login is not enabled', file=sys.stderr); sys.exit(1)
print("""
Welcome to Codex [v\\x1b[90m0.190.0\\x1b[0m]
\\x1b[90mOpenAI's command-line coding agent\\x1b[0m

Follow these steps to sign in with ChatGPT using device code authorization:

1. Open this link in your browser and sign in to your account
   \\x1b[94mhttps://auth.openai.com/codex/device\\x1b[0m

2. Enter this one-time code \\x1b[90m(expires in 15 minutes)\\x1b[0m
   \\x1b[94mABCD-12345\\x1b[0m
""", flush=True)
while not os.path.exists(os.environ['CODEX_HOME'] + '/autorizou'): time.sleep(0.02)
open(os.environ['CODEX_HOME'] + '/auth.json', 'w').write('segredo')
print('Successfully logged in', file=sys.stderr)
'''


@pytest.fixture
def servidor(monkeypatch, tmp_path):
    programa = tmp_path / 'codex'
    programa.write_text(CODEX.replace('{python}', sys.executable))
    programa.chmod(programa.stat().st_mode | stat.S_IEXEC)
    casa = tmp_path / 'casa-codex'
    casa.mkdir()
    monkeypatch.setenv('CODEX_HOME', str(casa))
    monkeypatch.setenv('CODEX_MENTIRA', 'certo')
    monkeypatch.setenv('SOLIS_SERVIDOR', '1')
    monkeypatch.setenv('SOLIS_TOKEN', SENHA)
    monkeypatch.setattr(cerebros, 'instalado', INSTALADO)
    monkeypatch.setattr(cerebros, '_executavel', lambda nome: str(programa) if nome == 'codex' else None)
    yield TestClient(main.app, headers={'Authorization': f'Bearer {SENHA}'})
    entrar_codex.sair()


pytestmark = pytest.mark.skipif(os.name == 'nt', reason='o servidor é Linux; o Codex de mentira é um script')


def do_codex(r):
    return next(c for c in r.json()['cerebros'] if c['nome'] == 'codex')


def test_ele_ve_o_codigo_autoriza_e_o_codex_passa_a_valer(servidor, tmp_path):
    c = do_codex(servidor.get('/cerebros'))
    assert c['entra'] and not c['instalado']  # há o programa, falta a conta
    r = servidor.post('/cerebros/codex/entrar').json()
    assert r == {'estado': 'esperando', 'link': 'https://auth.openai.com/codex/device', 'codigo': 'ABCD-12345'}
    assert servidor.post('/cerebros/codex/entrar').json() == r  # clicou de novo: o mesmo código, não outro
    (tmp_path / 'casa-codex' / 'autorizou').touch()
    fim = time.monotonic() + 5
    while (r := servidor.get('/cerebros/codex/entrar')) and r.json()['estado'] == 'esperando' and time.monotonic() < fim:
        time.sleep(0.05)
    assert r.json()['estado'] == 'entrou' and do_codex(r)['instalado'] and 'segredo' not in r.text
    assert not do_codex(servidor.delete('/cerebros/codex/entrar'))['instalado']


def test_a_recusa_chega_em_palavras(servidor, monkeypatch):
    monkeypatch.setenv('CODEX_MENTIRA', 'recusa')
    r = servidor.post('/cerebros/codex/entrar').json()
    assert r['estado'] == 'falhou' and 'not enabled' in r['motivo']


def test_no_pc_nao_existe():
    assert TestClient(main.app).post('/cerebros/codex/entrar').status_code == 404
