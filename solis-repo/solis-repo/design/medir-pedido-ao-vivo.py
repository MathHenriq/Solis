"""Onde o modo Pedido ao vivo gasta o tempo (pedido_ao_vivo.py): do texto do
pedido pronto até o primeiro som, pelo mesmo caminho de produção (a sessão do
Gemini Live aberta antes, o texto conferido entrando, a voz saindo), separado em
três partes quando há ferramenta:

  - decidir: do texto entrar até o Gemini pedir a ferramenta;
  - ferramenta: o Solis rodando a ferramenta (corpo.rodar);
  - depois: da resposta da ferramenta voltar até o primeiro som.

Roda numa CÓPIA do banco (os lembretes e compromissos de teste não caem nos
dados do Matheus), e os pedidos são texto escrito aqui, nada gravado dele.

    $env:SOLIS_BANCO = <cópia do banco>
    python design/medir-pedido-ao-vivo.py [filtro ...]
"""
import asyncio
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'backend'))
from solis import banco, conexoes, pedido_ao_vivo, personalidades  # noqa: E402

PEDIDOS = [
    'Que horas são?',
    'Quanto é 15 vezes 3?',
    'Qual a capital da Austrália?',
    'Qual a cotação do dólar hoje?',
    'Como está o tempo lá fora?',
    'O que eu tenho amanhã?',
    'Quando é o próximo jogo do Flamengo?',
    'Me lembra de beber água daqui a 20 minutos.',
    'Quantos dias faltam pro Natal?',
    'Pesquisa o preço do PS5 hoje.',
    # As pesquisas na internet (01/12/2026: o extrator leve e o "Deixa eu ver.").
    'Quais são as notícias de hoje?',
    'Qual o preço da gasolina hoje?',
    'Quais filmes estão em cartaz no cinema esta semana?',
    'Quem ganhou o Oscar de melhor filme este ano?',
    # Os jogos e o clima (01/12/2026: a conexão aberta e o time guardado).
    'Como foi o último jogo da Seleção Brasileira?',
    'O Palmeiras ganhou o último jogo?',
    'Como está o tempo em São Paulo agora?',
    # A reunião e a ata (03/12/2026: reuniao.py). Precisa de uma reunião na agenda e
    # de uma ata guardada no banco da cópia.
    'Cheguei, reunião em 20 minutos, resume a ata.',
    'O que eu fiquei de fazer pra reunião de hoje?',
]


async def um(pedido: str) -> dict:
    voz = personalidades.voz_gemini(personalidades.de('solis'))
    s = pedido_ao_vivo.Sessao(None, voz)
    # Como na escuta: a sessão abre quando ouve "Solis", e o pedido chega depois.
    # Quanto ela leva pra abrir: no "Solis, que horas são?" dito de uma vez, a
    # abertura começa no fim da frase e entra inteira na espera.
    ta = time.perf_counter()
    await s.abrir()
    abrir_s = round(time.perf_counter() - ta, 2)
    # Como na escuta (main._aquecer): no "Solis", as fontes do corpo abrem a
    # conexão, e o pedido chega ~1,5 s depois (ele falando, a transcrição).
    conexoes.aquecer('busca', 'dados')
    await asyncio.sleep(1.5)
    marcas = {'ferramentas': []}
    rodar = s.corpo.rodar

    async def rodar_medindo(nome, args):
        t = time.perf_counter()
        marcas.setdefault('pediu', t)
        saida = await rodar(nome, args)
        marcas['ferramentas'].append((nome, round(time.perf_counter() - t, 2)))
        marcas['voltou'] = time.perf_counter()
        return saida

    s.corpo.rodar = rodar_medindo
    som = []

    async def audio(_):
        if not som:
            som.append(time.perf_counter())

    t0 = time.perf_counter()
    try:
        r = await s.responder(pedido, audio)
    except pedido_ao_vivo.Falhou as e:
        await s.fechar()
        return {'pedido': pedido, 'abrir': abrir_s, 'falhou': str(e)}
    await s.fechar()
    linha = {'pedido': pedido, 'abrir': abrir_s, 'primeiro_som': r.primeiro_som, 'disse': r.disse[:120],
             'ferramentas': marcas['ferramentas'], 'passou': r.passar, 'aviso': r.aviso}
    if 'pediu' in marcas and som:
        linha['decidir'] = round(marcas['pediu'] - t0, 2)
        linha['ferramenta'] = round(marcas['voltou'] - marcas['pediu'], 2)
        linha['depois'] = round(som[0] - marcas['voltou'], 2)
    return linha


async def main():
    filtros = [f.lower() for f in sys.argv[1:]]
    banco.migrar() if hasattr(banco, 'migrar') else None
    for p in PEDIDOS:
        if filtros and not any(f in p.lower() for f in filtros):
            continue
        print(json.dumps(await um(p), ensure_ascii=False), flush=True)
        await asyncio.sleep(2)  # sem pressa: a cota grátis do Gemini


asyncio.run(main())
