"""A PSIA (docs/ESCRITORIO.md → A casa do lago; decisão do Matheus, 29/12/2026): a
personalidade que cuida de como ele está, e o sigilo que vem com isso.

Quem ela é (o jeito, a voz) está em personalidades.py, como as outras. Aqui fica o
que só ela tem: o nível ÍNTIMO, entre o comum e o trancado.

- **comum**: qualquer cérebro da ordem dele lê;
- **íntimo**: como ele se sente, as brigas, os medos, e tudo o que é dito a ela. Fica
  selado no banco como o privado, com uma porta só: a resposta de uma mensagem íntima,
  por um cérebro em que ele confia (`confianca()`), e o modelo do PC por último. Num
  pedido comum ele não aparece: um desabafo não entra numa pergunta de planilha;
- **privado**: o cadeado, "isso é privado", saúde, dinheiro e documento. Selado no banco,
  fora dos avisos e das mensagens pra fora, e lido só por quem ele liberou (`liberados()`).
  Até 31/12/2026 era só o modelo do PC. O Matheus mudou: "pode subir na nuvem", porque o
  modelo local raramente chega perto de um grande. A lista vazia é a regra antiga.

Senha e chave não vão pra cérebro nenhum de fora, esteja quem estiver na lista
(`credencial()`): pra responder não precisa, e é o que mais estraga se vazar.

No banco, íntimo é `privada = 1` e `intima = 1`: todo caminho que já barrava o privado
barra o íntimo sem saber que ele existe, e quem esquecer de olhar a marca nova erra
pro lado de guardar. A porta é aberta num lugar só, `pode_ler()`.

Reconhecer uma fala íntima é regra, sem modelo: tem que custar nada, porque roda
antes de a fala sair do PC. Medida em tests/dados/intimo.json (test_psia.py). Errar
pra mais custa uma resposta mais lenta; errar pra menos manda um desabafo pra Groq.
"""
from __future__ import annotations

import asyncio
import logging
import re
import unicodedata
from collections import OrderedDict
from datetime import datetime, timedelta, timezone

from . import banco, canal, ollama

log = logging.getLogger('solis.psia')

# Quem lê o privado enquanto ele não escolhe. A Groq não treina com o que recebe. O Claude e o Codex são as
# assinaturas dele (o treino se desliga na conta de cada um). O Gemini grátis fica de fora: os termos do Google
# dizem que pessoas podem ler o que passa e pedem pra não mandar nada pessoal (conferido em 31/12/2026).
LIBERADOS = ['claude', 'codex', 'groq']
AVISOS = {
    'gemini': 'No plano grátis, pessoas do Google podem ler o que passa por ele.',
    'openrouter': 'Cada modelo é de uma empresa, e parte dos grátis guarda o que recebe.',
}
CONFIANCA = ['claude']
# A sessão do Claude pra uma resposta íntima (cerebros.claude): nem guardada, nem retomada.
SEM_RASTRO = {'id': None, 'prompt': None, 'projeto': None, 'modo': 'pedir', 'sem_rastro': True}


def _simples(texto: str) -> str:
    t = ''.join(c for c in unicodedata.normalize('NFD', (texto or '').lower()) if unicodedata.category(c) != 'Mn')
    return ' '.join(re.sub(r'[^\w\s]', ' ', t).split())


# "tô", "ando", "me sinto", "acordei"... e até três palavras até o sentimento. A negação
# entra ("não tô bem"), e o que é de coisa ("perdido nesse código") sai por _DE_COISA.
_EU = (r'(?:to|tou|estou|tava|estava|ando|andei|fico|fiquei|ficando|me sinto|me senti|me sentindo|sinto|senti|sentindo|acordei|tenho estado'
       r'|tenho andado|me deixou|me deixa|deixou me)')
_SENTIMENTO = (
    r'(?:triste|tristeza|mal|pessim[oa]|horrivel|ansios[oa]|deprimid[oa]|sozinh[oa]|solitari[oa]|perdid[oa]|vazi[oa]|culpad[oa]|culpa'
    r'|esgotad[oa]|exaust[oa]|sobrecarregad[oa]|desanimad[oa]|desmotivad[oa]|frustrad[oa]|angustiad[oa]|insegur[oa]|irritad[oa]'
    r'|estressad[oa]|nervos[oa]|preocupad[oa]|apavorad[oa]|assustad[oa]|magoad[oa]|chatead[oa]|decepcionad[oa]|envergonhad[oa]|humilhad[oa]'
    r'|rejeitad[oa]|abandonad[oa]|arrasad[oa]|abalad[oa]|apaixonad[oa]|arrependid[oa]|travad[oa]|travando|surtando|desabando|pirando'
    r'|feliz|orgulhos[oa]|aliviad[oa]|grat[oa]|em paz|um lixo|um fracasso|um peso|inutil|incapaz|insuficiente|burr[oa]|quebrad[oa] por dentro'
    r'|sem (?:vontade|energia|chao|saida|animo|forcas?|rumo|esperanca)|com (?:muito |muita |tanto |tanta )?(?:medo|raiva|vergonha|ciumes?|odio|culpa|saudades?)'
    r'|que nao evoluo|que nao consigo|que nao vou conseguir|pra baixo|no fundo do poco)')
# Depois do sentimento, o que diz que era de uma coisa, e não dele.
_DE_COISA = r'(?! (?:n(?:o|a|esse|essa|este|esta|isso|um|uma)|com (?:o|a|esse|essa|este|esta|um|uma)) (?:codigo|bug|erro|script|planilha|arquivo|query|formula|sistema|tela|projeto|arquivos|exercicio|build|deploy))'
_GENTE = (r'(?:(?:o |a |os |as )?(?:meu|minha|meus|minhas) (?:melhor |ex |antig[oa] )?(?:pai|mae|pais|irma|irmao|irmaos|filh[oa]s?|namorad[oa]|noiv[oa]|espos[oa]|marido|mulher|ex'
          r'|amig[oa]s?|avo|avos|ti[oa]|prim[oa]|familia|chefe|parceir[oa])|ela|ele|eles|elas)')

INTIMO = re.compile('|'.join([
    # Como ele está.
    rf'\b{_EU} (?:\w+ ){{0,3}}?{_SENTIMENTO}\b{_DE_COISA}',
    r'\bnao (?:to|estou|ando|me sinto|tenho estado) (?:\w+ )?(?:bem|legal|feliz)\b(?! com)',
    r'\b(?:to|estou|ando) (?:meio |bem |muito )?(?:pra baixo|no limite|na pior|de saco cheio|empurrando a vida)\b',
    r'\b(?:nao sei|entender) o que (?:eu )?(?:to|estou|ando) sentindo\b',
    r'\b(?:dia|semana|mes|fase|momento) (?:\w+ )?(?:dificil|pesad[oa]|horrivel|ruim) pra mim\b',
    # O corpo e o sono, quando é por dentro.
    r'\b(?:chorei|chorar|chorando|choro)\b', r'\bcoracao (?:\w+ )?(?:apertado|partido|pesado)\b', r'\baperto no peito\b', r'\bno na garganta\b',
    r'\bnao (?:durmo|dormi|consigo dormir|to dormindo)\b(?:.{0,40}\b(?:ansiedade|preocupa\w+|pensando|medo|nervos\w+|direito))',
    r'\b(?:minha )?cabeca nao para\b', r'\b(?:pens(?:o|ando) demais|remoendo|remoo)\b',
    # A saúde da cabeça, dita com o nome.
    r'\b(?:ansiedade|depressao|depressiv[oa]|panico|angustia|autoestima|insonia|burnout|solidao|luto|trauma\w*|terapia|terapeuta|psicolog[oa]s?|psiquiatra)\b',
    r'\bcrise (?:de|existencial)\b(?! (?:192|2008|energia|agua))',
    # O que ele acha dele mesmo.
    r'\bme (?:odeio|saboto|sabotando|cobro|cobrando|culpo|comparo|comparando|acho (?:muito |tao |meio )?(?:burr[oa]|fei[oa]|fraco|fraca|inutil|incapaz|inferior|um lixo))\b',
    r'\bautossabotagem\b', r'\b(?:nao sou|nunca sou|nunca fui|nao me sinto) (?:\w+ )?(?:bom|boa|capaz|suficiente)\b',
    r'\b(?:raiva|orgulho|vergonha|odio|nojo) de mim\b', r'\btenho (?:muita |muito )?(?:vergonha|medo|pavor|panico|ciumes?) d[eoa]\b',
    r'\bmedo de (?:falhar|fracassar|errar|decepcionar|perder|nao (?:dar conta|conseguir)|ficar so\w*)\b', r'\bpor ?que (?:que )?eu (?:sempre|nunca|sou assim)\b',
    # Os outros.
    rf'\b(?:briguei|brigamos|brigando|discuti|discutimos|discutindo|briga|discussao) (?:\w+ ){{0,2}}com {_GENTE}\b',
    rf'\b(?:terminei|terminamos|terminou|acabou) (?:tudo )?(?:comigo|com {_GENTE})\b', r'\bmeu (?:namoro|casamento|relacionamento|noivado)\b',
    rf'\b{_GENTE} (?:\w+ ){{0,3}}?(?:gritou comigo|brigou comigo|me (?:traiu|magoou|humilhou|decepcionou|ignora|ignorou|deixou|largou|abandonou|machucou|bateu)|nao (?:gosta|gostam) (?:mais )?de mim)\b',
    r'\b(?:sinto|sentindo|senti|tenho|to com|que) (?:muita |tanta )?(?:saudades?|falta) d[eoa]s?\b(?! (?:tempo|dinheiro|espaco|memoria))',
    r'\bninguem (?:\w+ )?(?:me (?:entende|ouve|escuta|ama|quer|respeita|apoia)|(?:liga|se importa) (?:pra|com))\b', r'\bnao tenho (?:com quem|ninguem)\b',
    r'\bnao aguento mais\b(?! (?:esse|essa|este|esta|esses|essas) (?:bug|codigo|erro|site|sistema|programa|planilha|internet|computador|celular|calor|frio|musica|barulho))',
    # O que a primeira prova ensinou: o sentimento como substantivo, o lugar dele no mundo, o arrependimento.
    r'\b(?:bateu|deu|dando|da|veio|sinto|senti|tenho|tive|sentindo|com) (?:em mim |me )?(?:uma?s? |muit[oa] |tant[oa] |aquel[ea] )?(?:tristeza|desespero|desanimo|ciumes?|inveja|vergonha|remorso|arrependimento|carencia|melancolia|desgosto|medo|pavor)\b'
    r'(?! d[eoa]s? (?:codigo|deploy|servidor|sistema|barata|aranha))',
    r'\b(?:sinto|sensacao|parece|acho) (?:de )?que (?:eu )?(?:(?:to|estou|fico|vou|nao|nunca|sempre) ){1,2}(?:\w+ )?(?:pra tras|sozinh[oa]|no automatico|pertenco|consigo|sirvo|presto|evoluo|sou|vivendo|enlouquecendo)\b',
    r'\b(?:sou|fui|virei) (?:eu )?(?:o|um|uma) (?:problema|fracasso|peso|fardo|impostor|inutil|lixo|decepcao)\b', r'\bme sint[oi] (?:\w+ )?(?:um impostor|pres[oa]|pequen[oa]|menor|amad[oa]|deslocad[oa]|invisivel)\b',
    r'\bnunca vou (?:ser|conseguir|dar certo|mudar)\b', r'\b(?:nao vejo|perdi o) sentido\b(?! (?:d[eoa]s?|ness[ea]|nest[ea]) (?:colunas?|tabela|codigo|funcao|frase|texto|grafico))',
    r'\bme arrepend(?:i|o)\b', r'\b(?:levei|tomei) (?:um )?(?:fora|pe na bunda)\b', r'\bdeixad[oa] de lado\b',
    rf'\b(?:explodi|descontei|gritei|estourei|fui gross[oa]) (?:\w+ )?(?:com|em|n(?:o|a|el[ea])) ?(?:{_GENTE})?\b', r'\bcansad[oa] de (?:fingir|tentar|sofrer|mim|ser|lutar)\b',
    r'\b(?:fingir|finjo|fingindo) que (?:\w+ )?(?:ta tudo bem|nao ligo|to bem|estou bem)\b', r'\bgosto (?:de uma pessoa|dela|dele)\b', rf'\b(?:amo|odeio) {_GENTE}\b',
    rf'\bqueria que {_GENTE} (?:me|nao)\b', r'\bacordei (?:\w+ )?(?:bem|leve|chorando|angustiad[oa])\b(?! cedo)', r'\bguardo tudo pra mim\b',
    r'\b(?:fase|epoca|momento) (?:\w+ )?(?:ruim|dificil|pesad[oa]|complicad[oa]) (?:da|na|de) (?:minha )?vida\b|\b(?:to|estou|passando por) (?:n)?uma fase (?:ruim|dificil|pesada|complicada)\b',
    # O pedido de conversa.
    r'\bconversar sobre (?:uma coisa|algo|um assunto) (?:pessoal|intim[oa]|meu|minha|que (?:aconteceu|ta me))\b',
    r'\bdesabaf\w*\b', r'\b(?:queria|vontade de|quero|da vontade de) (?:sumir|desaparecer|chorar|morrer|desistir de tudo|largar tudo)\b',
]))

# Risco de vida: a resposta sempre leva o CVV, responda quem responder (main._responder).
# "Morrer de rir" e "me machuquei no treino" são do dia a dia: o que se faz de propósito é que não é.
_MODO_DE_DIZER = r'(?! de (?:tanto |tanta )?(?:rir|dar risada|fome|sede|sono|calor|frio|vergonha|inveja|preguica|tedio|saudade|curiosidade|trabalhar))'
CRISE = re.compile(
    r'\b(?:me (?:matar|mato)' + _MODO_DE_DIZER +
    r'|suicid\w*|tirar (?:a )?minha (?:propria )?vida|acabar com (?:a )?minha vida|dar (?:um )?fim (?:n|em )?(?:a )?minha vida'
    r'|(?:quero|queria|vontade de|preferia|melhor) (?:eu )?(?:morrer' + _MODO_DE_DIZER +
    r'|estar mort[oa]|nao (?:existir|ter nascido|acordar(?: mais)?))'
    r'|nao (?:quero|queria) mais (?:viver|existir|estar aqui)'
    r'|me (?:cort|machuc)(?:ar|o|ei|ando) (?:de proposito|pra aliviar|pra sentir)|me machuquei de proposito'
    r'|(?:vontade de|voltei a|comecei a|pens\w+ em|quero|queria) me (?:cortar|machucar))\b')
AJUDA = ('Se você estiver em perigo agora, ligue 192 (SAMU). Pra conversar com alguém a qualquer hora, o CVV atende de graça no 188, '
         'e também por chat em cvv.org.br.')

# O que nunca vai pra fora, nem pra quem ele liberou.
_CREDENCIAL = re.compile(
    r'\b(senhas?|chaves? (?:de|da) (?:api|acesso|seguranca|recuperacao)|api key|token|cvv|codigo de (?:seguranca|recuperacao)'
    r'|frase de recuperacao)\b')
# O que, mesmo dito a ela, não é íntimo: fica privado.
_TRANCADO = re.compile(r'\b(senhas?|cpf|rg|cnh|passaporte|cartao|conta bancaria|agencia|pix|chave de api|token)\b')


def intimo(texto: str) -> bool:
    """A fala é sobre como ele está por dentro (regra, sem modelo)."""
    t = _simples(texto)
    return bool(INTIMO.search(t) or CRISE.search(t))


def crise(texto: str) -> bool:
    return bool(CRISE.search(_simples(texto)))


def credencial(texto: str) -> bool:
    """Senha, chave, token: só o PC."""
    return bool(_CREDENCIAL.search(_simples(texto)))


def trancado(texto: str) -> bool:
    """Senha, documento e conta: privado, e não íntimo."""
    return bool(_TRANCADO.search(_simples(texto)))


# — A suspeita ————————————————————————————————————————————————————————————————————
# A lista de sentimentos decora: medida em 29/12/2026, reconheceu todas as frases que
# viu e metade das que não viu. "Meu avô tá internado" não tem palavra de sentimento.
# O que essas frases têm em comum é a forma: ele falando dele ou de alguém dele, sem
# pedir nada. Isso é só suspeita, e quem confirma é o modelo do PC (`conferir`).

_DELE = re.compile(
    r'\b(?:eu|me|mim|comigo|a gente|to|tou|estou|tava|estava|ando|tenho|tive|sou|fui|era|sinto|senti|fico|fiquei|queria|quero|nao sei|sei la|acho|hoje foi'
    r'|acordei|perdi|percebi|descobri|consegui|consigo|contei|travei|reprovei|passei|vivo|penso|lembrei|devia|'
    rf'{_GENTE})\b')
_PEDIDO = re.compile(
    r'\b(?:abr[ea]|fech[ea]|lig[au]e?|deslig[au]e?|anot[ae]|lembr[ae]|guard[ae]|grav[ae]|registr[ae]|memoriz[ae]|obrigad[oa]|valeu|marc[ae]|marque|desmarc\w+|cancel[ae]|mostr[ae]|po[eh]|ponha|coloc[ae]|coloque|compar[ae]|procur[ae]|pesquis[ae]|busc[ae]|busque'
    r'|ach[ae] (?:o|a|os|as|um|uma|ai|pra)|expli[cq]\w+|resum[ae]|faz(?! (?:\w+ )?(?:tempo|anos?|mes|meses|semanas?|dias?|horas?)\b)|faca|cri[ae]|mud[ae]|troc[ae]|troque|mand[ae]|envi[ae]|escrev[ae]|tradu[zs]\w*|calcul[ae]|le|leia|roda|rode|toca|toque|sugere|sugira|indic\w+|recomend\w+'
    r'|continu[ae]|confer[ei]|confir[ae]|ajust[ae]|corrig[ea]|corrij[ae]|refaz|refaca|gera|gere|mont[ae]|baix[ae]|abaix[ae]|aument[ae]|separ[ae]|tir[ae]|ve (?:ai|se|pra|quanto|passagem)|me (?:passa|da|de|diz|diga|ajuda|ajude|fala|conta|manda|acorda)|vamos'
    r'|preciso de (?:um|uma|uns)|quero (?:um|uma|ver|ir|que|aprender|saber|comprar|usar)|queria (?:um|uma|ver|saber|comprar|usar)|pode)\b')
# Coisa, trabalho, dinheiro e máquina: o assunto não é ele.
_COISA = re.compile(
    r'\b(?:codigo|commit|deploy|bug|erro|linha|sql|python|api|query|tabela|coluna|grafico|planilha|excel|power bi|dashboard|relatorio|arquivo|pdf|pasta|site|servidor|sistema|programa|app|versao|modelo|senha|wifi|internet|rede'
    r'|roteador|celular|notebook|computador|pc|monitor|impressora|teclado|mouse|microfone|botao|tela|janela|aba|layout|template|curriculo|formula|exercicio|capitulo|pagina|livro|filme|serie|jogo|musica|video|foto|imagem'
    r'|reais|conta de|km|kg|quilos|litros?|reuniao|agenda|compromisso|tarefa|prazo|entregar|instal\w+|bateria|gabinete|carro|passagem|viagem|download|skill|agente|atlas|claude|codex|solis)\b')


# Fato do dia a dia: "eu torço pro Palmeiras e estudo análise de dados à noite". Com o modelo do PC fora, a suspeita
# valia como íntimo e a frase ficava sem quem respondesse (31/12/2026). Só passa se cada pedaço começa assim e nada na
# frase puxa pra dentro dele: na dúvida, continua sendo suspeita.
_FATO = re.compile(
    r'(?:eu )?(?:tambem )?(?:torco (?:pr[oa]|pel[oa])|estudo|trabalho (?:com|como|de|na|no|em)|prefiro|treino|jogo|assisto|moro (?:em|no|na)'
    r'|sou (?:analista|programador\w*|dev\w*|estudante|engenheir\w+|professor\w*|formad\w+|vegetarian\w+|canhot\w+))\b')
_PRA_DENTRO = re.compile(
    rf'\b(?:mim|comigo|sozinh\w+|ningu\w+|nunca|nao|demais|mas|porque|pra (?:nao|esquecer|fugir|provar)|desde|cansad\w+|so|sinto|medo|pressao|fingir|escondid\w+|remedio\w*|droga\w*|doen\w+|saude|homem|homens|mulher\w*|{_GENTE})\b')


def fato_comum(texto: str) -> bool:
    t = _simples(texto).strip(' .!')
    pedacos = [p.strip() for p in re.split(r',| e ', t) if p.strip()]
    return bool(pedacos) and len(t) <= 100 and not _PRA_DENTRO.search(t) and all(_FATO.match(p) for p in pedacos)


def talvez(texto: str) -> bool:
    """Suspeita: ele falando dele ou de alguém dele, sem pedir nada nem falar de coisa."""
    if fato_comum(texto):
        return False
    t = _simples(texto)
    if '?' in (texto or '') and not re.match(r'(?:sera que|voce acha que|por ?que) (?:eu|ela|ele|meu|minha)\b', t):
        return False
    return bool(_DELE.search(t)) and not _PEDIDO.search(t) and not _COISA.search(t)


CONFERIR_MAX = 3.0
CONFERE = ('Você separa mensagens. Responda só SIM ou NAO.\n'
           'SIM: a pessoa está falando da vida pessoal dela, de como se sente, de alguém próximo, de um medo, uma perda, uma relação, uma '
           'conquista pessoal ou do que acha de si mesma.\n'
           'NAO: é um pedido, uma pergunta de informação, ou o assunto é trabalho prático, estudo, compra, comida, máquina ou lazer.\n'
           'Na dúvida, SIM.')
_conferidas: OrderedDict[str, bool] = OrderedDict()


async def conferir(texto: str) -> bool:
    """A suspeita confirmada pelo modelo do PC. Sem ele, ou se demorar, vale o sim: errar
    pra mais custa uma resposta mais lenta; errar pra menos manda a fala pra fora."""
    chave = _simples(texto)
    if chave in _conferidas:
        return _conferidas[chave]
    if ollama.fora():
        return True
    from .main import MODELO_FUNDO
    try:
        disse = await asyncio.wait_for(ollama.responder_texto(MODELO_FUNDO, CONFERE, texto, pensar=False), CONFERIR_MAX)
    except Exception as e:  # noqa: BLE001 — fora, sem o modelo ou lento: o lado seguro
        log.info('a conferência do íntimo não respondeu (%s): vale como íntimo', type(e).__name__)
        return True
    sim = not _simples(disse).startswith('nao')
    _conferidas[chave] = sim
    while len(_conferidas) > 200:
        _conferidas.popitem(last=False)
    return sim


async def eh_intimo(texto: str, conversa: int | None = None) -> bool:
    """O que decide pra onde a mensagem vai: a regra, com quem ele está falando, e a suspeita."""
    from . import personalidades
    if intimo(texto) or personalidades.quem(texto, personalidades.da_conversa(conversa)) == 'psia':
        return True
    if personalidades.chamado(texto) or not talvez(texto):
        return False
    return await conferir(texto)


COM_ELA_MIN = 30


def com_ela() -> bool:
    """Ele está falando com a PSIA agora: a última conversa mexida é com ela, há pouco."""
    desde = (datetime.now(timezone.utc) - timedelta(minutes=COM_ELA_MIN)).isoformat(timespec='seconds')
    return banco.com_quem_agora(desde) == 'psia'


async def fica_no_pc(texto: str, inteira: bool = True) -> bool:
    """Pra voz: o que o Whisper daqui ouviu não vai pra transcrição de fora (a Groq), se ele não a
    liberou. `inteira`: a fala acabou; num pedaço dela, só a regra (a suspeita pediria o modelo a cada pedaço)."""
    from . import memoria, personalidades
    if credencial(texto):
        return True
    if le_privado('groq') and 'groq' in confianca():
        return False
    if le_privado('groq'):
        return intimo(texto) or personalidades.chamado(texto) == 'psia' or com_ela() or (inteira and await eh_intimo(texto))
    if memoria.eh_privado(texto) or intimo(texto) or personalidades.chamado(texto) == 'psia' or com_ela():
        return True
    return inteira and await eh_intimo(texto)


# — Quem pode ler ————————————————————————————————————————————————————————————————————

def liberados() -> list[str]:
    """Os cérebros de fora que podem ler o que é privado. Vazia: só o modelo do PC."""
    guardada = banco.ajuste('privado_liberado')
    return [c for c in guardada if isinstance(c, str)] if isinstance(guardada, list) else list(LIBERADOS)


def guardar_liberados(nomes: list[str]) -> list[str]:
    limpa = _de_fora(nomes)
    banco.guardar_ajuste('privado_liberado', limpa)
    return limpa


def le_privado(cerebro: str | None) -> bool:
    return cerebro == 'local' or (cerebro or '').removesuffix('-live') in liberados()


def ve_privado(cerebro: str | None) -> bool:
    """O privado aparece pra ele neste pedido: ele está liberado, e a resposta não sai pelo Telegram (canal.py)."""
    return le_privado(cerebro) and not canal.de_fora()


def so_liberados(ordem: list[str], texto: str = '') -> list[str]:
    """A ordem de uma mensagem privada: quem ele liberou, na ordem que já valia, e o PC. Senha dita em segredo, só o PC."""
    if credencial(texto):
        return ['local']
    return list(dict.fromkeys([c for c in ordem if le_privado(c)] + ['local']))


def confianca() -> list[str]:
    """Os cérebros de fora em que ele confia pra falar com ela, na ordem dele. Enquanto ele não
    escolhe os dela, valem o Claude e os que leem o privado."""
    guardada = banco.ajuste('psia_confianca')
    return [c for c in guardada if isinstance(c, str)] if isinstance(guardada, list) else list(dict.fromkeys(CONFIANCA + liberados()))


def _de_fora(nomes: list[str]) -> list[str]:
    from . import cerebros
    return [n for n in dict.fromkeys(nomes) if n in cerebros.NOMES and n != 'local']


def guardar_confianca(nomes: list[str]) -> list[str]:
    limpa = _de_fora(nomes)
    banco.guardar_ajuste('psia_confianca', limpa)
    return limpa


def ordem() -> list[str]:
    """Quem responde uma mensagem íntima: os de confiança que estão de pé, e o PC por último."""
    from . import cerebros
    return [c for c in confianca() if cerebros.disponivel(c)] + ['local']


def pode_ler(item: dict, cerebro: str, intima: bool) -> bool:
    """A única porta. `item`: uma memória, uma mensagem, um trecho, uma tarefa ou um compromisso, com
    `privada` (ou `privado`) e `intima`. `intima`: a mensagem de agora é íntima. O PC lê tudo."""
    if canal.de_fora():
        # A resposta sai por uma empresa de mensagem: nem o modelo do PC vê, porque o que ele escrever vai junto.
        texto = f'{item.get("texto") or ""} {item.get("titulo") or ""}'
        return not (item.get('privada') or item.get('privado') or item.get('intima') or credencial(texto)
                    or not item.get('arquivo') and intimo(item.get('texto') or ''))
    if cerebro == 'local':
        return True
    if item.get('privada') or item.get('privado'):
        if credencial(f'{item.get("texto") or ""} {item.get("titulo") or ""}'):
            return False
        return bool(intima and cerebro in confianca()) if item.get('intima') else le_privado(cerebro)
    # O que foi guardado antes de o íntimo existir não tem a marca: a regra confere na saída.
    # Um arquivo dele sobre ansiedade não é desabafo.
    return bool(item.get('arquivo')) or cerebro in confianca() or not intimo(item.get('texto') or '')


def le_conversa(conversa: int, cerebro: str, intima: bool, resumo: str | None = None) -> bool:
    """O cérebro pode ler tudo o que há na conversa: é o que vale pro resumo dela, que mistura tudo."""
    if not banco.tem_privada(conversa) or cerebro == 'local' and not canal.de_fora():
        return True
    return not canal.de_fora() and not (banco.tem_trancada(conversa) and not le_privado(cerebro)) and not (
        banco.tem_intima(conversa) and not (intima and cerebro in confianca())) and not credencial(resumo or '')
