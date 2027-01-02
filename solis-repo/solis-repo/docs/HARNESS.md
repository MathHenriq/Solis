# Os outros harnesses, e o que o Solis aprendeu com eles

Pesquisa de 01/01/2027, a pedido do Matheus: olhar os outros por dentro e ficar com as melhores ideias. Só fonte aberta: o código, a
documentação e as notas de versão que cada um publica. Nada foi copiado; o que entrou foi refeito aqui.

**Harness** é tudo que fica em volta do modelo: as ferramentas, a memória, as permissões, a fila de trabalho, a conferência. O modelo pensa; o
harness decide o que ele enxerga, o que pode fazer e quem confere. É o mesmo que o "corpo" do Solis.

## Quem foi lido

| Harness | O que ele é | O que tem de melhor |
|---|---|---|
| [Claude Code](https://github.com/anthropics/claude-code) | terminal, app e nuvem da Anthropic | `/goal` com verificador, subagentes, skills, voltar no tempo |
| [Codex](https://developers.openai.com/codex/changelog) | o da OpenAI | várias tarefas em cópias separadas, revisão antes de entrar |
| [Paperclip](https://github.com/paperclipai/paperclip) | uma empresa de agentes | o trabalho é um bilhete com dono, objetivo e história; orçamento por agente |
| [Multica](https://github.com/multica-ai/multica) | quadro de tarefas com agentes no meio da equipe | uma caixa só do que espera por você; falar com quem está trabalhando |
| [Symphony](https://github.com/openai/symphony) | especificação aberta da OpenAI | retomar sozinho, espera que cresce, prova do que foi feito |
| [Superset, hoje Paradev](https://github.com/superset-sh/superset) | vários agentes no mesmo projeto | corrida entre IAs, comentário na linha |
| [Vibe Kanban](https://github.com/BloopAI/vibe-kanban) | quadro de tarefas pra código | o comentário na linha volta pro agente; a página do projeto ao lado |
| [Gas Town](https://github.com/steveyegge/gastown) | dezenas de agentes ao mesmo tempo | vigia do agente travado; perguntar a uma sessão antiga |
| [Kortix](https://github.com/kortix-ai/suna) | agentes que entregam resultado | "pronto quando", conferido por outro |
| [Hermes](https://github.com/NousResearch/hermes-agent) | agente pessoal | aprende com o uso, e escreve as próprias skills |
| [OpenClaw](https://github.com/openclaw/openclaw) | agente pessoal por mensagem | falar pelo celular; ordens permanentes |
| [Letta Code](https://github.com/letta-ai/letta-code) | agente com memória longa | a memória se arruma enquanto ele não trabalha |
| [oh-my-opencode](https://github.com/code-yeongyu/oh-my-opencode) | extensão do OpenCode | um modelo pequeno e barato lembra o grande do que já foi feito |
| [OpenHands](https://github.com/OpenHands/OpenHands) · [Cline](https://github.com/cline/cline) · [Happy](https://github.com/slopus/happy) | agentes de código | caixa isolada; aprovar cada passo; seguir do celular |
| [Spec Kit](https://github.com/github/spec-kit) · [BMAD](https://github.com/bmad-code-org/BMAD-METHOD) · [Superpowers](https://github.com/obra/superpowers) | método, não programa | especificar, planejar, dividir, só então construir |
| [promptfoo](https://github.com/promptfoo/promptfoo) | bateria de provas | medir modelo com prova repetível, e não com impressão |

O Atlas olha as versões novas de 12 deles toda semana (`pesquisador.HARNESSES`) e conta o que mudou.

## O que já entrou no Solis

| Ideia | De quem | Onde está |
|---|---|---|
| O trabalho é uma **entrega**, com pedido, "pronta quando", dono e história | Paperclip, Multica, Symphony | Projetos |
| Cada uma numa cópia separada do projeto, várias ao mesmo tempo | Paradev, Codex | `entregas.py` |
| Outra IA confere o que a primeira fez, e diz o que falta | Kortix, `/goal` | `entregas._prova` |
| A mesma tarefa pra duas IAs, e fica a melhor | Paradev | a corrida |
| Comentar na linha do código, ou **apontar o pedaço da página** | Vibe Kanban, Paradev, Cursor | a revisão |
| Falar com quem já está trabalhando, sem recomeçar | Multica | o recado |
| Cota acabou ou caiu: segue sozinha quando dá | Symphony | `entregas._espera` |
| Uma lista só de tudo que espera por ele | Paperclip, Multica | "Precisa de você" |
| A correção que vale sempre fica no projeto, ou no agente | Hermes, Letta | `licoes.py` |
| O objetivo do projeto vai junto de todo pedido | Paperclip | Projetos → Código |
| Desfazer o que já entrou | Claude Code | `git revert`, com um clique |
| Conversar pelo celular, com áudio e foto | OpenClaw, Happy | Telegram |
| Um agente com a própria base de livros | ideia do Matheus | Conhecimento → De quem é |
| Um agente que só olha | Paperclip, Cline | `limites.py` |
| Prova repetível de modelo, com custo por tarefa | promptfoo | o Argos |
| O boletim: quantas entregas de cada agente e de cada IA passaram de primeira | Paperclip, e a nota é dele | `boletim.py` |
| A página antes e depois, em foto, também no celular | Cursor, Symphony | `retrato.py` |
| Começar um projeto já dividido, com regras e conferência | Paperclip | `modelos_projeto.py` |
| "Ele disse que testou, mas não rodou nada" | nosso | a conferência |
| "Isso vocês já tentaram": o que deu e o que não deu em entregas parecidas vai junto do pedido. Lá é um modelo pequeno; aqui é conta, sem gastar cota | oh-my-opencode | `historico.py` |
| Perguntar a uma entrega antiga por que ela fez daquele jeito | Gas Town | `historico.py` |
| Ordem permanente: "toda segunda, atualiza as dependências", com o lugar em que pode mexer e quando chamar ele | OpenClaw | Projetos → Rotinas |
| Skill que nasce do uso: pediu três vezes, o Solis propõe; só guarda com o OK dele | Hermes | `repetidos.py` |

## O que o Solis já tinha, e poucos deles têm

Voz com palavra própria, memória da pessoa (e não só do projeto), a PSIA com os dados selados, personalidades, finanças, treino, agenda,
câmera e tela, o Conselho e a Arena entre modelos, e o mesmo corpo pra qualquer cérebro. Quase todos eles são feitos pra um cérebro ou só pra
código.

## Medido de verdade, com a Groq grátis

No mesmo dia, numa pasta de teste, sem o Claude e sem o Codex:

- **Uma entrega inteira em 4 segundos**: uma página que converte quilo em libra. Aberta no navegador, 10 dá 22,05, e o campo vazio não mostra
  erro. Corrigida em mais 4 segundos.
- **A lição certa**: de "o resultado tem que aparecer bem grande. E nas minhas páginas o fundo é sempre escuro, nunca branco", ficou só "o fundo
  das páginas deve ser sempre escuro, nunca branco". O que era daquela vez não virou regra.
- **O limite aparece na segunda**: mudar um arquivo que já existe pede mais leitura, e a cota por minuto faz esperar (2 min 38 s). Serve pra tarefa pequena;
  projeto grande continua pedindo um cérebro forte.
- **O que a medida achou e foi consertado:** o Nexus chamava o Claude mesmo desligado em Configurações; perguntar o que o Argos mediu começava
  uma medição; entrega terminada era contada como "em andamento"; a resposta de um agente saía assinada pelo Ed, pela Eva ou pelo Assessor; e a IA
  dizia ter "verificado manualmente" sem abrir nada.
- O Gerente com dois agentes, a equipe do Ed, a Arena, o Conselho, o Raio-X e a entrevista também foram medidos no mesmo dia, e cada um tinha algo a consertar: os números
  estão em `backend/README.md`, "Agentes" e "As funções de 28/12/2026".
- **02/01/2027:** a rotina de um projeto consertou um dado em 8 s e, na vez seguinte, viu que não havia nada pra mudar. A medida achou dois defeitos antigos: quem confere desistia no
  limite do minuto em vez de esperar 3 segundos, e uma skill guardada não entrava com a Groq.

## O que vale pegar depois

Na ordem em que eu faria. O filtro é o de sempre: resolve algo que o Matheus vive, e o Claude Code não faz melhor.

As quatro primeiras da lista entraram em 02/01/2027 (estão na tabela de cima). Falta uma:

- **Caixa isolada na nuvem** pra rodar o que a IA escreveu sem encostar no resto do servidor. (OpenHands) Só dá pra testar com o servidor dele de pé.

**Depende do Matheus decidir:** orçamento por agente e por projeto com parada automática (Paperclip), deixar a IA rodar qualquer comando dentro da
cópia, e o Codex escrevendo direto na pasta principal.

## O que não vale pegar

- **Dezenas de agentes ao mesmo tempo** (Gas Town). Quem revisa é uma pessoa só, e a fila dela é o limite. Duas ou três entregas por vez rendem mais.
- **Organograma de empresa** (Paperclip). Uma equipe por personalidade já diz quem responde a quem.
- **Loja de skills de estranhos** (OpenClaw). Skill de fora é instrução de fora rodando no computador dele.
- **Agente que se reescreve sozinho, sem mostrar.** O que ele aprende aparece numa lista, e sai com um clique.
