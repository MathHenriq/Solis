"""O compromisso que se repete: "toda terça às 19h", "dias úteis", "todo dia 10".

Pedido pelo Matheus em 28/12/2026 ("vamos ir juntando cada vez mais coisas"; o
item vinha do ESCOPO). A regra é lida EM CÓDIGO, da frase em português, e a mesma
leitura serve pra conversa (memoria.py), pra ferramenta dos cérebros
(marcar_compromisso) e pra tela: nenhum modelo precisa aprender um formato, e o
prompt da extração, que foi medido, não muda.

A regra é um dict pequeno, guardado em JSON na coluna `repete` do compromisso:
  {'cada': 'dia'}
  {'cada': 'semana', 'passo': 1, 'dias': [1, 3]}   segunda é 0; passo 2: semana sim, semana não
  {'cada': 'mes', 'dia': 31}                       mês curto: o último dia dele
  {'cada': 'mes', 'ordem': 1, 'semana': 0}         a primeira segunda; ordem -1: a última
  {'cada': 'ano'}
O primeiro dia é o `dia` do compromisso; `ate`, o último em que ainda vale."""
import calendar
import datetime as dt
import re
import unicodedata

NOMES = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
_SEM = ['segunda', 'terca', 'quarta', 'quinta', 'sexta', 'sabado', 'domingo']
_ORDEM = {'primeir': 1, 'segund': 2, 'terceir': 3, 'quart': 4, 'ultim': -1}
_ORDEM_NOME = {1: 'primeir', 2: 'segund', 3: 'terceir', 4: 'quart', -1: 'últim'}
_NUM = {'duas': 2, 'dois': 2, 'tres': 3, 'quatro': 4, 'seis': 6, 'oito': 8}
_MESES = ['janeiro', 'fevereiro', 'marco', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro',
          'novembro', 'dezembro']
PASSO_MAX = 8

_D = r'(?:segunda|terca|quarta|quinta|sexta|sabado|domingo)s?(?:-?\s?feiras?)?'
_LISTA = rf'{_D}(?:\s*(?:,|e|,\s*e)\s*(?:(?:as|aos|nas|nos|na|no|toda|todo|de)\s+)?{_D})*'
_ORDINAL = re.compile(rf'\b(primeir|segund|terceir|quart|ultim)[ao]s?\s+({_D})\s+(?:do|de cada|de todo|dos)\s+mes')
_ALTERNADO = re.compile(rf'\b({_D})\s+sim\W+(?:e\s+)?(?:outra\s+|{_D}\s+)nao\b')
_A_CADA = re.compile(r'\b(?:a )?cada\s+(\d+|duas|dois|tres|quatro|seis|oito)\s+semanas?\b')
_QUINZENA = re.compile(r'\b(?:quinzenal(?:mente)?|(?:a )?cada (?:15|quinze) dias|de (?:15|quinze) em (?:15|quinze) dias|'
                       r'semana sim\W+semana nao)\b')
_TODA = re.compile(rf'\b(?:tod[ao]s?(?:\s+[ao]s?)?|aos|as|nas|nos)\s+({_LISTA})')
_UTEIS = re.compile(r'\b(?:dias? uteis|dias? uti[ls]|todo dia de semana|dias de semana|'
                    r'(?:de\s+)?segunda(?:-feira)?\s+a\s+sexta(?:-feira)?)\b')
_FIM_DE_SEMANA = re.compile(r'\b(?:todo|todos os|aos)\s+(?:fim|fins|final|finais) de semana\b')
_DIA_DO_MES = re.compile(r'\btodo\s+(?:santo\s+)?dia\s+(\d{1,2})\b(?!\s*(?:h|:|hs|horas?|da (?:manha|tarde|noite)))'
                         r'|\bdia\s+(\d{1,2})\s+de\s+(?:cada|todo)\s+mes\b')
_TODO_DIA = re.compile(r'\b(?:todo\s+(?:santo\s+)?dia|todos os dias|diaria(?:mente)?|diario)\b')
_SEMANA = re.compile(r'\b(?:toda semana|todas as semanas|semanal(?:mente)?)\b')
_MES = re.compile(r'\b(?:todo mes|todos os meses|mensal(?:mente)?)\b')
_ANO = re.compile(r'\b(?:todo ano|todos os anos|anual(?:mente)?)\b')
_NA_LISTA = re.compile(rf'\b(?:na|no|as|aos|nas|nos)\s+({_LISTA})')
_ATE = re.compile(r'\bate\s+(?:o\s+)?(?:dia\s+)?(?:(\d{1,2})[/.](\d{1,2})(?:[/.](\d{2,4}))?|'
                  r'(?:o\s+)?(?:fim|final)\s+d[eo]\s+(ano|' + '|'.join(_MESES) + r')|'
                  r'(\d{1,2})\s+de\s+(' + '|'.join(_MESES) + r')|(' + '|'.join(_MESES) + r'))\b')


def _limpo(texto: str) -> str:
    return unicodedata.normalize('NFKD', (texto or '').lower()).encode('ascii', 'ignore').decode()


def _dias(lista: str) -> list[int]:
    return sorted({_SEM.index(re.match(r'segunda|terca|quarta|quinta|sexta|sabado|domingo', d).group(0))
                   for d in re.findall(_D, lista)})


def ler(texto: str, dia: str | None = None) -> dict | None:
    """A regra dita no texto; None se ele não fala em repetir. `dia` (AAAA-MM-DD)
    completa o que a frase não diz: "toda semana" é no dia da semana dele, "todo
    mês" no dia do mês. Sem `dia` e sem dizer qual, None."""
    t = _limpo(texto)
    d = dt.date.fromisoformat(dia) if dia else None
    if m := _ORDINAL.search(t):
        return {'cada': 'mes', 'ordem': _ORDEM[m[1]], 'semana': _dias(m[2])[0]}
    if m := _ALTERNADO.search(t):
        return {'cada': 'semana', 'passo': 2, 'dias': _dias(m[1])}
    passo = 1
    if m := _A_CADA.search(t):
        passo = int(m[1]) if m[1].isdigit() else _NUM[m[1]]
        if not 1 <= passo <= PASSO_MAX:
            return None
    elif _QUINZENA.search(t):
        passo = 2
    if passo > 1:
        m = _TODA.search(t) or _NA_LISTA.search(t)
        dias = _dias(m[1]) if m else [d.weekday()] if d else None
        return {'cada': 'semana', 'passo': passo, 'dias': dias} if dias else None
    if _UTEIS.search(t):
        return {'cada': 'semana', 'passo': 1, 'dias': [0, 1, 2, 3, 4]}
    if _FIM_DE_SEMANA.search(t):
        return {'cada': 'semana', 'passo': 1, 'dias': [5, 6]}
    if (m := _DIA_DO_MES.search(t)) and 1 <= int(m[1] or m[2]) <= 31:
        return {'cada': 'mes', 'dia': int(m[1] or m[2])}
    # "Todas as terças", "às terças": o plural ou o "toda" — "na terça" é uma só.
    if (m := _TODA.search(t)) and (m[0].startswith('tod') or re.match(r'(?:segunda|terca|quarta|quinta|sexta|sabado|domingo)s', m[1])):
        return {'cada': 'semana', 'passo': 1, 'dias': _dias(m[1])}
    if _TODO_DIA.search(t):
        return {'cada': 'dia'}
    if _SEMANA.search(t):
        m = _NA_LISTA.search(t)
        dias = _dias(m[1]) if m else [d.weekday()] if d else None
        return {'cada': 'semana', 'passo': 1, 'dias': dias} if dias else None
    if _MES.search(t):
        return {'cada': 'mes', 'dia': d.day} if d else None
    if _ANO.search(t):
        return {'cada': 'ano'} if d else None
    return None


def ate_dito(texto: str, hoje: dt.date) -> str | None:
    """O fim dito junto: "até 30/06", "até junho" (o mês inteiro), "até o fim do ano"."""
    m = _ATE.search(_limpo(texto))
    if not m:
        return None
    try:
        if m[1]:
            ano = int(m[3]) + (2000 if len(m[3]) == 2 else 0) if m[3] else hoje.year
            fim = dt.date(ano, int(m[2]), int(m[1]))
            return (fim if m[3] or fim >= hoje else fim.replace(year=ano + 1)).isoformat()
        if m[4] == 'ano':
            return dt.date(hoje.year, 12, 31).isoformat()
        mes = _MESES.index(m[4] or m[6] or m[7]) + 1
        ano = hoje.year + (mes < hoje.month)
        return dt.date(ano, mes, int(m[5]) if m[5] else calendar.monthrange(ano, mes)[1]).isoformat()
    except ValueError:
        return None


def _junta(nomes: list[str]) -> str:
    return nomes[0] if len(nomes) == 1 else ', '.join(nomes[:-1]) + ' e ' + nomes[-1]


def dizer(regra: dict) -> str:
    """A regra em português, do jeito que o `ler` entende de volta."""
    if regra['cada'] == 'dia':
        return 'todo dia'
    if regra['cada'] == 'ano':
        return 'todo ano'
    if regra['cada'] == 'mes':
        if 'ordem' not in regra:
            return f'todo dia {regra["dia"]}'
        o = 'o' if regra['semana'] >= 5 else 'a'
        return f'tod{o} {_ORDEM_NOME[regra["ordem"]]}{o} {NOMES[regra["semana"]]} do mês'
    nomes = _junta([NOMES[i] for i in regra['dias']])
    if regra['passo'] > 1:
        return f'a cada {regra["passo"]} semanas, n{"o" if regra["dias"][0] >= 5 else "a"} {nomes}'
    if regra['dias'] == [0, 1, 2, 3, 4]:
        return 'dias úteis'
    if len(regra['dias']) == 7:
        return 'todo dia'
    return f'tod{"o" if regra["dias"][0] >= 5 else "a"} {nomes}'


def _no_mes(regra: dict, ano: int, mes: int) -> dt.date:
    ultimo = calendar.monthrange(ano, mes)[1]
    if 'ordem' not in regra:
        return dt.date(ano, mes, min(regra['dia'], ultimo))
    if regra['ordem'] == -1:
        fim = dt.date(ano, mes, ultimo)
        return fim - dt.timedelta(days=(fim.weekday() - regra['semana']) % 7)
    um = dt.date(ano, mes, 1)
    return um + dt.timedelta(days=(regra['semana'] - um.weekday()) % 7 + 7 * (regra['ordem'] - 1))


def cai(regra: dict, desde: dt.date, d: dt.date) -> bool:
    """O dia `d` é um dos da série que começa em `desde`?"""
    if d < desde:
        return False
    if regra['cada'] == 'dia':
        return True
    if regra['cada'] == 'semana':
        semanas = ((d - dt.timedelta(days=d.weekday())) - (desde - dt.timedelta(days=desde.weekday()))).days // 7
        return d.weekday() in regra['dias'] and semanas % regra['passo'] == 0
    if regra['cada'] == 'mes':
        return d == _no_mes(regra, d.year, d.month)
    dia = min(desde.day, calendar.monthrange(d.year, desde.month)[1])  # 29/02 num ano comum: dia 28
    return (d.month, d.day) == (desde.month, dia)


def dias_entre(regra: dict, desde: str, ate: str | None, sem: list[str], de: str, fim: str) -> list[str]:
    """Os dias da série entre `de` e `fim` (inclusos), fora os pulados."""
    comeco = dt.date.fromisoformat(desde)
    d = max(comeco, dt.date.fromisoformat(de))
    ultimo = min(dt.date.fromisoformat(fim), dt.date.fromisoformat(ate) if ate else dt.date.max)
    saida = []
    while d <= ultimo:
        if cai(regra, comeco, d) and d.isoformat() not in sem:
            saida.append(d.isoformat())
        d += dt.timedelta(days=1)
    return saida


def primeira(regra: dict, dia: str) -> str:
    """O primeiro dia da série em `dia` ou depois: "toda terça", dito com uma
    quarta, começa na terça seguinte."""
    d = dt.date.fromisoformat(dia)
    if regra['cada'] == 'semana':  # a semana de `dia` é a que vale, com qualquer passo
        regra = {**regra, 'passo': 1}
    for i in range(62):
        if cai(regra, d, d + dt.timedelta(days=i)):
            return (d + dt.timedelta(days=i)).isoformat()
    return dia


def acompanhar(regra: dict, antes: str, dia: str) -> dict:
    """Mudou a data da série sem mudar a repetição: "toda terça" movida pra uma
    quarta vira "toda quarta"; "todo dia 10", movida pro 12, "todo dia 12". Com
    mais de um dia na semana, a regra fica."""
    if antes == dia:
        return regra
    d = dt.date.fromisoformat(dia)
    if regra['cada'] == 'semana' and len(regra['dias']) == 1:
        return {**regra, 'dias': [d.weekday()]}
    if regra['cada'] == 'mes' and 'ordem' not in regra:
        return {**regra, 'dia': d.day}
    return regra
