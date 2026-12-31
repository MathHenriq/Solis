"""Busca por palavras: a reserva da busca por significado (busca.py) quando o modelo de embeddings não está lá.

Num PC sem o Ollama, os documentos do Conhecimento, as conversas antigas e as memórias mais velhas sumiam sem aviso: ele soltava um
livro, perguntava, e a resposta vinha como se nada tivesse sido lido (31/12/2026). Isto roda em qualquer PC, sem baixar nada e sem
internet. Liga menos coisas que o significado ("carro" não acha "automóvel"); acha bem quem usa as palavras do texto.

Cada texto vale pelas palavras da pergunta que tem (BM25: palavra rara pesa mais, texto comprido pesa menos). "Vendi" e "vendas" se
acham pelo começo, valendo menos que a palavra igual. O piso é a parte da pergunta que o texto cobre: uma palavra comum sozinha não
traz trecho nenhum.
"""
import math
import re
import unicodedata
from collections import Counter

COMECO = 5          # letras do começo da palavra que ligam "contrato" e "contratos"
PESO_COMECO = 0.6
K, B = 1.2, 0.5
# Medido com design/medir-busca.py (31/12/2026), em 589 trechos dos documentos do projeto: 21 de 24 respostas achadas, e 5 de 20 perguntas
# sem relação nenhuma trouxeram algum trecho à toa. PROVISÓRIO: conferir com os arquivos e as conversas dele.
PISO = 0.51

# O que não diz sobre o que é a pergunta.
VAZIAS = frozenset('''
a ao aos as à às e é o os ou um uma uns umas de do da dos das no na nos nas num numa em por pelo pela pelos pelas pra pro pras pros para com sem sob sobre
que quem qual quais quando quanto quantos quanta quantas onde como porque porquê porque se sim não nem mas mais menos muito muita muitos muitas pouco já ainda
eu tu ele ela eles elas nós você vocês me te lhe meu minha meus minhas teu tua seu sua seus suas nosso nossa dele dela isso isto aquilo esse essa esses essas
este esta estes estas aquele aquela ali aqui lá aí ser são foi era sou está estão estou estava tem têm tenho tinha ter há vai vou vão ir faz fazer faço fez feito
pode posso poder dá dar deu quero quer queria preciso precisa devo deve acho acha sei sabe diz disse dizer fala falar falou falei conta contar lembra lembro
então também só até depois antes agora hoje ontem amanhã coisa coisas algo alguma algum tudo todo toda todos todas outro outra cada mesmo mesma tipo jeito bem mal legal
solis oi olá bom boa dia noite tarde obrigado obrigada favor ok beleza certo qualquer funciona usar uso usa ver vê
'''.split())


def _sem_acento(t: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if not unicodedata.combining(c))


_VAZIAS = frozenset(_sem_acento(p) for p in VAZIAS)


def termos(texto: str) -> list[str]:
    # Sem o "s" do plural: "notas" e "nota" são curtas demais pra se acharem pelo começo.
    return [p[:-1] if len(p) > 3 and p[-1] == 's' and p[-2] != 's' else p for p in re.findall(r'\w+', _sem_acento(texto))
            if p not in _VAZIAS and (len(p) > 2 or p.isdigit())]


def _conta(texto: str) -> tuple[Counter, Counter, int]:
    t = termos(texto)
    return Counter(t), Counter(p[:COMECO] for p in t if len(p) >= COMECO), len(t)


def procurar(pergunta: str, textos: dict, quantos: int, piso: float = PISO, contas: dict | None = None) -> list[tuple[object, float]]:
    """[(a chave do texto, quanto da pergunta ele cobre)], do melhor pro pior. `contas`: o que já se contou de cada texto, pra
    a próxima pergunta não contar tudo de novo."""
    quer = list(dict.fromkeys(termos(pergunta)))
    if not quer or not textos:
        return []
    contas = {} if contas is None else contas
    for k, t in textos.items():
        if k not in contas:
            contas[k] = _conta(t)
    n = len(textos)
    media = sum(contas[k][2] for k in textos) / n or 1
    achou = {q: {} for q in quer}  # a palavra → {o texto: quantas vezes, com o começo valendo menos}
    for k in textos:
        iguais, comecos, _ = contas[k]
        for q in quer:
            vezes = iguais.get(q, 0)
            parecidas = comecos.get(q[:COMECO], 0) - vezes if len(q) >= COMECO else 0
            if vezes or parecidas > 0:
                achou[q][k] = (vezes + PESO_COMECO * max(0, parecidas), 1.0 if vezes else PESO_COMECO)
    raro = {q: math.log(1 + (n - len(a) + 0.5) / (len(a) + 0.5)) for q, a in achou.items()}
    # A palavra que ninguém guardado tem pesa como a mais rara das que têm, e não mais: num acervo pequeno, "faltava" sozinha
    # valia mais que "nota fiscal" inteiro, e nada passava do piso.
    teto = max((raro[q] for q, a in achou.items() if a), default=0)
    raro = {q: min(v, teto) for q, v in raro.items()}
    total = sum(raro.values()) or 1
    pontos, cobre = Counter(), Counter()
    for q, a in achou.items():
        for k, (vezes, vale) in a.items():
            pontos[k] += raro[q] * vezes * (K + 1) / (vezes + K * (1 - B + B * contas[k][2] / media))
            cobre[k] += raro[q] * vale / total
    bons = [k for k in pontos if cobre[k] >= piso]
    return [(k, cobre[k]) for k in sorted(bons, key=lambda k: -pontos[k])[:quantos]]
