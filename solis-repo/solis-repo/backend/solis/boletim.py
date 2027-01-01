"""O boletim (01/01/2027): como cada agente e cada IA foram no trabalho de verdade, e não numa prova.

A nota é dele: uma entrega que ele aceitou sem pedir mudança passou de primeira. A ideia de avaliar o agente é do Paperclip
(docs/HARNESS.md); medir pelo que ele aceitou é nossa. O Argos conta isto junto das provas (provas.py).
"""
from __future__ import annotations

import statistics

from . import banco, cerebros

MINIMO = 5  # antes disso, a conta aparece e a porcentagem não: 1 de 1 não é 100% de nada


def _soma(entregas: list[dict]) -> dict:
    boas = [e for e in entregas if e['estado'] == 'pronta']
    primeira = sum(not e['voltou'] for e in boas)
    voltas = [e['voltou'] for e in boas if e['voltou']]
    return {'entregues': len(boas), 'de_primeira': primeira, 'recusadas': len(entregas) - len(boas), 'total': len(entregas),
            'taxa': round(100 * primeira / len(entregas)) if len(entregas) >= MINIMO else None,
            'voltas': statistics.median(voltas) if voltas else 0}


def _fechadas() -> list[dict]:
    """Só o que ele julgou: entrou no projeto, ou ele recusou depois de ver. A que perdeu uma corrida não foi mal: outra foi melhor."""
    return [e for e in banco.entregas_julgadas() if not (e['estado'] == 'descartada' and e['corrida'])]


def do_agente(agente: int) -> dict | None:
    dele = [e for e in _fechadas() if e['agente'] == agente]
    return _soma(dele) if dele else None


def das_ias() -> list[dict]:
    """Por quem fez (a IA, e não o agente), a que mais passa de primeira antes."""
    por: dict[str, list[dict]] = {}
    for e in _fechadas():
        if e['feita_por']:
            por.setdefault(e['feita_por'], []).append(e)
    linhas = [{'quem': q, 'nome': cerebros.NOMES.get(q, q), **_soma(es)} for q, es in por.items()]
    return sorted(linhas, key=lambda l: (-l['de_primeira'] / l['total'], -l['total']))


def em_texto() -> str:
    linhas = das_ias()
    if not linhas:
        return ''
    return 'No trabalho de verdade (as entregas que o usuário julgou):\n' + '\n'.join(
        f'- {l["nome"]}: {l["de_primeira"]} de {l["total"]} aceitas de primeira'
        + (f', {l["recusadas"]} {"recusada" if l["recusadas"] == 1 else "recusadas"}' if l['recusadas'] else '')
        + ('' if l['taxa'] is not None else ' (poucas pra concluir)') for l in linhas)
