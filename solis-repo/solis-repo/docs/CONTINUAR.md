# Continuar daqui

O bastão entre sessões: o que foi feito por último, o próximo passo e o que só dá pra fazer no
notebook. **Quem abrir uma sessão nova começa por aqui**, e quem terminar uma etapa atualiza este
arquivo no mesmo commit. O repositório é público: nada pessoal, nem chave, nem token aqui.

Última atualização: 28/12/2026, numa sessão na nuvem.

## Onde paramos

**O rumo mudou em 27/12/2026: o Solis é só pro Matheus**, um workspace dele, e não mais um produto em
construção. A decisão, o que ela destrava e o que sai da fila: `docs/VISAO.md`, "O rumo". A regra
está no `CLAUDE.md`. O Atlas já pesquisa com esse filtro (antes contava contra a ferramenta que não
pode ser vendida).

O que está pronto na frente **O app instalado**, e serve pra ele:
- `npm run instalador` gera um `.exe` de ~310 MB (no `main`). O app liga o servidor escondido, religa
  se ele cair e o desliga com calma ao fechar. Testado no notebook de ponta a ponta. Como funciona:
  `backend/README.md`, "O app instalado".
- **Morar no Windows** (`backend/README.md`, mesmo nome): inicia com o Windows, fica na bandeja ao
  fechar, `Ctrl + Alt + S` chama de qualquer programa, um Solis só. Testado num Windows do GitHub com
  servidor de mentira (`.github/workflows/janela.yml`, verde); falta o notebook dele.

**28/12/2026: juntar várias coisas e testar depois.** O Matheus decidiu seguir sem o teste do instalador:
construir uma coisa atrás da outra, e ele testa tudo numa bateria. A lista dela é "Conferir no notebook",
abaixo; tudo o que for feito entra lá. Prontos na nuvem neste dia:
- **o compromisso que se repete** (`backend/README.md`, "Compromissos");
- **os avisos com o nome e o ícone do Solis**, e clicar neles ou na ilha da chamada abre a janela;
- **os agentes** (`docs/AGENTES.md`, "A equipe, desde 28/12"; a tela Agentes).

## O próximo passo

Seguir juntando, nesta ordem (proposta; ele não escolheu a ordem):

1. **O consumo das IAs**: quanto cada cérebro e cada agente gastou, com o que falta da cota.
2. **Os três níveis de interrupção**: o que toca na hora, o que espera e o que só aparece na tela.
3. **O escritório dos agentes**, que ele quer em 3D (biblioteca nova: pede o OK dele).
4. **A reserva do modo Conversa.**

Dependem dele: a voz até o "pronto quando" do painel (uso real), as câmeras (quais são e o que notar), o
Telegram (a conta do bot) e o servidor do cérebro na nuvem.

Achado pra encaixar: **"Trabalha na Syngenta."** é o exemplo na instrução da extração de memórias, e
modelo pequeno às vezes copia o exemplo. Trocar só medindo: cada frase mudada ali muda os acertos.

## Pendências pequenas

- Não disputar a placa de vídeo durante um jogo: só no notebook.
- No celular (390 px), o nome do cérebro fica por cima dos ícones da caixa de escrever, e o "+" por cima do sol
  no topo. Já era assim; o visual do celular é provisório.

A lista inteira do que falta e o que espera decisão dele: `docs/progresso.html`.

## Trabalhar na nuvem

```bash
cd solis-repo                        # o projeto fica nesta subpasta do repositório
npm install
cd backend && python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/python -m pytest -q
```

- O notebook e o GitHub usam Python 3.14. No Linux, os testes que só valem no Windows são pulados.
- Cada push no `main` que toca o servidor ou o front roda a suíte num Linux do GitHub
  (`.github/workflows/servidor.yml`), e o resultado abre sem login na página Actions. Ficou
  vermelho de 03 a 27/12 sem ninguém ver: conferir depois de cada push.
- Não existe na nuvem: Windows, `.exe`, microfone, tela, câmera, Ollama, o banco e as chaves do
  Matheus. O que precisar de cérebro se testa com o cérebro falso dos testes. Não pedir chave no chat.
- O que for escrito sem testar no Windows sai marcado aqui, em "Conferir no notebook".

## Conferir no notebook (a bateria)

De 28/12, com cérebros de verdade (na nuvem, só o de mentira):
- **agenda**: "treino toda terça e quinta às 19h", "cancela o treino desta quinta", "o que eu tenho semana que
  vem?". Medir com o qwen3:8b e a Groq se usam `repete` e `desmarcar_compromisso`;
- **agentes**: "cria um agente que…", "pede pro Atlas comparar X e Y", uma missão pro Gerente na tela, a mesma
  coisa pela voz. Medir: escolhem o agente certo? o Gerente divide bem? quanto gasta da Groq grátis?
- repetir a medição das ferramentas: são três a mais (`desmarcar_compromisso`, `chamar_agente`, `criar_agente`);
- **avisos**: chegam como "Solis", com o ícone, e clicar abre a janela (o clique no aviso de verdade não foi
  testado; o endereço `solis:` que ele chama, sim). Clicar na ilha durante uma chamada também abre.

De morar no Windows (27/12), que só vale no Solis **instalado** (no `tauri dev`, só o atalho):
- `npm run instalador`, instalar e abrir. O banco é o mesmo; o tema e a escuta ligada se refazem uma
  vez na tela;
- fechar no X, usar outro programa e dizer "Solis": responde pela ilha. Depois `Ctrl + Alt + S`,
  sem dizer nada;
- reiniciar o PC: o ícone aparece perto do relógio, sem janela, e o "Solis" responde. Medir quanto
  demora do login até responder;
- deixar na bandeja por horas e chamar de novo (no GitHub, só segundos escondido); olhar o consumo de
  CPU no Gerenciador de Tarefas, que não consegui medir lá.

Da primeira abertura (27/12):
- abrir o Solis de sempre: continua "Olá, Matheus.", com as conversas e a ordem dos cérebros;
- sem pressa, não é o uso dele: num banco vazio, no app instalado, a tela aparece, "Criar uma chave grátis" abre o navegador, e
  uma chave de verdade da Groq liga (na nuvem, a conferência da chave foi simulada);
- as instruções e as ferramentas agora dizem "o usuário" em vez do nome. Nenhum modelo foi chamado
  na nuvem: repetir a medição das ferramentas com o qwen3:8b e com a Groq;
- a ferramenta MCP `memorias_do_matheus` virou `memorias_do_usuario`: se alguma permissão ou
  instrução do Claude Code cita o nome antigo, trocar.

Do Matheus: os testes com microfone, câmera e chamada de
verdade, listados em "Esperando você" no painel.

## Só existe no notebook

De propósito fora do git: o instalador gerado, as gravações pra treinar a palavra "Solis", as
amostras de voz das personalidades (ele ainda vai escolher), o banco e as chaves.

## Regras dele que não estão no CLAUDE.md

- **Manual, só uma vez** (desde a mudança de rumo; antes era "nada manual pro cliente"). Instalar ou
  configurar algo à mão uma vez pode, se valer a pena; o que se repete no dia a dia é automático.
- **Toda escolha de ferramenta vem com 4 opções**: grátis boa, grátis média, paga boa, paga
  média, com o custo por mês no uso dele. Grátis perto da paga:
  fica a grátis. Paga muito melhor e barata: vale pagar.
- **Dinheiro se decide depois.** Não travar a construção: construir o que não depende do
  pagamento e anotar a escolha em "Esperando você".
- **A Groq fica na conta grátis.** Não oferecer a paga de novo sem dado novo e medido.
- **Dependência nova e download pedem o OK dele.** Contas, quem cria é ele.
- **A ata de reunião só é guardada com o clique dele**, nunca sozinha.
- **Commits pequenos**, enviados pro GitHub. Entrega grande atualiza `docs/progresso.html` e o
  publica no endereço que está no `CLAUDE.md`.
