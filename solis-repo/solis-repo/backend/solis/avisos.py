"""Avisos na hora: a notificação do Windows antes do compromisso e na hora da
tarefa, e um resumo de manhã com o que é do dia.

Roda dentro do servidor (o front roda no navegador, e só o servidor está
sempre ligado enquanto o Solis é usado): a cada 30 s, confere o que vence e
mostra pelo avisar_windows.ps1. Cada aviso mostrado é anotado no banco
(tabela avisos) pela chave dele — o item e a hora do aviso —, então nada se
repete, e mudar a hora de um compromisso faz ele avisar de novo na hora nova.

As regras:
- compromisso com hora: ANTES_DO_COMPROMISSO minutos antes, o padrão das agendas;
- tarefa com hora: na hora;
- de manhã (MANHA): um aviso só com as tarefas do dia sem hora e os
  compromissos de dia inteiro — um por item encheria a tela;
- servidor ligado depois da hora: avisa o que ainda serve — o compromisso até
  começar, a tarefa até uma hora depois, o da manhã até ATE_A_NOITE;
- privado: o aviso não diz o título (aparece até na tela bloqueada), só que há
  um compromisso ou uma tarefa privada, e a hora.
"""
import asyncio
import base64
import datetime as dt
import json
import logging
import os
import re
import subprocess
from pathlib import Path

from . import banco, corpo_remoto, ligacao, notas, nuvem, push, telegram, whatsapp

log = logging.getLogger('solis.avisos')

ANTES_DO_COMPROMISSO = 10  # minutos
TOLERANCIA_TAREFA = 60  # minutos depois da hora em que ainda vale avisar
MANHA = dt.time(8, 0)
ATE_A_NOITE = dt.time(20, 0)
INTERVALO = 30  # segundos entre uma conferida e outra
NO_WINDOWS = os.name == 'nt'
SCRIPT = Path(__file__).with_name('avisar_windows.ps1')


def _hora_curta(hora: str) -> str:
    h, m = hora.split(':')
    return f'{int(h)}h{"" if m == "00" else m}'


def _junto(dia: str, hora: str) -> dt.datetime:
    return dt.datetime.combine(dt.date.fromisoformat(dia), dt.time.fromisoformat(hora))


def pendentes(agora: dt.datetime) -> list[dict]:
    """Os avisos que deviam estar na tela agora e ainda não foram mostrados:
    {chave, titulo, texto}. Não marca nada — quem mostra marca."""
    hoje = agora.date().isoformat()
    ja = banco.avisos_mostrados()
    saida = []

    for c in banco.compromissos(hoje, (agora.date() + dt.timedelta(days=1)).isoformat()):
        if not c['hora']:
            continue
        inicio = _junto(c['dia'], c['hora'])
        quando = inicio - dt.timedelta(minutes=ANTES_DO_COMPROMISSO)
        chave = f'compromisso:{c["id"]}:{inicio.isoformat(timespec="minutes")}'
        if chave in ja or not quando <= agora < inicio:
            continue
        falta = round((inicio - agora).total_seconds() / 60)
        partes = [f'Às {_hora_curta(c["hora"])}, ' + ('agora' if falta <= 1 else f'daqui a {falta} min')]
        if c['onde'] and not c['privado']:
            partes.append(c['onde'])
        saida.append({
            'chave': chave,
            'titulo': 'Compromisso privado' if c['privado'] else c['titulo'],
            'texto': ' · '.join(partes),
        })

    for t in banco.tarefas_abertas(500):
        if t['prazo'] != hoje or not t['hora']:
            continue
        hora = _junto(t['prazo'], t['hora'])
        chave = f'tarefa:{t["id"]}:{hora.isoformat(timespec="minutes")}'
        if chave in ja or not hora <= agora < hora + dt.timedelta(minutes=TOLERANCIA_TAREFA):
            continue
        saida.append({
            'chave': chave,
            'titulo': 'Tarefa privada' if t['privada'] else t['texto'],
            'texto': f'Tarefa pra agora ({_hora_curta(t["hora"])})',
        })

    chave = f'manha:{hoje}'
    if chave not in ja and MANHA <= agora.time() < ATE_A_NOITE:
        itens = [
            ('uma tarefa privada' if t['privada'] else t['texto'])
            for t in banco.tarefas_abertas(500) if t['prazo'] == hoje and not t['hora']
        ] + [
            ('um compromisso privado' if c['privado'] else c['titulo']) + ' (dia todo)'
            for c in banco.compromissos(hoje, hoje) if not c['hora']
        ]
        if itens:
            saida.append({
                'chave': chave,
                'titulo': 'Hoje',
                'texto': ' · '.join(itens[:3]) + (f' · e mais {len(itens) - 3}' if len(itens) > 3 else ''),
            })
    return saida


async def mostrar(titulo: str, texto: str, tag: str, tipo: str = 'trabalho', inteiro: str = '', conversa: int | None = None,
                  liga: tuple[str, str] | None = None, so_longe: bool = False, foto: Path | None = None) -> bool:
    """O aviso: a notificação do Windows (no PC), o push nos aparelhos ligados
    (push.py — o celular) e o WhatsApp dele (whatsapp.py) ou, sem ele, o Telegram (telegram.py).
    False se não chegou a lugar nenhum — aí o aviso não é marcado e a próxima
    volta tenta. `tipo`: agenda, ok, trabalho ou falha (ele escolhe quais vão pro
    WhatsApp). `inteiro`: o texto sem corte, que no WhatsApp cabe. `liga`: o que
    também merece uma ligação (ligacao.py), como (o tipo, do quê). `so_longe`: ele
    pode estar com o Solis aberto, então não aparece no Windows. `foto`: uma imagem que vai junto no Telegram (retrato.py). Quem chama já
    tirou o que é privado: o texto aparece na tela bloqueada e passa pela Meta."""
    if liga:
        try:
            ligacao.avisar(*liga, texto if liga[0] == 'caiu' else f'{titulo}. {texto}')
        except Exception:
            log.exception('a ligação do aviso falhou')
    try:
        no_celular = await push.enviar(titulo, texto, tag)
    except Exception:
        log.exception('o push do aviso falhou')
        no_celular = 0
    if await whatsapp.avisar(titulo, inteiro or texto, tipo, conversa) or await telegram.avisar(titulo, inteiro or texto, tipo, conversa, foto):
        no_celular += 1
    if not so_longe and nuvem.ligado():
        no_celular += await corpo_remoto.avisar_no_pc(titulo, texto, tag)
    if os.name != 'nt' or so_longe:
        if not no_celular:
            log.info('aviso (sem Windows e sem aparelho ligado): %s — %s', titulo, texto)
        return no_celular > 0
    return await _windows(titulo, texto, tag) or no_celular > 0


async def esperando(quem: str, o_que: str, conversa: int) -> None:
    """Algo que roda sozinho parou num cartão de aprovação."""
    o_que = 'O pedido é privado. Abra o Solis pra ver.' if banco.tem_privada(conversa) else ' '.join(o_que.split())[:160]
    await mostrar(f'{quem} espera o seu ok', o_que, f'ok-{conversa}', tipo='ok')


RESPOSTA_MAX = 240  # o que cabe num aviso do Windows sem cortar no meio


async def resposta(conversa: int) -> bool:
    """O modo sem voz: ele chamou o Solis de outro programa com "Responder falando" desligado, e a
    resposta vem num aviso. A privada só diz que chegou: o aviso fica na central, à vista."""
    fim = banco.mensagens(conversa)[-2:]
    if not fim or fim[-1]['papel'] != 'solis' or not fim[-1]['texto']:
        return False
    ultima = fim[-1]
    texto = 'A resposta é privada. Abra o Solis pra ler.' if any(m['privada'] for m in fim) else _sem_marcas(ultima['texto'])
    if len(texto) > RESPOSTA_MAX:
        texto = texto[:RESPOSTA_MAX].rsplit(' ', 1)[0] + '… (o resto está no Solis)'
    # Só no PC em que ele falou: no celular seria um segundo aviso da mesma coisa.
    return await _windows('Solis', texto, f'resposta-{conversa}') if NO_WINDOWS else False


def _sem_marcas(texto: str) -> str:
    """O Markdown fora: o aviso mostra os asteriscos como texto."""
    texto = re.sub(r'```.*?```', '(código)', texto, flags=re.S)
    texto = re.sub(r'\[([^\]]+)\]\([^)]*\)', r'\1', texto)
    return ' '.join(re.sub(r'(?m)^\s*(?:#{1,6}|[-*>]|\d+\.)\s+|\*\*|__|`', ' ', texto).split())


async def _windows(titulo: str, texto: str, tag: str) -> bool:
    """A notificação do Windows. False se o PowerShell falhou."""
    corpo = json.dumps({'titulo': titulo, 'texto': texto, 'tag': tag[-64:]}, ensure_ascii=False).encode('utf-8')
    # subprocess numa thread, e não asyncio.create_subprocess_exec: com o
    # --reload do `npm run backend`, o uvicorn no Windows roda num laço que não
    # abre processos (NotImplementedError) — e nenhum aviso saía (11/11/2026).
    # É o mesmo motivo do cerebros.py.
    try:
        proc = await asyncio.to_thread(
            subprocess.run,
            ['powershell', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File', str(SCRIPT)],
            input=corpo, capture_output=True, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as e:
        log.error('aviso não saiu: %s', e)
        return False
    if proc.returncode or not proc.stdout.decode('utf-8', 'replace').startswith('ok'):
        log.error('aviso não saiu: %s', proc.stderr.decode('utf-8', 'replace').strip()[:300])
        return False
    return True


def ligados() -> bool:
    return banco.ajuste('avisos') is not False and os.environ.get('SOLIS_AVISOS') != '0'


async def conferir(agora: dt.datetime | None = None) -> int:
    """Mostra o que vence agora. Devolve quantos avisos saíram."""
    if not ligados():
        return 0
    mostrados = 0
    agora = agora or dt.datetime.now()
    for aviso in pendentes(agora):
        if aviso['chave'].startswith('compromisso:'):
            notas.urgente(aviso, agora)  # a tela também fala, se puder (notas.py)
        # A tag no Windows não pode ter mais que 64 caracteres; a chave é curta.
        if await mostrar(aviso['titulo'], aviso['texto'], base64.urlsafe_b64encode(aviso['chave'].encode()).decode(), tipo='agenda',
                         **({'liga': ('agenda', aviso['chave'])} if aviso['chave'].startswith('compromisso:') else {})):
            banco.marcar_aviso(aviso['chave'])
            mostrados += 1
            log.info('aviso: %s', aviso['chave'])
    return mostrados


async def vigiar() -> None:
    """O laço do servidor: confere a cada INTERVALO segundos, pra sempre."""
    while True:
        try:
            await conferir()
        except Exception:
            log.exception('a conferida dos avisos falhou')
        await asyncio.sleep(INTERVALO)
