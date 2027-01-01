import os
import time

import pytest

# As horas dos testes são as do Brasil, onde o Solis roda; no Linux do GitHub e
# da nuvem o relógio é UTC, e as reuniões saíam 3 h depois.
if hasattr(time, 'tzset'):
    os.environ['TZ'] = 'America/Sao_Paulo'
    time.tzset()

from solis import banco, cerebros, ocr, ollama


@pytest.fixture(autouse=True)
def banco_temporario(tmp_path, monkeypatch):
    """Cada teste num SQLite próprio — nunca no banco de verdade do usuário.

    O SOLIS_BANCO também, e não só o banco.usar: o que fica "ao lado do banco"
    sai do banco.caminho_padrao() (o solis.log, a pasta dos cérebros, o perfil
    do navegador, o token do servidor) e o lançador dos MCP abre o arquivo por
    ele, sem o banco.usar. Visto em 02/12/2026: o teste do login dos MCP lia o
    cofre dos MCP no banco de verdade do Matheus e deixava o solis.log dele com
    as escutas dos testes."""
    monkeypatch.setenv('SOLIS_BANCO', str(tmp_path / 'solis.db'))
    monkeypatch.setenv('SOLIS_NAVEGADOR', 'nenhum')  # nenhum teste abre o navegador da máquina sem pedir (retrato.py)
    banco.usar(tmp_path / 'solis.db')


@pytest.fixture(autouse=True)
def ninguem_liberado(monkeypatch):
    """Os testes do privado foram escritos com a regra "só o PC lê", que continua existindo: é a
    lista vazia. O que vale de fábrica desde 31/12/2026 está em test_privado_na_nuvem.py."""
    from solis import psia
    monkeypatch.setattr(psia, 'LIBERADOS', [])


@pytest.fixture(autouse=True)
def sem_subida_de_verdade(monkeypatch):
    """`with TestClient(main.app)` roda a subida do servidor (main._vida): liga o
    log, o Ollama (se estiver parado), o Atlas pedindo aos cérebros, a voz gravando
    as frases, o PC ligando no servidor, os avisos do Windows. Nos testes a subida
    não faz nada; o teste que precisar dela chama main._vida direto."""
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def nada(_app):
        yield

    monkeypatch.setattr(main_mod().app.router, 'lifespan_context', nada)


@pytest.fixture(autouse=True)
def cofre_e_servidor_de_teste(monkeypatch, tmp_path):
    """A chave do cofre de arquivo (Linux) e o token do servidor ficam na pasta
    do teste; e nenhum teste herda o modo servidor de quem rodou antes."""
    from solis import nuvem
    monkeypatch.setenv('SOLIS_COFRE_ARQUIVO', str(tmp_path / 'cofre.chave'))
    monkeypatch.delenv('SOLIS_SERVIDOR', raising=False)
    monkeypatch.delenv('SOLIS_TOKEN', raising=False)
    monkeypatch.setattr(nuvem, 'arquivo_do_token', lambda: tmp_path / 'token')
    nuvem.esquecer()
    yield
    nuvem.esquecer()


@pytest.fixture(autouse=True)
def sem_amostras_vivas_de_verdade(monkeypatch, tmp_path):
    """Nenhum teste grava na pasta das amostras ao vivo do "Solis" do Matheus
    (main._guardar_amostra_viva): 22/11/2026, os sons sintéticos da escuta dos
    testes viraram 53 "chamadas ao vivo" lá, e o detector foi treinado em cima."""
    monkeypatch.setattr(main_mod(), 'AMOSTRAS_VIVAS', tmp_path / 'amostras-vivas')


def main_mod():
    from solis import main
    return main


@pytest.fixture(autouse=True)
def sem_modelos_de_lado():
    """O "modelo no limite, de lado até tal hora" (apis._lotados) não passa de um
    teste pro outro: sobrava, e o teste seguinte pedia a lista de modelos à rota dele."""
    from solis import apis
    apis._lotados.clear()
    yield
    apis._lotados.clear()


@pytest.fixture(autouse=True)
def sem_leitor_de_paginas(monkeypatch):
    """Nenhum teste pede página renderizada ao leitor de fora (web.py, r.jina.ai);
    o teste do leitor liga ele com o site simulado."""
    from solis import web
    monkeypatch.setattr(web, 'LEITOR_LIGADO', False)
    # As páginas lidas junto da busca (de outro laço de eventos) e os sites que recusaram.
    web._guardadas.clear()
    web._recusam.clear()


@pytest.fixture(autouse=True)
def sem_microfone_de_verdade(monkeypatch):
    """Nenhum teste abre o microfone do PC (microfone_nativo.py): a escuta dos
    testes recebe o áudio pela "tela", como sempre."""
    from solis import microfone
    monkeypatch.setattr(microfone, 'NATIVO', False)


@pytest.fixture(autouse=True)
def sem_ollama_de_verdade(monkeypatch):
    """Nenhum teste sai pra rede atrás do Ollama. Por padrão as chamadas de fundo
    (embeddings, extração, resumo) dão "indisponível" — que é também o caminho de
    queda que precisa funcionar. Cada teste troca a que precisar por uma falsa."""
    async def indisponivel(*_, **__):
        raise ollama.OllamaIndisponivel()
    for nome in ('embeddings', 'responder_json', 'responder_texto', 'instalados', 'ler_imagem'):
        monkeypatch.setattr(ollama, nome, indisponivel)


@pytest.fixture(autouse=True)
def sem_aquecer_de_verdade(monkeypatch):
    """Nenhum teste abre conexão de verdade no "Solis" (conexoes.aquecer: a Groq, a
    busca, a ESPN, o clima). Devolve os nomes que seriam aquecidos."""
    from solis import conexoes
    aquecidos = []

    async def falso(nome):
        aquecidos.append(nome)
    monkeypatch.setattr(conexoes, '_abrir', falso)
    return aquecidos


@pytest.fixture(autouse=True)
def sem_leitora_de_verdade(monkeypatch):
    """A leitora ao vivo (leitora.py) não abre o Gemini Live nos testes: a cadeia
    de vozes segue como antes dela. Os testes da leitora trocam `_conectar`."""
    from solis import leitora

    async def sem(voz):
        raise RuntimeError('sem a leitora de verdade nos testes')
    monkeypatch.setattr(leitora, '_conectar', sem)
    leitora._prontas.clear()
    leitora._abrindo.clear()
    leitora._lendo.clear()
    yield
    leitora._prontas.clear()
    leitora._abrindo.clear()
    leitora._lendo.clear()


@pytest.fixture(autouse=True)
def sem_aviso_de_verdade(monkeypatch):
    """Nenhum teste põe notificação na tela do Matheus: o aviso "sai" numa lista."""
    from solis import avisos
    mostrados = []

    async def falso(titulo, texto, tag, **mais):
        mostrados.append({'titulo': titulo, 'texto': texto, 'tag': tag})
        return True
    monkeypatch.setattr(avisos, 'mostrar', falso)
    return mostrados


@pytest.fixture(autouse=True)
def sem_ocr_de_verdade(monkeypatch):
    """O OCR do Windows sobe um PowerShell: só o teste dele, marcado, o chama."""
    async def sem(png):
        raise ocr.SemLeitor('teste')
    monkeypatch.setattr(ocr, 'windows', sem)
    monkeypatch.setattr(ocr, 'parado', None)


@pytest.fixture(autouse=True)
def skills_numa_casa_de_mentira(monkeypatch, tmp_path):
    """Nenhum teste escreve nas skills do Matheus (~/.claude e ~/.codex)."""
    from solis import skills
    casa = tmp_path / 'casa'
    monkeypatch.setattr(skills, '_casa', lambda: casa)
    return casa


@pytest.fixture(autouse=True)
def mcp_de_mentira(monkeypatch, tmp_path):
    """Nenhum teste mexe nos servidores MCP do Matheus: os CLIs (claude mcp,
    codex mcp) viram falsos que escrevem num ~/.claude.json temporário e numa
    lista do Codex em memória. Devolve as chamadas e a lista do Codex."""
    import json as _json
    from solis import servidores_mcp
    casa = tmp_path / 'casa-mcp'
    casa.mkdir()
    monkeypatch.setattr(servidores_mcp, '_casa', lambda: casa)
    estado = {'chamadas': [], 'codex': []}

    def rodar(cli, *args, timeout=60):
        estado['chamadas'].append((cli, *args))
        arquivo = casa / '.claude.json'
        if cli == 'claude':
            dados = _json.loads(arquivo.read_text()) if arquivo.exists() else {}
            servidores = dados.setdefault('mcpServers', {})
            if args[:2] == ('mcp', 'add-json'):
                servidores[args[4]] = _json.loads(args[5])
            elif args[:2] == ('mcp', 'remove'):
                servidores.pop(args[4])
            arquivo.write_text(_json.dumps(dados))
            return ''
        if args[:2] == ('mcp', 'list'):
            return _json.dumps(estado['codex'])
        if args[:2] == ('mcp', 'add'):
            nome, resto = args[2], list(args[3:])
            if resto[0] == '--url':
                t = {'type': 'streamable_http', 'url': resto[1], 'bearer_token_env_var': None}
                if '--bearer-token-env-var' in resto:
                    t['bearer_token_env_var'] = resto[resto.index('--bearer-token-env-var') + 1]
            else:
                env = {}
                while resto[0] == '--env':
                    k, _, v = resto[1].partition('=')
                    env[k] = v
                    resto = resto[2:]
                t = {'type': 'stdio', 'command': resto[1], 'args': resto[2:], 'env': env}
            estado['codex'].append({'name': nome, 'enabled': True, 'transport': t})
            return ''
        if args[:2] == ('mcp', 'remove'):
            estado['codex'] = [x for x in estado['codex'] if x['name'] != args[2]]
            return ''
        raise AssertionError(args)
    monkeypatch.setattr(servidores_mcp, '_rodar', rodar)
    return estado


@pytest.fixture(autouse=True)
def sem_navegador_de_verdade(monkeypatch):
    """Nenhum teste abre o Chrome do Matheus: o servidor do navegador "não sobe"."""
    from solis import navegador
    monkeypatch.setattr(navegador, 'servidor', lambda: None)
    monkeypatch.setattr(navegador, 'segurar', lambda: None)


@pytest.fixture(autouse=True)
def sem_cli_de_verdade(monkeypatch):
    """Nenhum teste chama o Claude Code ou o Codex de verdade — gastaria a cota
    do Matheus e dependeria de login. Por padrão nenhum CLI está "instalado";
    os testes do roteador trocam os executores por falsos."""
    monkeypatch.setattr(cerebros, 'instalado', lambda nome: False)
    monkeypatch.setattr(cerebros, '_fora_ate', {})
    monkeypatch.setattr(cerebros, '_motivo_pausa', {})


@pytest.fixture(autouse=True)
def sem_whisper_de_verdade(monkeypatch):
    """Abrir a escuta aquece o Whisper (voz.aquecer): nos testes, não carrega
    o modelo de verdade na GPU. O teste do aquecer chama o original."""
    from solis import voz
    monkeypatch.setattr(voz, '_aquecer_de_verdade', voz.aquecer, raising=False)
    monkeypatch.setattr(voz, 'aquecer', lambda: None)
    monkeypatch.setattr(voz, '_segurando', 0)


@pytest.fixture(autouse=True)
def ollama_sem_lembranca_de_fora(monkeypatch):
    """A lembrança de "o Ollama está fora" não passa de um teste pro outro, e a
    sonda nunca abre uma conexão de verdade."""
    monkeypatch.setattr(ollama, '_fora', False)
    monkeypatch.setattr(ollama, '_fora_ate', 0.0)
    monkeypatch.setattr(ollama, '_sondado', 0.0)
    monkeypatch.setattr(ollama, '_sonda', None)
    monkeypatch.setattr(ollama, '_porta_abre', lambda: False)


@pytest.fixture(autouse=True)
def sem_vigia_do_microfone_de_verdade(monkeypatch):
    """Nenhum teste sobe o PowerShell que vigia o microfone (microfone.py):
    quem precisa simula a mudança com vigia.mudou()."""
    from solis import microfone
    monkeypatch.setattr(microfone.vigia, '_ligar', lambda: None)
    microfone.vigia.outros = []


@pytest.fixture(autouse=True)
def tela_na_principal():
    """A tela escolhida (tela.escolher_tela) não passa de um teste pro outro."""
    from solis import tela
    tela._atual = 0
    yield
    tela._atual = 0


@pytest.fixture(autouse=True)
def proibido_sem_a_tela_de_verdade(monkeypatch):
    """A lista "proibido" confere a janela da frente e o campo com o foco do PC
    (proibido.janela_da_acao, campo_de_senha): nos testes, nenhuma — senão um
    teste passaria ou falharia pelo que o Matheus tem aberto na hora."""
    from solis import proibido
    monkeypatch.setattr(proibido, 'janela_da_acao', lambda nome, entrada: None)
    monkeypatch.setattr(proibido, 'campo_de_senha', lambda: False)
