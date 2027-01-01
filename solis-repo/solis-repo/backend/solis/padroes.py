"""O que a PSIA nota (docs/ESCRITORIO.md → A casa do lago; 31/12/2026): ela lê o conjunto
do que ele contou e aponta o que se repete, em vez de guardar fatos soltos.

Duas origens:
- **o que ele disse**: o modelo do PC (ou, sem ele, uma IA em que ele confia pra isso) lê as falas íntimas, com a data, e as memórias
  íntimas, e propõe até PROPOSTAS observações. Cada uma diz de quais falas saiu, e o
  código confere antes de guardar (`conferir`): fontes que existem, FONTES_MIN delas, em
  mais de um dia, com palavras em comum com o que a observação diz. Modelo pequeno inventa
  ligação; sem prova, a observação não entra;
- **o ritmo**: em que dia da semana e hora ele costuma contar como está. É conta, sem
  modelo (`ritmo`), e comparada com o costume dele: se ele só usa o Solis à noite, desabafar
  à noite não quer dizer nada. Só entra o que o acaso explicaria menos de 1 vez em 20, já
  descontado que se testam 11 horários e dias de uma vez.

Uma observação é dedução dela até ele dizer. Ele confirma, corrige (as palavras dele
passam a valer) ou arranca a página: o texto some, e só ficam os números das falas de
onde saiu, pra ela não insistir na mesma coisa. Se ele apaga as falas ou memórias que a
sustentavam, a que ele ainda não confirmou some junto.

É tudo íntimo (psia.py): selado no banco, fora da nuvem, e na conversa só chega ao cérebro
em que ele confia, pela mesma porta (`psia.pode_ler`). Sem aviso do Windows: a tela
bloqueada mostraria.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import logging
import math
import re

from . import banco, cerebros, ollama, psia

log = logging.getLogger('solis.padroes')

VOLTA = 15 * 60                      # entre uma olhada e outra no relógio
ENTRE = dt.timedelta(hours=20)       # uma leitura por dia, no máximo
SOSSEGO = dt.timedelta(minutes=10)   # ele parou de falar com o Solis há pelo menos isto
NOVAS = 4                            # falas íntimas novas pra valer reler
FALAS_MAX, FALA_MAX, SABE_MAX = 60, 400, 30
PROPOSTAS = 3
FONTES_MIN, DIAS_MIN = 3, 2
NA_CONVERSA = 4                      # quantas vão com uma mensagem íntima

INSTRUCAO = (
    'Você lê o que uma pessoa contou, em dias diferentes, sobre a vida e os sentimentos dela, e aponta o que SE REPETE.\n'
    'Cada linha tem um número, o dia e o que ela disse.\n'
    f'Escreva no máximo {PROPOSTAS} observações. Cada uma:\n'
    f'- liga pelo menos {FONTES_MIN} linhas, de dias diferentes, e diz os números delas em "de";\n'
    '- é uma frase curta, em português simples, falando com a pessoa ("Você..."), com as palavras que ela usou;\n'
    '- diz o que acontece junto ou se repete, sem explicar a causa e sem conselho;\n'
    '- nunca dá nome de doença nem diagnóstico.\n'
    'Não repita o que já foi notado. Se nada se repete de verdade, devolva a lista vazia: é a resposta certa na maioria das vezes.')
ESQUEMA = {
    'type': 'object', 'required': ['observacoes'],
    'properties': {'observacoes': {'type': 'array', 'maxItems': PROPOSTAS, 'items': {
        'type': 'object', 'required': ['texto', 'de'],
        'properties': {'texto': {'type': 'string'}, 'de': {'type': 'array', 'items': {'type': 'integer'}}}}}},
}
_DOENCA = re.compile(
    r'\b(?:depress\w+|deprimid\w+|transtorno\w*|bipolar\w*|borderline|tdah|toc|autis\w+|esquizo\w+|burnout|sindrome\w*|patolog\w+|diagnostic\w+'
    r'|fobia\w*|narcis\w+|neuros\w+|psicos\w+|ansiedade generalizada|crise de panico|remedio\w*|medicamento\w*|terapia\w*)\b')
_VAZIAS = set('voce quando depois antes sobre sempre muito muita mais menos esta estao estava fica ficou sente sentir sentindo coisa coisas '
              'para pelo pela como porque tambem ainda mesmo mesma outra outro todos todas cada dias vezes fala falou conta contou'.split())


# — conferir o que o modelo propôs ————————————————————————————————————————————————————

def _radicais(texto: str) -> set[str]:
    """As palavras que dizem algo, só com o começo: "reunião" e "reuniões" são a mesma."""
    return {p[:5] for p in psia._simples(texto).split() if len(p) >= 4 and p not in _VAZIAS}


def _parecidas(a: str, b: str) -> bool:
    x, y = _radicais(a), _radicais(b)
    return bool(x and y) and len(x & y) / min(len(x), len(y)) >= .6


def _mesma_prova(a: set[str], b: set[str]) -> bool:
    return bool(a and b) and len(a & b) / len(a | b) >= .5


def conferir(texto: str, fontes: list[dict], ja: list[dict]) -> str | None:
    """Por que esta observação não entra; None: entra. `ja`: tudo o que ela já notou."""
    texto = ' '.join((texto or '').split())
    if not 15 <= len(texto) <= 240 or '?' in texto:
        return 'não é uma frase'
    if _DOENCA.search(psia._simples(texto)):
        return 'dá nome de doença ou remédio'
    if len(fontes) < FONTES_MIN:
        return 'poucas fontes'
    if len({f['quando'].date() for f in fontes}) < DIAS_MIN:
        return 'tudo do mesmo dia'
    diz = _radicais(texto)
    if sum(bool(diz & _radicais(f['texto'])) for f in fontes) < 2:
        return 'as fontes não falam disso'
    prova = {f['chave'] for f in fontes}
    if any(_mesma_prova(prova, set(j['de'])) or (j['texto'] and _parecidas(texto, j['texto'])) for j in ja):
        return 'ela já notou (ou ele já arrancou)'
    return None


# — o ritmo ——————————————————————————————————————————————————————————————————————————

PERIODOS = [('de madrugada', 0, 6), ('de manhã', 6, 12), ('à tarde', 12, 18), ('à noite', 18, 24)]
SEMANA = ['numa segunda', 'numa terça', 'numa quarta', 'numa quinta', 'numa sexta', 'num sábado', 'num domingo']
ACASO = .05
RITMO_MIN, RITMO_VEZES = 6, 4        # ocasiões íntimas no total, e as que caem no horário


def acaso(N: int, K: int, n: int, k: int) -> float:
    """A chance de, sorteando `n` das `N` ocasiões (das quais `K` são naquele horário), dar
    `k` ou mais. É o teste exato de Fisher, de um lado só: não supõe nada sobre os dados."""
    return sum(math.comb(K, i) * math.comb(N - K, n - i) for i in range(k, min(K, n) + 1)) / math.comb(N, n)


def _periodo(q: dt.datetime) -> int:
    return next(i for i, (_, a, b) in enumerate(PERIODOS) if a <= q.hour < b)


def ritmo(falas: list[tuple[dt.datetime, bool]]) -> list[tuple[str, str]]:
    """[(chave, frase)] do que foge do costume. `falas`: (quando, é íntima), de tudo o que ele
    disse ao Solis. A conta é por ocasião (um dia, um horário) e não por mensagem: dez falas na
    mesma noite são uma noite."""
    achados = []
    testes = len(PERIODOS) + len(SEMANA)

    def olhar(chave: str, onde: str, ocasioes: dict, dentro, nome: str) -> None:
        N, n = len(ocasioes), sum(ocasioes.values())
        K = sum(1 for o in ocasioes if dentro(o))
        k = sum(1 for o, intima in ocasioes.items() if intima and dentro(o))
        if n < RITMO_MIN or k < RITMO_VEZES or N - n < RITMO_MIN:
            return
        if (p := acaso(N, K, n, k) * testes) < ACASO:
            achados.append((p, chave, f'{k} das {n} vezes em que você me contou como estava foram {onde}. No resto do tempo, '
                                      f'{nome} é só {K - k} de {N - n}.'))
    por_hora: dict[tuple, bool] = {}
    por_dia: dict[dt.date, bool] = {}
    for q, intima in falas:
        h = (q.date(), _periodo(q))
        por_hora[h] = por_hora.get(h, False) or intima
        por_dia[q.date()] = por_dia.get(q.date(), False) or intima
    for i, (onde, *_ ) in enumerate(PERIODOS):
        olhar(f'hora:{i}', onde, por_hora, lambda o, i=i: o[1] == i, 'esse horário')
    for i, onde in enumerate(SEMANA):
        olhar(f'dia:{i}', onde, por_dia, lambda o, i=i: o.weekday() == i, 'esse dia')
    return [(c, t) for _, c, t in sorted(achados)[:1]]


# — ler ——————————————————————————————————————————————————————————————————————————————

def _hora(iso: str) -> dt.datetime:
    d = dt.datetime.fromisoformat(iso)
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).astimezone()


def _material() -> list[dict]:
    """As falas íntimas dele e o que ela já sabe, cada uma com a chave que a prova. O trancado fica de fora."""
    falas = [{'chave': f'f{f["id"]}', 'quando': _hora(f['criada']), 'texto': f['texto']} for f in banco.falas_intimas(FALAS_MAX)]
    sabe = [{'chave': f'm{m["id"]}', 'quando': _hora(m['criada']), 'texto': m['texto']} for m in banco.memorias() if m['intima']][:SABE_MAX]
    return sorted((x for x in falas + sabe if x['texto'] and not psia.trancado(x['texto'])), key=lambda x: x['quando'])


def _escrever(material: list[dict], ja: list[dict]) -> str:
    dias = ollama.DIAS
    linhas = [f'{i}. [{dias[x["quando"].weekday()]}, {x["quando"]:%d/%m %H:%M}] {" ".join(x["texto"].split())[:FALA_MAX]}'
              for i, x in enumerate(material, 1)]
    notado = [f'- {j["texto"]}' for j in ja if j['texto']]
    return '\n'.join(linhas) + ('\n\nJá notado:\n' + '\n'.join(notado) if notado else '')


async def ler() -> dict:
    """Uma leitura: {'novas': [textos], 'recusadas': [(texto, por quê)], 'falas': quantas}."""
    from .main import MODELO_FUNDO
    material, ja, novas, recusadas = _material(), banco.observacoes(), [], []
    banco.guardar_ajuste('psia_leu', {'quando': dt.datetime.now().isoformat(timespec='seconds'), 'ate': banco.ultima_fala_intima()})
    for chave, frase in ritmo([(_hora(q), i) for q, i in banco.quando_ele_fala()]):
        if not any(j['de'] == [chave] for j in ja):
            banco.adicionar_observacao(frase, [chave])
            novas.append(frase)
    if len(material) >= FONTES_MIN:
        quem = quem_le()
        if quem == 'groq':
            from . import apis
            while len(material) > FONTES_MIN and len(_escrever(material, ja)) > NUVEM_LETRAS:
                material.pop(0)  # o minuto da Groq grátis não aguenta tudo: as mais velhas ela já leu antes
            r = await apis.responder_json('groq', INSTRUCAO, _escrever(material, ja), ESQUEMA)
        elif quem not in (None, 'local'):
            from . import consumo, mesa
            with consumo.como('psia'):
                r = mesa.so_o_json(await mesa.perguntar(quem, INSTRUCAO + _SO_JSON, _escrever(material, ja))) or {}
        else:
            r = await ollama.responder_json(MODELO_FUNDO, INSTRUCAO, _escrever(material, ja), ESQUEMA)
        for o in (r.get('observacoes') or [])[:PROPOSTAS]:
            texto = ' '.join(str(o.get('texto') or '').split())
            fontes = [material[n - 1] for n in dict.fromkeys(o.get('de') or []) if isinstance(n, int) and 0 < n <= len(material)]
            if porque := conferir(texto, fontes, banco.observacoes()):
                recusadas.append((texto, porque))
                continue
            banco.adicionar_observacao(texto, [f['chave'] for f in fontes])
            novas.append(texto)
    # Só números no registro: o texto é dele e da PSIA.
    log.info('a PSIA leu %d falas: %d observações novas, %d recusadas (%s)', len(material), len(novas), len(recusadas),
             ', '.join(p for _, p in recusadas) or '-')
    return {'novas': novas, 'recusadas': recusadas, 'falas': len(material)}


NUVEM_LETRAS = 12_000


_SO_JSON = '\nResponda só com um JSON, sem nada em volta: {"observacoes": [{"texto": "Você...", "de": [1, 4, 7]}]}'


def quem_le() -> str | None:
    """O modelo do PC; sem ele (no servidor é sempre assim), uma IA em que ele confia pra PSIA (psia.confianca): a Groq, que é
    grátis, e depois as outras na ordem dele. É uma leitura por dia, no máximo."""
    from . import memoria
    if not ollama.fora():
        return 'local'
    de_fora = [c for c in psia.ordem() if c != 'local']
    if 'groq' in de_fora and memoria.na_nuvem():
        return 'groq'
    return next((c for c in de_fora if c != 'groq'), None)


def hora_de_ler() -> bool:
    leu = banco.ajuste('psia_leu') or {}
    if leu.get('quando') and dt.datetime.now() - dt.datetime.fromisoformat(leu['quando']) < ENTRE:
        return False
    if banco.quantas_intimas(int(leu.get('ate') or 0)) < NOVAS:
        return False
    ultima = banco.ultima_mensagem_em()
    return bool(quem_le()) and not (ultima and dt.datetime.now().astimezone() - _hora(ultima) < SOSSEGO)


async def vigiar() -> None:
    while True:
        await asyncio.sleep(VOLTA)
        try:
            if hora_de_ler():
                await ler()
        except (ollama.OllamaIndisponivel, ollama.ModeloInexistente, cerebros.CerebroFalhou) as e:
            log.info('a PSIA não leu agora (%s): fica pra próxima', type(e).__name__)
        except Exception:
            log.exception('a leitura da PSIA falhou')


# — mostrar, e o que ele faz com cada uma ————————————————————————————————————————————————

def listar() -> list[dict]:
    """As que valem, da mais nova pra mais antiga, cada uma com as falas de onde saiu."""
    todas = [o for o in banco.observacoes() if o['texto']]
    provas = banco.de_onde(sorted({c for o in todas for c in o['de'] if c[0] in 'fm' and c[1:].isdigit()}))
    ficam = []
    for o in todas:
        fontes = [provas[c] for c in o['de'] if c in provas]
        do_ritmo = ':' in (o['de'] or [''])[0]
        if o['estado'] == 'novo' and not do_ritmo and len(fontes) < FONTES_MIN:
            banco.arrancar_observacao(o['id'], sem_rastro=True)  # ele apagou o que a sustentava
            continue
        ficam.append({**o, 'ritmo': do_ritmo, 'fontes': fontes})
    return ficam


def na_conversa() -> list[dict]:
    """Pra uma mensagem íntima, no formato das memórias: a porta é a mesma (`psia.pode_ler`)."""
    como = {'novo': 'Você notou, e ele ainda não confirmou (é dedução: se couber, pergunte se faz sentido)',
            'certo': 'Você notou, e ele confirmou', 'corrigido': 'Você notou, e ele corrigiu assim'}
    ordem = {'corrigido': 0, 'certo': 1, 'novo': 2}
    valem = sorted(listar(), key=lambda o: ordem[o['estado']])[:NA_CONVERSA]
    return [{'id': None, 'texto': f'{como[o["estado"]]}: {o["texto"]}', 'tema': 'O que a PSIA notou', 'pedido': False, 'privada': True,
             'intima': True, 'criada': o['criada'], 'area': None} for o in valem]
