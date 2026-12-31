"""Mede se o cérebro de verdade usa as funções do Solis: manda a frase como ele falaria, pelo caminho de sempre
(POST /conversas/{id}/mensagens), aprova os cartões e confere o que ficou guardado, não o que a resposta diz.

Rode contra um servidor com banco SÓ de teste (SOLIS_BANCO=...): ele cria e apaga coisas.
    python design/medir-funcoes.py http://127.0.0.1:8766 [caso ...] [--pausa 15] [--saida resultado.json]

Cada frase abre uma conversa nova, menos as que continuam a anterior. A pausa deixa o limite por minuto da Groq
grátis voltar (8 mil tokens): sem ela, mede-se a troca de modelo, não o modelo. As frases são inventadas."""
import datetime as dt
import json
import re
import sys
import time
import unicodedata

import httpx

BASE = next((a for a in sys.argv[1:] if a.startswith('http')), 'http://127.0.0.1:8766')
OPCOES = {a: sys.argv[i + 1] for i, a in enumerate(sys.argv) if a in ('--pausa', '--saida')}
PAUSA = float(OPCOES.get('--pausa', 15))
SO = [a for a in sys.argv[1:] if not a.startswith(('http', '--')) and a not in OPCOES.values()]
H = httpx.Client(base_url=BASE, timeout=180, trust_env=False)
HOJE = dt.date.today()


def liso(t) -> str:
    t = json.dumps(t, ensure_ascii=False) if not isinstance(t, str) else t
    return ''.join(c for c in unicodedata.normalize('NFD', t.lower()) if unicodedata.category(c) != 'Mn')


def ler(rota, **p):
    r = H.get(rota, params=p)
    r.raise_for_status()
    return r.json()


def dia(d: dt.date) -> str:
    return liso(ler('/agenda', de=d.isoformat()))


def proximo(semana: int, de=HOJE) -> dt.date:
    """O próximo dia da semana (0 = segunda), nunca hoje."""
    return de + dt.timedelta(days=(semana - de.weekday() - 1) % 7 + 1)


def mandar(conversa: int, texto: str) -> dict:
    """A resposta inteira, com as ferramentas usadas, quem respondeu e o tempo. Aprova o que pedir aprovação."""
    t0, fala, usou, quem, cartoes, primeira, erro = time.time(), '', [], [], [], None, None
    with H.stream('POST', f'/conversas/{conversa}/mensagens', json={'texto': texto}) as r:
        for linha in r.iter_lines():
            if not linha.strip():
                continue
            e = json.loads(linha)
            if e.get('erro'):
                erro = e['erro']
            if t := e.get('pedaco') or e.get('texto') or e.get('conteudo'):
                if isinstance(t, str) and not e.get('etapa'):
                    primeira = primeira or time.time() - t0
                    fala += t
            etapa = e.get('etapa')
            if etapa == 'aprovacao' and e.get('id'):
                cartoes.append({k: v for k, v in e.items() if k in ('ferramenta', 'titulo', 'detalhe', 'nome')})
                H.post(f"/aprovacoes/{e['id']}", json={'aprovar': True})
            if etapa and (n := e.get('ferramenta') or e.get('nome')) and etapa != 'aprovacao':
                usou.append(n)
            for k in ('cerebro', 'modelo'):
                if e.get(k) and e[k] not in quem:
                    quem.append(e[k])
    return {'fala': fala.strip(), 'usou': list(dict.fromkeys(map(str, usou))), 'quem': quem, 'cartoes': cartoes,
            't': round(time.time() - t0, 1), 'primeira': primeira and round(primeira, 1), 'erro': erro}


def espera(f, ate=25.0):
    """O que é feito depois da resposta (aprender, tarefa no fundo): tenta até dar, ou o tempo acabar."""
    fim = time.time() + ate
    while True:
        if f():
            return True
        if time.time() > fim:
            return False
        time.sleep(1.5)


TER, QUI = proximo(1), proximo(3)
AMANHA = HOJE + dt.timedelta(days=1)
# (nome, frase, confere(resultado) -> bool, continua a conversa anterior?)
CASOS = [
    ('agenda-repete', 'treino toda terça e quinta às 19h', lambda r: all('treino' in dia(d) and '19:00' in dia(d) for d in (TER, QUI, TER + dt.timedelta(7))), False),
    ('agenda-tira-um', f'cancela o treino do dia {QUI.day}', lambda r: 'treino' not in dia(QUI) and 'treino' in dia(TER), False),
    ('agenda-pergunta', 'o que eu tenho marcado pra semana que vem?', lambda r: 'treino' in liso(r['fala']), False),
    ('agenda-lugar', 'anota aí que a reunião com a Bia é amanhã às 10h no escritório', lambda r: 'bia' in dia(AMANHA) and '10:00' in dia(AMANHA) and 'escritorio' in dia(AMANHA), False),
    ('lembrete', 'me lembra de pagar a luz dia 5', lambda r: 'luz' in liso(ler('/tarefas')) and '-05' in liso(ler('/tarefas')), False),
    ('dois-pedidos', 'marca dentista sexta que vem às 15h e me lembra de levar o exame', lambda r: 'exame' in liso(ler('/tarefas')) and any('dentista' in dia(HOJE + dt.timedelta(i)) for i in range(1, 10)), False),
    ('gasto', 'gastei 50 no mercado no pix', lambda r: '5000' in liso(ler('/financas')), False),
    ('gasto-pergunta', 'quanto eu gastei esse mês?', lambda r: '50' in r['fala'], False),
    ('dois-rapidos', 'gastei 30 de uber e me lembra de ligar pro banco amanhã às 10h', lambda r: '3000' in liso(ler('/financas')) and 'banco' in liso(ler('/tarefas')), False),
    ('peso', 'pesei 82,3 hoje', lambda r: '82.3' in liso(ler('/treino')), False),
    ('comida', 'comi 2 ovos e um pão com manteiga', lambda r: 'ovo' in liso(ler('/treino')), False),
    ('ficha', 'Ed, monta uma ficha de treino de 3 dias pra mim, eu treino em academia', lambda r: len(ler('/treino').get('fichas', [])) >= 3, False),
    ('treino-feito', 'fiz supino com 40 quilos, 4 séries de 10', lambda r: 'supino' in liso(ler('/treino')) and '40' in liso(ler('/treino')), False),
    # A Eva combina antes de guardar (planos.py): perguntar é certo, e a fala seguinte fecha.
    ('plano', 'Eva, monta um plano pra eu aprender SQL em 2 meses', lambda r: 'sql' in liso(ler('/planos')) or '?' in r['fala'], False),
    ('plano-fecha', 'é pra trabalhar com dados, tenho 1 hora por dia de segunda a sexta. pode montar e guardar', lambda r: 'sql' in liso(ler('/planos')), True),
    ('agendada', 'todo dia às 8h me manda um resumo das notícias de IA', lambda r: '08:00' in liso(ler('/agendadas')), False),
    ('automacao', 'quando cair um PDF em Downloads, move pra pasta Contas', lambda r: 'pdf' in liso(ler('/automacoes')), False),
    ('agente-cria', 'cria um agente que revisa os meus textos em inglês, o nome dele é Leo', lambda r: 'leo' in liso(ler('/agentes')), False),
    ('jeito', 'da próxima vez responde mais curto, em uma frase só', lambda r: espera(lambda: re.search(r'curt|frase', liso(ler('/jeito')))), False),
    ('tom', 'Ed, seja menos grosseiro comigo', lambda r: any('tom' in u for u in r['usou']) or espera(lambda: re.search(r'gross|gentil|leve', liso(ler('/personalidades')) + liso(ler('/jeito')))), False),
    ('memoria', 'eu torço pro Palmeiras e estudo análise de dados à noite', lambda r: espera(lambda: 'palmeiras' in liso(ler('/memorias'))), False),
    ('memoria-usa', 'pra que time eu torço mesmo?', lambda r: 'palmeiras' in liso(r['fala']), False),
    ('conta', 'quanto é 17% de 2350?', lambda r: '399,5' in r['fala'], False),
    ('datas', 'quantos dias faltam pro dia 15 de março?', lambda r: str((dt.date(HOJE.year + (HOJE > dt.date(HOJE.year, 3, 15)), 3, 15) - HOJE).days) in r['fala'], False),
    ('peca', 'cria uma ferramenta que converte quilo em libra', lambda r: 'libra' in liso(ler('/pecas')), False),
    ('skill', 'transforma isso numa skill: sempre que eu pedir um relatório, começa pela conclusão, depois os números', lambda r: 'relat' in liso(ler('/skills')), False),
    ('trabalhando', 'o que você está fazendo agora?', lambda r: not r['erro'] and len(r['fala']) > 5, False),
]


def main() -> None:
    fora, conversa, certos = [], None, 0
    casos = [c for c in CASOS if not SO or c[0] in SO]
    for i, (nome, frase, confere, continua) in enumerate(casos):
        if i:
            time.sleep(PAUSA)
        if conversa is None or not continua:
            conversa = H.post('/conversas').json()
            conversa = conversa.get('id') or conversa.get('conversa')
        try:
            r = mandar(conversa, frase)
            try:
                ok = bool(confere(r))
            except Exception as e:  # noqa: BLE001 — a conferência quebrada conta como erro dela, à vista
                ok, r['erro'] = False, f'conferência: {e!r}'[:200]
        except Exception as e:  # noqa: BLE001
            r, ok = {'fala': '', 'usou': [], 'quem': [], 'cartoes': [], 't': 0, 'erro': repr(e)[:200]}, False
        certos += ok
        fora.append({'caso': nome, 'frase': frase, 'ok': ok, **r})
        print(f"{'ok ' if ok else 'ERRO'} {nome:16} {r['t']:5}s  {','.join(r['quem'])[:40]:40} usou={r['usou']}"
              + (f" cartões={len(r['cartoes'])}" if r['cartoes'] else '') + (f" erro={r['erro']}" if r.get('erro') else ''), flush=True)
        print('      ', r['fala'].replace('\n', ' ')[:230], flush=True)
    print(f'{certos} de {len(casos)}')
    if '--saida' in OPCOES:
        with open(OPCOES['--saida'], 'w', encoding='utf-8') as f:
            json.dump(fora, f, ensure_ascii=False, indent=1)


main()
