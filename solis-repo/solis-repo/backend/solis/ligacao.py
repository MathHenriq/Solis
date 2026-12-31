"""O Solis liga pro usuário e fala um recado curto (31/12/2026; a pesquisa: docs/MENSAGEM_E_LIGACAO.md).

A mensagem conta o que aconteceu; a ligação é pro que não pode esperar ele olhar o celular. Por isso liga pouco: um site
que caiu, um trabalho que falhou, ou quando ele pede ("me liga quando terminar", "me liga às 7h").

- **A operadora se troca num clique.** O Telegram, pelo CallMeBot, é grátis e sem prazo, mas é o serviço de uma pessoa,
  sem garantia: é a de testar. A Twilio é a paga: telefone comum, que toca até sem internet. As duas podem ficar
  ligadas; vale a escolhida. Uma nova entra em OPERADORAS, e o resto não muda.
- **Só pra ele.** O destino é o que está guardado aqui, nunca um que o cérebro escolha: por isso não pede cartão.
- **Não vira praga.** Um teto por dia, o mesmo motivo não liga de novo em uma hora, e de noite fica só a mensagem.
- **O recado é escrito em código**, a partir do que aconteceu, e o privado não entra: passa por servidor de terceiro.
- **Só fala, não escuta.** Conversar na ligação pede um endereço público, ou outro caminho: está no documento.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import html
import logging
import re
import time

import httpx

from . import banco, cofre, guardiao, whatsapp

log = logging.getLogger('solis.ligacao')

AJUSTE = 'ligacao'
CALLMEBOT = 'https://api.callmebot.com/start.php'
TWILIO = 'https://api.twilio.com/2010-04-01'
QUAIS = {'caiu': 'Quando um site ou o próprio Solis cai', 'falhou': 'Quando um trabalho dá errado', 'agenda': 'Quando um compromisso vai começar'}
DE_INICIO = ['caiu', 'falhou']
FRASE_MAX = 240               # o CallMeBot corta em 256 letras
TETO_DIA = 6                  # as ligações que ele faz sozinho num dia
REPETE = 60 * 60              # o mesmo motivo só liga de novo depois disto (s)
DE_NOVO = 3 * 60              # não atendeu: tenta mais uma vez depois disto (s)
NOITE, MANHA = dt.time(22, 0), dt.time(7, 0)
TOCA = 25                     # segundos tocando: menos que a caixa postal costuma levar pra atender
ESPIA = 6                     # quanto a conversa espera pra saber se a ligação ao menos saiu (s)
ATE_O_FIM = 100               # quanto se espera pra saber se ele atendeu (s)
_transporte: httpx.AsyncBaseTransport | None = None  # os testes trocam
_ligou: dict[str, float] = {}                        # motivo → quando
_tarefas: set[asyncio.Task] = set()
_na_linha = False


class NaoLigou(Exception):
    """O motivo, em palavras pra ele."""


# — O que está guardado ————————————————————————————————————————————————————————————————————————————————————————————
def _ler() -> dict:
    return banco.ajuste(AJUSTE) or {}


def _guardar(**muda) -> dict:
    d = {**_ler(), **muda}
    banco.guardar_ajuste(AJUSTE, d)
    return d


def ligado() -> bool:
    d = _ler()
    return bool(d.get(d.get('operadora') or ''))


def estado() -> dict:
    """Pra tela: nunca a chave, e do número só o fim."""
    d = _ler()
    return {'ligado': ligado(), 'operadora': d.get('operadora', ''), 'quais': QUAIS, 'escolhidos': d.get('escolhidos', DE_INICIO),
            'de_noite': bool(d.get('de_noite')), 'erro': d.get('erro', ''),
            'no_mes': (d.get('feitas') or {}).get('mes', {}).get(f'{dt.date.today():%Y-%m}', 0),
            'operadoras': {nome: {'ligado': bool(d.get(nome)), **(o.mostra(d[nome]) if d.get(nome) else {})} for nome, o in OPERADORAS.items()}}


def desligar(operadora: str) -> None:
    """Esquece os dados de uma. Se era a escolhida, fica a outra, se estiver ligada."""
    d = _ler()
    d.pop(operadora, None)
    if d.get('operadora') == operadora:
        d['operadora'] = next((n for n in OPERADORAS if d.get(n)), '')
    banco.guardar_ajuste(AJUSTE, {**d, 'erro': ''})


def escolher(operadora: str | None = None, quais: list[str] | None = None, de_noite: bool | None = None) -> None:
    d = _ler()
    if operadora and d.get(operadora):
        d |= {'operadora': operadora, 'erro': ''}
    if quais is not None:
        d['escolhidos'] = [q for q in QUAIS if q in quais]
    if de_noite is not None:
        d['de_noite'] = de_noite
    banco.guardar_ajuste(AJUSTE, d)


# — As operadoras ——————————————————————————————————————————————————————————————————————————————————————————————————
async def _pedir(metodo: str, url: str, quem: str, prazo: float = 20.0, **pedido) -> httpx.Response:
    try:
        async with httpx.AsyncClient(timeout=httpx.Timeout(prazo, connect=8.0), transport=_transporte) as c:
            return await c.request(metodo, url, **pedido)
    except httpx.HTTPError as e:
        raise NaoLigou(f'{quem} não respondeu. Confira a internet.') from e


class Telegram:
    """O CallMeBot liga pelo aplicativo do Telegram e lê o texto. Ele não conta se foi atendido; `cc=missed` manda o texto
    por escrito a quem não atendeu."""
    CAMPOS = ('usuario',)

    @staticmethod
    async def conferir(campos: dict) -> dict:
        u = campos['usuario'].strip().removeprefix('https://t.me/')
        if re.fullmatch(r'@?[A-Za-z]\w{4,31}', u):
            return {'usuario': cofre.selar('@' + u.lstrip('@'))}
        raise NaoLigou('Escreva o seu nome de usuário do Telegram, como @fulano. Ele se cria no Telegram, em Configurações → Nome de usuário.')

    @staticmethod
    def mostra(d: dict) -> dict:
        u = cofre.abrir(d['usuario'])
        return {'pra': '' if u == cofre.ILEGIVEL else u}

    @staticmethod
    async def ligar(d: dict, frase: str) -> str:
        r = await _pedir('GET', CALLMEBOT, 'O CallMeBot', prazo=120.0, params={
            'user': cofre.abrir(d['usuario']), 'text': frase, 'lang': 'pt-BR-Standard-A', 'rpt': '2', 'cc': 'missed'})
        dele = ' '.join(html.unescape(re.sub(r'<(?:script|style).*?</(?:script|style)>|<[^>]+>', ' ', r.text, flags=re.S | re.I)).split())
        baixo = dele.lower()
        if 'authori' in baixo and re.search(r'\bnot\b|please|need|must', baixo):
            raise NaoLigou('Falta você autorizar o CallMeBot: mande /start pro @CallMeBot_txtbot no Telegram, e tente de novo.')
        if not r.is_success or re.search(r'\b(?:error|invalid|not found|failed|missing)\b', baixo):
            log.warning('ligacao: o CallMeBot recusou (%s)', r.status_code)
            raise NaoLigou(f'O CallMeBot recusou: {re.sub(r"@\w+", "…", dele)[:160] or r.status_code}')
        return 'tocou'


class Twilio:
    """Telefone comum. O que ela fala vai dentro do pedido: não precisa de endereço público."""
    CAMPOS = ('sid', 'token', 'de', 'numero')
    MOTIVOS = {
        20003: 'A Twilio recusou o Account SID ou o Auth Token.',
        20005: 'A conta da Twilio não está ativa.',
        21210: 'O número que liga não é da sua conta da Twilio.',
        21211: 'A Twilio não reconhece o seu número. Confira o DDD.',
        21212: 'O número que liga não vale. Copie ele da Twilio, com o +.',
        21215: 'A Twilio está sem permissão pra ligar pro Brasil. No painel dela, em Voice → Settings → Geo permissions, marque Brazil.',
        21216: 'A conta da Twilio não pode ligar pra este número.',
        21219: 'A conta de teste da Twilio só liga pra número confirmado. Confirme o seu no painel dela, em Verified Caller IDs.',
    }
    FICOU = {'completed': 'atendeu', 'busy': 'ocupado', 'no-answer': 'nao_atendeu', 'canceled': 'nao_atendeu', 'failed': 'falhou'}

    @classmethod
    async def _api(cls, d: dict, metodo: str, caminho: str, **pedido) -> dict:
        r = await _pedir(metodo, f'{TWILIO}/Accounts/{d["sid"]}{caminho}.json', 'A Twilio', auth=(d['sid'], cofre.abrir(d['token'])), **pedido)
        try:
            volta = r.json()
        except ValueError:
            volta = {}
        if r.is_success:
            return volta
        codigo = int(volta.get('code') or (20003 if r.status_code in (401, 403) else 0))
        dela = re.sub(r'\+?\d{8,}', '…', str(volta.get('message') or f'erro {r.status_code}'))[:200]
        log.warning('ligacao: a Twilio recusou: %s %s', codigo, dela)
        raise NaoLigou(cls.MOTIVOS.get(codigo, f'A Twilio recusou: {dela}'))

    @classmethod
    async def conferir(cls, campos: dict) -> dict:
        try:
            numero = '+' + whatsapp.numero_certo(campos['numero'])
        except whatsapp.NaoFoi as e:
            raise NaoLigou(str(e)) from e
        de = '+' + re.sub(r'\D', '', campos['de'])
        d = {'sid': campos['sid'].strip(), 'token': cofre.selar(campos['token'].strip()), 'de': de, 'numero': cofre.selar(numero)}
        if not re.fullmatch(r'AC[0-9a-fA-F]{32}', d['sid']):
            raise NaoLigou('O Account SID começa com AC e tem 34 letras e números. Está na primeira página da Twilio.')
        conta = await cls._api(d, 'GET', '')
        return {**d, 'teste': conta.get('type') == 'Trial'}

    @staticmethod
    def mostra(d: dict) -> dict:
        n = cofre.abrir(d['numero'])
        return {'pra': '' if n == cofre.ILEGIVEL else f'final {n[-4:]}', 'de': d['de'], 'teste': bool(d.get('teste'))}

    @staticmethod
    def fala(frase: str) -> str:
        diz = f'<Say language="pt-BR" voice="Polly.Camila">{html.escape(frase)}</Say>'
        return f'<Response><Pause length="1"/>{diz}<Pause length="1"/><Say language="pt-BR" voice="Polly.Camila">Repetindo.</Say>{diz}</Response>'

    @classmethod
    async def ligar(cls, d: dict, frase: str) -> str:
        c = await cls._api(d, 'POST', '/Calls', data={'To': cofre.abrir(d['numero']), 'From': d['de'], 'Twiml': cls.fala(frase), 'Timeout': str(TOCA)})
        ate = time.monotonic() + ATE_O_FIM
        while time.monotonic() < ate:
            await asyncio.sleep(2)
            volta = await cls._api(d, 'GET', f'/Calls/{c["sid"]}')
            if ficou := cls.FICOU.get(str(volta.get('status'))):
                if ficou == 'falhou':
                    raise NaoLigou('A ligação não completou. Confira o número.')
                return ficou
        return 'tocou'


OPERADORAS = {'telegram': Telegram, 'twilio': Twilio}


async def ligar_operadora(operadora: str, campos: dict) -> dict:
    """Confere e guarda os dados de uma operadora, e passa a usar ela."""
    if (o := OPERADORAS.get(operadora)) is None:
        raise NaoLigou('Essa operadora não existe.')
    campos = {c: str(campos.get(c) or '') for c in o.CAMPOS}
    if not all(v.strip() for v in campos.values()):
        raise NaoLigou('Faltou um dos campos.')
    _guardar(**{operadora: await o.conferir(campos), 'operadora': operadora, 'erro': ''})
    log.info('ligacao ligada pela operadora %s', operadora)
    return estado()


# — Ligar ——————————————————————————————————————————————————————————————————————————————————————————————————————————
def falada(frase: str) -> str:
    """O recado como se fala: sem marcas, sem endereço, e do tamanho que a operadora aceita."""
    limpa = re.sub(r'https?://(?:www\.)?([^/\s)]+)\S*', r'\1', whatsapp.numa_linha(guardiao.sem_chaves(frase)))
    limpa = 'Aqui é o Solis. ' + re.sub(r'\s*•\s*', '. ', re.sub(r'[*_#>|]', '', limpa)).strip()
    if len(limpa) > FRASE_MAX:
        limpa = limpa[:FRASE_MAX - 32].rsplit(' ', 1)[0].rstrip(' ,;:.') + '. O resto está no Solis.'
    return limpa if limpa[-1] in '.!?' else limpa + '.'


def _contar(sozinho: bool) -> None:
    ja, hoje = _ler().get('feitas') or {}, dt.date.today()
    mes = f'{hoje:%Y-%m}'
    dia = ja['dia'] if (ja.get('dia') or {}).get('de') == hoje.isoformat() else {'de': hoje.isoformat(), 'n': 0}
    dia['n'] += sozinho
    _guardar(feitas={'dia': dia, 'mes': {mes: (ja.get('mes') or {}).get(mes, 0) + 1}})


async def ligar(frase: str, sozinho: bool = False) -> str:
    """Uma ligação, até o fim: 'atendeu', 'nao_atendeu', 'ocupado' ou 'tocou' (a operadora não conta). Levanta NaoLigou."""
    global _na_linha
    d = _ler()
    if not ligado():
        raise NaoLigou('A ligação ainda não está ativada. Ative em Configurações → Celular e servidor.')
    if _na_linha:
        raise NaoLigou('Já estou numa ligação com você.')
    _na_linha = True
    try:
        ficou = await OPERADORAS[d['operadora']].ligar(d[d['operadora']], falada(frase))
    except NaoLigou as e:
        _guardar(erro=str(e))
        raise
    finally:
        _na_linha = False
    _contar(sozinho)
    _guardar(erro='')
    log.info('ligacao pela operadora %s: %s', d['operadora'], ficou)
    return ficou


async def _ate_atender(frase: str, sozinho: bool) -> str:
    """Liga e, se ele não atender, liga mais uma vez. Não atendendo, fica a nota no sino (a mensagem já foi)."""
    try:
        for vez in range(2):
            for _ in range(ATE_O_FIM):
                if not _na_linha:
                    break
                await asyncio.sleep(1)
            if (ficou := await ligar(frase, sozinho)) not in ('nao_atendeu', 'ocupado'):
                return ficou
            if vez == 0:
                await asyncio.sleep(DE_NOVO)
    except NaoLigou as e:
        banco.guardar_nota(f'ligacao:{dt.date.today()}:{str(e)[:40]}', 'solis', f'Não consegui te ligar. {e}')
        raise
    banco.guardar_nota(f'ligacao:{dt.datetime.now():%Y%m%dT%H%M}', 'solis', f'Te liguei duas vezes e você não atendeu. O recado: {frase[:200]}')
    return ficou


def no_fundo(frase: str, sozinho: bool = False) -> asyncio.Task:
    t = asyncio.create_task(_ate_atender(frase, sozinho))
    _tarefas.add(t)

    def acabou(t: asyncio.Task) -> None:
        _tarefas.discard(t)
        if not t.cancelled() and (e := t.exception()) and not isinstance(e, NaoLigou):
            log.error('a ligação quebrou', exc_info=e)
    t.add_done_callback(acabou)
    return t


def de_noite(agora: dt.datetime) -> bool:
    return agora.time() >= NOITE or agora.time() < MANHA


def avisar(tipo: str, do_que: str, frase: str, agora: dt.datetime | None = None) -> asyncio.Task | None:
    """O que o Solis liga sozinho (avisos.mostrar). Nunca levanta nem faz quem chamou esperar. `do_que`: a mesma coisa, caindo
    de novo em uma hora, não liga outra vez."""
    d, agora = _ler(), agora or dt.datetime.now()
    if not ligado() or tipo not in d.get('escolhidos', DE_INICIO):
        return None
    if de_noite(agora) and not d.get('de_noite'):
        log.info('ligacao: é de noite, ficou só a mensagem')
        return None
    motivo = f'{tipo}:{do_que}'
    if time.monotonic() - _ligou.get(motivo, -REPETE) < REPETE:
        return None
    dia = (d.get('feitas') or {}).get('dia') or {}
    if dia.get('de') == dt.date.today().isoformat() and dia.get('n', 0) >= TETO_DIA:
        log.warning('ligacao: o teto de %d do dia acabou', TETO_DIA)
        return None
    _ligou[motivo] = time.monotonic()
    return no_fundo(frase, sozinho=True)


async def testar() -> dict:
    ficou = await ligar('Se você está ouvindo isto, eu já consigo te ligar.')
    return {**estado(), 'ficou': ficou}  # o estado de depois: sem o erro velho, e com esta contada


# — A ferramenta, pra qualquer cérebro —————————————————————————————————————————————————————————————————————————————
DESCRICAO = ('Liga agora pro próprio usuário e fala um recado curto, quando ele pedir ("me liga"). Só vai pra ele: não serve pra ligar a outra pessoa. Pra '
             'ligar numa hora marcada, use agendar_tarefa, com o pedido dizendo pra ligar e o recado.')
# "O usuário": é como o cérebro escreve o pedido da tarefa agendada ("me liga às 7h").
QUANDO = re.compile(r'(?i)\bme (?:lig(?:a|ue|ar|asse)|telefon(?:a|e|ar))\b|\b(?:lig(?:a|ue|ar)|telefon(?:a|e|ar)) (?:pra|para|pro|ao) (?:mim|(?:o )?(?:meu\b|usu[áa]rio))\b'
                    r'|\b(?:faz|fa[çc]a|d[áa]|fazer|dar) uma (?:liga[çc][ãa]o|chamada) (?:pra|para|ao) (?:mim|(?:o )?usu[áa]rio)\b')
PARAMETROS = {'type': 'object', 'properties': {
    'recado': {'type': 'string', 'description': 'O que vai ser falado, em uma ou duas frases, com o que importa primeiro.'}}, 'required': ['recado']}


async def ferramenta(args: dict, ctx=None) -> str:
    recado = str(args.get('recado') or '').strip()
    if whatsapp.privado_aqui(recado, ctx):
        return ('Não liguei: tem algo privado nesta conversa, e o recado passaria por um servidor de fora. Diga isso a ele.')
    if not recado:
        return 'Falta o recado.'
    if not ligado():
        return 'Não liguei. A ligação ainda não está ativada: ele ativa em Configurações → Celular e servidor.'
    from . import agentes
    laco = agentes.laco  # o do servidor: a sessão do Claude roda noutro, que pode fechar com a ligação no meio
    if laco is not None and laco.is_running() and laco is not asyncio.get_running_loop():
        return await asyncio.wrap_future(asyncio.run_coroutine_threadsafe(_sair(recado), laco))
    return await _sair(recado)


async def _sair(recado: str) -> str:
    """O que dá errado aparece nos primeiros segundos; a ligação em si segue sozinha."""
    tarefa = no_fundo(recado)
    await asyncio.wait({tarefa}, timeout=ESPIA)
    if tarefa.done() and (e := tarefa.exception()):
        return f'Não liguei. {e}'
    return 'A ligação está saindo pro usuário agora.'
