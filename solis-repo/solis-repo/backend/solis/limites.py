"""O que cada agente pode (01/01/2027): fazer de tudo, como sempre foi, ou só olhar e contar.

Quem só olha lê arquivo, página, memória e agenda, e não muda nada: não escreve, não roda comando, não clica, não manda mensagem, não
anota. Não há cartão pra ele: a recusa volta pro cérebro, que termina contando o que achou. Vale com qualquer cérebro, pelos dois
portões por onde toda ferramenta passa (aprovacoes.decidir e o hook do Claude, em agente.py); o Codex já roda fechado pra leitura.

A lista é do que PODE. Uma ferramenta nova nasce de fora, até alguém dizer que ela só olha.
"""
from __future__ import annotations

from . import aprovacoes, banco, navegador, pc

_DO_SOLIS = {
    'hora', 'datas', 'gastos', 'ver_agenda', 'ver_tarefas', 'ata_da_reuniao', 'buscar_memoria', 'sites_vigiados', 'novidades_da_semana', 'cotacao', 'clima', 'jogos',
    'olhar_camera', 'olhar_tela', 'tela_ver', 'tela_ler', 'conferir_projeto', 'ver_automacoes', 'ver_entregas', 'por_que_da_entrega', 'ver_planos', 'ver_trabalhos', 'consultar_fontes',
    'ver_provas', 'ver_ligacoes', 'resumo_do_dia', 'ver_treino', 'raio_x', 'mais_ferramentas', *pc.FUNCOES,
}
SOLIS = 'mcp__solis__'
TEXTO = ('Você só olha: o usuário deixou este agente sem poder mudar nada (nem escrever arquivo, rodar comando, clicar, mandar mensagem ou anotar). Não procure '
         'outro caminho. Termine com o que você achou, e diga o que seria preciso fazer.')


def so_olha(conversa: int | None) -> bool:
    vez = banco.vez_da_conversa(conversa) if conversa is not None else None
    a = banco.agente(vez['agente']) if vez else None
    return bool(a and a['so_olha'])


def olha(nome: str, so_le: bool = False) -> bool:
    """A ferramenta só lê? `so_le`: o próprio conector diz que sim."""
    if nome.startswith(SOLIS):
        return nome.removeprefix(SOLIS) in _DO_SOLIS
    return so_le or nome in aprovacoes.LIVRES or nome in aprovacoes.LEITURA or nome in ('BashOutput', 'ListMcpResourcesTool', 'ReadMcpResourceTool') \
        or navegador.acao(nome) in navegador.LIVRES


def recusa(nome: str, conversa: int | None, so_le: bool = False) -> str | None:
    return TEXTO if not olha(nome, so_le) and so_olha(conversa) else None
