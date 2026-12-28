"""O servidor importa do zero, na ordem de verdade.

O conftest importa vários módulos antes, e com isso um import circular passava em todos
os testes e só quebrava ao ligar o Solis (visto em 28/12/2026, com a mesa)."""
import subprocess
import sys
from pathlib import Path


def test_o_main_importa_num_processo_limpo():
    r = subprocess.run([sys.executable, '-c', 'import solis.main'], cwd=Path(__file__).parent.parent,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-1500:]
