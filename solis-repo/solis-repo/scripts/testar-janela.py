"""O Solis morando no Windows, testado num Windows de verdade (27/12/2026).

O GitHub roda isto a cada mudança no app (.github/workflows/janela.yml): abre o
solis.exe compilado, com um servidor de mentira no lugar do backend, e confere a
bandeja, a janela única, o atalho e o "iniciar com o Windows" (bandeja.rs).

    python scripts/testar-janela.py src-tauri/target/release/solis.exe

Apaga e refaz a entrada "Solis" do Run e o %APPDATA%\\Solis\\app.json: só numa
máquina de teste (por isso pede SOLIS_TESTE_JANELA=1)."""
import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
import winreg
from ctypes import wintypes
from pathlib import Path

from playwright.sync_api import sync_playwright

EXE = Path(sys.argv[1]).resolve()
APP_JSON = Path(os.environ['APPDATA']) / 'Solis' / 'app.json'
RECEBIDO = EXE.parent / 'servidor' / 'recebido.txt'
RUN = r'Software\Microsoft\Windows\CurrentVersion\Run'
APROVADO = r'Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run'
POLITICA = r'Software\Policies\Microsoft\Edge\WebView2\AdditionalBrowserArguments'
u32 = ctypes.windll.user32
CAIXA = 'input[aria-label="Fale com o Solis"]'
falhas = []

SERVIDOR = '''
import sys, threading, os
from pathlib import Path
from aiohttp import web
RECEBIDO = Path(__file__).parents[2] / 'recebido.txt'
def anotar(x):
    with RECEBIDO.open('a', encoding='utf-8') as f: f.write(x + chr(10))
def soltou():
    sys.stdin.buffer.read(); os._exit(0)
threading.Thread(target=soltou, daemon=True).start()
C = {'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*', 'Access-Control-Allow-Methods': '*'}
async def saude(r): return web.json_response({'ok': True}, headers=C)
async def resto(r): return web.json_response({}, status=200 if r.method == 'OPTIONS' else 404, headers=C)
async def escuta(r):
    ws = web.WebSocketResponse(); await ws.prepare(r)
    await ws.send_json({'tipo': 'pronta', 'microfone': 'servidor'}); anotar('conectou')
    async for m in ws:
        if m.type != web.WSMsgType.TEXT: continue
        anotar(m.data)
        if 'chamar' in m.data: await ws.send_json({'tipo': 'ativou'})
    return ws
app = web.Application()
app.router.add_get('/saude', saude); app.router.add_get('/escuta', escuta); app.router.add_route('*', '/{x:.*}', resto)
web.run_app(app, host='127.0.0.1', port=int(sys.argv[1]), print=None)
'''


def confere(nome, certo, detalhe=''):
    print(('ok    ' if certo else 'FALHA ') + nome + (f' ({detalhe})' if detalhe != '' else ''), flush=True)
    if not certo:
        falhas.append(nome)
        print(f'::error title=Janela do Solis::{nome} {detalhe}', flush=True)


def espera(teste, ate=10.0):
    fim = time.monotonic() + ate
    while time.monotonic() < fim:
        r = teste()
        if r:
            return r
        time.sleep(0.1)
    return teste()


def janelas(pid):
    """(hwnd, por cima de tudo?, visível?) das janelas "Solis" do processo."""
    achadas = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def ver(h, _):
        dono = wintypes.DWORD()
        u32.GetWindowThreadProcessId(h, ctypes.byref(dono))
        texto = ctypes.create_unicode_buffer(100)
        u32.GetWindowTextW(h, texto, 100)
        if dono.value == pid and texto.value == 'Solis':
            achadas.append((h, bool(u32.GetWindowLongW(h, -20) & 0x8), bool(u32.IsWindowVisible(h))))
        return True
    u32.EnumWindows(ver, 0)
    return achadas


def principal(pid):
    return next((j for j in janelas(pid) if not j[1]), None)


def visivel(pid):
    j = principal(pid)
    return bool(j and j[2])


def fechar(pid):
    u32.PostMessageW(principal(pid)[0], 0x0010, 0, 0)  # WM_CLOSE: o X


def apertar(*teclas):
    for t in teclas:
        u32.keybd_event(t, 0, 0, 0)
        time.sleep(0.03)
    for t in reversed(teclas):
        u32.keybd_event(t, 0, 2, 0)
        time.sleep(0.03)


def no_run():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            return winreg.QueryValueEx(k, 'Solis')[0]
    except FileNotFoundError:
        return None


def tirar_do_run():
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_SET_VALUE) as k:
        winreg.DeleteValue(k, 'Solis')


def clicar_na_ilha(pid):
    """O clique de verdade, no meio da ilha (ela fica no alto da janela dela)."""
    h = next(j[0] for j in janelas(pid) if j[1] and j[2])
    r = wintypes.RECT()
    u32.GetWindowRect(h, ctypes.byref(r))
    u32.SetCursorPos((r.left + r.right) // 2, r.top + 40)
    time.sleep(0.2)
    u32.mouse_event(0x2, 0, 0, 0, 0)
    u32.mouse_event(0x4, 0, 0, 0, 0)


def avisar(titulo):
    """Um aviso pelo mesmo script do servidor (avisos.py)."""
    script = Path(__file__).parents[1] / 'backend' / 'solis' / 'avisar_windows.ps1'
    r = subprocess.run(['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(script)],
                       input=json.dumps({'titulo': titulo, 'texto': 'Às 19h', 'tag': 'teste'}).encode(), capture_output=True)
    return (r.stdout + r.stderr).decode('utf-8', 'replace').strip()


def no_registro(caminho, nome=''):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, caminho) as k:
            return winreg.QueryValueEx(k, nome)[0]
    except FileNotFoundError:
        return None


def recebido():
    return RECEBIDO.read_text(encoding='utf-8') if RECEBIDO.exists() else ''


def servidor_de_pe():
    r = subprocess.run(['curl', '-s', '-m', '1', 'http://127.0.0.1:8765/saude'], capture_output=True, text=True)
    return 'true' in r.stdout


def abrir(comando):
    p = subprocess.Popen(comando)
    confere('a janela existe', espera(lambda: principal(p.pid), 30))
    return p


def sair(p):
    p.kill()
    p.wait()
    espera(lambda: not servidor_de_pe(), 10)


def pagina(pw):
    """A página da janela principal, já com as telas montadas."""
    def cdp():
        r = subprocess.run(['curl', '-s', '-m', '2', 'http://127.0.0.1:9333/json/version'], capture_output=True)
        return b'webSocketDebuggerUrl' in r.stdout
    if not espera(cdp, 40):
        r = subprocess.run(['powershell', '-NoProfile', '-Command', 'Get-CimInstance Win32_Process -Filter '
                            '"Name=\'msedgewebview2.exe\'" | Select -First 2 -Expand CommandLine'],
                           capture_output=True, text=True)
        confere('a depuração do WebView2 respondeu', False, r.stdout[:1500])
        sys.exit(1)
    navegador = pw.chromium.connect_over_cdp('http://127.0.0.1:9333')
    pag = espera(lambda: next((x for c in navegador.contexts for x in c.pages if 'janela=' not in x.url), None), 15)
    pag.wait_for_selector(CAIXA, timeout=30000)
    return pag


def pedir(pag, comando, args=None):
    return pag.evaluate('([c, a]) => window.__TAURI_INTERNALS__.invoke(c, a).then((v) => ({ v }), (e) => ({ e: String(e) }))',
                        [comando, args or {}])


def main():
    if os.environ.get('SOLIS_TESTE_JANELA') != '1':
        sys.exit('Só numa máquina de teste: SOLIS_TESTE_JANELA=1')
    pasta = EXE.parent / 'servidor'
    shutil.rmtree(pasta, ignore_errors=True)
    shutil.copytree(sys.base_prefix, pasta / 'python')
    (pasta / 'backend' / 'solis').mkdir(parents=True)
    (pasta / 'backend' / 'solis' / '__init__.py').write_text('')
    (pasta / 'backend' / 'solis' / 'no_app.py').write_text(SERVIDOR, encoding='utf-8')
    APP_JSON.unlink(missing_ok=True)
    # Como num usuário novo: a chave Run ainda não existe.
    subprocess.run(['reg', 'delete', 'HKCU\\' + RUN, '/f'], capture_output=True)
    # Pela política da máquina: o GitHub roda como administrador, e aí o WebView2
    # ignora a variável de ambiente (a que o scripts/app-dev.ps1 usa).
    with winreg.CreateKey(winreg.HKEY_LOCAL_MACHINE, POLITICA) as k:
        winreg.SetValueEx(k, EXE.name, 0, winreg.REG_SZ, '--remote-debugging-port=9333')

    with sync_playwright() as pw:
        print('— a primeira abertura')
        p = abrir([str(EXE)])
        confere('aberto pelo dono, a janela aparece', espera(lambda: visivel(p.pid)))
        confere('o servidor sobe junto', espera(servidor_de_pe, 30))
        confere('ligou o iniciar com o Windows', str(no_run()).endswith('--bandeja'), no_run())
        pag = pagina(pw)
        estado = pedir(pag, 'app_estado')['v']
        confere('o estado que a tela lê', estado == {'instalado': True, 'iniciar': True, 'ficar': True,
                                                     'atalho': 'Ctrl+Alt+KeyS', 'atalho_falhou': None}, estado)

        print('— uma janela só')
        t0 = time.monotonic()
        segundo = subprocess.run([str(EXE)], timeout=20)
        confere('o segundo Solis sai sozinho', segundo.returncode == 0, f'{time.monotonic() - t0:.1f} s')

        print('— na bandeja')
        pag.evaluate("localStorage.setItem('solis.escuta', '1'); window.dispatchEvent(new Event('solis-escuta'))")
        confere('a escuta conectou', espera(lambda: 'conectou' in recebido()))
        fechar(p.pid)
        confere('fechar esconde a janela', espera(lambda: not visivel(p.pid)))
        time.sleep(1)
        confere('e o Solis segue vivo, com o servidor', p.poll() is None and servidor_de_pe())
        r = pag.evaluate('''async () => { let n = 0; const t = setInterval(() => n++, 100);
            await new Promise((ok) => setTimeout(ok, 3000)); clearInterval(t);
            return { n, visivel: document.visibilityState, foco: document.hasFocus(),
              guardada: document.documentElement.hasAttribute('data-guardada') }; }''')
        confere('escondido, os relógios da página não param', r['n'] >= 25, r)
        confere('escondido, a página sabe', r['guardada'], r)

        print('— o atalho')
        apertar(0x11, 0x12, 0x53)  # Ctrl+Alt+S
        confere('de fora, com a janela escondida, chama', espera(lambda: '"chamar":true' in recebido()))
        confere('a ilha aparece e a janela não', espera(lambda: any(j[1] and j[2] for j in janelas(p.pid)))
                and not visivel(p.pid))
        clicar_na_ilha(p.pid)
        confere('clicar na ilha abre a janela', espera(lambda: visivel(p.pid)))
        fechar(p.pid)
        espera(lambda: not visivel(p.pid))
        confere('tecla solta é recusada', 'e' in pedir(pag, 'app_atalho', {'atalho': 'KeyK'}))
        confere('troca o atalho', 'v' in pedir(pag, 'app_atalho', {'atalho': 'Ctrl+Alt+KeyK'}))
        antes = recebido().count('chamar')
        apertar(0x11, 0x12, 0x53)
        time.sleep(1)
        confere('o antigo não vale mais', recebido().count('chamar') == antes)
        apertar(0x11, 0x12, 0x4B)
        confere('o novo vale', espera(lambda: recebido().count('chamar') == antes + 1))
        subprocess.run([str(EXE)], timeout=20)
        confere('abrir de novo traz a janela de volta', espera(lambda: visivel(p.pid)))
        confere('e a página sabe', espera(lambda: not pag.evaluate("document.documentElement.hasAttribute('data-guardada')"), 3))
        fechar(p.pid)
        espera(lambda: not visivel(p.pid))
        pag.evaluate("localStorage.setItem('solis.escuta', '0'); window.dispatchEvent(new Event('solis-escuta'))")
        time.sleep(0.5)
        apertar(0x11, 0x12, 0x4B)
        confere('sem a escuta, o atalho abre a janela', espera(lambda: visivel(p.pid)))
        confere('já na caixa de escrever', espera(lambda: pag.evaluate('(c) => document.activeElement?.matches(c)', CAIXA), 3))

        print('— os avisos')
        r = avisar('Treino')
        confere('o Windows recebeu o aviso', r == 'ok 1', r)
        aviso = r'Software\Classes\AppUserModelId\com.solis.app'
        confere('com o nome do Solis', no_registro(aviso, 'DisplayName') == 'Solis')
        confere('e o ícone', Path(no_registro(aviso, 'IconUri') or 'x').is_file())
        fechar(p.pid)
        espera(lambda: not visivel(p.pid))
        os.startfile('solis:abrir')  # o que o clique no aviso faz
        confere('clicar no aviso abre a janela', espera(lambda: visivel(p.pid)))

        print('— a tela')
        pag.evaluate("localStorage.setItem('solis.configuracoes.aba', 'geral')")
        pag.get_by_text('Configurações', exact=True).first.click()
        pag.get_by_text('Iniciar com o Windows').first.wait_for(timeout=5000)
        confere('mostra o atalho escolhido', pag.get_by_text('Ctrl + Alt + K').count() == 1)
        pag.get_by_text('Ctrl + Alt + K').click()
        pag.keyboard.press('Control+Alt+J')
        confere('troca apertando as teclas', espera(lambda: pag.get_by_text('Ctrl + Alt + J').count() == 1, 5))
        pag.get_by_text('Atalho pra chamar').scroll_into_view_if_needed()
        pag.screenshot(path='janela-configuracoes.png')

        print('— o Windows abrindo o Solis')
        comando = no_run()
        sair(p)
        p = abrir(comando)
        time.sleep(3)
        confere('abre sem janela', not visivel(p.pid))
        confere('com o servidor', espera(servidor_de_pe, 30))
        pag = pagina(pw)
        confere('a página sabe que nasceu escondida',
                espera(lambda: pag.evaluate("document.documentElement.hasAttribute('data-guardada')"), 3))
        confere('guardou o atalho', pedir(pag, 'app_estado')['v']['atalho'] == 'Ctrl+Alt+KeyJ')
        subprocess.run(comando, timeout=20)
        time.sleep(1)
        confere('aberto duas vezes pelo Windows, segue sem janela', not visivel(p.pid))

        print('— desligar o iniciar')
        confere('sai do Windows', 'v' in pedir(pag, 'app_iniciar', {'ligado': False}) and no_run() is None, no_run())
        confere('desligar de novo não dá erro', 'v' in pedir(pag, 'app_iniciar', {'ligado': False}))
        sair(p)
        p = abrir([str(EXE)])
        espera(lambda: visivel(p.pid))
        confere('na outra abertura, continua desligado', no_run() is None, no_run())
        pag = pagina(pw)
        pedir(pag, 'app_iniciar', {'ligado': True})
        sair(p)
        tirar_do_run()  # reinstalar pode apagar a entrada
        p = abrir([str(EXE)])
        confere('apagado por uma reinstalação, volta', espera(no_run) is not None)
        sair(p)
        # O Gerenciador de Tarefas deixa a entrada e marca como desligada.
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, APROVADO) as k:
            winreg.SetValueEx(k, 'Solis', 0, winreg.REG_BINARY, bytes([3, 0, 0, 0] + [1] * 8))
        p = abrir([str(EXE)])
        espera(lambda: visivel(p.pid))
        pag = pagina(pw)
        confere('desligado no Gerenciador de Tarefas, fica desligado', not pedir(pag, 'app_estado')['v']['iniciar'])

        print('— sair de vez')
        pedir(pag, 'app_ficar', {'ligado': False})
        fechar(p.pid)
        confere('sem o "continuar ligado", fechar sai', espera(lambda: p.poll() is not None, 15))
        confere('e leva o servidor', espera(lambda: not servidor_de_pe(), 10))
        print(json.dumps(json.loads(APP_JSON.read_text()), ensure_ascii=False))
    print(f'::notice title=Janela do Solis::{"tudo certo" if not falhas else str(len(falhas)) + " falhas"}')
    sys.exit(1 if falhas else 0)


if __name__ == '__main__':
    main()
