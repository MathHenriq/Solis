"""A memória do Solis aberta pro Claude Code e o Codex, pelo MCP.

Com isto, quando o Matheus usa o Claude Code ou o Codex direto no terminal —
fora do Solis — eles ainda consultam o que o Solis sabe sobre ele, e podem
guardar coisas nele. A memória fica num lugar só: no Solis.

Processo próprio, pela entrada e saída padrão (é assim que os dois CLIs sobem
um servidor MCP). Lê o mesmo `solis.db` que o servidor do Solis, direto do
arquivo: funciona mesmo com o servidor do Solis desligado.

Nada privado sai por aqui. Memória privada e mensagem privada não aparecem em
nenhuma ferramenta — quem está do outro lado é um modelo de nuvem.

    python -m solis.servidor_mcp        # quem roda é o CLI, não o Matheus

Como registrar: ver backend/README.md, seção "Servidor MCP".
"""
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from . import banco, busca, memoria, ollama, psia

servidor = MCPServer(
    name='solis',
    instructions=(
        'Memória pessoal do usuário, guardada pelo Solis, o assistente dele. Antes de '
        'trabalhar em algo que dependa de quem ele é, do que ele faz ou do que já foi '
        'decidido, consulte aqui. Quando ele disser algo duradouro sobre si, ou pedir '
        'pra lembrar, guarde aqui.'
    ),
)

PERFIL_MAX = 60
# As que só leem dizem isso: o Claude do Solis e o GPT (Codex) usam sem pedir
# aprovação (servidores_mcp.py); guardar continua pedindo.
SO_LE = ToolAnnotations(read_only_hint=True, destructive_hint=False)


@servidor.tool(annotations=SO_LE)
async def memorias_do_usuario() -> list[dict]:
    """O que o Solis sabe sobre o usuário: trabalho, estudos, preferências,
    projetos e decisões. As mais recentes primeiro."""
    return [_publica(m) for m in banco.memorias() if not m['privada']][:PERFIL_MAX]


@servidor.tool(annotations=SO_LE)
async def buscar_na_memoria(assunto: str, quantas: int = 10) -> dict:
    """Memórias, trechos de conversas antigas e trechos dos arquivos que o
    usuário deu pro Solis ler (com o nome e a página), ligados a um assunto, por
    significado (não precisa ser a palavra exata)."""
    quantas = max(1, min(quantas, 30))
    parecidas = await busca.memorias_parecidas(assunto, quantas * 2)
    # Conversa 0 não existe: nenhuma fica de fora por estar "aberta".
    _, trechos = await busca.contexto(assunto, 0)
    return {
        'memorias': [_publica(m) for m in parecidas if not m['privada']][:quantas],
        'trechos': [
            {'data': t['criada'][:10], 'quem': ollama.autor(t), 'texto': t['texto']}
            for t in trechos
            if not t['privada'] and not t.get('arquivo')
        ],
        # Dos arquivos do Conhecimento, com o nome e a página pra citar.
        'arquivos': [
            {'arquivo': t['nome'], 'pagina': t['pagina'], 'url': t.get('url'), 'texto': t['texto']}
            for t in trechos
            if not t['privada'] and t.get('arquivo')
        ],
    }


@servidor.tool()
async def guardar_memoria(texto: str, tema: str) -> str:
    """Guarda um fato duradouro sobre o usuário. `texto`: uma frase curta em
    terceira pessoa ("Trabalha na Syngenta."). `tema`: uma palavra ou duas que
    agrupem ("Trabalho")."""
    texto, tema = texto.strip(), tema.strip() or 'Geral'
    if not texto:
        return 'Nada guardado: texto vazio.'
    banco.adicionar_memoria(texto, tema, pedido=True, conversa=None, privada=memoria.eh_privado(texto), intima=not memoria.eh_privado(texto) and psia.intimo(texto))
    # Best effort: sem o Ollama, o vetor fica pendente e entra na próxima vez.
    await busca.indexar_pendentes()
    return f'Guardado no Solis: {texto}'


def _publica(m: dict) -> dict:
    return {'texto': m['texto'], 'tema': m['tema'], 'desde': m['criada'][:10]}


if __name__ == '__main__':
    servidor.run('stdio')
