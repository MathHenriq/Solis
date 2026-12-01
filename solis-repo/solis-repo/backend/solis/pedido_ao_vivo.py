"""O modo Pedido ao vivo (22/11/2026): "Solis, ..." respondido fala pra fala pelo
Gemini Live, com as ferramentas do Solis, sem o caminho escuta → texto → cérebro
→ voz.

Medido no comparativo (design/testar-live-ferramentas.py): o gemini-3.1-flash-live
acertou 8 de 8 com o primeiro som em 1,9 s (1,2 s sem ferramenta); o caminho de
hoje leva 2,75 s, e 3 a 5 s com pesquisa.

Decisão do Matheus ("Sim, conferindo antes"): o privado é conferido no PC antes
de qualquer coisa ir pro Google. E medido (22/11/2026): o Gemini ouve o áudio no
ritmo da fala — mandado de uma vez no fim (o único jeito de conferir antes),
custava o tempo da própria fala a mais (2,0 a 3,3 s até o primeiro som); o
texto já conferido entrando e a voz saindo, 0,8 a 1,1 s. Então vai o TEXTO: a
escuta acha o fim do pedido, o Whisper transcreve como sempre (transcricao.escuta,
que guarda o privado no PC), o Solis confere, e só o que não é privado vai pra
sessão do Gemini — que já estava aberta desde o "Solis". Nenhum áudio dele sai
pro Google. O privado, a falha e o fim da faixa grátis seguem pelo caminho de hoje.

Ao vivo vão só as ferramentas que não pedem cartão (cotação, clima, jogos, datas,
lembrete, agenda, a busca). Abrir programa, arquivos, skills, ajudantes: o
Gemini chama passar_pro_solis, e o pedido segue pelo caminho de hoje, com os
cartões. Nenhuma função some (as funções são do Solis, não do cérebro)."""
from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import time
from dataclasses import dataclass, field

from . import aprovacoes, banco, corpo, memoria, ollama, web
from .etapas import MUDA

log = logging.getLogger('solis.pedido_ao_vivo')

MODELO = os.environ.get('SOLIS_PEDIDO_MODELO', 'gemini-3.1-flash-live-preview')
LIGADO = os.environ.get('SOLIS_PEDIDO_AO_VIVO', '1') != '0'
PASSAR = 'passar_pro_solis'
# Sem o primeiro som em tanto tempo depois do fim da fala (sem ferramenta
# rodando), o pedido segue pelo caminho de hoje.
PRIMEIRO_MAX_S = 6.0
TUDO_MAX_S = 45.0
HISTORICO = 8

# A sessão quente (01/12/2026). Medido (design/medir-pedido-ao-vivo.py): abrir a
# sessão leva ~0,5 s (a conexão; montar as ferramentas, 0,01 s), e no primeiro
# pedido depois de ligar, 2,2 a 3,0 s (a biblioteca do Google carregando). No
# "Solis, ..." dito de uma vez, a abertura começava no fim da frase e entrava
# inteira na espera. Agora uma sessão fica aberta enquanto a escuta está ligada
# (main.escuta), e é trocada depois de cada uso e antes de QUENTE_S: o Google
# encerra a sessão parada por volta dos 10 min. A hora e a conversa vão no
# pedido (contexto), não na abertura, pra não envelhecer. PROVISÓRIO: medir se
# as aberturas seguidas pesam na cota grátis do Gemini.
QUENTE_S = 8 * 60

# Os dados de agora: o que se pergunta todo dia e fica velho rápido, buscado em
# segundo plano e entregue junto com o pedido — o Gemini responde sem chamar a
# ferramenta. Medido: com a ferramenta, só o vai e volta (decidir chamar e voltar
# a falar) custava ~1,4 s, contra ~0,8 s sem ferramenta. A cotação (AwesomeAPI,
# ~0,2 s) é buscada de novo a cada COTACAO_S, e só vale até COTACAO_VALE_S.
COTACAO_S = 5 * 60
COTACAO_VALE_S = 15 * 60
_cotacao: tuple[str, float] | None = None
_tarefas: set = set()

SISTEMA = (
    'Você é o Solis, o assistente pessoal do Matheus. Ele te chamou pela voz ("Solis, ...") e a sua resposta '
    'vai ser FALADA. Fale em português do Brasil como um assistente competente respondendo em voz alta: direto '
    'ao ponto, natural, em uma a três frases curtas, com a informação que ele pediu. Números em algarismos. O que '
    'você já sabe (fatos, definições, contas) responda direto, sem ferramenta. Use as ferramentas do Solis: '
    'cotação, clima, jogos de um time e conta com datas pelas próprias; lembrete, compromisso e agenda pelas '
    'deles; outra informação de hoje (notícia, preço, o que está em alta), busque com WebFetch num endereço de '
    'busca (https://www.google.com/search?q=...). Pra abrir programa, rodar comando, mexer em arquivo, usar uma '
    'skill, um ajudante, um conector, agendar uma tarefa ou controlar a tela, chame passar_pro_solis com o pedido '
    'e não diga mais nada: o Solis faz pelo caminho completo. Nunca diga que fez algo que a ferramenta não fez.'
)


class Falhou(Exception):
    """O Gemini não respondeu (sem chave, limite, caiu, demorou): o caminho de hoje responde."""


@dataclass
class Resultado:
    fala: str = ''           # o que ele pediu (o texto conferido)
    disse: str = ''          # o que o Solis respondeu (a transcrição da voz)
    passar: str | None = None  # o pedido que vai pelo caminho de hoje (passar_pro_solis)
    ferramentas: list[str] = field(default_factory=list)
    primeiro_som: float | None = None  # segundos do fim da fala até o primeiro som da resposta
    aviso: float | None = None  # segundos até o "Deixa eu ver." da pesquisa (aviso_da_pesquisa)


def ferramentas(c: corpo.Corpo, specs: list[dict]) -> list[dict]:
    """As do kit da voz que não pedem cartão, e o passar_pro_solis."""
    livres = [s for s in specs if s['function']['name'] != corpo.MAIS and (
        s['function']['name'] in aprovacoes.LIVRES
        or (s['function']['name'].startswith(corpo.SOLIS) and s['function']['name'] not in aprovacoes.SOLIS_PEDEM))]
    livres.append({'type': 'function', 'function': {
        'name': PASSAR,
        'description': 'Passa o pedido pro Solis fazer pelo caminho completo (com os cartões de aprovação): abrir '
                       'programa, rodar comando, arquivos, skills, ajudantes, conectores, tarefa agendada, a tela.',
        'parameters': {'type': 'object', 'required': ['pedido'],
                       'properties': {'pedido': {'type': 'string', 'description': 'O pedido dele, como ele disse.'}}}}})
    return livres


def base(quem: str = 'solis', entrou: bool = False) -> str:
    """O que vai na abertura da sessão e não envelhece em minutos: quem ele é (e
    a personalidade que responde, personalidades.py) e o que o Solis sabe do
    Matheus (só o que não é privado)."""
    from . import personalidades
    memorias = [m for m in banco.memorias() if not m.get('privada')]
    # Sem a linha da hora do bloco das memórias: a hora vai no pedido (contexto).
    sabe = re.sub(r'^Agora: [^\n]*\n*', '', ollama.contexto(memorias))
    partes = [SISTEMA + personalidades.nota(personalidades.de(quem), entrou), sabe]
    return '\n\n'.join(p for p in partes if p)


def contexto(conversa: int | None) -> str:
    """O que vai junto com cada pedido: a hora, os dados de agora e o fim da
    conversa (só o que não é privado)."""
    from . import personalidades
    agora = time.localtime()
    partes = [f'Agora: {ollama.DIAS[agora.tm_wday]}, ' + time.strftime('%d/%m/%Y, %H:%M', agora) + '.']
    if _cotacao is not None and time.monotonic() - _cotacao[1] < COTACAO_VALE_S:
        partes.append('Cotação de agora, direto da fonte (exata: responda com ela, sem chamar a ferramenta, '
                      'a não ser que ele pergunte de outra moeda):\n' + _cotacao[0])
    if conversa is not None:
        msgs = [m for m in banco.mensagens(conversa) if not m.get('privada')][-HISTORICO:]
        if msgs:
            partes.append('A conversa até agora:\n' + '\n'.join(
                f'{personalidades.quem_disse(m)}: {m["texto"]}' for m in msgs))
    return '\n\n'.join(partes)


def sistema(conversa: int | None, quem: str = 'solis', entrou: bool = False) -> str:
    """Tudo junto (a base e o contexto), como era antes da sessão quente."""
    return base(quem, entrou) + '\n\n' + contexto(conversa)


def atualizar_dados() -> None:
    """Busca em segundo plano o que ficou velho (a cotação), sem esperar."""
    if _cotacao is not None and time.monotonic() - _cotacao[1] < COTACAO_S:
        return

    async def buscar() -> None:
        global _cotacao
        from . import dados_ao_vivo
        try:
            _cotacao = (await dados_ao_vivo.cotacao('dolar, euro'), time.monotonic())
        except Exception as e:  # noqa: BLE001 — sem a cotação, ele chama a ferramenta como antes
            log.info('pedido ao vivo: a cotação de agora não veio (%s)', e)

    _solto(buscar())


async def aviso_da_pesquisa(quem: str) -> bytes | None:
    """O "Deixa eu ver." (fala.FRASES, a frase gravada na voz de quem responde) em
    PCM 24 kHz, como a voz do Gemini chega na tela.

    No caminho de hoje a tela fala essa frase quando a pesquisa começa (desde
    22/11/2026). Ao vivo, era silêncio do pedido até a resposta: medido em
    01/12/2026, 2,7 a 4,4 s nas pesquisas. Agora ela sai assim que o Gemini pede
    a busca, se ele ainda não disse nada.

    Só a que já está gravada (fala.gravar_frases grava ao ligar; a de uma
    personalidade, na primeira vez que ela pesquisa pelo caminho de hoje): gerar
    aqui atrasaria a abertura e gastaria a voz grátis (10 falas por dia) a cada
    sessão nova, se a geração falhasse. Sem ela, o silêncio de antes."""
    from . import conversa_voz, fala
    try:
        gravada = await asyncio.to_thread(fala.frase_do_disco, 'pesquisa', quem)
        return (await asyncio.to_thread(conversa_voz.pcm24, gravada[0])) if gravada else None
    except Exception as e:  # noqa: BLE001 — sem a frase, o silêncio de antes
        log.info('pedido ao vivo: sem o aviso da pesquisa (%s)', e)
        return None


def _solto(coro) -> None:
    """Roda em segundo plano, sem esperar (e sem a tarefa sumir no meio)."""
    tarefa = asyncio.ensure_future(coro)
    _tarefas.add(tarefa)
    tarefa.add_done_callback(_tarefas.discard)


def quente(sessao, conversa: int | None, quem: str) -> bool:
    """A sessão aberta serve pra este pedido: a mesma conversa e a mesma voz,
    sem a apresentação de uma personalidade, abriu sem erro e não passou de
    QUENTE_S."""
    if sessao is None or getattr(sessao, 'quem', None) != quem or getattr(sessao, 'conversa', None) != conversa:
        return False
    if getattr(sessao, 'entrou', False):
        return False
    abrindo = getattr(sessao, '_abrindo', None)
    if abrindo is not None and abrindo.done() and (abrindo.cancelled() or abrindo.exception() is not None):
        return False
    return time.monotonic() - getattr(sessao, 'aberta_em', time.monotonic()) < QUENTE_S


def _cliente():
    from google import genai
    from google.genai import types

    from . import apis
    chave = apis._chave_de('gemini')
    if not chave:
        raise Falhou('sem a chave do Gemini')
    return genai.Client(api_key=chave, http_options=types.HttpOptions(api_version='v1beta'))


def disponivel() -> bool:
    from . import apis, conversa_voz
    return LIGADO and apis.tem_chave('gemini') and not conversa_voz.gemini_descansando()


class Sessao:
    """Uma sessão do Gemini Live pra um pedido: aberta quando a escuta ouve o
    "Solis" (`abrir`, em segundo plano: enquanto ele fala, ela conecta) e usada
    quando o pedido acaba (`responder`). `fechar` sempre."""

    def __init__(self, conversa: int | None, voz: str, etapas=MUDA, quem: str = 'solis', entrou: bool = False):
        # `quem`: a personalidade que responde (a voz dela é `voz`); `entrou`: é a
        # primeira resposta dela agora (ela se apresenta).
        self.conversa, self.voz, self.quem, self.entrou = conversa, voz, quem, entrou
        self.corpo = corpo.Corpo(conversa, etapas, navegar=False, cerebro='gemini-live')
        self.corpo.voz = True
        self._pilha = contextlib.AsyncExitStack()
        self._sessao = None
        self._abrindo: asyncio.Task | None = None
        self.aberta_em = time.monotonic()
        self._busca = False  # a sessão tem a busca (WebFetch) entre as ferramentas
        self._aviso: bytes | None = None  # o "Deixa eu ver." pronto pra tocar

    def abrir(self) -> asyncio.Task:
        if self._abrindo is None:
            self._abrindo = asyncio.ensure_future(self._abrir())
        return self._abrindo

    async def _abrir(self) -> None:
        from google.genai import types
        atualizar_dados()
        specs = ferramentas(self.corpo, await self.corpo.especificacoes())
        self._busca = any(s['function']['name'] == corpo.WEBFETCH for s in specs)
        if self._busca:
            self._aviso = await aviso_da_pesquisa(self.quem)
        cfg = types.LiveConnectConfig(
            response_modalities=['AUDIO'],
            output_audio_transcription=types.AudioTranscriptionConfig(),
            speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=self.voz))),
            system_instruction=base(self.quem, self.entrou),
            tools=[types.Tool(function_declarations=[types.FunctionDeclaration(
                name=s['function']['name'], description=s['function']['description'],
                parameters_json_schema=s['function']['parameters']) for s in specs])],
        )
        self._sessao = await self._pilha.enter_async_context(_cliente().aio.live.connect(model=MODELO, config=cfg))

    async def fechar(self) -> None:
        if self._abrindo is not None and not self._abrindo.done():
            self._abrindo.cancel()
        with contextlib.suppress(Exception):
            await self._pilha.aclose()

    async def responder(self, texto: str, enviar_audio, enviar_texto=None) -> Resultado:
        """Manda o pedido (o texto, já conferido) e devolve o que foi dito. Cada
        pedaço da voz (PCM 24 kHz) vai pra `enviar_audio` assim que chega; o que
        ele já disse (o texto da voz, acumulado), pra `enviar_texto`.
        Falhou se não deu pra responder antes do primeiro som."""
        from google.genai import types
        try:
            await asyncio.wait_for(asyncio.shield(self.abrir()), 10)
        except Exception as e:  # noqa: BLE001 — sem a sessão, o caminho de hoje
            raise Falhou(f'não abriu ({type(e).__name__}: {str(e)[:120]})') from e
        s = self._sessao
        r = Resultado(fala=texto)
        try:
            # A hora, os dados de agora e a conversa vão junto, marcados como do
            # Solis: a sessão pode ter aberto minutos antes (a sessão quente).
            pedido = f'[Contexto do Solis, não é o Matheus falando]\n{contexto(self.conversa)}\n\n' \
                     f'[O que o Matheus pediu]\n{texto}'
            # A conexão com a busca já abre enquanto o Gemini decide se busca
            # (~0,5 s): até 0,3 s a menos quando ele busca (web.aquecer).
            if self._busca:
                _solto(web.aquecer())
            await s.send_client_content(turns=[types.Content(role='user', parts=[types.Part(text=pedido)])],
                                        turn_complete=True)
            fim_fala = time.perf_counter()
            async with asyncio.timeout(TUDO_MAX_S):
                acabou = False
                while not acabou:
                    # O primeiro som tem prazo próprio; com ferramenta rodando, ela é que conta.
                    prazo = None if r.primeiro_som is not None else PRIMEIRO_MAX_S
                    async with asyncio.timeout(prazo):
                        async for msg in s.receive():
                            if msg.tool_call:
                                chamadas = msg.tool_call.function_calls or []
                                nomes = {fc.name for fc in chamadas}
                                # Vai pesquisar e ainda não disse nada: "Deixa eu ver."
                                if (corpo.WEBFETCH in nomes and PASSAR not in nomes and self._aviso
                                        and r.primeiro_som is None and r.aviso is None):
                                    r.aviso = round(time.perf_counter() - fim_fala, 2)
                                    await enviar_audio(self._aviso)
                                respostas = []
                                for fc in chamadas:
                                    args = dict(fc.args or {})
                                    if fc.name == PASSAR:
                                        r.passar = str(args.get('pedido') or texto).strip()
                                        return r
                                    r.ferramentas.append(fc.name)
                                    saida = await self.corpo.rodar(fc.name, args)
                                    respostas.append(types.FunctionResponse(id=fc.id, name=fc.name,
                                                                            response={'resultado': saida}))
                                await s.send_tool_response(function_responses=respostas)
                                continue
                            sc = msg.server_content
                            if not sc:
                                continue
                            if sc.output_transcription and sc.output_transcription.text:
                                r.disse += sc.output_transcription.text
                                if enviar_texto is not None:
                                    await enviar_texto(' '.join(r.disse.split()))
                            for parte in (sc.model_turn.parts if sc.model_turn else None) or []:
                                if parte.inline_data and parte.inline_data.data:
                                    if r.primeiro_som is None:
                                        r.primeiro_som = round(time.perf_counter() - fim_fala, 2)
                                    await enviar_audio(parte.inline_data.data)
                            if sc.turn_complete and r.primeiro_som is not None:
                                acabou = True
                                break
        except TimeoutError as e:
            if r.primeiro_som is None:
                raise Falhou('não começou a responder a tempo') from e
            log.info('pedido ao vivo: a resposta passou de %.0f s; parou ali', TUDO_MAX_S)
        except Falhou:
            raise
        except Exception as e:  # noqa: BLE001 — a conexão caiu, o limite, a chave
            if r.primeiro_som is None:
                raise Falhou(f'{type(e).__name__}: {str(e)[:160]}') from e
            log.warning('pedido ao vivo: caiu no meio da resposta (%s)', e)
        r.disse = ' '.join(r.disse.split())
        return r


def privado(texto: str) -> bool:
    return memoria.eh_privado(texto)


# "Solis, vamos conversar": a tela entra no modo Conversa com esse texto (o mesmo
# teste de src/conversaVoz.ts, pedeConversa) — ao vivo, ele nunca chegaria lá.
_PEDE_CONVERSA = re.compile(r'\b(vamos|bora|quero)\s+(conversar|bater\s+(um\s+)?papo)\b|\bmodo\s+conversa\b', re.I)


def pede_conversa(texto: str) -> bool:
    return bool(_PEDE_CONVERSA.search(texto or ''))
