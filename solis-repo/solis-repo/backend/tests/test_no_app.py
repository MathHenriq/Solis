"""O servidor no app instalado: solta a ligação do app e desliga (solis/no_app.py)."""
import os
import subprocess
import sys

from solis import no_app


def test_desliga_quando_o_app_solta_a_ligacao():
    le, escreve = os.pipe()
    feito = []
    os.write(escreve, b'x')  # o que vier pela ligação não desliga nada
    os.close(escreve)
    no_app.esperar_o_app(le, lambda: feito.append('desligar'), lambda c: feito.append(c), limite=0)
    os.close(le)
    assert feito == ['desligar', 0]


def test_os_programas_abertos_nao_herdam_a_ligacao():
    # O filho do servidor lê o stdin e recebe o fim na hora (o NUL), com a
    # ligação do app ainda aberta.
    codigo = (
        'import subprocess, sys\n'
        'from solis import no_app\n'
        'no_app.separar_ligacao()\n'
        "print(subprocess.run([sys.executable, '-c', 'import sys; print(len(sys.stdin.read()))'],"
        ' capture_output=True, text=True, timeout=10).stdout.strip())\n')
    p = subprocess.Popen([sys.executable, '-c', codigo], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
    try:
        assert p.stdout.readline().strip() == '0'
    finally:
        p.stdin.close()
        p.wait(20)
