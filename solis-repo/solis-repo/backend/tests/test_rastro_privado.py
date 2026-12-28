"""O que é privado não pode sobrar legível no arquivo do banco — nem no índice de busca,
nem no que já foi apagado. Conferido nos bytes do arquivo, e não pela consulta."""
from pathlib import Path

from solis import banco

RECHEIO = [(None, f'Trecho comum numero {i} sobre jardinagem e plantas') for i in range(60)]


def no_arquivo(palavra: str) -> bool:
    banco._con().execute('PRAGMA wal_checkpoint(TRUNCATE)')
    p = Path(banco.caminho_padrao())
    return any(palavra.encode() in f.read_bytes() for f in p.parent.glob(p.name + '*'))


def memoria(texto, **k):
    return banco.adicionar_memoria(texto, 'Geral', False, None, **k)


def test_memoria_que_nasce_privada_ou_e_apagada():
    for i in range(30):
        memoria(f'Fato {i} sobre jardinagem')
    memoria('Tem yzebra', privada=True)
    comum = memoria('Tem xgirafa')
    assert no_arquivo('xgirafa') and not no_arquivo('yzebra')
    banco.apagar_memoria(comum)
    assert not no_arquivo('xgirafa')


def test_documento_que_vira_privado_ou_e_apagado():
    banco.adicionar_documento('outros.txt', 'nota', None, 10, 'h0', RECHEIO)
    a = banco.adicionar_documento('a.txt', 'nota', None, 10, 'h1', [(None, 'o laudo fala de xzebra')])
    b = banco.adicionar_documento('b.txt', 'nota', None, 10, 'h2', [(None, 'a nota fala de zgirafa')])
    assert no_arquivo('xzebra') and no_arquivo('zgirafa')
    banco.marcar_documento_privado(a, True)
    assert not no_arquivo('xzebra')
    banco.apagar_documento(b)
    assert not no_arquivo('zgirafa')


def test_o_que_ja_tinha_sobrado_sai_na_migracao():
    c = banco._con()
    c.execute("INSERT INTO trechos_fts(trechos_fts, rank) VALUES ('secure-delete', 0)")
    c.commit()
    banco.adicionar_documento('outros.txt', 'nota', None, 10, 'h0', RECHEIO)
    a = banco.adicionar_documento('a.txt', 'nota', None, 10, 'h1', [(None, 'o laudo fala de xzebra')])
    banco.marcar_documento_privado(a, True)
    assert no_arquivo('xzebra')  # o defeito, como era
    c.executescript(next(m for m in banco.MIGRACOES if "'secure-delete'" in m))
    assert not no_arquivo('xzebra')
    assert len(banco._con().execute("SELECT rowid FROM trechos_fts WHERE trechos_fts MATCH 'jardinagem'").fetchall()) == 60
