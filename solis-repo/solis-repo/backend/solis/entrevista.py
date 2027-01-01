"""A entrevista antes de construir (docs/IDEIAS.md, "Funções para quem cria"; 28/12/2026):
algumas perguntas viram a especificação antes de qualquer código.

É um modo da conversa, como o "planeja antes". A diferença: o plano diz *como* fazer; a
entrevista descobre *o que* fazer. Enquanto ela dura, o Solis recusa em código o que escreve
ou roda (aprovacoes.py): a promessa não depende da IA obedecer. Acaba quando ele aprova a
especificação, que vira o plano do caderno do projeto.
"""
from __future__ import annotations

import re

from . import banco, caderno

MODO = 'entrevistar'
ESPEC_MAX = caderno.PLANO_MAX
RECUSA = ('A conversa está na entrevista: nada é escrito nem roda ainda. Faça as perguntas que faltam e mostre a especificação com '
          'mcp__solis__aprovar_especificacao; aprovada, você constrói.')
NOTA = (
    '\n\n[Modo entrevista: antes de construir, descubra o que ele quer. Não escreva código nem arquivo ainda.\n'
    '1. Leia o que já existe no projeto, se houver: não pergunte o que dá pra ver.\n'
    '2. Pergunte só o que muda o resultado, no máximo 5 perguntas numeradas numa mensagem, cada uma com 2 ou 3 opções e a que você '
    'recomenda, com o porquê em uma frase. Se ele responder "você decide", use a recomendada. No máximo duas rodadas.\n'
    '3. Com as respostas, chame mcp__solis__aprovar_especificacao com: o objetivo em uma frase; o que entra; o que fica de fora; as '
    'telas ou partes; os dados e onde ficam; quanto custa manter; e como saber que ficou pronto (o que testar).\n'
    '4. Aprovada, construa seguindo a especificação. Recusada, pergunte o que mudar.]')
RESPONDIDA = (
    '\n\n[Modo entrevista: você já perguntou, e a mensagem dele responde. Não repita pergunta. Chame agora '
    'mcp__solis__aprovar_especificacao com: o objetivo em uma frase; o que entra; o que fica de fora; as telas ou partes; os dados e onde '
    'ficam; quanto custa manter; e como saber que ficou pronto (o que testar). O que ele não respondeu, decida pela opção que você recomendou '
    'e diga na especificação que foi você. Só pergunte de novo se a resposta dele mudou o que é pra construir. Não escreva código nem arquivo '
    'antes de ele aprovar.]')
DESCRICAO = ('Mostra ao usuário a especificação do que vai ser construído, pra ele aprovar. Use no fim da entrevista, quando já souber o que '
             'ele quer. Aprovada, a construção pode começar.')
PARAMETROS = {'type': 'object', 'required': ['especificacao'], 'properties': {'especificacao': {
    'type': 'string', 'description': 'A especificação inteira, em markdown curto.'}}}


def ligada(conversa: int | None) -> bool:
    return conversa is not None and banco.projeto_da_conversa(conversa)['modo'] == MODO


def ja_perguntou(conversa: int) -> bool:
    """A última resposta já trouxe as perguntas numeradas."""
    ultima = next((m['texto'] for m in reversed(banco.mensagens(conversa)) if m['papel'] == 'solis'), '')
    return ultima.count('?') >= 2 and bool(re.search(r'(?m)^\W*1[.)]', ultima))


def nota(conversa: int) -> str:
    """Em 01/01/2027 a Groq respondeu às respostas dele com as mesmas perguntas: depois da primeira rodada, o pedido é outro."""
    return '' if not ligada(conversa) else RESPONDIDA if ja_perguntou(conversa) else NOTA


async def aprovar(args: dict, ctx) -> str:
    """Só roda depois do cartão (aprovacoes.SOLIS_PEDEM): chegar aqui é ele ter aprovado."""
    texto = str(args.get('especificacao') or '').strip()
    if not texto:
        return 'Faltou a especificação.'
    if not ligada(ctx.conversa):
        return 'Esta conversa não está na entrevista.'
    banco.guardar_modo(ctx.conversa, 'pedir')
    ctx.marcar('modo', modo='pedir')
    pasta = banco.projeto_da_conversa(ctx.conversa)['pasta']
    guardada = ''
    if pasta and not banco.tem_privada(ctx.conversa):
        banco.guardar_caderno_do_projeto(caderno.chave(pasta), plano=texto[:ESPEC_MAX])
        guardada = ' Ela já é o plano no caderno do projeto.'
    return f'O usuário aprovou a especificação.{guardada} Agora construa, seguindo o que está nela.'
