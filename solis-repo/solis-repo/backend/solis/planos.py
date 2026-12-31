"""Os planos (docs/IDEIAS.md: a Eva "planos de carreira, ideias de renda"; 28/12/2026): um objetivo com a
medida, o prazo e os passos.

- **Cada passo é uma tarefa** da tela Tarefas, com a data dele: marcar, mudar e apagar já existem lá, e o
  aviso da hora também. O plano só junta e conta.
- **A conta é do código**: quantos passos feitos, o que atrasou, há quanto tempo está parado. O cérebro
  propõe os passos e conversa em cima disso.
- Quem montou o plano (a Eva, o Ed…) é quem deixa a nota quando ele para."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta

from . import banco

PASSOS_MAX = 15
PARADO_DIAS = 14


class Nao(Exception):
    """O plano não fecha, em português."""


_MESES = {'dia': 1, 'semana': 7, 'mes': 30, 'meses': 30, 'mês': 30}


def dia_futuro(texto, hoje: date | None = None) -> str | None:
    """'2027-01-15', '15/01', 'em 3 semanas', 'amanhã' → AAAA-MM-DD. Vazio → None. Nao se não der pra ler."""
    hoje, t = hoje or date.today(), str(texto or '').strip().lower()
    if not t:
        return None
    try:
        if m := re.fullmatch(r'(\d{4})-(\d{1,2})-(\d{1,2})', t):
            return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        if m := re.fullmatch(r'(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?', t):
            ano = int(m[3]) + (2000 if len(m[3]) == 2 else 0) if m[3] else hoje.year
            d = date(ano, int(m[2]), int(m[1]))
            return (d if m[3] or d >= hoje else d.replace(year=ano + 1)).isoformat()
    except ValueError:
        raise Nao(f'A data "{texto}" não existe.') from None
    if t in ('hoje', 'amanhã', 'amanha'):
        return (hoje + timedelta(days=t != 'hoje')).isoformat()
    if m := re.fullmatch(r'(?:em|daqui a)?\s*(\d{1,3})\s*(dia|semana|m[eê]s|meses)s?', t):
        return (hoje + timedelta(days=int(m[1]) * _MESES[m[2]])).isoformat()
    raise Nao(f'Não entendi a data "{texto}": use AAAA-MM-DD.')


def _passo(linha, hoje: date) -> tuple[str, str | None]:
    """"falar com a gestora | 2027-01-15" → (texto, dia). A data é opcional."""
    if isinstance(linha, dict):
        texto, quando = linha.get('passo') or linha.get('texto') or '', linha.get('dia') or linha.get('prazo')
    else:
        texto, _, quando = str(linha).rpartition('|') if '|' in str(linha) else (str(linha), '', '')
    texto = ' '.join(str(texto).split()).strip('-• ')
    if not texto:
        raise Nao('Um dos passos veio vazio.')
    return texto[:200], dia_futuro(quando, hoje)


def montar(titulo: str, passos: list, medida: str = '', prazo: str = '', quem: str = 'solis',
           conversa: int | None = None, privado: bool = False, hoje: date | None = None) -> dict:
    hoje, titulo = hoje or date.today(), ' '.join(str(titulo or '').split())[:120]
    if not titulo:
        raise Nao('Faltou o objetivo do plano.')
    if not isinstance(passos, list) or not passos:
        raise Nao('Um plano precisa de passos: uma lista, um por linha.')
    if len(passos) > PASSOS_MAX:
        raise Nao(f'São passos demais ({len(passos)}). Até {PASSOS_MAX}: o resto entra quando os primeiros acabarem.')
    # Tudo é lido antes de gravar: um passo ruim não deixa um plano pela metade.
    lidos, fim = [_passo(p, hoje) for p in passos], dia_futuro(prazo, hoje)
    if any(p['titulo'].lower() == titulo.lower() for p in listar()):
        raise Nao(f'Já existe um plano aberto "{titulo}". Acrescente passos nele (mudar_plano) ou feche antes.')
    id_ = banco.criar_plano(titulo, ' '.join(str(medida or '').split())[:200], fim, quem)
    _por_passos(id_, lidos, conversa, privado)
    return um(id_)


def _por_passos(plano: int, passos: list[tuple[str, str | None]], conversa: int | None, privado: bool) -> None:
    for texto, dia in passos:
        banco.ligar_ao_plano(banco.adicionar_tarefa(texto, dia, None, conversa, privado), plano)


def acrescentar(id_: int, passos: list, conversa: int | None = None, privado: bool = False) -> dict:
    p = _aberto(id_)
    if len(p['passos']) + len(passos or []) > 2 * PASSOS_MAX:
        raise Nao('Esse plano já tem passos demais. Feche ou apague alguns antes.')
    _por_passos(p['id'], [_passo(x, date.today()) for x in passos or []], conversa, privado)
    return um(p['id'])


def _aberto(id_) -> dict:
    n = re.sub(r'\D', '', str(id_ or ''))
    p = um(int(n)) if n else None
    if p is None or p['fechado']:
        raise Nao(f'Não achei o plano {id_}. Os abertos: ' + (', '.join(f'#{x["id"]} {x["titulo"]}' for x in listar()) or 'nenhum') + '.')
    return p


def _com_contas(p: dict, passos: list[dict], hoje: date) -> dict:
    feitos = [t for t in passos if t['feita']]
    abertos = [t for t in passos if not t['feita']]
    return {**p, 'passos': passos, 'feitos': len(feitos), 'atrasados': sum(bool(t['prazo'] and t['prazo'] < hoje.isoformat()) for t in abertos),
            'proximo': min(abertos, key=lambda t: (t['prazo'] is None, t['prazo'] or '', t['id']), default=None),
            'mexido': max([p['criado'], *(t['feita'] for t in feitos)])}


def um(id_: int, hoje: date | None = None) -> dict | None:
    p = banco.plano(id_)
    return _com_contas(p, banco.passos_do_plano(id_), hoje or date.today()) if p else None


def listar(hoje: date | None = None) -> list[dict]:
    """Os abertos, do mais novo pro mais velho."""
    return [_com_contas(p, banco.passos_do_plano(p['id']), hoje or date.today()) for p in banco.planos_abertos()]


def fechar(id_: int) -> dict:
    """Fecha o plano; os passos que sobraram continuam como tarefas."""
    p = _aberto(id_)
    banco.fechar_plano(p['id'])
    return p


def _data(dia: str | None) -> str:
    return f'{dia[8:]}/{dia[5:7]}/{dia[:4]}' if dia else 'sem data'


def em_texto(p: dict, cerebro: str = '') -> str:
    from . import psia
    linhas = [f'Plano #{p["id"]} "{p["titulo"]}"' + (f', até {_data(p["prazo"])}' if p['prazo'] else '')
              + f': {p["feitos"]} de {len(p["passos"])} passos feitos' + (f', {p["atrasados"]} atrasado(s)' if p['atrasados'] else '') + '.']
    if p['medida']:
        linhas.append(f'Como saber que deu certo: {p["medida"]}')
    # O passo privado conta sempre; o texto, só pra quem ele liberou.
    linhas += [f'- [{"x" if t["feita"] else " "}] {t["texto"] if psia.pode_ler(t, cerebro, False) else "(passo privado)"} ({_data(t["prazo"])})' for t in p['passos']]
    return '\n'.join(linhas)


def notas(agora: datetime) -> list[dict]:
    """Pra notas.py: o plano com passo atrasado, ou sem nenhum passo feito há PARADO_DIAS."""
    hoje, saida = agora.date(), []
    ano, semana, _ = hoje.isocalendar()
    for p in listar(hoje):
        if not p['proximo']:
            saida.append({'chave': f'plano-pronto:{p["id"]}:{len(p["passos"])}', 'quem': p['quem'],
                          'texto': f'Todos os passos do plano "{p["titulo"]}" estão feitos. Deu certo? Feche o plano ou acrescente os próximos.'})
            continue
        parado = (hoje - date.fromisoformat(p['mexido'][:10])).days
        if not p['atrasados'] and parado < PARADO_DIAS:
            continue
        porque = f'{p["atrasados"]} {"passo passou" if p["atrasados"] == 1 else "passos passaram"} do prazo' if p['atrasados'] else f'nenhum passo feito há {parado} dias'
        proximo = 'um passo privado' if p['proximo']['privada'] else f'"{p["proximo"]["texto"]}"'
        saida.append({'chave': f'plano:{p["id"]}:{ano}-{semana}', 'quem': p['quem'],
                      'texto': f'O plano "{p["titulo"]}": {porque}. O próximo é {proximo}. Ainda faz sentido, ou mudamos o plano?'})
    return saida


# — As ferramentas (corpo.py) ————————————————————————————————————————————————————
QUANDO = re.compile(r'(?i)\bplanos?\b(?! de (?:sa[úu]de|celular|internet|dados|fundo))|\bcarreira\b|\brenda (?:extra|a mais)\b|\bmeus? objetivos?\b|\bpromo[çc][ãa]o\b')
_PEDE = re.compile(r'(?i)\b(?:mont|cri|fa[zç]|fech|mostr|ver|vej|acrescent|mud|atualiz|guard)\w*\b.{0,40}\bplanos?\b(?! de (?:sa[úu]de|celular|internet|dados|fundo))'
                   r'|\b(?:meus?|o|do|no) planos? (?:de carreira|pra|est|t[áa]|anda|vai)|\bplano de carreira\b|\bcomo (?:est[áa]|t[áa]|anda|vai)\w* (?:o|os|meus?) (?:meus? )?planos?\b')


def pede(mensagem: str) -> bool:
    return bool(_PEDE.search(mensagem))


def _quem(conversa: int | None) -> str:
    from . import personalidades
    return personalidades.da_conversa(conversa)


def _selado(ctx) -> bool:
    """O que nasce do modelo do PC, ou de uma fala selada, nasce selado."""
    return bool(ctx.privado) or banco.ultima_fala_selada(ctx.conversa)


def _dele(ctx) -> str:
    return getattr(ctx, 'cerebro', '')


async def _montar(args: dict, ctx) -> str:
    try:
        p = montar(args.get('objetivo') or '', args.get('passos') or [], args.get('medida') or '', args.get('prazo') or '',
                   _quem(ctx.conversa), ctx.conversa, _selado(ctx))
    except Nao as e:
        return f'Não guardei: {e}'
    return 'Guardado; cada passo virou uma tarefa na tela Tarefas.\n' + em_texto(p, _dele(ctx))


async def _ver(args: dict, ctx) -> str:
    return '\n\n'.join(em_texto(p, _dele(ctx)) for p in listar()) or 'Nenhum plano aberto.'


async def _mudar(args: dict, ctx) -> str:
    try:
        if args.get('acao') == 'fechar':
            p = fechar(args.get('numero'))
            return f'Plano "{p["titulo"]}" fechado com {p["feitos"]} de {len(p["passos"])} passos feitos. O que sobrou continua nas Tarefas.'
        return em_texto(acrescentar(_aberto(args.get('numero'))['id'], args.get('passos') or [], ctx.conversa, _selado(ctx)), _dele(ctx))
    except Nao as e:
        return f'Não mudei: {e}'


_T = {'type': 'string'}
_PASSOS = {'type': 'array', 'items': _T, 'description': 'Um por item, "o que fazer | AAAA-MM-DD". Concreto, pra caber num dia: "mandar o portfólio pra 3 empresas".'}
FERRAMENTAS = [
    ('montar_plano', 'Guarda um plano do usuário (carreira, renda, estudo, um projeto pessoal): o objetivo, como medir que deu certo, o prazo e os passos com data. '
     'Combine com ele antes; guarde quando ele concordar ou pedir. Cada passo vira uma tarefa.',
     {'type': 'object', 'properties': {'objetivo': _T, 'medida': {'type': 'string', 'description': 'Um número ou um fato: "R$ 1.000 por mês até junho".'}, 'prazo': _T, 'passos': _PASSOS},
      'required': ['objetivo', 'medida', 'passos']}, _montar),
    ('ver_planos', 'Os planos abertos do usuário, com os passos feitos, os atrasados e o próximo. Use antes de falar de como um plano anda.',
     {'type': 'object', 'properties': {}, 'required': []}, _ver),
    ('mudar_plano', 'Acrescenta passos a um plano ou fecha ele (só quando o usuário pedir).',
     {'type': 'object', 'properties': {'numero': _T, 'acao': {'type': 'string', 'enum': ['acrescentar', 'fechar']}, 'passos': _PASSOS}, 'required': ['numero', 'acao']}, _mudar),
]
