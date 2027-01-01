"""Conversa longa: o começo vira resumo, o fim vai inteiro.

Mandar a conversa toda não escala — passa da janela de contexto, e o Ollama
corta o começo sem avisar. Cortar sem resumir também perde: a decisão tomada na
mensagem 5 some na mensagem 50.

O modelo sempre recebe o resumo (que cobre até a mensagem `resumo_ate`) mais
TODAS as mensagens depois dele, sem buraco entre os dois. Quando as mensagens
depois do resumo passam de JANELA + LOTE, as mais velhas entram no resumo e
ficam as JANELA últimas. Resumir em lote, e não a cada mensagem, é o que impede
uma terceira chamada ao modelo em toda resposta.
"""
import logging

from . import banco, consumo, ollama, pessoa

log = logging.getLogger('solis.resumo')

# Mensagens que vão sempre inteiras.
JANELA = 20
# Quantas se deixa acumular além da janela antes de resumir de novo.
LOTE = 10

INSTRUCAO = (
    'Você resume o começo de uma conversa entre o usuário e o Solis, o '
    'assistente dele, pra servir de memória do que já foi dito.\n'
    'Mantenha o que importa pra continuar a conversa: decisões, fatos, números, '
    'nomes, o que ficou combinado e o que ficou em aberto. Corte cumprimentos e '
    'repetição.\n'
    'Se houver um resumo anterior, junte o que é novo a ele — o resultado '
    'substitui o anterior. Em português do Brasil, em tópicos curtos, com no '
    'máximo 250 palavras.'
)


def para_o_modelo(conversa: int) -> tuple[str | None, list[dict], int]:
    """(resumo, mensagens que vão inteiras, id até onde o resumo cobre)."""
    texto, ate = banco.resumo(conversa)
    depois = banco.mensagens(conversa, depois_de=ate)
    # Teto: se o resumo falhar várias vezes seguidas (Ollama fora), o que vai
    # inteiro não cresce sem limite. O que ficar de fora não se perde — entra no
    # resumo assim que ele voltar a funcionar.
    return texto, depois[-(JANELA + LOTE):], ate


# Sem exemplos de título, de propósito: com "Sistema de NF-e da loja" na
# instrução, o llama3.2:3b deu "Ajudar com sistema NF-e" a uma conversa sobre
# qual modelo estava respondendo — modelo pequeno copia o exemplo (visto no
# notebook, 08/11/2026).
INSTRUCAO_TITULO = (
    'Você dá título a uma conversa entre o usuário e o Solis, o assistente dele, '
    'pra ela aparecer numa lista de conversas.\n'
    'Responda só o título: o assunto principal da conversa em no máximo 5 palavras, '
    'em português do Brasil. Use só o que está na conversa. Sem aspas, sem ponto '
    'final, sem "Título:".'
)

# Teto do título, e quanto da conversa o modelo lê pra dar o título.
TITULO_MAX = 60
TITULO_LE = 1500


def _limpar_titulo(bruto: str) -> str:
    """O modelo pequeno às vezes enfeita: aspas, "Título:", ponto final, uma
    explicação na linha de baixo. Fica a primeira linha, limpa."""
    linha = next((l for l in bruto.strip().splitlines() if l.strip()), '')
    linha = linha.strip().strip('*#').strip()
    if linha.lower().startswith('título:'):
        linha = linha[len('título:'):]
    linha = linha.strip().strip('"\'“”‘’').strip().rstrip('.').strip()
    # Lista de conversas começa em maiúscula: o qwen3 às vezes manda
    # "trabalho na syngenta".
    linha = linha[:1].upper() + linha[1:]
    return linha[:TITULO_MAX].rsplit(' ', 1)[0] if len(linha) > TITULO_MAX else linha


@consumo.funcao('resumo')
async def titular(modelo: str, conversa: int) -> str | None:
    """Dá um título curto à conversa que ainda não tem, lendo o começo dela.
    Devolve o título novo, ou None quando já havia um ou o modelo não respondeu
    — aí a lista mostra a primeira fala, e a próxima mensagem tenta de novo.
    Nunca levanta: roda depois da resposta."""
    if banco.titulo(conversa):
        return None
    falas = banco.mensagens(conversa)[:4]
    if not any(m['papel'] == 'solis' for m in falas):
        return None
    if any(m['intima'] for m in falas):
        banco.guardar_titulo(conversa, banco.CONVERSA_INTIMA)
        return banco.CONVERSA_INTIMA
    eu = pessoa.rotulo()
    linhas = '\n'.join(f'{eu if m["papel"] == "pessoa" else "Solis"}: {m["texto"]}' for m in falas)
    try:
        bruto = await ollama.responder_texto(modelo, pessoa.nomear(INSTRUCAO_TITULO), linhas[:TITULO_LE], pensar=False)
    except Exception:
        try:
            bruto = await _titulo_na_nuvem(conversa, linhas[:TITULO_LE])
        except Exception as e:  # noqa: BLE001 — sem título não atrapalha nada
            log.info('a Groq não deu título à conversa %s (%s)', conversa, e)
            bruto = None
        if bruto is None:
            log.info('título da conversa %s ficou pra próxima', conversa)
            return None
    titulo = _limpar_titulo(bruto)
    if not titulo:
        return None
    banco.guardar_titulo(conversa, titulo)
    return titulo


async def _titulo_na_nuvem(conversa: int, linhas: str) -> str | None:
    """Sem o Ollama (o servidor, ou um PC sem modelo local), a Groq dá o título, uma vez por conversa, com a regra do resumo pro
    privado. Medido em 01/01/2027: sem isto, na nuvem nenhuma conversa tinha nome."""
    from . import apis, memoria, psia
    if not memoria.na_nuvem() or not psia.le_conversa(conversa, 'groq', True, linhas):
        return None
    d = await apis.responder_json('groq', pessoa.nomear(INSTRUCAO_TITULO), linhas, {
        'type': 'object', 'properties': {'titulo': {'type': 'string'}}, 'required': ['titulo'], 'additionalProperties': False},
        qual=memoria.MODELO_NUVEM)
    return str(d.get('titulo') or '')


# O que vai de cada vez pro resumo na nuvem: o minuto da Groq grátis aguenta 8.000 tokens, com a resposta junto.
NUVEM_LETRAS, NUVEM_FALA = 14_000, 2_000


async def _na_nuvem(conversa: int, anterior: str | None, velhas: list[dict], eu: str) -> tuple[str, int] | None:
    """(o resumo, até que mensagem ele vai), sem o Ollama. A regra é a do aprendizado: com algo privado, só se ele liberou a
    Groq pra isso, e aqui a conversa inteira conta, porque o resumo de antes pode trazer o que era. Sem isto, num PC sem modelo
    local, da mensagem 31 em diante o Solis esquecia o começo da conversa."""
    from . import apis, memoria, psia
    if not memoria.na_nuvem() or not psia.le_conversa(conversa, 'groq', True, ' '.join([anterior or '', *(m['texto'] for m in velhas)])):
        return None
    linhas, ate = [], 0
    for m in velhas:
        linha = f'{eu if m["papel"] == "pessoa" else "Solis"}: {m["texto"][:NUVEM_FALA]}'
        if linhas and sum(map(len, linhas)) + len(linha) > NUVEM_LETRAS:
            break  # o resto entra no próximo
        linhas.append(linha)
        ate = m['id']
    d = await apis.responder_json('groq', pessoa.nomear(INSTRUCAO), f'Resumo anterior:\n{anterior or "(nenhum)"}\n\nMensagens a incluir:\n'
                                  + '\n'.join(linhas), ESQUEMA, qual=memoria.MODELO_NUVEM)
    return str(d.get('resumo') or '').strip(), ate


ESQUEMA = {'type': 'object', 'properties': {'resumo': {'type': 'string'}}, 'required': ['resumo'], 'additionalProperties': False}


@consumo.funcao('resumo')
async def resumir(modelo: str, conversa: int) -> bool:
    """Junta ao resumo as mensagens que saíram da janela, se já forem um lote;
    devolve se resumiu. Nunca levanta: roda depois da resposta, sem ninguém pra
    receber o erro."""
    texto, ate = banco.resumo(conversa)
    depois = banco.mensagens(conversa, depois_de=ate)
    if len(depois) <= JANELA + LOTE:
        return False
    velhas = depois[:-JANELA]
    eu = pessoa.rotulo()
    linhas = '\n'.join(f'{eu if m["papel"] == "pessoa" else "Solis"}: {m["texto"]}' for m in velhas)
    pedido = f'Resumo anterior:\n{texto or "(nenhum)"}\n\nMensagens a incluir:\n{linhas}'
    try:
        # Sem raciocínio, como o título: medido no qwen3:8b com 6 fatos-chave
        # numa conversa de 34 mensagens, os dois jeitos guardaram os 6, mas
        # pensando levou 20,5 s e sem pensar 2,4 s (08/11/2026).
        try:
            novo, ate = (await ollama.responder_texto(modelo, pessoa.nomear(INSTRUCAO), pedido, pensar=False)).strip(), velhas[-1]['id']
        except (ollama.OllamaIndisponivel, ollama.ModeloInexistente):
            if not (feito := await _na_nuvem(conversa, texto, velhas, eu)):
                raise
            novo, ate = feito
    except Exception:
        log.exception('resumo da conversa %s falhou', conversa)
        return False
    if novo:
        banco.guardar_resumo(conversa, novo, ate)
    return bool(novo)
