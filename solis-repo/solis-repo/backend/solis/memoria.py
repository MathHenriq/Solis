"""O que o Solis aprende sobre o Matheus, conversa a conversa.

Dois caminhos, e o segundo existe porque o primeiro erra:

1. Automático — depois de cada resposta, uma segunda pergunta ao modelo: "o que
   o Matheus disse aqui que vale guardar?". Roda em segundo plano, depois que a
   resposta já apareceu, então não atrasa a conversa.
2. Pedido — se a mensagem pede pra guardar ("grave", "anote", "lembre que..."),
   algo É guardado, mesmo que o modelo não ache nada ou o Ollama esteja fora.
   Um modelo de 3B decide mal o que é relevante; o que o Matheus pediu não pode
   depender dessa decisão.

A mesma pergunta tira as tarefas ("me lembra de pagar a luz dia 15", "tenho que
entregar o relatório sexta às 14h"), com o prazo já em data: uma chamada só ao
modelo de fundo, e não duas.
"""
import asyncio
import datetime as dt
import logging
import re
import unicodedata

from . import banco, busca, consumo, ollama, pessoa, psia, repeticao

log = logging.getLogger('solis.memoria')

# Imperativos de guardar. "lembra" e "guarda" ficam de fora de propósito: são
# como se PERGUNTA ("você lembra o que...?", "ele guarda as conversas?").
PEDIDO = re.compile(r'\b(grave|guarde|anote|memorize|lembre(-se)?|registre)\b', re.IGNORECASE)

# Pedido explícito de sigilo. Como o PEDIDO: se a palavra está lá, vale, mesmo
# que o modelo não tenha achado o assunto sensível.
PRIVADO = re.compile(r'\b(privad[oa]s?|confidencia(l|is)|sigilos[oa]s?|segredo)\b', re.IGNORECASE)

# Tarefa de saúde, dinheiro ou documento é privada: selada, fora dos avisos, e só pra
# quem ele liberou (psia.liberados). Por palavra, e não pelo modelo: pedido o campo `privada` na
# tarefa, o qwen3:8b acertou 9 e 10 de 11 casos em duas medições (09/11/2026) —
# a fatura do cartão e o psiquiatra saíam pra nuvem — e cada frase a mais na
# instrução fazia ele errar outra coisa (a data de "quinta", "grave" virando
# tarefa). Errar pra mais privada só tira a tarefa do pedido à nuvem.
SENSIVEL = re.compile(
    r'\b(exames?|consultas?|m[eé]dic[oa]s?|dentista|psic[oó]log[oa]|psiquiatra|terapia|rem[eé]dios?|'
    r'hospital|vacinas?|cirurgia|sa[uú]de|fatura|cart[aã]o|boletos?|banco|pix|impostos?|'
    r'empr[eé]stimo|sal[aá]rio|senhas?|cpf|rg|passaporte|cnh)\b',
    re.IGNORECASE,
)

# Quantas memórias existentes o extrator vê, as mais ligadas à mensagem. Mandar
# todas não escala; e ele só precisa das do mesmo assunto pra notar o que mudou.
CANDIDATAS = 15

# Tema de uma memória pedida que não passou pelo modelo.
TEMA_PEDIDO = 'Pedido direto'

INSTRUCAO = (
    'Você extrai memórias sobre o usuário a partir da última mensagem dele.\n\n'
    'Uma memória é um fato duradouro e útil no futuro: quem ele é, trabalho, '
    'estudos, preferências, rotina, projetos, pessoas próximas, decisões.\n'
    'NÃO é memória: perguntas, cumprimentos, pedidos de tarefa, conhecimento '
    'geral, e qualquer coisa que já esteja nas memórias guardadas.\n'
    'Só vale o que o USUÁRIO afirmou. O contexto anterior serve pra entender a '
    'mensagem, não como fonte.\n\n'
    'Cada memória: uma frase curta em terceira pessoa, sem o nome dele '
    '("Trabalha na Syngenta."), e um tema curto que agrupe ("Trabalho", '
    '"Preferências de comunicação", "Projeto Solis").\n'
    'Marque privada = true quando for saúde, senha ou credencial, dinheiro e '
    'finanças, documentos pessoais, ou quando ele disser que é privado. Memória '
    'privada nunca sai do computador dele.\n'    'Se a memória nova CORRIGE ou ATUALIZA uma já guardada (mudou de emprego, '
    'de cidade, de opinião), ponha em substitui o número dela; senão, 0. Só '
    'substitua quando a nova tornar a antiga falsa — fato novo sobre o mesmo '
    'assunto não é substituição.\n'
    'Sem nada novo, devolva a lista vazia.'
)

# Medido em 09/11/2026 no qwen3:8b, 20 mensagens (tarefas com e sem prazo, "dia
# 15", "sexta às 14h", "fim do mês", "daqui a duas semanas", duas tarefas numa
# mensagem, saúde e dinheiro; e o que não é tarefa: pergunta, pedido pro Solis
# fazer agora, o que já foi feito, fatos): 20 de 20 tarefas com o prazo certo,
# 11 de 11 com a privacidade certa e 20 de 20 com as memórias certas, em ~10 s
# — o mesmo tempo da extração só de memórias. O que levou lá: o calendário dos
# próximos dias no pedido (o modelo copia a data em vez de fazer conta); "pedido
# pro Solis fazer agora não é tarefa" ("me ajuda a escrever um email" virava
# tarefa); e o que o código faz depois — _prazo, _eh_a_tarefa, corrigir_data e
# SENSIVEL. O modelo é determinístico pra um mesmo pedido, mas cada frase mudada
# na instrução troca qual caso ele erra: tirar a hora de "Agora", pôr "daqui a N
# dias" no calendário ou pedir `privada` na tarefa, todos pioraram. Por isso a
# instrução ficou como está, e as contas foram pro código.
INSTRUCAO_TAREFAS = (
    '\n\nTarefas: além das memórias, extraia as tarefas que o USUÁRIO disse que ELE precisa '
    'fazer depois, ou pediu pra lembrar ("me lembra de...", "tenho que...", "preciso... até sexta"). '
    'Cada tarefa: a ação, curta, no infinitivo e começando com maiúscula ("Pagar a conta de luz", '
    '"Reunião com o orientador" — nunca "Lembrar de..."); o prazo como AAAA-MM-DD, tirado do '
    'calendário da mensagem, ou "" se ele não disse quando (nunca a data de agora por padrão); a '
    'hora como HH:MM se ele disse uma hora ou um período ("à noite" = 20:00, "de manhã" = 09:00), ou "".\n'
    'NÃO é tarefa: pedido pro Solis fazer algo agora, nesta conversa ("me ajuda a escrever um email", '
    '"pode resumir isso?") — quem faz é o Solis, não o usuário; o que já foi feito; pergunta.\n'
    'Uma tarefa NUNCA vai também em memórias: compromisso e coisa a fazer são só tarefa.'
)
# Compromisso: o que tem dia marcado em que ele vai ESTAR em algum lugar. Medido
# em 09/11/2026 no qwen3:8b, 22 mensagens (consulta, reunião com duração e meio,
# "das 11h30 às 13h", viagem sem hora, e as tarefas e não-tarefas das medições
# anteriores): 18 de 18 compromissos e 18 de 18 tarefas certos, 22 de 22 nas
# memórias, em ~13 s. Os dois cortes no código: compromisso numa mensagem que
# fala em cancelar, desmarcar ou adiar não é criado ("a reunião de amanhã foi
# cancelada" virava compromisso), e a tarefa que repete um compromisso sai
# ("reunião com o orientador" saía nos dois). A repetição ("toda terça") não está
# aqui de propósito: o modelo dá o próximo dia, como antes, e a regra é lida em
# código da mensagem (repeticao.py, 28/12/2026), sem mexer no prompt medido.
INSTRUCAO_COMPROMISSOS = (
    '\n\nCompromissos: o que tem dia (e quase sempre hora) marcado em que o USUÁRIO vai ESTAR '
    'em algum lugar ou com alguém — reunião, consulta, aula, treino, viagem, evento. Vai em '
    'compromissos, NUNCA em tarefas. Tarefa é algo que ele precisa FAZER até um prazo ("pagar", '
    '"entregar", "comprar", "marcar a consulta"). Cada compromisso: o título curto ("Consulta com o '
    'dentista"); o dia como AAAA-MM-DD, do calendário; a hora de início HH:MM ou ""; a duração em '
    'minutos se ele disse (ou o fim), senão 0; o lugar ou meio ("Google Meet", "academia") ou "". '
    'O que já aconteceu ou foi cancelado não é compromisso.'
)
CANCELADO = re.compile(r'\b(cancel\w+|desmar[cq]\w+|adi(?:ad[oa]s?|ou|ei|a|e|ar))\b', re.IGNORECASE)

DIAS = ['segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado', 'domingo']
CALENDARIO_DIAS = 35

ESQUEMA = {
    'type': 'object',
    'properties': {
        'memorias': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'texto': {'type': 'string'},
                    'tema': {'type': 'string'},
                    'privada': {'type': 'boolean'},
                    # 0 em vez de null: união de tipos é onde a gramática de
                    # formato de modelo pequeno mais tropeça.
                    'substitui': {'type': 'integer'},
                },
                'required': ['texto', 'tema', 'privada', 'substitui'],
            },
        }
    },
    'required': ['memorias'],
}


# Com tarefas: o mesmo esquema e mais a lista delas. A conversa importada não
# usa este — tarefa de anos atrás não é tarefa de hoje.
ESQUEMA_COM_TAREFAS = {
    **ESQUEMA,
    'properties': {
        **ESQUEMA['properties'],
        'tarefas': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {'texto': {'type': 'string'}, 'prazo': {'type': 'string'}, 'hora': {'type': 'string'}},
                'required': ['texto', 'prazo', 'hora'],
            },
        },
    },
    'required': ['memorias', 'tarefas'],
}
# E com compromissos: é este que vai pro modelo nas conversas de agora.
ESQUEMA_COMPLETO = {
    **ESQUEMA_COM_TAREFAS,
    'properties': {
        **ESQUEMA_COM_TAREFAS['properties'],
        'compromissos': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'titulo': {'type': 'string'}, 'dia': {'type': 'string'}, 'hora': {'type': 'string'},
                    'duracao': {'type': 'integer'}, 'onde': {'type': 'string'},
                },
                'required': ['titulo', 'dia', 'hora', 'duracao', 'onde'],
            },
        },
    },
    'required': ['memorias', 'tarefas', 'compromissos'],
}


def calendario(agora: dt.datetime, dias: int | None = None) -> str:
    """O dia de hoje e os próximos, cada um com a data."""
    linhas = [f'Agora: {DIAS[agora.weekday()]}, {agora:%d/%m/%Y}, {agora:%H:%M}.', 'Calendário dos próximos dias:']
    for i in range(dias or CALENDARIO_DIAS):
        d = agora.date() + dt.timedelta(days=i)
        extra = ' (hoje)' if i == 0 else ' (amanhã)' if i == 1 else ''
        linhas.append(f'{DIAS[d.weekday()]} {d:%d/%m} = {d:%Y-%m-%d}{extra}')
    return '\n'.join(linhas)


def _prazo(tarefa: dict, agora: dt.datetime) -> tuple[str | None, str | None]:
    """(prazo, hora) validados. Sem prazo dito, o modelo às vezes devolve o
    "Agora" do pedido — "anota aí: comprar ração" saía pra hoje, na hora exata
    do pedido (medido). Prazo de hoje na hora de agora é essa cópia: sem prazo."""
    prazo, hora = (tarefa.get('prazo') or '').strip(), (tarefa.get('hora') or '').strip()
    try:
        dt.date.fromisoformat(prazo)
    except ValueError:
        return None, None
    if not re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', hora):
        hora = ''
    if (prazo, hora) == (f'{agora:%Y-%m-%d}', f'{agora:%H:%M}'):
        return None, None
    return prazo, hora or None


# As duas contas em que o modelo erra, medidas (09/11/2026): o dia da semana
# ("quinta às 15h" saía na quarta, 11/11, em 2 de 4 versões da instrução) e o
# "daqui a N semanas" (duas semanas saía 01/12 e 02/12 em vez de 23/11). As duas
# são conta, e conta o código faz certo. Só quando a mensagem tem UMA tarefa e
# UMA expressão dessas: com duas, não dá pra saber qual data é de qual.
SEMANA = {
    'segunda': 0, 'terça': 1, 'terca': 1, 'quarta': 2, 'quinta': 3, 'sexta': 4, 'sábado': 5, 'sabado': 5,
    'domingo': 6,
}
NUMEROS = {'um': 1, 'uma': 1, 'dois': 2, 'duas': 2, 'três': 3, 'tres': 3, 'quatro': 4, 'cinco': 5, 'seis': 6,
           'sete': 7, 'oito': 8, 'nove': 9, 'dez': 10, 'quinze': 15}
DIA_DA_SEMANA = re.compile(r'\b(segunda|terça|terca|quarta|quinta|sexta|sábado|sabado|domingo)(-feira)?\b', re.I)
DAQUI_A = re.compile(r'\b(?:daqui a|em|dentro de)\s+(\d+|' + '|'.join(NUMEROS) + r')\s+(dias?|semanas?)\b', re.I)


# A hora de um lembrete, calculada em código antes da resposta (11/11/2026): o
# modelo local sem raciocínio acertava "daqui a 30 minutos", mas em "às 15h"
# respondia 15:13 — copiava os minutos de agora. A mesma hora vai pra resposta
# (no contexto) e pra tarefa (aprender), então o que ele fala é o que avisa.
_MINUTOS = {**NUMEROS, 'vinte': 20, 'trinta': 30, 'quarenta': 40, 'cinquenta': 50, 'meia': 30}
_DAQUI_HORA = re.compile(
    r'\b(?:daqui a|daqui|em|dentro de)\s+(?:mais ou menos\s+|uns\s+|umas\s+|uma\s+(?=meia))?'
    r'(\d+|' + '|'.join(sorted(_MINUTOS, key=len, reverse=True)) + r')\s+'
    r'(minutos?|min|horas?|hora)(\s+e\s+meia)?\b',
    re.I,
)
_AS_HORA = re.compile(
    r'\b(?:às|as|pras|para as|lá pelas|la pelas)\s+(\d{1,2})(?:[:h](\d{2}))?(?:\s*(?:h|hs|horas?))?'
    r'(\s+da\s+(?:tarde|noite))?(?!\s*(?:minutos?|dias?))\b',
    re.I,
)


def hora_pedida(mensagem: str, agora: dt.datetime) -> tuple[str, str, bool] | None:
    """(dia, HH:MM) de um lembrete dito com hora: "daqui a 30 minutos", "daqui a
    uma hora e meia", "em meia hora", "às 15h", "às 3 da tarde". None se a
    mensagem não diz hora. Hora já passada hoje ("às 8h", dito às 10h) é amanhã.
    O terceiro valor diz se é relativa ("daqui a"): só aí o dia vem daqui — em
    "quinta às 15h", o dia é o da quinta (corrigir_data), e daqui vem só a hora."""
    m = _DAQUI_HORA.search(mensagem)
    if m:
        n, unidade, e_meia = m.group(1).lower(), m.group(2).lower(), m.group(3)
        valor = int(n) if n.isdigit() else _MINUTOS.get(n, 0)
        if n == 'meia':
            minutos = 30
        elif unidade.startswith('hora'):
            minutos = valor * 60 + (30 if e_meia else 0)
        else:
            minutos = valor
        if minutos <= 0 or minutos > 24 * 60:
            return None
        quando = agora + dt.timedelta(minutes=minutos)
        return quando.date().isoformat(), f'{quando:%H:%M}', True
    m = _AS_HORA.search(mensagem)
    if m:
        h, mi = int(m.group(1)), int(m.group(2) or 0)
        if m.group(3) and h < 12:
            h += 12
        if not (0 <= h < 24 and 0 <= mi < 60):
            return None
        quando = agora.replace(hour=h, minute=mi, second=0, microsecond=0)
        # O dia dito manda: "amanhã às 15h" dito de manhã é amanhã, não hoje;
        # "quinta às 15h" é a próxima quinta (a conta do corrigir_data).
        dito = _DIA_DITO.search(mensagem)
        if dito and dito.group(0).lower().startswith('depois'):
            quando += dt.timedelta(days=2)
        elif dito:
            quando += dt.timedelta(days=1)
        elif DIA_DA_SEMANA.search(mensagem):
            dia = corrigir_data(mensagem, (agora.date() + dt.timedelta(days=1)).isoformat(), agora)
            quando = dt.datetime.combine(dt.date.fromisoformat(dia), quando.time())
        elif quando <= agora:
            quando += dt.timedelta(days=1)
        return quando.date().isoformat(), f'{quando:%H:%M}', False
    return None


_DIA_DITO = re.compile(r'\b(?:depois de amanh[aã]|amanh[aã])\b', re.I)

_PEDIDO_LEMBRETE = re.compile(
    r'\b(?:me\s+)?(?:lembra|lembre|lembro|lembrar|avisa|avise|chama|chame)(?:-me)?\s+(?:de\s+|pra\s+|para\s+|que\s+)?(.+)',
    re.I,
)


def lembrete_rapido(mensagem: str, agora: dt.datetime) -> dict | None:
    """"Me lembra de beber água daqui a 20 minutos" → {'texto': 'Beber água',
    'prazo', 'hora'}, sem modelo nenhum: a tarefa (e o aviso) existe antes da
    resposta. A extração de fundo levava ~25 s pra anotar (11/11/2026: "colocar
    uma coisa na agenda tem que ser extremamente rápido"). None se a mensagem
    não é um pedido de lembrete com hora — aí fica com a extração de sempre."""
    pedida = hora_pedida(mensagem, agora)
    m = _PEDIDO_LEMBRETE.search(mensagem)
    if not pedida or not m:
        return None
    oque = m.group(1)
    # Tira a hora de onde estiver ("daqui a 20 minutos", "às 15h") e o que sobra.
    for regex in (_DAQUI_HORA, _AS_HORA, _DIA_DITO, DIA_DA_SEMANA):
        oque = regex.sub(' ', oque)
    oque = re.sub(r'\b(?:hoje|na|no)\s*$', '', oque.strip(), flags=re.I)
    oque = re.sub(r'\s+', ' ', oque).strip(' .,!?;:-')
    oque = re.sub(r'\b(?:mais ou menos|por favor|tá|ta)$', '', oque, flags=re.I).strip(' .,!?;:-')
    oque = re.sub(r'^(?:de|pra|para|que)\s+', '', oque, flags=re.I)
    if len(oque) < 3:
        return None
    return {'texto': oque[0].upper() + oque[1:], 'prazo': pedida[0], 'hora': pedida[1]}


JA_NA_AGENDA_MIN = 30


def _ja_na_agenda(titulo: str, dia: str | None, hora: str | None) -> dict | None:
    """O compromisso que a mensagem cita e que já está na agenda (a do Solis ou uma
    de fora) perto dessa hora, com o mesmo assunto ou sem assunto nenhum ("reunião"):
    não anota de novo. Visto em 03/12/2026 com a Groq: "cheguei, reunião em 20
    minutos, resume a ata" anotava um "Reunião" do lado do "Comitê de dados" que
    já estava na agenda. Um compromisso de outro assunto na mesma hora é anotado.
    Sem hora ("tenho reunião daqui a pouco" virou um "Reunião" sem hora, no
    teste seguinte), vale o dia: o "Reunião" solto não entra num dia que já tem
    compromisso, e um com assunto não entra se o dia já tem um do mesmo assunto."""
    if not dia:
        return None
    from . import agendas_de_fora, reuniao
    try:
        alvo = dt.datetime.fromisoformat(f'{dia}T{hora}') if hora else None
        d = dt.date.fromisoformat(dia)
    except ValueError:
        return None
    itens = banco.compromissos(dia, dia, 200)
    try:
        itens += agendas_de_fora.eventos(d, d, esperar=False)
    except Exception:  # noqa: BLE001
        log.debug('agenda de fora no aprendizado', exc_info=True)
    novo = reuniao.palavras(titulo)
    for c in itens:
        if alvo is not None:  # com hora: só o que está perto dela
            if not c.get('hora'):
                continue
            try:
                perto = abs(dt.datetime.fromisoformat(f'{c["dia"]}T{c["hora"]}') - alvo)
            except ValueError:
                continue
            if perto > dt.timedelta(minutes=JA_NA_AGENDA_MIN):
                continue
        if not novo or reuniao._bate(novo, reuniao.palavras(c['titulo'])):
            return c
    return None


_COMECA = re.compile(r'\b(a partir|come[çc]\w+|semana que vem|m[eê]s que vem|pr[oó]xim[oa]s?)\b', re.IGNORECASE)


def _repeticao(mensagem: str, dia: str | None, hora: str | None, sozinho: bool, agora: dt.datetime) -> tuple[dict | None, str | None]:
    """(a regra, o primeiro dia) do compromisso, lidos da mensagem. Com mais de um
    na mesma fala ("terça tenho treino e quinta inglês, toda semana"), cada um fica
    só com o dia da semana dele."""
    regra = repeticao.ler(mensagem, dia)
    if not regra:
        return None, dia
    semanal = regra['cada'] == 'semana'
    if not sozinho:
        do_dia = dia and dt.date.fromisoformat(dia).weekday()
        if not semanal or do_dia not in regra['dias']:
            return None, dia
        return {**regra, 'dias': [do_dia]}, dia
    # O próximo dia da série a contar de agora: em "toda terça e quinta" o modelo
    # às vezes dá a quinta, com a terça antes dela.
    if (not dia or semanal) and not _COMECA.search(mensagem):
        passou = bool(hora) and hora <= f'{agora:%H:%M}'
        dia = (agora.date() + dt.timedelta(days=int(passou))).isoformat()
    return regra, repeticao.primeira(regra, dia) if dia else None


def corrigir_data(mensagem: str, prazo: str | None, agora: dt.datetime) -> str | None:
    """O prazo do modelo, corrigido pela conta quando a mensagem diz o dia da
    semana ou "daqui a N dias/semanas" e o modelo errou a conta."""
    hoje = agora.date()
    daqui = DAQUI_A.findall(mensagem)
    if len(daqui) == 1:
        [(n, unidade)] = daqui
        dias = (int(n) if n.isdigit() else NUMEROS[n.lower()]) * (7 if unidade.lower().startswith('semana') else 1)
        return (hoje + dt.timedelta(days=dias)).isoformat()
    semana = {SEMANA[d.lower()] for d, _ in DIA_DA_SEMANA.findall(mensagem)}
    if prazo and len(semana) == 1:
        [alvo] = semana
        data = dt.date.fromisoformat(prazo)
        if data.weekday() != alvo:
            # O dia com esse nome mais perto do que o modelo deu ("quinta" com
            # prazo na quarta vira a quinta seguinte), nunca antes de hoje.
            frente = data + dt.timedelta(days=(alvo - data.weekday()) % 7)
            tras = frente - dt.timedelta(days=7)
            data = tras if tras >= hoje and (data - tras) < (frente - data) else frente
            return data.isoformat()
    return prazo


def _tokens(texto: str) -> set[str]:
    sem_acento = unicodedata.normalize('NFKD', texto.lower()).encode('ascii', 'ignore').decode()
    return {p for p in re.findall(r'\w+', sem_acento) if len(p) >= 3} - {'para', 'pra', 'com', 'que', 'dos', 'das', 'uma', 'por'}


def _eh_a_tarefa(memoria: str, tarefas: list[str]) -> bool:
    """A memória repete uma tarefa ("Renovar CNH no fim do mês" com a tarefa
    "Renovar a CNH"): 60% ou mais das palavras da tarefa estão nela. O modelo
    fazia isso em 4 de 17 casos mesmo instruído a não fazer (medido)."""
    m = _tokens(memoria)
    return any((t := _tokens(tarefa)) and len(t & m) / len(t) >= 0.6 for tarefa in tarefas)


# O pedido pro Solis fazer agora ("escreva um texto", "crie o arquivo", "pode traduzir?"),
# que o modelo às vezes devolvia como tarefa dele (11/11/2026). Em código: a instrução já
# diz isso, e cada frase mudada nela troca os casos que ele acerta.
_ORDEM = re.compile(
    r'^(?:(?:solis|oi|ei|ola|por favor|agora|entao|ai|ok|e)\s+)*(?:(?:pode|podia|consegue|da pra|voce pode|quero que voce|me|nos)\s+)*'
    r'(?:escrev[ae]r?|cri[ae]r?|fa(?:z|ca|zer)|ger[ae]r?|resum[ae]r?|traduz(?:a|ir)?|expli(?:ca|que|car)|pesquis[ae]r?|procur[ae]r?|busc[ae]r?|busque'
    r'|mont[ae]r?|list[ae]r?|corrig[ae]|corrij[ae]|corrigir|melhor[ae]r?|revis[ae]r?|analis[ae]r?|compar[ae]r?|calcul[ae]r?|abr[ae]|abrir|fech[ae]r?'
    r'|mostr[ae]r?|cont[ae]|dig[ae]|diz|dizer|ajud[ae]r?|l[ei](?:a|r)?|convert[ae]|converter|renome[ai]e?|mov[ae]|mover|apag(?:a|ue|ar)|rod[ae]r?|execut[ae]r?)\b')
# Aqui quem faz é ele, mesmo com o verbo na frase.
_DELE = re.compile(r'\b(me lembr\w+|lembrete|lembra de|anot[ae]\w*|tarefa|tenho que|tenho de|preciso|vou ter que|devo|falta eu)\b')
# Algo sobre ele no meio da ordem: aí há o que aprender.
_FALA_DELE = re.compile(r'\b(eu|sou|estou|to|tou|vou|quero|queria|gosto|odeio|adoro|prefiro|moro|trabalho|estudo|tenho|fiz|comecei|meus?|minhas?|sempre|nunca'
                        r'|toda|todo|alergi\w+|a partir de|proxima vez)\b')
_INFINITIVO = re.compile(r'^(?:\w+ )?\w+[aei]r\b')


def pedido_pro_solis(tarefa: str, mensagem: str) -> bool:
    """A tarefa saiu de um pedido que é do Solis fazer? Olha a oração de onde ela
    saiu: a mesma mensagem pode ter um pedido e um lembrete."""
    t = unicodedata.normalize('NFKD', mensagem.lower()).encode('ascii', 'ignore').decode()
    oracoes = [o.strip(' ,') for o in re.split(r'[.!?;:\n]+(?:\s|$)|,?\s+e (?=me lembr|preciso|tenho que|anot|escrev|cri[ae]|faz)', t) if o.strip(' ,')]
    da_tarefa = _tokens(tarefa)
    if not oracoes or not da_tarefa:
        return False
    de_onde = max(oracoes, key=lambda o: len(da_tarefa & _tokens(o)))
    if not da_tarefa & _tokens(de_onde) or _DELE.search(de_onde):
        return False
    limpa = re.sub(r'[^\w\s]', ' ', de_onde).strip()
    # "fazer a barba amanhã": o infinitivo solto, no começo, é anotação dele.
    if _INFINITIVO.match(limpa) and re.match(r'\w+[aei]r\b', limpa) and not mensagem.rstrip().endswith('?'):
        return False
    return bool(_ORDEM.match(' '.join(limpa.split())))


def so_ordem(mensagem: str) -> bool:
    """Uma frase só, mandando o Solis (ou um agente) fazer algo, sem nada sobre ele: "cria uma ferramenta que converte
    quilo em libra" virava memória dele, e gastava um dos 100 pedidos do dia na Groq (31/12/2026)."""
    t = unicodedata.normalize('NFKD', mensagem.lower()).encode('ascii', 'ignore').decode().strip()
    # O ponto de "soma.py" não começa outra frase.
    if len(t) > 160 or re.search(r'[.!?;]\s+\S|\n\s*\S', t) or _DELE.search(t) or _FALA_DELE.search(t) or eh_pedido(mensagem):
        return False
    limpa = ' '.join(re.sub(r'[^\w\s]', ' ', t).split())
    return bool(_ORDEM.match(limpa) or _ORDEM.match(limpa.partition(' ')[2]) and re.match(r'\w+\s*,', t))


def eh_pedido(texto: str) -> bool:
    # Pergunta não é pedido, mesmo com o verbo: "você grava as conversas?".
    return bool(PEDIDO.search(texto)) and not texto.rstrip().endswith('?')


def eh_privado(texto: str) -> bool:
    return bool(PRIVADO.search(texto))


# O Solis respondeu que não entendeu: a mensagem não era pra ele, ou chegou
# errada. Em 19/11/2026 a escuta ativou sem chamada com o Matheus falando com
# os amigos, e "Senhosa, vinha vaga!" virou a memória "Vaga disponível".
_NAO_ENTENDEU = re.compile(
    r"\bn[aã]o (entendi|compreendi|captei|consegui entender)\b|\bpode (explicar|esclarecer|repetir|reformular)\b|"
    r"\bn[aã]o ficou claro\b|\bsorry,? i didn'?t (understand|catch)", re.IGNORECASE)


def nao_entendeu(resposta: str) -> bool:
    return bool(_NAO_ENTENDEU.search(resposta or ''))


def _normal(texto: str) -> str:
    return re.sub(r'\W+', ' ', texto).strip().lower()


# O que não diz de que assunto é: os verbos de pedido e as palavras vazias.
VAZIAS = {
    'grave', 'guarde', 'anote', 'memorize', 'lembre', 'registre', 'isso', 'isto', 'essa', 'esse',
    'minha', 'minhas', 'meus', 'para', 'sobre', 'tenho', 'estou', 'está', 'agora', 'ainda', 'também',
    'quero', 'favor', 'pode', 'aqui', 'então', 'como', 'mais', 'muito', 'sempre', 'nunca', 'quando',
}


def _palavras(texto: str) -> set[str]:
    return {p for p in _normal(texto).split() if len(p) >= 4 and p not in VAZIAS}


def _fala_de(memoria: str, mensagem: str) -> bool:
    """A memória e a mensagem têm alguma palavra de conteúdo em comum.
    Estrito de propósito: errar pra "não fala" guarda o pedido cru (uma
    memória a mais); errar pra "fala" perde o que foi pedido."""
    return bool(_palavras(memoria) & _palavras(mensagem))


def guardar_pedido_cru(texto: str, conversa: int | None, area: str | None = None, intima: bool = False) -> None:
    """O pedido sem modelo nenhum: guarda a própria mensagem. Feio, mas fica."""
    trancado = eh_privado(texto) or (intima and psia.trancado(texto))
    banco.adicionar_memoria(texto.strip(), TEMA_PEDIDO, True, conversa, privada=trancado, area=area, intima=intima and not trancado)


# O aprendizado na nuvem, com o Ollama fora: a Groq, no gpt-oss-20b — o limite
# grátis da Groq é por modelo, e o 120b fica pra responder (a voz). PROVISÓRIO:
# medido pelo teste do aprendizado (aprendizado_teste.py).
MODELO_NUVEM = __import__('os').environ.get('SOLIS_APRENDIZADO_NUVEM', 'openai/gpt-oss-20b')


def na_nuvem() -> bool:
    """A Groq pode aprender agora (tem a chave e não está pausada)."""
    from . import apis, cerebros
    return bool(apis._chave_de('groq')) and cerebros.disponivel('groq')


def aprende_agora() -> bool:
    """Alguém vai aprender com o que ele diz: o Ollama, ou a Groq no lugar dele."""
    return not ollama.fora() or na_nuvem()


def _mensagem_intima(mensagem_id: int | None) -> bool:
    """Selada, mas a PSIA lê pelo cérebro de confiança (psia.py)."""
    return mensagem_id is not None and any(m.get('intima') for m in banco.mensagens_por_id([mensagem_id]))


def _mensagem_privada(mensagem_id: int | None) -> bool:
    if mensagem_id is None:
        return False
    return any(m.get('privada') for m in banco.mensagens_por_id([mensagem_id]))


def texto_da_extracao(mensagem: str, candidatas: list[dict], contexto: list[dict], agora: dt.datetime,
                      antiga: str | None = None, pedido: bool = False) -> str:
    eu = pessoa.rotulo()
    anteriores = '\n'.join(f'{eu if m["papel"] == "pessoa" else "Solis"}: {m["texto"]}' for m in contexto)
    if antiga:
        fala = (
            f'\n\n{pessoa.nomear("Falas do usuário")} numa conversa antiga ({antiga}). Fato que pode ter mudado '
            'desde então vai com a data ("Em 2023, trabalhava na X."), e nunca substitui '
            f'uma memória guardada (substitui = 0):\n{mensagem}'
        )
    else:
        fala = f'\n\n{pessoa.nomear("Última mensagem do usuário")}:\n{mensagem}'
    texto = (
        'Memórias já guardadas sobre assuntos parecidos (número: texto):\n'
        + ('\n'.join(f'{m["id"]}: {m["texto"]}' for m in candidatas) or '(nenhuma)')
        + f'\n\nContexto anterior:\n{anteriores or "(nenhum)"}'
        + ('' if antiga else '\n\n' + calendario(agora))
        + fala
    )
    if pedido:
        texto += '\n\n' + pessoa.nomear('O usuário PEDIU pra guardar algo nesta mensagem: extraia o que ele pediu.')
    return texto


async def extrair(onde: str, modelo: str, mensagem: str, candidatas: list[dict], contexto: list[dict],
                  agora: dt.datetime, antiga: str | None = None, pedido: bool = False) -> dict:
    """O que o modelo tira da mensagem (memórias, tarefas, compromissos), sem
    guardar nada. `onde`: 'local' (o Ollama) ou um cérebro de API ('groq').

    COM raciocínio, de propósito — o contrário do título e do resumo. Medido no
    qwen3:8b em 12 casos (fatos, perguntas, pedidos, sigilo, mudança de emprego
    e de cidade): pensando acertou 12, em ~11 s; sem pensar acertou 10, em ~1 s,
    e deixou de guardar uma preferência dita com todas as letras e a senha do
    wifi. Guardar é a razão de o Solis existir, e isto roda depois da resposta,
    sem prender a conversa."""
    texto = texto_da_extracao(mensagem, candidatas, contexto, agora, antiga, pedido)
    instrucao, esquema = ((INSTRUCAO, ESQUEMA) if antiga else
                          (INSTRUCAO + INSTRUCAO_TAREFAS + INSTRUCAO_COMPROMISSOS, ESQUEMA_COMPLETO))
    instrucao = pessoa.nomear(instrucao)
    if onde == 'local':
        return await ollama.responder_json(modelo, instrucao, texto, esquema)
    from . import apis
    return await apis.responder_json(onde, instrucao, texto, esquema, qual=modelo)


# O que não deu pra aprender na hora (a cota da Groq acabou, o Ollama desligado): até 31/12/2026 só ia pro registro, e o que
# ele contou se perdia. A fila guarda o número da mensagem, nunca o texto.
FILA = 'a_aprender'
FILA_MAX = 200
FILA_DIAS = 14
FILA_CADA = 600.0
AINDA_VALE = dt.timedelta(hours=24)  # depois disto, a tarefa e o compromisso da mensagem não entram mais: só a memória


def _pra_depois(mensagem: int, area: str | None, so_memorias: bool) -> None:
    fila = [f for f in banco.ajuste(FILA) or [] if f['id'] != mensagem]
    banco.guardar_ajuste(FILA, (fila + [{'id': mensagem, 'area': area, 'so_memorias': so_memorias}])[-FILA_MAX:])


async def aprender_os_que_ficaram(modelo: str) -> int:
    """Uma passada pela fila; para na primeira que falhar de novo (ela volta pro fim, sozinha). Devolve quantas saíram dela."""
    foram = 0
    for f in list(banco.ajuste(FILA) or []):
        m = next(iter(banco.mensagens_por_id([f['id']])), None)
        dita = dt.datetime.fromisoformat(m['criada']) if m else None
        idade = dt.datetime.now(dt.timezone.utc) - dita if dita else None
        if m and idade.days < FILA_DIAS:
            if ollama.fora() and not (na_nuvem() and psia.pode_ler(m, 'groq', bool(m.get('intima')))):
                continue  # só o PC lê esta: espera o Ollama
            banco.guardar_ajuste(FILA, [x for x in banco.ajuste(FILA) or [] if x['id'] != f['id']])
            antes = [x for x in banco.mensagens(m['conversa']) if x['id'] < m['id']][-2:]
            # "Amanhã" é o amanhã do dia em que ele disse.
            await aprender(modelo, m['conversa'], m['texto'], antes, m['id'], area=f['area'],
                           so_memorias=f['so_memorias'] or idade > AINDA_VALE, agora=dita.astimezone().replace(tzinfo=None))
            if any(x['id'] == f['id'] for x in banco.ajuste(FILA) or []):
                break
        else:  # apagada, ou velha demais
            banco.guardar_ajuste(FILA, [x for x in banco.ajuste(FILA) or [] if x['id'] != f['id']])
        foram += 1
    return foram


async def vigiar_fila(modelo) -> None:
    """`modelo`: a função que diz o modelo do PC pra isso (main._modelo_de_fundo)."""
    while True:
        await asyncio.sleep(FILA_CADA)
        try:
            if banco.ajuste(FILA) and (foram := await aprender_os_que_ficaram(await modelo(''))):
                log.info('aprendeu %d mensagens que tinham ficado pra depois', foram)
        except Exception:  # noqa: BLE001 — a fila tenta de novo na próxima volta
            log.exception('a fila do aprendizado falhou')


@consumo.funcao('aprendizado')
async def aprender(
    modelo: str,
    conversa: int,
    mensagem: str,
    contexto: list[dict],
    mensagem_id: int | None = None,
    antiga: str | None = None,
    tarefas: list[dict] | None = None,
    agora: dt.datetime | None = None,
    compromissos: list[dict] | None = None,
    area: str | None = None,
    so_memorias: bool = False,
) -> list[str]:
    """Extrai e guarda o que houver de novo na `mensagem`; devolve o texto das
    memórias que guardou (a tela mostra cada uma). Nunca levanta: roda depois
    da resposta, e não há mais ninguém pra receber um erro.

    `antiga` ("ChatGPT, 14/03/2023"): a mensagem são as falas do Matheus numa
    conversa importada. Aí não há pedido (um "grave isso" dito ao ChatGPT anos
    atrás não é pedido ao Solis) e não há substituição — o passado não pode
    apagar o presente: "trabalho na X" de 2023 não derruba "Trabalha na
    Syngenta" de hoje. O fato vem com a data.

    As tarefas tiradas da mensagem são guardadas também, e cada uma entra em
    `tarefas` (texto, prazo, hora), pra a tela mostrar. Na importada, não.
    `so_memorias`: quem respondeu já mexeu na agenda pela ferramenta; tirar de novo
    da mensagem repetiria o compromisso, ou poria de volta o que ele cancelou.
    `agora`: a hora local (fixa nos testes)."""
    agora = agora or dt.datetime.now()
    pedido = eh_pedido(mensagem) and antiga is None
    # Privada pelas palavras, ou pelo cadeado da tela (a mensagem guardada selada).
    privado = (eh_privado(mensagem) or _mensagem_privada(mensagem_id)) and antiga is None
    # Íntima (psia.py): tudo o que sair dela é selado, e só a PSIA lê fora do PC.
    intima = _mensagem_intima(mensagem_id) and antiga is None
    guardadas = banco.memorias()
    candidatas = await busca.memorias_parecidas(mensagem, CANDIDATAS)

    try:
        try:
            resposta = await extrair('local', modelo, mensagem, candidatas, contexto, agora, antiga, pedido)
        except ollama.OllamaIndisponivel:
            # O Ollama fora: o que não é privado aprende na Groq (decisão do
            # Matheus, 16/11/2026). O privado também, se ele a liberou pra isso
            # (31/12/2026): na mensagem, nas memórias parecidas e nas falas de antes.
            def pode(m: dict) -> bool:
                return psia.pode_ler(m, 'groq', intima)
            if not na_nuvem() or not pode({'texto': mensagem, 'privada': privado or _mensagem_privada(mensagem_id), 'intima': intima}):
                raise
            candidatas = [m for m in candidatas if pode(m)]
            resposta = await extrair(
                'groq', MODELO_NUVEM, mensagem, candidatas, [m for m in contexto if pode(m)],
                agora, antiga, pedido,
            )
        novas = resposta.get('memorias', [])
        achadas = [] if antiga else [t for t in resposta.get('tarefas', []) if (t.get('texto') or '').strip()]
        marcados = [] if antiga else [c for c in resposta.get('compromissos', []) if (c.get('titulo') or '').strip()]
    except Exception:
        log.exception('extração de memória falhou')
        novas, achadas, marcados = [], [], []
        # O pedido de guardar já tem a reserva (vai inteiro, no fim); o resto espera um cérebro voltar.
        if mensagem_id is not None and antiga is None and not pedido:
            _pra_depois(mensagem_id, area, so_memorias)

    if CANCELADO.search(mensagem):
        marcados = []
    feitos = [x['texto'] for x in achadas] + [x['titulo'] for x in marcados]
    if so_memorias:
        achadas, marcados = [], []
    titulos = [c['titulo'].strip() for c in marcados]
    # A tarefa que repete um compromisso sai: ele é o compromisso. E a que
    # repete a já anotada na hora (lembrete_rapido) também.
    achadas = [t for t in achadas if not _eh_a_tarefa(t['texto'], titulos)]
    ja = [t['texto'] for t in tarefas or []]
    achadas = [t for t in achadas if not _eh_a_tarefa(t['texto'], ja)]
    if not pedido:
        achadas = [t for t in achadas if t.get('prazo') or not pedido_pro_solis(t['texto'], mensagem)]
    # A memória que só repete uma tarefa ou um compromisso sai (o sigilo dela fica).
    textos_tarefas = [t['texto'].strip() for t in achadas] + titulos + [f.strip() for f in feitos if so_memorias]
    repetidas = [m for m in novas if _eh_a_tarefa(m.get('texto', ''), textos_tarefas)]
    novas = [m for m in novas if m not in repetidas]

    # Só substitui o que o modelo viu: um número inventado, ou de uma memória que
    # não estava na lista, não pode apagar nada da tela.
    substituiveis = {} if antiga else {m['id']: m for m in candidatas}
    vistas = {_normal(m['texto']) for m in guardadas}
    guardou = False
    saiu_privada = any(m.get('privada') for m in repetidas)
    guardadas_agora: list[str] = []
    for m in novas:
        conteudo, tema = m.get('texto', '').strip(), m.get('tema', '').strip()
        if not conteudo:
            continue
        if _normal(conteudo) in vistas:
            # Já sabia. Se foi um pedido, está atendido do mesmo jeito — mas só
            # se a repetida fala do que foi pedido. Modelo pequeno devolve uma
            # memória guardada qualquer: "grave: minha cor preferida é verde"
            # voltava como "Tem uma loja e quer emitir NF-e.", e o pedido se
            # perdia (visto com o llama3.2:3b, 08/11/2026).
            guardou = guardou or (pedido and _fala_de(conteudo, mensagem))
            continue
        antiga = substituiveis.pop(m.get('substitui') or 0, None)
        banco.adicionar_memoria(
            conteudo,
            tema or 'Geral',
            pedido,
            conversa,
            # Sigilo não se perde numa atualização: o que era privado continua.
            privada=privado or bool(m.get('privada')) or bool(antiga and antiga['privada']),
            # Senha, dinheiro e documento ficam trancados mesmo ditos a ela; e o que era
            # trancado não vira íntimo ao ser atualizado.
            intima=intima and not psia.trancado(conteudo) and not (antiga and antiga['privada'] and not antiga.get('intima')),
            substitui=antiga['id'] if antiga else None,
            # A área de quem respondeu (personalidades.py): todos leem, cada um escreve na sua.
            area=area,
        )
        vistas.add(_normal(conteudo))
        guardou = True
        guardadas_agora.append(conteudo)
        saiu_privada = saiu_privada or bool(m.get('privada'))

    if pedido and not guardou:
        guardar_pedido_cru(mensagem, conversa, area, intima)
        guardadas_agora.append(mensagem.strip())

    # O sigilo das memórias desta mensagem vale pras tarefas dela; o de uma
    # tarefa sensível vale só pra ela (e tira a mensagem da nuvem).
    memoria_privada = saiu_privada
    pedida = hora_pedida(mensagem, agora)
    for t in achadas:
        prazo, hora = _prazo(t, agora)
        if len(achadas) == 1:
            prazo = corrigir_data(mensagem, prazo, agora)
            # A hora calculada em código vence a do modelo: é a que foi falada.
            if pedida and pedida[2]:
                prazo, hora = pedida[0], pedida[1]
            elif pedida:
                prazo, hora = prazo or pedida[0], pedida[1]
        texto_tarefa = t['texto'].strip().rstrip('.')
        sensivel = bool(SENSIVEL.search(texto_tarefa))
        banco.adicionar_tarefa(texto_tarefa, prazo, hora, conversa, privada=privado or memoria_privada or sensivel)
        saiu_privada = saiu_privada or sensivel
        if tarefas is not None:
            tarefas.append({'texto': texto_tarefa, 'prazo': prazo, 'hora': hora})

    for c in marcados:
        dia, hora = _prazo({'prazo': c.get('dia'), 'hora': c.get('hora')}, agora)
        if len(marcados) == 1:
            dia = corrigir_data(mensagem, dia, agora)
        regra, dia = _repeticao(mensagem, dia, hora, len(marcados) == 1, agora)
        if not dia:
            continue  # compromisso sem dia não cabe na Agenda
        titulo = c['titulo'].strip().rstrip('.')
        ate = repeticao.ate_dito(mensagem, agora.date()) if regra else None
        dito = {'repete': repeticao.dizer(regra)} if regra else {}
        if ja := _ja_na_agenda(titulo, dia, hora):
            # "cheguei, reunião em 20 minutos": a reunião já está na agenda. Se ele
            # disse que ela se repete e a de lá é uma vez só, ela passa a repetir.
            if regra and ja.get('id') and not ja.get('repete'):
                banco.mudar_compromisso(ja['id'], repete=regra, ate=ate)
                if compromissos is not None:
                    compromissos.append({'titulo': ja['titulo'], 'dia': dia, 'hora': ja['hora'], 'duracao': ja['duracao'],
                                         'onde': ja['onde'], **dito})
            continue
        duracao = c.get('duracao') if isinstance(c.get('duracao'), int) and 0 < c['duracao'] <= 24 * 60 else None
        onde = (c.get('onde') or '').strip() or None
        sensivel = bool(SENSIVEL.search(titulo))
        banco.adicionar_compromisso(
            titulo, dia, hora, duracao, onde, conversa, privado=privado or memoria_privada or sensivel,
            repete=regra, ate=ate,
        )
        saiu_privada = saiu_privada or sensivel
        if compromissos is not None:
            compromissos.append({'titulo': titulo, 'dia': dia, 'hora': hora, 'duracao': duracao, 'onde': onde, **dito})

    # Se saiu algo privado desta mensagem, ela (e a resposta) não vai mais pra
    # nuvem — nem no histórico, nem como trecho antigo.
    if mensagem_id is not None and (privado or saiu_privada):
        banco.marcar_privada(mensagem_id, intima=intima and not psia.trancado(mensagem))
    return guardadas_agora
