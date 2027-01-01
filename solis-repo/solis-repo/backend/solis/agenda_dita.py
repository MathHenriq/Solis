"""A agenda dita em português, lida em código: marcar, ver, remarcar, cancelar e concluir.

31/12/2026, medindo a voz com a Groq de verdade: "marca reunião com a Bia quarta às 10h" foi parar em
03/01/2026, um ano atrás, com o Solis dizendo "agendada"; e "cancela a reunião com a Bia" ficou sem
resposta porque o limite grátis do minuto tinha acabado. O pedido simples de agenda não precisa de modelo:
o dia sai do relógio, a resposta sai na hora, de graça, e igual com qualquer cérebro.

Só o pedido lido inteiro: sobrou palavra que não se entende, faltou o dia, dois compromissos batem → None, e
vai pro cérebro com as ferramentas da agenda (assuntos.py). A confirmação diz sempre o dia com a data: um
engano de leitura aparece na hora."""
import datetime as dt
import re
import unicodedata

from . import banco, canal, memoria, repeticao

SEMANA = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
_SEM = ['segunda', 'terca', 'quarta', 'quinta', 'sexta', 'sabado', 'domingo']
_MESES = repeticao._MESES
VER_MAX = 8


def _plano(texto: str) -> str:
    """Sem acento e minúsculo, com o MESMO tamanho: a posição achada aqui vale no texto dele."""
    return ''.join((unicodedata.normalize('NFD', c)[0].lower()[:1] or c) for c in unicodedata.normalize('NFC', texto))


# — O dia e a hora ————————————————————————————————————————————————————————————————————————————————————————————————
_PRE = r'(?:(?:n[ao]|n?ess[ae]|n?est[ae]|pr[ao]|para(?: [ao])?|d[aeo]|em|ness[ae]|[ao]) )?'
_DS = r'(segunda|terca|quarta|quinta|sexta|sabado|domingo)(?:[- ]feira)?'
_DIAS = [
    ('hoje', re.compile(rf'\b(?:pra |para |de )?hoje\b')),
    ('depois', re.compile(rf'\b(?:pra |para |de )?depois de amanha\b')),
    ('amanha', re.compile(rf'\b(?:pra |para |de )?amanha\b')),
    ('semana', re.compile(rf'\b{_PRE}(?:proxim[ao] )?{_DS}\b(?: (?:que vem|da semana que vem|da proxima semana))?')),
    ('data', re.compile(rf'\b{_PRE}(?:dia )?(\d{{1,2}})(?:/(\d{{1,2}})(?:/(\d{{4}}|\d{{2}}))?| de ({"|".join(_MESES)})(?: de (\d{{4}}))?)(?![\dh:])')),
    ('dia', re.compile(rf'\b{_PRE}dia (\d{{1,2}})\b(?: (?:desse mes|deste mes|(do mes que vem)))?(?!\s*/)')),
    ('daqui', re.compile(r'\bdaqui (?:a )?(\d{1,2}|um|uma|dois|duas|tres|quatro|cinco|seis|sete|dez|quinze) (dias?|semanas?)\b')),
]
_N = {'um': 1, 'uma': 1, 'dois': 2, 'duas': 2, 'tres': 3, 'quatro': 4, 'cinco': 5, 'seis': 6, 'sete': 7, 'dez': 10, 'quinze': 15}
_HORA = re.compile(r'\b(?:(?:as|pras|para as|a partir das|la pelas|umas)\s+(\d{1,2})(?:(?::|h)(\d{2})|h)?(?:\s*(?:h|hs|horas?))?|(\d{1,2})(?:h(\d{2})?|:(\d{2}))(?:\s*(?:hs?|horas?))?|(?:ao |a )?(meio[- ]dia|meia[- ]noite))'
                   r'(?:\s+e\s+(meia))?(?:\s+da\s+(manha|tarde|noite))?(?![\w:])')


def _da_semana(alvo: int, trecho: str, hoje: dt.date) -> dt.date:
    """"Quarta" é a próxima; dita na própria quarta, a da semana que vem. "Que vem" com ela ainda nesta semana: a outra."""
    d = hoje + dt.timedelta(days=(alvo - hoje.weekday()) % 7 or 7)
    segunda = hoje + dt.timedelta(days=7 - hoje.weekday())
    if 'semana' in trecho:
        return segunda + dt.timedelta(days=alvo)
    return d + dt.timedelta(days=7) if re.search(r'que vem|proxim', trecho) and d < segunda else d


def dias_ditos(p: str, hoje: dt.date) -> list[tuple[dt.date, tuple[int, int]]] | None:
    """Os dias na frase (já em `_plano`) e onde estão. None: há um que não existe ("dia 32")."""
    saida: list[tuple[dt.date, tuple[int, int]]] = []
    livre = p
    try:
        for tipo, r in _DIAS:
            for m in r.finditer(livre):
                if tipo == 'hoje':
                    d = hoje
                elif tipo in ('amanha', 'depois'):
                    d = hoje + dt.timedelta(days=1 if tipo == 'amanha' else 2)
                elif tipo == 'semana':
                    d = _da_semana(_SEM.index(m[1]), m[0], hoje)
                elif tipo == 'daqui':
                    n = int(m[1]) if m[1].isdigit() else _N[m[1]]
                    d = hoje + dt.timedelta(days=n * (7 if m[2].startswith('semana') else 1))
                elif tipo == 'data':
                    mes = int(m[2]) if m[2] else _MESES.index(m[4]) + 1
                    ano = int(m[3] or m[5] or 0)
                    ano += 2000 if 0 < ano < 100 else 0
                    d = dt.date(ano or hoje.year, mes, int(m[1]))
                    if not ano and d < hoje:
                        d = d.replace(year=hoje.year + 1)
                else:
                    mais = 1 if m[2] or int(m[1]) < hoje.day else 0
                    ano, mes = divmod(hoje.year * 12 + hoje.month - 1 + mais, 12)
                    d = dt.date(ano, mes + 1, int(m[1]))
                saida.append((d, m.span()))
            livre = r.sub(lambda m: '\0' * len(m[0]), livre)  # "depois de amanhã" não é também "amanhã"
    except ValueError:
        return None
    # "Quarta, dia 6": o mesmo dia dito duas vezes.
    return sorted(saida, key=lambda x: x[1])


def horas_ditas(p: str) -> list[tuple[str, tuple[int, int]]] | None:
    saida = []
    for m in _HORA.finditer(p):
        if m[6]:
            h, mi = (12, 0) if 'dia' in m[6] else (0, 0)
        else:
            h, mi = int(m[1] or m[3]), int(m[2] or m[4] or m[5] or 0)
        if m[7]:
            mi = 30
        if m[8] in ('tarde', 'noite') and h < 12:
            h += 12
        if not (0 <= h < 24 and 0 <= mi < 60):
            return None
        saida.append((f'{h:02d}:{mi:02d}', m.span()))
    return saida


def _sem(texto: str, p: str, spans: list[tuple[int, int]]) -> tuple[str, str]:
    """O texto dele e o plano sem os pedaços já lidos."""
    for a, b in sorted(spans, reverse=True):
        texto, p = texto[:a] + ' ' + texto[b:], p[:a] + ' ' + p[b:]
    return texto, p


# — O nome do compromisso —————————————————————————————————————————————————————————————————————————————————————————
_ANTES = re.compile(r'^\s*(?:(?:solis|ei|oi|ok|por favor|entao|ai)\b[\s,]*)*(?:(?:voce )?(?:pode|consegue|poderia)\s+)?')
_MARCAR = re.compile(r'^(?:marca|marque|marcar|agenda|agende|agendar|coloca|coloque|colocar|poe|por|bota|botar|anota|anote|anotar|adiciona|adicione|adicionar)\b')
_NA_AGENDA = re.compile(r'\b(?:ai |pra mim |para mim )?(?:n[ao] (?:minha |meu )?(?:agenda|calendario))\b|\bpra mim\b|\bpara mim\b|^\s*ai\b|\bpor favor\b')
_EVENTO = re.compile(r'^(?:(?:um|uma|o|a|meu|minha|tenho|tenho um|tenho uma|vou ter|vou ter um|vou ter uma)\s+)*(?:reuniao|dentista|medic[oa]|consulta|exame|treino|aula|prova|call|entrevista|almoco|jantar|cafe|festa|'
                     r'aniversario|viagem|voo|show|jogo|academia|futebol|corrida|curso|palestra|evento|encontro|visita|terapia|barbeiro|vistoria|mentoria|daily|ingles|natacao)\b')
_PONTAS = re.compile(r'^(?:\s|[,.;:!-]|\b(?:um|uma|o|a|os|as|que|de|do|da|tenho|vou ter|compromisso|evento)\b(?=\s))+|(?:\s|[,.;:!-]|(?<=\s)\b(?:n[ao]|pr[ao]|para|as|a|o|de|d[ao]|em|e|com|la|ate|no dia|dia|entao|ta|pode ser|marcad[ao])\b)+$')
# O que não é nome: a frase conta outra coisa, ou tem mais coisa dentro.
_NAO_E_NOME = re.compile(r'\d|\b(?:foi|vai|sera|esta|ta|cancel\w*|adi\w+|desmarc\w*|remarc\w*|mud\w+|era|tive|queria|quero|como|porque|quando|se|nao|mas|acho|talvez|lembr\w+|avis\w+|ou|tod[oa]s?|cada|antes|ate|mes|semana|'
                         r'semanas|manha|tarde|noite|reais|hora|horas|minutos?|link|email|convid\w+|tarefa|lembrete|posicao|resumo|me|manda|cima|dela|dele|isso|isto|esse|essa|aquele|aquela)\b')


def _nome(texto: str, p: str) -> str | None:
    """O que sobrou é o nome do compromisso, ou None (sobrou frase demais)."""
    texto, p = re.sub(r'\s', ' ', texto), re.sub(r'\s', ' ', p)
    for _ in range(4):
        for m in reversed(list(_PONTAS.finditer(p))):
            texto, p = texto[:m.start()] + texto[m.end():], p[:m.start()] + p[m.end():]
    texto = re.sub(r'\s+', ' ', texto).strip(' ,.;:!?-')
    if not 3 <= len(texto) <= 60 or len(texto.split()) > 8 or _NAO_E_NOME.search(p) or re.search(r'[,;.?!\n]', re.sub(r'\b(?:[Dd]ra?|[Ss]ra?|[Pp]rofa?)\.', '', texto)) or re.match(r'(?:eu|ele|ela|a gente|nos|voce|com)\b', p.strip()):
        return None
    return texto[0].upper() + texto[1:]


def _selado(texto: str) -> bool:
    return memoria.eh_privado(texto) or bool(memoria.SENSIVEL.search(texto))


# — Dizer ————————————————————————————————————————————————————————————————————————————————————————————————————————
def hora_dita(h: str | None) -> str:
    hh, mm = (h or '0:00').split(':')
    return f'{int(hh)}h' + ('' if mm == '00' else mm)


def dia_dito(dia: str, hoje: dt.date) -> str:
    """"hoje", "amanhã, sexta (01/01)", "terça (05/01)": sempre com a data."""
    d = dt.date.fromisoformat(dia)
    n = (d - hoje).days
    data = f'{SEMANA[d.weekday()]} ({d:%d/%m}' + (f'/{d.year})' if abs(n) > 300 else ')')
    return 'hoje' if n == 0 else f'amanhã, {data}' if n == 1 else data


def _quando(c: dict, hoje: dt.date) -> str:
    return dia_dito(c['dia'], hoje) + (f' às {hora_dita(c["hora"])}' if c.get('hora') else '')


def _baixo(t: str) -> str:
    return t.lower() if t[:1].isupper() and not t[1:2].isupper() and ' ' not in t else t[0].lower() + t[1:] if t[1:2].islower() else t


def _r(texto: str, privada: bool = False, faz=None, tipo: str = 'agenda') -> dict:
    """`faz` só roda quando a resposta vale (rapidas.py lê a frase; quem guarda é o main)."""
    return {'tipo': tipo, 'texto': texto, 'tarefa': None, 'privada': privada, 'faz': faz}


# — Os pedidos ——————————————————————————————————————————————————————————————————————————————————————————————————
def marcar(texto: str, agora: dt.datetime) -> dict | None:
    texto = unicodedata.normalize('NFC', texto.strip())
    p, hoje = _plano(texto), agora.date()
    ini = _ANTES.match(p).end()
    texto, p = texto[ini:], p[ini:]
    pediu = _MARCAR.match(p)
    if p.rstrip().endswith('?') and not (pediu and ini):
        return None
    if pediu:
        texto, p = texto[pediu.end():], p[pediu.end():]
    elif not _EVENTO.match(p):
        return None
    texto, p = _sem(texto, p, [m.span() for m in _NA_AGENDA.finditer(p)])
    horas = horas_ditas(p)
    if horas is None or len(horas) > 1:
        return None
    hora = horas[0][0] if horas else None
    texto, p = _sem(texto, p, [s for _, s in horas])
    regra = repeticao.ler(p) if not re.search(r'\bate\b', p) else None
    if regra:
        # "Toda terça e quinta": o pedaço da repetição sai inteiro.
        onde = [m.span() for r in (repeticao._ORDINAL, repeticao._ALTERNADO, repeticao._A_CADA, repeticao._QUINZENA, repeticao._TODA, repeticao._UTEIS, repeticao._FIM_DE_SEMANA,
                                   repeticao._DIA_DO_MES, repeticao._TODO_DIA) if (m := r.search(p))]
        a, b = min(x for x, _ in onde), max(y for _, y in onde)
        if len(p[a:b].split()) > 14 or dias_ditos(p[:a] + ' ' * (b - a) + p[b:], hoje):
            return None
        texto, p = _sem(texto, p, [(a, b)])
        dia = repeticao.primeira(regra, (hoje + dt.timedelta(days=int(bool(hora) and hora <= f'{agora:%H:%M}'))).isoformat())
    else:
        dias = dias_ditos(p, hoje)
        if not dias or len({d for d, _ in dias}) != 1:
            return None
        d = dias[0][0]
        # "Quinta às 19h" dito na quinta de manhã é hoje.
        if hora and hora > f'{agora:%H:%M}' and d == hoje + dt.timedelta(days=7) and re.search(rf'\b{_SEM[hoje.weekday()]}\b', p) and not re.search(r'que vem|proxim|semana', p):
            d = hoje
        if d < hoje or (d == hoje and hora and hora <= f'{agora:%H:%M}'):
            return None
        dia = d.isoformat()
        texto, p = _sem(texto, p, [s for _, s in dias])
    nome = _nome(texto, p)
    if not nome or (not pediu and not hora and not regra):
        return None
    privada = _selado(nome)
    if ja := next((c for c in banco.compromissos(dia, dia, 200) if c.get('hora') == hora and _plano(c['titulo']) == _plano(nome)), None):
        return _r(f'Já está na agenda: {_baixo(ja["titulo"])}, {_quando(ja, hoje)}.', privada)
    junto = next((c for c in banco.compromissos(dia, dia, 200) if hora and c.get('hora') == hora), None)
    quando = (f'{repeticao.dizer(regra)}' + (f' às {hora_dita(hora)}' if hora else '') + f', a partir de {dia_dito(dia, hoje)}') if regra else _quando({'dia': dia, 'hora': hora}, hoje)
    return _r(f'Na agenda: {_baixo(nome)}, {quando}.' + (f' Nesse horário você já tem {_baixo(junto["titulo"])}.' if junto else ''), privada or bool(junto and junto.get('privado')),
              lambda conversa: banco.adicionar_compromisso(nome, dia, hora, None, None, conversa, privado=privada, repete=regra))


_VER = re.compile(r'^(?:e )?(?:(?:o )?que (?:e que )?(?:eu )?(?:tenho|tem)(?: (?:marcado|pra fazer|de compromisso|agendado))?|(?:me )?(?:mostra|mostre|fala|diz|le) (?:a )?minha agenda|(?:qual|como)(?: e| esta| ta| fica)? (?:a )?minha agenda'
                  r'|(?:a )?minha agenda|(?:eu )?tenho (?:algum compromisso|alguma coisa|algo|compromissos?)(?: marcad[ao])?|quais (?:sao )?(?:os )?meus compromissos|meus compromissos)'
                  r'(?: marcad[ao]| n?a (?:minha )?agenda)?\b')
_PERIODOS = [
    (re.compile(r'\b(?:pra |para |n?a |n|da )?(?:semana que vem|proxima semana)\b'), 'semana_que_vem'), (re.compile(r'\b(?:pra |para |n|d)?(?:essa|esta|a) semana\b'), 'semana'),
    (re.compile(r'\b(?:pra |para |n|d)?(?:esse|este|o) (?:fim|final) de semana\b'), 'fim'), (re.compile(r'\b(?:pra |para |n?o |do )?(?:mes que vem|proximo mes)\b'), 'mes_que_vem'),
    (re.compile(r'\b(?:pra |para |n|d)?(?:esse|este|o) mes\b'), 'mes'), (re.compile(r'\b(?:pra |para |n?os |nesses |esses )?proximos dias\b'), 'proximos'),
]


def ver(texto: str, agora: dt.datetime) -> dict | None:
    """"O que eu tenho marcado pra semana que vem?": a do Solis e a de fora (Google, Outlook)."""
    p, hoje = _plano(texto.strip()), agora.date()
    p = re.sub(r'[?!.,]+', ' ', p[_ANTES.match(p).end():])
    m = _VER.match(re.sub(r'\s+', ' ', p).strip())
    if not m:
        return None
    resto = re.sub(r'\s+', ' ', p).strip()[m.end():].strip()
    seg = hoje - dt.timedelta(days=hoje.weekday())
    quais = [(nome, x) for r, nome in _PERIODOS if (x := r.search(resto))]
    if quais:
        nome, x = quais[0]
        resto = (resto[:x.start()] + resto[x.end():]).strip()
        um = hoje.replace(day=1)
        outro = (um + dt.timedelta(days=32)).replace(day=1)
        de, ate, quem = {'semana': (hoje, seg + dt.timedelta(days=6), 'Até domingo'), 'semana_que_vem': (seg + dt.timedelta(days=7), seg + dt.timedelta(days=13), 'Semana que vem'),
                         'fim': (max(hoje, seg + dt.timedelta(days=5)), seg + dt.timedelta(days=6), 'No fim de semana'), 'mes': (hoje, outro - dt.timedelta(days=1), 'Até o fim do mês'),
                         'mes_que_vem': (outro, (outro + dt.timedelta(days=32)).replace(day=1) - dt.timedelta(days=1), 'Mês que vem'),
                         'proximos': (hoje, hoje + dt.timedelta(days=6), 'Nos próximos sete dias')}[nome]
    else:
        dias = dias_ditos(resto, hoje)
        if dias is None or len(dias) > 1:
            return None
        if dias:
            de = ate = dias[0][0]
            resto = _sem(resto, resto, [dias[0][1]])[1].strip()
        else:
            de = ate = hoje
        quem = 'amanhã' if (de - hoje).days == 1 else dia_dito(de.isoformat(), hoje)
        quem = quem[0].upper() + quem[1:]
    if resto and not re.fullmatch(r'(?:marcado|na agenda|na minha agenda|pra|para|agora)', resto):
        return None
    itens = [{**c, 'fora': False} for c in banco.compromissos(de.isoformat(), ate.isoformat(), 200)]
    if canal.de_fora():  # pelo Telegram: ele sabe que tem algo naquela hora, e o que é fica no Solis
        itens = [{**c, 'titulo': 'Um compromisso privado', 'onde': None, 'privado': False} if c.get('privado') else c for c in itens]
    try:
        from . import agendas_de_fora
        itens += [{'titulo': e['titulo'], 'dia': e['inicio'].date().isoformat(), 'hora': f'{e["inicio"]:%H:%M}', 'onde': e.get('onde'), 'privado': False, 'fora': True}
                  for e in agendas_de_fora.eventos(de, ate, esperar=False) if e.get('inicio')]
    except Exception:  # noqa: BLE001 — a de fora fora do ar não tira a do Solis
        memoria.log.debug('agenda de fora na pergunta', exc_info=True)
    itens.sort(key=lambda c: (c['dia'], c.get('hora') or ''))
    if not itens:
        return _r(f'{quem}: nada na agenda.' if de != ate else f'Nada na agenda {_baixo(quem)}.')
    por_dia: dict[str, list[str]] = {}
    for c in itens[:VER_MAX]:
        por_dia.setdefault(c['dia'], []).append(_baixo(c['titulo']) + (f' às {hora_dita(c["hora"])}' if c.get('hora') else '') + (f' ({c["onde"]})' if c.get('onde') else ''))
    mais = f' E mais {len(itens) - VER_MAX}.' if len(itens) > VER_MAX else ''

    def junta(l):
        return l[0] if len(l) == 1 else ', '.join(l[:-1]) + ' e ' + l[-1]
    texto_ = (f'{quem} você tem {junta(next(iter(por_dia.values())))}.' if de == ate
              else f'{quem}: ' + '; '.join(f'{dia_dito(d, hoje)}, {junta(l)}' for d, l in por_dia.items()) + '.')
    return _r(texto_ + mais, any(c.get('privado') for c in itens[:VER_MAX]))


_CANCELAR = re.compile(r'^(?:cancela|cancele|cancelar|desmarca|desmarque|desmarcar|tira|tire|tirar|remove|remova|apaga|apague)\b')
_REMARCAR = re.compile(r'^(?:muda|mude|mudar|remarca|remarque|remarcar|passa|passe|passar|adia|adie|adiar|joga|empurra|move|transfere)\b')
_TODOS = re.compile(r'\b(?:de vez|pra sempre|para sempre|tod[oa]s(?: [oa]s)?)\b')


def _achar(nome: str, dias: list[dt.date], hora: str | None, hoje: dt.date) -> dict | None:
    """O compromisso de que ele fala, só se for um: de dois, quem pergunta é o cérebro."""
    from . import corpo
    de, ate = (dias[0], dias[0]) if dias else (hoje, hoje + dt.timedelta(days=corpo.DESMARCAR_DIAS))
    itens = [c for c in banco.compromissos(de.isoformat(), ate.isoformat()) if not hora or c.get('hora') == hora]
    achados = corpo._os_que_batem(nome, itens) if corpo.palavras_do_nome(nome) else (itens if dias else [])
    return achados[0] if achados and len({c['id'] for c in achados}) == 1 else None


def cancelar(texto: str, agora: dt.datetime) -> dict | None:
    texto = unicodedata.normalize('NFC', texto.strip())
    p, hoje = _plano(texto), agora.date()
    p = p[_ANTES.match(p).end():]
    m = _CANCELAR.match(p)
    if not m or re.search(r'\b(?:lembrete|tarefa)\b', p):
        return None
    # "Apaga o treino de hoje" pode ser o treino anotado (treino.py), e "tira a foto" não é agenda: esses só com o nome dela.
    if re.match(r'tir|remov|apag', p) and not re.search(r'\b(?:agenda|calendario|compromisso|reuniao)\b', p):
        return None
    p = _NA_AGENDA.sub(' ', p[m.end():])
    dias, horas = dias_ditos(p, hoje), horas_ditas(p)
    if dias is None or horas is None or len({d for d, _ in dias}) > 1 or len(horas) > 1:
        return None
    _, nome = _sem(p, p, [s for _, s in dias] + [s for _, s in horas])
    todos = bool(_TODOS.search(nome)) and not dias
    nome = _TODOS.sub(' ', nome)
    c = _achar(nome, [d for d, _ in dias], horas[0][0] if horas else None, hoje)
    if not c or len(re.findall(r'\w+', nome)) > 9:
        return None
    if c.get('repete') and todos:
        return _r(f'Desmarcado: {_baixo(c["titulo"])} ({c["repete"]}) saiu da agenda de {dia_dito(c["dia"], hoje)} em diante.', bool(c.get('privado')),
                  lambda conversa: banco.apagar_compromisso(c['id'], c['dia'], so_este=False))
    return _r(f'Desmarcado: {_baixo(c["titulo"])}, {_quando(c, hoje)}.' + (f' Os outros ({c["repete"]}) continuam.' if c.get('repete') else ''), bool(c.get('privado')),
              lambda conversa: banco.apagar_compromisso(c['id'], c['dia'] if c.get('repete') else None, so_este=True))


def remarcar(texto: str, agora: dt.datetime) -> dict | None:
    """"Passa a reunião com a Bia pra quinta às 11h": o que vem depois do último "pra" é o novo."""
    texto = unicodedata.normalize('NFC', texto.strip())
    p, hoje = _plano(texto), agora.date()
    p = p[_ANTES.match(p).end():]
    m = _REMARCAR.match(p)
    if not m or re.search(r'\b(?:lembrete|tarefa)\b', p):
        return None
    p = _NA_AGENDA.sub(' ', p[m.end():])
    corte = list(re.finditer(r'\b(?:pr[ao]s?|para(?: [ao]s?)?)\b', p))
    if not corte:
        return None
    velho, novo = p[:corte[-1].start()], p[corte[-1].start():]
    if len(corte) > 1 and dias_ditos(p[corte[-2].start():corte[-1].start()], hoje):  # "pra quinta pras 11h"
        velho, novo = p[:corte[-2].start()], p[corte[-2].start():]
    dv, hv, dn, hn = dias_ditos(velho, hoje), horas_ditas(velho), dias_ditos(novo, hoje), horas_ditas(novo)
    if None in (dv, hv, dn, hn) or len(dv) > 1 or len(hv) > 1 or len({d for d, _ in dn}) > 1 or len(hn) > 1 or not (dn or hn):
        return None
    if _sem(novo, novo, [s for _, s in dn] + [s for _, s in hn])[1].strip(' .,!') not in ('', 'pra', 'pro', 'para', 'pras'):
        return None
    c = _achar(_sem(velho, velho, [s for _, s in dv] + [s for _, s in hv])[1], [d for d, _ in dv], hv[0][0] if hv else None, hoje)
    if not c:
        return None
    dia, hora = dn[0][0].isoformat() if dn else c['dia'], hn[0][0] if hn else c.get('hora')
    if f'{dia}T{hora or "23:59"}' <= f'{agora:%Y-%m-%dT%H:%M}':
        return None
    return _r(f'Remarcado: {_baixo(c["titulo"])}, agora {_quando({"dia": dia, "hora": hora}, hoje)}.' + (f' Os outros ({c["repete"]}) continuam como estavam.' if c.get('repete') else ''), bool(c.get('privado')),
              lambda conversa: banco.mudar_compromisso(c['id'], c['dia'] if c.get('repete') else None, so_este=bool(c.get('repete')), dia=dia, hora=hora))


# — As tarefas ———————————————————————————————————————————————————————————————————————————————————————————————————
_FEITA = re.compile(r'^(?:ja )?(?:risca|risque|conclui|conclua|concluir|terminei|acabei|fiz|finalizei|marca como feit[ao]|da baixa em|da baixa n[ao])\b')
_JA_FEZ = re.compile(r'^(?:eu )?ja (paguei|liguei|comprei|mandei|enviei|entreguei|levei|busquei|marquei|renovei|resolvi|estudei|terminei|respondi|arrumei|limpei|devolvi|agendei|falei)\b')
_APAGA_TAREFA = re.compile(r'^(?:cancela|cancele|apaga|apague|tira|tire|remove|remova)\b.*\b(?:lembrete|tarefa)\b')
_SOBRA_TAREFA = re.compile(r'\b(?:ja|a|o|as|os|de|do|da|que|pra|para|tarefa|lembrete|como|feit[ao]|lista|na|no|ai|minha|meu|por favor)\b')


def as_tarefas(nome: str) -> list[dict]:
    """As tarefas abertas que têm todas as palavras ditas."""
    from . import corpo
    ditas = corpo.palavras_do_nome(_SOBRA_TAREFA.sub(' ', _plano(nome)))
    return [t for t in banco.tarefas_abertas(200) if ditas and ditas <= corpo.palavras_do_nome(t['texto'])]


def tarefa(texto: str, agora: dt.datetime) -> dict | None:
    p = _plano(unicodedata.normalize('NFC', texto.strip()))
    p = p[_ANTES.match(p).end():]
    if (j := _JA_FEZ.match(p)) and not re.search(r'\d|\?', p):
        # "Já paguei a luz" com a tarefa "Pagar a conta de luz" aberta: o verbo é o mesmo, e o resto é dela.
        achadas = [t for t in as_tarefas(re.sub(r'\bconta\b', ' ', p[j.end():])) if _plano(t['texto']).startswith(j[1][:3])]
        if len(achadas) != 1:
            return None
        t = achadas[0]
        return _r(f'Risquei da lista: {_baixo(t["texto"])}.' + (' Se quiser lançar o gasto, me diz o valor.' if j[1] in ('paguei', 'comprei') else ''),
                  bool(t.get('privada')), lambda conversa: banco.mudar_tarefa(t['id'], feita=True), 'tarefas')
    apaga = bool(_APAGA_TAREFA.match(p))
    m = re.match(r'^\w+\b', p) if apaga else _FEITA.match(p)
    if not m or p.rstrip().endswith('?'):
        return None
    achadas = as_tarefas(p[m.end():])
    if len(achadas) != 1:
        return None
    t = achadas[0]
    if apaga:
        return _r(f'Apaguei: {_baixo(t["texto"])}.', bool(t.get('privada')), lambda conversa: banco.apagar_tarefa(t['id']), 'tarefas')
    return _r(f'Feito: {_baixo(t["texto"])}. Risquei da lista.', bool(t.get('privada')), lambda conversa: banco.mudar_tarefa(t['id'], feita=True), 'tarefas')


def ler(texto: str, agora: dt.datetime) -> dict | None:
    """O primeiro que lê a frase inteira. Quem manda "me lembra" é o rapidas (memoria.lembrete_rapido)."""
    if len(texto) > 160 or '\n' in texto.strip() or re.search(r'\bme (?:lembr|avis)', _plano(texto)):
        return None
    for faz in (ver, cancelar, remarcar, tarefa, marcar):
        if r := faz(texto, agora):
            return r
    return None
