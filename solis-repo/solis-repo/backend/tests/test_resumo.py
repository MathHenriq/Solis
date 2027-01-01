"""Conversa longa: o começo vira resumo, sem buraco entre o resumo e o fim."""
import asyncio

from solis import apis, banco, memoria, ollama, resumo


def conversa_de(n: int) -> int:
    cid = banco.nova_conversa()
    for i in range(n):
        banco.adicionar(cid, 'pessoa' if i % 2 == 0 else 'solis', f'mensagem {i}')
    return cid


def resume_com(monkeypatch, texto='- resumo'):
    pedidos = []

    async def falso(modelo, instrucao, pedido, **_):
        pedidos.append(pedido)
        return texto
    monkeypatch.setattr(ollama, 'responder_texto', falso)
    return pedidos


def test_conversa_curta_nao_resume(monkeypatch):
    pedidos = resume_com(monkeypatch)
    cid = conversa_de(resumo.JANELA + resumo.LOTE)
    asyncio.run(resumo.resumir('m', cid))
    assert pedidos == [] and banco.resumo(cid) == (None, 0)


def test_passou_do_lote_resume_as_velhas_e_deixa_a_janela(monkeypatch):
    pedidos = resume_com(monkeypatch, '- decidiram usar SQLite')
    cid = conversa_de(resumo.JANELA + resumo.LOTE + 1)
    asyncio.run(resumo.resumir('m', cid))

    texto, mensagens, ate = resumo.para_o_modelo(cid)
    assert texto == '- decidiram usar SQLite'
    assert len(mensagens) == resumo.JANELA
    # Sem buraco: a primeira que vai inteira é a seguinte à última resumida.
    assert mensagens[0]['id'] == ate + 1
    # 31 mensagens: as 11 mais velhas (0 a 10) vão pro resumo, as 20 seguintes não.
    assert 'mensagem 0' in pedidos[0]
    assert pedidos[0].endswith(f'mensagem {resumo.LOTE}')
    assert f'mensagem {resumo.LOTE + 1}' not in pedidos[0]


def test_o_resumo_seguinte_parte_do_anterior(monkeypatch):
    pedidos = resume_com(monkeypatch, '- primeiro')
    cid = conversa_de(resumo.JANELA + resumo.LOTE + 1)
    asyncio.run(resumo.resumir('m', cid))
    for i in range(resumo.LOTE + 1):
        banco.adicionar(cid, 'pessoa', f'nova {i}')
    asyncio.run(resumo.resumir('m', cid))
    assert len(pedidos) == 2 and '- primeiro' in pedidos[1]
    assert 'mensagem 0' not in pedidos[1]  # o que já está no resumo não volta


def test_resumo_falhando_nao_deixa_o_historico_crescer_sem_fim():
    cid = conversa_de(100)
    asyncio.run(resumo.resumir('m', cid))  # o conftest deixa o modelo "indisponível"
    texto, mensagens, _ = resumo.para_o_modelo(cid)
    assert texto is None and len(mensagens) == resumo.JANELA + resumo.LOTE


def test_sem_o_ollama_a_conversa_comum_resume_na_groq_e_a_privada_nao(monkeypatch):
    """31/12/2026: num PC sem modelo local, da mensagem 31 em diante o começo da conversa se perdia."""
    pedidos = []

    async def fora(*a, **k):
        raise ollama.OllamaIndisponivel('fora')

    async def groq(nome, sistema, prompt, esquema, qual=None):
        pedidos.append(prompt)
        return {'resumo': f'- resumo {len(pedidos)}'}
    monkeypatch.setattr(ollama, 'responder_texto', fora)
    monkeypatch.setattr(apis, 'responder_json', groq)
    monkeypatch.setattr(memoria, 'na_nuvem', lambda: True)
    cid = conversa_de(resumo.JANELA + resumo.LOTE + 1)
    assert asyncio.run(resumo.resumir('m', cid))
    texto, mensagens, ate = resumo.para_o_modelo(cid)
    assert texto == '- resumo 1' and len(mensagens) == resumo.JANELA and mensagens[0]['id'] == ate + 1

    # Falas compridas: vai o que cabe no minuto, e o resto no resumo seguinte, sem buraco.
    longa = banco.nova_conversa()
    for i in range(resumo.JANELA + resumo.LOTE + 1):
        banco.adicionar(longa, 'pessoa', f'fala {i} ' + 'x' * 1900)
    asyncio.run(resumo.resumir('m', longa))
    _, mensagens, _ = resumo.para_o_modelo(longa)
    assert len(pedidos[-1]) < 15_000 and 'fala 6 ' in pedidos[-1] and 'fala 7 ' not in pedidos[-1] and mensagens[0]['texto'].startswith('fala 7 ')

    selada = conversa_de(resumo.JANELA + resumo.LOTE)
    banco.adicionar(selada, 'pessoa', 'um segredo', privada=True)
    antes = len(pedidos)
    assert not asyncio.run(resumo.resumir('m', selada)) and len(pedidos) == antes


def test_resumo_vai_no_prompt():
    s = ollama.sistema([], None, '- decidiram usar SQLite')
    assert 'Resumo do começo desta conversa' in s and '- decidiram usar SQLite' in s


# — Título ——————————————————————————————————————————————————————————————————————

def test_titulo_curto_sai_da_primeira_troca_e_fica(monkeypatch):
    pedidos = resume_com(monkeypatch, 'Título: "Sistema de NF-e da loja."\nEscolhi esse porque...')
    cid = banco.nova_conversa()
    banco.adicionar(cid, 'pessoa', 'Quais documentos eu preciso pra emitir NF-e na loja?')
    banco.adicionar(cid, 'solis', 'Certificado A1, inscrição estadual e credenciamento na SEFAZ.')
    assert asyncio.run(resumo.titular('m', cid)) == 'Sistema de NF-e da loja'
    assert banco.conversas()[0]['titulo'] == 'Sistema de NF-e da loja'
    assert 'emitir NF-e' in pedidos[0]
    # Com título, não pergunta de novo.
    assert asyncio.run(resumo.titular('m', cid)) is None and len(pedidos) == 1


def test_sem_resposta_ainda_nao_ha_titulo(monkeypatch):
    pedidos = resume_com(monkeypatch, 'Qualquer')
    cid = banco.nova_conversa()
    banco.adicionar(cid, 'pessoa', 'oi')
    assert asyncio.run(resumo.titular('m', cid)) is None and pedidos == []


def test_ollama_fora_fica_a_primeira_fala_e_tenta_de_novo_depois(monkeypatch):
    cid = banco.nova_conversa()
    banco.adicionar(cid, 'pessoa', 'Me ajuda com o plano da semana')
    banco.adicionar(cid, 'solis', 'Claro.')
    # O conftest já deixa o Ollama "fora".
    assert asyncio.run(resumo.titular('m', cid)) is None
    assert banco.conversas()[0]['titulo'] == 'Me ajuda com o plano da semana'
    resume_com(monkeypatch, 'Plano da semana')
    assert asyncio.run(resumo.titular('m', cid)) == 'Plano da semana'


def test_titulo_longo_e_cortado_numa_palavra():
    longo = 'Uma conversa muito comprida sobre ' + 'assuntos variados ' * 6
    t = resumo._limpar_titulo(longo)
    assert len(t) <= resumo.TITULO_MAX and longo.startswith(t) and not t.endswith(' ')
    assert resumo._limpar_titulo('trabalho na syngenta') == 'Trabalho na syngenta'


def test_titulo_pede_sem_raciocinio():
    # _perguntar e não responder_texto: o conftest troca o responder_texto.
    import json

    import httpx
    pedido = []

    def chat(req):
        pedido.append(json.loads(req.content))
        return httpx.Response(200, json={'message': {'content': 'Plano da semana'}})
    t = asyncio.run(ollama._perguntar('qwen3:8b', 'i', 'x', None, httpx.MockTransport(chat), pensar=False))
    assert t == 'Plano da semana' and pedido[0]['think'] is False
    # Quem não pede não manda o campo: o aprendizado e o resumo seguem iguais.
    asyncio.run(ollama._perguntar('m', 'i', 'x', None, httpx.MockTransport(chat)))
    assert 'think' not in pedido[1]


def test_resumo_e_titulo_sem_raciocinio(monkeypatch):
    """Medido: sem raciocínio, o resumo guardou os mesmos fatos 8x mais rápido.
    O aprendizado, ao contrário, pensa (ver o comentário em memoria.aprender)."""
    pedidos = []

    async def falso(modelo, instrucao, texto, **kw):
        pedidos.append(kw.get('pensar'))
        return 'ok'
    monkeypatch.setattr(ollama, 'responder_texto', falso)
    cid = conversa_de(resumo.JANELA + resumo.LOTE + 2)
    asyncio.run(resumo.resumir('m', cid))
    asyncio.run(resumo.titular('m', cid))
    assert pedidos == [False, False]


# — A conversa íntima não conta na barra lateral o que foi dito ————————————————

def test_conversa_intima_nao_mostra_a_fala_nem_pede_titulo(monkeypatch):
    pedidos = resume_com(monkeypatch, 'Briga com o chefe')
    cid = banco.nova_conversa()
    banco.adicionar(cid, 'pessoa', 'hoje foi um dia pesado demais', intima=True)
    assert banco.conversas()[0]['titulo'] == 'Conversa com a PSIA'
    assert banco.titulos_das_conversas({cid})[0]['titulo'] == 'Conversa com a PSIA'
    banco.adicionar(cid, 'solis', 'Quer me contar?', intima=True)
    assert asyncio.run(resumo.titular('m', cid)) == 'Conversa com a PSIA' and pedidos == []
    # Ela não é segredo, então a busca acha; e ele continua podendo trocar.
    assert [c['id'] for c in banco.conversas(busca='psia')] == [cid]
    banco.guardar_titulo(cid, 'Aquele dia')
    assert banco.conversas()[0]['titulo'] == 'Aquele dia'
    assert banco._con().execute('SELECT titulo FROM conversas WHERE id = ?', (cid,)).fetchone()[0] != 'Aquele dia'  # selado


def test_a_conversa_que_so_tem_algo_intimo_no_meio_guarda_o_titulo(monkeypatch):
    cid = banco.nova_conversa()
    banco.adicionar(cid, 'pessoa', 'Me ajuda com a planilha de gastos')
    banco.adicionar(cid, 'solis', 'Claro.')
    banco.adicionar(cid, 'pessoa', 'hoje foi um dia pesado demais', intima=True)
    assert banco.conversas()[0]['titulo'] == 'Me ajuda com a planilha de gastos'


def test_o_aprendizado_percebe_depois_e_o_titulo_muda(monkeypatch):
    """O modelo deu o título antes de o aprendizado dizer que aquilo era íntimo."""
    from solis import main, memoria
    cid = banco.nova_conversa()
    mid = banco.adicionar(cid, 'pessoa', 'ando meio sem chão')
    banco.adicionar(cid, 'solis', 'Conta mais.')

    async def titular(modelo, conversa):
        banco.guardar_titulo(conversa, 'Alguém sem chão')
        return 'Alguém sem chão'

    async def aprende(*a, **k):
        banco.marcar_privada(mid, intima=True)
        return []

    async def nada(*a, **k):
        return 0
    monkeypatch.setattr(main.resumo, 'titular', titular)
    monkeypatch.setattr(main.resumo, 'resumir', nada)
    monkeypatch.setattr(memoria, 'aprender', aprende)
    monkeypatch.setattr(main.busca, 'indexar_pendentes', nada)
    etapas = main.Etapas(asyncio.Queue())
    asyncio.run(main._depois(etapas, 'm', cid, 'ando meio sem chão', [], mid, 'Conta mais.'))
    assert banco.conversas()[0]['titulo'] == 'Conversa com a PSIA'
    assert [e['titulo'] for e in etapas.lista if e['etapa'] == 'titulo'][-1] == 'Conversa com a PSIA'


def test_sem_o_ollama_a_groq_da_o_titulo_e_o_privado_nao_vai(monkeypatch):
    """01/01/2027: na nuvem não há Ollama, e nenhuma conversa tinha nome."""
    pedidos = []

    async def groq(nome, sistema, prompt, esquema, qual=None):
        pedidos.append(prompt)
        return {'titulo': '"plano da semana."'}
    monkeypatch.setattr(apis, 'responder_json', groq)
    monkeypatch.setattr(memoria, 'na_nuvem', lambda: True)
    cid = banco.nova_conversa()
    banco.adicionar(cid, 'pessoa', 'Me ajuda com o plano da semana')
    banco.adicionar(cid, 'solis', 'Claro.')
    assert asyncio.run(resumo.titular('m', cid)) == 'Plano da semana' and len(pedidos) == 1
    monkeypatch.setattr('solis.psia.le_conversa', lambda *a: False)
    outra = banco.nova_conversa()
    banco.adicionar(outra, 'pessoa', 'isso é privado')
    banco.adicionar(outra, 'solis', 'Guardado.')
    assert asyncio.run(resumo.titular('m', outra)) is None and len(pedidos) == 1
