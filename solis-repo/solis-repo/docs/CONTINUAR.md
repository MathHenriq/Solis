# Continuar daqui

O bastão entre sessões: o que foi feito por último, o próximo passo e o que só dá pra fazer no
notebook. **Quem abrir uma sessão nova começa por aqui**, e quem terminar uma etapa atualiza este
arquivo no mesmo commit. O repositório é público: nada pessoal, nem chave, nem token aqui.

Última atualização: 02/01/2027, numa sessão na nuvem.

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

**28/12/2026: juntar tudo e testar depois.** O Matheus pediu pra seguir sem parar nem confirmar: primeiro as funções já
desenhadas, pulando o que depende da opinião dele, depois os desenhos, depois ideias novas. **As que não dependiam dele
estão prontas**, e desde 31/12 no `main`: a tabela está em `backend/README.md`, "As funções de 28/12/2026".
Antes delas: o compromisso que se repete, os avisos com o nome do Solis e a equipe de agentes.

**29/12/2026: a PSIA existe.** Ela pensa com o PC e o Claude juntos (decisão dele): o que ela sabe fica selado no PC, e só os cérebros que
ele liberou leem a conversa. Como funciona, os três níveis e a medida: `backend/README.md`, "A PSIA".

**31/12/2026, O FOCO: "quero deixar 100% funcional e aí vamos seguindo frente a frente".** Cada função medida com a Groq de verdade (grátis), e
o que falha se conserta. O quadro do que já passou está no painel (`docs/progresso.html`).
- **Como medir:** `design/medir-funcoes.py` conversa com um Solis ligado e confere **no banco** se a função fez o que disse. Só frases inventadas, num banco de teste.
- **O limite manda:** 100 pedidos e 200.000 tokens por dia, e 8.000 tokens por minuto, em cada um dos 3 modelos da Groq (no qwen, só 1.000 de resposta por minuto). O que foi feito pra caber: `backend/README.md`, "Cérebros".
- **Passaram:** agenda, tarefas, treino, peso, comida, gastos, planos, memória, automação, agendada, skill, tom, criar agente, o Atlas e uma missão do Gerente.
- **Num PC sem modelo local** (31/12: ele está usando um sem placa de vídeo): a busca vai pelas palavras (`design/medir-busca.py`: 21 de 24), a conversa longa é
  resumida na Groq, o que não deu pra aprender entra numa fila, e pedido grande demais perde o começo da conversa em vez de falhar.
  Só o modelo do PC lê o privado que tem senha.
- **"O servidor está sempre desligado" (31/12):** no desenvolvimento ele pedia um segundo terminal, e a tela ficava presa em "desligado" mesmo depois de ele
  voltar. Os dois consertados: `backend/README.md`, "Todo dia". Longe do PC, só a nuvem resolve: item 0 abaixo.
- **Falta medir:** a voz com microfone, e tudo com o Claude e o Codex (só no notebook). A Arena, o Conselho, o Gerente com dois, a equipe do Ed, o Raio-X e a entrevista
  passaram em 01/01/2027.

**01/01/2027, O SOLIS É O HARNESS DELE:** *"todos meus projetos, tudo vou usar o solis"*, pra abrir mão dos apps do Claude e do Codex. O mundo é do Solis, tem que dar pra
entrar por ele, e não é o foco. Ele estava longe e pediu tudo que não depende dele. Está na branch `claude/eloquent-bardeen-u1p9v0`, **fora do `main` até ele dizer**:
- **Projetos → entregas** (`backend/README.md`, "Projetos: onde o Solis constrói"): cada trabalho numa cópia separada, outra IA confere, ele revê na linha ou apontando na página, e
  segue sozinha quando a cota volta. Com recado no meio, corrida entre duas IAs, desfazer, a aba Arquivos, mandar e trazer do GitHub, a foto da página antes e depois, e os modelos pra começar um site, um painel, um robô ou um script.
- **Agentes:** base de livros de cada um (`.epub` também), o que aprendem com as correções, "só olha", e a resposta assinada por quem respondeu.
- **O Argos**, o agente de benchmark: provas repetíveis com acerto, tempo e custo, a explicação que sobe de nível, e o boletim do trabalho de verdade.
- **Celular:** falar com o Solis pelo Telegram (texto, áudio, foto, aprovar). Um aviso de fora quando a nuvem cai. A PSIA nota no servidor, e os servidores MCP vão na mudança.
- **Agentes → Lugares**, a entrada do escritório e do mundo, e a porta de volta ao lago a pé.
- **02/01/2027, a fila que não dependia dele, feita inteira:** o pedido lembra o que já foi tentado no projeto, dá pra perguntar a uma entrega antiga por que fez assim, **Rotinas** (a tarefa
  agendada de um projeto vira entrega), a skill que nasce do que ele explicou três vezes, a skill que entra sozinha em qualquer cérebro, a missão do Gerente que volta de onde
  parou, e quanto cada entrega gastou. Tudo no `backend/README.md`, em "Projetos", "Agentes" e "Skills".
- **A pesquisa dos outros harnesses:** `docs/HARNESS.md`, com o que entrou, o que vale pegar e o que não vale. O Atlas olha 12 deles toda semana.
- **Medido com a Groq grátis**, e o que falhou foi consertado: os números estão no `backend/README.md`, em cada seção.

## O próximo passo

Decidir com ele, **uma por vez**, na ordem abaixo. Escolha de ferramenta vai com 4 opções e o custo.

0. **O Solis na nuvem, primeiro da fila** (31/12/2026: "quero jogar todas as memórias, e tudo, sendo em nuvem, nada máquina"). Em 01/01/2027 ele tenta a **Oracle** (grátis, ARM, 1
   processador e 2 GB); a AWS Lightsail em São Paulo é a reserva. O passo a passo dele: `docs/ORACLE.md`. As opções e os preços: `docs/IDEIAS.md`, "A escolha refeita em 31/12/2026".
   - **Pronto** (`backend/README.md`, "Morar na nuvem"): levar tudo pelo botão, o app do PC como porta, a cópia trancada por dia, a volta e a restauração noutra máquina, o Claude e o
     Codex do servidor com a cota da assinatura dele, e a instalação sem terminal.
   - **No `main` desde 01/01/2027** (a pedido dele), com os cinco testes do GitHub verdes. O instalador baixa de lá: o que ficar só na branch não chega no servidor.
   - **Decidir com ele: onde fica a segunda cópia.** A de hoje mora no PC, e só anda com ele ligado. Opções: um repositório privado no GitHub (a sugestão), o robô do Telegram (até
     50 MB), o Cloudflare R2 (10 GB grátis) ou o Google Drive.
   - **Espera ele:** o repositório privado da segunda cópia (Configurações tem o lugar do token) e a conta grátis no Healthchecks, que avisa quando o servidor cai.
1. **PAUSADO por ele em 30/12/2026 ("vamos focar no escritório por enquanto"): o andar 1 no Roblox.** Não retomar sem ele pedir. O ponto exato:
   - É um jogo original, com nome (`Degrau`, PROVISÓRIO), de um projeto separado do Solis: o código não fica aqui, que é público. Está em
     https://claude.ai/artifact/Fr4rG9XDeKLV6zjyWyLrF9, em `roblox/andar1/` (as regras do jogo, que ficam) e `roblox/esquina/` (os scripts do visual).
   - O andar feito de blocos foi recusado pelo visual e não rodou no Studio dele. **O teste da esquina, com casas de verdade num `.glb`, rodou e ele aprovou a
     qualidade.** Então o caminho está provado: refazer casas, árvores, pedras e chão assim, depois bichos e gente. O `.glb` da esquina (48 MB) só está no PC dele.
   - Falta achar por que o andar de blocos não rodou: a esquina rodou, então a suspeita é o código dele. A revisão mal começou e não achou nada.
   - O javali que temos é CC BY-NC: não serve num jogo que ganha dinheiro. Godot e Unreal ficam pra depois.
   - Três mecânicas de combate jogáveis, no mesmo link, ainda esperam a escolha dele. O critério dele: jogabilidade diferente e visual com personalidade, mais que realismo.
   - O three.js fica pros lugares do Solis. **Não construir andar novo de mundo até ele decidir.**

   **O mundo em andares**: tudo em `docs/ESCRITORIO.md`, com esse nome. "Os andares nós vamos focando juntos": o andar 1 primeiro, com calma.
   - **O andar 1 está pronto pra jogar**, com link privado: https://claude.ai/artifact/8fGmxmTtGwiR5Zyb8cuKLa. Como funciona, o que foi medido, o que falta e como refazer: `design/andar1/LEIAME.md`.
     **Espera ele jogar.** Só foi testado por programa, sem placa de vídeo e sem nenhum cérebro de verdade: a fala da gente, o cardinal e a espada
     na pedra rodaram só com o improviso. Ajuste de combate vem do que ele sentir na mão.
   - **Um lugar privado pros arquivos pesados.** A proposta é um repositório privado, com os arquivos em Releases. **Espera o OK dele.** Enquanto isso, os arquivos do
     andar 1 (e o fonte das referências particulares, em `fonte/ecos.js`) estão no link privado, e uma sessão nova consegue baixá-los de lá.
   - **O solzinho** anda com ele no andar 1, na casa da PSIA, na vila e no lago, e segue o estado de verdade do Solis quando a página é aberta pelo servidor dele. A voz é a do
     app, no mesmo PC. No galpão não entra, porque lá o Solis já é a esfera (escolha minha: se ele quiser o solzinho lá também, é só dizer). Falta ele ver em movimento.
   - **A fábrica:** a receita de um andar num comando só, a conferência automática e a tarefa agendada.
   - **O bosque vivo** (`design/mundo/`, visto de cima) foi o ensaio da mente que hoje está no andar 1: https://claude.ai/artifact/WuCP8MYnCCYwnADNGX4XzE.
2. **A comunidade do lago** (pedido dele em 30/12/2026, porque a vila tinha coisa demais): o lago no meio, a casa da PSIA numa margem, o prédio da equipe
   na outra, e cinco casas soltas em volta. O que é dele e o que foi proposto: `docs/ESCRITORIO.md`, "A comunidade do lago" e "O prédio" (um andar por equipe, o dele em
   cima). O código e os quadros: `design/lago/LEIAME.md`. **Aprovada por ele em 31/12, "inicialmente"**: vai ganhar mais
   coisas e mais casas com o tempo, e o prédio vai ser grande (o espaço já está medido em "Crescer"). No mesmo dia ele pediu **o castelo voador** no céu (o código está no
   link particular do andar 1, em `fonte/castelo/`). **Dá pra andar do lado de fora desde 31/12, com o castelo no céu:** https://claude.ai/artifact/P3jcWL8qSVvYi9zNtdJB9e.
   **Abre também em PC sem placa de vídeo** (31/12), em fotos de 360 graus, no mesmo link. O galpão, a casa da PSIA, a vila e o andar 1 ainda não: neles, só o 3D. **Espera ele andar.** Depois, o prédio por dentro, um andar por vez, sempre com um quadro só pra ele aprovar antes; **qual andar primeiro, ele escolhe** (a sugestão é o 4,
   do Atlas e da Athena). A rua londrina fica no andar 1 e no link dela. O que já existe:
   **A cidade** (28/12/2026; ideia e porquês em `docs/ESCRITORIO.md`). O Matheus quer uma cidade pequena no lugar do prédio de andares, um
   prédio por vez. Os dois primeiros:
   - **O galpão** ganhou a área de tecnologia (os monitores de tubo saíram, ele achou "velho e fubanga pra um cara de IA") e perdeu o Atlas
     recusado. Dá pra andar: https://claude.ai/artifact/XZHoQnjB2foavJ5nYSjVpC. Como funciona e como refazer: `design/galpao/LEIAME.md`.
     Medido por ele: mais de 150 quadros por segundo.
   - **A casa do lago, da PSIA**, também dá pra andar, do píer ao jirau: https://claude.ai/artifact/QuRGQM4wzsmd1t2uXhsNKj. A parede de cadernos conta a memória
     de verdade e o fogo segue o estado do Solis, mas só quando a casa é aberta pelo servidor dele; no link a estante fica vazia e a tecla `E`
     abre um exemplo. Como funciona e como refazer: `design/casa/LEIAME.md`. Mais de 150 quadros por segundo no PC dele.
   - **A PSIA já nota padrões** (31/12/2026: `backend/README.md`, "O que ela nota"), e ele confirma, corrige ou arranca na tela Memória ou no caderno da
     mesa da casa do lago. Falta o varal de momentos da casa: o que vai nele se decide com ele.
   - **A vila** (escolhida por ele em 30/12, "mais animada, meio Londres"): uma rua de casas coladas entre o galpão e a trilha do lago, com o agente
     principal em cima e a equipe na oficina de baixo. **Aprovada por ele em 30/12**, e no mesmo dia ficou pronta pra andar: https://claude.ai/artifact/SqYvmjbLpAvMb7zQceG7vz. O
     clima muda sozinho (sol, chuva, noite, 8 minutos cada, PROVISÓRIO), e as portas do galpão e da casa do lago abrem as outras páginas. Como funciona e
     como refazer: `design/cidade/LEIAME.md`. Mais de 150 quadros por segundo no PC dele. **Decidir com ele, sem escolher por
     ele:** quem mora em qual casa, qual ganha a parte de dentro primeiro e quanto dura a volta do clima. As janelas acesas são só exemplo.
   - **"A equipe responde ao principal" existe** (31/12/2026): `backend/README.md`, com esse nome. **Decidir com ele** quem entra na equipe do
     Ed, da Eva e do Assessor; hoje os cinco agentes são do Solis. Dá pra criar pela conversa ("Ed, cria um agente que…").
   - **O personagem está parado: não propor por conta própria.** Recusados: esculpir por código (o Atlas dá medo; os outros ficam com cara de
     massinha), modelos prontos, instrumentos, gente de luz, escafandristas, robozinhos, bichos, criaturas mágicas, personagem nas telas,
     recorte animado, sombras, bonecos de madeira e miniatura. Isso é dos agentes; bicho e inimigo do mundo ele pediu em 30/12. O estado real (`GET /lugar`) continua pronto pra quando voltar.
   - **Decidir com ele onde guardar** a malha, a luz e as texturas (de 130 a 170 MB por lugar), que hoje só existem nas páginas. A ideia é uma Release
     num repositório privado, baixada uma vez pelo app. Depois, o botão no app: o servidor já mostra todos, em `/galpao/`, `/casa/`, `/vila/`, `/lago/` e `/andar1/`.
3. ~~Juntar a branch no `main`~~: feito em 31/12/2026, a pedido dele, antes da bateria. Falta ele testar no notebook.
4. **Mensagem e ligação** (31/12/2026; a pesquisa e a escolha dele: `docs/MENSAGEM_E_LIGACAO.md`). **Construído, com o grátis e o pago trocáveis:** mensagem quando algo cai, dá
   errado ou termina, o resumo do dia com uma mensagem por agente, e a ligação. Como funciona: `backend/README.md`, "No WhatsApp dele", "O resumo do dia", "A ligação" e
   "Quando o próprio Solis cai". Nada saiu de verdade ainda.
   - **Espera ele**, em Configurações → Celular e servidor: criar o app na Meta e ligar o WhatsApp; no Telegram, um nome de usuário e `/start` pro robô. A Twilio, só se a grátis não servir.
   - **Decidir com ele depois de usar:** a hora do resumo (20h), se um compromisso também liga, e se de noite também.
   - Receber mensagem existe pelo Telegram (01/01/2027): falta ele criar o robô no BotFather e colar o token. Falta: receber pelo WhatsApp (pede a nuvem de pé), a conversa dos dois lados na ligação, e mais gente recebendo (até umas cinco pessoas, no futuro).
   - Pra frente: um chatbot com base separada, que nunca enxerga a memória dele, pra todas as redes sociais.
5. **Peso e comida são dados privados?** Hoje ficam selados, e uma IA online só lê quando ele pergunta.
6. **O Codex escrever no projeto**: hoje só lê. Sem isso, a passagem de bastão dele é só conselho.
7. ~~Quem faz as tarefas agendadas~~: decidido e feito em 31/12/2026. Ele escolhe o cérebro e o modelo em cada uma; sem escolha, o Claude
   primeiro. Como funciona: `backend/README.md`, "Tarefas agendadas". Se ele gostar, o mesmo seletor serve pros agentes (hoje só o cérebro) e as automações.
8. **Teto de gasto**: parar, avisar ou nada? E em que valor?
9. **Escolher o cérebro sozinho por custo e qualidade**, com os votos da Arena, ou manter a ordem fixa?
10. **Gmail, Drive e Agenda nos outros cérebros**: pedem uma credencial do Google criada por ele.
11. **A Eva faz também a análise de soluções?**
12. **As câmeras**: quais são e o que notar.
13. **Despertador do PC** e **vozes das personalidades**: as opções já estão levantadas.
14. **Voz em inglês** e **interromper o Solis enquanto ele fala**.
15. **Comprovantes e cobranças**; **um modelo ajustado só dele**; **baixar o modelo local na instalação**.

**Pra fazer sem perguntar:** a lista acabou em 02/01/2027. O que sobra espera ele, a nuvem de pé (a caixa isolada) ou o notebook (a bateria).

Achado pra encaixar: **"Trabalha na Syngenta."** é o exemplo na instrução da extração de memórias, e
modelo pequeno às vezes copia o exemplo. Trocar só medindo: cada frase mudada ali muda os acertos.

## Pendências pequenas

- Não disputar a placa de vídeo durante um jogo: só no notebook.
- O visual do celular é provisório.

A lista inteira do que falta e o que espera decisão dele: `docs/progresso.html`.
**01/01/2027:** ele notou que o resumo do que falta deixava ideias dele de fora. A lista do painel tinha parado em 02/12; as de 27/12 pra cá, que só
estavam nas conversas, entraram lá. O painel particular tem um grupo a mais, que não vem pra este repositório. **Ideia nova dele entra na lista no mesmo dia.**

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

De 02/01/2027, na branch:
- **uma rotina** de um projeto com "Pode entrar sozinha" ligado, o Claude fazendo e o Codex conferindo: só foi provada com cérebros de mentira, porque a Groq sozinha não confere a si mesma pra isso;
- **a skill proposta:** o sino aparece pra algo que ele repete de verdade? Aparece à toa? Os cortes de `repetidos.py` e `skills.que_combina` foram acertados com frases inventadas;
- **a missão que volta** quando é a cota do Claude que acaba, e não a da Groq;
- perguntar a uma entrega antiga feita pelo Claude ou pelo Codex.

De 01/01/2027, na branch:
- **uma entrega** com o Claude e outra com o Codex (o `workspace-write` dele nunca rodou aqui), num projeto de verdade: passa de primeira? A cota acaba e ela segue sozinha?
- **o GitHub de verdade:** o token, mandar, trazer e a segunda cópia trancada; e o Atlas lendo as versões novas dos harnesses;
- **a foto do antes e depois** tirada pelo Edge (na nuvem foi com o Chromium), e um projeto começado pelo modelo de painel, com o Claude: a Groq grátis não dá conta;
- **apontar na página** e Agentes → Lugares dentro do app instalado (WebView2);
- **o Telegram** com um robô de verdade; o aviso do Healthchecks; um livro de verdade na base do Ed; o Argos com o Claude, o Codex e a lista de preços.

De 28/12, com o Claude, o Codex e o qwen3:8b (com a Groq, quase tudo já foi medido na nuvem em 31/12):
- **agenda**: "treino toda terça e quinta às 19h", "cancela o treino desta quinta", "o que eu tenho semana que
  vem?". Medir com o qwen3:8b e a Groq se usam `repete` e `desmarcar_compromisso`;
- **agentes**: "cria um agente que…", "pede pro Atlas comparar X e Y", uma missão pro Gerente na tela, a mesma
  coisa pela voz. Medir: escolhem o agente certo? o Gerente divide bem? quanto gasta da Groq grátis?
- **quem faz a tarefa agendada** (31/12): criar uma com o Codex e outra com um modelo do Claude. A lista de modelos do Codex aparece (ela vem de
  `codex debug models`, que só li na documentação)? O modelo escolhido é o que responde?
- **o WhatsApp** (31/12): nenhuma mensagem de verdade saiu ainda, só com uma Meta de mentira. O teste chega? Se não, "Não chegou" resolve? Quanto a Meta leva
  pra aprovar o modelo, e ela o mantém como utilidade ou muda pra marketing? Os nomes dos campos na tela dela batem com os do cartão? Depois: "me manda no zap
  o que eu tenho amanhã", com a Groq, o Claude e o Codex, e uma tarefa agendada às 7h;
- **o resumo do dia e a ligação** (31/12): "Mandar o resumo agora" chega com os títulos em negrito? Cada agente vem na mensagem dele? O Telegram toca, a voz sai em
  português (a voz escolhida em `ligacao.Telegram` segue os nomes do Google; não achei a lista do robô) e o áudio funciona no celular dele? "Me liga daqui a 5 minutos" vira tarefa agendada e liga? Quanto demora
  do site cair até o telefone tocar? Fechar o servidor à força pelo Gerenciador de Tarefas: ele volta e avisa?
- **quem lê o privado** (31/12): em Configurações → Cérebros. "Isso é privado: …" com o Claude e com o Codex: respondem? Não fica arquivo da conversa em
  `~/.claude/projects`? Uma pergunta comum pro Gemini sobre a agenda diz que há um compromisso privado, sem dizer qual?
- **as regras do projeto** (31/12): numa conversa com a pasta do Solis, pedir a mesma mudança pequena ao Codex e à Groq. Eles seguem o
  `CLAUDE.md`? O Caderno, na barra do projeto, mostra quais arquivos de regras valem.
- **a equipe do Ed** (31/12): criar um agente falando com ele, pedir algo da especialidade desse agente e algo rápido. Ele passa só o que deve?
- **o servidor liga junto** (31/12): `.\scripts\app-dev.ps1`, sem abrir outro terminal. O Solis abre já ligado? Fechar a janela desliga o servidor?
- **avisos**: chegam como "Solis", com o ícone, e clicar abre a janela (o clique no aviso de verdade não foi
  testado; o endereço `solis:` que ele chama, sim). Clicar na ilha durante uma chamada também abre.

- **a mudança pra nuvem** (31/12), com a máquina de pé: "Levar tudo pra nuvem" de um Windows de verdade (o cofre é outro, o DPAPI). Quanto demora com o banco dele? As chaves das APIs
  respondem de lá? A resposta escrita antes abre o arquivo dela? O microfone, o "Solis" e os avisos do Windows seguem no PC? Depois, "Copiar agora";
- **o Claude e o Codex na nuvem** (31/12): o token do `claude setup-token` responde? O cartão de Uso lê a cota com ele? O código do Codex aparece e entra? O login do PC continua valendo?

Da PSIA (29/12), com o Ollama ligado:
- `cd backend; .venv/Scripts/python ../design/medir-intimo.py`: quantos desabafos o modelo do PC deixa passar como comuns, e em quanto tempo;
- contar algo de verdade a ela, escrevendo e por "Solis": a resposta vem do Claude, na voz local? O jeito dela presta? Em quanto tempo responde?
- ver se ela aparece quando não devia. Cada frase errada entra em `backend/tests/dados/intimo.json` **reescrita**, nunca a fala dele: o repositório é público;
- no modo Conversa, o desabafo faz a conversa trocar pra reserva sem engasgar?
- em Memória, "Ler agora": o que ela nota presta? O registro do servidor diz quantas a conferência recusou e por quê. Frase boa recusada é
  regra apertada demais;

Do andar 1 (30/12), aberto pelo servidor em `/andar1/` (a pasta vai em `SOLIS_ANDAR1`) ou pelo link:
- quantos quadros por segundo no campo, na mata e na chuva de noite; ligar um modelo local ao mesmo tempo e ver se cai;
- conversar com a Berta, mentir pra ela e voltar: a fala combina com o que ela sabe? Com a Groq, o Claude e um modelo do PC;
- o cardinal com cada cérebro: o que ele cria presta, cita o que aconteceu, e quantas vezes a conferência recusa? Quanto custa por hora de jogo?
- o combate na mão: a postura é reconhecida quando ele quer? A janela da defesa (0,24 s) é justa?

Das funções novas de 28/12, também com cérebros de verdade:
- **os modelos básicos usam as ferramentas novas?** Uma frase de cada: "pesei 82,3", "monta uma ficha de 3 dias", "Eva, monta
  um plano pra…", "quando cair um PDF em Downloads, move pra Contas", "Ed, seja menos grosseiro", "Solis, o que o Claude está
  fazendo?", "o que está ligado ao Power BI?", "transforma isso numa skill". Repetir com o qwen3:8b e a Groq;
- **a rede**: as ligações por sentido fazem sentido? Os pisos (`rede.PISO_PARECIDA` 0,55 e `PISO_REPETIDA` 0,93) são chute:
  acertar com as memórias de verdade;
- **o Codex**: os passos aparecem, a skill desligada some (pelo `codex.cmd`, no Windows) e a cota é lida;
- **o consumo**: os números da Groq, do Gemini e da OpenRouter batem com os painéis deles;
- **Conselho, Arena, Raio-X e entrevista** com o Claude e o Codex (com a Groq, medidos em 01/01): as respostas prestam? As calorias do Ed ficam perto?
- **a oficina**: pedir uma peça simples; ela roda no app instalado? E um protótipo de uma novidade do Atlas;
- **no Windows**: a automação que vigia uma pasta, a resposta no aviso com "Responder falando" desligado, o aviso urgente
  falado e as frases novas gravadas;
- **o caderno** com o Claude e o Codex num projeto de verdade, e o portão: a mesma tarefa só com o Claude Code;
- **a comunidade do lago** (31/12), pelo link ou em `/lago/` (a pasta vai em `SOLIS_LAGO`): quadros por segundo na volta oeste, que é o ponto mais pesado, e na chuva;
  aberta pelo servidor, a tecla `E` acende só o andar de quem está trabalhando?
- **o galpão, a casa do lago e a vila**: quadros por segundo já medidos por ele em 30/12 (mais de 150). Falta com um modelo local ligado ao mesmo tempo, e, aberta
  pelo servidor, ver se a estante da casa bate com a tela de Memória;
- **os endereços prontos** em Servidores MCP (Notion, Canva, Supabase, Vercel, Figma): o login abre e liga?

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
