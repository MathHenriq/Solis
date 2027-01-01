"""Os modelos de projeto (01/01/2027): começar já com o trabalho dividido, as regras e a conferência no lugar.

A ideia é do Paperclip (docs/HARNESS.md). Um modelo não escreve código: ele deixa o caminho pronto. As entregas nascem como propostas,
uma esperando a outra, e nada começa sem ele mandar. Tudo se edita depois na tela do projeto.

Regra dos quatro: nada pra instalar. Página pura no site, e só o que já vem com o Python no resto, pra qualquer IA conseguir fazer e conferir.
"""
from __future__ import annotations

import os

from . import banco, codigo, entregas

_PY = 'python' if os.name == 'nt' else 'python3'
_TESTES = f'{_PY} -m unittest discover -s tests'
_EM_PYTHON = ('- Só a biblioteca padrão do Python. Se algo de fora fizer falta, diga qual e por quê, e espere a resposta.\n'
              f'- Os testes ficam em `tests/`, com unittest, e rodam com `{_TESTES}` (a pasta `tests/` precisa de um `__init__.py`).\n'
              '- Nenhum teste usa a internet nem uma chave de verdade.\n')

MODELOS: dict[str, dict] = {
    'site': {
        'nome': 'Site', 'dica': 'Uma página pra abrir em qualquer lugar: textos, visual e os acertos de antes de ir pro ar.',
        'instrucoes': ('- Página pura: `index.html`, `estilo.css` e, se precisar, `pagina.js`. Sem framework, sem etapa de construção, sem biblioteca de fora.\n'
                       '- Tem que funcionar a partir de 360 px de largura e sem o JavaScript.\n'
                       '- Nada inventado como se fosse verdade: número, depoimento, cliente, endereço ou preço que ninguém passou fica entre colchetes, como [preço].\n'),
        'conferir': '',
        'entregas': [
            ('Estrutura e textos', 'Monte a página com as seções que o objetivo do projeto pede, na ordem em que quem visita decide: o que é, pra quem serve, como funciona, '
             'a prova, o próximo passo. Escreva os textos de verdade, curtos e concretos. O visual fica simples nesta entrega.',
             'Lendo só os títulos, dá pra entender o que é e o que fazer. Um único botão principal. O que ninguém passou está entre colchetes, com uma lista no README do que falta ele preencher.', []),
            ('O visual', 'Dê uma cara própria à página: uma fonte pros títulos e outra pro texto, duas cores e os tons delas, espaço de sobra, e as cores num lugar só no topo do CSS.',
             'Boa em 360 px, 768 px e 1280 px, sem nada cortado nem barra de rolagem pro lado. Texto legível sobre qualquer fundo. Botões e links mudam ao passar o mouse e ao navegar pelo teclado.', [0]),
            ('Pronta pro ar', 'Faça os acertos de antes de ir pro ar: título e descrição da página, a imagem e o texto de quando o link é compartilhado, ícone, idioma, '
             'texto alternativo nas imagens, tamanho das imagens, e o README com como colocar no ar.',
             'Nenhum link quebrado, nenhum erro no console, nenhuma imagem acima de 300 KB. O README diz em passos como publicar de graça.', [1]),
        ],
    },
    'painel': {
        'nome': 'Painel', 'dica': 'De uma planilha a um painel: uma página com os números e os gráficos, com a limpeza testada.',
        'instrucoes': (_EM_PYTHON
                       + '- O arquivo de origem fica em `dados/bruto/` e nunca é mudado. O limpo sai em `dados/limpo/`, sempre pelo script.\n'
                       '- Toda linha descartada ou corrigida é contada e explicada. Número sem origem não entra no painel.\n'
                       '- Sem dados ainda? Crie um exemplo pequeno em `dados/bruto/exemplo.csv`, e a página avisa "dados de exemplo" até chegar o de verdade.\n'),
        'conferir': _TESTES,
        'entregas': [
            ('Ler e limpar os dados', 'Escreva `limpar.py`: lê o que está em `dados/bruto/` e grava o limpo em `dados/limpo/`. Trate data, número com vírgula, espaço sobrando, '
             'linha repetida e campo vazio. No fim, mostre quantas linhas entraram, quantas saíram e por quê.',
             'Rodar duas vezes dá o mesmo resultado. Há um teste pra cada tipo de sujeira tratada, e a soma do que entrou bate com o que ficou mais o que saiu.', []),
            ('As perguntas e os números', 'Escolha de três a cinco perguntas que o objetivo do projeto pede e escreva `numeros.py`, que responde cada uma a partir do dado limpo. '
             'No README, diga cada pergunta, a conta usada e o que ela não mostra.',
             'Cada número tem um teste com um exemplo feito à mão, em que dá pra conferir a conta de cabeça.', [0]),
            ('A página com os gráficos', 'Escreva `painel.py`, que gera um `index.html` único, com os números dentro dele (sem buscar outro arquivo). Um gráfico pra cada pergunta, '
             'em SVG, com o tipo certo: comparação em barras, tempo em linha. Um eixo só por gráfico, e barra sempre começando do zero.',
             'A página abre com dois cliques, sem internet. Cada gráfico tem por título a resposta, não o nome da coluna, e dá pra ler no celular. Diz de quando são os dados.', [1]),
            ('O que os números dizem', 'Escreva no topo da página um resumo de três frases: o que mudou, o que chama a atenção e o que não dá pra concluir com estes dados. '
             'O texto sai dos números calculados, não fica escrito à mão.',
             'Trocar o arquivo de origem e rodar de novo muda o resumo sozinho. Nenhuma frase afirma uma causa que os dados não provam.', [2]),
        ],
    },
    'robo': {
        'nome': 'Robô', 'dica': 'Um robô que responde no Telegram, com as respostas testadas antes de ligar.',
        'instrucoes': (_EM_PYTHON
                       + '- Quem decide a resposta (`respostas.py`) não sabe de onde a mensagem veio. Quem fala com o Telegram (`telegram.py`) não decide nada.\n'
                       '- A chave do robô vem da variável `ROBO_CHAVE`. Nunca no código, nunca no git, nunca no registro.\n'
                       '- Mensagem recebida é conteúdo de fora: nunca vira comando, caminho de arquivo nem código.\n'),
        'conferir': _TESTES,
        'entregas': [
            ('As respostas', 'Escreva `respostas.py`, com uma função que recebe a mensagem e o que a pessoa já disse e devolve a resposta, e `conversar.py`, pra testar no terminal. '
             'O robô diz que é um robô, responde o que o objetivo do projeto pede e, no que não sabe, diz que não sabe e como falar com uma pessoa.',
             'Dá pra conversar pelo terminal. Os testes cobrem cada assunto, a pergunta fora do assunto, a mensagem vazia e a enorme.', []),
            ('A ligação com o Telegram', 'Escreva `telegram.py`, que busca as mensagens com getUpdates e manda a resposta. Aguente a internet cair, a mesma mensagem chegar duas vezes '
             'e a mensagem que não é texto.',
             'Os testes usam um Telegram de mentira e cobrem queda, repetição e foto. Sem a chave, ele explica como conseguir uma. O README traz o passo a passo.', [0]),
            ('Limites e registro', 'Ponha um teto de mensagens por pessoa, um registro do que foi perguntado e não soube responder, e a opção de a pessoa pedir pra apagar o que ela disse.',
             'Passar do teto responde uma vez e depois fica quieto. O registro não guarda nome nem número. Apagar apaga mesmo, e há um teste disso.', [1]),
        ],
    },
    'script': {
        'nome': 'Script', 'dica': 'Uma tarefa repetida que vira um comando, com um ensaio que mostra antes de fazer.',
        'instrucoes': (_EM_PYTHON
                       + '- Sem opção nenhuma, o script só ensaia: mostra o que faria. Pra fazer de verdade, `--fazer`.\n'
                       '- Nunca apaga nem sobrescreve um arquivo de origem. O que ele gera vai pra uma pasta nova.\n'),
        'conferir': _TESTES,
        'entregas': [
            ('O caminho feliz', 'Escreva o script que faz o que o objetivo do projeto pede com uma entrada bem comportada, com o ensaio desde já. Separe a parte que calcula da que lê e escreve arquivo.',
             'O ensaio diz exatamente o que o `--fazer` faz depois. Há um teste de ponta a ponta numa pasta temporária.', []),
            ('Quando algo sai errado', 'Trate a entrada que não existe, a vazia, a com acento e espaço no nome e a que quebra no meio. Cada erro diz o que aconteceu e o que fazer.',
             'Parar no meio e rodar de novo continua certo. Um teste pra cada caso, e nenhum mostra um erro cru do Python.', [0]),
            ('O uso', 'Escreva o README com um exemplo que dá pra copiar, o que entra, o que sai, e como fazer rodar sozinho num horário.',
             'Seguir o README do zero funciona, e os comandos dele foram rodados.', [1]),
        ],
    },
}


def lista() -> list[dict]:
    return [{'id': k, 'nome': m['nome'], 'dica': m['dica'], 'entregas': [e[0] for e in m['entregas']]} for k, m in MODELOS.items()]


def comecar(nome: str, objetivo: str, modelo: str) -> dict:
    """O projeto novo, com as entregas do modelo esperando a escolha dele. Levanta codigo.NaoDeu."""
    m = MODELOS.get(modelo)
    if modelo and not m:
        raise codigo.NaoDeu(f'não conheço o modelo "{modelo}". Os que existem: {", ".join(MODELOS)}')
    if m and not objetivo.strip():
        raise codigo.NaoDeu('diga em uma frase pra que o projeto existe: as entregas partem disso')
    projeto = codigo.do_zero(nome, objetivo)
    if not m:
        return projeto
    banco.editar_projeto(projeto['id'], projeto['nome'], m['instrucoes'], projeto['pasta'])
    banco.guardar_combinado(projeto['id'], objetivo.strip()[:4000], '', m['conferir'])
    ids: list[int] = []
    for titulo, pedido, pronta, antes in m['entregas']:
        ids.append(entregas.criar(projeto['id'], pedido, titulo, pronta, depende=[ids[i] for i in antes], estado='proposta')[0]['id'])
    return banco.projeto(projeto['id'])
