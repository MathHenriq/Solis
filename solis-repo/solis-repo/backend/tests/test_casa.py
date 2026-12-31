"""A casa na nuvem (casa.py) com dois Solis de verdade: o PC é o deste processo, a nuvem é outro, que reinicia como no serviço."""
import asyncio
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from solis import banco, casa, cofre, main, skills

SENHA = 'senha-do-servidor-de-teste-123456'
RAIZ = Path(__file__).parent.parent


class Nuvem:
    """O servidor num processo próprio, religado quando sai (o Restart=always do serviço)."""

    def __init__(self, pasta: Path, senha: str = SENHA):
        self.pasta, self.senha, self.subidas, self.saindo = pasta, senha, 0, False
        pasta.mkdir(exist_ok=True)
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.porta = s.getsockname()[1]
        self.endereco = f'http://127.0.0.1:{self.porta}'
        self.api = httpx.Client(base_url=self.endereco, headers={'Authorization': f'Bearer {senha}'}, timeout=20)
        self.ligar()

    def ligar(self):
        self.saindo = False
        threading.Thread(target=self._manter, daemon=True).start()
        fim = time.monotonic() + 40
        while time.monotonic() < fim:
            try:
                if httpx.get(f'{self.endereco}/saude', timeout=1).status_code == 200:
                    return
            except httpx.HTTPError:
                time.sleep(0.1)
        raise AssertionError((self.pasta / 'saida.txt').read_text()[-3000:])

    def _manter(self):
        while not self.saindo:
            self.subidas += 1
            with open(self.pasta / 'saida.txt', 'a') as f:
                self.proc = subprocess.Popen(
                    [sys.executable, '-m', 'uvicorn', 'solis.main:app', '--host', '127.0.0.1', '--port', str(self.porta), '--log-level', 'warning'],
                    cwd=RAIZ, stdout=f, stderr=f, env={
                        **os.environ, 'SOLIS_SERVIDOR': '1', 'SOLIS_TOKEN': self.senha, 'SOLIS_BANCO': str(self.pasta / 'solis.db'), 'SOLIS_AVISOS': '0',
                        'SOLIS_COFRE_ARQUIVO': str(self.pasta / 'cofre.chave'), 'HOME': str(self.pasta), 'SOLIS_FALA_FRASES': '0'})
                self.proc.wait()

    def desligar(self):
        self.saindo = True
        self.proc.kill()
        self.proc.wait()


@pytest.fixture
def nuvem_de_verdade(tmp_path, monkeypatch):
    monkeypatch.setattr(skills, '_casa', lambda: tmp_path / 'casa')
    monkeypatch.setattr(casa, '_transporte', None)
    casa.mudanca.update(etapa=None, erro=None, feito=None)
    n = Nuvem(tmp_path / 'nuvem')
    banco.guardar_ajuste('servidor', {'endereco': n.endereco, 'token': cofre.selar(SENHA)})
    yield n
    n.desligar()


@pytest.fixture
def pc():
    with TestClient(main.app) as c:
        yield c


def test_a_mudanca_a_ponte_e_a_volta(nuvem_de_verdade, pc, tmp_path, monkeypatch):
    n = nuvem_de_verdade
    # Já falou pelo celular antes de mudar; e o PC tem coisa que o "Juntar" nunca levou.
    n.api.post('/tarefas', json={'texto': 'Dita pelo celular'}).raise_for_status()
    conversa = banco.nova_conversa(titulo='Do PC')
    banco.adicionar(conversa, 'pessoa', 'Oi do PC', privada=True)
    banco.adicionar_memoria('Gosta de café', 'gostos', False, conversa)
    banco.guardar_ajuste('pastas_autorizadas', ['C:\\alguma'])
    with banco._con() as c:
        c.execute("INSERT INTO treino (tipo, dia, dados, criado) VALUES ('peso', '2026-12-30', ?, '2026-12-30')", (cofre.selar('{"kg": 82.3}'),))
    anexo = pc.post('/anexos?nome=nota.txt', content=b'do pc').json()

    r = pc.post('/servidor/mudar', json={})
    assert r.status_code == 200, r.text
    assert r.json()['casa'] == 'nuvem' and r.json()['mudanca']['feito']['linhas']['treino'] == 1
    assert n.subidas == 2

    # A tela do PC lê e grava lá, sem saber: a mesma porta, a mesma rota.
    textos = {m['texto'] for m in pc.get('/memorias').json()['memorias']}
    assert textos == {'Gosta de café'} and {t['texto'] for t in pc.get('/tarefas').json()['tarefas']} >= {'Dita pelo celular'}
    pc.post('/tarefas', json={'texto': 'Anotada depois da mudança'}).raise_for_status()
    assert 'Anotada depois da mudança' in n.api.get('/tarefas').text
    assert banco._con().execute("SELECT COUNT(*) FROM tarefas WHERE texto LIKE 'Anotada%'").fetchone()[0] == 0
    assert [m['texto'] for m in pc.get(f'/conversas/{conversa}').json()['mensagens']] == ['Oi do PC']
    assert (n.pasta / 'trabalho' / 'anexos' / Path(anexo['caminho']).parent.name / Path(anexo['caminho']).name).read_bytes() == b'do pc'
    # O que é do computador segue no computador, e quem não é a tela do app não atravessa.
    assert pc.get('/servidor').json()['casa'] == 'nuvem' and pc.get('/pc').json()['pastas'] == ['C:\\alguma']
    assert pc.post('/tarefas', json={'texto': 'x'}, headers={'Origin': 'https://pagina-ruim.example'}).status_code == 403
    # Um erro de lá chega como erro de lá.
    assert pc.get('/conversas/999999').status_code == n.api.get('/conversas/999999').status_code == 404

    # A cópia do dia: vem trancada, abre inteira, e a senha dela não aparece na tela.
    r = pc.post('/servidor/copiar')
    assert r.status_code == 200 and r.json()['copia']['tamanho'] > 1000 and 'senha' not in r.json()['copia'] and SENHA not in r.text
    assert len(list(casa.pasta_das_copias().glob('*.mala'))) == 1

    # A nuvem cai: a tela sabe por quê, e nada vai pro banco do PC em silêncio.
    n.desligar()
    r = pc.post('/tarefas', json={'texto': 'com a nuvem fora'})
    assert r.status_code == 503 and r.json()['erro'] == 'nuvem_fora' and pc.get('/servidor').json()['nuvem_fora']
    assert 'com a nuvem fora' not in str(banco._con().execute('SELECT group_concat(texto) FROM tarefas').fetchone()[0])

    # Volta pro PC com a cópia do dia, já que a nuvem não responde: tudo que nasceu lá está aqui.
    recomecou = []
    monkeypatch.setattr(casa, '_recomecar', lambda: recomecou.append(1))
    r = pc.post('/servidor/voltar')
    assert r.status_code == 200 and r.json()['casa'] == 'pc'
    assert 'Anotada depois da mudança' in pc.get('/tarefas').text
    assert banco.ajuste('pastas_autorizadas') == ['C:\\alguma'] and banco.ajuste('servidor')['endereco'] == n.endereco


def test_a_maquina_da_nuvem_sumiu_e_a_copia_monta_outra(nuvem_de_verdade, pc, tmp_path):
    n = nuvem_de_verdade
    banco.adicionar_memoria('Gosta de café', 'gostos', False, banco.nova_conversa())
    assert pc.post('/servidor/mudar', json={}).status_code == 200
    n.api.put('/pessoa', json={'nome': 'Fulano'})
    pc.post('/servidor/copiar')
    n.desligar()
    outra = Nuvem(tmp_path / 'outra', senha='outra-senha-de-outro-servidor-99')
    try:
        pc.put('/servidor', json={'endereco': outra.endereco, 'token': outra.senha})
        r = pc.post('/servidor/restaurar', json={})
        assert r.status_code == 200, r.text
        assert 'Gosta de café' in outra.api.get('/memorias').text and 'Gosta de café' in pc.get('/memorias').text
        # De novo, por engano: pede confirmação antes de trocar o que está lá.
        r = pc.post('/servidor/restaurar', json={})
        assert r.status_code == 409 and r.json()['erro'] == 'ja_tem'
    finally:
        outra.desligar()


def test_uma_mudanca_que_falha_deixa_tudo_como_estava(nuvem_de_verdade, pc):
    n = nuvem_de_verdade
    banco.adicionar_memoria('Gosta de café', 'gostos', False, banco.nova_conversa())
    banco.guardar_ajuste('servidor', {'endereco': n.endereco, 'token': cofre.selar('senha-errada-mas-comprida-000')})
    r = pc.post('/servidor/mudar', json={})
    assert r.status_code == 409 and 'senha' in r.json()['motivo']
    assert pc.get('/servidor').json()['casa'] == 'pc' and 'café' in pc.get('/memorias').text
    n.desligar()
    banco.guardar_ajuste('servidor', {'endereco': n.endereco, 'token': cofre.selar(SENHA)})
    assert pc.post('/servidor/mudar', json={}).status_code == 409
    assert not casa.na_nuvem() and casa.mudanca['etapa'] is None


def test_enquanto_muda_ninguem_escreve_aqui(pc):
    casa.mudanca['etapa'] = 'Levando'
    try:
        r = pc.post('/tarefas', json={'texto': 'no meio'})
        assert r.status_code == 503 and r.json()['erro'] == 'mudando'
        assert pc.get('/tarefas').status_code == 200
    finally:
        casa.mudanca['etapa'] = None


def test_os_vigias_param_com_a_casa_na_nuvem_e_voltam(monkeypatch):
    voltas = []

    async def laco():
        voltas.append('ligou')
        try:
            await asyncio.sleep(60)
        finally:
            voltas.append('parou')

    dorme = asyncio.sleep
    monkeypatch.setattr(casa.asyncio, 'sleep', lambda s: dorme(0.01 if s == 2 else s))

    async def roda():
        t = asyncio.create_task(casa.enquanto_aqui(laco))
        await dorme(0.05)
        banco.guardar_ajuste('casa', 'nuvem')
        await dorme(0.1)
        assert voltas == ['ligou', 'parou'] and not casa._rodando
        banco.apagar_ajuste('casa')
        await dorme(0.1)
        t.cancel()
        await asyncio.gather(t, return_exceptions=True)

    asyncio.run(roda())
    assert voltas[:3] == ['ligou', 'parou', 'ligou']


def test_o_servidor_nunca_atravessa(monkeypatch):
    banco.guardar_ajuste('casa', 'nuvem')
    monkeypatch.setenv('SOLIS_SERVIDOR', '1')
    assert not casa.na_nuvem()
    casa.descansar(True)
    assert casa.parado()
    casa.descansar(False)
    assert not casa.parado()


# — O que chega aos poucos: a resposta da conversa (SSE) e a voz (WebSocket) ——————————————————

class NoAr:
    """Um app ASGI numa porta de verdade: o TestClient junta a resposta inteira antes de devolver, e aqui importa quando chega."""

    def __init__(self, app):
        import uvicorn
        with socket.socket() as s:
            s.bind(('127.0.0.1', 0))
            self.porta = s.getsockname()[1]
        self.servidor = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=self.porta, log_level='error'))
        self.linha = threading.Thread(target=self.servidor.run, daemon=True)

    def __enter__(self):
        self.linha.start()
        while not self.servidor.started:
            time.sleep(0.01)
        return f'127.0.0.1:{self.porta}'

    def __exit__(self, *_):
        self.servidor.should_exit = True
        self.linha.join(5)


def test_o_fluxo_chega_aos_poucos_parar_para_la_e_a_voz_atravessa(monkeypatch):
    from starlette.applications import Starlette
    from starlette.responses import StreamingResponse
    from starlette.routing import Route, WebSocketRoute
    visto = {'autorizacao': [], 'parou': False}

    async def fluxo(pedido):
        visto['autorizacao'].append(pedido.headers.get('authorization'))

        async def aos_poucos():
            try:
                for i in range(40):
                    yield f'data: {i}\n\n'
                    await asyncio.sleep(0.1)
            finally:
                visto['parou'] = True
        return StreamingResponse(aos_poucos(), media_type='text/event-stream')

    async def eco(ws):
        visto['autorizacao'].append(ws.headers.get('authorization'))
        visto['busca'] = ws.url.query
        await ws.accept()
        await ws.send_bytes(await ws.receive_bytes())
        await ws.send_text((await ws.receive_text()).upper())
        await ws.close()

    from websockets.sync.client import connect
    with NoAr(Starlette(routes=[Route('/conversas/1/falar', fluxo, methods=['POST']), WebSocketRoute('/conversa-voz', eco)])) as la, NoAr(main.app) as aqui:
        banco.guardar_ajuste('servidor', {'endereco': f'http://{la}', 'token': cofre.selar(SENHA)})
        banco.guardar_ajuste('casa', 'nuvem')
        comeco = time.monotonic()
        with httpx.stream('POST', f'http://{aqui}/conversas/1/falar', json={'texto': 'oi'}, headers={'Origin': 'http://localhost:1420'}) as r:
            assert r.headers['content-type'].startswith('text/event-stream') and r.headers['access-control-allow-origin'] == 'http://localhost:1420'
            linhas = r.iter_lines()
            assert [next(linhas) for _ in range(3)] == ['data: 0', '', 'data: 1']
            assert time.monotonic() - comeco < 2  # o fluxo inteiro leva 4 s
        fim = time.monotonic() + 3
        while not visto['parou'] and time.monotonic() < fim:
            time.sleep(0.05)
        assert visto['parou'] and time.monotonic() - comeco < 3  # o botão de parar chega lá
        with connect(f'ws://{aqui}/conversa-voz?conversa=1', origin='http://localhost:1420') as ws:
            ws.send(b'\x00\x01')
            assert ws.recv() == b'\x00\x01'
            ws.send('oi')
            assert ws.recv() == 'OI'
        assert visto['busca'] == 'conversa=1' and set(visto['autorizacao']) == {f'Bearer {SENHA}'}
        from websockets.exceptions import InvalidStatus
        with pytest.raises(InvalidStatus):
            connect(f'ws://{aqui}/conversa-voz', origin='https://pagina-ruim.example')


def test_o_aviso_da_nuvem_aparece_no_windows_do_pc(monkeypatch):
    """Do servidor (corpo_remoto.avisar_no_pc) até o Windows do PC (_avisar_aqui), mesmo sem ele deixar usar o PC."""
    from types import SimpleNamespace
    from solis import avisos, corpo_remoto
    chegou = []

    async def no_windows(titulo, texto, tag):
        chegou.append((titulo, texto, tag))
        return True
    monkeypatch.setattr(avisos, 'NO_WINDOWS', True)
    monkeypatch.setattr(avisos, '_windows', no_windows)
    assert not corpo_remoto.deixa() and not corpo_remoto._liga()
    banco.guardar_ajuste('casa', 'nuvem')
    assert corpo_remoto._liga()

    async def roda():
        ola = await corpo_remoto.ola()
        assert ola['avisos'] and not (ola['terminal'] or ola['tela'] or ola['arquivos'])

        class Ws:
            async def send_json(self, m):
                await corpo_remoto._avisar_aqui(m)
        monkeypatch.setattr(corpo_remoto, '_pc', corpo_remoto._Ligacao(Ws(), ola))
        assert corpo_remoto.conectado() is None  # ligado pros avisos não é deixar usar o PC
        assert await corpo_remoto.avisar_no_pc('Dentista', 'às 15h', 't1')
        monkeypatch.setattr(corpo_remoto, '_pc', SimpleNamespace(capacidades={'avisos': False}))
        assert not await corpo_remoto.avisar_no_pc('x', 'y', 'z')
    asyncio.run(roda())
    assert chegou == [('Dentista', 'às 15h', 't1')]
