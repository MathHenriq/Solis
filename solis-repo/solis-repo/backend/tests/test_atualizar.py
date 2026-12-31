"""Atualizar o Solis por cima de um banco que já tem a vida dele dentro (31/12/2026)."""
import os
import sqlite3
import time

import pytest

from solis import banco

ANTES = 30  # a versão do main até 28/12/2026


@pytest.fixture
def antigo(tmp_path):
    caminho = tmp_path / 'antigo' / 'solis.db'
    caminho.parent.mkdir()
    c = sqlite3.connect(caminho)
    c.executescript(banco.ESQUEMA)
    for i, sql in enumerate(banco.MIGRACOES[:ANTES], start=1):
        c.executescript(f'BEGIN; {sql} PRAGMA user_version = {i}; COMMIT;')
    c.execute("INSERT INTO conversas (id, criada) VALUES (1, '2026-12-01T10:00:00')")
    c.execute("INSERT INTO mensagens (conversa, papel, texto, criada) VALUES (1, 'pessoa', 'a nota da loja', '2026-12-01T10:00:00')")
    c.commit()
    c.close()
    return caminho


def _versao(caminho):
    c = sqlite3.connect(caminho)
    try:
        return c.execute('PRAGMA user_version').fetchone()[0], [t for t, in c.execute('SELECT texto FROM mensagens')]
    finally:
        c.close()


def test_antes_de_mudar_o_formato_guarda_uma_copia(antigo):
    banco.usar(antigo)
    copia = antigo.with_name(f'solis.db.antes-v{ANTES}')
    assert _versao(antigo) == (len(banco.MIGRACOES), ['a nota da loja'])
    assert _versao(copia) == (ANTES, ['a nota da loja'])
    # Já atualizado: abrir de novo não faz outra, e o banco novo também não.
    banco.usar(antigo)
    banco.usar(antigo.parent / 'outro.db')
    assert [p.name for p in antigo.parent.glob('*antes*')] == [copia.name]
    # O que ele apagou não segue vivo na cópia: depois do prazo, ela some.
    velho = time.time() - (banco.COPIA_DIAS + 1) * 86400
    os.utime(copia, (velho, velho))
    banco.usar(antigo)
    assert not copia.exists() and _versao(antigo)[1] == ['a nota da loja']


def test_sem_conseguir_copiar_atualiza_do_mesmo_jeito(antigo, monkeypatch):
    monkeypatch.setattr(banco.os, 'replace', lambda *a: (_ for _ in ()).throw(OSError('disco cheio')))
    banco.usar(antigo)
    assert _versao(antigo) == (len(banco.MIGRACOES), ['a nota da loja']) and not list(antigo.parent.glob('*antes*'))
