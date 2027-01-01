# CLAUDE.md — Solis

Este arquivo é lido automaticamente pelo Claude Code em toda sessão. Ele é a autoridade máxima do projeto. Nenhuma instrução de sessão sobrepõe o que está aqui.

## O que é o Solis

Assistente de IA pessoal, local-first, desktop. Stack: Tauri 2 · React + TypeScript + Vite · Tailwind · Python/FastAPI · SQLite+FTS5 · Ollama · Whisper · Piper · OpenCV.

**Ao começar uma sessão, ler `docs/CONTINUAR.md`**: a última coisa feita, o próximo passo e o que
dá pra fazer na nuvem ou só no notebook. Se o Matheus disser só "continua", é de lá que se segue.
Ao terminar uma etapa, atualizar esse arquivo no mesmo commit.

Documentos de apoio no repositório (ler quando a tarefa tocar cada um):
- `docs/VISAO.md` — **ler antes de tudo**: o que o Solis é e pra onde vai, nas palavras do Matheus, e a barra de qualidade.
- `docs/IDEIAS.md` — o documento de visão e ideias mais novo do Matheus (15/11/2026): a regra-mãe ("nada de lorota"), os princípios que filtram toda função nova (problema real, "o Claude Code já faz?", como medir), o cérebro na nuvem, as personalidades e os agentes, a voz como prioridade nº 1, custos e modelo de negócio. Ler antes de propor qualquer função nova; o que ele muda no que existe está no fim, esperando a decisão do Matheus.
- `docs/PARIDADE.md` — o primeiro marco: tudo que o Claude Desktop e o Claude Code têm, o estado de cada coisa no Solis e a ordem. É o foco agora.
- `docs/AGENTES.md` — a visão da equipe de agentes (Manager, Atlas, Nexus, Athena, Sentinel), o Council entre modelos, o Model Router e o escritório de agentes. Visão futura, pra quando abrir a aba de agentes e conhecimento; ler antes de qualquer trabalho nessa frente.
- `docs/ESCOPO.md` — **ler primeiro**: o que já existe, o que é provisório e a ordem das próximas fases.
- `backend/README.md` — o servidor local: como ligar, rotas, como a memória funciona.
- `docs/HANDOFF.md` — índice mestre, ordem de leitura, o que está travado vs. provisório.
- `docs/solis-tokens.json` — fonte única de verdade de design (cor, spacing, etc.).
- `docs/SOLIS_SIGNATURE.md` — assinatura visual (horizonte, ciclo do dia, glow reativo).
- `docs/PERFORMANCE.md` — regras de animação leve.
- `docs/ERROR_STATES.md` — estados de erro/vazio/permissão.
- `referencias/` — as imagens de referência oficiais: a verdade das telas que foram construídas e aprovadas por elas.

---

## ⛔ REGRAS INVIOLÁVEIS

Vêm antes de qualquer instrução específica. Nenhuma exceção técnica, criativa ou de conveniência as sobrepõe. Se cumprir uma tarefa exigir quebrar uma destas, a tarefa PARA e o conflito é reportado — nunca se resolve desviando.

**Regra 1 — Referência aprovada manda; o que é novo é desenhado com o Claude como base.**
Onde uma tela foi construída e aprovada contra uma imagem de `referencias/`, a imagem continua sendo a verdade dela: não se muda sem o Matheus pedir. Para o que é novo (tela, estado, componente) não é preciso esperar imagem: desde 08/11/2026 o Matheus liberou o front, porque as referências geradas não estavam saindo boas. A base é o próprio Claude (claude.ai e o app): proporção e estilo discretos, sem caixas e bordas pesadas, a conversa numa coluna central. Quando o Matheus pede um ajuste ("use o Claude como base", "ficou forçado"), o pedido dele vale sobre a referência antiga.

**Regra 2 — Medida, não olho.**
Com referência ou sem, nada é estimado. Contra uma referência: cores por amostra de pixel, espaçamentos medidos em px, e divergência sem pedido é RECUSADA. Em desenho próprio: os valores saem do design system já construído (tokens, a grade das telas validadas) e vão pro `docs/solis-tokens.json` com a razão, marcados como desenho próprio/PROVISÓRIO; depois de construir, os prints do app são medidos, conferidos nos 3 temas e nos 2 modos de navegação, e mostrados ao Matheus antes de seguir.

**Regra 3 — Qualidade não se negocia com atalho técnico.**
Onde a fidelidade exigir recurso melhor (asset maior, biblioteca específica), usa-se o recurso. Não se entrega versão pior "porque foi o que deu". Limitação real é dita ANTES de entregar, com caminho de solução — nunca disfarçada como resultado final.

---

## Fluxo de trabalho obrigatório

1. **Nunca construir várias telas de uma vez.** Uma tela por vez, validada contra a imagem de referência, antes de passar pra próxima. Gerar tudo junto causa inconsistência (já aconteceu com as telas do GPT).
2. **Ordem das telas:** Conversa primeiro (mais importante e com mais referência), depois Memória, Modelos locais, Ferramentas, Tarefas, Agenda, Conhecimento, Configurações.
3. **Antes de escrever código numa tela nova:** se houver referência, abrir a imagem, extrair as cores por pixel e medir espaçamentos; se não houver, partir do Claude e da grade das telas já validadas, e registrar as medidas nos tokens. Nos dois casos: print do app, medição, os 3 temas e os 2 modos de navegação antes do commit.
4. **Navegação:** lista única de itens (`nav-items`, fonte única), consumida tanto pela Sidebar quanto pela barra de ícones (as duas são configuráveis pelo usuário). Nunca hardcodar a lista em dois lugares.
5. **Animação:** só `transform` e `opacity` em loop. Nunca `filter`/`box-shadow` animado. Ver `docs/PERFORMANCE.md`.
6. **Onde algo estiver marcado `PROVISÓRIO` nos tokens:** implementar, mas deixar comentário no código sinalizando que precisa validação.

## Git / fluxo de repositório

- Trabalho versionado no GitHub. Commits pequenos e descritivos, um por unidade lógica de trabalho (ex: "feat: tela de Conversa fiel à referência").
- Não acumular muitas mudanças num commit gigante — dificulta reverter se algo divergir da referência.
- Branch por frente de trabalho quando fizer sentido (ex: `feat/tela-conversa`).

## Regras do Matheus (valem em toda sessão, local ou na web)

Vieram da memória do Claude Code no notebook, que a sessão na web não enxerga. Passadas pra cá a
pedido dele em 18/11/2026.

- **O Solis é só pro Matheus** (27/12/2026). O rumo mudou: não é mais um produto em construção, é o
  workspace dele, com as câmeras, os agentes e as ideias dele. Todo plano é pensado pra ele; se
  servir pra outros, ótimo, mas isso não decide nada. O porquê, nas palavras dele: quem usa IA de
  forma avançada monta do próprio jeito, como ele. Vender ou alugar pode voltar um dia, se ele
  disser. Vale sobre qualquer trecho de documento que fale em cliente, plano ou venda.
  - **O filtro de função nova** é um só: resolve algo que o Matheus vive e vai usar? "Outros vão
    querer" não conta, nem a favor nem contra.
  - **Escolhas feitas por causa do cliente se repensam** quando atrapalham ele. O que já foi feito e
    também serve pra ele, fica. A revisão está em `docs/VISAO.md`, "O rumo".
- **O Solis é a central, e não existe Jarvis** (30/12/2026). Jarvis é a IA do Tony Stark; a do Matheus é o Solis.
  Tudo passa por ele, inclusive o lado técnico. Não usar "Jarvis" como nome de nada no Solis.
- **O Solis é o harness dele** (01/01/2027). Todo projeto dele nasce, é construído e fica guardado no Solis, no lugar dos apps do Claude e do Codex; quem pensa por baixo
  se troca. Além disso, ele tem ferramentas que os outros não têm, feitas pra ele. O mundo 3D é do Solis e se entra nele por aqui, mas não é o foco: serve pra ver e gerenciar
  a equipe. Antes de propor algo nesta frente, ler `docs/HARNESS.md` (o que os outros harnesses fazem, o que já entrou e o que não vale).
- **"Igual a X" é exemplo de um padrão** (30/12/2026). Quando ele diz "igual a tal coisa", faz-se aquela coisa **e** usa-se a mesma ideia em tudo. O caso que gerou a
  regra: cada andar do mundo leva várias referências das coisas de que ele gosta, sempre **que combinem com o lugar** (nada de caverna de herói numa praia), sem
  contar quantas. E "vivo" vale pra todos os andares: bicho e gente sabem o que você fez e reagem a isso, sem tabela de regra.
- **O mundo é uma criação nossa** (30/12/2026). Modelo pronto serve de ponto de partida (um bicho comum, um barril). O que dá identidade (chefes, armas, lugares, histórias)
  é feito aqui, e o que é pronto vai sendo trocado pelo nosso com o tempo.
- **Decisões em português.** Toda pergunta de decisão (as perguntas com opções, a pergunta e os
  botões da caixa de próximo passo, o resumo dela) vai em português do Brasil, nunca em inglês.
  Ele está treinando inglês, mas nas decisões importantes não quer correr o risco de entender
  errado. Nomes técnicos (modelo, arquivo) ficam como são; a frase em volta é em português.
- **Online primeiro.** O primeiro caminho é sempre online; o computador dele (GPU, modelos
  locais) só entra quando não dá pra ser online (sem internet, ou o online falhou). Ex.: a
  transcrição da voz vai pela nuvem, e o Whisper turbo local é o modo offline. Ao desenhar ou
  mexer numa função, propor o online como principal e o local como reserva, e medir e mostrar o
  custo do online. Grátis por enquanto está ok; quando aparecer custo, avaliar pelo tamanho (US$ 10
  é diferente de US$ 100).
- **O Solis mora na nuvem** (31/12/2026: "tudo sendo em nuvem, nada máquina"). Um Solis só, no servidor; o PC, o celular e o navegador são portas pra ele. Função nova tem que
  funcionar com o PC desligado; o que precisa do PC (microfone, tela, pastas) diz isso. Como funciona: `backend/README.md`, "Morar na nuvem".
- **O privado pode ir pra nuvem** (31/12/2026, muda a regra de antes: "pode subir na nuvem"). O modelo
  local fica como opção, porque "raramente vai ter um desempenho próximo de um modelo grande". Quem lê é
  uma lista que ele controla (Configurações → Cérebros). Seguem valendo: cifrado no banco, fora do
  WhatsApp, da ligação e dos avisos, e **o privado que tem senha não vai pra cérebro nenhum de fora**.
- **As funções são do Solis, não do Claude** (18/11/2026). Navegador, controle da tela, arquivos,
  terminal, agentes: tudo precisa funcionar com qualquer cérebro (quando os tokens do Claude
  acabarem, outro assume), e o Solis tem que controlar o computador por completo; isso não é
  negociável. Ao construir uma função, deixar ela no Solis (as ferramentas dele, com os cartões
  dele) e não presa a um cérebro; onde hoje só o Claude usa, está anotado como pendência.
  - **O Solis é um corpo; o cérebro é que se troca.** Nas palavras dele: o que o corpo faz, todos
    os cérebros conseguem fazer, porque estão no mesmo corpo; um cérebro se diferencia do outro
    só pela capacidade de pensar (o Claude escreve código melhor que um modelo da Groq), nunca
    pelas funções que consegue usar. Vale pra qualquer cérebro: Claude, GPT, Groq, OpenRouter,
    Gemini, os modelos locais.
  - **Nunca "não tem como" e nunca "só tem pro Claude".** Não se desenvolve função pro Claude: se
    desenvolve função pro Solis. Uma resposta que diga que algo só funciona com um cérebro é uma
    pendência a resolver, não um limite aceito.
  - **Quem faz o quê.** O Claude fica pra código, desenvolvimento e o pensamento muito complexo.
    Responder perguntas e fazer as funções do dia a dia (abrir isto, rodar aquilo) é dos modelos
    básicos ou da nuvem. Se o Claude acabar no meio de um sistema, o GPT continua de onde parou:
    o Solis não pode depender de um cérebro pra uma tarefa, senão bastaria usar o Claude Code.
  - **O Solis vai ter uma quantidade enorme de funções** (agenda, tarefas, finanças,
    personalidades e tudo o mais), e todas têm que funcionar em qualquer cérebro.
- **"Grok" é Groq.** O Matheus dita pela transcrição do Claude, que escreve "Grok". Ele fala da
  **Groq** (a da transcrição e dos modelos rápidos que o Solis usa), não do Grok da xAI, que o
  Solis não usa.
- **Acelerar, sem nada mediano** (21/11/2026). O Solis estava "patinando" em coisinhas
  (aprovação de MCP, OAuth, botõezinhos) sem nada que ele já usasse no lugar do Claude Code.
  - **O Solis resolve o que o Claude Code não faz, e muito bem.** A voz primeiro (o Claude Code
    não tem): chamou, ouviu, respondeu, sem bug na primeira nem na segunda vez. A barra são os
    "Jarvis" que circulam na internet: se lá tem melhor, o nosso não serve.
  - **Comparar e medir as opções de verdade** (OpenRouter, local, pagas, o que existir) e ficar
    com a melhor, sem se prender às ferramentas de costume. "Funcionou mais ou menos" não fecha.
  - **Sem prints e aprovação de telinha.** O visual foi refeito inteiro de 27 a 29/11/2026 (o
    visual novo, aprovado por ele tela por tela; as folhas em `design/visual-novo/`), e depois
    disso ele decidiu (29/11) seguir sem prints: mudança de tela não precisa dos prints nos 3
    temas × 2 navs nem de aprovação (vale sobre a Regra 2 e o passo 3 do fluxo): segue, testa,
    commita. O visual novo é a base aprovada: o que for novo segue a moldura dele (`TelaColuna`
    em `src/components/TelaNova.tsx`, os tokens `layout.visualNovo`).
  - **O progresso fica num painel visual** que ele acompanha (onde estamos, o que falta, por que
    demora): o fonte é `docs/progresso.html`, publicado em
    https://claude.ai/artifact/PSKGzSftMkVLtf3XBE59fc (atualizar publicando com esse `url`). Manter
    atualizado a cada entrega grande.

## Lembrete de fluxo para o Matheus (o Claude Code deve reforçar isto)

Se o Matheus pedir para construir várias telas de uma vez, o Claude Code deve lembrá-lo do fluxo (uma tela por vez, validada antes da próxima) antes de executar — não apenas obedecer. Pedido sem referência visual não bloqueia mais: desenha-se com o Claude como base (Regra 1), na moldura do visual novo, sem prints pra aprovação (decisão dele, 29/11/2026).
