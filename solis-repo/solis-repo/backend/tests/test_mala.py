"""A mala (mala.py): o Solis inteiro sai de uma máquina e chega noutra."""
import base64
import json
import sqlite3

import pytest

from solis import banco, cofre, juntar, mala, skills

SENHA = 'uma-senha-de-teste-bem-comprida'


@pytest.fixture
def maquinas(tmp_path, monkeypatch):
    """Duas máquinas, cada uma com a sua pasta e a sua chave do cofre."""
    def ir(qual: str):
        pasta = tmp_path / qual
        pasta.mkdir(exist_ok=True)
        monkeypatch.setenv('SOLIS_BANCO', str(pasta / 'solis.db'))
        monkeypatch.setenv('SOLIS_COFRE_ARQUIVO', str(pasta / 'cofre.chave'))
        monkeypatch.setattr(skills, '_casa', lambda: pasta / 'casa')
        banco.usar(pasta / 'solis.db')
        return pasta
    return ir


def encher(pasta):
    conversa = banco.nova_conversa()
    m = banco.adicionar(conversa, 'pessoa', 'O exame é na sexta', privada=True)
    banco.adicionar(conversa, 'solis', 'Anotado.')
    banco.adicionar_memoria('Prefere café sem açúcar', 'gostos', False, conversa)
    banco.adicionar_memoria('Tem consulta todo mês', 'saude', False, conversa, privada=True)
    banco.guardar_ajuste('chave:groq', cofre.selar('gsk-de-mentira'))
    banco.guardar_ajuste('whatsapp', {'token': cofre.selar('meta-de-mentira'), 'numero': 'x'})
    banco.guardar_ajuste('servidor', {'endereco': 'https://nuvem', 'token': cofre.selar('t' * 30)})
    banco.guardar_ajuste('pastas_autorizadas', ['C:\\Users\\alguem\\Documentos'])
    anexo = pasta / 'trabalho' / 'anexos' / '2026-12-31' / 'ab-foto.png'
    anexo.parent.mkdir(parents=True)
    anexo.write_bytes(b'imagem')
    (pasta / 'trabalho' / 'node_modules').mkdir()
    (pasta / 'trabalho' / 'node_modules' / 'lixo.js').write_text('x')
    skill = pasta / 'casa' / '.claude' / 'skills' / 'resumir' / 'SKILL.md'
    skill.parent.mkdir(parents=True)
    skill.write_text('como resumir', encoding='utf-8')
    banco.guardar_anexos(m, [{'nome': 'foto.png', 'caminho': str(anexo), 'tipo': 'image/png', 'tamanho': 6}])
    return conversa, str(anexo)


def test_tudo_chega_do_outro_lado_e_o_privado_abre_la(maquinas, tmp_path):
    pc = maquinas('pc')
    conversa, anexo_do_pc = encher(pc)
    antes = mala.contagem()
    feito = mala.fazer(tmp_path / 'tudo.mala', SENHA, de='pc')
    assert feito['linhas'] == antes and feito['nao_abriram'] == 0 and 'chave' not in feito

    nuvem = maquinas('nuvem')
    banco.guardar_ajuste('push_vapid', {'publica': 'da nuvem'})
    r = mala.instalar(tmp_path / 'tudo.mala', SENHA)
    assert r['linhas'] == antes == mala.contagem() and r['nao_abriram'] == 0
    assert [m['texto'] for m in banco.mensagens(conversa)] == ['O exame é na sexta', 'Anotado.']
    assert {m['texto'] for m in banco.memorias()} == {'Prefere café sem açúcar', 'Tem consulta todo mês'}
    assert cofre.abrir(banco.ajuste('chave:groq')) == 'gsk-de-mentira'
    assert cofre.abrir(banco.ajuste('whatsapp')['token']) == 'meta-de-mentira'
    # Selado com a chave de lá, no disco também.
    cru = sqlite3.connect(nuvem / 'solis.db').execute('SELECT texto FROM mensagens WHERE privada = 1').fetchone()[0]
    assert cofre.selado(cru) and 'exame' not in cru
    # O que é só do PC não vem, e o que é da nuvem fica.
    assert banco.ajuste('servidor') is None and banco.ajuste('pastas_autorizadas') is None
    assert banco.ajuste('push_vapid') == {'publica': 'da nuvem'}
    # Os arquivos, no lugar daqui, e o caminho que ficou escrito nas respostas antigas também acha.
    assert (nuvem / 'trabalho' / 'anexos' / '2026-12-31' / 'ab-foto.png').read_bytes() == b'imagem'
    assert not (nuvem / 'trabalho' / 'node_modules').exists()
    assert (nuvem / 'casa' / '.claude' / 'skills' / 'resumir' / 'SKILL.md').exists()
    caminho = banco._con().execute('SELECT caminho FROM anexos').fetchone()[0]
    assert caminho == str(nuvem / 'trabalho' / 'anexos' / '2026-12-31' / 'ab-foto.png') == mala.aqui(anexo_do_pc)
    # A busca acha o aberto e não guarda o privado em claro.
    indice = [l[0] for l in banco._con().execute("SELECT texto FROM memorias_fts WHERE memorias_fts MATCH 'café'")]
    assert indice == ['Prefere café sem açúcar']
    # O que estava na nuvem ficou guardado ao lado.
    assert list(nuvem.glob('solis.db.antes-v*'))


def test_juntar_depois_da_mudanca_nao_traz_em_dobro(maquinas, tmp_path, monkeypatch):
    from solis import psia
    monkeypatch.setattr(psia, 'LIBERADOS', ['groq'])
    encher(maquinas('pc'))
    mala.fazer(tmp_path / 'tudo.mala', SENHA, de='pc')
    pacote = juntar.exportar()
    maquinas('nuvem')
    mala.instalar(tmp_path / 'tudo.mala', SENHA)
    antes = mala.contagem()
    assert not any(juntar.importar(pacote).values()) and mala.contagem() == antes


def test_a_copia_da_nuvem_volta_igual_noutra_maquina(maquinas, tmp_path):
    encher(maquinas('nuvem'))
    banco.guardar_ajuste('push_vapid', {'publica': 'a de sempre'})
    mala.fazer(tmp_path / 'c.mala', SENHA)
    maquinas('outra')
    mala.instalar(tmp_path / 'c.mala', SENHA)
    assert banco.ajuste('push_vapid') == {'publica': 'a de sempre'}
    assert banco.ajuste('servidor')['endereco'] == 'https://nuvem'  # cópia é cópia: nada some


def test_senha_errada_mexida_ou_cortada_nao_entra(maquinas, tmp_path):
    encher(maquinas('pc'))
    (tmp_path / 'pc' / 'trabalho' / 'grande.bin').write_bytes(__import__('os').urandom(2_500_000))  # mais de um pedaço
    boa = tmp_path / 'boa.mala'
    mala.fazer(boa, SENHA, de='pc')
    dados = boa.read_bytes()
    assert len(dados) > 2 * mala.PEDACO and b'exame' not in dados
    assert mala.conferir(boa, SENHA)['de'] == 'pc'
    maquinas('nuvem')
    ruim = tmp_path / 'ruim.mala'
    for conteudo, senha, diz in (
        (dados, 'outra-senha-bem-comprida-tambem', 'não abre'),
        (dados[:-1], SENHA, 'cortada'),
        (dados[:len(mala.MARCA) + 23 + mala.PEDACO + mala.SELO], SENHA, 'cortada'),  # cortada certinho no fim de um pedaço
        (dados[:1_500_000] + bytes([dados[1_500_000] ^ 1]) + dados[1_500_001:], SENHA, 'cortada'),
        (b'PK qualquer coisa', SENHA, 'não é uma cópia'),
    ):
        ruim.write_bytes(conteudo)
        with pytest.raises(mala.MalaRuim, match=diz):
            mala.instalar(ruim, senha)
    assert not any(n for t, n in mala.contagem().items() if t != 'agentes')  # os de fábrica


def test_copia_de_um_solis_mais_novo_e_recusada(maquinas, tmp_path, monkeypatch):
    encher(maquinas('pc'))
    mala.fazer(tmp_path / 'c.mala', SENHA)
    maquinas('nuvem')
    monkeypatch.setattr(banco, 'MIGRACOES', banco.MIGRACOES[:-1])
    with pytest.raises(mala.MalaRuim, match='mais novo'):
        mala.instalar(tmp_path / 'c.mala', SENHA)


def test_caminho_do_windows_vira_o_da_nuvem(tmp_path):
    de = r'C:\Users\alguem\AppData\Local\Solis'
    assert mala._traduzido(de + r'\trabalho\conta.html', de, tmp_path) == str(tmp_path / 'trabalho' / 'conta.html')
    assert mala._traduzido(r'C:\Windows\x.html', de, tmp_path) is None
    assert mala._traduzido(de + r'\..\..\x.html', de, tmp_path) is None


def test_o_que_foi_selado_no_windows_troca_de_chave_no_meio_de_um_json(tmp_path):
    c = sqlite3.connect(tmp_path / 'x.db')
    c.execute('CREATE TABLE t (id INTEGER PRIMARY KEY, j TEXT)')
    do_windows = 'cofre:v1:' + base64.b64encode(b'segredo').decode()
    c.execute('INSERT INTO t (j) VALUES (?)', (json.dumps({'a': do_windows, 'b': 'nada'}),))
    abrir, selar = mala._da_mala(b'k' * 32)
    r = mala._trocar_selos(c, lambda v: base64.b64decode(v[9:]).decode(), selar)
    j = json.loads(c.execute('SELECT j FROM t').fetchone()[0])
    assert r == (1, 0) and j['b'] == 'nada' and abrir(j['a']) == 'segredo'
