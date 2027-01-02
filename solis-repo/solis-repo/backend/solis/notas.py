"""Os três níveis de interrupção (docs/IDEIAS.md, "Três níveis de interrupção"; 28/12/2026).

- **urgente** (o compromisso que começa daqui a pouco): o aviso do Windows, como sempre, e
  o Solis FALA, com a escuta ligada e fora de reunião (quem sabe disso é a tela);
- **importante** (a tarefa da hora, um site que caiu): só o aviso;
- **informativo** (dois compromissos na mesma hora, um gasto acima do normal): uma nota de
  quem cuida do assunto, no sino, que ele abre quando quiser. Não toca nem aparece sozinha.

Quem detecta é um checador em código: comparar horário e somar gasto é conta, não gasta
modelo nem inventa. Cada nota tem uma chave; a mesma situação não volta depois de vista.
O título do que é privado nunca entra numa nota nem na fala."""
from __future__ import annotations

import asyncio
import datetime as dt
import logging

from . import banco, financas

log = logging.getLogger('solis.notas')

INTERVALO = 2 * 60           # de quanto em quanto tempo o checador roda (s)
DIAS_DA_AGENDA = 7           # até onde ele procura choque de horário
SEM_DURACAO = 60             # minutos supostos de um compromisso sem duração
ACIMA_DO_NORMAL = 1.3        # o gasto do mês numa categoria contra a média dos meses antes
GASTO_MINIMO = 50_00         # centavos: abaixo disso a diferença não importa
MESES_DE_ANTES = 3
COTA_ALTA = 85               # % usado
FALA_DAS, FALA_ATE = dt.time(7, 0), dt.time(22, 0)

DIAS = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']


def _hora(hora: str) -> str:
    h, m = hora.split(':')[:2]
    return f'{int(h)}h{"" if m == "00" else m}'


def _dia(dia: dt.date, hoje: dt.date) -> str:
    falta = (dia - hoje).days
    return 'hoje' if falta == 0 else 'amanhã' if falta == 1 else f'{DIAS[dia.weekday()]}, {dia:%d/%m}'


def _titulo(c: dict) -> str:
    return 'um compromisso privado' if c['privado'] else f'"{c["titulo"]}"'


# — o checador ————————————————————————————————————————————————————————————————
def choques(agora: dt.datetime) -> list[dict]:
    """Compromissos que se cruzam nos próximos dias. Sem a duração, a conta supõe
    uma hora, e a nota diz isso em vez de afirmar que se cruzam."""
    hoje = agora.date()
    itens = []
    for c in banco.compromissos(hoje.isoformat(), (hoje + dt.timedelta(days=DIAS_DA_AGENDA)).isoformat()):
        if not c['hora']:
            continue
        inicio = dt.datetime.fromisoformat(f'{c["dia"]}T{c["hora"]}')
        if inicio >= agora:
            itens.append((inicio, inicio + dt.timedelta(minutes=c['duracao'] or SEM_DURACAO), c))
    itens.sort(key=lambda i: i[0])
    notas = []
    for n, (a_inicio, a_fim, a) in enumerate(itens):
        for b_inicio, _, b in itens[n + 1:]:
            if b_inicio >= a_fim:
                break
            if a['hora'] == b['hora']:
                como = f'{_titulo(a)} e {_titulo(b)} estão marcados pra mesma hora, {_hora(a["hora"])}.'
            elif a['duracao']:
                como = f'{_titulo(b)}, às {_hora(b["hora"])}, começa antes de {_titulo(a)} acabar ({_hora(f"{a_fim:%H:%M}")}).'
            else:
                minutos = round((b_inicio - a_inicio).total_seconds() / 60)
                como = f'{_titulo(b)} começa {minutos} min depois de {_titulo(a)}, que está sem duração marcada.'
            notas.append({'chave': f'choque:{a["id"]}-{b["id"]}:{a_inicio:%Y%m%dT%H%M}:{b_inicio:%H%M}', 'quem': 'assessor',
                          'texto': f'{_dia(a_inicio.date(), hoje).capitalize()}: {como}'})
    return notas


def atrasadas(agora: dt.datetime) -> list[dict]:
    """As tarefas com o prazo passado: uma nota por semana, não uma por tarefa."""
    hoje = agora.date().isoformat()
    velhas = sorted((t for t in banco.tarefas_abertas(500) if t['prazo'] and t['prazo'] < hoje), key=lambda t: t['prazo'])
    if not velhas:
        return []
    ano, semana, _ = agora.isocalendar()
    mais_velha = velhas[0]
    nome = 'uma tarefa privada' if mais_velha['privada'] else f'"{mais_velha["texto"]}"'
    desde = f'{dt.date.fromisoformat(mais_velha["prazo"]):%d/%m}'
    texto = (f'{nome[0].upper()}{nome[1:]} passou do prazo ({desde}). Ainda vale?' if len(velhas) == 1 else
             f'{len(velhas)} tarefas passaram do prazo; a mais antiga é {nome}, de {desde}. Quais ainda valem?')
    return [{'chave': f'atrasadas:{ano}-{semana}', 'quem': 'assessor', 'texto': texto}]


def gastos(agora: dt.datetime) -> list[dict]:
    """A categoria que já passou, neste mês, do que ele costuma gastar num mês
    inteiro. Só com dois meses de histórico ou mais: antes disso não há normal."""
    primeiro = agora.date().replace(day=1)
    meses = []
    fim = primeiro - dt.timedelta(days=1)
    for _ in range(MESES_DE_ANTES):
        meses.append(financas.resumo(fim.replace(day=1), fim))
        fim = fim.replace(day=1) - dt.timedelta(days=1)
    meses = [m for m in meses if m['gastos']]
    if len(meses) < 2:
        return []
    notas = []
    for categoria, valor in financas.resumo(primeiro, agora.date())['por_categoria'].items():
        media = sum(m['por_categoria'].get(categoria, 0) for m in meses) / len(meses)
        if media and valor >= media * ACIMA_DO_NORMAL and valor - media >= GASTO_MINIMO:
            notas.append({'chave': f'gasto:{primeiro:%Y-%m}:{categoria}', 'quem': 'assessor',
                          'texto': f'Em {categoria.lower()} você já gastou {financas.reais(valor)} neste mês; a média dos '
                                   f'{len(meses)} meses antes foi {financas.reais(round(media))} no mês inteiro.'})
    return notas


def cotas(agora: dt.datetime) -> list[dict]:
    """A cota do Claude (o que já foi lido, sem perguntar de novo) e a do Codex."""
    from . import consumo, uso
    notas = []
    for nome, dados in (('Claude', uso._cache['dados']), ('Codex', consumo.cota_do_codex())):
        for c in (dados or {}).get('cotas', []):
            if c['usado'] >= COTA_ALTA and c['volta'] and dt.datetime.fromisoformat(c['volta']) > agora:
                volta = dt.datetime.fromisoformat(c['volta'])
                notas.append({'chave': f'cota:{nome}:{c["tipo"]}:{c["volta"]}', 'quem': 'solis',
                              'texto': f'A cota do {nome} está em {c["usado"]}% ({c["rotulo"].lower()}). Volta '
                                       f'{_dia(volta.date(), agora.date())}, às {_hora(f"{volta:%H:%M}")}. Depois dela, o próximo '
                                       'cérebro da sua ordem responde.'})
    return notas


def treinos(agora: dt.datetime) -> list[dict]:
    from . import treino
    return treino.notas(agora.date())


def dos_planos(agora: dt.datetime) -> list[dict]:
    from . import planos
    return planos.notas(agora)


def da_memoria(agora: dt.datetime) -> list[dict]:
    """O bibliotecário avisa só quando juntou bastante, e no máximo uma vez por mês."""
    from . import rede
    n = len(rede.propostas())
    if n < 5:
        return []
    return [{'chave': f'bibliotecario:{agora:%Y-%m}', 'quem': 'solis', 'texto':
             f'Tem {n} coisas pra arrumar na memória, entre repetidas e temas em dobro. Estão em Conhecimento, na aba Rede.'}]


def do_whatsapp(agora: dt.datetime) -> list[dict]:
    from . import whatsapp
    return whatsapp.notas(agora)


def do_que_se_repete(agora: dt.datetime) -> list[dict]:
    from . import repetidos
    return repetidos.notas(agora)


CHECAGENS = (choques, atrasadas, gastos, cotas, treinos, dos_planos, da_memoria, do_whatsapp, do_que_se_repete)


def checar(agora: dt.datetime | None = None) -> int:
    """Roda as checagens e guarda o que for novo. Uma que quebra não cala as outras."""
    agora, novas = agora or dt.datetime.now(), 0
    for checagem in CHECAGENS:
        try:
            notas = checagem(agora)
        except Exception:  # noqa: BLE001
            log.exception('a checagem %s falhou', checagem.__name__)
            continue
        for n in notas:
            novas += banco.guardar_nota(n['chave'], n['quem'], n['texto'])
    return novas


async def vigiar() -> None:
    while True:
        await asyncio.to_thread(checar)
        await asyncio.sleep(INTERVALO)


# — o urgente, falado ——————————————————————————————————————————————————————————
# Só na memória: o que é urgente não sobrevive a um servidor reiniciado.
_falar: dict[str, dict] = {}
_ditos: set[str] = set()


def falando() -> bool:
    return banco.ajuste('falar_urgente') is not False


def urgente(aviso: dict, agora: dt.datetime) -> None:
    """Um aviso de compromisso saiu: fica pra tela falar, se puder. Vale até a hora dele."""
    chave = aviso['chave']
    if chave in _ditos or not falando() or not FALA_DAS <= agora.time() < FALA_ATE:
        return
    c = banco.compromisso(int(chave.split(':')[1]))
    if c is None:
        return
    hora = dt.datetime.fromisoformat(chave.split(':', 2)[2])
    falta = round((hora - agora).total_seconds() / 60)
    quando = 'agora' if falta <= 1 else f'daqui a {falta} minutos, às {_hora(f"{hora:%H:%M}")}'
    o_que = 'um compromisso privado' if c['privado'] else c['titulo']
    _falar[chave] = {'chave': chave, 'quem': 'assessor', 'ate': hora, 'texto': f'Posso interromper? Você tem {o_que} {quando}.'}


def pra_falar(agora: dt.datetime | None = None) -> dict | None:
    agora = agora or dt.datetime.now()
    for chave in [k for k, v in _falar.items() if v['ate'] < agora]:
        del _falar[chave]
    f = next(iter(_falar.values()), None)
    return {k: f[k] for k in ('chave', 'quem', 'texto')} if f else None


def pegar(chave: str) -> bool:
    """Uma tela pega a fala pra si: a segunda (o celular, outra janela) recebe
    False e fica quieta. Sem isso, dois aparelhos falariam juntos."""
    if _falar.pop(chave, None) is None:
        return False
    _ditos.add(chave)
    return True
