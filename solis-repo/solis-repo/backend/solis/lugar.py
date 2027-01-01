"""O que o lugar do Solis mostra (docs/ESCRITORIO.md; 28/12/2026): o que ele e cada agente
estão fazendo agora, pro galpão em 3D.

A regra do lugar é "nada finge": o boneco só trabalha se houver uma resposta rodando neste
servidor, e o gesto vem da última ferramenta que ele usou de verdade. Daqui sai o fato; quem
escolhe a cadeira e o caminho é o galpão (design/galpao/vivo/src/).

O privado aparece como trabalho, sem o pedido, sem os passos e sem a conversa.

A casa do lago (`casa`) é o outro prédio: ali o que se vê é o que ele já aprendeu."""
from __future__ import annotations

import os
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from . import agentes, banco, rede, trabalhando

# A tela conta quando está ouvindo ou falando (src/lugar.ts) e repete enquanto dura. Se ela
# sumir no meio, o Solis não fica falando pra sempre.
VOZ_VALE = 45
_voz: dict = {'estado': None, 'ate': 0.0}
# Quem trabalha sem passar por agentes.trabalhar: a pesquisa da semana do Atlas (pesquisador.py).
avulsos: dict[str, dict] = {}

_GESTOS = (
    ('pesquisar', re.compile(r'^(websearch|webfetch|pesquis|busca_na_internet|browser_|novidades|clima|cotacao|jogos)', re.I)),
    ('maquina', re.compile(r'^(bash|powershell|terminal|rodar|tela_|olhar_|abrir_)', re.I)),
    ('escrever', re.compile(r'^(edit|write|notebookedit|multiedit|criar_|escrever|editar|anotar|marcar_|agendar|lancar|lembrar)', re.I)),
    ('ler', re.compile(r'^(read|grep|glob|ls$|ler|buscar|procurar|ver_|raio_x|conferir|gastos|ata_)', re.I)),
    ('conversar', re.compile(r'^(task|agent|chamar_agente|reunir_conselho)', re.I)),
)


# Os lugares em 3D, na ordem da tela Agentes → Lugares: o lago é a chegada, e dele se entra nos outros. `link`: a página particular dele, que abre sem
# nada instalado mas não fala com o Solis (a estante fica vazia e as janelas são de exemplo).
_LINK = 'https://claude.ai/artifact/'
LUGARES = (
    ('lago', 'A comunidade do lago', 'A chegada: o lago, o prédio da equipe, a casa da PSIA e o castelo no céu. Abre também sem placa de vídeo, em fotos.', _LINK + 'P3jcWL8qSVvYi9zNtdJB9e'),
    ('galpao', 'O galpão', 'A cobertura do prédio, onde o Solis trabalha.', _LINK + 'XZHoQnjB2foavJ5nYSjVpC'),
    ('casa', 'A casa da PSIA', 'A estante com o que ela aprendeu, o fogo e o píer.', _LINK + 'QuRGQM4wzsmd1t2uXhsNKj'),
    ('vila', 'A vila', 'A rua de casas coladas, com o clima que muda sozinho.', _LINK + 'SqYvmjbLpAvMb7zQceG7vz'),
    ('andar1', 'O andar 1', 'O primeiro andar do mundo: bichos, gente, combate e o cardinal.', _LINK + '8fGmxmTtGwiR5Zyb8cuKLa'),
)
PREDIOS = tuple(l[0] for l in LUGARES)


def predios() -> list[dict]:
    """Por onde se entra no mundo pelo app. `instalado`: a pasta do lugar está neste computador e o Solis o serve com o que é de verdade."""
    return [{'id': i, 'nome': nome, 'faz': faz, 'link': link, 'instalado': (pasta_do_predio(i) / 'index.html').is_file()} for i, nome, faz, link in LUGARES]

# Quem pensa pelo mundo em andares recebe daqui só o papel; o pedido inteiro (o que aconteceu, quem sabe o quê) vem da página.
MUNDO = 'Você é a inteligência por trás de um mundo vivo em 3D, em português do Brasil. Responda só com o JSON pedido, sem texto em volta.'
MUNDO_MAX = 24_000                                               # um pedido de criação medido tem de 6 a 8 mil letras


def pasta_do_predio(predio: str) -> Path:
    """Onde fica um prédio montado (página, malha, luz e texturas; design/<prédio>/LEIAME.md).
    De 130 a 220 MB cada, fora do git: SOLIS_GALPAO, SOLIS_CASA, SOLIS_VILA, SOLIS_ANDAR1 ou SOLIS_LAGO, senão a pasta com o nome dele ao lado do banco."""
    fora = os.environ.get(f'SOLIS_{predio.upper()}')
    return Path(fora) if fora else banco.pasta() / predio


def arquivo_do_predio(predio: str, caminho: str) -> Path | None:
    """O arquivo pedido, só de dentro da pasta do prédio. None: não existe."""
    pasta = pasta_do_predio(predio).resolve()
    alvo = (pasta / (caminho or 'index.html')).resolve()
    return alvo if pasta in alvo.parents and alvo.is_file() else None


def gesto(ferramenta: str) -> str:
    """O gesto de uma ferramenta, de qualquer cérebro ("mcp__solis__ler_arquivo" e "Read" são ler)."""
    curto = re.sub(r'^mcp__[a-z0-9_-]+?__', '', ferramenta or '', flags=re.I)
    return next((g for g, r in _GESTOS if r.match(curto)), 'pensar')


def voz(estado: str | None) -> None:
    _voz.update(estado=estado if estado in ('ouvindo', 'falando') else None, ate=time.time() + VOZ_VALE)


def _da_resposta(t: dict) -> dict:
    """O que uma resposta em andamento está fazendo."""
    lista = list(t['etapas'].lista)
    respondidas = {e.get('id') for e in lista if e.get('etapa') == 'aprovacao_resposta'}
    cartao = any(e.get('etapa') == 'aprovacao' and e.get('id') not in respondidas for e in lista)
    ultima = next((e for e in reversed(lista) if e.get('etapa') == 'ferramenta'), None)
    pediu = any(e.get('etapa') == 'pesquisa' for e in lista)
    privada = bool(t.get('privada'))
    passos = [] if privada else trabalhando._passos(lista)
    return {
        'estado': 'esperando' if cartao else 'trabalhando',
        'gesto': gesto(ultima['ferramenta']) if ultima else 'pesquisar' if pediu else 'pensar',
        'ha': round(time.time() - t['desde']),
        'cerebro': next((e.get('cerebro') for e in reversed(lista) if e.get('etapa') == 'cerebro'), None),
        'passo': passos[-1][:160] if passos else None, 'passos': len(passos),
        'pedido': None if privada else ' '.join(t['pedido'].split())[:160], 'privada': privada,
    }


def _segundos(quando: str | None) -> int | None:
    try:
        d = datetime.fromisoformat(quando or '')
    except ValueError:
        return None
    return max(0, round((datetime.now(timezone.utc) - (d if d.tzinfo else d.replace(tzinfo=timezone.utc))).total_seconds()))


def _do_agente(a: dict) -> dict:
    vez = agentes.vez_de_agora(a['id'])
    base = {'id': a['id'], 'nome': a['nome'], 'cargo': a['cargo'], 'equipe': a['equipe'], 'estado': agentes.estado(vez)}
    if vez and base['estado'] in ('trabalhando', 'esperando'):
        # Sem a resposta registrada (o instante entre abrir a vez e começar), só se sabe que trabalha.
        t = trabalhando._agora.get(vez['conversa'])
        agora = _da_resposta(t) if t else {'gesto': 'pensar', 'ha': _segundos(vez['inicio'])}
        return {**base, **agora, 'estado': base['estado'], 'conversa': None if agora.get('privada') else vez['conversa']}
    if avulso := avulsos.get(a['nome']):
        return {**base, 'estado': 'trabalhando', 'gesto': avulso['gesto'], 'ha': round(time.time() - avulso['desde']),
                'pedido': avulso['pedido'], 'privada': False}
    if vez:
        privada = banco.tem_privada(vez['conversa'])
        base |= {'ha': _segundos(vez['fim']), 'pedido': None if privada else vez['pedido'][:160], 'privada': privada,
                 'cerebro': vez['cerebro'], 'conversa': None if privada else vez['conversa']}
    return base


def _do_solis() -> dict:
    suas = sorted((t for t in list(trabalhando._agora.values()) if not t.get('agente')), key=lambda t: t['desde'])
    base = _da_resposta(suas[-1]) if suas else {'estado': 'parado'}
    if base['estado'] == 'trabalhando' and base['gesto'] == 'pensar':
        base['estado'] = 'pensando'
    # A voz por cima: enquanto ele ouve ou fala, é isso que se vê.
    if base['estado'] != 'esperando' and _voz['estado'] and time.time() < _voz['ate']:
        base['estado'] = _voz['estado']
    return base


def agora() -> dict:
    return {'solis': _do_solis(), 'agentes': [_do_agente(a) for a in banco.agentes()]}


# — a casa do lago ————————————————————————————————————————————————————————————
def casa(recentes: int = 5) -> dict:
    """O que o Solis já sabe da vida do Matheus, pra parede de cadernos: um assunto por vão, e
    quantas memórias há em cada um. Conta o que foi aprendido em qualquer conversa, e não só na casa.

    O privado fica no baú: daqui sai só quantas são, sem o texto e sem o assunto. O que a PSIA
    sabe de como ele está tem um vão, também só contado."""
    todas = banco.memorias()
    abertas = [m for m in todas if not m['privada']]
    dela = [m for m in todas if m['intima']]                    # o íntimo (psia.py): um vão só, sem texto nem tema
    corrigiram = banco.memorias_que_corrigiram()
    vaos: dict[str, list[dict]] = {}
    for m in abertas:
        vaos.setdefault(rede._tema(m['tema'] or 'Geral'), []).append(m)
    assuntos = []
    for chave, dele in vaos.items():
        escritos = Counter(m['tema'].strip() or 'Geral' for m in dele)
        assuntos.append({
            'nome': escritos.most_common(1)[0][0],
            'quantas': len(dele),
            'corrigidas': sum(m['id'] in corrigiram for m in dele),
            'ultima': dele[0]['criada'],                        # a lista vem da mais nova pra mais antiga
            **({'solto': True} if chave in rede.SOLTAS else {}),
        })
    if dela:
        assuntos.append({'nome': 'Por dentro', 'quantas': len(dela), 'corrigidas': sum(m['id'] in corrigiram for m in dela),
                         'ultima': dela[0]['criada'], 'so_ela': True})
    assuntos.sort(key=lambda a: (-a['quantas'], a['nome']))
    return {
        'total': len(abertas) + len(dela),
        'assuntos': assuntos,
        'recentes': [{k: m[k] for k in ('id', 'texto', 'tema', 'criada')} for m in abertas[:recentes]],
        'bau': len(todas) - len(abertas) - len(dela),
    }
