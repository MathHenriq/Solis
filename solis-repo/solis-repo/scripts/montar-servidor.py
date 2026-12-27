"""Monta a pasta do servidor que vai DENTRO do instalador do Solis.

O app instalado (src-tauri/src/lib.rs) liga o servidor sozinho, escondido, a
partir desta pasta: o cliente não instala Python, não roda comando nenhum.

    servidor/
      python/        o Python oficial (o mesmo do .venv, 3.14), só o que roda:
                     sem testes, IDLE, Tk e pip; as bibliotecas do .venv em
                     Lib/site-packages, menos as de desenvolvimento (pytest)
      backend/       o código do servidor (solis/ e o cabecalhos_mcp.py)
      node/          o Node (node.exe, npm e npx): o navegador do Solis
                     (@playwright/mcp) e os servidores MCP que abrem com npx
      node_modules/  o @playwright/mcp e o playwright (navegador.py acha aqui)

Nada é baixado: tudo sai deste computador (o Python base do .venv, o .venv, o
Node instalado e o node_modules do repositório). O python314._pth trava os
caminhos do Python nesta pasta: ele não enxerga outro Python do cliente.

    backend/.venv/Scripts/python.exe scripts/montar-servidor.py [destino]

O destino padrão é src-tauri/servidor (fora do git). Feito de novo, apaga e
monta do zero.
"""
from __future__ import annotations

import compileall
import os
import shutil
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BACKEND = REPO / 'backend'
VENV = BACKEND / '.venv'

# Do Python base, o que não roda no servidor.
FORA_DO_LIB = {'site-packages', 'test', 'idlelib', 'tkinter', 'turtledemo', 'ensurepip', 'venv', '__pycache__'}
FORA_DAS_DLLS = ('tcl', 'tk', '_tkinter', 'libtommath')
# Do Visual C++, o que o ctranslate2, o onnxruntime e o espeak pedem.
VISUAL_CPP = ('msvcp140.dll', 'msvcp140_1.dll')
# Do .venv, o que é só de desenvolvimento (requirements-dev.txt) ou de instalar.
FORA_DO_VENV = ('pip', 'pytest', '_pytest', 'pluggy', 'iniconfig', 'py.py', '_virtualenv', 'distutils-precedence.pth')
# Do node_modules, o navegador e o que ele usa.
NODE_MODULES = ('@playwright/mcp', 'playwright', 'playwright-core')
NADA = shutil.ignore_patterns('__pycache__', '*.pyc', 'tests')


def python_base() -> Path:
    """A pasta do Python de onde o .venv saiu (a linha `home` do pyvenv.cfg)."""
    for linha in (VENV / 'pyvenv.cfg').read_text(encoding='utf-8').splitlines():
        chave, _, valor = linha.partition('=')
        if chave.strip() == 'home':
            return Path(valor.strip())
    raise SystemExit('pyvenv.cfg sem a linha home: não sei de onde veio o Python do .venv')


def versao(base: Path) -> str:
    dll = next(base.glob('python3??.dll'), None) or next(base.glob('python3?.dll'))
    return dll.stem  # python314


def fora_do_venv(nome: str) -> bool:
    raiz = nome.split('-')[0].split('.')[0] if not nome.endswith('.pth') else nome
    return raiz in FORA_DO_VENV or nome in FORA_DO_VENV


def montar_python(destino: Path) -> None:
    base = python_base()
    nome = versao(base)
    py = destino / 'python'
    py.mkdir(parents=True)
    for arq in base.iterdir():
        if arq.is_file() and arq.suffix.lower() in ('.exe', '.dll'):
            shutil.copy2(arq, py / arq.name)
    # O Python traz a vcruntime140, mas não estas: num Windows limpo o Whisper e
    # o detector de fala não carregariam (visto em 27/12/2026).
    for dll in VISUAL_CPP:
        shutil.copy2(Path(os.environ['SystemRoot']) / 'System32' / dll, py / dll)
    (py / 'DLLs').mkdir()
    for arq in (base / 'DLLs').iterdir():
        if arq.is_file() and not arq.name.lower().startswith(FORA_DAS_DLLS):
            shutil.copy2(arq, py / 'DLLs' / arq.name)
    (py / 'Lib').mkdir()
    for item in (base / 'Lib').iterdir():
        if item.name in FORA_DO_LIB:
            continue
        if item.is_dir():
            shutil.copytree(item, py / 'Lib' / item.name, ignore=NADA)
        else:
            shutil.copy2(item, py / 'Lib' / item.name)
    sp = py / 'Lib' / 'site-packages'
    sp.mkdir()
    for item in (VENV / 'Lib' / 'site-packages').iterdir():
        if fora_do_venv(item.name):
            continue
        if item.is_dir():
            shutil.copytree(item, sp / item.name, ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        else:
            shutil.copy2(item, sp / item.name)
    # Os caminhos do Python, travados nesta pasta (relativos ao ._pth): nem o
    # PYTHONPATH nem o site-packages do usuário do cliente entram.
    (py / f'{nome}._pth').write_text(
        'Lib\nDLLs\nLib\\site-packages\n..\\backend\nimport site\n', encoding='utf-8')


def montar_backend(destino: Path) -> None:
    be = destino / 'backend'
    shutil.copytree(BACKEND / 'solis', be / 'solis', ignore=NADA)
    shutil.copy2(BACKEND / 'cabecalhos_mcp.py', be / 'cabecalhos_mcp.py')


def montar_node(destino: Path) -> None:
    node = shutil.which('node')
    if not node:
        raise SystemExit('sem o Node neste computador: o navegador do Solis precisa dele')
    pasta = Path(node).resolve().parent
    alvo = destino / 'node'
    alvo.mkdir()
    for nome in ('node.exe', 'npm.cmd', 'npx.cmd', 'npm', 'npx', 'LICENSE'):
        if (pasta / nome).exists():
            shutil.copy2(pasta / nome, alvo / nome)
    shutil.copytree(pasta / 'node_modules' / 'npm', alvo / 'node_modules' / 'npm')
    for nome in NODE_MODULES:
        origem = REPO / 'node_modules' / nome
        if not origem.is_dir():
            raise SystemExit(f'sem node_modules/{nome}: rode npm install na raiz do repositório')
        shutil.copytree(origem, destino / 'node_modules' / nome)


def tamanho(pasta: Path) -> tuple[int, int]:
    total = n = 0
    for raiz, _, arquivos in os.walk(pasta):
        for a in arquivos:
            total += os.path.getsize(os.path.join(raiz, a))
            n += 1
    return total, n


def main() -> None:
    destino = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO / 'src-tauri' / 'servidor'
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    t = time.perf_counter()
    montar_python(destino)
    montar_backend(destino)
    montar_node(destino)
    # Os .pyc já prontos: a primeira abertura no cliente não compila nada (e,
    # instalado onde não dá pra escrever, nunca compilaria).
    compileall.compile_dir(destino / 'python' / 'Lib', quiet=2, workers=0)
    compileall.compile_dir(destino / 'backend', quiet=2, workers=0)
    for parte in ('python', 'backend', 'node', 'node_modules'):
        total, n = tamanho(destino / parte)
        print(f'{parte:13} {total / 1e6:8.1f} MB  {n:6d} arquivos')
    total, n = tamanho(destino)
    print(f'{"total":13} {total / 1e6:8.1f} MB  {n:6d} arquivos  ({time.perf_counter() - t:.0f} s)')


if __name__ == '__main__':
    main()
