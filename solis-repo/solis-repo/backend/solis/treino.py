"""O Ed por dentro (docs/IDEIAS.md: "monta treinos, marca horários, acompanha evolução";
28/12/2026): peso, treinos, fichas, alimentação e metas.

- **As contas são do código**, nunca da IA: a média de 7 dias, o ritmo do peso, os treinos da
  semana, a carga de cada exercício. A IA monta a ficha e conversa em cima dos números.
- **O exercício é uma linha** ("supino reto 4x8-12 40kg 90s"): qualquer cérebro escreve assim,
  inclusive os pequenos, e ele também, na tela.
- **"Pesei 82,3" é anotado sem IA** (rapidas.py): na hora, e o número não sai do PC.
- **Caloria estimada é marcada como estimativa.** Uma IA olhando "arroz e frango" chuta: serve
  pra ver a tendência, não pra conta exata.
- O banco guarda tudo selado (é dado de saúde). Pra uma IA online só vai quando ele pergunta.
"""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

from . import banco
from .financas import _palavras_em_numero, _simples, dia_de

KG_MIN, KG_MAX = 30.0, 300.0
SEMANAS = 12


class Nao(Exception):
    """O registro não fecha, em português."""


# — Ler ———————————————————————————————————————————————————————————————————————————
def numero(texto) -> float | None:
    if isinstance(texto, (int, float)):
        return float(texto)
    t = _simples(str(texto or '')).strip()
    if m := re.search(r'(\d+(?:[.,]\d+)?)(\s*e meio)?', t):
        return float(m[1].replace(',', '.')) + (0.5 if m[2] else 0)
    meio = bool(re.search(r'\be mei[oa]\b', t))
    n = _palavras_em_numero(re.findall(r'[a-z]+', re.sub(r'\be mei[oa]\b', '', t)))
    return None if n is None else n + (0.5 if meio else 0)


_PESEI = re.compile(
    r'^(?:(?:ed|solis|oi|ei|anota(?: ai)?(?: que)?|hoje|agora|eu)[ ,]+)*'
    r'(?:me pesei(?: hoje)?(?: e)?(?: deu)?|pesei|(?:eu )?(?:estou|to|tou) (?:pesando|com)|(?:o )?meu peso(?: hoje| agora)?(?: e| esta em| ta em| deu)?)[ :,]+'
    r'(?P<v>\d{2,3}(?:[.,]\d{1,2})?(?: e meio)?|[a-z ]+?)(?P<u> ?(?:kg|kgs|quilos?|kilos?)(?: e (?P<g>meio|\d{3}))?)?'
    r'(?: (?P<d>hoje|ontem|anteontem|agora|em jejum|de manha|hoje de manha|hoje cedo|essa manha))*$')


def peso_dito(frase: str, hoje: date) -> dict | None:
    """{'kg', 'dia'} de "pesei 82,3 hoje". None se é pergunta, comida ou outra coisa."""
    if '?' in frase:
        return None
    t = re.sub(r'\s+', ' ', _simples(frase).strip().rstrip('.!'))
    m = _PESEI.match(t)
    if not m or (re.search(r'\b(?:to|tou|estou) com\b', t) and not m['u']):
        return None  # "tô com 38 de febre" não é peso
    kg = numero(m['v'])
    if kg is None:
        return None
    if m['g']:
        kg += 0.5 if m['g'] == 'meio' else int(m['g']) / 1000
    if not KG_MIN <= kg <= KG_MAX:
        return None
    dia = dia_de('ontem' if ' ontem' in t else 'anteontem' if 'anteontem' in t else '', hoje)
    return {'kg': round(kg, 2), 'dia': dia.isoformat()}


_SERIES = re.compile(r'(\d{1,2})\s*(?:x|s[eé]ries? de|×)\s*(\d{1,3}(?:\s*(?:-|a|/)\s*\d{1,3})*)', re.I)
_KG = re.compile(r'(\d{1,3}(?:[.,]\d{1,2})?)\s*(?:kgs?|quilos?)\b', re.I)
_DESCANSO = re.compile(r'(?:descanso(?: de)?\s*)?(\d{1,3})\s*(s|seg|segundos?|min|minutos?)\b(?:\s*(?:de )?descanso)?', re.I)


def exercicio(linha: str) -> dict | None:
    """"supino reto 4x8-12 40kg 90s" → {'nome', 'series', 'reps', 'kg', 'descanso', 'obs'}.
    Sem "4x10" (corrida 5 km 30 min), o resto da linha é a observação."""
    linha = ' '.join(str(linha or '').strip(' -•*').split())
    if not linha:
        return None
    m = _SERIES.search(linha)
    if not m:
        n = re.search(r'\s(?=\d)', linha)
        nome, obs = (linha[:n.start()], linha[n.end():]) if n else (linha, '')
        return {'nome': nome.strip(' ,:-')[:80], 'series': None, 'reps': None, 'kg': None, 'descanso': None, 'obs': obs[:120]}
    nome = linha[:m.start()].strip(' ,:-(')
    resto = linha[m.end():]
    kg = _KG.search(resto) or _KG.search(nome)
    if kg and kg.string is nome:
        nome = (nome[:kg.start()] + nome[kg.end():]).strip(' ,:-')
    resto_sem = _KG.sub('', resto, count=1) if kg and kg.string is resto else resto
    d = _DESCANSO.search(resto_sem)
    obs = (_DESCANSO.sub('', resto_sem, count=1) if d else resto_sem).strip(' ,;:-()')
    return {'nome': (nome or 'exercício')[:80], 'series': max(1, min(20, int(m[1]))),
            'reps': re.sub(r'\s*(?:-|a)\s*', '-', re.sub(r'\s*/\s*', '/', m[2])), 'kg': numero(kg[1]) if kg else None,
            'descanso': int(d[1]) * (60 if d[2].lower().startswith('m') else 1) if d else None,
            'obs': re.sub(r'^(?:com|de|e)\s*$', '', obs)[:120]}


def exercicios(linhas) -> list[dict]:
    if isinstance(linhas, str):
        linhas = re.split(r'\n|;', linhas)
    return [e for l in (linhas or [])[:40] if (e := exercicio(l if isinstance(l, str) else _linha_de(l)))]


def _linha_de(e: dict) -> str:
    """O que um cérebro mandou como objeto em vez da linha."""
    s, r = e.get('series') or e.get('sets'), e.get('reps') or e.get('repeticoes')
    kg = e.get('kg') or e.get('carga')
    return ' '.join(str(x) for x in (e.get('nome') or e.get('exercicio') or '', f'{s}x{r}' if s and r else '',
                                     f'{numero(kg):g}kg' if kg and numero(kg) else '', e.get('descanso') or '') if x)


def _feito(e: dict) -> dict:
    """A linha "supino 3x10 40kg" vira as séries feitas: [{'reps': 10, 'kg': 40}, ...]."""
    if not e['series']:
        return {'nome': e['nome'], 'series': [], 'obs': e['obs']}
    reps = [int(x) for x in re.findall(r'\d+', e['reps'])]
    # "3x10/8/6": uma por série. "3x8-12" num treino feito não diz qual foi: vale o menor.
    cada = reps if '/' in e['reps'] else [min(reps)] * e['series']
    return {'nome': e['nome'], 'series': [{'reps': r, 'kg': e['kg']} for r in cada], 'obs': e['obs']}


# — Guardar ———————————————————————————————————————————————————————————————————————
def _dia(texto, hoje: date | None = None) -> str:
    hoje = hoje or date.today()
    try:
        d = dia_de(str(texto or ''), hoje)
    except ValueError:
        raise Nao(f'Não entendi o dia "{texto}": mande como hoje, ontem ou 25/12.') from None
    if d > hoje:
        raise Nao('Esse dia ainda não chegou: só dá pra anotar o que já aconteceu.')
    return d.isoformat()


def pesar(kg, dia='') -> dict:
    kg = numero(kg)
    if kg is None or not KG_MIN <= kg <= KG_MAX:
        raise Nao('Mande o peso em quilos, como 82,3.')
    d = _dia(dia)
    # Um peso por dia: o de novo corrige o de antes.
    for r in banco.registros_de_treino('peso', d, d):
        banco.apagar_registro_de_treino(r['id'])
    return banco.registrar_treino('peso', d, {'kg': round(kg, 2)})


def treinar(feitos: list[dict], ficha: str = '', dia='', obs: str = '') -> dict:
    limpos = []
    for e in feitos[:40]:
        series = []
        for s in (e.get('series') or [])[:20]:
            reps, kg = int(numero(s.get('reps')) or 0), numero(s.get('kg'))
            if 0 < reps <= 1000:
                series.append({'reps': reps, 'kg': round(kg, 2) if kg and 0 < kg <= 1000 else None})
        nome = ' '.join(str(e.get('nome') or '').split())[:80]
        if nome and (series or e.get('obs')):
            limpos.append({'nome': nome, 'series': series, 'obs': str(e.get('obs') or '')[:120]})
    if not limpos and not ficha and not obs:
        raise Nao('Faltou dizer o que foi feito.')
    return banco.registrar_treino('treino', _dia(dia), {'ficha': ficha[:80], 'exercicios': limpos, 'obs': obs[:300]})


def comer(o_que: str, kcal=None, proteina=None, dia='', estimado: bool = True) -> dict:
    o_que = ' '.join(str(o_que or '').split())[:200]
    if not o_que:
        raise Nao('Faltou dizer o que comeu.')
    k, p = numero(kcal), numero(proteina)
    return banco.registrar_treino('comida', _dia(dia), {
        'o_que': o_que, 'kcal': round(k) if k is not None and 0 <= k <= 10000 else None,
        'proteina': round(p) if p is not None and 0 <= p <= 1000 else None, 'estimado': estimado})


def guardar_ficha(nome: str, linhas, foco: str = '') -> dict:
    nome = ' '.join(str(nome or '').split())[:80]
    lista = exercicios(linhas)
    if not nome or not lista:
        raise Nao('A ficha precisa de um nome e de pelo menos um exercício.')
    dados = {'nome': nome, 'foco': ' '.join(str(foco or '').split())[:120], 'exercicios': lista}
    for f in fichas():
        if _simples(f['nome']) == _simples(nome):
            return banco.mudar_registro_de_treino(f['id'], dados)
    return banco.registrar_treino('ficha', date.today().isoformat(), dados)


def fichas() -> list[dict]:
    return sorted(banco.registros_de_treino('ficha'), key=lambda f: _simples(f['nome']))


METAS = {'peso': (KG_MIN, KG_MAX), 'treinos': (1, 14), 'kcal': (1200, 8000), 'proteina': (20, 400)}


def metas() -> dict:
    achadas = banco.registros_de_treino('metas')
    return {k: (achadas[-1].get(k) if achadas else None) for k in METAS}


def guardar_metas(novas: dict) -> dict:
    """Só o que veio muda; vazio ou zero tira a meta."""
    m = metas()
    for k, (menor, maior) in METAS.items():
        if k in novas:
            v = numero(novas[k]) if novas[k] not in (None, '') else None
            if v and not menor <= v <= maior:
                raise Nao({'peso': 'O peso da meta vai em quilos.', 'treinos': 'Treinos por semana: de 1 a 14.',
                           'kcal': 'As calorias por dia vão de 1200 a 8000. Menos que isso é caso de nutricionista.',
                           'proteina': 'A proteína por dia vai de 20 a 400 g.'}[k])
            m[k] = (round(v, 1) if k == 'peso' else round(v)) if v else None
    for r in banco.registros_de_treino('metas'):
        banco.apagar_registro_de_treino(r['id'])
    banco.registrar_treino('metas', date.today().isoformat(), m)
    return m


# — A evolução ————————————————————————————————————————————————————————————————————
def medias(pesos: list[dict]) -> list[float]:
    """A média dos 7 dias até cada pesagem: o peso oscila 1 a 2 kg por água e comida, e ela é
    o que mostra pra onde ele vai."""
    saida = []
    for p in pesos:
        ate = date.fromisoformat(p['dia'])
        janela = [q['kg'] for q in pesos if 0 <= (ate - date.fromisoformat(q['dia'])).days < 7]
        saida.append(round(sum(janela) / len(janela), 2))
    return saida


def ritmo(pesos: list[dict], hoje: date) -> float | None:
    """Kg por semana nos últimos 28 dias, pela reta que melhor passa pelos pontos (mínimos
    quadrados). None com menos de 4 pesagens ou menos de 10 dias entre elas: seria ruído."""
    pontos = [((date.fromisoformat(p['dia']) - hoje).days, p['kg']) for p in pesos
              if (hoje - date.fromisoformat(p['dia'])).days < 28]
    if len(pontos) < 4 or pontos[-1][0] - pontos[0][0] < 10:
        return None
    mx, my = sum(x for x, _ in pontos) / len(pontos), sum(y for _, y in pontos) / len(pontos)
    return round(7 * sum((x - mx) * (y - my) for x, y in pontos) / sum((x - mx) ** 2 for x, _ in pontos), 2)


def segunda(d: date) -> date:
    return d - timedelta(days=d.weekday())


def cargas(treinos: list[dict]) -> list[dict]:
    """Por exercício com carga: a maior de cada treino, e com quantas repetições."""
    por: dict[str, dict] = {}
    for t in treinos:
        for e in t['exercicios']:
            com = [s for s in e['series'] if s['kg']]
            if com:
                melhor = max(com, key=lambda s: (s['kg'], s['reps']))
                x = por.setdefault(_simples(e['nome']).strip(), {'nome': e['nome'], 'pontos': []})
                x['nome'] = e['nome']
                if x['pontos'] and x['pontos'][-1]['dia'] == t['dia']:
                    x['pontos'][-1] = max(x['pontos'][-1], {'dia': t['dia'], **melhor}, key=lambda s: (s['kg'], s['reps']))
                else:
                    x['pontos'].append({'dia': t['dia'], **melhor})
    return sorted(por.values(), key=lambda x: (-len(x['pontos']), x['nome']))


def painel(hoje: date | None = None) -> dict:
    hoje = hoje or date.today()
    pesos = banco.registros_de_treino('peso')
    treinos = banco.registros_de_treino('treino')
    esta = segunda(hoje)
    semanas = [{'de': (d := esta - timedelta(weeks=n)).isoformat(),
                'treinos': len({t['dia'] for t in treinos if d.isoformat() <= t['dia'] < (d + timedelta(days=7)).isoformat()})}
               for n in range(SEMANAS - 1, -1, -1)]
    comidas = banco.registros_de_treino('comida', (hoje - timedelta(days=7)).isoformat())
    dias: dict[str, dict] = {}
    for c in comidas:
        d = dias.setdefault(c['dia'], {'dia': c['dia'], 'kcal': 0, 'proteina': 0, 'sem_numero': 0})
        d['kcal'] += c['kcal'] or 0
        d['proteina'] += c['proteina'] or 0
        d['sem_numero'] += c['kcal'] is None
    # A média é dos dias anteriores com anotação: hoje ainda não acabou.
    antes = [d for d in dias.values() if d['dia'] < hoje.isoformat()]
    ultimo: dict[str, dict] = {}
    for t in treinos:
        for e in t['exercicios']:
            if e['series']:
                ultimo[_simples(e['nome']).strip()] = {'dia': t['dia'], 'series': e['series']}
    lista = fichas()
    for f in lista:
        for e in f['exercicios']:
            e['ultimo'] = ultimo.get(_simples(e['nome']).strip())
    return {'hoje': hoje.isoformat(), 'metas': metas(),
            'pesos': [{**p, 'media': m} for p, m in zip(pesos, medias(pesos))], 'ritmo': ritmo(pesos, hoje),
            'semanas': semanas, 'treinos': treinos[-40:][::-1], 'fichas': lista, 'cargas': cargas(treinos),
            'comida': {'hoje': [c for c in comidas if c['dia'] == hoje.isoformat()],
                       'total': dias.get(hoje.isoformat(), {'kcal': 0, 'proteina': 0, 'sem_numero': 0}),
                       'media': {'kcal': round(sum(d['kcal'] for d in antes) / len(antes)),
                                 'proteina': round(sum(d['proteina'] for d in antes) / len(antes)), 'dias': len(antes)} if antes else None}}


def kg(v: float) -> str:
    return f'{v:.1f}'.rstrip('0').rstrip('.').replace('.', ',') + ' kg'


def _data(dia: str) -> str:
    return f'{date.fromisoformat(dia):%d/%m}'


def series_em_texto(series: list[dict]) -> str:
    grupos: list[list] = []
    for s in series:
        if grupos and grupos[-1][1] == s:
            grupos[-1][0] += 1
        else:
            grupos.append([1, s])
    return ', '.join(f'{n}x{s["reps"]}' + (f' com {kg(s["kg"])}' if s['kg'] else '') for n, s in grupos)


def peso_em_texto(r: dict) -> str:
    """A resposta do "pesei 82,3", sem IA: o número, a média e o que falta pra meta."""
    p = painel()
    t = f'Anotado: {kg(r["kg"])}.'
    if len(p['pesos']) >= 3:
        t += f' A média de 7 dias está em {kg(p["pesos"][-1]["media"])}'
        t += '.' if p['ritmo'] is None else f', {_ritmo(p["ritmo"])}.'
    if p['metas']['peso']:
        falta = abs(round(r['kg'] - p['metas']['peso'], 1))
        t += f' {"Faltam " + kg(falta) + " pra" if falta else "É a"} meta.'
    return t


def _ritmo(r: float) -> str:
    return 'estável' if abs(r) < 0.1 else f'{"subindo" if r > 0 else "caindo"} {kg(abs(r)) if abs(r) >= 1 else f"{abs(r) * 1000:.0f} g"} por semana'


def em_texto(p: dict) -> str:
    m, t = p['metas'], []
    if any(m.values()):
        t.append('Metas: ' + ', '.join(x for x in (
            m['peso'] and f'peso {kg(m["peso"])}', m['treinos'] and f'{m["treinos"]} treinos por semana',
            m['kcal'] and f'{m["kcal"]} kcal por dia', m['proteina'] and f'{m["proteina"]} g de proteína por dia') if x) + '.')
    if p['pesos']:
        u = p['pesos'][-1]
        t.append(f'Peso: {kg(u["kg"])} em {_data(u["dia"])}, média de 7 dias {kg(u["media"])}; '
                 + (f'{_ritmo(p["ritmo"])} nas últimas 4 semanas' if p['ritmo'] is not None else 'ainda sem pesagens suficientes pra dizer o ritmo')
                 + f'. Primeira pesagem: {kg(p["pesos"][0]["kg"])} em {_data(p["pesos"][0]["dia"])}.')
    else:
        t.append('Nenhuma pesagem anotada.')
    t.append(f'Treinos: {p["semanas"][-1]["treinos"]} dias nesta semana; nas 4 anteriores, '
             + ', '.join(str(s['treinos']) for s in p['semanas'][-5:-1]) + '.')
    for x in p['treinos'][:5]:
        t.append(f'- #{x["id"]} {_data(x["dia"])}{" " + x["ficha"] if x["ficha"] else ""}: '
                 + ('; '.join(f'{e["nome"]} {series_em_texto(e["series"]) or e["obs"]}' for e in x['exercicios']) or x['obs'] or 'sem detalhe'))
    for c in p['cargas'][:10]:
        a, b = c['pontos'][0], c['pontos'][-1]
        if len(c['pontos']) > 1:
            t.append(f'Carga em {c["nome"]}: de {kg(a["kg"])} ({a["reps"]} reps, {_data(a["dia"])}) para {kg(b["kg"])} ({b["reps"]} reps, {_data(b["dia"])}).')
    for f in p['fichas']:
        t.append(f'Ficha {f["nome"]}{" (" + f["foco"] + ")" if f["foco"] else ""}: ' + '; '.join(linha(e) for e in f['exercicios']))
    c = p['comida']
    if c['hoje']:
        t.append(f'Hoje: {c["total"]["kcal"]} kcal e {c["total"]["proteina"]} g de proteína (estimativa) em '
                 + '; '.join(f'#{x["id"]} {x["o_que"]}' for x in c['hoje']) + '.')
    if c['media']:
        t.append(f'Média dos {c["media"]["dias"]} dias com anotação na última semana: {c["media"]["kcal"]} kcal e {c["media"]["proteina"]} g de proteína.')
    return '\n'.join(t)


def linha(e: dict) -> str:
    return ' '.join(x for x in (e['nome'], f'{e["series"]}x{e["reps"]}' if e['series'] else '', kg(e['kg']).replace(' ', '') if e['kg'] else '',
                                f'{e["descanso"]}s' if e['descanso'] else '', e['obs']) if x)


# — As ferramentas (corpo.py) ————————————————————————————————————————————————————
QUANDO = re.compile(
    r'(?i)\b(?:treinos?|treinar|treinei|trein(?:o|ando)|academia|muscula\w*|malh\w+|exerc[íi]cios?|ficha|supino|agachamento|corri|corrida|cardio|'
    r'pes(?:o|ei|ando)|emagrec\w*|massa muscular|dieta|calorias?|kcal|prote[íi]nas?|comi|almocei|jantei|lanchei|refei[çc]\w*|evolu[çc][ãa]o)\b')
# Pedido que só vale com as ferramentas (roteador.py): sem elas a IA escreve um treino bonito que
# não fica guardado em lugar nenhum. "Creatina faz mal?" não é um deles: responde sem.
_PEDE = re.compile(
    r'\b(?:mont[ae]r?|cri[ae]r?|fa(?:z|ca|zer)|muda|mudar|troca|trocar|atualiza|guarda|salva|anota|registra|apaga)\b.{0,40}\b(?:treino|ficha|dieta|meta|peso|refeicao|exercicio)'
    r'|\b(?:fiz|levantei|puxei|fechei)\b.{0,60}(?:\b(?:supino|agachamento|terra|rosca|remada|leg press|barra|flex(?:ao|oes)|esteira|cardio|series?|repeticoes)\b|\b\d+\s?x\s?\d+)'
    r'|\b(?:treinei|malhei|corri|pedalei|nadei)\b|\b(?:comi|almocei|jantei|lanchei|tomei cafe)\b'
    r'|\b(?:meu|minha|meus|minhas)\s+(?:treino|treinos|ficha|fichas|evolucao|peso|dieta|proteina|calorias|metas?|carga|cargas)\b'
    r'|\bquant[ao]s? (?:de )?(?:calorias?|proteinas?|treinos?|vezes)\b.{0,20}\b(?:eu|comi|treinei|fiz)\b|\bevoluindo\b')


def pede(mensagem: str) -> bool:
    return bool(_PEDE.search(_simples(mensagem)))


_T = {'type': 'string'}
_DIA_P = {'type': 'string', 'description': 'hoje, ontem ou dd/mm (vazio = hoje).'}
_LINHAS = {'type': 'array', 'items': {'type': 'string'}}


def _feita(f):
    async def rodar(args: dict) -> str:
        try:
            return f(args)
        except Nao as e:
            return str(e)
    return rodar


def _anotar_treino(a):
    feitos = [_feito(e) for e in exercicios(a.get('exercicios'))]
    r = treinar(feitos, str(a.get('ficha') or ''), a.get('dia'), str(a.get('obs') or ''))
    p = painel()
    meta = p['metas']['treinos']
    return (f'Treino #{r["id"]} anotado em {_data(r["dia"])}: '
            + ('; '.join(f'{e["nome"]} {series_em_texto(e["series"]) or e["obs"]}' for e in r['exercicios']) or r['ficha'] or r['obs'])
            + f'. Dias de treino nesta semana: {p["semanas"][-1]["treinos"]}{f" (meta: {meta})" if meta else ""}.')


def _anotar_comida(a):
    r = comer(a.get('o_que'), a.get('kcal'), a.get('proteina'), a.get('dia'))
    t = painel()['comida']['total']
    return f'Anotado #{r["id"]}: {r["o_que"]}. Hoje até agora: {t["kcal"]} kcal e {t["proteina"]} g de proteína (estimativa).'


def _guardar_ficha(a):
    f = guardar_ficha(a.get('nome'), a.get('exercicios'), a.get('foco') or '')
    return (f'Ficha {f["nome"]} guardada, na tela Treino: ' + '; '.join(linha(e) for e in f['exercicios'])
            + '. Se o usuário quiser horário, use marcar_compromisso com repete.')


def _definir_metas(a):
    nomes = {'peso': 'peso', 'treinos_por_semana': 'treinos', 'kcal_por_dia': 'kcal', 'proteina_por_dia': 'proteina'}
    m = guardar_metas({nomes[k]: v for k, v in a.items() if k in nomes and v not in (None, '')})
    return 'As metas ficaram: ' + (', '.join(f'{k} {v:g}' for k, v in m.items() if v) or 'nenhuma') + '.'


def _apagar(a):
    n = re.sub(r'\D', '', str(a.get('numero') or ''))
    return f'Apagado o #{n}.' if n and banco.apagar_registro_de_treino(int(n)) else 'Não achei esse registro: o número está em ver_treino.'


FERRAMENTAS = [
    ('anotar_peso', 'Anota o peso do usuário, quando ele disser quanto está pesando.',
     {'kg': _T, 'dia': _DIA_P}, ['kg'], _feita(lambda a: peso_em_texto(pesar(a.get('kg'), a.get('dia'))))),
    ('anotar_treino', 'Anota um treino que o usuário já fez. exercicios: uma linha por exercício, com séries, repetições e carga, só o que '
     'ele disse: "supino reto 4x10 40kg", "corrida 5 km 30 min".',
     {'exercicios': _LINHAS, 'ficha': {'type': 'string', 'description': 'O nome da ficha, se seguiu uma.'}, 'dia': _DIA_P, 'obs': _T}, ['exercicios'],
     _feita(_anotar_treino)),
    ('anotar_comida', 'Anota o que o usuário comeu. kcal e proteina são a sua estimativa pra quantidade que ele disse; diga a ele que é estimativa.',
     {'o_que': _T, 'kcal': _T, 'proteina': {'type': 'string', 'description': 'Gramas.'}, 'dia': _DIA_P}, ['o_que', 'kcal', 'proteina'], _feita(_anotar_comida)),
    ('guardar_ficha', 'Guarda uma ficha de treino na tela Treino (ou troca a de mesmo nome). Uma ficha por dia de treino: "Treino A", "Treino B". '
     'exercicios: uma linha cada, "nome séries x repetições descanso": "supino reto 4x8-12 90s".',
     {'nome': _T, 'foco': {'type': 'string', 'description': 'Curto: peito e tríceps.'}, 'exercicios': _LINHAS}, ['nome', 'exercicios'], _feita(_guardar_ficha)),
    ('ver_treino', 'O que está anotado do usuário: peso e ritmo, treinos, carga por exercício, fichas, alimentação e metas. Use antes de falar da '
     'evolução dele ou de montar uma ficha. As contas já vêm feitas: não refaça.', {}, [], _feita(lambda a: em_texto(painel()))),
    ('metas_do_treino', 'Define as metas do usuário. Só o que ele disser; vazio não muda.',
     {'peso': _T, 'treinos_por_semana': _T, 'kcal_por_dia': _T, 'proteina_por_dia': _T}, [],
     _feita(_definir_metas)),
    ('apagar_do_treino', 'Apaga um peso, treino, comida ou ficha pelo número (ver_treino).', {'numero': _T}, ['numero'], _feita(_apagar)),
]


# — A comida pela tela ————————————————————————————————————————————————————————————
async def estimar(o_que: str) -> tuple[dict, str]:
    """(kcal e proteína, quem estimou) de "2 ovos e pão". mesa.Nao se nenhuma IA respondeu."""
    from . import mesa
    texto, quem = await mesa.alguem('treino', 'Você estima calorias e proteína de refeições brasileiras. Porção comum quando ele não diz a quantidade.',
                                    f'Refeição: {json.dumps(o_que[:300], ensure_ascii=False)}\nResponda só com um JSON: {{"kcal": número, "proteina": gramas}}')
    d = mesa.so_o_json(texto) or {}
    return {'kcal': numero(d.get('kcal')), 'proteina': numero(d.get('proteina'))}, quem


def notas(hoje: date) -> list[dict]:
    """Pra notas.py: a semana em que a meta de treinos já depende de não faltar mais."""
    p, meta = painel(hoje), metas()['treinos']
    if not meta or not p['treinos']:
        return []
    feitos, restam = p['semanas'][-1]['treinos'], 7 - hoje.weekday()
    treinou_hoje = p['treinos'][0]['dia'] == hoje.isoformat()
    falta, dias = meta - feitos, restam - treinou_hoje
    if falta <= 0 or falta != dias:
        return []
    return [{'chave': f'treino:{segunda(hoje)}', 'quem': 'ed',
             'texto': f'Você treinou {feitos} de {meta} nesta semana. Pra bater a meta, não dá mais pra pular dia até domingo.'}]
