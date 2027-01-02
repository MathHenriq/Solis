"""Ordem permanente (02/01/2027; a ideia é das "standing orders" e das Automations dos outros harnesses: docs/HARNESS.md).

Uma tarefa agendada de um projeto: na hora, em vez de abrir uma conversa, ela vira uma entrega, com a cópia separada, a conferência e a outra
IA de sempre. "Toda segunda, atualiza as dependências." O que muda em relação a uma entrega pedida na hora:
- a IA pode dizer que não havia nada pra fazer, e então ela fecha sozinha, sem chamar ele;
- ele pode dizer em que arquivos ela mexe, e o que sair disso volta pra IA;
- ele pode deixar que entre no projeto sozinha. Só ele liga isso, na tela: nenhum cérebro consegue. E só entra o que passou por tudo em
  `por_que_nao`; na dúvida, vai pra revisão como qualquer outra, dizendo por que não entrou.
"""
from __future__ import annotations

import asyncio
import fnmatch
import json
import logging
import re
import tomllib

from . import banco, entregas, git, guardiao

log = logging.getLogger('solis.ordens')

SO_EM_MAX = 400
LIDO_MAX = 60_000   # o que cabe pra quem confere (entregas._conferir): maior que isso, ninguém leu inteiro
_NADA = re.compile(r'(?i)^\W*nada a fazer\b')
# Mexer no que confere é passar na prova mudando a prova.
_TESTES = re.compile(r'(?i)(^|/)(tests?|__tests__|specs?|\.github)/|(^|/)(test_[^/]+|conftest\.py|makefile|justfile|noxfile\.py|tox\.ini|pytest\.ini|setup\.cfg)$|[._-](test|spec)s?\.\w+$|(^|/)(jest|vitest|playwright|karma)\.config\.')


class NaoDeu(entregas.NaoDeu):
    pass


def _itens(so_em: str) -> list[str]:
    return [x for x in (p.strip().replace('\\', '/').removeprefix('./') for p in re.split(r'[,\n;]', so_em)) if x]


_SO_MEXE = re.compile(r'(?i)\b(?:s[óo]|somente|apenas)\s+(?:(?:pode|deve|d[áa]|é)\s+(?:pra\s+)?)?(?:mex|mud|alter|toc)\w*([^\n]{0,160})|\b(?:mex|mud|alter|toc)\w*\s+(?:s[óo]|somente|apenas)\b([^\n]{0,160})')
_LUGAR = re.compile(r'(?:[\w*.-]+/)+[\w*.-]*\w|(?:[\w*.-]+/)+|[\w*-]+(?:\.[A-Za-z]\w{0,7})+')


def lugares_ditos(fala: str) -> str:
    """O limite que ele disse ("só pode mexer no receitas.json"), lido da fala: o modelo pequeno respondia que ia respeitar e não o passava adiante
    (visto com a Groq, 02/01/2027)."""
    return ', '.join(dict.fromkeys(x for m in _SO_MEXE.finditer(fala) for x in _LUGAR.findall(m[1] or m[2] or '')))


def _dentro(caminho: str, itens: list[str]) -> bool:
    return not caminho.startswith('/') and any(caminho == x or caminho.startswith(x.rstrip('/') + '/') or fnmatch.fnmatchcase(caminho, x) or '/' not in x and fnmatch.fnmatchcase(caminho.rsplit('/', 1)[-1], x)
                                               for x in itens)


def validar(projeto: int | None, so_em: str, sozinha: bool) -> None:
    if projeto is None:
        return
    if not banco.projeto(projeto):
        raise NaoDeu('esse projeto não existe')
    if any(x.startswith('/') or '..' in x.split('/') or ':' in x for x in _itens(so_em)):
        raise NaoDeu('escreva os lugares a partir da pasta do projeto: docs/, *.md')
    if sozinha and not banco.combinado(projeto)['conferir'].strip():
        raise NaoDeu('pra entrar sozinha, o projeto precisa de um comando que confere (Projetos, na aba Código). Sem ele, ninguém prova que continua funcionando')


def guardar(agendada: int, projeto: int | None, pronta_quando: str = '', so_em: str = '', sozinha: bool = False) -> None:
    validar(projeto, so_em, sozinha)
    banco.por_ordem(agendada, projeto, pronta_quando.strip()[:entregas.PRONTA_MAX], ', '.join(_itens(so_em))[:SO_EM_MAX], sozinha)


def pra_tela(agendada: int) -> dict | None:
    o = banco.ordem(agendada)
    if not o:
        return None
    u = o['ultima'] and banco.entrega(o['ultima'])
    return {'projeto': {'id': o['projeto'], 'nome': (banco.projeto(o['projeto']) or {}).get('nome') or ''}, 'pronta_quando': o['pronta_quando'], 'so_em': o['so_em'],
            'sozinha': o['sozinha'], 'ultima': {'id': u['id'], 'estado': u['estado'], 'motivo': u['motivo'], 'fim': banco.ordem_da_entrega(u['id'])['fim']} if u else None}


def disparar(a: dict, o: dict) -> dict | None:
    """A hora dela chegou (ou ele mandou rodar): nasce uma entrega. None: a da vez passada ainda está aberta, e duas fariam a mesma coisa."""
    if o['ultima'] and (u := banco.entrega(o['ultima'])) and u['estado'] in entregas.ABERTAS:
        log.info('a ordem %s esperou: a entrega %s ainda está aberta', a['id'], u['id'])
        return None
    quem = banco.agente_da_agendada(a['id'])
    so = f'\n\nMexa só em: {o["so_em"]}.' if o['so_em'] else ''
    pedido = (f'{a["pedido"][:entregas.PEDIDO_MAX - 900]}{so}\n\nEste pedido se repete sozinho ({a["nome"]}), e ninguém está olhando agora. Se desta vez não houver nada pra mudar, '
              'não mude nenhum arquivo e comece a resposta com "Nada a fazer", dizendo o que você olhou.')
    e = entregas.criar(o['projeto'], pedido, a['nome'], o['pronta_quando'], agente=quem['id'] if quem else None, cerebro=a['cerebro'], modelo=a['modelo'])[0]
    banco.ligar_a_ordem(e['id'], a['id'])
    return e


def fora(e: dict, mudou: list[dict]) -> list[str]:
    """Os arquivos que ela mexeu e a ordem não deixa."""
    o = banco.ordem_da_entrega(e['id'])
    itens = _itens(o['so_em']) if o else []
    return [x['caminho'] for x in mudou if itens and not _dentro(_no_projeto(e, x['caminho']), itens)]


def _no_projeto(e: dict, caminho: str) -> str:
    """O git conta a partir da raiz dele; a ordem, a partir da pasta do projeto. Fora da pasta, fica o caminho inteiro com a barra na frente."""
    return caminho if not e['sub'] else caminho.removeprefix(e['sub'] + '/') if caminho.startswith(e['sub'] + '/') else '/' + caminho


def _a_prova_mudou(e: dict, comando: str, mudou: list[dict]) -> str:
    """O arquivo que decide se ela passa, e que ela mesma mudou. O package.json e o pyproject.toml mudam por bons motivos: neles, só a parte dos testes conta."""
    palavras = {x.strip('"\'').removeprefix('./') for x in re.split(r'[\s;&|]+', comando)}
    for x in mudou:
        c = _no_projeto(e, x['caminho'])
        if _TESTES.search(c) or c in palavras:
            return c
        ler = {'package.json': lambda t: json.loads(t).get('scripts'), 'pyproject.toml': lambda t: tomllib.loads(t).get('tool')}.get(c.rsplit('/', 1)[-1])
        if ler:
            try:
                antes, depois = (ler(t) if t else None for t in entregas.antes_e_depois(e, x['caminho']))
            except ValueError:
                return c
            if antes != depois:
                return c
    return ''


def por_que_nao(e: dict, o: dict, mudou: list[dict], texto: str) -> str:
    """O motivo de ela não entrar sozinha; vazio quando pode. `mudou` e `texto`: o que ela muda, visto agora."""
    c = e['conferida'] or {}
    if not o['sozinha']:
        return ''
    if not c.get('por') or c.get('mesma'):
        return 'não havia outra IA pra conferir'
    if not c.get('pronta'):
        return 'quem conferiu não disse que está pronta'
    if c.get('passou') is not True:
        return 'o comando que confere não passou' if c.get('comando') else 'o projeto está sem um comando que confere'
    if apagados := [x['caminho'] for x in mudou if x['status'] == 'D']:
        return f'ela apaga {apagados[0]}' + (f' e mais {len(apagados) - 1}' if len(apagados) > 1 else '')
    if prova := _a_prova_mudou(e, c.get('comando') or '', mudou):
        return f'ela mexeu no que confere o projeto ({prova})'
    if x := fora(e, mudou):
        return f'ela mexeu em {x[0]}, fora do que a ordem permite'
    if any(x['binario'] for x in mudou):
        return 'ela mudou um arquivo que não é de texto, e isso ninguém conferiu'
    if len(texto) > LIDO_MAX:
        return 'a mudança é grande demais pra quem confere ler inteira'
    if guardiao.sem_chaves(texto) != texto:
        return 'há uma chave ou senha no que mudou'
    return ''


async def no_fim(e: dict) -> tuple[bool, str]:
    """A entrega de uma ordem terminou: (fechou sozinha, por que não entrou)."""
    o = banco.ordem_da_entrega(e['id'])
    if not o:
        return False, ''
    c = e['conferida'] or {}
    if not c.get('mudou') and _NADA.match(c.get('contou') or ''):
        banco.fim_da_ordem(e['id'], 'nada')
        entregas.fechar_sem_nada(e)
        return True, ''
    if not o['sozinha']:
        return False, ''
    if nao := por_que_nao(e, o, await asyncio.to_thread(entregas.mudancas, e), await asyncio.to_thread(entregas.diff, e)):
        return False, nao
    banco.mudar_entrega(e['id'], estado='revisao', motivo='')  # se o Solis cair agora, ela espera ele
    try:
        depois = await entregas.aceitar(e['id'])
    except (entregas.NaoDeu, git.GitFalhou) as erro:
        return False, str(erro)
    if depois['estado'] == 'pronta':
        banco.fim_da_ordem(e['id'], 'sozinha')
        log.info('a entrega %s entrou sozinha', e['id'])
    return True, ''  # ou voltou pra fila, pra juntar com o que mudou no projeto


def no_resumo(desde: str, ate: str) -> tuple[list[str], list[str]]:
    """(as que entraram sozinhas, as que não tinham o que fazer), no período, pro resumo do dia."""
    saida: dict[str, list[str]] = {'sozinha': [], 'nada': []}
    for x in banco.ordens_entre(desde, ate):
        saida.setdefault(x['fim'], []).append(f'{x["titulo"]} ({x["projeto"]})')
    return saida['sozinha'], saida['nada']
