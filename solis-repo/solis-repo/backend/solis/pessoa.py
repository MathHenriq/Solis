"""Quem usa este Solis: o nome dito na primeira abertura (27/12/2026).

O Solis vai ser vendido, e o nome do Matheus estava fixo em ~120 textos. Agora:
- o que vai pro modelo com o contexto junto (ollama.contexto) diz "o usuário",
  igual pra todo mundo, e o nome vem uma vez só, no contexto;
- o que vai sem o contexto e precisa do nome (a extração de memórias, o resumo,
  o título, a ata, em que os outros o chamam pelo nome) passa por `nomear`.

O nome fica no banco (ajuste 'pessoa'), como os outros ajustes. Um teste
(test_pessoa.py) não deixa um nome fixo voltar pro código.
"""
import re

from . import banco

NOME_MAX = 40
SEM_NOME = 'Usuário'


def nome() -> str | None:
    """Como a pessoa quer ser chamada, ou None se ela ainda não disse."""
    return (banco.ajuste('pessoa') or {}).get('nome')


def rotulo() -> str:
    """Quem fala, num histórico: 'Ana: ...'."""
    return nome() or SEM_NOME


def limpar(texto: str) -> str:
    """O nome numa linha só, sem espaço sobrando nem caractere de controle: ele
    entra nos pedidos aos modelos, e não pode virar outra linha de instrução."""
    texto = ''.join(ch if ch.isprintable() else ' ' for ch in texto)
    return ' '.join(texto.split())


def guardar(novo: str) -> str:
    """Guarda o nome e devolve como ficou. ValueError se vazio ou comprido demais."""
    novo = limpar(novo)
    if not novo or len(novo) > NOME_MAX:
        raise ValueError('nome')
    atual = banco.ajuste('pessoa') or {}
    # O artigo ("o Matheus") só vale pro nome com que foi guardado: ninguém
    # adivinha o gênero de um nome novo.
    banco.guardar_ajuste('pessoa', {'nome': novo, **({'artigo': atual['artigo']}
                                                    if atual.get('artigo') and atual.get('nome') == novo else {})})
    return novo


def primeira_abertura() -> bool:
    """Se a tela da primeira abertura ainda tem que aparecer. Não basta ter o
    nome: quem fechou o app antes de ligar um cérebro volta pra ela."""
    return not banco.ajuste('primeira_abertura_feita')


def terminar_abertura() -> None:
    banco.guardar_ajuste('primeira_abertura_feita', True)


_SEM_ARTIGO = {'o': '', 'do': 'de ', 'no': 'em ', 'ao': 'a ', 'pro': 'pra ', 'pelo': 'por '}
_USUARIO = re.compile(r'\b(?:(o|do|no|ao|pro|pelo)( próprio)? )?(usuário)\b', re.IGNORECASE)


def nomear(texto: str) -> str:
    """Põe o nome no lugar de "o usuário". Sem artigo guardado, a frase sai sem
    ele ("as tarefas de Ana"), que serve pra qualquer nome. Sem nome, o texto
    fica como está. Só pra texto do Solis: nunca passar aqui o que a pessoa disse."""
    guardado = banco.ajuste('pessoa') or {}
    quem = guardado.get('nome')
    if not quem:
        return texto

    def trocar(m: re.Match) -> str:
        artigo, proprio, palavra = m.groups()
        como = quem.upper() if palavra.isupper() else quem
        if artigo is None:
            return como
        if guardado.get('artigo'):
            return f'{artigo}{proprio or ""} {como}'
        return _SEM_ARTIGO[artigo.lower()] + como
    return _USUARIO.sub(trocar, texto)
