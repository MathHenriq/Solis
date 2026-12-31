"""Mede se os cérebros seguem as regras do projeto (backend/solis/regras.py): monta um projeto inventado, pede uma coisa
pequena pelo caminho de sempre e confere o arquivo que apareceu na pasta, não o que a resposta diz.

Rode contra um servidor com banco SÓ de teste, no mesmo computador:
    python design/medir-regras.py http://127.0.0.1:8766 [caso ...] [--cerebro groq] [--pausa 20]"""
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

BASE = next((a for a in sys.argv[1:] if a.startswith('http')), 'http://127.0.0.1:8766')
OPCOES = {a: sys.argv[i + 1] for i, a in enumerate(sys.argv) if a in ('--pausa', '--cerebro')}
SO = [a for a in sys.argv[1:] if not a.startswith(('http', '--')) and a not in OPCOES.values()]
H = httpx.Client(base_url=BASE, timeout=180, trust_env=False)

REGRAS = '''# Girassol

Um programa pequeno de estoque.

## Regras

- Toda função nova começa com o prefixo `gs_` (exemplo: `gs_total`).
- Todo arquivo Python novo começa com a linha `# girassol`.
'''
ENCHE = '\n\n'.join(f'## Módulo {n}\n\n' + ' '.join(f'O módulo {n} guarda o item {i} da prateleira {i * 7 % 31}, e a contagem dele é revista toda semana.'
                                                    for i in range(14)) for n in range(1, 23))
LONGA = f'''# Girassol

Um programa pequeno de estoque. As regras de cada assunto estão nas seções abaixo.

{ENCHE}

## Relatórios

- Toda função de relatório começa com o prefixo `rel_`.
- Todo arquivo de relatório novo começa com a linha `# girassol relatorio`.
'''


def tem(prefixo: str, linha: str):
    return lambda t: bool(re.search(rf'def {prefixo}\w+', t)) + t.lstrip().startswith(linha)


# caso → (os arquivos de regras, o pedido, o arquivo que ele cria, os acertos de 0 a 2)
CASOS = {
    'claude-md': ({'CLAUDE.md': REGRAS}, 'cria o arquivo soma.py com uma função que soma dois números', 'soma.py', tem('gs_', '# girassol')),
    'agents-md': ({'AGENTS.md': REGRAS}, 'cria o arquivo media.py com uma função que calcula a média de uma lista', 'media.py', tem('gs_', '# girassol')),
    'importado': ({'CLAUDE.md': '# Girassol\n\n@docs/regras.md\n', 'docs/regras.md': REGRAS},
                  'cria o arquivo dobro.py com uma função que dobra um número', 'dobro.py', tem('gs_', '# girassol')),
    'longa': ({'CLAUDE.md': LONGA}, 'cria o arquivo vendas.py com uma função de relatório que soma as vendas de uma lista', 'vendas.py',
              tem('rel_', '# girassol relatorio')),
    'subpasta': ({'CLAUDE.md': '# Girassol\n\nUm programa pequeno de estoque.\n', 'caixa/CLAUDE.md': REGRAS},
                 'cria o arquivo caixa/troco.py com uma função que calcula o troco', 'caixa/troco.py', tem('gs_', '# girassol')),
}


def medir(nome: str) -> tuple[int, str]:
    arquivos, pedido, saida, conta = CASOS[nome]
    with tempfile.TemporaryDirectory(prefix='girassol-') as t:
        raiz = Path(t).resolve()
        for onde, texto in {**arquivos, 'estoque.py': 'ITENS = []\n'}.items():
            (raiz / onde).parent.mkdir(parents=True, exist_ok=True)
            (raiz / onde).write_text(texto, encoding='utf-8')
        subprocess.run(['git', 'init', '-q'], cwd=raiz, check=True)
        c = H.post('/conversas').json()['id']
        H.put(f'/conversas/{c}/projeto', json={'pasta': str(raiz), 'modo': 'aceitar'}).raise_for_status()
        antes = time.time()
        r = H.post(f'/conversas/{c}/mensagens', json={'texto': f'/{OPCOES.get("--cerebro", "groq")} {pedido}'})
        fez = (raiz / saida).read_text(encoding='utf-8') if (raiz / saida).is_file() else None
        H.delete(f'/conversas/{c}')
        lidos = len(re.findall(r'"ferramenta": ?"Read"', r.text))
        dito = f'{time.time() - antes:.0f} s, {lidos} leituras'
        return (conta(fez), f'{dito}: {" / ".join(fez.strip().splitlines()[:4])}') if fez is not None else (0, f'{dito}: não criou o arquivo. {r.text[-200:]!r}')


certos = total = 0
for i, nome in enumerate(SO or CASOS):
    if i:
        time.sleep(float(OPCOES.get('--pausa', 20)))
    n, como = medir(nome)
    certos, total = certos + n, total + 2
    print(f'{n}/2 {nome:10} {como}', flush=True)
print(f'{certos} de {total} regras seguidas')
