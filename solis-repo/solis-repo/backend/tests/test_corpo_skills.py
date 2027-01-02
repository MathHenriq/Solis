"""As skills do Matheus pros outros cérebros (skills.do_corpo, a ferramenta Skill
do corpo): antes só o Claude seguia (PARIDADE.md). A Groq é simulada; as
skills ficam na casa de mentira dos testes (conftest)."""
import asyncio
import json
from pathlib import Path

import httpx
import pytest

from solis import apis, banco, cofre, corpo, roteador, skills


@pytest.fixture
def com_skills(skills_numa_casa_de_mentira):
    """Uma da Anthropic (fica de fora), uma da conta dele, uma escrita no Solis e uma desligada."""
    base = skills_numa_casa_de_mentira / '.claude' / 'skills' / 'synced' / 'org_conta'
    base.mkdir(parents=True)
    (base / 'manifest.json').write_text(json.dumps({'skills': [
        {'name': 'docx', 'description': 'Word documents.', 'source': 'anthropic'},
        {'name': 'slides-wit', 'description': 'Gera os slides da aula do Núcleo WIT. Tema escuro, roxo.',
         'source': 'plugin'},
    ]}), encoding='utf-8')
    for nome, texto in (('docx', 'Use python-docx.'), ('slides-wit', 'Faça um .html com tema escuro e roxo lavanda.')):
        (base / nome).mkdir()
        (base / nome / 'SKILL.md').write_text(f'---\nname: {nome}\ndescription: x\n---\n{texto}\n', encoding='utf-8')
    (base / 'slides-wit' / 'modelo.html').write_text('<html></html>', encoding='utf-8')
    skills.salvar('resumo-reuniao', 'Resume uma reunião em tópicos curtos.', 'Três tópicos, no máximo.', ['claude'])
    skills.salvar('desligada', 'Não deve aparecer.', 'Nada.', ['claude'])
    skills.ligar('desligada', False)


def test_so_as_dele_e_ligadas_vao_pro_corpo(com_skills):
    nomes = [s['nome'] for s in skills.do_corpo()]
    assert nomes == ['resumo-reuniao', 'slides-wit']
    assert next(s for s in skills.do_corpo() if s['nome'] == 'slides-wit')['descricao'] == \
        'Gera os slides da aula do Núcleo WIT.'
    texto = skills.texto_pro_corpo('slides-wit')
    assert 'tema escuro e roxo lavanda' in texto and 'modelo.html' in texto
    with pytest.raises(skills.SkillInvalida):
        skills.texto_pro_corpo('docx')


def sse(*eventos):
    return '\n\n'.join([f'data: {json.dumps(e)}' for e in eventos] + ['data: [DONE]']) + '\n\n'


def resposta(*eventos):
    return httpx.Response(200, text=sse(*eventos), headers={'content-type': 'text/event-stream'})


class Gravador:
    def __init__(self):
        self.lista = []

    def marcar(self, etapa, **dados):
        self.lista.append((etapa, dados))


def test_a_groq_pede_a_skill_sem_cartao_e_segue(com_skills):
    banco.guardar_ajuste('chave:groq', cofre.selar('gsk_x'))
    banco.guardar_ajuste('modelo:groq', 'openai/gpt-oss-120b')
    vistos = []

    def rota(req):
        vistos.append(json.loads(req.content))
        if len(vistos) == 1:
            return resposta({'choices': [{'delta': {'tool_calls': [{'index': 0, 'id': 'c1', 'type': 'function',
                'function': {'name': 'Skill', 'arguments': json.dumps({'skill': 'slides-wit'})}}]}}]})
        return resposta({'choices': [{'delta': {'content': 'Segui a skill.'}}]})

    g = Gravador()
    c = corpo.Corpo(1, g, navegar=False, cerebro='groq')
    saida = asyncio.run(_juntar(apis.responder('groq', 'sis', 'faz os slides', g, httpx.MockTransport(rota), corpo=c)))
    assert saida == 'Segui a skill.'
    assert not [d for e, d in g.lista if e == 'aprovacao']
    assert [(d['ferramenta'], d['alvo'], d['ok']) for e, d in g.lista if e == 'ferramenta'] == \
        [('Skill', 'slides-wit', True)]
    devolvido = [m['content'] for m in vistos[-1]['messages'] if m.get('role') == 'tool']
    assert 'tema escuro e roxo lavanda' in devolvido[0]
    spec = next(t for t in vistos[0]['tools'] if t['function']['name'] == 'Skill')
    assert spec['function']['parameters']['properties']['skill']['enum'] == ['resumo-reuniao', 'slides-wit']


async def _juntar(fluxo):
    return ''.join([p async for p in fluxo])


def test_o_sistema_lista_as_skills_e_a_fase_leve_passa_o_pedido(com_skills):
    lista = skills.do_corpo()
    sistema = roteador.sistema_para('groq', com_o_corpo=True, skills=lista)
    assert 'chame Skill com o nome ANTES' in sistema and '- slides-wit: Gera os slides' in sistema
    leve = roteador.notas_do_cerebro('groq', [])
    assert 'resumo-reuniao, slides-wit' in leve and roteador.PASSA in leve


def test_sem_skills_nada_muda():
    assert roteador.nota_skills([]) == ''
    c = corpo.Corpo(1, navegar=False)
    assert c.lista_skills() == [] and not c.tem('Skill')


@pytest.mark.parametrize('qual, certos', [('escritas_com_a_regra', 18), ('escritas_depois', 15)])
def test_o_solis_escolhe_a_skill_que_combina(monkeypatch, qual, certos):
    """Esquecer uma é ruim; abrir a errada é pior: nenhuma a mais. As `escritas_depois` são frases que a regra não conhecia."""
    d = json.loads((Path(__file__).parent / 'dados' / 'pedidos_de_skill.json').read_text(encoding='utf-8'))[qual]
    monkeypatch.setattr(skills, 'listar', lambda: [{'nome': n, 'descricao': x, 'origem': 'solis', 'ligada': True} for n, x in d['skills'].items()])
    monkeypatch.setattr(skills, '_caminho', lambda n: n)
    achou = [skills.que_combina(t) for t, _ in d['pedem']]
    assert sum(a == c for a, (_, c) in zip(achou, d['pedem'])) >= certos
    assert not [a for a, (_, c) in zip(achou, d['pedem']) if a and a != c] and not [t for t in d['nao_pedem'] if skills.que_combina(t)]


def _vai(monkeypatch, cerebro: str, texto: str) -> tuple[str, bool, list]:
    """(o que o cérebro recebeu, se foi com as ferramentas, os passos na tela)."""
    from solis import cerebros, ollama
    visto, g = {}, Gravador()

    def fala(**k):
        async def fluxo():
            visto.update(k)
            yield 'ok'
        return fluxo()

    async def abrir(nome, sistema, prompt, etapas=None, **k):
        return fala(texto=prompt, corpo=k.get('corpo'))

    async def conversar(modelo, historico, *a, **k):
        return fala(texto=k['projeto'], corpo=None)
    monkeypatch.setattr(cerebros, 'abrir', abrir)
    monkeypatch.setattr(ollama, 'conversar', conversar)
    monkeypatch.setattr(cerebros, 'pausa', lambda n: None)
    c = banco.nova_conversa()
    m = banco.adicionar(c, 'pessoa', texto)

    async def ler():
        r = await roteador.responder([cerebro], 'qwen3:8b', c, [{'id': m, 'papel': 'pessoa', 'texto': texto, 'privada': False}], [], [], None, texto, g)
        return await _juntar(r[0])
    asyncio.run(ler())
    return visto['texto'], visto['corpo'] is not None, [d['alvo'] for e, d in g.lista if e == 'ferramenta']


def test_o_roteiro_vai_junto_do_pedido_comum(com_skills, monkeypatch):
    """O pedido leve só citava os nomes das skills, e a Groq não avisava que queria uma: respondia sem o roteiro (02/01/2027)."""
    skills.salvar('post-linkedin', 'Escreve um post curto pro LinkedIn.', 'Três frases e uma pergunta.', ['claude'])
    for cerebro in ('groq', 'gemini', 'local'):
        texto, ferramentas, passos = _vai(monkeypatch, cerebro, 'escreve um post pro linkedin sobre o curso')
        assert 'Três frases e uma pergunta.' in texto and not ferramentas and passos == ['post-linkedin'], cerebro
    # Claude e Codex abrem as deles; e o pedido que não é disso vai como sempre.
    for cerebro, pedido in (('claude', 'escreve um post pro linkedin'), ('codex', 'escreve um post pro linkedin'), ('groq', 'quem criou o LinkedIn?'), ('groq', 'cria uma skill de post pro linkedin')):
        texto, _, passos = _vai(monkeypatch, cerebro, pedido)
        assert 'Três frases e uma pergunta' not in texto and not passos, pedido


def test_a_skill_com_arquivos_vai_com_as_ferramentas(com_skills, monkeypatch):
    texto, ferramentas, passos = _vai(monkeypatch, 'groq', 'faz os slides da aula do WIT sobre robôs')
    assert 'Chame Skill com esse nome' in texto and 'roxo lavanda' not in texto and ferramentas and passos == []
    skills.salvar('post-linkedin', 'Escreve um post curto pro LinkedIn.', 'Salve o post num arquivo .md.', ['claude'])
    texto, ferramentas, _ = _vai(monkeypatch, 'groq', 'escreve um post pro linkedin sobre o curso')
    assert 'num arquivo .md' in texto and ferramentas
