"""Aprender com as correções dele (docs/AGENTES.md, 2.2; 28/12/2026): "mais curto", "cadê a
fonte?", "da próxima vez mostra o código primeiro". O que se aprende vira uma lista curta de
preferências, que vai como nota em toda resposta, de qualquer cérebro, e aparece em
Configurações → Cérebros, onde ele apaga o que não quiser.

Em código, sem modelo, porque a diferença que importa é uma regra:
- **o que é pra sempre** ("da próxima vez", "sempre", "de agora em diante", "prefiro que
  você") vale na hora;
- **o que é daquela resposta** ("mais curto") a resposta seguinte já resolve. Só vira
  preferência quando ele pede a mesma coisa em REPETE conversas diferentes: um pedido é
  sobre um texto, dois são sobre o jeito dele.
"""
from __future__ import annotations

import datetime as dt
import re
import unicodedata

from . import banco

REPETE = 2          # em quantas conversas a mesma correção precisa aparecer
VALE_DIAS = 60      # uma correção sozinha, mais velha que isto, não conta
MAXIMO = 8          # as mais novas; cada uma pesa em todo pedido
FRASE_MAX = 200

# tipo → (como ele pede, o que vira na nota, o tipo contrário). O texto chega sem acento.
TIPOS = {
    'curto': (r'(mais|bem) (curt[oa]|diret[oa]|objetiv[oa]|resumid[oa]|enxut[oa])|menos texto|(muito|tao) (long[oa]|grande|texto)'
              r'|(sem|menos) enrola\w*|encurta|resume (isso|mais)',
              'Respostas curtas e diretas, começando pela resposta.', 'detalhe'),
    'detalhe': (r'mais (detalh\w+|complet[oa]|profund[oa])|com mais detalhes?|aprofund\w+|(muito|tao) (ras[oa]|superficial|curt[oa])',
                'Respostas detalhadas, com o raciocínio.', 'curto'),
    'simples': (r'mais (simples|facil de entender)|linguagem simples|menos tecnic[oa]|sem (jargao|termos? tecnicos?)|traduz (isso )?pra portugues claro',
                'Linguagem simples; termo técnico só com a explicação do lado.', None),
    'fonte': (r'(cade|qual|quais|faltou|faltam|com|coloca|poe) (e |sao )?(as? )?(fontes?|evidencias?)|de onde (voce |vc )?tirou|tem (fonte|prova) disso',
              'Afirmação importante vem com a fonte ou a evidência.', None),
    'exemplo': (r'(da|de|me da|com|faltou|coloca) (um |uns |mais )?exemplos?', 'Um exemplo concreto junto da explicação.', None),
    'corrido': (r'sem (listas?|topicos?|bullets?)|em texto corrido', 'Texto corrido, sem listas.', 'topicos'),
    'topicos': (r'(em|com|numa|faz|faz uma|poe numa) (topicos|lista|tabela)', 'Em tópicos ou tabela quando houver vários itens.', 'corrido'),
    'elogio': (r'(sem|para com|pare com|chega de) (os? |as? )?(elogios?|bajulac\w+)|(para|pare|nao precisa) (de )?(me )?(elogiar|bajular)|puxa.?saco',
               'Sem elogios nem bajulação.', None),
    'emoji': (r'(sem|tira os?|para (de usar|com)( os)?|nao (use|usa)) emojis?', 'Sem emojis.', None),
}
_TIPOS = {k: re.compile(rf'\b(?:{v[0]})\b') for k, v in TIPOS.items()}

# Só frases sobre o jeito de o SOLIS responder: "a partir de agora vou treinar cedo" é
# um fato dele, e quem cuida é a memória.
_VERBOS = (r'(responda|responde|escreva|escreve|fale|fala|use|usa|mostre|mostra|explique|explica|traga|traz|diga|diz|cite|cita'
           r'|comece|comeca|coloque|coloca|ponha|poe|evite|evita|de|da|seja|avise|avisa|pergunte|pergunta)')
_SEMPRE = re.compile(
    rf'^(?:solis )?(?:(?:da|na) proxima(?: vez)?|de agora em diante|a partir de agora|daqui pra frente)\b.*\b(?:voce|vc|me|{_VERBOS})\b'
    rf'|^(?:solis )?(?:sempre|nunca) (?:me |que (?:voce|vc|eu) )?(?:{_VERBOS}|responder|escrever|for|pedir)\b'
    r'|^(?:solis )?(?:eu )?(?:nao quero|prefiro|quero) que (?:voce|vc) (?:sempre |nunca |nao |me )*'
    rf'(?:{_VERBOS})\b'
    r'|^(?:solis )?quando (?:voce |vc )?(?:for )?(?:me )?(?:responder|escrever|explicar)\b')


def _simples(t: str) -> str:
    t = unicodedata.normalize('NFKD', t.lower()).encode('ascii', 'ignore').decode()
    return ' '.join(re.sub(r'[^\w\s]', ' ', t).split())


def _frases(texto: str) -> list[str]:
    return [f.strip() for f in re.split(r'(?<=[.!?;])\s+|\n+', texto) if f.strip()]


# "me explica com exemplos como..." é o pedido, não uma correção: a correção de uma vez é
# curta e vem depois de uma resposta.
CORRECAO_MAX = 12  # palavras


def do_texto(texto: str, depois_de_resposta: bool) -> tuple[list[str], list[str]]:
    """(o que é pra sempre, os tipos corrigidos só desta vez)."""
    sempre, vez = [], []
    for frase in _frases(texto):
        s = _simples(frase)
        if _SEMPRE.search(s) and not frase.endswith('?'):
            tipo = next((k for k, r in _TIPOS.items() if r.search(s)), None)
            sempre.append(tipo or frase[:FRASE_MAX].rstrip('. '))
        elif depois_de_resposta and len(s.split()) <= CORRECAO_MAX:
            vez += [k for k, r in _TIPOS.items() if r.search(s) and k not in vez]
    # "sem lista, em topicos não": o primeiro que ele disse; os contrários não ficam juntos.
    vez = [k for n, k in enumerate(vez) if TIPOS[k][2] not in vez[:n]]
    return sempre, vez


def texto_de(chave: str) -> str:
    return TIPOS[chave][1] if chave in TIPOS else chave


def listar() -> list[dict]:
    return list(banco.ajuste('jeito') or [])


def _guardar(chave: str, por_que: str, agora: dt.datetime) -> str | None:
    itens = listar()
    if any(_simples(i['chave']) == _simples(chave) for i in itens):
        return None
    contrario = TIPOS[chave][2] if chave in TIPOS else None
    itens = [i for i in itens if i['chave'] != contrario]
    novo = {'id': max([i['id'] for i in itens], default=0) + 1, 'chave': chave, 'texto': texto_de(chave), 'por_que': por_que,
            'quando': agora.isoformat(timespec='minutes')}
    banco.guardar_ajuste('jeito', (itens + [novo])[-MAXIMO:])
    return novo['texto']


def aprender(texto: str, conversa: int, depois_de_resposta: bool, agora: dt.datetime | None = None) -> list[str]:
    """Lê uma mensagem dele; devolve o que passou a valer (a tela mostra)."""
    agora = agora or dt.datetime.now()
    sempre, vez = do_texto(texto, depois_de_resposta)
    novos = [t for f in sempre if (t := _guardar(f, 'Você pediu', agora))]
    if vez:
        corte = (agora - dt.timedelta(days=VALE_DIAS)).isoformat(timespec='minutes')
        vistas = [v for v in banco.ajuste('jeito_vezes') or [] if v['quando'] >= corte]
        for tipo in vez:
            if not any(v['tipo'] == tipo and v['conversa'] == conversa for v in vistas):
                vistas.append({'tipo': tipo, 'conversa': conversa, 'quando': agora.isoformat(timespec='minutes')})
            quantas = sum(v['tipo'] == tipo for v in vistas)
            if quantas >= REPETE and (t := _guardar(tipo, f'Você corrigiu isso em {quantas} conversas', agora)):
                novos.append(t)
        banco.guardar_ajuste('jeito_vezes', vistas)
    return novos


def apagar(id_: int) -> bool:
    """Apagar também zera as vezes contadas: senão, a próxima correção a traria de volta."""
    itens = listar()
    alvo = next((i for i in itens if i['id'] == id_), None)
    if alvo is None:
        return False
    banco.guardar_ajuste('jeito', [i for i in itens if i['id'] != id_])
    banco.guardar_ajuste('jeito_vezes', [v for v in banco.ajuste('jeito_vezes') or [] if v['tipo'] != alvo['chave']])
    return True


def nota() -> str:
    itens = listar()
    if not itens:
        return ''
    return ('\n\n[Como o usuário prefere as respostas, aprendido das correções dele (o pedido desta mensagem vale mais): '
            + ' '.join(i['texto'].rstrip('.') + '.' for i in itens) + ']')
