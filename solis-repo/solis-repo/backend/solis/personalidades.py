"""As personalidades (docs/IDEIAS.md → Personalidades, 25/11/2026): Eva, Ed e o
Assessor, cada um com nicho, jeito, voz e uma área própria na memória. Desde
29/12/2026, a PSIA também, com um sigilo só dela (psia.py).
O Solis é a central: responde o geral e o lado técnico. (Até 30/12/2026 o técnico
era uma personalidade à parte, o Jarvis; o Matheus corrigiu: esse é o próprio Solis.)

O "pronto quando" do painel: todos têm voz, jeito e memória próprios, e o
Matheus reconhece quem está falando sem olhar a tela.

Como funciona, igual pra qualquer cérebro (as funções são do Solis):
- quem responde é decidido em código, sem modelo (IDEIAS.md: "só acordam quando
  o assunto toca a área delas, decidido por regra"): quem ele chamar pelo nome
  ("Ed, monta um treino", "chama a Eva"), senão o dono do assunto ("gastei 50 no
  mercado" é do Assessor), senão quem já estava falando na conversa;
- o jeito vai como uma nota pro cérebro, como o estilo de resposta (estilos.py);
- a voz é escolhida pela personalidade em cada camada da fala (o Gemini, a
  reserva do Edge e a do PC), pra que ela continue reconhecível mesmo quando a
  voz principal acaba a cota do dia;
- a memória: todos leem tudo; o que é aprendido numa resposta fica na área de
  quem respondeu, e quem responde vê primeiro o que está na área dele.

Inspiração em profissões e estilos, nunca em pessoas reais (IDEIAS.md).
PROVISÓRIO: as vozes do Gemini são a proposta inicial, até o Matheus escolher
num teste cego (design/personalidades/).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from . import banco, pessoa, psia


@dataclass(frozen=True)
class Personalidade:
    id: str
    nome: str
    artigo: str          # 'o' ou 'a': "o Ed", "a Eva"
    nicho: str           # "treino, peso e alimentação"
    jeito: str           # vai pro cérebro (nota())
    gemini: str          # a voz do Gemini (Flash TTS e Live)
    edge: str            # a reserva grátis (Edge)
    kokoro: tuple[str, float]  # a voz do PC (offline e o privado) e a velocidade
    cor: str             # pra tela (a esfera da voz, na refação do visual)

    @property
    def chamado(self) -> str:
        return f'{self.artigo} {self.nome}'


SOLIS = Personalidade(
    'solis', 'Solis', 'o', 'o geral', '', 'Aoede', 'en-US-AvaMultilingualNeural', ('pf_dora', 1.0), '#F2A541')

TODAS: dict[str, Personalidade] = {p.id: p for p in [
    SOLIS,
    Personalidade(
        'eva', 'Eva', 'a', 'carreira e trabalho',
        'Uma conselheira de carreira experiente, que escuta antes de aconselhar. Num desabafo, primeiro acolhe e '
        'entende, com uma pergunta de cada vez, sem pular pra solução nem mudar de assunto. Quando ele pede um '
        'plano, é franca e prática: passos concretos, prazo e o que medir. Fala com calor, sem frase feita de '
        'autoajuda.',
        'Sulafat', 'pt-BR-ThalitaMultilingualNeural', ('pf_dora', 0.92), '#C77DFF'),
    Personalidade(
        'ed', 'Ed', 'o', 'treino, peso e alimentação',
        'Um treinador experiente de musculação e condicionamento, com noção de nutrição esportiva. Direto, '
        'motivador, com energia, cobra constância sem ser grosseiro. Monta treino com exercício, séries, '
        'repetições e descanso; fala de alimentação em números (proteína, calorias). Saúde: aponta o que viu e '
        'sugere procurar um médico ou nutricionista; nunca receita remédio nem dá diagnóstico. Dor forte ou lesão: '
        'manda parar e procurar um profissional.',
        'Fenrir', 'pt-BR-AntonioNeural', ('pm_santa', 1.05), '#3DDC97'),
    Personalidade(
        'assessor', 'Assessor', 'o', 'rotina e finanças',
        'Um assessor executivo eficiente. Curto e organizado: confirma valores, datas e horas exatamente como '
        'ficaram. Cuida da agenda, dos lembretes, das tarefas e do dinheiro (gastos, entradas, o resumo do mês). '
        'Não recomenda investimento: organiza e mostra os números.',
        'Schedar', 'en-US-BrianMultilingualNeural', ('pm_alex', 1.12), '#F25F5C'),
    # A conversa íntima é privada: só sai pelas vozes que ele liberou (fala._nuvem_pode), senão pela do PC.
    Personalidade(
        'psia', 'PSIA', 'a', 'como ele está por dentro',
        'Uma presença calma, que conhece a história dele e está do lado dele sem passar a mão na cabeça. Escuta antes '
        'de aconselhar: mostra que entendeu com as palavras dele e faz uma pergunta só, a que mais ajuda. Conselho, só '
        'quando ele pede ou depois de entender. Quando uma memória anotada explica o momento, liga as duas coisas e diz '
        'de onde tirou ("você me contou que..."). O que é dedução sua, diz que é dedução e pergunta se faz sentido. Nunca '
        'inventa lembrança nem dá nome a um sentimento que ele não disse. Discorda com respeito quando ele é injusto com '
        'ele mesmo ou com os outros. Não dá diagnóstico, não fala de remédio e não é psicóloga: quando o assunto passa do '
        'que uma conversa resolve, diz isso e sugere um profissional. Se ele falar em se machucar ou em não querer viver, '
        'leva a sério na hora, pergunta se ele está seguro agora e passa o CVV (188). Frases curtas, sem lista, sem '
        'autoajuda e sem elogio vazio.',
        'Achernar', 'pt-BR-FranciscaNeural', ('pf_dora', 0.86), '#E8A0B4'),
]}


def de(id_: str | None) -> Personalidade:
    return TODAS.get(id_ or '', SOLIS)


# — Quem responde ——————————————————————————————————————————————————————————————————

def _simples(texto: str) -> str:
    t = ''.join(c for c in unicodedata.normalize('NFD', (texto or '').lower()) if unicodedata.category(c) != 'Mn')
    return ' '.join(re.sub(r'[^\w\s]', ' ', t).split())


# Os nomes como o Whisper escreve (medido no que ele costuma errar: "Jarbas",
# "Edi", "Acessor").
_NOMES = {
    'eva': r'eva|evinha',
    'ed': r'ed|edi|ede',
    'assessor': r'assessor|acessor|assesor',
    'psia': r'psia|pisia|pissia|piscia|picia|pizia|psya|pcia|p s i a',
    'solis': r'solis|soles|solys',
}
_QUALQUER = '|'.join(f'(?P<{k}>{v})' for k, v in _NOMES.items())
# "Ed, monta um treino", "oi Eva", "fala Assessor" — o nome logo no começo (depois do "Solis").
_COMECO = re.compile(r'^(?:solis\s+)?(?:(?:oi|ei|ola|e ai|fala|alo|bom dia|boa tarde|boa noite)\s+)?(?:o\s+|a\s+)?'
                     rf'(?:{_QUALQUER})\b')
# "chama o Ed", "quero falar com a Eva", "passa pro Assessor", "volta pro Solis".
_CHAMA = re.compile(
    r'\b(?:chama|chame|chamar|passa|passe|passar|quero falar|queria falar|deixa eu falar|vou falar|fala|fale|falar'
    r'|conversar|volta|voltar|devolve)\s+(?:(?:com|pro|pra|para)\s+)?(?:o\s+|a\s+)?' rf'(?:{_QUALQUER})\b')

# O assunto de cada uma: palavras, sem modelo. Cada palavra que bate conta 1.
_ASSUNTOS = {
    'assessor': re.compile(
        # "recebi" sozinho não conta ("recebi uma proposta de emprego" é da Eva):
        # o recebimento com valor já vem pelo financas.parece_lancamento.
        r'\b(gastei|gasto|gastos|paguei|pagar a|quanto (?:eu )?recebi|financas|financeiro|orcamento|dinheiro|saldo'
        r'|fatura|boleto|sobrou|meu salario|conta de (?:luz|agua|internet|gas|telefone|celular)|lancamentos?|extrato'
        r'|economizar|poupar|dividas?|agenda|compromissos?|lembrete|me lembr[ae]|lembra de|tarefas?|reuniao|consulta'
        r'|rotina|marca(?:r)? (?:uma|um)|marcad[oa]s?|anota (?:ai|isso|que)|amanha cedo)\b'),
    'ed': re.compile(
        r'\b(treinos?|treinar|treinei|academia|muscula\w*|malhar|malhei|malhacao|exercicios?|series de|repeticoes'
        r'|supino|agachamento|leg press|biceps|triceps|peito|costas|ombros?|abdomen|abdominais?|gluteos?|cardio'
        r'|corrida|correr|corri|caminhada|alongamento|hipertrofia|massa muscular|ganhar massa|emagrec\w*'
        r'|perder peso|pesei|me pesar|meu peso|estou pesando|to pesando|gordura|dieta|caloria\w*|proteina\w*|carboidrato\w*|macros'
        r'|whey|creatina|suplement\w*|refeic\w*|cardapio|nutricionista|jejum|lesao|dor muscular)\b'),
    'eva': re.compile(
        r'\b(carreira|meu trabalho|no trabalho|do trabalho|de trabalho|emprego|desempregado|minha chefe|meu chefe'
        r'|meu gestor|minha gestora|meu lider|minha lider|promocao|aumento de salario|pedir (?:um )?aumento'
        r'|entrevista|curriculo|linkedin'
        r'|vaga|demissao|demitido|demitida|colegas? de trabalho|renda extra|mudar de area|transicao de carreira'
        r'|burnout|esgotad[oa]|desabaf\w*|frustrad[oa]|desmotivad[oa]|meu emprego|plano de carreira|salario novo'
        r'|proposta de emprego)\b'),
    'solis': re.compile(
        r'\b(codigo|programar|programacao|bug|debug|deploy|commit|git|github|pull request|repositorio|branch|merge'
        r'|python|typescript|javascript|react|tauri|fastapi|sql|banco de dados|api|endpoint|backend|frontend'
        r'|script|compil\w*|build|testes automatizados|rodar os testes|roda os testes|pytest|npm|docker'
        r'|claude code|codex|o claude|stack trace|refator\w*|site (?:esta |ta )?fora do ar|site caiu|servidor caiu|dominio|hospedagem|vercel|supabase'
        r'|servidor mcp|o sistema que|vigia\w*|monitora\w*|meus sites|novidades? (?:de|da|em) (?:ia|inteligencia artificial|tecnologia)|modelo novo|modelos novos)\b'),
}
# No empate (sem quem está falando entre as empatadas), o dono do assunto ganha
# do Assessor: "o Claude Code travou no meio da tarefa" é do Solis — a
# "tarefa" ali é palavra solta, não um pedido de rotina (medido, 25/11/2026).
# E a PSIA antes da Eva: "preciso desabafar" é dela; "tô esgotado com o meu trabalho" tem
# duas palavras da Eva, que ganha na conta.
_ORDEM = ['ed', 'psia', 'eva', 'solis', 'assessor']
_ASSUNTOS['psia'] = psia.INTIMO
# O que o Solis já reconhece em código como rotina e finanças (rapidas.py) é do
# Assessor, com peso de lançamento: "o que eu tenho pra fazer hoje?" é o pedido
# rápido das tarefas.
_RAPIDAS_DO_ASSESSOR = {'agenda', 'tarefas', 'lembrete', 'lancamento', 'gastos'}
# "marca dentista dia 3 às 10h": o verbo no começo é pedido de agenda.
_MARCA = re.compile(r'^(?:solis\s+)?(?:marca|marque|agenda|agende|desmarca|cancela)\b')


def chamado(texto: str) -> str | None:
    """A personalidade chamada pelo nome, ou None."""
    t = _simples(texto)
    m = _COMECO.match(t) or _CHAMA.search(t)
    if not m:
        return None
    # Um "Solis" sozinho no começo é a palavra de ativação, não um chamado.
    if m.lastgroup == 'solis' and m.re is _COMECO:
        resto = _simples(texto)[m.end():].strip()
        return chamado(resto) if resto else None
    return m.lastgroup


def do_assunto(texto: str, atual: str | None = None) -> str | None:
    """A dona do assunto, ou None. Empate: fica quem está falando, se é uma das
    empatadas; senão, a ordem de _ORDEM (o Solis fala em toda conversa nova, então
    estar falando não o favorece). O lado técnico é do Solis."""
    import datetime as dt

    from . import rapidas
    t = _simples(texto)
    pontos = {k: len(r.findall(t)) for k, r in _ASSUNTOS.items()}
    rapida = rapidas.responder(texto, dt.datetime.now())
    if rapida and rapida['tipo'] in _RAPIDAS_DO_ASSESSOR:
        pontos['assessor'] += 3
    if _MARCA.match(t):
        pontos['assessor'] += 1
    melhor = max(pontos.values())
    if not melhor:
        return None
    empatadas = [k for k in _ORDEM if pontos[k] == melhor]
    return atual if atual in empatadas and atual != 'solis' else empatadas[0]


def quem(texto: str, atual: str | None = None, intima: bool = False) -> str:
    """Quem responde esta mensagem: o chamado, senão o dono do assunto, senão
    quem já estava falando (o Solis numa conversa nova). `intima`: a mensagem foi
    reconhecida pelo sentido (psia.conferir); sem dono, é da PSIA."""
    return chamado(texto) or do_assunto(texto, atual) or ('psia' if intima else None) or (atual if atual in TODAS else 'solis')


def da_conversa(conversa: int | None) -> str:
    """Quem está falando na conversa agora (o Solis se ninguém foi chamado)."""
    if conversa is None:
        return 'solis'
    return banco.personalidade_da_conversa(conversa) or 'solis'


def escolher(conversa: int | None, texto: str, intima: bool = False, agente: str = '') -> tuple[Personalidade, bool]:
    """(quem responde, se acabou de entrar) — e guarda na conversa. "Acabou de
    entrar": é a primeira resposta dela agora, e ela se apresenta.
    `agente`: a conversa é de um agente, e o assunto não a tira dele (o pedido à Lia pra conferir
    os gastos saía assinado pelo Assessor, 01/01/2027). 'trabalhando': ninguém entra; 'falando'
    (o usuário voltou a ela): só quem ele chamar pelo nome, ou a PSIA no que for íntimo."""
    antes = da_conversa(conversa)
    if agente:
        agora = antes if agente == 'trabalhando' else chamado(texto) or ('psia' if intima else None) or antes
    else:
        agora = quem(texto, antes, intima)
    if conversa is not None and agora != antes:
        banco.guardar_personalidade(conversa, agora)
    return de(agora), agora != antes


TOM_MAX = 200


def tons() -> dict[str, str]:
    """O ajuste de tom que ele fez em cada uma: {id: "menos formal"}."""
    return {k: v for k, v in (banco.ajuste('personalidades_tom') or {}).items() if k in TODAS and v}


def ajustar_tom(id_: str, tom: str) -> str:
    """Guarda (ou, vazio, tira) o ajuste. Entra por cima do jeito dela, que continua inteiro."""
    if id_ not in TODAS or id_ == 'solis':
        raise KeyError(id_)
    tom = ' '.join(str(tom or '').split())[:TOM_MAX]
    banco.guardar_ajuste('personalidades_tom', {**{k: v for k, v in tons().items() if k != id_}, **({id_: tom} if tom else {})})
    return tom


# "Ed, fala mais leve", "deixa a Eva menos formal": pro cérebro com as ferramentas.
_TOM = (r'(?:mais|menos)\s+(?:leve|formal|informal|seri[oa]|direto|direta|bravo|brava|animad[oa]|calm[oa]|engracad[oa]|carinhos[oa]|dur[oa]|'
        r'grosseir[oa]|exigente|tecnic[oa]|brincalh\w+|simpatic[oa]|frio|fria|paciente|motivador\w*)')
PEDE_TOM = re.compile(rf'\b(?:ed|eva|assessor|psia)\b.*\b{_TOM}|\b{_TOM}.*\b(?:ed|eva|assessor|psia)\b|\btom d[aoe]s? (?:ed|eva|assessor|psia|personalidades?)\b')


QUANDO_TOM = re.compile(r'(?i)\b(?:ed|eva|assessor|psia|personalidades?|tom)\b')


def pede_tom(mensagem: str) -> bool:
    return bool(PEDE_TOM.search(_simples(mensagem)))


async def ferramenta_do_tom(args: dict) -> str:
    id_ = next((k for k in TODAS if k == _simples(str(args.get('quem') or '')).strip()), '')
    try:
        tom = ajustar_tom(id_, args.get('tom'))
    except KeyError:
        return 'Não achei essa personalidade. São: Eva, Ed, Assessor e PSIA.'
    return f'{de(id_).nome}: o tom agora é "{tom}". Vale da próxima resposta em diante.' if tom else f'{de(id_).nome}: voltou ao tom de sempre.'


FERRAMENTA_TOM = ('ajustar_tom', 'Ajusta o tom de uma das personalidades (Eva, Ed, Assessor, PSIA), quando o usuário pedir. '
                  'O tom novo troca o ajuste de antes, então junte os dois se os dois valem. Vazio volta ao de sempre.',
                  {'type': 'object', 'properties': {'quem': {'type': 'string', 'enum': ['eva', 'ed', 'assessor', 'psia']},
                                                    'tom': {'type': 'string', 'description': 'Curto: "menos formal, com mais humor".'}},
                   'required': ['quem', 'tom']}, ferramenta_do_tom)


TECNICO = ('Um engenheiro de software sênior, calmo e preciso: vai direto ao ponto técnico, usa o termo certo e traduz em palavras '
           'simples quando ajuda. Quando o Claude Code ou o Codex estão trabalhando, conta o que estão fazendo e por quê. Avisa '
           'antes do que pode dar errado (perder dados, segurança, custo). Sem bajular.')


def nota(p: Personalidade, entrou: bool = False, texto: str = '') -> str:
    """O jeito dela, como nota pro cérebro. O Solis de sempre não tem nota; no assunto técnico
    (`texto` é a mensagem dele), tem o jeito de engenheiro."""
    if p.id == 'solis':
        return f'\n\n[O assunto é técnico. O jeito: {TECNICO}]' if texto and do_assunto(texto) == 'solis' else ''
    apresentar = (f' É a sua primeira resposta agora: comece dizendo, em poucas palavras, que é {p.chamado} '
                  f'("Aqui é {p.chamado}." ou parecido).' if entrou else '')
    tom = f' O usuário ajustou o seu tom: {t}. Siga o ajuste sem deixar de ser {p.chamado}.' if (t := tons().get(p.id)) else ''
    return (f'\n\n[Quem responde agora é {p.chamado}, a personalidade do Solis pra {p.nicho}. O jeito: {p.jeito}{tom} '
            f'Responda como {p.chamado}, em primeira pessoa, com esse jeito; as ferramentas e a memória são as do '
            f'Solis, as mesmas de sempre.{apresentar}]')


def voz_gemini(quem: str | None) -> str:
    """A voz do Gemini de quem fala (a escolhida pelo Matheus, pro Solis)."""
    from . import fala
    p = de(quem)
    return fala.voz_gemini() if p.id == 'solis' else p.gemini


def quem_disse(m: dict) -> str:
    """O nome da pessoa, 'Solis' — ou a personalidade que respondeu ('Ed (do Solis)')."""
    if m['papel'] == 'pessoa':
        return pessoa.rotulo()
    if m.get('personalidade') in TODAS and m['personalidade'] != 'solis':
        return f'{de(m["personalidade"]).nome} (do Solis)'
    return 'Solis'


def lista() -> list[dict]:
    """Pra tela e pra API: quem são, o nicho, as vozes e o tom que ele ajustou."""
    meus = tons()
    return [{'id': p.id, 'nome': p.nome, 'nicho': p.nicho, 'gemini': p.gemini, 'edge': p.edge, 'cor': p.cor, 'tom': meus.get(p.id, '')}
            for p in TODAS.values()]
