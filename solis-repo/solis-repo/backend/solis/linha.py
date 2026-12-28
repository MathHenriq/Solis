"""A linha do tempo dos agentes (docs/IDEIAS.md; 28/12/2026): o que cada um mudou no computador,
em ordem, e o voltar de cada passo.

Nada novo é gravado: ela junta o que o Solis já guarda pra voltar atrás (as cópias do editar.py, as
operações do organizar.py, os pontos do Claude) com o registro do que foi aprovado. Uma linha é um
pedido: as mudanças que saíram dele, de quem fez, e se dá pra desfazer. Voltar usa a rota de sempre,
/conversas/{id}/voltar, que desfaz dali em diante NAQUELA conversa; por isso a linha avisa quando
outro mexeu no mesmo arquivo depois.
"""
from __future__ import annotations

import os

from . import banco

EDITA = {'Write', 'Edit', 'MultiEdit', 'NotebookEdit', 'mcp__solis__mover_arquivos', 'mcp__solis__copiar_arquivos', 'mcp__solis__apagar_arquivos'}
TIPOS = {'mover': 'moveu', 'copiar': 'copiou', 'apagar': 'apagou', 'criar_pasta': 'criou'}


def _chave(caminho: str) -> str:
    return os.path.normcase(caminho)


def juntar(dias: int = 14, agente: int | None = None) -> list[dict]:
    """Do mais novo pro mais antigo: {conversa, mensagem, quando, quem, agente, cerebro, pedido, arquivos, comandos, volta, depois}."""
    d = banco.mudancas(dias)
    linhas: dict[tuple[int, int], dict] = {}

    def linha(conversa: int, mensagem: int, quando: str) -> dict:
        l = linhas.setdefault((conversa, mensagem), {'conversa': conversa, 'mensagem': mensagem, 'quando': quando, 'arquivos': [], 'comandos': [], 'volta': False})
        l['quando'] = max(l['quando'], quando)
        return l

    def arquivo(l: dict, tipo: str, caminho: str, para: str | None = None) -> None:
        if not any(_chave(a['caminho']) == _chave(caminho) and a['tipo'] in (tipo, 'criou') for a in l['arquivos']):
            l['arquivos'].append({'tipo': tipo, 'caminho': caminho, 'para': para})

    for c in d['copias']:
        l = linha(c['conversa'], c['mensagem'], c['quando'])
        arquivo(l, 'mudou' if c['existia'] else 'criou', c['caminho'])
        l['volta'] = True
    for o in d['operacoes']:
        l = linha(o['conversa'], o['mensagem'], o['quando'])
        arquivo(l, next((v for k, v in TIPOS.items() if o['tipo'].startswith(k)), 'mudou'), o['origem'], o['destino'])
        l['volta'] = True
    for p in d['pontos']:
        linha(p['conversa'], p['mensagem'], p['quando'])['volta'] = True
    for a in d['acoes']:
        # A fala que pediu: a última da pessoa antes da ação, naquela conversa.
        edita = a['ferramenta'] in EDITA
        if a['mensagem'] is None:
            continue
        existe = (a['conversa'], a['mensagem']) in linhas
        l = linha(a['conversa'], a['mensagem'], a['quando'])
        if edita:
            if caminho := a['argumentos'].get('file_path') or a['argumentos'].get('notebook_path'):
                arquivo(l, 'mudou', str(caminho))
            elif not existe and not l['arquivos']:
                l['comandos'].append(a['texto'])
        elif a['texto'] not in l['comandos']:
            l['comandos'].append(a['texto'])
    quem = banco.quem_fez(list(linhas))
    saida, mexidos = [], {}
    for chave, l in sorted(linhas.items(), key=lambda x: (x[1]['quando'], x[0][1]), reverse=True):
        l |= quem.get(chave, {'quem': 'Solis', 'agente': None, 'cerebro': None, 'pedido': ''})
        # Quem mexeu DEPOIS no mesmo arquivo, em outra conversa: voltar aqui desfaz isso junto.
        depois = [mexidos[k] for a in l['arquivos'] for k in (_chave(a['caminho']), _chave(a['para'] or '')) if k and mexidos.get(k, (l['conversa'],))[0] != l['conversa']]
        l['depois'] = sorted({n for _, n in depois})
        for a in l['arquivos']:
            for k in (a['caminho'], a['para']):
                if k:
                    mexidos.setdefault(_chave(k), (l['conversa'], l['quem']))
        if (l['arquivos'] or l['comandos'] or l['volta']) and (agente is None or l['agente'] == agente):
            saida.append(l)
    return saida[:200]
