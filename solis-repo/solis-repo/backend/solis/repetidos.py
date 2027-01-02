"""O que ele pede sempre vira proposta de skill (02/01/2027; a ideia é das skills que nascem do uso, de outros harnesses: docs/HARNESS.md).

Ele explicou a mesma coisa três vezes, em conversas e dias diferentes: o Solis deixa uma observação no sino, com um botão. Só com o clique dele um
cérebro escreve o roteiro, e o cartão de sempre mostra o texto inteiro antes de guardar (skills.escrever_skill). Lá fora a skill nasce sozinha; aqui não,
porque uma skill errada passa a valer em toda conversa sem ninguém notar.

Achar é conta com as palavras dele, sem gastar cota. Ficam de fora o que é privado ou íntimo, o pedido curto do dia a dia ("gastei 50 no mercado") e o
que uma ferramenta já resolve inteiro (agenda, finanças, treino)."""
from __future__ import annotations

import datetime as dt
import logging

from . import assuntos, banco, licoes, skills

log = logging.getLogger('solis.repetidos')

# PROVISÓRIO: acertados com pedidos inventados (tests/dados/repetidos.json), falta ver com os dele.
DIAS, VEZES, DIAS_DIFERENTES = 60, 3, 2
PALAVRAS_MIN, EM_COMUM_MIN, PISO = 6, 4, 0.45
CONFERE_A_CADA = dt.timedelta(hours=6)
AJUSTE, VISTO = 'skills_propostas', 'skills_propostas_em'
CHAVE = 'skill:'
GUARDADAS = 60   # as propostas já feitas: a mesma não volta
_VAZIAS = licoes._palavras('para como quando onde mais menos tudo todo toda todos todas esse essa isso este esta aquele aquela quero queria preciso pode poderia fazer faça faz me '
                           'ajuda ajude favor também ainda depois antes muito pouco sobre pelo pela dele dela meu minha seu sua você solis claude agora hoje aqui com sem uma')


def _palavras(texto: str) -> set[str]:
    return licoes._palavras(texto[:1500]) - _VAZIAS


def _igual(a: set[str], b: set[str]) -> bool:
    comum = len(a & b)
    return comum >= EM_COMUM_MIN and comum / min(len(a), len(b)) >= PISO and comum / max(len(a), len(b)) >= PISO / 2


def _ja_resolvido(f: dict) -> bool:
    """Uma ferramenta já faz isso inteiro, ou uma skill já entrou."""
    usadas = assuntos.feitas(f['etapas'] or [])
    return bool(usadas & (assuntos.GUARDAM | assuntos.SO_DADO | {'Skill', 'escrever_skill', 'pedir_entrega'}))


def grupos(falas: list[dict]) -> list[list[dict]]:
    """As falas que pedem a mesma coisa, o grupo maior primeiro. Uma por conversa: insistir na mesma não é pedir de novo."""
    itens = [(f, p) for f in falas if len(p := _palavras(f['texto'])) >= PALAVRAS_MIN]
    saida, usadas = [], set()
    for i, (f, p) in enumerate(itens):
        if i in usadas:
            continue
        grupo, conversas = [f], {f['conversa']}
        for j in range(i + 1, len(itens)):
            g, q = itens[j]
            if j not in usadas and g['conversa'] not in conversas and _igual(p, q):
                grupo.append(g)
                conversas.add(g['conversa'])
                usadas.add(j)
        if len(grupo) >= VEZES and len({x['criada'][:10] for x in grupo}) >= DIAS_DIFERENTES:
            saida.append(grupo)
    return sorted(saida, key=len, reverse=True)


def _ja_ha_skill(palavras: set[str]) -> bool:
    for s in skills.listar():
        dela = _palavras(f'{s["nome"].replace("-", " ")} {s["descricao"]}')
        if dela and len(palavras & dela) / min(len(palavras), len(dela)) >= PISO:
            return True
    return False


def _as_falas(proposta: dict) -> list[dict]:
    """Lidas de novo a cada vez: na proposta ficam só os números das mensagens, pra conversa que virou privada (ou foi apagada) levar tudo com ela."""
    return banco.falas_dele('', proposta['mensagens'])


def notas(agora: dt.datetime) -> list[dict]:
    """Uma proposta por vez, no máximo, e nunca a mesma duas vezes: "Ok, vi" é um não."""
    visto = banco.ajuste(VISTO)
    if visto and dt.timedelta(0) <= agora - dt.datetime.fromisoformat(visto) < CONFERE_A_CADA:
        return []
    banco.guardar_ajuste(VISTO, agora.isoformat(timespec='minutes'))
    desde = (agora.astimezone(dt.timezone.utc) - dt.timedelta(days=DIAS)).isoformat(timespec='seconds')
    propostas = banco.ajuste(AJUSTE) or []
    ja = [_palavras(f['texto']) for x in propostas for f in _as_falas(x)[-1:]]
    for grupo in grupos([f for f in banco.falas_dele(desde) if not _ja_resolvido(f)]):
        todas = [_palavras(f['texto']) for f in grupo]
        if any(_igual(p, q) for p in todas for q in ja) or _ja_ha_skill(set.intersection(*todas) or todas[-1]):
            continue
        n = max((x['n'] for x in propostas), default=0) + 1
        banco.guardar_ajuste(AJUSTE, [*propostas, {'n': n, 'mensagens': [f['id'] for f in grupo[-5:]]}][-GUARDADAS:])
        return [{'chave': f'{CHAVE}{n}', 'quem': 'solis', 'texto':
                 f'Você já me explicou a mesma coisa {len(grupo)} vezes, com palavras parecidas. Posso guardar como skill: aí basta pedir, sem explicar de novo.'}]
    return []


def _proposta(chave: str) -> dict | None:
    return next((x for x in banco.ajuste(AJUSTE) or [] if f'{CHAVE}{x["n"]}' == chave), None)


def na_tela(nota: dict) -> dict | None:
    """A nota com o último pedido citado e o botão. None: as conversas não estão mais aqui, ou viraram privadas."""
    if not nota['chave'].startswith(CHAVE):
        return nota
    p = _proposta(nota['chave'])
    falas = _as_falas(p) if p else []
    if not falas:
        return None
    ultimo = ' '.join(falas[-1]['texto'].split())
    return {**nota, 'acao': 'Criar a skill', 'citacao': ultimo[:160] + ('…' if len(ultimo) > 160 else '')}


def pedido(chave: str) -> str | None:
    """A mensagem que ele mandaria pra virar skill: o clique abre uma conversa com ela, e o cartão da skill pede o OK dele."""
    p = _proposta(chave)
    falas = _as_falas(p) if p else []
    if not falas:
        return None
    exemplo = next((f['resposta'] for f in reversed(falas) if f['resposta']), '')
    return ('Transforma isto numa skill. Já te pedi estas vezes, com palavras parecidas:\n\n' + '\n\n'.join(f'{i}. {f["texto"][:1500]}' for i, f in enumerate(falas, 1))
            + '\n\nO que se repete vira o roteiro. O que muda de uma vez pra outra (o assunto, o arquivo, a data) você pega do meu pedido, ou me pergunta se eu não disser. Nos exemplos, só o que está aqui: nada inventado.'
            + (f'\n\nA sua última resposta, só pra você ver o formato que eu recebo:\n\n{exemplo[:1500]}' if exemplo else ''))
