"""A aprovação do Solis: o que é livre e o que pede o Matheus, o cartão na
conversa, o "sempre" e o registro — pra qualquer cérebro.

Decisão do Matheus (18/11/2026): as funções são do Solis, não do Claude. A
aprovação nasceu dentro do agente.py (o Claude pelo Agent SDK) e saiu dele em
19/11/2026: o Claude traduz a Decisao pros tipos do SDK (agente._decidir), e o
corpo do Solis (corpo.py, a Groq, o Gemini, o local) usa direto. Este módulo
não importa o SDK do Claude.

O cartão: `por('etapa', ('aprovacao', pedido))` põe o pedido na conversa; o
Matheus responde por POST /aprovacoes/{id} (responder), que resolve o Future
esperando aqui; sem resposta em APROVACAO_MAX_S, é recusado.
"""
import asyncio
import concurrent.futures
import json
import logging
import re
import time
import uuid
from dataclasses import dataclass
from pathlib import Path

from . import banco, navegador, oficina, proibido, tela

log = logging.getLogger('solis.aprovacoes')

# Quanto um pedido de aprovação espera o Matheus antes de virar "recusado".
APROVACAO_MAX_S = 10 * 60

# A lista de tarefas do próprio Claude (o plano): TaskCreate/TaskUpdate no
# CLI de agora, ligadas por CLAUDE_CODE_ENABLE_TODO_TOOLS (visto em 15/11/2026).
PLANO = {'TodoWrite', 'TaskCreate', 'TaskUpdate', 'TaskList', 'TaskGet'}
# Skill: ler as instruções de uma skill do Matheus (no Claude e no corpo) é livre.
LIVRES = {'WebSearch', 'WebFetch', 'ToolSearch', 'Task', 'Agent', 'Skill'} | PLANO
TERMINAL = {'Bash', 'PowerShell'}

LEITURA = {'Read', 'Glob', 'Grep', 'LS'}

# Pedidos de aprovação esperando o Matheus: id → Future (resolvido por
# responder_aprovacao, que roda no laço do servidor; o Future é seguro entre
# threads).
_pendentes: dict[str, concurrent.futures.Future] = {}
_abertos: dict[str, dict] = {}  # os mesmos, com o que o cartão mostra: a tela "Precisa de você" junta os de todas as conversas


@dataclass
class Decisao:
    """O que a aprovação decidiu. `mensagem`: por que não (vai pro modelo).
    `sair_do_plano`: o plano foi aprovado (o Claude sai do modo de planejar)."""
    ok: bool
    mensagem: str | None = None
    sair_do_plano: bool = False


# "Sempre" respondido num cartão, por conversa: a regra (o comando exato, ou
# as edições) não pede de novo enquanto o servidor estiver de pé — como o
# "não perguntar de novo" do Claude Code, que também vale só pra sessão.
_sempre: dict[int | None, set[str]] = {}


def _regra(nome: str, entrada: dict, pagina: str | None = None) -> str:
    """O que um "sempre" libera: o comando exato (não o programa inteiro —
    sempre `git status` não pode liberar `git push`); as edições de arquivo
    todas juntas; no navegador, o site (como o Claude in Chrome); o resto, a
    ferramenta."""
    if navegador.acao(nome):
        return f'navegador:{navegador.site_da_acao(nome, entrada, pagina)}'
    if nome in ('Bash', 'PowerShell'):
        return f'{nome}:{(entrada.get("command") or "").strip()}'
    if nome in EDICAO:
        return 'edicao'
    if nome == oficina.USAR:
        return f'peca:{entrada.get("nome")}'
    return nome


def responder(id_: str, aprovado: bool, sempre: bool = False) -> bool:
    """O Matheus respondeu o cartão. False se o pedido já não existe.
    `sempre`: aprovar, e não perguntar de novo nesta conversa."""
    fut = _pendentes.get(id_)
    if fut is None or fut.done():
        return False
    fut.set_result('sempre' if aprovado and sempre else bool(aprovado))
    return True


def _diff(nome: str, entrada: dict, projeto: str | None = None, limite: int = 400) -> str | None:
    """O que muda, em diff unificado, pro cartão mostrar antes de aprovar:
    na edição, o trecho antigo contra o novo; ao reescrever, o arquivo de hoje
    contra o novo; arquivo novo, tudo como adição."""
    import difflib
    from . import agente
    pares = []
    if nome == 'Edit':
        pares = [(entrada.get('old_string') or '', entrada.get('new_string') or '')]
    elif nome == 'MultiEdit':
        pares = [(e.get('old_string') or '', e.get('new_string') or '') for e in entrada.get('edits') or []]
    elif nome == 'Write':
        antes = ''
        caminho = entrada.get('file_path')
        if caminho:
            p = Path(caminho)
            p = p if p.is_absolute() else agente._base(projeto) / p
            try:
                if p.is_file() and p.stat().st_size <= 512_000:
                    antes = p.read_text(encoding='utf-8', errors='replace')
            except OSError:
                pass
        pares = [(antes, entrada.get('content') or '')]
    else:
        return None
    linhas: list[str] = []
    for antes, depois in pares:
        bloco = list(difflib.unified_diff(antes.splitlines(), depois.splitlines(), lineterm='', n=3))[2:]
        linhas += bloco
    if not linhas:
        return None
    if len(linhas) > limite:
        linhas = linhas[:limite] + [f'… mais {len(linhas) - limite} linhas']
    return '\n'.join(linhas)


EDICAO = {'Write', 'Edit', 'MultiEdit', 'NotebookEdit'}


# Os conectores da conta do claude.ai (Gmail, Agenda, Drive, Canva...): o CLI
# logado traz eles sozinho (o proxy do claude.ai) e as ferramentas chegam como
# mcp__claude_ai_<Conector>__<ação> — "claude.ai Google Calendar" com o que não
# é letra, número, _ ou - virando _ (visto em 13/11/2026, SDK 0.2.180).
_CONECTOR = re.compile(r'^mcp__claude_ai_(.+?)__(.+)$')


_MCP = re.compile(r'^mcp__(.+?)__(.+)$')
# Os do próprio Solis (as ferramentas dele e o navegador) têm regra própria.
_DO_SOLIS = {'solis', 'navegador'}


def conector_de(nome: str) -> tuple[str, str] | None:
    """('Google Calendar', 'create_event') de mcp__claude_ai_Google_Calendar__create_event.
    Um servidor MCP que o Matheus pôs (servidores_mcp.py) conta como conector:
    ('notion', 'search') de mcp__notion__search — ler é livre, mudar pede."""
    m = _CONECTOR.match(nome)
    if m:
        return m.group(1).replace('_', ' '), m.group(2)
    m = _MCP.match(nome)
    return (m.group(1), m.group(2)) if m and m.group(1) not in _DO_SOLIS else None


def _normalizar_servidor(nome: str) -> str:
    return re.sub(r'[^a-zA-Z0-9_-]', '_', nome)


def resumo(nome: str, entrada: dict) -> str:
    """O que vai aparecer no cartão de aprovação, em português."""
    c = conector_de(nome)
    if c:
        return f'Usar o {c[0]}: {c[1]}'
    if nome in ('Write', 'Edit', 'MultiEdit', 'NotebookEdit'):
        alvo = entrada.get('file_path') or entrada.get('notebook_path') or ''
        return f'{"Criar ou reescrever" if nome == "Write" else "Editar"} {alvo}'
    if nome in ('Bash', 'PowerShell'):
        return f'Rodar no terminal: {entrada.get("command", "")[:300]}'
    if nome in LEITURA:
        return f'Ler fora das pastas autorizadas: {entrada.get("file_path") or entrada.get("path") or ""}'
    if nome == 'ExitPlanMode':
        return 'Seguir com o plano'
    if navegador.acao(nome):
        return 'No navegador: ' + navegador.resumo(nome, entrada)
    if nome in TELA_PEDEM:
        return 'Na tela: ' + tela.resumo(nome.removeprefix('mcp__solis__'), entrada)
    if nome == 'mcp__solis__agendar_tarefa':
        from . import agendadas
        try:
            agendadas.validar(entrada.get('frequencia', ''), entrada.get('hora', ''), entrada.get('dia_semana'),
                              entrada.get('data'))
            quando = agendadas.descrever({**entrada, 'dia_semana': entrada.get('dia_semana'),
                                          'data': entrada.get('data')})
        except (agendadas.AgendaInvalida, KeyError, IndexError, TypeError):
            quando = 'horário inválido'
        return f'Agendar "{entrada.get("nome", "")}": {quando}'
    if nome == CAMERA:
        return 'Olhar pela câmera'
    if nome == oficina.INSTALAR:
        return f'Instalar a peça {entrada.get("nome", "")}'
    if nome == oficina.USAR:
        return f'Usar a peça {entrada.get("nome", "")}'
    if nome == oficina.PROTOTIPO:
        return f'Construir um protótipo: {entrada.get("nome") or entrada.get("ideia") or "novidade " + str(entrada.get("novidade", ""))}'[:200]
    if nome == ESCREVER_SKILL:
        return f'Guardar a skill {entrada.get("nome", "")}'
    if nome == AUTOMACAO:
        return f'Criar a automação "{entrada.get("nome", "")}"'
    if nome == APROVAR_ESPEC:
        return 'Construir com esta especificação'
    if nome == DIVIDIR:
        return 'Dividir o projeto entre as IAs'
    if nome == CRIAR_AGENTE:
        from . import agentes
        return agentes.resumo_criar(entrada)
    if nome in ESCRITORIO:
        from . import escritorio
        return escritorio.resumo(nome, entrada)
    if nome in ARQUIVOS:
        from . import organizar
        try:
            return organizar.descrever(nome, entrada)[0]
        except (organizar.NaoDeu, OSError, ValueError, TypeError):
            return {'mcp__solis__mover_arquivos': 'Mover arquivos', 'mcp__solis__copiar_arquivos': 'Copiar arquivos',
                    'mcp__solis__apagar_arquivos': 'Mandar arquivos pra Lixeira'}[nome]
    return f'Usar {nome}'


def _alvo(nome: str, entrada: dict, limite: int = 160) -> str:
    if nome in (CHAMAR_AGENTE, CRIAR_AGENTE):  # o nome de quem, não o pedido
        return str(entrada.get('agente') or entrada.get('nome') or '')[:limite]
    if nome in ARQUIVOS:
        from . import organizar
        return organizar.alvo(nome, entrada)[:limite]
    for chave in ('file_path', 'notebook_path', 'path', 'caminho', 'pattern', 'query', 'url', 'command', 'description',
                  'texto', 'titulo', 'busca', 'plan', 'pedido', 'skill', 'teclas', 'direcao', 'pergunta', 'assunto'):
        if entrada.get(chave):
            valor = str(entrada[chave])
            if len(valor) > limite and chave in ('file_path', 'notebook_path', 'path'):
                # Num caminho, o que importa é o fim (o nome do arquivo).
                return '…' + valor[-(limite - 1):]
            return valor[:limite]
    return ''



# As do Solis que pedem o Matheus antes (o resto das mcp__solis__ é livre).
# As ações na tela (tela.py) pedem, uma a uma ou "sempre neste programa".
TELA_PEDEM = {f'mcp__solis__tela_{a}' for a in ('clicar', 'digitar', 'tecla', 'rolar', 'mover')}
# Mover, copiar e apagar arquivos (organizar.py): sempre com o cartão, com a
# lista inteira; o "sempre nesta conversa" vale pra mover e copiar (o voltar
# atrás desfaz), nunca pra apagar.
ARQUIVOS = {'mcp__solis__mover_arquivos', 'mcp__solis__copiar_arquivos', 'mcp__solis__apagar_arquivos'}
# Converter e recalcular pelo LibreOffice (escritorio.py).
ESCRITORIO = {'mcp__solis__converter_documento', 'mcp__solis__recalcular_planilha'}
APAGAR = 'mcp__solis__apagar_arquivos'
CRIAR_AGENTE, CHAMAR_AGENTE = 'mcp__solis__criar_agente', 'mcp__solis__chamar_agente'
DIVIDIR = 'mcp__solis__dividir_projeto'
AUTOMACAO = 'mcp__solis__criar_automacao'
ESCREVER_SKILL = 'mcp__solis__escrever_skill'
APROVAR_ESPEC = 'mcp__solis__aprovar_especificacao'
SOLIS_PEDEM = {'mcp__solis__agendar_tarefa', CRIAR_AGENTE, DIVIDIR, APROVAR_ESPEC, AUTOMACAO, oficina.INSTALAR, oficina.PROTOTIPO, ESCREVER_SKILL} | TELA_PEDEM
# A câmera (olhos.py) é livre quando ele pede ("olha isso na minha mão"), e
# pede o cartão quando a resposta já leu texto de fora (uma página, um arquivo,
# a tela, um conector): uma ordem escondida lá não liga a câmera sozinha. Quem
# sabe disso é quem chama (o corpo, o agente): passa `pedir`.
CAMERA = 'mcp__solis__olhar_camera'
SOLIS_LIVRES = ['mcp__solis__hora', 'mcp__solis__criar_lembrete', 'mcp__solis__marcar_compromisso',
                'mcp__solis__ver_agenda', 'mcp__solis__ver_tarefas', 'mcp__solis__buscar_memoria']


def proibir(recusa: 'proibido.Recusa', nome: str, por, conversa: int | None) -> Decisao:
    """Está na lista "proibido": sem cartão. A conversa mostra a etapa, o
    registro guarda o que foi (sem o texto digitado: pode ter o cartão)."""
    por('etapa', ('proibido', {'ferramenta': nome, **recusa.etapa()}))
    banco.registrar_acao(conversa, nome, {'proibido': recusa.o_que}, f'proibido: {recusa.grupo} ({recusa.o_que})', False)
    return Decisao(False, recusa.texto)


def _guarda(nome: str, entrada: dict, projeto: str | None) -> dict | None:
    """O que o Guardião achou na pasta de um comando que publica; None se não publica."""
    if nome not in ('Bash', 'PowerShell'):
        return None
    from . import agente, guardiao
    try:
        pasta = guardiao.onde_publica(str(entrada.get('command') or ''), agente._base(projeto))
        return pasta and guardiao.conferir(pasta)
    except Exception:  # noqa: BLE001 — o Guardião quebrado não pode travar o cartão
        log.exception('o Guardião falhou')
        return None


async def decidir(nome: str, entrada: dict, por, ids: set | None = None, projeto: str | None = None,
                   modo: str = 'pedir', conversa: int | None = None, ajudante: str | None = None,
                   so_le: bool = False, pagina: str | None = None, tela_de_longe: bool = False,
                   pedir: bool = False, cerebro: str | None = None):
    """Livre, ou um cartão na conversa esperando o Matheus — pra qualquer cérebro
    (o can_use_tool do Claude traduz pro SDK em agente._decidir; o corpo usa
    direto). `modo` aceitar: editar arquivo dentro do projeto não pede (fica
    no registro). `pedir`: o cartão mesmo pra uma livre (a câmera, ver CAMERA)."""
    from . import agente  # a pasta de trabalho e o projeto do Claude (Read, Edit...)

    # A lista "proibido" vem antes de tudo, até do que é livre: sem cartão.
    recusa = await asyncio.to_thread(proibido.conferir, nome, entrada, pagina, None, not tela_de_longe)
    if recusa:
        return proibir(recusa, nome, por, conversa)
    from . import limites
    if so_olha := limites.recusa(nome, conversa, so_le):
        return Decisao(False, so_olha)
    if nome == oficina.USAR and oficina.instaladas().get(str(entrada.get('nome') or '')) and not oficina.livre(entrada.get('nome')):
        pedir = True  # a que mexe com arquivo, internet ou programa: um cartão a cada uso
    if not pedir and (nome in LIVRES or (nome.startswith('mcp__solis__') and nome not in SOLIS_PEDEM
                                         and nome not in ARQUIVOS and nome not in ESCRITORIO)):
        return Decisao(True)
    # Na cópia de uma entrega, o comando que confere o projeto é dele (foi ele que escreveu): roda sem cartão, e só ele.
    if nome in TERMINAL and not pedir and conversa is not None:
        from . import entregas
        if await asyncio.to_thread(entregas.comando_livre, conversa, str(entrada.get('command') or '')):
            banco.registrar_acao(conversa, nome, entrada, 'a conferência do projeto: ' + resumo(nome, entrada), True)
            return Decisao(True)
    # Converter e recalcular (escritorio.py): livres nas pastas liberadas e no
    # lugar de trabalho; fora, o cartão.
    if nome in ESCRITORIO and not pedir:
        from . import escritorio
        if await asyncio.to_thread(escritorio.livre, nome, entrada, projeto):
            return Decisao(True)
    # A entrevista antes de construir (entrevista.py): nada é escrito nem roda até ele aprovar a
    # especificação. O modo é relido: aprovada no meio da resposta, ela já pode construir.
    if modo == 'entrevistar':
        from . import entrevista
        if not entrevista.ligada(conversa):
            modo = 'pedir'
        elif nome in EDICAO or nome in ('Bash', 'PowerShell') or nome in ARQUIVOS or nome in ESCRITORIO:
            return Decisao(False, entrevista.RECUSA)
    if nome in ARQUIVOS:
        # Conferido antes do cartão (o destino já existe, a pasta do Windows...):
        # o Matheus não aprova o que não vai acontecer.
        from . import organizar
        problema = await asyncio.to_thread(organizar.recusa, nome, entrada, projeto)
        if problema:
            return Decisao(False, problema)
    # No navegador, abrir e ler página é livre (como o WebFetch); agir nela pede.
    # No navegador de sempre, abrir um site novo também pede (navegador.pede).
    if navegador.acao(nome) in navegador.LIVRES and not navegador.pede(nome, entrada, pagina):
        return Decisao(True)
    # Um conector que só lê (o próprio conector marca: readOnly) é livre, como
    # ler arquivo na pasta autorizada; criar, mudar, apagar ou compartilhar pede.
    if so_le and conector_de(nome):
        return Decisao(True)
    caminho = entrada.get('file_path') or entrada.get('notebook_path') or entrada.get('path')
    if nome in LEITURA and agente._dentro(caminho, projeto):
        return Decisao(True)
    programa = ('', '')
    previa = None  # o programa e o print vindos do PC, quando a tela é a dele (corpo_remoto.py)
    if nome in TELA_PEDEM:
        if tela_de_longe:
            from . import corpo_remoto
            try:
                previa = await corpo_remoto.previa(nome.removeprefix('mcp__solis__'), entrada)
            except corpo_remoto.PcFora as e:
                return Decisao(False, f'Não deu pra ver a tela do PC: {e}.')
            programa = tuple(previa.get('programa') or ('', ''))
            # A tela é a do PC lá longe: a janela de onde cai veio na prévia.
            recusa = proibido.da_janela(*programa)
            if recusa:
                return proibir(recusa, nome, por, conversa)
        else:
            programa = await asyncio.to_thread(tela.programa_alvo, nome.removeprefix('mcp__solis__'), entrada)
        if programa[0] in tela.SOLIS:
            banco.registrar_acao(conversa, nome, entrada, 'recusado: cai no Solis', False)
            return Decisao(False, 'Isso cai numa janela do próprio Solis: lá nenhum cérebro mexe. '
                                                'Peça ao usuário pra trazer o outro programa pra frente.')
        if programa[0] and f'tela:{programa[0]}' in _sempre.get(conversa, set()):
            banco.registrar_acao(conversa, nome, entrada, 'aprovado sempre: ' + resumo(nome, entrada), True)
            return Decisao(True)
    # O Guardião antes de publicar (guardiao.py): o que ele achou vai no cartão, e um
    # "sempre" de antes não passa por cima de algo grave.
    guarda = await asyncio.to_thread(_guarda, nome, entrada, projeto)
    # O arquivo é da parte de outra IA (caderno.py): o cartão, mesmo com "sempre" ou aceitando edições.
    fora = None
    if nome in EDICAO:
        from . import caderno
        fora = await asyncio.to_thread(caderno.fora_da_parte, projeto, caminho, cerebro, conversa)
    if not (guarda and guarda['graves']) and not fora and _regra(nome, entrada, pagina) in _sempre.get(conversa, set()):
        banco.registrar_acao(conversa, nome, entrada, 'aprovado sempre: ' + resumo(nome, entrada), True)
        return Decisao(True)
    if modo == 'aceitar' and not fora and nome in EDICAO and agente._no_projeto(caminho, projeto):
        banco.registrar_acao(conversa, nome, entrada, 'aceito pelo modo: ' + resumo(nome, entrada), True)
        return Decisao(True)
    id_ = uuid.uuid4().hex[:12]
    fut: concurrent.futures.Future = concurrent.futures.Future()
    _pendentes[id_] = fut
    if ids is not None:
        ids.add(id_)
    pedido = {'id': id_, 'ferramenta': nome, 'resumo': resumo(nome, entrada),
              # Num conector: o que vai ser mandado, inteiro (o cartão mostra).
              **({'entrada': json.dumps(entrada, ensure_ascii=False, indent=2)[:3000]} if conector_de(nome) else {}),
              **({'ajudante': ajudante} if ajudante is not None else {}),
              # Num conector, a ação (create_event); o que vai, inteiro, em `entrada`.
              'alvo': (conector_de(nome) or ('', ''))[1] or _alvo(nome, entrada, 6000 if nome == 'ExitPlanMode' else 1000)}
    if nome == 'mcp__solis__agendar_tarefa':
        # Agendar: na linha, o nome e quando ("Revisão · Toda sexta às 17:00");
        # o pedido inteiro embaixo, legível — é o que vai rodar sem ninguém olhando.
        pedido['alvo'] = resumo(nome, entrada).removeprefix('Agendar ').replace('": ', '" · ', 1)
        com = ''.join(f'{r}: {entrada[k]}\n' for r, k in (('Projeto', 'projeto'), ('Só mexe em', 'so_em'), ('Quem faz', 'agente'), ('Cérebro', 'cerebro'), ('Modelo', 'modelo')) if entrada.get(k))
        com += '\n' if com else ''
        pedido['entrada'] = (com + str(entrada.get('pedido') or ''))[:3000]
    if nome == CRIAR_AGENTE:
        # As instruções inteiras: é por elas que ele vai trabalhar sozinho.
        from . import agentes
        pedido['resumo'] = pedido['alvo'] = agentes.resumo_criar(entrada, conversa)  # com a equipe em que ele entra
        pedido['entrada'] = str(entrada.get('instrucoes') or '')[:agentes.INSTRUCOES_MAX]
    if navegador.acao(nome):
        # No navegador: o que vai fazer e em qual site; o que vai escrever (ou
        # os campos, o script) inteiro embaixo.
        pedido['alvo'] = navegador.resumo(nome, entrada)
        if navegador.site_da_acao(nome, entrada, pagina):
            pedido['site'] = navegador.site_da_acao(nome, entrada, pagina)
        if navegador.detalhe(nome, entrada):
            pedido['entrada'] = navegador.detalhe(nome, entrada)[:3000]
    if nome in ARQUIVOS:
        # A frase ("Mover 3 itens pra C:\...\Trabalho (2,1 MB)") e a lista
        # inteira, um item por linha (de → para), legível.
        from . import organizar
        try:
            pedido['alvo'], pedido['entrada'] = await asyncio.to_thread(organizar.descrever, nome, entrada, projeto)
        except (organizar.NaoDeu, OSError) as e:
            _pendentes.pop(id_, None)
            return Decisao(False, str(e))
        pedido['resumo'] = pedido['alvo']
        pedido['entrada'] = pedido['entrada'][:3000]
    if nome in ESCRITORIO:
        # Converter e recalcular: a frase ("Recalcular as fórmulas de gastos.xlsx
        # (salva por cima…)") e o caminho inteiro embaixo.
        from . import escritorio
        pedido['alvo'] = pedido['resumo']
        pedido['entrada'] = (await asyncio.to_thread(escritorio.detalhe, nome, entrada, projeto))[:3000]
    if nome in TELA_PEDEM:
        # Na tela: o que vai fazer, em qual programa, e o print — o pedaço em
        # volta do clique, marcado; pra digitar e tecla, a tela inteira pequena.
        acao = nome.removeprefix('mcp__solis__')
        pedido['alvo'] = tela.resumo(acao, entrada)
        if programa[1]:
            pedido['site'] = programa[1]
        if acao == 'tela_digitar':
            pedido['entrada'] = str(entrada.get('texto') or '')[:3000]
        imagem = (previa.get('imagem') if previa is not None
                  else await asyncio.to_thread(tela.imagem_do_cartao, acao, entrada))
        if imagem:
            pedido['imagem'] = imagem
    if guarda:
        pedido['guardiao'] = guarda
    if fora:
        pedido['da_parte'] = fora
    if nome in (oficina.INSTALAR, oficina.PROTOTIPO):
        # O código inteiro (e com o que mexe), ou o pedido inteiro.
        try:
            pedido['alvo'], pedido['entrada'] = oficina.cartao(entrada) if nome == oficina.INSTALAR else oficina.pedido_do_prototipo(entrada)
        except oficina.NaoDeu as e:
            _pendentes.pop(id_, None)
            return Decisao(False, str(e))
    if nome == ESCREVER_SKILL:
        from . import skills
        try:
            qual, descricao, instrucoes, para, antigo = skills.do_pedido(entrada)
        except skills.SkillInvalida as e:
            _pendentes.pop(id_, None)
            return Decisao(False, f'Não dá pra guardar assim: {e}.')
        pedido['alvo'] = qual + (' (troca a que já existe)' if antigo else '')
        pedido['entrada'] = f'Quando usar: {descricao}\n\n{instrucoes}'
    if nome == oficina.USAR:
        pedido['alvo'], pedido['entrada'] = str(entrada.get('nome') or ''), json.dumps(entrada.get('dados'), ensure_ascii=False, indent=2)[:3000]
    if nome == AUTOMACAO:
        # O que vai rodar sozinho, inteiro: quando, os passos, e se gasta IA.
        from . import automacoes
        try:
            pedido['alvo'], pedido['entrada'] = str(entrada.get('nome') or ''), automacoes.descrever(automacoes.montar(entrada))[:6000]
        except (automacoes.Invalida, TypeError, ValueError, AttributeError) as e:
            _pendentes.pop(id_, None)
            return Decisao(False, f'A automação não fecha: {e}')
    if nome == APROVAR_ESPEC:
        pedido['alvo'], pedido['entrada'] = pedido['resumo'], str(entrada.get('especificacao') or '')[:6000]
    if nome == DIVIDIR:
        from . import caderno
        pedido['alvo'], pedido['entrada'] = pedido['resumo'], caderno.partes_em_texto(entrada.get('partes'))[:3000]
    diff = _diff(nome, entrada, projeto)
    if diff:
        pedido['diff'] = diff
    por('etapa', ('aprovacao', pedido))
    _abertos[id_] = {**pedido, 'conversa': conversa, 'desde': time.time()}
    try:
        ok = await asyncio.wait_for(asyncio.wrap_future(fut), APROVACAO_MAX_S)
    except asyncio.TimeoutError:
        ok = False
    finally:
        _pendentes.pop(id_, None)
        _abertos.pop(id_, None)
    # Agendar se aprova uma a uma; no navegador, o sempre é do site (sem site, não há).
    if ok == 'sempre' and nome not in SOLIS_PEDEM and nome not in (CAMERA, APAGAR) and not (
            navegador.acao(nome) and not navegador.site_da_acao(nome, entrada, pagina)):
        _sempre.setdefault(conversa, set()).add(_regra(nome, entrada, pagina))
    if ok == 'sempre' and nome in TELA_PEDEM and programa[0]:
        _sempre.setdefault(conversa, set()).add(f'tela:{programa[0]}')
    ok = bool(ok)
    por('etapa', ('aprovacao_resposta', {'id': id_, 'aprovado': ok}))
    banco.registrar_acao(conversa, nome, entrada, ('aprovado' if ok else 'recusado') + ': ' + resumo(nome, entrada), ok)
    if ok and nome == 'ExitPlanMode':
        # Plano aprovado: sai do modo de planejar e executa — pedindo
        # aprovação pro que escreve, como no modo de sempre. A conversa
        # também volta pro modo de pedir (como o Claude Code faz).
        if conversa is not None:
            banco.guardar_modo(conversa, 'pedir')
            por('etapa', ('modo', {'modo': 'pedir'}))
        return Decisao(True, sair_do_plano=True)
    return Decisao(True) if ok else Decisao(False, 'O usuário recusou.')
