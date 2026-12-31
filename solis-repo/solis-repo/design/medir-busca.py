"""Mede a busca por palavras (backend/solis/palavras.py): o acervo são os documentos deste repositório, cortados como o Conhecimento corta.

    backend/.venv/bin/python design/medir-busca.py [--ver]

Cada pergunta tem uma expressão que só aparece no trecho com a resposta: acertou se um dos 4 trechos trazidos a tem. As de ruído não têm
nada a ver com o acervo: o certo é não trazer nada. Metade ajusta o piso, a outra metade confere.
"""
import re
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / 'backend'))
from solis import conhecimento, palavras  # noqa: E402

COM_RESPOSTA = [
    ('quantos pedidos por dia a Groq grátis aceita?', r'100 pedidos (por|e)'),
    ('o que acontece com a janela quando eu fecho o app no X?', r'bandeja'),
    ('qual atalho do teclado chama o Solis de outro programa?', r'Ctrl \+ Alt \+ S'),
    ('como são guardadas as memórias privadas no disco?', r'DPAPI'),
    ('qual animação é proibida em loop?', r'(filter|box-shadow)'),
    ('quem é o Atlas na equipe de agentes?', r'Atlas'),
    ('de quem é a casa na beira do lago?', r'PSIA'),
    ('quanto tempo dura cada clima da vila?', r'8 minutos'),
    ('quantas mensagens ficam inteiras antes de virar resumo?', r'20 últimas'),
    ('qual modelo de embeddings foi escolhido?', r'embeddinggemma'),
    ('como o instalador é gerado?', r'npm run instalador'),
    ('quantos quadros por segundo o galpão alcançou?', r'150 quadros'),
    ('como funciona a passagem de bastão entre os cérebros?', r'bast[ãa]o'),
    ('o que o Gerente faz com uma missão?', r'(Gerente|Manager)'),
    ('onde ficam os tokens de cor do design?', r'solis-tokens\.json'),
    ('como desligo a escuta da palavra de ativação?', r'(ativa[çc][ãa]o|escuta)'),
    ('a legenda de reunião guarda a ata sozinha?', r'\bata\b'),
    ('em que porta roda o servidor?', r'8765'),
    ('quais são os três temas da interface?', r'(3|três) temas'),
    ('como o Solis lê um PDF escaneado?', r'OCR'),
    ('que voz do Gemini foi escolhida?', r'Aoede'),
    ('o Codex consegue escrever arquivos no projeto?', r'(read-only|só lê)'),
    ('como faço backup do banco de dados?', r'(solis\.db|backup)'),
    ('qual foi o erro do javali no jogo?', r'javali'),
]
RUIDO = [
    'qual a capital da Mongólia?', 'como faço um bolo de cenoura fofinho?', 'quem ganhou a copa de 2002?', 'quanto custa uma passagem pra Lisboa?',
    'que remédio tomo pra dor de cabeça?', 'me explica a fotossíntese das plantas', 'qual o sentido da vida?', 'como trocar o pneu do carro?',
    'traduz "good morning" pro português', 'quantos planetas tem o sistema solar?', 'conta uma piada de papagaio', 'qual a raiz quadrada de 144?',
    'como tirar mancha de vinho do sofá?', 'que filme de terror eu assisto no cinema?', 'quem pintou a Mona Lisa?', 'como plantar tomate na varanda?',
    'oi, tudo bem?', 'obrigado, ficou ótimo!', 'qual a altura do Everest?', 'me ajuda com a prova de química orgânica',
]


def acervo() -> dict[tuple[str, int], str]:
    arquivos = [*sorted((RAIZ / 'docs').glob('*.md')), RAIZ / 'backend/README.md', *sorted((RAIZ / 'design').glob('*/LEIAME.md'))]
    return {(str(a.relative_to(RAIZ)), i): t for a in arquivos for i, t in enumerate(conhecimento.cortar(a.read_text(encoding='utf-8')))}


def main() -> None:
    textos = acervo()
    for p, r in COM_RESPOSTA:  # a régua antes da medida: a resposta existe no acervo?
        assert any(re.search(r, t) for t in textos.values()), f'ninguém tem a resposta de: {p}'
    for p in RUIDO:  # e o ruído é ruído mesmo? (a "capital da Austrália" estava lá, num exemplo de teste)
        raras = [w for w in palavras.termos(p) if len(w) > 6]
        assert not any(all(w in palavras.termos(t) for w in raras) for t in textos.values() if len(raras) > 1), f'está no acervo: {p}'
    contas: dict = {}
    t0 = time.time()
    palavras.procurar('qualquer coisa', textos, 4, contas=contas)
    palavras.procurar('servidor', textos, 4, contas=contas)
    t1 = time.time()
    palavras.procurar('como o servidor guarda as memórias privadas?', textos, 4, contas=contas)
    print(f'{len(textos)} trechos; a 1ª busca {t1 - t0:.2f} s, as outras {time.time() - t1:.3f} s\n')
    print('piso   acertos (ajuste | conferência)   ruído que passou (ajuste | conferência)')
    for piso in (0.3, 0.4, 0.5, 0.51, 0.53, 0.55, 0.6, 0.7):
        def acertou(par):
            return any(re.search(par[1], textos[k]) for k, _ in palavras.procurar(par[0], textos, 4, piso, contas))
        a, c = [sum(map(acertou, COM_RESPOSTA[i::2])) for i in (0, 1)]
        ra, rc = [sum(bool(palavras.procurar(p, textos, 4, piso, contas)) for p in RUIDO[i::2]) for i in (0, 1)]
        marca = '  <- o de agora' if piso == palavras.PISO else ''
        print(f'{piso:.2f}   {a:2} de {len(COM_RESPOSTA[0::2])} | {c:2} de {len(COM_RESPOSTA[1::2])}'.ljust(41) + f'{ra:2} de {len(RUIDO[0::2])} | {rc:2} de {len(RUIDO[1::2])}{marca}')
    if '--ver' in sys.argv:
        print()
        for p, r in COM_RESPOSTA:
            veio = palavras.procurar(p, textos, 4, contas=contas)
            print('ok   ' if any(re.search(r, textos[k]) for k, _ in veio) else 'FALTA', p, [f'{k[0].split("/")[-1]}:{k[1]} {v:.2f}' for k, v in veio])
        for p in RUIDO:
            if veio := palavras.procurar(p, textos, 4, contas=contas):
                print('RUÍDO', p, [f'{k[0].split("/")[-1]}:{k[1]} {v:.2f}' for k, v in veio])


if __name__ == '__main__':
    main()
