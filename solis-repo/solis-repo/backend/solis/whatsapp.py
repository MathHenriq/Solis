"""O Solis manda mensagem no WhatsApp do usuário (31/12/2026).

Pela API oficial da Meta (a Cloud API): as que ligam no WhatsApp pessoal por fora (Baileys, whatsapp-web.js) quebram os
termos, e o risco é perder o número. A conta grátis vem com um número de teste, que manda sem cartão de crédito pra até
cinco números confirmados. Pra um usuário só, basta.

- **Só pra ele.** O destino é o número guardado aqui, nunca um que o cérebro escolha: por isso não pede cartão.
- **O modelo de mensagem.** Fora das 24 h depois de uma mensagem dele, a Meta só entrega um texto aprovado antes, com
  lacunas. O Solis cria o `solis_aviso` sozinho ao ligar, e a Meta o revisa. A lacuna não aceita quebra de linha.
- **O número de teste vence** em uns 90 dias (31/12/2026: a Meta não diz na documentação, quem usa diz). É de testar; pra
  ficar, um número só do Solis, que a Meta cobra por mensagem (R$ 0,035 as de utilidade no Brasil). O código é o mesmo.
- **O privado não vai.** O texto passa pelos servidores da Meta (o Web Push, ao contrário, vai cifrado até o celular).
- **"Aceita" não é "chegou".** A Meta responde na hora que aceitou; a entrega ela só conta por um endereço público, que
  o PC não tem. Por isso o teste pergunta se chegou, e há a outra forma do número: muitos do Brasil estão no WhatsApp
  sem o nono dígito.
"""
from __future__ import annotations

import datetime as dt
import logging
import re

import httpx

from . import banco, cofre, guardiao

log = logging.getLogger('solis.whatsapp')

AJUSTE = 'whatsapp'
# A mais nova (04/11/2026). Um app novo só chama a versão que era a atual no primeiro uso dele, ou posterior: a de trás seria recusada.
META = 'https://graph.facebook.com/v27.0'
PRAZO = httpx.Timeout(15.0, connect=8.0)
MODELO, LINGUA = 'solis_aviso', 'pt_BR'
CORPO = 'Aviso do seu Solis: {{1}}\n\n{{2}}\n\nVocê ligou estes avisos nas configurações do Solis.'
EXEMPLO = ['Reunião às 15h', 'Daqui a 10 minutos, na sala 2.']
# O resumo do dia (diario.py) tem o próprio modelo: a lacuna não quebra linha, o texto fixo em volta dela sim.
RESUMO = 'solis_resumo'
CORPO_RESUMO = ('Resumo do seu Solis, {{1}}.\n\n*Feito*\n{{2}}\n\n*Em andamento*\n{{3}}\n\n*Deu errado*\n{{4}}\n\n*Esperando você*\n{{5}}\n\n'
                'Este resumo chega uma vez por dia. A hora se muda nas configurações do Solis.')
EXEMPLO_RESUMO = ['31/12', 'Respondi 12 vezes em 3 conversas • Rodei a tarefa agendada "Notícias"', 'nada', 'O site da loja caiu 1 vez, 12 min no total', '1 tarefa sua passou do prazo']
LINHAS_RESUMO = (400, 120, 160, 120)  # letras de cada lacuna: o corpo inteiro cabe em 1.024
TITULO_MAX, PARTE, PARTES_MAX = 60, 800, 4  # o corpo inteiro cabe em 1.024 letras
TETO_DIA = 60  # os avisos sozinhos num dia: uma automação em círculo não vira conta
QUAIS = {'agenda': 'Compromissos e tarefas na hora', 'ok': 'Quando algo espera o seu ok', 'trabalho': 'Quando um trabalho termina',
         'falha': 'Quando algo cai ou dá errado'}
TESTE_VALE = 90  # dias: o número de teste da Meta vence, e ele renova ou cria outro lá
_transporte: httpx.AsyncBaseTransport | None = None  # os testes trocam
_da_conversa: set[int] = set()  # onde a ferramenta já mandou: o aviso do fim não repete


class NaoFoi(Exception):
    """O motivo, em palavras pra ele. `para`: tentar de novo sozinho não adianta."""

    def __init__(self, motivo: str, codigo: int = 0, para: bool = False):
        super().__init__(motivo)
        self.codigo, self.para = codigo, para


# — O que está guardado ————————————————————————————————————————————————————————————————————————————————————————————
def _ler() -> dict:
    return banco.ajuste(AJUSTE) or {}


def _guardar(**muda) -> dict:
    d = {**_ler(), **muda}
    banco.guardar_ajuste(AJUSTE, d)
    return d


def ligado() -> bool:
    return bool(_ler().get('chave'))


def _numero(d: dict) -> str:
    n = cofre.abrir(d['numero'])
    return '' if n == cofre.ILEGIVEL else n


def estado() -> dict:
    """Pra tela: nunca a chave, e do número só o fim."""
    d = _ler()
    if not d.get('chave'):
        return {'ligado': False, 'quais': QUAIS}
    return {'ligado': True, 'quais': QUAIS, 'escolhidos': d.get('escolhidos', list(QUAIS)), 'numero': _numero(d)[-4:],
            'de': d.get('de', ''), 'vence': vence(d), 'modelo': d.get('modelo', ''), 'categoria': d.get('categoria', ''), 'erro': d.get('erro', ''),
            'no_mes': (d.get('mandadas') or {}).get('mes', {}).get(f'{dt.date.today():%Y-%m}', 0)}


def vence(d: dict) -> str:
    """O dia em que o número de teste deve vencer (vazio: não é o de teste)."""
    return (dt.date.fromisoformat(d['desde']) + dt.timedelta(days=TESTE_VALE)).isoformat() if d.get('de_teste') and d.get('desde') else ''


def notas(agora: dt.datetime) -> list[dict]:
    """Pro sino (notas.py): o número de teste está pra vencer."""
    if not (dia := vence(_ler())) or (falta := (dt.date.fromisoformat(dia) - agora.date()).days) > 10:
        return []
    quando = f'vence por volta de {dt.date.fromisoformat(dia):%d/%m}' if falta >= 0 else 'já deve ter vencido'
    return [{'chave': f'whatsapp:vence:{dia}', 'quem': 'solis', 'texto':
             f'O número de teste da Meta, que manda as suas mensagens, {quando}. Renove na Meta, em API Setup, ou ligue um número só do Solis.'}]


def desligar() -> None:
    banco.apagar_ajuste(AJUSTE)


def escolher(quais: list[str]) -> None:
    if ligado():
        _guardar(escolhidos=[q for q in QUAIS if q in quais])


# — A Meta —————————————————————————————————————————————————————————————————————————————————————————————————————————
_MOTIVOS = {
    190: ('A Meta recusou a chave: ela venceu ou foi trocada. Gere uma que não vence e ligue de novo.', True),
    10: ('A chave não tem a permissão whatsapp_business_messaging.', True),
    200: ('A chave não tem a permissão do WhatsApp (whatsapp_business_messaging e whatsapp_business_management).', True),
    131030: ('O seu número não está na lista do número de teste. Na Meta, em API Setup, adicione ele no campo "To" e confirme o código.', True),
    131031: ('A Meta travou a conta do WhatsApp Business. O motivo aparece no painel dela.', True),
    131042: ('A Meta pede uma forma de pagamento pra este número.', True),
    131026: ('A Meta não consegue entregar pra este número.', True),
    133010: ('O número que manda não está mais ativo na Meta. O de teste vence em uns 90 dias: renove ou crie outro em API Setup, e ligue de novo.', True),
    132001: ('O modelo de mensagem ainda não foi aprovado pela Meta.', False),
    132015: ('A Meta pausou o modelo de mensagem do Solis.', False),
    132016: ('A Meta desativou o modelo de mensagem do Solis.', True),
}


async def _chamar(metodo: str, caminho: str, chave: str, **pedido) -> dict:
    try:
        async with httpx.AsyncClient(timeout=PRAZO, transport=_transporte) as c:
            r = await c.request(metodo, f'{META}/{caminho}', headers={'Authorization': f'Bearer {chave}'}, **pedido)
    except httpx.HTTPError as e:
        raise NaoFoi('A Meta não respondeu. Confira a internet.') from e
    try:
        volta = r.json()
    except ValueError:
        volta = {}
    if r.is_success and 'error' not in volta:
        return volta
    erro = volta.get('error') or {}
    codigo = int(erro.get('code') or 0)
    dela = str((erro.get('error_data') or {}).get('details') or erro.get('error_user_msg') or erro.get('message') or f'erro {r.status_code}')[:300]
    dela = re.sub(r'\d{8,}', '…', dela)  # o número dele não vai pro registro nem pra tela
    log.warning('whatsapp: a Meta recusou %s: %s %s', caminho.rsplit('/', 1)[-1], codigo, dela)
    motivo, para = _MOTIVOS.get(codigo, (f'A Meta recusou: {dela}', False))
    raise NaoFoi(motivo, codigo, para)


async def _modelo(conta: str, chave: str, nome: str = MODELO, corpo: str = CORPO, exemplo: list[str] = EXEMPLO) -> dict:
    """O estado do modelo de mensagem na Meta (`APPROVED`, `PENDING`, `REJECTED`...). Se não existe, o Solis cria."""
    volta = await _chamar('GET', f'{conta}/message_templates', chave, params={'name': nome, 'fields': 'name,status,category,language'})
    for m in volta.get('data', []):
        if m.get('name') == nome and m.get('language') == LINGUA:
            return {'modelo': m.get('status', ''), 'categoria': m.get('category', '')}
    novo = await _chamar('POST', f'{conta}/message_templates', chave, json={
        'name': nome, 'language': LINGUA, 'category': 'UTILITY',
        'components': [{'type': 'BODY', 'text': corpo, 'example': {'body_text': [exemplo]}}]})
    return {'modelo': novo.get('status', 'PENDING'), 'categoria': novo.get('category', 'UTILITY')}


def _so_digitos(texto: str) -> str:
    return re.sub(r'\D', '', texto)


def numero_certo(dito: str) -> str:
    """O número com o país, só dígitos: "(11) 91234-5678" vira 5511912345678."""
    n = _so_digitos(dito).lstrip('0')
    if len(n) in (10, 11) and not dito.strip().startswith('+'):
        n = '55' + n
    if not 11 <= len(n) <= 15:
        raise NaoFoi('Esse número não parece completo. Escreva com o DDD, como (11) 91234-5678.')
    return n


def outra_forma(n: str) -> str:
    """O mesmo celular do Brasil com e sem o nono dígito. Vazio: não há outra forma."""
    if not n.startswith('55'):
        return ''
    if len(n) == 13 and n[4] == '9':
        return n[:4] + n[5:]
    return n[:4] + '9' + n[4:] if len(n) == 12 and n[4] in '6789' else ''


async def ligar(chave: str, telefone: str, conta: str, numero: str) -> dict:
    """Confere tudo na Meta antes de guardar: a chave, o número que manda e o modelo de mensagem. Já ligado, o campo vazio
    fica como estava: quando a chave vence, só ela muda; quando troca o número que manda, a chave fica."""
    antes = _ler() if ligado() else {}
    chave, telefone, conta = chave.strip() or (cofre.abrir(antes['chave']) if antes else ''), _so_digitos(telefone) or antes.get('telefone', ''), _so_digitos(conta) or antes.get('conta', '')
    n = _numero(antes) if antes and not numero.strip() else numero_certo(numero)
    if not (chave and telefone and conta):
        raise NaoFoi('Faltou um dos campos.')
    try:
        de = await _chamar('GET', telefone, chave, params={'fields': 'display_phone_number,verified_name'})
    except NaoFoi as e:
        raise NaoFoi('A Meta não achou esse Phone number ID com essa chave.') if e.codigo == 100 else e
    try:
        modelo = await _modelo(conta, chave)
    except NaoFoi as e:
        raise NaoFoi('A Meta não achou esse WhatsApp Business Account ID com essa chave.') if e.codigo == 100 else e
    visto = _so_digitos(de.get('display_phone_number', ''))
    _guardar(chave=cofre.selar(chave), telefone=telefone, conta=conta, numero=cofre.selar(n), de=de.get('display_phone_number', ''),
             de_teste=visto.startswith('1555') or de.get('verified_name') == 'Test Number',
             desde=antes['desde'] if antes.get('telefone') == telefone and antes.get('desde') else dt.date.today().isoformat(),
             resumo='', escolhidos=antes.get('escolhidos', list(QUAIS)), erro='', parado=False, **modelo)
    log.info('whatsapp ligado; o modelo está %s', modelo['modelo'])
    return estado()


# — O texto ————————————————————————————————————————————————————————————————————————————————————————————————————————
def numa_linha(texto: str) -> str:
    """A lacuna do modelo não aceita quebra de linha nem quatro espaços seguidos: a lista vira "a • b • c"."""
    saida = ''
    for linha in re.sub(r'```\w*|`', '', texto).splitlines():
        item = re.match(r'\s*(?:[-*•]|\d+[.)])\s', linha)
        limpa = re.sub(r'^\s*(?:#{1,6}\s+|>\s?|[-*•]\s+(?:\[[ x]\]\s*)?)', '', linha)
        limpa = re.sub(r'\*\*(.+?)\*\*', r'*\1*', limpa)
        limpa = re.sub(r'\[([^\]]+)\]\((https?://[^)\s]+)\)', r'\1 (\2)', limpa)
        limpa = ' '.join(limpa.split())
        if not limpa or re.fullmatch(r'[-|:\s*_]+', limpa):
            continue
        junta = '' if not saida else ' • ' if item else ' ' if saida[-1] in '.!?:;,' else ' • '
        saida += junta + limpa
    return saida


def em_partes(texto: str) -> list[str]:
    """Pedaços que cabem na lacuna, cortados numa frase ou num item. O que passar de PARTES_MAX fica no Solis."""
    partes = []
    while texto and len(partes) < PARTES_MAX:
        if len(texto) <= PARTE:
            return [*partes, texto]
        corte = max(texto.rfind(s, PARTE // 2, PARTE) for s in (' • ', '. ', '! ', '? '))
        if corte < 0:
            corte = max(texto.rfind(' ', PARTE // 2, PARTE), PARTE // 2)
        partes.append(texto[:corte + 1].rstrip(' •'))
        texto = texto[corte + 1:].lstrip(' •')
    if texto:
        partes[-1] = partes[-1][:PARTE - 30].rsplit(' ', 1)[0] + '… (o resto está no Solis)'
    return partes


# — Mandar —————————————————————————————————————————————————————————————————————————————————————————————————————————
async def _uma(d: dict, numero: str, modelo: dict) -> str:
    volta = await _chamar('POST', f'{d["telefone"]}/messages', cofre.abrir(d['chave']), json={
        'messaging_product': 'whatsapp', 'recipient_type': 'individual', 'to': numero, 'type': 'template', 'template': modelo})
    return str(((volta.get('contacts') or [{}])[0]).get('wa_id') or '')


def _preenchido(titulo: str, texto: str) -> dict:
    return {'name': MODELO, 'language': {'code': LINGUA}, 'components': [
        {'type': 'body', 'parameters': [{'type': 'text', 'text': titulo}, {'type': 'text', 'text': texto}]}]}


def _contar(quantas: int, sozinho: bool) -> None:
    ja, hoje = _ler().get('mandadas') or {}, dt.date.today()
    mes = f'{hoje:%Y-%m}'
    dia = ja['dia'] if (ja.get('dia') or {}).get('de') == hoje.isoformat() else {'de': hoje.isoformat(), 'n': 0}
    dia['n'] += quantas if sozinho else 0
    _guardar(mandadas={'dia': dia, 'mes': {mes: (ja.get('mes') or {}).get(mes, 0) + quantas}})


async def _aprovado() -> bool:
    d = _ler()
    if d.get('modelo') != 'APPROVED':
        d = _guardar(**await _modelo(d['conta'], cofre.abrir(d['chave'])))
    return d['modelo'] == 'APPROVED'


async def mandar_resumo(quando: str, secoes: list[str], nomes: list[str]) -> int:
    """O resumo do dia, com um título por seção. Enquanto a Meta não aprova o modelo dele, vai como um aviso comum."""
    d = _ler()
    if not d.get('chave'):
        raise NaoFoi('O WhatsApp não está ligado. Liga em Configurações → Celular e servidor.', para=True)
    secoes = [numa_linha(guardiao.sem_chaves(s)) for s in secoes]
    try:
        if d.get('resumo') != 'APPROVED':
            d = _guardar(resumo=(await _modelo(d['conta'], cofre.abrir(d['chave']), RESUMO, CORPO_RESUMO, EXEMPLO_RESUMO))['modelo'])
        if d['resumo'] == 'APPROVED':
            curtas = [s if len(s) <= n else s[:n - 1].rsplit(' ', 1)[0].rstrip(' •,;:') + '…' for s, n in zip(secoes, LINHAS_RESUMO)]
            await _uma(d, _numero(d), {'name': RESUMO, 'language': {'code': LINGUA}, 'components': [
                {'type': 'body', 'parameters': [{'type': 'text', 'text': x} for x in (quando, *curtas)]}]})
            _contar(1, True)
            _guardar(erro='', parado=False)
            return 1
    except NaoFoi as e:
        if e.para:
            _guardar(erro=str(e), parado=True)
            raise
        log.warning('whatsapp: o modelo do resumo não serviu (%s): vai como aviso', e)
    return await mandar('\n'.join(f'- {n}: {s}' for n, s in zip(nomes, secoes) if s != 'nada'), f'resumo de {quando}', sozinho=True)


async def mandar(texto: str, titulo: str = 'mensagem', sozinho: bool = False) -> int:
    """Manda pro número dele. Devolve em quantas mensagens foi; levanta NaoFoi com o motivo."""
    d = _ler()
    if not d.get('chave'):
        raise NaoFoi('O WhatsApp não está ligado. Liga em Configurações → Celular e servidor.', para=True)
    limpo = numa_linha(guardiao.sem_chaves(texto))
    if not limpo:
        raise NaoFoi('A mensagem está vazia.')
    try:
        pronto = await _aprovado()
    except NaoFoi as e:
        _guardar(erro=str(e), parado=e.para)
        raise
    if not pronto:
        raise NaoFoi({'REJECTED': 'A Meta recusou o modelo de mensagem do Solis.', 'PAUSED': 'A Meta pausou o modelo de mensagem do Solis.'}.get(
            _ler().get('modelo', ''), 'A Meta ainda está revisando o modelo de mensagem do Solis. Costuma levar de minutos a um dia.'))
    try:
        numero, partes = _numero(d), em_partes(limpo)
        titulo = numa_linha(titulo)[:TITULO_MAX] or 'mensagem'
        for n, parte in enumerate(partes, 1):
            cabeca = titulo if len(partes) == 1 else f'{titulo} ({n}/{len(partes)})'
            try:
                await _uma(d, numero, _preenchido(cabeca, parte))
            except NaoFoi as e:
                # A lista do número de teste pode ter o número dele na outra forma (sem o nono dígito).
                if e.codigo != 131030 or n > 1 or not (outra := outra_forma(numero)):
                    raise
                await _uma(d, outra, _preenchido(cabeca, parte))
                numero = outra
                _guardar(numero=cofre.selar(outra))
            _contar(1, sozinho)
    except NaoFoi as e:
        _guardar(erro=str(e), parado=e.para)
        raise
    _guardar(erro='', parado=False)
    return len(partes)


async def testar(outra: bool = False) -> dict:
    """A mensagem de teste. `outra`: a de antes não chegou, tenta o número na outra forma. Com o modelo em revisão, vai o
    "hello_world" da Meta, em inglês, que já nasce aprovado e só sai de número de teste."""
    d = _ler()
    if not d.get('chave'):
        raise NaoFoi('O WhatsApp não está ligado.')
    if outra:
        if not (n := outra_forma(_numero(d))):
            raise NaoFoi('Este número só tem uma forma. Confira se ele está certo e na lista da Meta.')
        d = _guardar(numero=cofre.selar(n))
    try:
        pronto = await _aprovado()
        como = _preenchido('teste', 'Se você está lendo isto, o Solis já consegue te mandar mensagem.') if pronto else {
            'name': 'hello_world', 'language': {'code': 'en_US'}}
        try:
            await _uma(d, _numero(d), como)
        except NaoFoi as e:
            if e.codigo != 131030 or outra or not (n := outra_forma(_numero(d))):
                raise
            await _uma(d, n, como)
            _guardar(numero=cofre.selar(n))
        _contar(1, False)
    except NaoFoi as e:
        _guardar(erro=str(e), parado=e.para)
        raise
    _guardar(erro='', parado=False)
    return {**estado(), 'em_ingles': not pronto}


async def avisar(titulo: str, texto: str, tipo: str = 'trabalho', conversa: int | None = None) -> bool:
    """O aviso que o Solis manda sozinho (avisos.mostrar). Nunca levanta: o aviso do Windows não pode cair por causa deste.
    O que não vai se resolver sozinho (a chave venceu) para as tentativas e vira uma nota no sino."""
    d = _ler()
    if not d.get('chave') or d.get('parado') or tipo not in d.get('escolhidos', QUAIS):
        return False
    if conversa in _da_conversa:
        _da_conversa.discard(conversa)
        return False
    dia = (d.get('mandadas') or {}).get('dia') or {}
    if dia.get('de') == dt.date.today().isoformat() and dia.get('n', 0) >= TETO_DIA:
        log.warning('whatsapp: o teto de %d avisos do dia acabou', TETO_DIA)
        return False
    try:
        return await mandar(texto, titulo, sozinho=True) > 0
    except NaoFoi as e:
        log.warning('whatsapp: o aviso não foi: %s', e)
        if e.para:
            banco.guardar_nota(f'whatsapp:{e.codigo}:{dt.date.today()}', 'solis', f'Parei de mandar no WhatsApp. {e}')
        return False
    except Exception:  # noqa: BLE001
        log.exception('o aviso pelo WhatsApp quebrou')
        return False


# — A ferramenta, pra qualquer cérebro —————————————————————————————————————————————————————————————————————————————
DESCRICAO = ('Manda uma mensagem no WhatsApp do próprio usuário, quando ele pedir ("me manda no WhatsApp", "manda isso no meu zap"). Mande o conteúdo '
             'pronto e inteiro, não um aviso de que ele existe. Só vai pro número dele: não serve pra escrever a outra pessoa.')
# "Me manda no zap", "manda isso no meu WhatsApp"; e só "whats" com um verbo de mandar perto.
QUANDO = re.compile(r'(?i)\b(?:mand\w+|envi\w+|encaminh\w+|pass[ae]r?|avis[ae]\w*|receb\w+|chega\w*)\b.{0,80}\b(?:whats ?app|whats|wpp|zap(?:zap)?)\b'
                    r'|\b(?:whats ?app|whats|wpp|zap(?:zap)?)\b.{0,80}\b(?:mand\w+|envi\w+|encaminh\w+)\b')
PARAMETROS = {'type': 'object', 'properties': {
    'texto': {'type': 'string', 'description': 'O que ele vai ler, em texto simples.'},
    'titulo': {'type': 'string', 'description': 'Do que se trata, em até 6 palavras.'}}, 'required': ['texto']}


def privado_aqui(texto: str, ctx) -> bool:
    """A conversa tem algo privado; ou quem escreve lê o privado (o PC, ou um cérebro que ele liberou) e o texto traz saúde,
    dinheiro ou documento que não estava no pedido dele. "Me manda no zap: comprar remédio" é ele quem está dizendo."""
    from . import memoria, psia
    conversa = getattr(ctx, 'conversa', None)
    if conversa is not None and banco.tem_privada(conversa):
        return True
    if getattr(ctx, 'privado', False):
        return bool(memoria.SENSIVEL.search(texto))
    if not psia.le_privado(getattr(ctx, 'cerebro', '')):
        return False
    pedido = next((m['texto'].lower() for m in reversed(banco.mensagens(conversa)) if m['papel'] == 'pessoa'), '') if conversa is not None else ''
    return any(a.group().lower() not in pedido for a in memoria.SENSIVEL.finditer(texto))


async def ferramenta(args: dict, ctx=None) -> str:
    conversa, texto = getattr(ctx, 'conversa', None), str(args.get('texto') or '')
    if privado_aqui(texto, ctx):
        return ('Não mandei: tem algo privado nesta conversa, e o WhatsApp passa pelos servidores da Meta. Diga isso a ele; o que não for privado '
                'ele pode pedir numa conversa nova.')
    try:
        n = await mandar(texto, str(args.get('titulo') or 'mensagem'))
    except NaoFoi as e:
        from . import telegram
        if telegram.ligado() and not (r := await telegram.ferramenta(args, ctx)).startswith('Não'):
            return f'Mandei no Telegram dele, e não no WhatsApp: {e} Diga isso a ele.'
        return f'Não mandei. {e}'
    if conversa is not None:
        _da_conversa.add(conversa)
    return 'Mandado no WhatsApp do usuário' + (f', em {n} mensagens.' if n > 1 else '.')
