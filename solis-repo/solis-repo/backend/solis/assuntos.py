"""O assunto de um pedido, lido em código: diz quais ferramentas vão no pedido ao cérebro.

Por quê (31/12/2026, medido com a Groq de verdade): com o corpo inteiro, "comi 2 ovos" levava 43 ferramentas, uns
7 mil tokens, e o grátis aguenta 8 mil por minuto em cada modelo. Dava um pedido por minuto, e o seguinte caía. E em
"treino toda terça e quinta às 19h" nem o corpo ia: a resposta dizia "anotado", e quem anotava era o aprendizado, depois,
que às vezes não achava nada. Agora o assunto reconhecido leva só as ferramentas dele, e o resto fica atrás do
mais_ferramentas, por assunto. Quem anota é quem responde, pela ferramenta.

Sem assunto reconhecido, tudo segue como era (roteador.responder): primeiro leve, depois o corpo inteiro."""
import re
import unicodedata

_DIA = (r'(?:hoje|amanha|segunda|terca|quarta|quinta|sexta|sabado|domingo|semana que vem|mes que vem|fim de semana|dia \d{1,2}'
        r'|\d{1,2}/\d{1,2}|\d{1,2} de (?:jan|fev|mar|abr|mai|jun|jul|ago|set|out|nov|dez)\w*)')
_HORA = r'(?:\d{1,2}\s?h(?:\d{2})?\b|\d{1,2}:\d{2}|\bas \d{1,2}\b|\bmeio.dia\b)'
_EVENTO = (r'(?:reuniao|consulta|dentista|medico|aula|treino|prova|entrevista|viagem|voo|festa|aniversario|casamento|almoco|jantar|'
           r'evento|encontro|exame|compromisso|show|jogo|ensaio|call)')
# Mandar anotar, marcar, mudar ou tirar: o que só vale se ficar guardado.
_AGIR_NA_AGENDA = (
    r'\b(?:marca|marque|marcar|agenda|agende|agendar|anota|anote|anotar|poe|coloca|coloque|desmarca|desmarque|desmarcar|remarca|remarque|'
    r'remarcar|cancela|cancele|cancelar|adia|adie|adiar|muda|mude|mudar|tira|tire)\b.{0,60}(?:' + _EVENTO + r'|' + _DIA + r'|\btarefas?\b|\bagenda\b|\blista\b)'
    r'|\b(?:me |nos )?(?:lembra|lembre|lembrar|avisa|avise|avisar)(?:-me)? (?:de|que|do|da|pra|para|quando|as|amanha|hoje)\b|\blembretes?\b'
    r'|\b(?:tarefa|tarefas)\b.{0,30}\b(?:feita|pronta|conclui\w*|terminei)\b|\b(?:conclui|terminei|risca)\b.{0,20}\btarefa\b'
    r'|\bja (?:paguei|fiz|liguei|mandei|enviei|comprei|entreguei|terminei|resolvi|renovei|marquei|busquei)\b(?!.{0,30}\d)'
    r'|\b(?:passa|passe|joga|empurra|transfere)\b.{0,60}\b(?:pra|para|pro)\b.{0,12}(?:' + _DIA + r')')
# Contar um compromisso, sem verbo de pedir: "dentista sexta às 15h", "treino toda terça".
_CONTAR = (rf'\b{_EVENTO}\b.{{0,60}}(?:{_DIA}).{{0,40}}{_HORA}|\b{_EVENTO}\b.{{0,40}}{_HORA}.{{0,40}}(?:{_DIA})'
           rf'|(?:{_DIA}).{{0,40}}{_HORA}.{{0,40}}\b{_EVENTO}\b|\b{_EVENTO}\b.{{0,30}}\btod[oa]s?\b.{{0,20}}(?:{_DIA}|\bdias?\b|\bmes\b|\bsemana\b)')
_PERGUNTAR = (r'\b(?:o que|que|quais?|quando|tem|tenho)\b.{0,40}\b(?:na (?:minha )?agenda|marcad[oa]s?|compromissos?|tarefas?)\b|\bminhas? (?:agenda|tarefas?)\b'
              rf'|\bo que (?:eu )?(?:tenho|tem)\b.{{0,30}}{_DIA}|\b(?:estou|to|fico) livre\b')

# (o assunto, quando o pedido fala dele, as ferramentas do Solis, como o mais_ferramentas o chama)
_FIXOS: dict[str, tuple[str | None, tuple[str, ...], str]] = {
    'agenda': (f'{_AGIR_NA_AGENDA}|{_CONTAR}|{_PERGUNTAR}',
               ('criar_lembrete', 'marcar_compromisso', 'desmarcar_compromisso', 'remarcar_compromisso', 'mudar_tarefa', 'ver_agenda', 'ver_tarefas', 'datas'),
               'lembretes, tarefas e agenda'),
    'dinheiro': (r'\b(?:gastei|paguei|comprei|recebi|ganhei|vendi)\b.{0,40}\d|\b(?:meus|quanto|os) gast(?:os|ei|o)\b|\blancamentos?\b|\bfinancas\b'
                 r'|\bquanto (?:eu )?(?:gastei|recebi|paguei|sobrou)\b',
                 ('lancar', 'gastos', 'apagar_lancamento', 'datas'), 'gastos e entradas'),
    'horario': (r'\btod[oa]s? (?:os |as )?(?:dias?|manhas?|noites?|semanas?|segundas?|tercas?|quartas?|quintas?|sextas?|sabados?|domingos?)\b.{0,60}'
                r'\b(?:me (?:manda|mande|envia|traz|traga|passa|diz|conta|faz|faca|avisa|resum\w+)|(?:resum|pesquis|procur|verific|confer|olh|busc)\w+)\b'
                r'|\btarefas? agendadas?\b|\b(?:me (?:manda|mande|envia|traz|traga)|pesquisa|resume)\b.{0,60}\btod[oa]s? (?:os |as )?(?:dias?|manhas?|noites?|semanas?|segundas?|tercas?|quartas?|quintas?|sextas?)\b',
                ('agendar_tarefa',), 'tarefas que o Solis faz sozinho num horário'),
    'agentes': (None, ('chamar_agente', 'criar_agente'), 'chamar ou criar um agente'),
    'hoje': (r'\b(?:dolar|euro|libra esterlina|bitcoin|btc|ethereum|cambio|cotacao|iene|peso argentino)\b'
             r'|\b(?:clima|previsao do tempo|temperatura|vai chover|ta chovendo|ta frio|ta calor|quantos graus)\b'
             r'|\bcomo (?:ta|esta|vai estar|vai ficar) o tempo\b|\b(?:placar|quem ganhou|proximo jogo|quando joga|jogo d[oa])\b',
             ('cotacao', 'clima', 'jogos'), 'cotação, clima e jogos de hoje'),
    'datas': (r'\bque dia (?:da semana )?(?:cai|vai cair|sera|foi)\b|\bquantos dias (?:faltam?|tem|passaram|ate)\b|\bdaqui a \d+ (?:dias|semanas)\b.{0,20}\b(?:que dia|e quando)\b|\bque dia (?:e|sera) daqui\b',
              ('datas',), 'conta com datas'),
    'memoria': (None, ('buscar_memoria', 'ver_ligacoes'), 'procurar na memória'),
}
# Os que já têm a própria regra, no módulo deles (a ferramenta com `quando`): (as palavras do mais_ferramentas).
_DO_MODULO = {
    'construir': 'construir nos projetos do usuário (entregas)', 'fontes': 'os livros, PDFs e páginas do Conhecimento', 'treino': 'peso, treino e alimentação', 'planos': 'planos com passos e prazo', 'automacoes': 'automações (quando acontecer X, fazer Y)',
    'personalidades': 'o tom do Ed, da Eva e do Assessor', 'skills': 'as skills do usuário', 'trabalhando': 'o que o Claude, o Codex e os agentes estão fazendo',
    'whatsapp': 'mandar no WhatsApp do usuário', 'telegram': 'mandar no Telegram do usuário', 'ligacao': 'ligar pro telefone do usuário', 'diario': 'o que o Solis e os agentes fizeram hoje ou ontem', 'mesa': 'o Conselho', 'oficina': 'peças e protótipos (a oficina)', 'rede': 'o que se liga a um assunto',
    'provas': 'comparar modelos de IA: acerto, tempo e custo por tarefa',
}
# Os que não são uma lista de nomes: o corpo sabe o que cada um traz (corpo.Corpo._do_grupo).
DO_PC = {'arquivos': 'ler, achar, criar, editar, mover e apagar arquivos do PC', 'internet': 'ler páginas, o navegador, vigiar sites, novidades de IA',
         'terminal': 'rodar comandos no PC', 'tela': 'ver a câmera e a tela, e controlar a tela', 'conectores': 'os conectores do usuário',
         'projeto': 'projeto de código: ler e editar, Raio-X, segurança, caderno, ajudantes'}


def _simples(texto: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', texto.lower()) if unicodedata.category(c) != 'Mn')


_REGRAS = {nome: re.compile(regra) for nome, (regra, _, _) in _FIXOS.items() if regra}
_AGIR = re.compile(f'{_AGIR_NA_AGENDA}|{_CONTAR}')


def _pedem() -> dict:
    from . import automacoes, bases, construir, diario, ligacao, mesa, oficina, personalidades, planos, provas, rede, skills, telegram, trabalhando, treino, whatsapp
    return {'provas': provas.QUANDO.search, 'construir': construir.pede, 'fontes': bases.QUANDO.search, 'treino': treino.pede, 'planos': planos.pede, 'automacoes': automacoes.QUANDO.search, 'personalidades': personalidades.pede_tom,
            'skills': skills.QUANDO.search, 'trabalhando': trabalhando.pede, 'mesa': mesa.QUANDO.search, 'oficina': oficina.pede,
            'rede': rede.QUANDO.search, 'whatsapp': whatsapp.QUANDO.search, 'telegram': telegram.QUANDO.search,
            'ligacao': ligacao.QUANDO.search, 'diario': diario.QUANDO.search}


_HORA_MARCADA = re.compile(r'\b(?:as|a|depois das?|ate as) \d{1,2}\b|\b\d{1,2} ?h(?:oras?)?\b|\bamanha\b|\bdaqui a\b|\btod[oa]s?\b|\bmeio[- ]dia\b|\bde (?:manha|tarde|noite)\b')


def do_pedido(mensagem: str) -> set[str]:
    """Os assuntos de que a mensagem fala. Vazio: nenhum reconhecido."""
    from . import agentes
    limpa = _simples(mensagem)
    achados = {nome for nome, regra in _REGRAS.items() if regra.search(limpa)}
    achados |= {nome for nome, pede in _pedem().items() if pede(mensagem)}
    if agentes.citado(mensagem):
        achados.add('agentes')
    # "Me liga às 7h", "me manda no zap amanhã às 8h": a hora marcada é tarefa agendada.
    if achados & {'ligacao', 'whatsapp', 'telegram'} and _HORA_MARCADA.search(limpa):
        achados.add('horario')
    # "me lembra quando cair um PDF" é automação; "treino toda terça às 19h" é da agenda e do Ed: os dois vão.
    return achados


def nomes(assuntos: set[str]) -> set[str]:
    """Os nomes curtos das ferramentas do Solis de cada assunto."""
    from . import corpo
    fora: set[str] = set()
    for a in assuntos:
        if a in _FIXOS:
            fora |= set(_FIXOS[a][1])
        elif a in _DO_MODULO:
            fora |= corpo.do_modulo(a)
    return fora


def ditos() -> dict[str, str]:
    """Todos os assuntos que o mais_ferramentas abre, em palavras."""
    return {**{n: d for n, (_, _, d) in _FIXOS.items()}, **_DO_MODULO, **DO_PC}


_PODE = re.compile(r'\bpode (?:ja )?(?:montar|guardar|criar|fazer|fechar|marcar|mandar|salvar)\b|\b(?:guarda|salva|fecha) (?:o|esse|assim|ai)\b')


def lembrete_final(assuntos: set[str], mensagem: str = '') -> str:
    """No fim da mensagem, o lugar que o modelo mais obedece: guardar é pela ferramenta, e a confirmação é curta. Sem
    isto o Ed, pedido pra ser "menos grosseiro", pedia desculpa e não mudava nada (medido com a Groq, 31/12/2026)."""
    if not assuntos:
        return ''
    if 'personalidades' in assuntos:
        return ('\n\n[Ele quer mudar o tom de uma personalidade: chame ajustar_tom antes de responder. Depois, uma frase, já no '
                'tom novo.]')
    from . import agentes
    # "Atlas, compara X e Y": a Groq respondia de cabeça no lugar dele (medido, 31/12/2026).
    if 'agentes' in assuntos and (a := agentes.chamado(mensagem)):
        return (f'\n\n[Ele está pedindo ao agente {a["nome"]}, não a você: chame chamar_agente com agente="{a["nome"]}" e o pedido completo, com o que esta '
                'conversa já disse. Não responda no lugar dele. Depois, diga o que ele entregou.]')
    if _PODE.search(_simples(mensagem)):
        return ('\n\n[Ele já deu o sim: chame a ferramenta agora, com o que ele contou. O que faltar, suponha o razoável e diga em uma '
                'frase o que supôs. Não pergunte de novo.]')
    return ('\n\n[Se ele pediu pra guardar, mudar, criar ou tirar algo, chame a ferramenta antes de responder e, depois que ela '
            'confirmar, responda em uma ou duas frases, sem emendar dica nem plano que ele não pediu. Se ele só perguntou, responda.]')


# — Dois pedidos na mesma frase ————————————————————————————————————————————————————————————————————————————————————

_DINHEIRO = r'gastei|paguei|recebi|comprei|ganhei|vendi'
_VERBO = (r'(?:(?:me |nos )?(?:lembra|lembre|avisa|avise|manda|mande)\b|(?:marca|marque|agenda|agende|anota|anote|coloca|coloque|desmarca|desmarque|remarca|'
          rf'cancela|cancele|cria|crie|abre|abra|apaga|apague|muda|mude|monta|monte|pesquisa|pesquise|procura|toca|{_DINHEIRO}|pesei|treinei|corri|comi|almocei|'
          r'jantei)\b)')
_CORTE = re.compile(rf'(?:\s*[,;.]\s*(?:e\s+)?|\s+e\s+)(?:tamb[ée]m\s+|depois\s+|a[íi]\s+)*(?={_VERBO})', re.IGNORECASE)


def partes(texto: str) -> list[str]:
    """Os pedidos da frase, um por item. "Gastei 50 no mercado e me lembra de pagar a luz amanhã às 10h" são dois, e o
    código que resolve na hora (rapidas.py) só via um: o gasto se perdia (31/12/2026). "Comprei pão e paguei 12,90" é um
    gasto só: o de dinheiro sem número fica junto do vizinho."""
    texto = re.sub(r'^\s*(?:solis|ei|oi|ok)\s*[,.!]\s*', '', texto, flags=re.IGNORECASE)  # "Solis, marca…" é um pedido só
    juntas: list[str] = []
    solta = False
    for p in (x.strip() for x in _CORTE.split(texto) if x and x.strip()):
        sem_valor = bool(re.match(rf'(?:{_DINHEIRO})\b', _simples(p))) and not re.search(r'\d', p)
        if juntas and (solta or sem_valor):
            juntas[-1] += ' e ' + p
        else:
            juntas.append(p)
        solta = sem_valor
    return juntas


# — A trava contra a confirmação falsa ————————————————————————————————————————————————————————————————————————————

# "Anotado", "marquei", "cancelado": a resposta dizendo que fez. O passado de quem contou ("você anotou") não conta.
_DISSE = re.compile(
    r'\b(?:anotei|anotad[oa]s?|marquei|marcad[oa]s?|agendei|agendad[oa]s?|criei o lembrete|lembrete (?:criado|definido|salvo)|coloquei na (?:sua )?agenda|'
    r'adicionad[oa]s?|adicionei|registrei|registrad[oa]s?|cancelei|cancelad[oa]s?|desmarquei|desmarcad[oa]s?|remarquei|remarcad[oa]s?|'
    r'vou te (?:avisar|lembrar)|te aviso|te lembro)\b')
_PEDIDO_COM_INTERROGACAO = re.compile(r'\b(?:pode|consegue|da pra|poderia|me lembra|me avisa|marca|desmarca|cancela|anota|agenda (?:um|uma|o|a))\b')
_NEGOU = re.compile(r'\b(?:nao|nada)\b.{0,25}$')
_TIRAR = re.compile(r'\b(?:cancel|desmar[cq]|tir[ae]\b)')
# As ferramentas que guardam algo: uma delas deu certo, a confirmação é verdadeira.
GUARDAM = {'criar_lembrete', 'marcar_compromisso', 'desmarcar_compromisso', 'remarcar_compromisso', 'mudar_tarefa', 'agendar_tarefa', 'criar_automacao', 'mudar_automacao', 'lancar',
           'apagar_lancamento', 'montar_plano', 'mudar_plano', 'anotar_peso', 'anotar_treino', 'anotar_comida', 'guardar_ficha', 'metas_do_treino',
           'apagar_do_treino', 'criar_agente', 'vigiar_site', 'parar_de_vigiar', 'guardar_fonte', 'medir_modelos'}
DA_AGENDA = {'criar_lembrete', 'marcar_compromisso', 'desmarcar_compromisso', 'remarcar_compromisso', 'mudar_tarefa', 'agendar_tarefa', 'criar_automacao'}
# O texto delas já é a confirmação pronta pra ler (as outras devolvem instrução pro cérebro ou uma lista).
CONFIRMAM = {'criar_lembrete', 'marcar_compromisso', 'desmarcar_compromisso', 'remarcar_compromisso', 'mudar_tarefa', 'agendar_tarefa', 'criar_automacao', 'lancar', 'apagar_lancamento',
             'anotar_peso', 'anotar_treino', 'anotar_comida', 'guardar_ficha', 'metas_do_treino'}
_RECUSOU = re.compile(r'(?i)^\s*(?:n[ãa]o\b|falt(?:a|ou)\b|j[áa] existe|(?:esse|essa|esses) (?:dia|data|plano)\b|mande\b|o peso da meta|treinos por semana:'
                      r'|a ficha precisa|um (?:plano|dos passos)|s[ãa]o passos demais|era uma vez|o nexus parou antes|a pe[çc]a mudou)')


_FICOU = {'mandar_no_whatsapp': 'Está no seu WhatsApp.', 'mandar_no_telegram': 'Está no seu Telegram.', 'me_ligar': 'Estou te ligando.', 'guardar_fonte': 'Está no Conhecimento.', 'medir_modelos': 'As provas estão na fila.', 'montar_plano': 'O plano ficou guardado.', 'mudar_plano': 'O plano ficou mudado.', 'mudar_automacao': 'A automação ficou mudada.',
          'apagar_do_treino': 'Saiu do treino.', 'criar_agente': 'O agente ficou criado.', 'vigiar_site': 'O site está sendo vigiado.',
          'parar_de_vigiar': 'Parei de vigiar o site.', 'criar_peca': 'A peça ficou escrita. Pra instalar, peça "instala a peça".'}


def ficou_feito(curto: str, saida: str) -> str:
    """Em uma frase, o que a ferramenta deixou feito; vazio pras que só consultam."""
    if curto == 'instalar_peca':
        return saida.split(' Use com ')[0].strip()
    return saida.strip() if curto in CONFIRMAM else _FICOU.get(curto, '')


def recusou(saida: str) -> bool:
    """A ferramenta que guarda respondeu que não guardou."""
    return bool(_RECUSOU.match(saida))


# Só número ou consulta: a mensagem que só pediu isso não tem o que virar memória.
SO_DADO = {'lancar', 'gastos', 'apagar_lancamento', 'anotar_peso', 'anotar_treino', 'anotar_comida', 'apagar_do_treino', 'ver_treino', 'cotacao',
           'clima', 'jogos', 'ver_agenda', 'ver_tarefas', 'datas', 'hora'}
_SOBRE_ELE = re.compile(r'\b(?:sou|gosto|odeio|adoro|prefiro|moro|trabalho|estudo|tenho|meu|minha|meus|minhas|alergi\w+|nao (?:como|posso|quero)|sempre|nunca)\b')


def feitas(etapas: list[dict]) -> set[str]:
    """Os nomes curtos das ferramentas que rodaram e deram certo nesta resposta."""
    return {str(e.get('ferramenta') or '').rsplit('__', 1)[-1] for e in etapas if e.get('etapa') == 'ferramenta' and e.get('ok')}


def prometeu(mensagem: str, resposta: str) -> bool:
    """Ele pediu pra anotar, marcar ou cancelar, e a resposta diz que fez."""
    m = _simples(mensagem)
    if not _AGIR.search(m) or (m.rstrip().endswith('?') and not _PEDIDO_COM_INTERROGACAO.search(m)):
        return False
    r = _simples(resposta)
    return any(not _NEGOU.search(r[max(0, m.start() - 40):m.start()]) for m in _DISSE.finditer(r))


_MANDOU = re.compile(r'\b(?:mandei|enviei|encaminhei|(?:foi|esta) (?:mandad|enviad)[oa]s?|mandad[oa]s?|enviad[oa]s?|(?:ja )?esta no seu (?:whats\w*|zap|telegram))\b')


def fingiu_mandar(mensagem: str, resposta: str, usadas: set[str]) -> bool:
    """Ele pediu no WhatsApp ou no Telegram, a resposta diz que mandou, e nada foi."""
    from . import telegram, whatsapp
    if usadas & {'mandar_no_whatsapp', 'mandar_no_telegram', 'agendar_tarefa', 'criar_automacao'} or not (
            whatsapp.QUANDO.search(mensagem) or telegram.QUANDO.search(mensagem)):
        return False
    r = _simples(resposta)
    return any(not _NEGOU.search(r[max(0, m.start() - 40):m.start()]) for m in _MANDOU.finditer(r))


_LIGOU = re.compile(r'\b(?:te liguei|estou te ligando|to te ligando|ja liguei|ligando (?:agora|pra voce)|a ligacao (?:saiu|foi feita|esta saindo))\b')


def fingiu_ligar(mensagem: str, resposta: str, usadas: set[str]) -> bool:
    """Ele pediu uma ligação, a resposta diz que está ligando, e nada saiu."""
    from . import ligacao
    if usadas & {'me_ligar', 'agendar_tarefa', 'criar_automacao'} or not ligacao.QUANDO.search(mensagem):
        return False
    r = _simples(resposta)
    return any(not _NEGOU.search(r[max(0, m.start() - 40):m.start()]) for m in _LIGOU.finditer(r))


def correcao(mensagem: str) -> str:
    """O que o Solis acrescenta quando a resposta disse que fez e nada ficou guardado."""
    if _TIRAR.search(_simples(mensagem)):
        return '\n\nConferi aqui, e nada saiu da agenda. Me diz qual compromisso é e o dia, que eu tiro.'
    return '\n\nConferi aqui, e isso não ficou anotado. Me diz de novo, com o dia e a hora, que eu anoto.'


def so_dado(mensagem: str, usadas: set[str]) -> bool:
    """O pedido foi só um número ou uma consulta ("comi 2 ovos", "quanto tá o dólar?"): não há o que aprender,
    e aprender custa um pedido da cota do dia."""
    return bool(usadas) and usadas <= SO_DADO and len(mensagem) <= 140 and not _SOBRE_ELE.search(_simples(mensagem))
