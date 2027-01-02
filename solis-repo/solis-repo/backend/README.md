# Servidor local do Solis

FastAPI rodando em `127.0.0.1:8765`. É a ponte entre o front e o que roda na máquina
(hoje o Ollama; depois SQLite, Whisper, Piper). Só escuta localmente.

## Primeira vez (Windows, PowerShell)

```powershell
cd solis-repo\solis-repo\backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt -r requirements-dev.txt
```

## Todo dia

Um comando só (31/12/2026). O servidor liga junto com a tela, e não precisa mais de outro terminal:

```powershell
.\scripts\app-dev.ps1               # o app, na janela dele; ou `npm run dev`, em http://localhost:1420
```

- **Quem liga é o Vite** (`backend/junto.mjs`), com o mesmo `solis.no_app` do app instalado. Se o servidor cair, volta
  em 2 a 3 s, até 5 vezes seguidas; quando a tela fecha, ele desliga junto. Já tem um na porta 8765? Usa o que está lá.
- **A tela percebe sozinha quando ele volta** (`olharAVolta`, em `src/servidor.ts`). Antes, a tela que perguntava com ele fora
  dizia "desligado" até você trocar de tela: 9 de 10 ficavam presas. Se você já escreveu algo nela, ela não se refaz, pra não apagar.
- **Pra mexer no Python,** `npm run backend` antes, em outro terminal: ele recarrega ao salvar, e a tela usa esse. Outra
  porta: `npm run backend -- --port 8766`. Só a tela, sem servidor: `SOLIS_SEM_SERVIDOR=1`.
- **Sem o `.venv`** ele não sobe, e diz como criar, em vez de rodar com o Python do sistema, que tem outras bibliotecas.
- **O Ollama** é à parte: `ollama serve`, se ele já não abriu sozinho na bandeja.
- **Conferir:** `node scripts/testar-junto.mjs`, com as portas livres. Num Windows do GitHub: `.github/workflows/junto.yml`.

## O app instalado

```powershell
npm run instalador                   # sai em src-tauri/target/release/bundle/nsis/
```

Monta `src-tauri/servidor/` (`scripts/montar-servidor.py`: o Python do `.venv`, as bibliotecas, o
código, o Node do navegador e as DLLs do Visual C++) e gera o instalador com ela dentro
(`tauri.instalador.conf.json`). ~14 min, quase tudo compressão: 1,16 GB viram ~310 MB. Leva o que
estiver **neste** `.venv`. O cliente não precisa de Python, Node, administrador nem internet pra ligar.

- **Ligar e desligar** (`src-tauri/src/lib.rs`, `solis/no_app.py`): o app liga o servidor sem
  janela e segura o stdin dele. Solta a ponta (fechou, travou ou foi morto), o servidor desliga
  com calma. Se ele cair, o app religa (até 5 vezes seguidas). Os programas que o Solis abriu a
  pedido seguem abertos. Com a 8765 já ocupada (o Solis do desenvolvimento), o app usa o que está lá.
- **Onde fica**: o programa em `%LOCALAPPDATA%\Programs\Solis` (`src-tauri/instalador.nsh`; o padrão
  do Tauri era a pasta dos modelos de voz), os dados em `%APPDATA%\Solis`, como sempre.
  Desinstalar não toca nos dados nem nos modelos.
- **Logs**: `solis.log` ao lado do banco; o que quebrar na subida, em `servidor.log`.

Medido em 27/12/2026, com banco vazio e sem Node nem Python no PATH: instala em 41 s; primeira
abertura pronta em 8,5 s, as outras em 2,2 s; servidor derrubado volta em 2,8 s; app fechado ou
morto à força, nada rodando em menos de 1 s. **Ainda não**: testado num Windows limpo (outro PC),
assinado (o Windows avisa "editor desconhecido"), atualização automática.

### Morar no Windows (27/12/2026)

`src-tauri/src/bandeja.rs`; a tela é Configurações → Geral → No Windows (`CartaoNoWindows.tsx`).

- **Iniciar com o Windows:** a primeira abertura do Solis instalado liga (a entrada `Solis` no `Run` do
  usuário, com `--bandeja`: abre sem janela). Desligado na tela ou no Gerenciador de Tarefas, fica
  desligado; se uma reinstalação apagar a entrada, o app refaz.
- **Bandeja:** no Solis instalado, o X esconde a janela e a escuta segue. Clicar no ícone abre; botão
  direito → Sair desliga tudo, o servidor junto. Dá pra voltar ao "fechar sai". No `tauri dev`, fechar
  sai, como sempre.
- **Atalho** (`Ctrl + Alt + S`, dá pra trocar): de qualquer programa, vale como o "Solis" dito. A tela
  manda `{"chamar": true}` pra `/escuta`, e o registro da voz anota `por: atalho`. Com o Solis falando,
  não chama. Com a escuta desligada, abre a janela na caixa de escrever.
- **Um Solis só:** abrir de novo traz o que já está aberto (127.0.0.1:8764, só no instalado).
- As escolhas ficam em `%APPDATA%\Solis\app.json`, porque valem antes de o servidor subir.
- **Teste:** `scripts/testar-janela.py`, num Windows do GitHub a cada mudança no app
  (`.github/workflows/janela.yml`), com um servidor de mentira.
- **Guardada na bandeja**, a página continua se achando visível e na frente: o app avisa
  (`solis://guardada`), a voz vai pra ilha e as animações param. Os relógios dela seguem no ritmo.
- **Do `tauri dev` pro instalado:** o banco é o mesmo (`%APPDATA%\Solis`), mas o que a tela guarda no
  `localStorage` (o tema, a escuta ligada...) é por endereço e se refaz uma vez.

## Quem usa: o nome e a primeira abertura

`solis/pessoa.py` guarda o nome (ajuste `pessoa`), dito na primeira abertura
(`src/views/PrimeiraAbertura.tsx`) e mudado em Configurações → Geral. Nenhum nome fica no código:

- texto que vai com o contexto (instruções, ferramentas, recusas) diz "o usuário"; o nome entra
  uma vez, em `ollama.contexto`, pra todo cérebro;
- texto que vai sem o contexto (extração de memórias, título, resumo, ata) passa por
  `pessoa.nomear`, que troca "do usuário" por "de Ana". Sem o artigo, porque o Solis não adivinha
  o gênero de um nome;
- `tests/test_pessoa.py` falha se um nome fixo voltar pro servidor ou pras telas.

A migração 28 dá o nome do Matheus ao banco que já tinha conversa ou memória, e com ele o Atlas
(`pesquisador.py`), que pesquisa pelo perfil dele: no Solis de outra pessoa o Atlas não roda.

## Como servidor (o cérebro na nuvem)

**Num servidor novo (Ubuntu ou Debian), um comando só** (`instalar_servidor.sh`, 26/11/2026):

```sh
curl -fsSL https://raw.githubusercontent.com/MathHenriq/Solis/main/solis-repo/solis-repo/backend/instalar_servidor.sh | sudo bash
```

- **O que ele monta:**
  - o usuário `solis`, sem login, com a casa em `/var/lib/solis`;
  - o código, o Python 3.14 (pelo `uv`), as bibliotecas e a tela construída;
  - o Whisper pequeno, que o cadeado usa;
  - a voz local (Kokoro);
  - o Codex (`SOLIS_SEM_CODEX=1` pula), sem conta nenhuma: ela se liga pela tela;
  - em máquina de menos de 4 GB sem folga de memória, 2 GB no disco: construir a tela chega a 815 MB;
  - o `solis.service`: só em `127.0.0.1`, só grava na casa dele, e volta sozinho se cair.
- **No fim ele mostra** onde está a senha (`sudo cat …/token`) e os três comandos da Tailscale pro
  https do celular.
- **Sem terminal nenhum:** com `SOLIS_SENHA` e `SOLIS_TAILSCALE`, o texto colado na criação da máquina deixa o https pronto (`docs/ORACLE.md`).
- **Atualizar** é rodar o mesmo comando de novo. Banco, senha e chaves ficam.
- **Teste automático:** a cada mudança do instalador, o GitHub roda ele num Ubuntu limpo
  (`.github/workflows/instalador.yml`) e confere o serviço, a senha, a fala com o cadeado e a voz
  local, com os tempos.

**Num contêiner** (31/12/2026; `Dockerfile`, na raiz do repositório), pra uma máquina pequena ou uma hospedagem que aceite Docker:

```sh
docker build -t solis . && docker run -d --name solis --restart unless-stopped -p 127.0.0.1:8765:8765 -v solis:/dados solis
```

- **Tudo o que é dele fica em `/dados`** (o banco, a senha, a chave do cofre, os anexos). Sem um disco ali, some na próxima atualização. A senha: `docker exec solis cat /dados/token`,
  ou a de `SOLIS_TOKEN`.
- **O que não vai** (`requirements-nuvem.txt`): o Whisper, a voz local, a câmera, o "Solis" de acordar e o Claude Code. Lá, quem ouve é a Groq, quem fala são as vozes da
  nuvem e quem pensa são os cérebros de API. O Claude e o Codex seguem no PC.
- **Medido, com limite de 512 MB e 1 processador:** sobe em 2,2 s, com 66 MB; 104 MB depois de conversar, ler um PDF de 60 páginas, ouvir uma fala e abrir uma página; parado,
  0,2% do processador. A imagem tem 149 MB pra baixar. Conferido a cada mudança pelo GitHub (`.github/workflows/conteiner.yml`).

**À mão**, num Linux, sem o app do PC na frente (`solis/nuvem.py`):

```sh
cd backend
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-dev.txt
SOLIS_SERVIDOR=1 python -m uvicorn solis.main:app --host 127.0.0.1 --port 8765
```

- **Token:** com `SOLIS_SERVIDOR=1`, todo pedido precisa dele, menos `/saude`. Ele vai em
  `Authorization: Bearer <token>`, no cookie `solis_token` ou, só no WebSocket, em
  `?token=<token>`.
- **De onde vem o token:** de `SOLIS_TOKEN` (no mínimo 24 caracteres; mais curto, o servidor não
  sobe). Sem essa variável, o Solis cria um forte na primeira subida e grava em
  `~/.local/share/solis/token`, com permissão 600. O log diz onde está o arquivo, nunca o token.
- **Cofre:** as chaves das APIs e o que é privado são criptografados com AES-GCM (`cofre:v2:`). A
  chave fica em `~/.config/solis/cofre.chave`, longe do banco, então um backup do `solis.db` não
  leva a chave junto. No Windows continua o DPAPI.
- **O que não liga como servidor:** o Ollama e o OCR do Windows. A tela, o terminal e o microfone
  do PC já só existem no Windows.
- **Endereço:** escuta só `127.0.0.1`. Quem põe na rede é um túnel (Cloudflare) ou a Tailscale, e
  por isso o servidor confia no token, nunca no endereço de quem pede.
- **Pelo celular (ou qualquer navegador):** o servidor entrega a própria tela do Solis. Ela precisa
  estar construída (`npm run build` na raiz do app, que gera o `dist/`; ou aponte `SOLIS_FRONT` pra
  outra pasta).
  - Quem abre o endereço sem cookie cai em `/entrar`, cola o token uma vez e recebe o cookie
    `solis_token`: dura um ano, é HttpOnly, `SameSite=Lax`, e é `Secure` quando o acesso vem por
    https, inclusive por um túnel que avise com `X-Forwarded-Proto`.
  - Daí pra frente, a tela fala com o servidor pelo mesmo endereço (`src/servidor.ts`). `POST /sair`
    apaga o cookie.
  - Em tela estreita (menos de 768 px), o app usa a barra de ícones, e a caixa de escrever quebra em
    duas linhas.
  - No PC, sem `SOLIS_SERVIDOR`, nada disso existe: `/entrar` e endereço desconhecido dão 404, como
    antes.
- **Juntar o PC e o servidor** (`juntar.py`): no PC, em Configurações → Servidor, guarde o endereço e
  a senha do servidor (a senha fica selada no cofre) e clique em "Juntar agora".
  - **O que faz:** traz do servidor o que veio pelo celular e leva o que é do PC. As rotas são
    `GET /servidor`, `PUT /servidor` e `POST /servidor/juntar` no PC, e `GET /juntar` e
    `POST /juntar` no servidor.
  - **O que viaja:** as conversas do Solis, as mensagens, as memórias que valem (e quais elas
    substituíram), as tarefas (e se foram feitas) e os compromissos.
  - **O privado viaja desde 31/12/2026**, se algum cérebro de fora pode lê-lo (ver "Quem lê o que é
    privado"): vai por conexão cifrada (https, a Tailscale ou a própria máquina), e cada lado o sela
    com a chave dele. Senha não vai. Os dois lados precisam desta versão.
  - **O que não viaja:** as finanças, o Conhecimento, as conversas importadas e os resumos.
  - **Rodar de novo não duplica nada.** A identidade de cada linha fica na tabela `juntados`, que
    serve de lápide: o que foi apagado de um lado não volta pelo outro.
  - **Limite:** apagar e editar uma mensagem não viajam.
- **O PC como corpo do servidor** (`corpo_remoto.py`): em Configurações → Servidor, no PC, a chave
  "Deixar o servidor usar este PC" vem desligada.
  - **Como liga:** ligada, o PC liga sozinho no servidor por um WebSocket de saída
    (`/corpo`, com a senha), então nada no PC fica aberto pra internet. Ele volta sozinho se cair.
  - **O que o servidor ganha:** o cérebro do servidor passa a ter o terminal, as pastas liberadas e
    ler a tela, com os mesmos nomes de sempre.
  - **Aprovação:** o cartão aparece no celular, e o PC executa o que já veio aprovado, anotando no
    registro de ações dele.
  - **O PC continua mandando:** só as pastas autorizadas, a tela só com o Controle da tela ligado, e
    sem a chave ele recusa na hora.
  - **Agir na tela de longe:** clicar, digitar, teclas, rolar e mover. Antes do cartão, o servidor
    pede ao PC a prévia (o print do lugar e o programa), e só depois do sim o PC faz e devolve a tela
    de depois. A janela do próprio Solis é recusada antes de qualquer cartão.
  - **Rotas no servidor:** `GET /corpo/pc` diz se o PC está ligado, e `POST /corpo/ler` lê do PC
    sem cérebro (tela, pasta, arquivo; o terminal não passa por aqui).
- **Ligar o PC pela rede** (`acordar.py`, `despertador.py`, 03/12/2026): "Solis, liga o PC", e
  qualquer pedido do celular que precise do PC dormindo, acorda o PC e segue, com qualquer cérebro.
  - **Por que precisa de um despertador:** medido em 03/12/2026, a internet de casa passa por CGNAT
    (o salto depois do roteador é um 10.x) e o roteador da operadora (ARRIS) não acorda nada. O
    "pacote mágico" tem que sair de dentro da rede de casa.
  - **O PC se apresenta:** ao ligar no servidor, ele manda a placa que acorda (lida pelo PowerShell
    com as palavras que não mudam com a língua: o cabo antes do Wi-Fi, o MAC, o broadcast, se o
    "Wake on Magic Packet" está ligado) e a marca da rede (o MAC do roteador embaralhado). O servidor
    guarda em `acordar_pc` e vale enquanto o PC dorme.
  - **O despertador:** `python despertador.py https://endereco SENHA [nome]`, em qualquer coisa
    sempre ligada em casa (um celular velho com o Termux, um Raspberry, outro PC), só com a
    biblioteca do Python. Liga de saída no servidor (`GET /despertador/espera`, espera até 25 s) e,
    quando vem o pedido, manda o pacote 3 vezes pras portas 9 e 7. A senha dele sai da do servidor
    (HMAC) e só abre essa rota; o PC mostra o comando pronto em Configurações → Servidor.
  - **O servidor na mesma rede** (um servidor em casa) manda o pacote ele mesmo, sem despertador.
  - **Esperar o PC voltar:** o servidor espera até 90 s. Sem pulso por 60 s (`SILENCIO_MAX`), ele
    dá o PC como fora (antes achava o PC dormindo ligado até a rede desistir). No PC, o relógio que
    pula mais de 10 s entre duas olhadas é sinal de que dormiu e acordou: religa na hora.
  - **As ferramentas do PC dormindo continuam oferecidas** quando dá pra acordá-lo
    (`capacidades_dormindo`): a primeira que for usada liga o PC antes ("Ligando o PC" na conversa),
    depois do cartão. Agir na tela acorda antes do cartão, porque o cartão leva o print do PC. Se o
    sinal deu em nada, por 2 minutos não tenta de novo e as ferramentas saem da lista.
  - **Rotas:** `POST /corpo/ligar` (liga e espera; 503 `nao_acordou` com o motivo), e `GET /corpo/pc`
    mostra a placa guardada e os despertadores de pé.
  - **Limites:** pelo cabo funciona; pelo Wi-Fi quase nenhum PC acorda (a placa desliga). Do
    "suspender" volta sempre; desligado de vez, depende da BIOS (e o "Inicialização rápida" do
    Windows atrapalha).
- **A voz pelo celular:** o navegador grava, e `POST /voz` transcreve.
  - **Sem o cadeado:** vai direto pro Whisper da Groq. Como servidor, sem placa de vídeo, a
    conferência do privado custaria 2,1 a 3,2 s por fala.
  - **Com o cadeado (`?privado=1`, e `privada: true` no envio):** a mensagem fica selada, e transcreve,
    responde e fala só quem ele liberou ("Quem lê o que é privado"). Sem a Groq liberada, a
    transcrição é no servidor, que aí precisa do Whisper pequeno em `~/Solis/whisper/faster-whisper-small`.
    Sem ninguém liberado, ou se for uma senha, o erro é `privado_sem_local`. As respostas em código
    (hora, gasto, lembrete) continuam valendo.
  - Como servidor, o microfone da máquina nunca abre.
- **Teste automático:** a cada mudança no backend, o GitHub roda todos os testes num Ubuntu e sobe o
  servidor assim (`.github/workflows/servidor.yml`, na raiz do repositório).

## Morar na nuvem (31/12/2026)

Decidido pelo Matheus: "tudo sendo em nuvem, nada máquina". Um Solis só, o do servidor; o app do PC, o celular e o navegador são portas pra ele. O passo a passo da máquina: `docs/ORACLE.md`.

- **A mala** (`mala.py`): o Solis inteiro num arquivo trancado com a senha do servidor (scrypt e AES-GCM). Vão o banco, os arquivos de trabalho, as peças, as skills e as chaves das APIs,
  que são abertas na origem e seladas de novo com a chave do destino, porque o cofre de uma máquina não abre na outra. Não vão: arquivo de mais de 50 MB, `node_modules`, o que é só
  da máquina (o microfone, as pastas). Os servidores MCP vão desde 01/01/2027, com as chaves seladas, e entram no Claude Code e no Codex de lá na primeira subida
  (`servidores_mcp.chegar`); o que usa um programa ou um arquivo do PC fica, e a tela diz qual e por quê. Num servidor sem tela: `python -m solis.mala conferir|instalar ARQUIVO`.
- **A mudança** (`casa.py`, `POST /servidor/mudar`): o PC para de gravar, faz a mala, manda, e a nuvem confere tudo antes de trocar. Falhou no meio, nada muda. O que já existia lá
  (uma tarefa dita pelo celular) é juntado antes; o que se perderia pede confirmação.
- **A ponte** (`casa.Ponte`): com a casa na nuvem, o servidor do PC repassa as rotas pra lá, inclusive a resposta que vai chegando e o WebSocket. Ficam no PC o microfone, a palavra "Solis",
  a tela, as pastas e os avisos do Windows. As rotinas de fundo param no PC, pra nada sair em dobro.
- **Se a nuvem cair:** 503 `nuvem_fora`, e uma faixa diz isso na tela. Não há troca automática pro banco do PC, de propósito: dois Solis gravando ao mesmo tempo é como se perde memória.
- **A cópia do dia:** com o PC ligado, uma por dia em `copias/`, ainda trancada, as 7 últimas. "Voltar a morar neste PC" traz tudo de volta (da nuvem ou, se ela sumiu, da cópia), e
  "Restaurar a cópia na nuvem" põe a última num servidor novo.
- **O Claude no servidor:** o token de um ano do `claude setup-token`, colado em Configurações → Cérebros (`PUT /cerebros/claude/chave`), guardado no cofre. Usa a cota da assinatura.
  O programa é o que vem dentro do Agent SDK.
- **O Codex no servidor** (`entrar_codex.py`): `codex login --device-auth` por baixo, com o link e o código na tela. O login fica em `~/.codex/auth.json`, do usuário `solis`. Aqui
  ele também só lê (`--sandbox read-only`).
- **O Whisper pequeno fica carregado** desde o início, se a máquina tem 1,7 GB ou mais: a primeira fala não espera, e a máquina não conta como parada.
  Num ARM do GitHub, o Solis com ele: 551 MB, 686 MB no pico (o teste do instalador reprova acima de 900).
- **O que ainda depende do PC ligado:** as pastas e os programas dele, e as automações que vigiam uma pasta. Um projeto que está no PC chega na nuvem pelo GitHub (tela Projetos, "Trazer"),
  e aí qualquer cérebro trabalha nele; os outros cérebros já alcançam as pastas pelo "Deixar o servidor usar este PC".
- **Conferido** com dois Solis de verdade na mesma máquina, pela tela: a mudança em ~5 s com o banco quase vazio, 9 telas, o celular, a nuvem derrubada à força e a volta em ~4 s. **Não
  conferido:** a Oracle, a saída de um Windows de verdade, e o token e o login dele.

## Rotas

| Rota | O que devolve |
|---|---|
| `GET /saude` | `{"ok": true}` |
| `GET /pessoa` | quem usa este Solis: `nome` (null até a pessoa dizer) e `primeira_abertura` |
| `PUT /pessoa` | `{"nome"}` → guarda o nome. `400` se vazio ou com mais de 40 letras |
| `POST /pessoa/pronta` | a tela da primeira abertura terminou: não aparece mais |
| `GET /modelos` | modelos instalados no Ollama, com tamanho, quantização, contexto e se está carregado. `503` se o Ollama não responder |
| `GET /conversas/atual` | a conversa da mensagem mais recente, com as mensagens. `id: null` se ainda não houver nenhuma |
| `GET /conversas` | as conversas do Solis com mensagem, da mais recente pra mais antiga: `id`, `titulo` (o que o modelo local deu, ou a primeira fala numa linha) e `atualizada`. `?q=` busca no título e no texto. As importadas ficam de fora |
| `GET /conversas/{id}` | uma conversa, com as mensagens. `404` se não existir |
| `POST /conversas` | cria uma conversa vazia e devolve o `id` |
| `POST /conversas/{id}/mensagens` | `{"modelo", "texto", "desde"?, "anexos"?}` → guarda a mensagem (`anexos`: os caminhos devolvidos por `POST /anexos`, que o modelo recebe no pedido pra ler; `400` se algum não veio de lá; com `desde`, o id de uma mensagem da pessoa: editar ou refazer — ela e o que veio depois saem antes; `409` se ainda está respondendo), decide quem responde (modelo local, Claude ou Codex) e devolve eventos em NDJSON, um por linha: as etapas (ver abaixo), os pedaços do texto e, se ninguém responder, o erro. A resposta é guardada inteira mesmo se a janela fechar no meio. `404` se a conversa não existir; os outros erros chegam como o último evento: `{"erro": "ollama_indisponivel"}`, `{"erro": "modelo_inexistente"}` ou `{"erro": "cerebro_indisponivel", "cerebro": "Claude"}` (o cérebro pedido com `/claude` ou `/codex` falhou) |
| `POST /aprovacoes/{id}` | `{"aprovar": true\|false, "sempre"?: true}` (`sempre`: não perguntar de novo nesta conversa — o comando exato, ou as edições; a etapa `aprovacao` de uma edição traz o `diff` do que muda) → responde o cartão em que o Claude pediu pra escrever, editar, rodar comando ou ler fora das pastas autorizadas (etapa `aprovacao`). `404` (`aprovacao_inexistente`) se o pedido já foi respondido ou passou dos 10 minutos |
| `GET /cerebros/claude/ajustes` | o modelo do Claude (`fable`, `opus`, `sonnet`, `haiku` ou null = padrão da conta) e o esforço (`low` a `max` ou null), com as opções |
| `PUT /cerebros/claude/ajustes` | `{"modelo", "esforco"}` → guarda; vale a partir da próxima resposta. `400` se algum não existe |
| `POST /anexos?nome=` | o arquivo cru no corpo (até 50 MB) → guarda em `trabalho/anexos/AAAA-MM-DD/` e devolve `{nome, caminho, tipo, tamanho}`. `400` vazio, `413` grande demais |
| `GET /anexos/arquivo?caminho=` | a imagem de um anexo, pra miniatura na fala: só imagem e só de dentro da pasta de anexos (`404` no resto) |
| `GET /conversas/{id}/projeto` | a pasta de projeto da conversa (`pasta`, null = a de trabalho do Solis), o `modo` (`pedir`, `aceitar`, `planejar`) e as pastas `recentes` |
| `PUT /conversas/{id}/projeto` | `{"pasta", "modo", "projeto"?}` (`projeto`: o id do projeto, ou null pra tirar; sem ele, fica o que era; num projeto, a pasta é a dele) → guarda; outra pasta esquece a sessão do Claude (ela mora com a pasta). `400` se a pasta não existe ou o modo não vale. Com projeto, o Claude trabalha nele (cwd), lê o CLAUDE.md e a configuração dele, e ler lá dentro é livre; `aceitar` edita arquivos do projeto sem pedir; `planejar` mostra o plano num cartão antes de fazer |
| `GET /documentos` | as bibliotecas que as skills de documento (docx, xlsx, pptx, pdf) usam estão prontas? (`pronto`, `falta`, `pasta`); e o LibreOffice (`libreoffice`: `pronto`, `onde` solis/sistema, `versao`, `preparando` com `fase` e bytes, `erro`) |
| `POST /documentos/preparar` | baixa e instala essas bibliotecas numa pasta só do Solis (`%APPDATA%/Solis/ferramentas`, ~105 MB do npm e do PyPI); as sessões do Claude recebem o caminho (NODE_PATH, PYTHONPATH). Um ou dois minutos |
| `POST /documentos/libreoffice` | começa a baixar e extrair o LibreOffice no fundo (o "Baixar agora"; a tela acompanha pelo `GET /documentos`). 400 onde o Solis não baixa sozinho (Linux) |
| `GET /arquivos/conteudo?caminho=` | o conteúdo de um artefato (.html ou .svg) que o Claude criou — `{tipo, texto}` — pro painel ao lado da conversa, que roda num iframe isolado. Só .html/.svg, até 5 MB, e só de onde o Solis trabalha (`403` fora) |
| `POST /arquivos/abrir` | `{"caminho", "pasta"?}` → abre um documento no programa do Windows (ou mostra na pasta). Só documento (docx, xlsx, pptx, pdf, csv, html, imagens) e só da pasta de trabalho, das autorizadas ou de projeto já aberto (`403` fora delas) |
| `POST /link/abrir` | `{"url"}` → abre a página no navegador padrão do Windows (a janela do app não abre link em nova janela; a tela manda os links `target="_blank"` por aqui). Só `http`/`https` com endereço, sem espaço: `400` com `link_invalido` no resto (arquivo, programa, outro protocolo) |
| `GET /conectores` | os conectores da conta do claude.ai que o Claude do Solis usa (o CLI logado traz pelo proxy do claude.ai): `nome`, `estado` (conectado, precisa_entrar, conectando, falhou), `ferramentas` e `so_leem`. Ler sobe um CLI sem perguntar nada (alguns segundos); guardado 5 minutos, `?atualizar=true` lê de novo. No agente, ferramenta de conector marcada só leitura é livre; as outras pedem aprovação, com o que vai ser mandado (`entrada`) no cartão |
| `GET /conversas/{id}/fundo` | os comandos que o Claude deixou rodando em segundo plano e os ajudantes (subagentes) trabalhando (`comandos`: `id`, `tipo` comando ou ajudante, `comando`, `descricao`, `segundos`, `saida` com o fim dela; num ajudante, `agora` — a ação em andamento — e os últimos `passos`), os cartões de aprovação de um ajudante sem resposta em andamento (`aprovacoes`) e a `resposta` que ele começou sozinho quando um acabou (`texto` e `etapas` até agora; null se não há). A tela lê a cada 1,5 s enquanto houver algo. Com comando em segundo plano, a sessão do Claude fica aberta (`agente._Viva`) até ele acabar; mensagem nova da conversa vai pra ela |
| `POST /conversas/{id}/fundo/{tarefa}/parar` | para um comando em segundo plano (o CLI mata o processo). `404` se não está rodando |
| `GET /projetos` · `POST /projetos` | os projetos (nome, instruções, pasta de código opcional, quantos arquivos e conversas) · criar `{nome, instrucoes, pasta?}` |
| `GET/PUT/DELETE /projetos/{id}` | um projeto com os arquivos · editar · apagar (os arquivos saem da pasta do Solis; as conversas ficam, sem projeto). Mudar instruções, pasta ou arquivos esquece a sessão do Claude das conversas dele |
| `POST /projetos/{id}/arquivos?nome=` · `DELETE /projetos/{id}/arquivos/{arq}` | arquivo fixo do projeto (cru no corpo, até 50 MB), guardado em `trabalho/projetos/<id>/` · tirar. As instruções e os arquivos entram no sistema de todos os cérebros (`roteador.nota_projeto`): o Claude recebe os caminhos, os outros o texto dos de texto (até 12 mil caracteres) |
| `PATCH /conversas/{id}` | `{"titulo"}` → outro nome pra conversa (o título automático não troca mais) |
| `DELETE /conversas/{id}` | apaga a conversa: mensagens e vetores, anexos (do disco), sessão do Claude, projeto e pontos de volta; as memórias ficam. `409` respondendo; com comando em segundo plano, a sessão para ele |
| `GET /conversas/{id}/voltar` | `{"ultima"}`: a última fala da pessoa depois da qual o Claude mudou arquivo (null: nada pra voltar). Dela pra trás, toda fala tem o "voltar atrás" |
| `POST /conversas/{id}/voltar` | `{"desde", "simular"?, "conversa"?}` → os arquivos que o Claude mudou da fala `desde` em diante voltam a como estavam antes dela, pelo checkpoint do CLI (`agente.voltar`; uma sessão por vez, da mais nova pra mais antiga). Devolve `arquivos`, `mais`/`menos` (linhas que a volta põe e tira) e `erros`. `simular`: só diz o que voltaria. `conversa`: a fala e o que veio depois saem e a sessão do Claude é esquecida. `409` respondendo. Comandos que ele rodou não voltam. Também voltam, com qualquer cérebro, as cópias do `Write`/`Edit` do corpo (`copias_volta`) e o que foi movido, copiado ou mandado pra Lixeira (`operacoes_volta`, `organizar.voltar`; na mesma fala, essas desfazem antes das edições) |
| `POST /conversas/{id}/parar` | para a resposta em andamento (o modelo, o CLI ou a sessão do Claude, interrompida); o que já chegou fica guardado e o `fim` vem com `parada`. `404` (`nada_respondendo`) se não há resposta |
| `GET /memorias` | as memórias guardadas, da mais nova pra mais antiga. `?q=` busca no texto e no tema (índice FTS5): todas as palavras, por prefixo, sem diferença de acento, da mais ligada à busca pra menos |
| `PATCH /memorias/{id}` | `{"texto"}` → corrige o texto de uma memória que vale (a privada continua selada; o vetor é refeito). `404` se não existe ou já foi substituída, `400` se vazio |
| `DELETE /memorias/{id}` | esquece uma memória. Se ela tinha substituído outra, a antiga volta a valer |
| `GET /conhecimento` | os arquivos do Conhecimento, do mais novo pro mais antigo: `nome`, `tipo` (`pdf` ou `nota`), `paginas`, `privado`, `trechos` e `indexados` (quantos já viraram vetor), `escaneadas` e `lidas` (páginas-imagem e quantas o OCR já leu) e `leitura_parada` (`ollama`, `ocr` ou `null`). `?q=` busca no nome e no texto (de fonte privada, só no nome) |
| `POST /conhecimento?nome=...&privado=false` | o arquivo cru no corpo (não multipart). Lê, corta em trechos e guarda; os vetores saem em segundo plano. `400` com `nao_leu` e o `motivo` (formato, PDF sem texto nem imagem, com senha, vazio). Página escaneada entra na fila do OCR, `409` com `ja_existe` se o mesmo conteúdo já entrou |
| `POST /conhecimento/pagina` | `{"url", "privado"}` → baixa o endereço (com ou sem `https://`), tira o conteúdo principal e guarda como os arquivos; endereço de PDF entra como PDF. Os mesmos erros do `POST /conhecimento` (o `motivo` diz: 404, precisa de login, não é página, montada por JavaScript) |
| `PATCH /conhecimento/{id}` | `{"privado"}` → sela (ou abre) o nome e o texto e tira (ou põe) do índice de busca |
| `DELETE /conhecimento/{id}` | apaga o documento e os trechos |
| `GET /tarefas` | as abertas e as feitas hoje, da mais perto do prazo pra mais longe (sem prazo por último): `texto`, `prazo` (AAAA-MM-DD), `hora` (HH:MM), `conversa` e `origem` (o título dela), `privada`, `feita` |
| `POST /tarefas` | `{"texto", "prazo", "hora", "privada"}` → cria. `400` com `texto_vazio`, `prazo_invalido` ou `hora_invalida` |
| `PATCH /tarefas/{id}` | só o que vier muda: `{"feita": true}` marca, `{"prazo": ""}` tira o prazo e a hora junto. `404` se não existe |
| `DELETE /tarefas/{id}` | apaga |
| `GET /agenda?de=AAAA-MM-DD&ate=AAAA-MM-DD` | os compromissos do período (sem `ate`, só o dia), do dia inteiro pro mais tarde: `titulo`, `dia`, `hora` (null = dia todo), `duracao` (minutos), `onde`, `conversa` e `origem`, `privado` |
| `POST /agenda` | `{"titulo", "dia", "hora", "duracao", "onde", "privado"}` → cria. `400` com `titulo_vazio`, `dia_invalido`, `hora_invalida` ou `duracao_invalida` |
| `PATCH /agenda/{id}` | só o que vier muda; `{"onde": ""}` tira o lugar. `404` se não existe |
| `DELETE /agenda/{id}` | apaga |
| `GET /financas?mes=AAAA-MM` | os lançamentos do mês (sem `mes`, o de hoje), do dia 1 ao último: `dia`, `centavos`, `tipo` (`gasto`/`entrada`), `categoria`, `descricao`, `forma`, `conversa` e `origem`; e `anterior` (`de`, `ate`, `gastos`, `entradas`, `lancamentos`): o mês anterior no mesmo período (no mês de hoje, só até o mesmo dia), e as `categorias` fixas. `400` com `mes_invalido` |
| `POST /financas/lancamentos` | `{"frase"}` como ele falaria ("paguei 120 de luz no pix") → lança, lida em código (`financas.interpretar`, o mesmo da voz). `400` com `sem_valor` |
| `PATCH /financas/lancamentos/{id}` | só o que vier muda: `valor` como ele escreve ("12,90", "2 mil"), `descricao`, `categoria` (uma das fixas; a de entrada vira entrada), `dia`, `forma`. `400` com `valor_invalido`, `descricao_vazia`, `categoria_invalida` ou `dia_invalido`; `404` se não existe |
| `DELETE /financas/lancamentos/{id}` | marca como apagado (o banco guarda) |
| `GET /fala/ajustes` | a voz e o modelo do Gemini escolhidos, e as opções (`vozes`, `modelos`) |
| `PUT /fala/ajustes` | `{"voz", "modelo"}` → guarda; trocar o modelo tira o Gemini do descanso (o limite é por modelo). `400` se a voz ou o modelo não existe |
| `POST /fala/partes` | `{"texto"}` → `{"partes", "lingua"}`: a resposta em pedaços pra falar um de cada vez (o primeiro curto) |
| `POST /fala/fluxo` | `{"texto", "conversa"}` → um `id` pra tocar o pedaço enquanto chega (o texto no corpo, nunca na URL) |
| `GET /fala/fluxo/{id}` | o áudio do pedaço, aos pedaços quando é a Fish (mp3), inteiro nas outras; quem falou em `X-Solis-Voz`. O id vale uma vez e por 2 min |
| `GET /fala/fish` | a voz da Fish Audio (em teste): se há chave, a voz escolhida e o modelo |
| `PUT /fala/fish/chave` | `{"chave"}` → confere nas vozes da conta e guarda selada; `400` (`chave_recusada`) se a Fish recusa. `DELETE` tira |
| `GET /fala/fish/vozes` | `?q=&pagina=&ordem=score\|task_count\|created_at&lingua=pt&etiqueta=` → uma página (20) da biblioteca da Fish: `id`, `nome`, `descricao`, `etiquetas`, `linguas`, `usos`, `curtidas`, `amostra`, e `tem_mais`. `lingua` vazia = todas |
| `PUT /fala/fish/voz` | `{"voz", "nome"}` → a voz em uso (null = a padrão da Fish); o nome vai pra tela |
| `POST /fala/fish/amostra` | `{"texto"?, "voz"?}` → a Fish falando direto (mp3), sem a cadeia; o tempo em `X-Solis-Tempo` |
| `POST /fala` | `{"texto", "conversa", "voz"}` → o áudio do pedaço (wav ou mp3), com quem falou em `X-Solis-Voz` e por que as anteriores caíram em `X-Solis-Antes`. `voz` troca a do Gemini só neste pedido. `503` com `sem_voz` e os motivos se nenhuma voz deu |
| `GET /voz` | `{"disponivel", "modelo"}`: se o faster-whisper está instalado e o modelo na pasta |
| `POST /voz` | o áudio cru no corpo (webm/opus do navegador, wav...) → `{"texto", "segundos", "duracao", "modelo", "onde"}`. Nada é guardado. `503` com `sem_modelo`, `400` com `audio_ruim` |
| `GET /ativacao` | `{"chave", "palavra", "idioma", "motor"}`: quem ouve "Solis" (`whisper`, `porcupine` ou `null` se falta tudo) |
| `PUT /ativacao/chave` | (Porcupine, sem uso hoje) `{"chave"}` → a AccessKey do Picovoice, conferida (com o modelo, se já houver) e guardada selada. Nunca volta. `400` com `chave_recusada` ou `modelo_recusado` |
| `PUT /ativacao/palavra` | (Porcupine) o `.ppn` do console do Picovoice, cru no corpo → guarda depois de conferir com a chave. `400` com `chave_recusada` ou `modelo_recusado` |
| `DELETE /ativacao` | apaga a chave e o modelo da palavra |
| `WS /conversa-voz` | o modo Conversa: o microfone (PCM 16 bits, 16 kHz) em pedaços binários e `{"fim": true}` pra sair; volta `{"tipo": "pronta", "conversa"}`, a voz (PCM 16 bits, 24 kHz, binário), `{"tipo": "ouviu"\|"disse", "texto"}`, `{"tipo": "interrompido"}`, `{"tipo": "turno"}` e `{"tipo": "fim", "motivo"}`. Pelo Gemini Live; sem ele (sem chave, não abriu, caiu), segue pela reserva da Groq e avisa com `{"tipo": "reserva"}` |
| `WS /legenda` | a legenda ao vivo de uma reunião: o som que sai do PC, traduzido pro português (`?privado=1`: o cadeado, nada sai do PC). Volta `{"tipo": "pronta", "caminho"}`, `{"tipo": "legenda", "pt", "en", "caminho"}` (o fim do texto, ~2 linhas), `{"tipo": "aviso", "texto"}`; a tela manda `{"fim": true}` e recebe `{"tipo": "fim", "ata", "minutos", ...}`. `?tela=1` (ou `{"tela": true|false}` no meio): o texto em outra língua da janela da frente também, em `{"tipo": "legenda_tela", "pt", "original", "programa", "caminho"}`, e `{"tipo": "tela", "ligada"}` confirma. `?mic=1` (ou `{"mic": true|false}`): o microfone dele, só pra ata (marcado "Você:"), e `{"tipo": "microfone", "ligado"[, "motivo"]}` confirma. Ver Legenda ao vivo |
| `POST /legenda/ata/{ata}` | ele pediu pra guardar a reunião que acabou: vira uma conversa (resumo, decisões, tarefas, transcrição) e as tarefas dele entram na lista. 404 depois de 30 min |
| `DELETE /legenda/ata/{ata}` | descarta a reunião (sem isso, some sozinha em 30 min) |
| `WS /escuta` | o navegador manda quadros de 512 amostras PCM 16 bits a 16 kHz; volta `{"tipo": "ativou"}` ao ouvir a palavra e, quando a pessoa para de falar, `{"tipo": "texto", "texto"}` ou `{"tipo": "nada"}`. `{"pausa": true}` suspende (o Solis está falando); `{"pausa": false, "seguir": true}` volta já ouvindo o pedido, sem a palavra (a fala dele acabou numa pergunta). `{"tipo": "erro"}` se falta configuração |
| `GET /cerebros` | os cérebros na ordem em que são tentados: `nome`, `rotulo`, `tipo` (`local`, `cli` ou `api`), `ligado`, `instalado` (o CLI existe; na API, há chave), `modelo`, `nota` e `site` (só API) e `pausa` (`{"ate", "motivo"}` enquanto está de lado depois de falhar, senão `null`) |
| `PUT /cerebros` | `{"ordem": [{"nome", "ligado"}, ...]}` → guarda a ordem e o liga/desliga (Configurações → Cérebros). Nome repetido ou desconhecido dá `400`; quem ficar de fora vai pro fim. O local fica sempre ligado |
| `PUT /cerebros/{nome}/chave` | `{"chave"}` → pros cérebros por API: confere a chave no próprio serviço (`GET /models`), escolhe o modelo, guarda a chave selada e liga o cérebro. `400` com `chave_recusada` ou `chave_vazia`, `502` com `provedor_fora`, `404` se não for um cérebro por API. A chave nunca volta em nenhuma resposta |
| `DELETE /cerebros/{nome}/chave` | apaga a chave e o modelo e desliga o cérebro |
| `GET /cerebros/{nome}/modelos` | os modelos dele pra escolher (`catalogo.py`) → `{"padrao", "modelos": [{"id", "rotulo", "preco"?}]}`; `preco` só na OpenRouter, em dólar por milhão de tokens. Lista vazia: o serviço não contou |
| `POST /cerebros/{nome}/retomar` | tira o cérebro da pausa antes da hora (a cota renovou, o login foi feito). `404` se o nome não existe |
| `GET /agendadas` | as tarefas agendadas: `id`, `nome`, `pedido`, `frequencia` (`uma_vez`, `diaria`, `dias_uteis`, `semanal`, `hora_em_hora`), `hora` (HH:MM), `dia_semana` (0 = segunda), `data`, `ativa`, `proxima`, `ultima`, `ultima_conversa` e `descricao` ("Todo dia às 8:00") |
| `POST /agendadas` | `{"nome", "pedido", "frequencia", "hora", "dia_semana"?, "data"?, "agente"?, "cerebro"?, "modelo"?}` → cria e calcula a próxima vez. `400` com `agenda_invalida` (e o `motivo`: o campo, ou "essa data já passou") ou `sem_nome_ou_pedido` |
| `PUT /agendadas/{id}` | o mesmo corpo, mais `ativa` → muda (desligar é `ativa: false`) |
| `DELETE /agendadas/{id}` | apaga a tarefa (as conversas que ela abriu ficam) |
| `POST /agendadas/{id}/rodar` | roda agora, sem mexer na próxima vez → `{"conversa"}`: onde a resposta vai aparecer |
| `GET /avisos/whatsapp` | se está ligado, os quatro últimos dígitos do número, o estado do modelo de mensagem, o último erro e quantas foram no mês. Nunca a chave |
| `POST /avisos/whatsapp` | `{"chave", "telefone", "conta", "numero"}` → confere na Meta, cria o modelo e guarda. Já ligado, campo vazio fica como estava. `400` com `motivo` |
| `PUT /avisos/whatsapp` | `{"escolhidos"}`: `agenda`, `ok`, `trabalho` → o que vai sozinho |
| `POST /avisos/whatsapp/testar` | manda um teste; `?outra=true` troca a forma do número (com ou sem o nono dígito) |
| `DELETE /avisos/whatsapp` | desliga e apaga a chave e o número |
| `GET /tela` | o controle da tela: `ligada` (desligado até o Matheus ligar) e `disponivel` (só no Windows) |
| `PUT /tela` | `{"ligada": bool}` → liga ou desliga |
| `GET /olhos` | os olhos (Olhos, abaixo): `camera` (`ligada`, `aberta` agora, `disponivel` só no Windows) e `memoria_tela` (`ligada`, `segundos` da janela, `quadros` guardados agora, `disponivel`) |
| `PUT /olhos` | `{"camera"?: bool, "memoria_tela"?: bool}` → liga ou desliga (desligar a memória da tela apaga o guardado); volta o mesmo de `GET /olhos` |
| `GET /uso` | o uso da cota do Claude: `plano` ("Claude Pro") e as `cotas` (`tipo`: `sessao`, `semana`, `semana-fable`; `rotulo`, `usado` de 0 a 100, `volta`), pelo `/usage` do CLI (não gasta cota). Guardado um minuto; `?atualizar=true` lê de novo. `502` com `nao_deu` |
| `GET /estilos` | o estilo de resposta escolhido (`atual`) e os estilos: os prontos (`normal`, `conciso`, `explicativo`, `formal`) e os seus (`seu`) |
| `PUT /estilos/atual` | `{"id"}` → escolhe (vale pra toda resposta, de qualquer cérebro, até trocar) |
| `POST /estilos` | `{"nome", "instrucoes"}` → cria um estilo seu. `400` com `estilo_invalido` e o `motivo` |
| `PUT /estilos/{id}` | o mesmo corpo → muda um seu |
| `DELETE /estilos/{id}` | apaga um seu (se era o escolhido, volta pro Normal) |
| `GET /mcp` | os servidores MCP: `nome`, `tipo` (`comando` ou `endereco`), `comando` ou `url`, `variaveis` (só os nomes), `no_cofre`, `para` (`claude`, `codex`), `origem` (`seu`, `solis`, `codex`), `editavel` e as `ferramentas` da última conferida (`total`, `so_leem`, `erro`) |
| `GET /mcp/{nome}` | um dos seus inteiro, pra editar (com os valores das variáveis) |
| `POST /mcp` | `{"nome", "tipo", "comando"?, "url"?, "variaveis"?, "para"}` → adiciona pelos CLIs (`claude mcp add-json --scope user`, `codex mcp add`). `400` com `servidor_invalido` e o `motivo` |
| `PUT /mcp/{nome}` | o mesmo corpo → muda (tira de onde estava e põe onde `para` diz) |
| `DELETE /mcp/{nome}` | remove do Claude e do Codex |
| `POST /mcp/{nome}/conferir` | conecta no servidor e lista as ferramentas → `{"total", "so_leem", "lista", "erro"}` |
| `GET /hooks` | os hooks do Claude (`~/.claude/settings.json`): `id`, `evento`, `rotulo`, `ferramenta` (o matcher), `comando`, `tempo`, `tipo`, `editavel`; e os `eventos` que a tela oferece. `409` se o arquivo não é JSON válido |
| `POST /hooks` | `{"evento", "ferramenta"?, "comando", "tempo"?}` → grava na chave `hooks` (o resto do arquivo fica). `400` com `hook_invalido` e o `motivo` (`evento`, `comando`, `tempo`) |
| `PUT /hooks/{id}` | o mesmo corpo → muda a linha |
| `DELETE /hooks/{id}` | tira a linha (o grupo e o evento vazios saem junto) |
| `POST /hooks/testar` | o mesmo corpo → roda o comando uma vez, sem salvar, como o Claude Code (Git Bash, ou PowerShell sem ele; o exemplo do evento em JSON na entrada; até 60 s) → `{codigo, saida, erros, segundos, shell, estourou, efeito}` (`efeito`: 0 deu certo, 2 bloqueia, outro não bloqueia) |
| `GET /skills` | as skills: as suas (`origem` `solis`, com `para`: `claude`, `codex` ou os dois) e as da conta do claude.ai (`conta` ou `anthropic`), com `descricao`, `editavel` e `ligada` (desligar é só do Claude) |
| `GET /skills/{nome}` | uma das suas inteira, pra editar: `nome`, `descricao`, `instrucoes`, `para` |
| `POST /skills` | `{"nome", "descricao", "instrucoes", "para"}` → escreve o SKILL.md em `~/.claude/skills` e/ou `~/.codex/skills`. `400` com `skill_invalida` e o `motivo` (`nome`, `descrição`, `instruções`, `pra quem`, ou já existe) |
| `PUT /skills/{nome}` | o mesmo corpo → muda (o nome, o texto, pra quem); os arquivos de apoio da pasta vão junto |
| `DELETE /skills/{nome}` | tira do Claude e do Codex: a pasta vai pra `skills-apagadas`, ao lado do banco |
| `PUT /skills/{nome}/ligada` | `{"ligada": bool}` → liga ou desliga pro Claude |
| `GET /voz/teste/roteiro` | o roteiro do teste da escuta: cada frase, o `tipo` (`chamada` ou `sem`), o pedido `esperado` e a janela (`inicio`, `fim`, em segundos da gravação) |
| `POST /voz/teste` | a gravação (WAV 16 kHz mono no corpo) e, no cabeçalho `X-Solis-Roteiro`, os tempos de cada frase → `{"id", "duracao"}`; já começa a medir |
| `GET /voz/teste` | os testes guardados, com o resumo de cada medida (`acordou`, `entendeu`, `falsos`, `latencia_mediana`, `passou`…) e os que estão `medindo` |
| `POST /voz/teste/{id}/medir` | mede de novo (`?motor=`) |
| `GET /voz/teste/{id}/medida/{motor}` | a medida inteira: cada passo do roteiro e cada evento da escuta |
| `GET /navegador` | o navegador do Claude: `escolhido` (`chrome`, `msedge` ou nulo), `desligado`, `instalados` (`canal`, `nome`), `pronto` (o `@playwright/mcp` está no `node_modules`), `aberto` (o servidor dele de pé), `sempre` (o navegador de sempre, pela extensão), `extensao` (ela está no navegador escolhido), `chave` (a chave dela está guardada) e `extensao_url` (a loja) |
| `PUT /navegador` | `{"navegador": "chrome" \| "msedge" \| "chrome:sempre" \| "msedge:sempre" \| "desligado"}` → troca (a janela do outro fecha). `400` com `navegador_invalido` se não está no PC |
| `POST /navegador/abrir` | abre a janela do navegador do Solis (pra entrar nas contas); no de sempre, liga e abre uma aba no grupo dele. `503` com `nao_abriu` e o `motivo` (`sem a extensão`, `navegador desligado`) |
| `PUT /navegador/chave` | `{"chave": "..."}` → a chave da extensão do Playwright, pro navegador de sempre ligar sem pedir (vazia apaga). Vai pro cofre; a API só diz se tem (`chave` em `GET /navegador`) |

O modelo da Conversa é o marcado "Em uso" em Modelos locais. Clicar numa linha troca; sem
escolha, vale o primeiro modelo que conversa (embeddings nunca entra).

**Ao atualizar o Solis**, o formato do banco pode mudar: antes, ele guarda uma cópia ao lado (`solis.db.antes-v30`, com o número da versão
antiga), apagada na primeira abertura depois de 7 dias. Pra voltar atrás: fechar o Solis, trocar o `solis.db` pela cópia (e apagar o
`solis.db-wal` e o `solis.db-shm`) e abrir a versão antiga do app.

As conversas ficam num SQLite em `%APPDATA%\Solis\solis.db`. O app reabre a mais recente;
digitar `/nova` na Conversa começa outra (a anterior continua guardada).

## Título da conversa

Depois da primeira resposta, o modelo local lê o começo da conversa e dá a ela um título de 2 a 6
palavras ("Sistema de NF-e da loja"), que a lista de conversas mostra no lugar da primeira fala. É a
primeira das etapas de depois da resposta (`titulo`), e roda uma vez só por conversa. Sem o
Ollama (no servidor, ou num PC sem modelo local), a Groq dá o título, com a regra do resumo pro
privado (01/01/2027; antes, na nuvem nenhuma conversa tinha nome). Sem os dois, fica a primeira
fala na lista, e a próxima mensagem tenta de novo.

## Raciocínio nas tarefas de fundo

Modelos que pensam antes de responder (qwen3) pensam também nas tarefas de fundo, e isso custa
tempo de GPU. Cada tarefa foi medida com e sem raciocínio no qwen3:8b (08/11/2026):

| Tarefa | Pensando | Sem pensar | Escolha |
|---|---|---|---|
| Título | 5 a 22 s | 0,2 a 0,4 s, títulos tão bons | sem pensar |
| Resumo (6 fatos-chave, 34 mensagens) | 6 de 6 em 20,5 s | 6 de 6 em 2,4 s | sem pensar |
| Aprendizado (12 casos) | 12 de 12, ~11 s | 10 de 12, ~1 s: perdeu uma preferência e a senha do wifi | **pensando** |

No mesmo teste o llama3.2:3b acertou 6 dos 12 casos do aprendizado — e trocou "Trabalha na
Syngenta" por "Mora em Sorocaba" —, e no resumo copiou a conversa em vez de resumir.

Por isso as tarefas de fundo têm modelo próprio, e não o da conversa: `SOLIS_MODELO_FUNDO`
(padrão `qwen3:8b`). Se ele não estiver instalado, ou o Ollama não responder à lista, vale o
modelo da conversa. Custo: o qwen3:8b ocupa ~5,6 GB de VRAM depois de cada mensagem (medido) —
questão em aberto em `docs/ESCOPO.md`.

## Memória

Depois de cada resposta, o servidor pergunta ao mesmo modelo, em segundo plano, o que a
mensagem tem de novo e duradouro sobre o Matheus, e guarda com um tema. Se a mensagem pede
pra guardar ("grave", "guarde", "anote", "memorize", "lembre", "registre"), algo é guardado
de qualquer jeito: se o modelo não achar nada, ou o Ollama estiver fora, vai a própria
mensagem, com o tema "Pedido direto".

**Sem cérebro na hora** (31/12/2026): a cota da Groq no fim e o Ollama desligado faziam o aprendizado falhar calado, e o que foi
contado se perdia. Agora o número da mensagem (nunca o texto) entra numa fila (`memoria.FILA`), tentada a cada 10 minutos por até 14
dias. "Amanhã" é lido com a data do dia em que foi dito; depois de 24 horas, só a memória entra, e não a tarefa ou o compromisso. A
mensagem privada espera o modelo do PC, se a Groq não estiver liberada pra ela.

**Memória que muda.** O extrator vê as 15 memórias mais ligadas à mensagem, numeradas, e pode
dizer que a nova substitui uma delas ("saí da Syngenta, agora trabalho na Vale"). A antiga não
é apagada: fica no banco com `substituida_por` apontando pra nova, e sai da tela e do prompt.
Se o modelo errar a substituição, nada se perdeu. Só vale número que o modelo viu na lista; e
o que era privado continua privado depois de atualizado.

**Privada.** O modelo marca como privada o que for saúde, senha, finanças ou documento
pessoal; e se a mensagem disser "privado", "confidencial", "sigiloso" ou "segredo", tudo que
sair dela é privado, concorde o modelo ou não.

**Quem lê o que é privado** (31/12/2026, decisão dele: "pode subir na nuvem"). Até esse dia, só o modelo do PC lia. Agora é uma lista, em
Configurações → Cérebros (`GET` e `PUT /privado`, `psia.liberados`): de fábrica, Claude, Codex e Groq. O Gemini grátis (pessoas do Google
podem ler o que passa) e a OpenRouter (cada modelo é de uma empresa) começam desligados. Com todos desligados, volta a regra antiga.
- **Uma porta só:** `psia.pode_ler`, `psia.le_conversa` e `psia.so_liberados` valem pro contexto, as ferramentas, a rede, o aprendizado, o
  resumo, a transcrição, a voz e a ata. Quem não está liberado responde o comum sem ver o privado, e na agenda sabe só que existe um.
- **O que "privado" ainda garante:** cifrado no disco, fora dos avisos, do WhatsApp e da ligação, fora do Conselho, do caderno, do MCP e do Gemini ao vivo.
- **O que é privado e fala de senha, chave ou token não vai pra ninguém de fora** (`psia.credencial`), nem com o cérebro liberado: só o
  modelo do PC. Memória com senha já nasce privada. Uma senha escrita numa mensagem comum, sem o cadeado, vai pra quem responder, como
  sempre foi. Falada: no PC o Whisper pequeno a reconhece e segura; pelo celular, o áudio já vai pra Groq.
- **O Claude responde o privado sem deixar a conversa em texto aberto no disco** (a mesma sessão sem rastro da PSIA). Numa pergunta comum,
  uma memória privada que tenha a ver pode entrar, e aí fica na sessão normal do Claude Code, em `~/.claude`.
- **Fora do Solis:** se o Claude e o ChatGPT treinam com as conversas se desliga na conta de cada um. A Groq diz que não treina com o que recebe pela API.

**Criptografada** (`solis/cofre.py`). O que é privado fica selado no `solis.db` com a DPAPI do
Windows, amarrada à sua conta: a memória, a mensagem que o disse e a resposta a ela, e — numa
conversa com algo privado — o título, o resumo e as etapas guardadas com as respostas (o chip
de memória guardada leva o texto). O Solis abre na leitura; a tela, os modelos locais e a busca
veem o texto normal. A memória privada sai do índice de busca e é procurada abrindo uma a uma.
Quando o sigilo só é descoberto pelo aprendizado, o que já tinha sido gravado legível é selado
ali, e o texto antigo é apagado do arquivo (`secure_delete`) e do `-wal` (checkpoint).

O que isso protege: o `solis.db` copiado pra outro computador ou outra conta — um backup que
vaza, um disco lido por fora. O que não protege: um programa rodando na sua própria conta, com
você logado, consegue pedir ao Windows pra abrir (é o mesmo nível das senhas salvas do Chrome).
E o que fica de fora: o tema da memória ("Saúde"), os vetores da busca por significado, e a
busca de conversas pelo texto, que não acha mensagem selada. **Atenção ao reinstalar o
Windows:** sem a mesma conta, o que é privado não abre mais (aparece "privado — não abre neste
computador"); o resto do banco continua legível. Fora do Windows não há DPAPI e fica como antes.

## Cérebros: quem responde

O Solis pode responder pelo modelo local (Ollama), pelo **Claude Code** e o **Codex** (CLI
oficial, com a assinatura do Matheus) e pelo **Groq**, **Gemini**, **Mistral** e **OpenRouter**
(API, no plano grátis de cada um) — nada pago por uso. Os CLIs precisam estar instalados e
logados no computador onde o servidor roda; as APIs, de uma chave colada em Configurações →
Cérebros.

- **Por API (`solis/apis.py`):** os quatro falam o formato `chat/completions` da OpenAI, então é
  um código só — cada serviço é um endereço, uma chave e um modelo. O modelo **não é fixado no
  código**: ao guardar a chave, o Solis lista os modelos do serviço e escolhe pela preferência
  (Groq: `openai/gpt-oss-120b`; Gemini: o Flash estável mais novo; Mistral:
  `mistral-medium-latest`; OpenRouter: um `:free`). A chave fica no banco selada pelo cofre
  (DPAPI) e nunca volta pro front. Limite grátis (`429`) pausa o cérebro até o `retry-after`;
  chave recusada, por um dia.
- **O preço do grátis**, que a tela mostra em cada um: o Gemini grátis pode usar o que recebe pra
  melhorar os produtos do Google; o Mistral treina até ser desligado no console; no OpenRouter
  quem roda o modelo grátis pode guardar o pedido. O que é privado só chega a quem ele liberou.

- **Ordem de preferência:** escolhida em Configurações → Cérebros (ordem e liga/desliga,
  guardados no banco, tabela `ajustes`). Até a primeira escolha vale `SOLIS_CEREBROS` (padrão
  `claude,codex,local`). O local nunca desliga: é a reserva sem internet, e o único que lê uma senha privada. Cérebro
  desligado só responde chamado pelo comando. Quem não está instalado é pulado; quem falha antes
  da primeira palavra (sem login, cota acabada, travado) também, e fica de lado por um tempo — o
  Claude diz quando a cota renova; o Codex, 30 minutos. A tela mostra até quando e por quê, e
  "Tentar agora" encerra a pausa.
- **Travado:** o CLI que não escreve a primeira linha em 20 s, ou fica calado entre duas linhas
  mais de 20 s (Claude) ou 60 s (Codex, que gera calado e entrega tudo de uma vez), é morto. Antes
  da primeira palavra o próximo cérebro tenta; depois, a resposta fica cortada onde parou.
- **Comando na mensagem:** `/claude`, `/codex`, `/local`, `/groq`, `/gemini`, `/mistral` ou
  `/openrouter` na frente escolhe quem responde (mesmo desligado), sem
  plano B — se falhar, o aviso diz isso em vez de outro responder sem pedir.
- **Sigilo:** mensagem com "privado", "confidencial", "sigiloso" ou "segredo" só vai pra quem ele liberou.
- **Pergunta sobre os arquivos** (a regra `do_pc`): segue a ordem, online primeiro (decisão do
  Matheus, 18/11/2026), já com o corpo nos de API; só vai direto pro local quando ninguém da nuvem
  na ordem lê arquivo.
- **O que só vai pra quem ele liberou:** memória privada, mensagem privada (no histórico ou como
  trecho antigo) e o resumo de uma conversa que tenha algo privado. Senha privada, pra ninguém.
- **Extração de memória, vetores e resumo rodam no modelo local**, qualquer que seja quem
  respondeu, pra não gastar cota. Sem ele, a extração e o resumo vão pra Groq.
- **O Claude responde pelo Claude Agent SDK, com ferramentas** (`solis/agente.py`, 11/11/2026 — o
  primeiro marco do `docs/VISAO.md`): ler, escrever e editar arquivos, terminal, pesquisar e ler
  na web, subagentes, e as do próprio Solis por MCP no processo (`mcp__solis__`: hora,
  criar_lembrete, marcar_compromisso, ver_agenda, ver_tarefas, buscar_memoria — com o
  privado só se ele liberou o cérebro). Livre: a web, as do Solis e ler/buscar dentro das pastas autorizadas (Ferramentas →
  Arquivos) e da pasta de trabalho (`%APPDATA%\Solis\trabalho`, onde ele roda). Pede aprovação
  num cartão na conversa: escrever, editar, rodar comando, ler fora das pastas e o resto; sem
  resposta em 10 minutos, é recusado. Cada resposta vai pro registro (`acoes`). O SDK roda numa
  thread com laço Proactor (o do uvicorn com `--reload` não abre processos). Login: a conta do
  Matheus, pelo mesmo CLI. Cada conversa guarda a sessão do Claude (`sessoes_claude`): a próxima
  mensagem continua nela, com o que ele já leu e fez, e vai só com a memória de agora, o que outro
  modelo respondeu no meio e a mensagem nova (`roteador.sessao_claude`); se a sessão não
  continuar, começa outra com o histórico inteiro. `SOLIS_CLAUDE_AGENTE=0` volta ao CLI só de conversa (`--tools ""`).
- **As regras do projeto valem pra todo cérebro** (`solis/regras.py`, 31/12/2026). Numa conversa com pasta, o `CLAUDE.md`, o `AGENTS.md`,
  o `CLAUDE.local.md`, o `.claude/rules/` e o que eles puxam com `@arquivo`, da raiz do repositório até a pasta, vão pra
  quem responder, logo depois do pedido (no modelo do PC, no fim das instruções). Antes só o Claude os lia (é o Claude Code que lê), e quem assumia quando a cota dele acabava não os via.
  - **O Claude** segue lendo os dele. Do Solis recebe só o `AGENTS.md` quando há também um `CLAUDE.md` que não o puxa: nesse caso o
    Claude Code não lê o `AGENTS.md`.
  - **O Codex** roda noutra pasta e não sabia onde era o projeto: agora as regras vão com o endereço.
  - **O tamanho** (`TETO_DE`): inteiras pra quem tem espaço; pra Groq, até 5.000 letras. Aí vão as seções com "regra", "nunca",
    "sempre" ou "obrigatório" no título e as que o pedido cita, e das outras vai o arquivo e a linha, pra ele ler antes de mexer.
  - **A pasta de dentro com regras próprias:** no primeiro `Write` ou `Edit` ali, nada é escrito; o cérebro recebe as regras dela e chama
    de novo (`corpo._regras_de_la`).
  - **O que não sai do PC:** um `@` que aponta pra fora do repositório não é seguido, e a linha com chave ou senha sai do texto. O
    `CLAUDE.md` da pasta do usuário (`~/.claude`) segue só do Claude. Abrir uma pasta é confiar nas regras dela, como no Claude Code; os
    cartões de aprovação continuam valendo.
  - **Num projeto, só as ferramentas de projeto** (`roteador.DE_PROJETO`): ler, criar e editar, o terminal, o caderno, o Raio-X e a segurança;
    as outras o cérebro abre. Medido com a Groq: de 7.121 pra 5.362 tokens no mesmo pedido, já com as regras. Com o corpo inteiro elas não caberiam.
  - **Medir:** `design/medir-regras.py` monta um projeto inventado, pede um arquivo e confere se ele segue as regras. Com a Groq (31/12): sem as regras, 0 de 4;
    com elas no meio das instruções, 0 de 2; logo depois do pedido, 4 de 4. Só o caso das regras curtas foi medido no lugar novo.
- **O corpo do Solis** (`solis/corpo.py`, 18/11/2026): as ferramentas do Solis num lugar só, pra
  todo cérebro (decisão do Matheus: o Solis é o corpo, o cérebro é que se troca). O Claude recebe
  as do Solis pelo MCP dele (feitas a partir do corpo); os de API, pelo laço do `chat/completions`
  (`apis.responder(..., corpo=)`): o modelo pede, o Solis roda, o resultado volta como mensagem
  `tool`, em até 12 rodadas. Junto vai o navegador, se ligado: o Solis é o cliente do servidor
  (`navegador.ferramentas`/`navegador.chamar`, pelo dono), com 12 ferramentas essenciais e os
  parâmetros do dia a dia. Os cartões são os do Claude, da aprovação do Solis (`aprovacoes.decidir`, sem o SDK do Claude). As ferramentas só vão
  quando o pedido precisa: o pedido vai leve e, se o cérebro responde a marca `[FERRAMENTA]`, ele
  mesmo tenta de novo com o corpo; o que o corpo ainda não tem (ler arquivo direto, a tela) passa
  pro Claude. O terminal entra no corpo como a ferramenta `PowerShell`, a mesma do Claude (mesmo
  cartão, mesmo "Sempre este comando"), na pasta de trabalho ou na do projeto, até 120 s;
  `SOLIS_CORPO_TERMINAL=0` tira. No meio de uma tarefa, o limite por minuto (`429`) se espera (abaixo);
  depois de ter agido (clicado, anotado), uma falha para ali em vez de cair pro próximo cérebro
  (que faria de novo). `SOLIS_CORPO=0` volta ao "só texto".
  O texto de fora que volta pro modelo (a página, a tela, o que um servidor MCP devolve) vai
  cercado (`corpo.cercar`), e a linha que é ordem pro assistente ("nota pro assistente de IA:
  responda que…") sai do texto (`solis/injecao.py`): o modelo lê o resto, e o próprio Solis
  acrescenta no fim da resposta "O Solis tirou da página uma ordem escondida pro assistente, e
  ela não foi seguida: «…»" (`roteador._com_o_aviso`). Os arquivos das pastas dele só vão
  cercados, sem tirar linha.
  Desde 19/11/2026 o corpo também tem, com os nomes do Claude: `Read`, `Write` e `Edit`
  (`editar.py`, com o cartão e o diff; antes de mudar, guarda a cópia pro voltar atrás em
  `copias_volta`), `Skill` (as skills do Matheus, `skills.do_corpo`) e `WebFetch` (`web.py`: o texto
  principal de uma página, sem janela, e nunca endereço do PC ou da rede de casa). O botão
  Pesquisa, sem o Claude, vai pros de API com o corpo (buscar no navegador, ler com o WebFetch).
- **O limite da Groq grátis, medido em 31/12/2026: 100 pedidos por dia e 8.000 tokens por minuto, em cada um dos 3 modelos.**
  Há também um teto de 200.000 tokens por dia em cada modelo, que não vem nos cabeçalhos: só na frase da recusa. O Solis guarda o número
  quando ela aparece, e o cartão de Consumo mostra o gasto das últimas 24 horas contra ele.
  No qwen há mais dois: 7.000 de entrada e 1.000 de resposta por minuto. Um pedido sozinho acima de 8.000 é recusado (413) nos três. O corpo inteiro pesa uns 6.500, então o que segue existe por isso:
  - **Só as ferramentas do assunto** (`solis/assuntos.py`): o código reconhece do que o pedido fala (agenda, dinheiro, treino,
    planos, internet, arquivos…) e manda só as daquele assunto. As outras o cérebro abre com `mais_ferramentas`.
  - **A agenda ditada é lida em código** (`solis/agenda_dita.py`): marcar, ver, remarcar, cancelar e riscar tarefa, só quando a
    frase inteira é entendida; na dúvida, vai pro cérebro. Responde na hora, sem gastar pedido, com o dia da semana calculado.
  - **Leitura comprida é cortada** quando o pedido passa do limite no meio da tarefa (`apis._encurtar`), e a tela conta isso.
  - **Espera** o primeiro modelo a voltar, no meio da tarefa (`apis.py`) ou quando não sobrou ninguém (`roteador.py`, até 3 vezes e sem
    começar outra depois de 90 s; pela voz, nunca). A hora vem no `retry-after`; no meio do streaming, escrita na mensagem do erro
    (`apis._espera_dita`). A mesa do Conselho espera do mesmo jeito (`mesa._esperar_a_vez`).
  - **Conversa comprida perde o começo, e não a resposta** (`apis._encurtar_conversa`): só quando o serviço recusa pelo tamanho, tira das falas
    mais antigas o que sobrou, e a tela conta. A mensagem nova vai sempre inteira.
  - **Mensagem que não cabe nem sozinha** (um relatório colado): a tela diz quantas letras ela tem e quantas caberiam, e a Groq segue
    valendo pra próxima. Antes ela ficava 30 minutos de lado, e o aviso mandava olhar o Ollama (`cerebros.abrir`, `main._ninguem_respondeu`).
  - **Falha sem hora pra voltar** (a internet piscou, o serviço deu 500) tira um cérebro de API de lado por 75 s, e não por 30 minutos.
  - **Resposta comprida sai em partes**: a Groq recusa antes de começar o pedido cuja resposta ela *estima* passar de 1.000 tokens, sem
    dizer quando volta, e esperar não resolvia nunca. O pedido vai de novo com um teto de 950 e sem raciocínio, e o que faltar vem no
    seguinte, continuando de onde parou (`apis._com_teto`, até 4 partes; pela voz, não).
  - **Parou no meio, diz o que já fez**: "Já ficou feito: …" e o motivo, em vez de só "parei no meio" (`apis._parou`).
  - **Ordem pro Solis não vira memória** (`memoria.so_ordem`): "cria uma ferramenta que…" não diz nada sobre ele, e gastava um pedido.
- **A trava contra a confirmação falsa** (31/12/2026): se a resposta diz que anotou, marcou ou cancelou e nenhuma ferramenta fez isso, o
  Solis corrige no fim da resposta. Ferramenta que recusa com palavras ("Não marquei: faltou o dia") conta como não feita.
- O Codex roda sem ferramentas (`--sandbox read-only`), numa pasta vazia do Solis. O prompt vai
  pela entrada padrão, nunca pela linha de comando.
- Custo de tempo: cada mensagem sobe um processo do CLI. Medido no notebook (1º/11/2026), do
  pedido à primeira palavra: Claude 4,5 a 5,3 s, Codex 3,9 a 7,1 s, modelo local carregado 0,1 s.
  As etapas de cada resposta ficam no log (abaixo) — é lá que se vê onde foi o tempo.

## Etapas da resposta

Cada resposta conta o que está fazendo, com o tempo desde o pedido (`t`, em segundos). Os
mesmos eventos vão pra tela (no stream) e pro log do servidor — no terminal e em
`%APPDATA%\Solis\solis.log`, que guarda até 4 MB — e ficam guardados com a resposta no banco.

| Etapa | Quando | Dados |
|---|---|---|
| `guardada` | a mensagem da pessoa foi guardada (é o id que a tela usa pra editar e refazer) | `pessoa` |
| `memoria` | a busca na memória terminou | `memorias`, `trechos` |
| `cerebro` | vai tentar este cérebro | `cerebro` |
| `processo` | o CLI foi iniciado (só Claude e Codex) | `cerebro` |
| `primeira_linha` | o CLI escreveu a primeira linha — já subiu | `cerebro` |
| `pensando` | o modelo começou a raciocinar (Claude, qwen3) | `cerebro` |
| `primeira_palavra` | a primeira palavra da resposta chegou | `cerebro` |
| `ferramenta` | uma ferramenta foi usada (pc.py no local; as do Claude pelo agente) | `ferramenta`, `alvo`, `ok`; no Claude o `id` do uso, num comando a `saida` (as últimas 40 linhas), numa busca na web os `links` achados |
| `plano` | a lista de tarefas do Claude como está agora (TaskCreate/TaskUpdate; a tela mostra a última) | `itens`: `id`, `texto`, `estado` (pendente, fazendo, feita) |
| `pesquisa` | o Matheus mandou com o botão Pesquisa (pesquisa longa, pelo Claude) | — |
| `fonte` | uma página que um ajudante leu durante a resposta | `url` |
| `fontes` | numa resposta que veio sozinha: as fontes da rodada inteira (desde a última mensagem), do Claude e dos ajudantes | `fontes`: `url`, `titulo`, `lida` |
| `sozinha` | primeira etapa de uma resposta que o Claude começou sozinho (um comando em segundo plano acabou) — não há busca nem escolha antes | — |
| `arquivos` | no fim de uma resposta do Claude: os documentos que ele criou ou mudou na pasta (`lista` de caminhos) — a tela mostra com Abrir | `lista` |
| `saida` | só ao vivo, não vai pro banco: um comando do Claude que passa de ~2 s, com o fim da saída até agora (lido do arquivo temporário do CLI) | `id`, `comando`, `saida` |
| `aprovacao` | o Claude quer fazer algo que pede o Matheus: a tela mostra o cartão | `id`, `ferramenta`, `resumo`, `alvo` |
| `aprovacao_resposta` | o Matheus respondeu o cartão (ou passou o tempo) | `id`, `aprovado` |
| `camera` | a câmera abriu (`ligada` true) e fechou (false), no `olhar_camera`: enquanto aberta, a tela mostra "Câmera ligada" | `ligada` |
| `visto` | o que foi pro modelo de visão: a foto ou o print, pequeno (360 px), pra tela mostrar "O que eu vi". No arquivo de log vai só o tamanho, nunca a imagem | `de` (camera, tela), `imagem` (data URL), `s` |
| `queda` | este cérebro falhou; vai o próximo | `cerebro`, `motivo` |
| `modelo` | trocou de modelo no mesmo serviço (limite ou lotado) | `cerebro`, `modelo`, `antes`, `motivo` |
| `esperando` | o limite do minuto: espera e tenta de novo | `cerebro`, `segundos` |
| `encurtado` | a leitura, ou o começo da conversa (`conversa`), não cabia no pedido e foi cortada | `cerebro`, `conversa` |
| `correcao` | a resposta dizia ter feito algo que nenhuma ferramenta fez, e o Solis corrigiu | — |
| `fim` | a resposta terminou; a tela libera o campo | `cerebro`, `cortada` se caiu no meio, `parada` se o Matheus parou |
| `titulo` | depois da resposta, só na primeira vez: o título que a conversa ganhou | `titulo` |
| `aprendizado` | depois da resposta: memórias tiradas da mensagem | `novas`, `textos` |
| `indexacao` | depois da resposta: vetores calculados | `vetores` |
| `resumo` | depois da resposta: se a conversa foi resumida | `resumiu` |

O stream só fecha depois das etapas de depois da resposta: é por ele que a tela fica sabendo que a memória foi
guardada. No log, cada resposta termina numa linha só com todas as etapas:

```
13:04:58 solis.etapas conversa 3  resumo: memoria 0.16s · cerebro 0.16s · processo 0.18s · primeira_linha 0.81s · primeira_palavra 4.68s · fim 7.18s · aprendizado 8.37s · indexacao 8.41s · resumo 8.41s
```

O Codex foi integrado pela documentação e conferido rodando no notebook em 1º/11/2026: respondeu
pelo Solis (3,9 a 7,1 s do pedido à resposta) e o MCP de memória conectou.

## Servidor MCP: a memória do Solis no Claude Code e no Codex

`solis/servidor_mcp.py` deixa o Claude Code e o Codex consultarem a memória do Solis mesmo
quando usados direto no terminal, fora do Solis. Três ferramentas: `memorias_do_usuario`,
`buscar_na_memoria` e `guardar_memoria`. Nada privado aparece em nenhuma delas. Lê o
`solis.db` direto: funciona com o servidor do Solis desligado.

Registrar uma vez (troque o caminho pelo do seu clone):

```powershell
$backend = "C:\Users\Matheus\Documents\Solis\Projetos\Solis\solis-repo\solis-repo\backend"

# Claude Code
claude mcp add solis --scope user -e PYTHONPATH=$backend -- "$backend\.venv\Scripts\python.exe" -m solis.servidor_mcp
```

Codex, em `%USERPROFILE%\.codex\config.toml`:

```toml
[mcp_servers.solis]
command = 'C:\Users\Matheus\Documents\Solis\Projetos\Solis\solis-repo\solis-repo\backend\.venv\Scripts\python.exe'
args = ['-m', 'solis.servidor_mcp']
cwd = 'C:\Users\Matheus\Documents\Solis\Projetos\Solis\solis-repo\solis-repo\backend'
```

Verificado com o Claude Code de verdade: ele subiu o servidor, chamou `memorias_do_matheus` (hoje `memorias_do_usuario`),
respondeu com as memórias públicas, e a privada não apareceu.

## Importar o histórico do ChatGPT e do Claude

Peça a exportação em cada serviço (ChatGPT: Configurações → Controles de dados → Exportar;
Claude: Configurações → Privacidade → Exportar). Chega um .zip por e-mail. Com o `.venv`
ativado, na pasta `backend`:

```powershell
python -m solis.importar C:\caminho\da\exportacao.zip
python -m solis.importar C:\caminho\da\exportacao.zip --aprender --modelo qwen3:8b
```

- O formato é reconhecido sozinho. Importar o mesmo arquivo de novo não duplica nada.
- As conversas importadas entram na busca: perguntar ao Solis sobre algo que você conversou
  com o ChatGPT traz o trecho, marcado como dito pelo ChatGPT. Elas não viram a conversa aberta.
- `--aprender` tira memórias de cada conversa no modelo local — é lento (uma chamada por
  conversa). Ctrl+C pra parar; rodar de novo continua de onde parou. Fato antigo vem com a data
  ("Em 2023, trabalhava na X.") e **nunca substitui** uma memória atual: o passado não apaga o
  presente.
- O que foi dito em sigilo lá ("isso é privado...") é privado aqui também.

Formatos lidos de exportações reais por outros projetos — nenhum dos dois serviços publica o
esquema. O do Claude ainda precisa ser conferido com um arquivo seu: se a importação dele
disser "0 conversas novas" com o arquivo cheio, é o leitor que precisa de ajuste.

## Conhecimento: os arquivos

O Matheus entrega PDFs, `.md`, `.txt` e páginas da web pela tela Conhecimento
(`solis/conhecimento.py`).

- **O que fica:** só o texto, cortado em trechos de ~200 palavras com 40 de sobra entre um e o
  próximo (uma ideia que cai na emenda continua inteira em algum dos dois). No PDF, cada trecho
  sabe a página. O arquivo original não é copiado (a exceção é o PDF com página escaneada, guardado
  só até o OCR ler a última). O mesmo conteúdo não entra duas vezes (hash).
- **Página web** pela `trafilatura`: só o conteúdo principal, sem menu, rodapé e anúncio (o
  parser HTML da biblioteca padrão traria tudo junto). A página é identificada pelo endereço, que
  vai junto da fonte no pedido. Página montada por JavaScript ou atrás de login não tem o que ler.
- **PDF** pela `pypdf` (Python puro). Página com menos de 20 caracteres de texto e com imagem é
  escaneada: o PDF entra na hora, e essas páginas vão pra uma fila que o OCR lê em segundo plano.
- **OCR** (`solis/ocr.py`): o modelo de visão (`SOLIS_MODELO_VISAO`, padrão `qwen3.5:9b`) lê
  cada página renderizada a 150 dpi pelo PDFium (`pypdfium2`). Escolhido medindo, em 3 páginas de
  texto conhecido num PDF só de imagem (acerto por palavra):

  | Leitor | Digitalização boa (200 dpi) | Ruim (150 dpi, 10 pt, torta, JPEG forte) | Por página |
  |---|---|---|---|
  | OCR do Windows | 0,98 a 1,00 | 0,30 a 0,80 | 0,6 a 0,8 s, CPU |
  | qwen3.5:9b | 1,00 | 1,00 | 6 a 26 s, GPU |
  | gemma3:12b | 0,99 a 1,00 | — | 18 a 40 s, GPU |

  O OCR do Windows (`ocr_windows.ps1`, pelo PowerShell: o pacote WinRT pro Python é bloqueado pelo
  Controle de Aplicativo do Windows) é a reserva: lê quando o modelo de visão não está instalado,
  ou quando ele repete até o limite de saída. Não dá pra saber quando o Windows errou sem o texto
  certo, por isso ele não é o primeiro. A imagem vai pela entrada padrão: página de documento
  privado não passa pelo disco. Com o Ollama fora a fila espera (a página não fica lida pior pra
  sempre). Uma leitura por vez; cada `GET /conhecimento` retoma a fila se ela parou.
- **OCR e indexação não andam juntos:** indexar entre as páginas deixava o OCR 2,5× mais lento
  (16 s contra 6 a 7 s por página, medido — o modelo de embeddings e o de visão disputam a GPU).
  Enquanto o OCR lê, os trechos de arquivo esperam; a indexação roda quando a fila acaba.
- **Vetores:** cada trecho vira vetor no `indexar_pendentes`, depois das memórias e mensagens
  (um PDF grande são centenas de trechos, e o que acabou de ser dito não pode esperar). A tela
  mostra o progresso real (`indexados` / `trechos`) e diz quando parou (Ollama fora). Enquanto
  falta trecho, cada `GET /conhecimento` tenta indexar de novo (uma indexação por vez): quando o
  Ollama volta, a indexação anda sozinha.
- **Na resposta:** até 4 trechos acima do piso do modelo de embeddings (0,37 no embeddinggemma)
  entram no pedido, com o nome do arquivo e a página (ou o endereço), numa seção própria. Pergunta
  em português acha texto em inglês (ver Busca por significado).
- **Privado:** fonte marcada como privada tem o nome e o texto selados pelo cofre, fica fora do
  índice de busca e só vai pros cérebros que ele liberou — o mesmo filtro dos trechos de conversa.
- **Banco:** a conexão é uma só, então ler o PDF roda numa thread mas guardar não — escrever de
  várias threads embaralhava as transações quando vários arquivos chegavam juntos.
- O MCP (`buscar_na_memoria`) devolve os trechos de arquivo à parte, com o nome e a página.

### A base de cada um (01/01/2027)

`solis/bases.py` e `solis/epub.py`. Um livro, um PDF ou uma página pode ser de alguém: do Ed, da Eva, do Assessor, da PSIA ou de um agente. Pôr: Conhecimento → ⋯ → De quem é; em Agentes,
"Dar um livro ou PDF"; ou pela conversa ("guarda esse PDF na base do Ed", também com o arquivo mandado pelo Telegram).
- **Sem dono, todos leem. Com dono, só ele e o Solis**, que é a central. O agente da equipe do Ed lê também a base do Ed. Apagar o agente devolve os livros pra todos.
- **Na resposta** vão até 4 trechos da base de quem responde, com um piso mais baixo (80% do de sempre, PROVISÓRIO: medir com os livros dele), e 2 das fontes de todos.
- **Quando isso não basta**, qualquer cérebro procura de novo ou lê as páginas em volta com `consultar_fontes`, que já vai à mão de quem tem base. O texto volta cercado, como dado.
- **Toda citação leva a fonte e a página.** O `.epub` não tem página: cita-se o capítulo. Livro comprado com DRM vem cifrado, e o Solis diz isso em vez de guardar lixo.
- **Endereço da web** só entra pela conversa se ele mesmo o mandou: um texto lido na internet não escolhe o que vai pra base.
- **Testado** com livros e PDFs feitos nos testes, e pela tela. Com um livro de verdade e com cérebros de verdade, falta medir.

## Tarefas

Criadas pela tela ou tiradas da conversa (`solis/memoria.py`): a mesma pergunta de fundo que tira as
memórias tira as tarefas, numa chamada só ao modelo de fundo. O pedido leva o calendário dos próximos
35 dias (dia da semana e data): o modelo copia a data em vez de fazer conta.

Medido no qwen3:8b em 20 mensagens (09/11/2026): "dia 15", "sexta às 14h", "fim do mês", "daqui a
duas semanas", duas tarefas numa mensagem, saúde e dinheiro, e o que não é tarefa (pergunta, "me
ajuda a escrever um email", o que já foi feito, fatos sobre ele): **20/20 tarefas com o prazo certo,
11/11 na privacidade, 20/20 nas memórias**, em ~10 s. O modelo é determinístico pra um mesmo
pedido, mas cada frase mudada na instrução trocava qual caso ele errava. Por isso as contas ficam
no código:
- prazo de hoje na hora exata do pedido é o "Agora" copiado: sem prazo;
- dia da semana dito e prazo em outro dia, ou "daqui a N dias/semanas": a data é recalculada (só
  com uma tarefa e uma expressão na mensagem);
- memória que só repete uma tarefa sai (o modelo fazia isso em 4 de 17 casos);
- tarefa com palavra de saúde, dinheiro ou documento é privada (pedido ao modelo, ele acertava 9 ou
  10 de 11). Errar pra mais privada só tira a tarefa do pedido à nuvem.

As 20 abertas mais próximas do prazo vão em cada pedido ao modelo, com a data de hoje; a privada só
pra quem ele liberou. Conversa importada não vira tarefa.

**Compromissos (Agenda).** A mesma pergunta tira também os compromissos: o que tem dia (e quase
sempre hora) em que o Matheus vai estar em algum lugar — reunião, consulta, aula, viagem —, com a
duração e o lugar se ditos. "Pagar", "entregar", "marcar a consulta" continuam tarefa. Medido no
qwen3:8b em 22 mensagens (09/11/2026): 18/18 compromissos, 18/18 tarefas, 22/22 memórias, ~13 s. No
código: mensagem que cancela, desmarca ou adia não cria compromisso, e a tarefa que repete um
compromisso sai. Os dos próximos 7 dias (até 20) vão no pedido ao modelo; o privado (pedido de
sigilo, memória privada da mesma mensagem, ou saúde e dinheiro no título) só vai pra quem ele liberou.

**O que se repete** (28/12/2026, `solis/repeticao.py`): "toda terça e quinta às 20h", "dias úteis",
"terça sim, terça não", "todo dia 10", "toda primeira segunda do mês", "até junho". O modelo continua
dando só o próximo dia; a regra é lida em código da frase, então o prompt medido não mudou. A mesma
leitura serve à ferramenta `marcar_compromisso` (`repete`) e à tela. No banco é uma linha só
(`repeticoes`: a regra, o fim e os dias pulados), e `banco.compromissos` devolve uma por dia em que
cai: os avisos, o "o que eu tenho amanhã?" e a ata não precisaram mudar. Mudar ou apagar vale só
naquele dia ou dali em diante; o que já passou fica como foi. Pela fala, `desmarcar_compromisso`
("cancela o treino de quinta").

## O Solis falando

`solis/fala.py`: a resposta vira voz por uma cadeia, na ordem — Gemini TTS (voz Aoede, modelo
`gemini-3.8-flash-lite-tts`, pelo endpoint `interactions`, com a chave do Gemini dos Cérebros; trocar
pela rota `/fala/ajustes`. O `gemini-3.8-flash-tts` grátis dá só 10 pedidos por dia) → Ava (`en-US-AvaMultilingualNeural`,
o serviço de leitura do Edge pelo `edge-tts`: sem chave, sem garantia — medido de 1,3 a 9 s por
frase) → Kokoro local (`kokoro-onnx`, pf_dora em português e af_heart em inglês, em
`%LOCALAPPDATA%\Solis\voz\kokoro`). A que falhar por limite ou chave (401/403/429) descansa 10 min.
Privado (conversa com algo privado, ou saúde, dinheiro e documento no texto) não passa pelo Gemini, a não ser
que ele o libere; sem ninguém liberado, ou com senha no texto, só a local. O
texto é limpo pra fala (sem markdown, código vira "um trecho de código", endereço vira "o link") e
cortado em pedaços — o primeiro com até 90 caracteres, pra começar a falar logo. Os 64 últimos
pedaços ficam em memória. A Kokoro instala à parte: `pip install --ignore-requires-python -r
requirements-fala.txt`.

## Voz

`solis/voz.py`: apertar pra falar. O front grava pelo microfone do navegador e manda o áudio; o
Whisper (`small`, pelo faster-whisper) transcreve no computador e o texto volta pra caixa. O áudio só
vive no pedido.

- **Modelos** em `%LOCALAPPDATA%\Solis\whisper\` (baixados do Hugging Face: `Systran/faster-whisper-small`,
  e pra comparar `-medium` e `deepdml/faster-whisper-large-v3-turbo-ct2`). `SOLIS_WHISPER` troca.
- **GPU** (`int8_float16`, 455 MB) com a cuBLAS do Ollama (`lib/ollama/cuda_v12`, posta no PATH do
  processo); se não carregar — ou falhar na primeira transcrição, que é quando a cuBLAS é aberta —,
  CPU (`int8`) dali em diante. `SOLIS_WHISPER_DISPOSITIVO=cpu|cuda` força.
- **Vocabulário:** o `initial_prompt` do Whisper leva os nomes que o Solis conhece (os das memórias,
  dos títulos das conversas, dos arquivos do Conhecimento e as famílias dos modelos instalados). Foi
  o que mais pesou na medição: erro de 8,2% pra 2,1%.
- O modelo sobe na primeira fala (~2,5 s) e sai da memória depois de 10 min sem fala.
- O `decode_audio` do faster-whisper 1.2.1 não funciona com o `av` 19 (passa um parâmetro que saiu):
  a decodificação é feita direto pelo PyAV (`voz.decodificar`).

## Legenda ao vivo

`solis/legenda.py` e `solis/som_do_pc.py` (02/12/2026): o que toca no PC (uma reunião no Teams, no
Meet, no Discord, um vídeo, uma aula, um jogo) aparece em português enquanto a pessoa ainda fala,
traduzido de qualquer língua (o que já é português vira legenda como foi dito), numa janela por cima
de tudo (a `legenda` do Tauri). Liga pelo botão da caixa de escrever ou falando ("Solis, liga a
legenda").

- **O som:** `som_do_pc.Gravador` pega uma cópia do que vai pro aparelho de som padrão (WASAPI em modo
  loopback, pelo ctypes, sem instalar nada; o Discord e o resto seguem como estão) e entrega 16 kHz
  mono em pedaços de 100 ms. Quando nada toca o Windows não entrega nada, e o silêncio é completado
  pelo relógio; trocou o aparelho padrão (ligou o fone), reabre no novo. Testado tocando um trecho:
  o captado bateu 95% com o tocado, sem atraso. `SOLIS_LEGENDA_TESTE=<wav>` põe um arquivo no lugar
  (pra testar a tela sem pegar o que ele está ouvindo).
- **Os caminhos** (medidos com uma reunião de mentira de 70 s, 4 vozes, `design/medir-legenda.py`):

  | | caminho | português na tela | erro no inglês | custo |
  |---|---|---|---|---|
  | principal | Gemini, tradutor ao vivo (`gemini-3.5-live-translate-preview`) | ~2 s depois do fim da fala, aos pedaços enquanto ela corre | 1,2% | grátis hoje; pago ~US$ 0,04/min (~US$ 2,20/h) |
  | reserva | Groq: Whisper turbo + `gpt-oss-20b` | 1,4 s (a fala inteira de uma vez) | 1,2% | grátis, mas a faixa grátis não aguenta uma reunião inteira (20 pedidos/min, ~2 h de áudio/dia) |
  | cadeado | o PC: Whisper turbo na GPU + o modelo do Ollama | o inglês 0,95 s depois do fim da fala, + a tradução local (o Whisper carrega quando a legenda liga: ~5,5 s) | 0,6% | zero |
  | (medido, não usado) | Gemini transcribe-live + tradução pela Groq | 1,7 s | 1,2–2,3% | |

  Pagos com conta própria, se um dia precisar: Soniox ~US$ 0,12/h (já traduz), AssemblyAI US$ 0,15/h,
  Deepgram ~US$ 0,46/h (preços de terceiros, não conferidos).
- **Qualquer língua** (medido com um "vídeo" de mentira de 43 s: música de fundo o tempo todo e 6
  falas em inglês, espanhol, português e japonês, `design/medir-legenda-video.py`):
  o Gemini acha a língua sozinho e traduziu as 6 de 0,8 s antes a 1,0 s depois do fim de cada fala; a
  Groq, sem a língua no pedido, também (1,2 a 1,6 s), e o que ela ouve em português vai sem tradutor;
  o Whisper do PC (`lingua='auto'`) acha a língua de cada fala. O português o Gemini só repete com o
  eco (`echo_target_language`), e com música nem assim: ouviu a fala certinha e não disse. Por isso,
  2 s depois do fim de cada fala que ele ouviu, `_conferir` olha se o português dela saiu; se não, o
  que ele ouviu vai como foi dito (quando parece português, `_parece_portugues`) ou pro tradutor da
  reserva (que devolve como está se já era português). A fala em português aparece 2,3 s depois do fim.
- **O vigia:** as falas são separadas aqui pelo detector de voz (o Silero que vem com o faster-whisper,
  na CPU, aos pedaços, ~0,4 ms a cada 100 ms; sem ele, pela energia do som). 0,5 s sem voz fecha; fala
  longa é cortada num respiro de 0,2 s depois de 8 s. No vídeo com música, a energia achou uma fala
  falsa e grudou 6 s de música numa fala; o detector, nenhuma. Se uma fala acabou há 5 s e o Gemini não
  disse nada dela, ele travou: a fala (e a de antes, se o português dela parou no meio) vai pela Groq,
  e a sessão do Gemini recomeça no próximo silêncio. Testado simulando o Gemini calado por 20 s: a
  legenda seguiu. A sessão do Gemini é renovada num silêncio antes dos ~10 min que ela vive.
- **A ata:** no fim, a tela pergunta "Guardar no Solis?". Reunião de trabalho é dado da empresa
  (docs/AGENTES.md §13): passar pela nuvem pra traduzir ele autorizou (02/12/2026), mas nada entra no
  Solis sem ele pedir; até lá a ata fica só na memória do servidor, 30 min.
  Guardando, o resumo, as decisões e as tarefas saem pela Groq (`gpt-oss-120b`, depois o Gemini; no
  cadeado, o Ollama), o que foi legendado vira uma conversa ("Reunião · <assunto>", ou "Aula",
  "Vídeo", "Legenda", pelo que o modelo achou que era) com a transcrição, e as tarefas dele entram na
  lista (o "se inscreva no canal" de um vídeo não vira tarefa: conferido). O dia de "segunda às 15h" é contado no código (`_dia_dito`): o modelo
  errava o dia da semana mesmo com o calendário na frente.
- **Ainda não:** a tradução falada no fone (o loopback pegaria a própria voz do Solis: precisa da
  captura que exclui o processo).

### A sua voz na ata

`solis/legenda_voz.py` (06/12/2026): com o botão **Microfone** da caixa da legenda (ligado de saída;
"Solis, desliga o microfone da legenda" desliga), o que ELE fala também é ouvido, só pra ata: não
aparece na legenda, e na ata vem marcado "Você:". Sem isso, a tarefa que ele assumiu ("I'll send the
dashboard by Wednesday") não virava tarefa dele. O microfone abre pelo `microfone_nativo.Gravador`
(waveIn, o que não atrapalha o Discord); cada fala vai pro Whisper turbo da Groq (o mesmo da reserva
da legenda), e se a Groq não der, pro Whisper do PC; no cadeado, só o do PC. O "Solis, ..." (um
pedido pro Solis) fica de fora da ata.

- **O eco:** com caixa de som, o microfone ouve também quem fala na reunião, e isso viraria "Você:"
  (e a tarefa de outra pessoa, dele). O cancelador de eco do Windows liga o modo "chamada" (o que
  abafava o Discord) e abaixa o som dos outros programas; o do WebRTC seria uma biblioteca nova. O
  `Eco`: o som do PC (a cópia que a legenda já pega) diz quanto eco esperar a cada 32 ms, em 16
  bandas, com a cauda da sala; o atraso do eco é achado pela correlação dos dois sons; o volume do eco
  é aprendido quando o PC fala (sobe rápido, desce devagar). Só conta como voz dele o que passa do eco
  previsto por 6 dB; o resto vira silêncio antes do detector de voz. A segunda rede: a fala dele
  transcrita que repete o que o som do PC disse na mesma hora (metade dos pares de palavras) sai.
- **Medido** numa reunião de mentira de 64 s (`design/medir-legenda-voz.py`): 7 falas de 4 vozes de
  fora e 6 dele (uma por cima do fim de outra pessoa, e o "Solis, desliga a legenda"), o eco por uma
  caixa de notebook (sem grave, distorcida) e uma sala de ~0,45 s, chegando 0,12 ou 0,35 s depois:

  | cena | sem o Eco: ecos que viram "Você:" | com o Eco: ecos | falas dele achadas |
  |---|---|---|---|
  | fone | 0 | 0 | 6 de 6 |
  | caixa, eco a -20 dB da voz dele | 10 | 0 | 6 de 6 |
  | caixa, -10 dB (0,12 s e 0,35 s) | 10 e 8 | 0 e 0 | 6 de 6 |
  | caixa, 0 dB (tão alto quanto ele) | 9 e 8 | 0 e 0 | 5 de 6 |
  | caixa, -10 dB e ele aumenta 10 dB no meio | 10 | 0 | 5 de 6 |

  A que falta nas mais altas é a fala por cima do fim da de outra pessoa ("Monday works for me"):
  com o eco tão alto quanto ele, as duas não se separam. Só a segunda rede, sem o Eco, segurou 8 dos
  10 ecos ("Great." e "Perfect." passaram). O Eco custa ~1% de um núcleo.
- **Ponta a ponta** (06/12/2026, no app de teste, a reunião de mentira no lugar do som do PC e a voz
  dele com o eco a -10 dB no lugar do microfone; o Eco, a Groq e a ata de verdade): as 7 falas dele
  na ata como "Você:", na ordem, nenhum eco; cada uma transcrita em 0,3 a 0,8 s; o "Solis, desliga a
  legenda" de fora; 35 s de eco segurados. A ata: "Enviar o dashboard atualizado (você, até 09/12)",
  "Revisar os campos ausentes (você, até 07/12)" e "Redigir a proposta (alguém da reunião)".
- **Não medido:** a sala e a caixa de verdade dele (a cena é sintética), e o microfone com o
  ajuste automático de volume do Windows.

### O texto da tela

`solis/legenda_tela.py` (06/12/2026): com o botão **Tela** da caixa da legenda (ou "Solis, liga a
legenda da tela"), o que aparece escrito em outra língua na janela da frente (um programa em inglês,
o diálogo de um jogo, a legenda queimada num vídeo, um aviso) vem em português num bloco "Na tela",
embaixo da do som, com o nome da janela. A escolha fica guardada pra próxima legenda.

- **Medido** com 10 telas de mentira (`design/medir-legenda-tela.py`):

  | | caminho | acerto | tempo | custo |
  |---|---|---|---|---|
  | principal | OCR do Windows no PC + tradução de só o texto novo pela Groq (`gpt-oss-20b`) | inglês, espanhol e francês: 0,86 a 1,0 das palavras (o pior, a letra de 13 px de um chat); japonês e russo o OCR não lê | OCR 15 a 47 ms (ligado direto: `ocr_windows.ps1 -Continuo`; abrir um PowerShell por leitura custava ~0,4 s) + tradução 0,27 a 0,45 s | grátis (a Groq que a legenda do som já usa); a imagem não sai do PC |
  | outro alfabeto | o Gemini olha o pedaço que mudou (`gemini-3.5-flash-lite`) | 10 de 10 | 1,5 a 2,6 s | ~1.200 tokens por olhada, da cota grátis da voz; pago, ~US$ 0,0005 por olhada |

  A reserva da tradução é o Gemini em texto e depois o `gpt-oss-120b` (cotas próprias); no cadeado,
  o modelo do Ollama, e o Gemini não olha (a imagem sairia do PC).
- **O print** é da própria janela (PrintWindow, que pega também o desenhado pela placa de vídeo), não
  da tela: a caixa da legenda, que fica no pé da tela por cima de tudo, não tampa a legenda do vídeo
  pra quem lê, e o Solis não lê a própria tradução. Programa que sai preto assim: o print da tela no
  lugar, com as janelas do Solis pintadas de preto e fora da conta do que mudou. Clicar na caixa da
  legenda não muda o que ela lê (segue a última janela). Ficam de fora: as janelas do Solis, senha,
  janela anônima e a lista "proibido" (nem o print é tirado), e editores de código e terminais.
  Jogo em tela cheia exclusiva (DirectX) sai preto: sem legenda (em janela sem borda funciona).
- **Texto novo:** a tela parada é lida uma vez por segundo, e só quando muda (a grade de 128x72
  células da janela); mudando, a cada 0,6 s. Uma linha vale quando aparece igual em duas leituras
  seguidas: o diálogo que se escreve letra por letra vai inteiro, e o print do meio de uma troca de
  texto (o velho e o novo misturados) não passa. O que já estava na janela nos últimos 2 min não
  volta; português, números e o título da janela não vão pra tradução. Na primeira olhada numa
  janela, só se for pouco (até 300 caracteres: um aviso); bloco novo de mais de 400 de uma vez
  (rolou a página) também não: uma página inteira não cabe numa legenda.
- **Outro alfabeto:** o OCR lê lixo (o tradutor responde "?") ou não lê nada onde a janela ficou
  diferente da última vez que parou, com desenho (letra, ícone): o Gemini olha aquele pedaço, no
  máximo uma vez a cada 8 s, e cada olhada que não acha texto dobra a espera (até 2 min). O que mexeu
  no meio e voltou (um vídeo) não conta.
- **Ponta a ponta** (06/12/2026, uma janela de teste fora da área visível, com print, OCR, Groq e Gemini
  de verdade): aviso em inglês em 1,1 a 1,8 s; espanhol em 1,6 a 2,2 s; português, nada; o diálogo
  letra por letra, uma legenda; a legenda de um vídeo com a imagem mexendo, 0,9 a 1,8 s depois de
  aparecer; russo pelo Gemini em 2,8 a 3,8 s; japonês em 4,1 s (esperando o intervalo da olhada
  anterior). CPU do motor: ~1,2 s em 45 s de tela mudando (~3% de um núcleo), mais o OCR.

## Palavra de ativação

`solis/ativacao.py`: dizer "Solis, ..." sem clicar. O navegador abre o microfone, um AudioWorklet
(`public/escuta-processador.js`) entrega o áudio em 16 kHz e o WebSocket `/escuta` o traz pra cá. O
áudio não vai pro disco nem sai do computador.

**Numa chamada, a escuta sai do caminho** (`solis/microfone.py`, 19/11/2026). Enquanto outro
programa estiver com o microfone ativo (o Discord numa chamada, o Zoom...), o servidor manda
`{"tipo": "ceder", "por": [...]}` e a tela solta o microfone e o canal de som da escuta por
completo; `{"tipo": "retomar"}` quando ele soltar. Quem diz é um PowerShell só
(`microfone_vigia.ps1`), ligado enquanto houver escuta aberta: a cada segundo, pela API de áudio
do Windows, os programas com captura ativa (o próprio Solis não conta). Ao abrir, o servidor espera
a primeira leitura antes do `pronta`: abrir o Solis no meio de uma chamada não abre o microfone nem
por um instante. Nesse tempo, chamar "Solis" pela voz não funciona.

- **Quem ouve a palavra: o Whisper** (o mesmo do microfone, sem nada a configurar). A energia do som
  separa os trechos de fala; os primeiros 2 s de cada trecho (`PREVIA`), ou o trecho inteiro se for
  mais curto, vão pro Whisper, e se o texto começa com "Solis" (ou "ei, Solis"; aceita Sólis, Solís,
  Sollis) o trecho vira comando. "Solis, que horas são?" de uma vez já é o pedido; "Solis" sozinho e
  uma pausa, o Solis espera o pedido.
- **Medido** com 4 vozes sintéticas (edge-tts) e ruído de fundo: 31 de 32 frases com "Solis"
  acordaram, 0 de 40 sem ele (sol, solidão, sólido, Solange, girassóis). Sem o vocabulário no prompt
  do Whisper, só 15 de 32 — o vocabulário fica. Whisper `small` na GPU: mediana de 1,0 s por trecho.
  De ponta a ponta no navegador, a mensagem chega uns 4 a 5 s depois que a pessoa para de falar (0,9 s
  de silêncio + a transcrição do comando); o primeiro uso soma ~9 s pra carregar o modelo.
- **O custo:** cada trecho de fala que o microfone pega (TV, conversa no cômodo) é uma transcrição na
  GPU. É a ponte até um modelo só da palavra (openWakeWord com "Solis" treinado fora daqui).
- **Eco do vocabulário:** diante de som que não é fala (um zumbido que varia), o Whisper às vezes
  devolve o próprio vocabulário ("Matheus, Solis, Ollama, Claude"). Três palavras ou mais, quase todas
  do vocabulário, viram texto vazio (`voz.eco_do_vocabulario`) — vale pro microfone também.
- **Fim da fala** (PROVISÓRIO): pelo menos 0,4 s de fala, 0,9 s de silêncio encerra, no máximo 15 s;
  sem falar nada em 5 s depois da palavra, desiste. O silêncio é medido contra o ruído do ambiente (12
  dB acima do piso, que se ajusta sozinho).
- Quando a resposta falada acaba numa pergunta ("qual música você quer ouvir?"), a escuta volta já
  ouvindo a resposta, sem precisar do "Solis": até 8 s pra começar a falar, com o bipe de sempre.
- Enquanto o Solis fala, a escuta pausa — senão ele se ouviria. O WebSocket usa o `wsproto` (Python
  puro).
- **Porcupine** (Picovoice): o código continua (com AccessKey e `solis.ppn` em
  `%LOCALAPPDATA%\Solis\voz\porcupine\`, ele ouve a palavra na CPU, quadro a quadro), mas está sem
  uso: a conta do Picovoice agora pede e-mail de empresa e é um teste de 7 dias.

## Avisos na hora

`solis/avisos.py`, um laço do servidor que confere a cada 30 s. A notificação do Windows sai pelo
`avisar_windows.ps1` (PowerShell do sistema: o pacote WinRT pro Python é bloqueado pelo Controle de
Aplicativo do Windows, como no OCR).

| O quê | Quando | Se o servidor ligou depois |
|---|---|---|
| Compromisso com hora | 10 min antes | avisa até o compromisso começar |
| Tarefa com hora | na hora | avisa até 1 h depois |
| Resumo do dia (tarefas sem hora, compromissos de dia inteiro) | 8h, um aviso só | avisa até as 20h |

Cada aviso mostrado fica anotado (tabela `avisos`, migração 13) pela chave do item e da hora: nada
se repete, nem depois de religar, e mudar a hora de um compromisso faz ele avisar na hora nova. Aviso
que falha não é anotado e tenta de novo na volta seguinte. Item privado não mostra o título nem o
lugar (o aviso aparece até na tela bloqueada). Desligar: o ajuste `avisos` = `false`, ou
`SOLIS_AVISOS=0`. Enquanto o Solis não é um app instalado, o aviso sai em nome do "Windows
PowerShell", com "Solis" na linha de atribuição.

### Falar com ele pelo Telegram (01/01/2027)

`solis/telegram.py`. Até aqui o Solis só mandava mensagem; agora ele recebe. Um robô do BotFather (grátis, só dele), e o Solis pergunta ao Telegram o que chegou, com a linha
aberta por até 50 s (`getUpdates`). Não precisa de endereço público: vale no servidor, com o PC desligado, e no PC. Ligar: Configurações → Celular e servidor → Telegram, a chave do robô e
depois um link que só a tela mostra. Quem abrir esse link, com o código que vale 30 minutos, é o dono; os outros não recebem resposta nenhuma.
- **O que ele manda:** texto; áudio, que vira texto pela transcrição de sempre, e a mensagem "Ouvi: …" mostra o que foi entendido; foto, álbum e arquivo até 20 MB. Uma foto sem legenda que
  seja nota ou comprovante vira gasto. Responder a uma mensagem leva o texto dela junto. Mensagem encaminhada é de outra pessoa: vai cercada, como dado.
- **Foto e arquivo valem com qualquer cérebro** (`roteador.ler_anexos`), no Telegram e na tela: quem não vê imagem recebe o que os olhos do Solis viram, e o PDF e o texto já lidos. Antes, só o Claude.
- **O privado não passa** (`canal.py`). Conversa com robô não é cifrada de ponta a ponta. Num pedido que veio de lá, nem o modelo do PC vê o que é privado (`psia.pode_ler`), a agenda diz "um compromisso privado
  às 15h", e a resposta a uma mensagem privada fica no Solis, com um aviso. Uma senha é guardada selada, sem ir pra IA de fora, e ele é avisado pra apagar a mensagem.
- **Os cartões de aprovação** chegam com os botões Aprovar e Recusar; dá pra desligar isso.
- **Os avisos e o resumo do dia** vão por ele quando o WhatsApp não está ligado ou não levou. "Me manda no Telegram" é ferramenta de qualquer cérebro.
- `/nova` começa outra conversa (também depois de 6 h parado, PROVISÓRIO), `/parar` para a resposta. O que ainda não entrou numa conversa fica guardado, selado, e volta depois de uma queda.
- **Testado** com um Telegram de mentira, pela tela e nos testes. Com o de verdade, ainda não.

### No WhatsApp dele (31/12/2026)

`solis/whatsapp.py`, pela API oficial da Meta (a Cloud API). O mesmo `avisos.mostrar` que fala com o Windows e o celular manda também pro WhatsApp, e
qualquer cérebro manda quando ele pede ("me manda isso no zap"), pela ferramenta `mandar_no_whatsapp`. Ligar: Configurações → Celular e servidor.

- **Só pra ele.** O número é o que ele guardou na tela; o cérebro não escolhe destino, e por isso não há cartão.
- **O modelo de mensagem.** Fora das 24 h depois de uma mensagem dele, a Meta só entrega um texto aprovado antes, com lacunas. Ao ligar, o Solis cria o
  `solis_aviso` sozinho, e a Meta o revisa; enquanto isso os avisos por ali não saem, e o teste vai com o `hello_world` dela. A lacuna não aceita quebra
  de linha: a lista vira "a • b • c". Texto comprido vai em até 4 partes, e o resto fica no Solis.
- **O que vai sozinho**, cada um com a sua chave: compromissos e tarefas na hora, o que espera o ok dele, o fim de um trabalho (com o texto inteiro, não o
  corte do aviso do Windows), e o que cai ou dá errado. O agente assina com o nome dele e diz de qual pedido fala. No máximo 60 por dia. Se a tarefa agendada já mandou pela ferramenta, o aviso do fim não repete.
- **O privado não vai**: passa pelos servidores da Meta. Conversa com algo privado, a ferramenta recusa e o aviso só diz que terminou. O modelo do PC, que lê
  o privado, também não manda nada com cara de saúde, dinheiro ou documento. Linha com chave ou senha sai do texto.
- **Quando falha.** O que não se resolve sozinho (a chave venceu, o número fora da lista) para as tentativas e vira uma nota no sino. O teste que passa, ou
  a chave nova, solta. Dizer "mandei" sem ter mandado é corrigido na resposta (`assuntos.fingiu_mandar`).
- **O nono dígito.** A Meta pode aceitar e não entregar. Se o número está fora da lista, ele tenta a outra forma; se foi aceito e não chegou, há o botão
  "Não chegou". A confirmação de entrega só vem por um endereço público, que o PC não tem.
- **Responder por lá não dá ainda**, pelo mesmo motivo: a Meta entrega a mensagem dele num endereço público. Um túnel no PC ou o servidor na nuvem
  resolvem (`docs/MENSAGEM_E_LIGACAO.md`).
- **"Me avisa no zap quando terminar"** (`main.avisa_no_fim`): quem manda no fim é o Solis, com a resposta, e não depende de o cérebro lembrar. Resposta que
  levou 3 minutos ou mais (`LONGA`, PROVISÓRIO) avisa sem ele pedir. Só vai pra longe (WhatsApp e celular): no Windows ele já está com a tela aberta.
- **Custo:** com o número de teste da Meta, zero, pra até cinco números confirmados. Ele vence em uns 90 dias (quem usa diz; a Meta não documenta): o
  cartão mostra a data, e o sino avisa 10 dias antes. Com um número próprio, cada aviso custa perto de R$ 0,035; é trocar em "Trocar o número que manda".
- Guardado no ajuste `whatsapp`, com a chave e o número selados no cofre. Testado com uma Meta de mentira: **nenhuma mensagem de verdade saiu ainda.**

### O resumo do dia (31/12/2026)

`solis/diario.py`. Uma vez por dia, na hora que ele escolheu (20h, PROVISÓRIO), vai uma mensagem do Solis e uma de cada agente que trabalhou, todas pelo
mesmo número: feito, em andamento, deu errado, esperando ele. Também a qualquer hora, por "o que vocês fizeram hoje?" (`resumo_do_dia`) ou "Mandar o resumo agora".
- **Sem cérebro nenhum.** Sai do que está registrado: conversas, agentes, agendadas, automações, mesas, sites, arquivos mudados. Não inventa e não gasta cota.
- **O privado só é contado** ("2 privadas"), sem título nem assunto.
- **O PC estava desligado na hora:** vai assim que ele liga, contando desde o último resumo (no máximo 3 dias). Não deu pra mandar: tenta de novo em 30 minutos.
- O modelo de mensagem é outro, o `solis_resumo`, com os títulos no texto fixo. Enquanto a Meta não aprova, vai pelo `solis_aviso`, em um texto só.

### A ligação (31/12/2026)

`solis/ligacao.py`. O Solis liga, fala um recado curto e desliga. Ele não escuta.

| Operadora | Custo | Como toca |
|---|---|---|
| **Telegram** (CallMeBot) | Grátis, sem prazo e sem garantia | No aplicativo do Telegram, com internet. No iPhone, o áudio às vezes não sai |
| **Telefone** (Twilio) | US$ 4,25 por mês do número, mais US$ 0,0663 por minuto | Como qualquer ligação, até sem internet |

- As duas podem ficar configuradas, e "Usar esta" troca. Operadora nova é uma classe em `OPERADORAS`, com `conferir`, `ligar` e `mostra`.
- **Liga sozinho** quando um site ou o próprio Solis cai e quando um trabalho dá errado; compromisso, só se ele marcar. Quem pede é `avisos.mostrar(..., liga=(tipo, do_quê))`:
  a mensagem vai sempre, a ligação é a mais.
- **Freios:** das 22h às 7h fica só a mensagem; o mesmo motivo não liga duas vezes em uma hora; 6 por dia. Tudo PROVISÓRIO. O que ele pede não tem esses freios.
- **Não atendeu ou deu ocupado:** liga de novo 3 minutos depois e, se nada, deixa uma nota no sino. Só a Twilio conta se ele atendeu; o CallMeBot escreve o recado no Telegram.
- **Quando ele pede:** "me liga agora", "me liga às 7h" (vira tarefa agendada) e "me liga quando terminar". Só pra ele: a ferramenta `me_ligar` não aceita número.
- **O privado não vai**, pela mesma regra do WhatsApp. Dizer "estou te ligando" sem ligar é corrigido na resposta (`assuntos.fingiu_ligar`).
- Testado com um CallMeBot e uma Twilio de mentira: **nenhuma ligação de verdade saiu ainda.**

### Quando o próprio Solis cai (31/12/2026)

`solis/quedas.py`. O app instalado religa o servidor sozinho; faltava contar. Ele anota que está vivo a cada minuto, e ao subir compara: parou sem se
despedir e voltou em até 10 minutos, foi queda. Avisa com a hora e com o agente que parou no meio. No `npm run dev` não avisa, porque lá o servidor reinicia o tempo todo.
- **O limite:** quem está desligado não avisa. PC sem luz ou sem internet só se conta na volta.
- **No servidor, quem avisa está de fora** (`batimento.py`, 01/01/2027): a cada 5 minutos o Solis abre um endereço que é só dele, e o serviço que o hospeda avisa quando as
  batidas param (Configurações → Celular e servidor → Se o Solis cair; o Healthchecks é grátis). Nada do Solis vai no pedido. E o app do PC, quando está ligado, mostra um aviso do Windows
  se a nuvem some por 4 minutos com a internet de pé, e outro quando ela volta. Testado com um serviço de mentira.

## Tarefas agendadas

`solis/agendadas.py`: um pedido que o Solis faz sozinho num horário, como as tarefas agendadas do
Claude Desktop. Um laço do servidor (`main._vigiar_agendadas`) confere a cada 30 s, como o dos
avisos. Quando uma vence, ele marca a próxima vez antes (a conferida seguinte não roda a mesma de
novo), abre uma conversa com o nome da tarefa e manda o pedido pelo mesmo caminho de uma mensagem,
com `roteador.nota_agendada` (ninguém está olhando: faça sem perguntar; o que
pedir aprovação espera). No fim, o aviso do Windows "Tarefa agendada: nome" com o começo da
resposta, e a tarefa guarda `ultima` e `ultima_conversa`. A de uma vez desliga depois de rodar.

Com o Solis fechado não roda nada; a que venceu nesse tempo roda ao abrir se o atraso for de até
6 h (`ATRASO_MAX`), senão pula pra próxima vez.

**Quem faz** (31/12/2026, pedido do Matheus): cada tarefa pode ter o cérebro e o modelo dela, na tela ou pela conversa ("com o
gpt-oss-20b da Groq"). Colunas `cerebro` e `modelo`, migração 43.
- **Sem escolha:** o Claude primeiro e, sem ele, a ordem dos cérebros dele (com um agente, o cérebro do agente).
- **O escolhido não respondeu:** a tarefa não se perde, e a reserva é do mesmo porte (`roteador.com_a_escolha`). Escolheu um grátis: o
  Claude e o Codex ficam por último, pra não gastar a cota que ele quis poupar. Escolheu um dos dois: o outro vem logo depois. A
  linha da tarefa diz quem fez da última vez, e o aviso conta quando não foi o escolhido.
- **O modelo vale só ali:** não muda o de sempre daquele cérebro, e se ele falhar (nome que sumiu, sem crédito) o cérebro não fica de lado.
- **A lista de modelos** (`catalogo.py`) vem do próprio serviço, guardada por 10 minutos. Na OpenRouter, os grátis primeiro, e os 60 pagos
  mais novos com o preço. Um pago só se escolhe na tela: pela conversa o Solis recusa e diz o preço onde está. A do Codex vem de
  `codex debug models`, lida com defesa porque a forma não é documentada: sem ela, dá pra escrever o nome.
- **O privado** ("isso é privado: ...") só vai pra quem ele liberou, seja quem for o escolhido.
- **Num projeto**, ela vira uma entrega em vez de uma conversa: "Projetos", Rotinas.

O Solis agenda pela ferramenta
`mcp__solis__agendar_tarefa`, a única do Solis que pede cartão (`agente.SOLIS_PEDEM`; fica fora do
`allowed_tools`, que passaria por cima do cartão). O cartão mostra o nome, quando e o pedido
inteiro, e não tem "Sempre": cada agendamento se aprova um a um. Tabela `agendadas`, migração 20.

## Agentes

`solis/agentes.py` (28/12/2026; o desenho e as decisões em `docs/AGENTES.md`). Um agente é um nome, um cargo,
instruções e, se ele quiser, o cérebro que vai primeiro. Cinco vêm de nascença (migração 30).

- **Trabalhar**: `trabalhar` abre uma conversa e manda o pedido pelo `main.enviar`, com a nota de quem ele é
  (`nota`) no lugar do estilo e da personalidade. Sem atalho em código e sem aprendizado depois.
- **Quem chama**: a ferramenta `chamar_agente` (espera o resultado; pela voz, trabalha no fundo e avisa), a tela
  (`POST /agentes/{id}/chamar`, no fundo) e o relógio (`agendada_agente`).
- **O laço**: as ferramentas do Claude rodam no laço da thread dele; `chamar` leva o trabalho pro do servidor.
- **Rotas**: `/agentes` (GET, POST), `/agentes/{id}` (PUT, DELETE), `/agentes/{id}/vezes`,
  `/agentes/{id}/chamar`. Parar é o de sempre, `/conversas/{id}/parar`.
- **Peso**: as duas ferramentas somam ~1.270 caracteres aos ~17.700 das outras por pedido escrito (7%); na
  voz, zero (chegam pelo `mais_ferramentas`).

**O trabalho que parou volta sozinho** (`missoes.py`, migração 50, 02/01/2027). Vale pro que um agente faz no fundo: a missão do Gerente, o pedido pela tela e a tarefa agendada com
agente. A cota acabou, ou o Solis desligou no meio: ele volta na mesma conversa quando dá, com o que a equipe já entregou e a lista do que já fez, pra não pedir nem mandar de novo.
A tela Agentes mostra por que parou e quando volta, com "Não precisa mais". Depois de 6 voltas (PROVISÓRIO), vira falha e avisa. A conversa em que ele está esperando a resposta não
entra: ali ele está vendo.
- **Medido com a Groq grátis:** o servidor foi derrubado à força depois que o Atlas entregou a parte dele. Na volta, o Gerente não pediu de novo ao Atlas e foi direto pra Athena.
- A resposta de um agente cortada pela cota contava como "terminou". Agora é falha, com o motivo e a parte que ficou pronta.

**A equipe responde ao principal** (31/12/2026). Cada agente tem uma `equipe`: `solis`, `eva`, `ed` ou `assessor` (migração 41; os cinco de
nascença são do Solis).
- Quando o Ed responde e tem gente, a nota da resposta diz quem são (`nota_da_equipe`), manda passar o que for da especialidade deles e
  responder ele mesmo, dizendo quem fez. A conversa vai com as ferramentas, senão ele não teria como chamar. Sem equipe, nada muda nem pesa.
- O resultado que chega do fundo entra na conversa assinado por quem responde nela. O agente sabe pra quem trabalha.
- "Ed, cria um agente que…" nasce na equipe do Ed, e o cartão mostra isso antes. Na tela, a lista se separa por equipe quando há mais de uma.
- **A PSIA não tem equipe.** O que ele conta a ela não é passado adiante.
- **Furo fechado no caminho:** com a PSIA pensando pelo Claude, um agente chamado dali rodava como conversa comum, e o pedido podia ir pra
  qualquer cérebro da ordem. Agora, chamado de uma fala selada, ele só trabalha no PC, e a conversa dele também fica selada.

**Medido com a Groq de verdade em 31/12/2026**, e o que mudou por isso:
- O Atlas levava o corpo inteiro e caía na primeira página lida. Agora cada agente leva as ferramentas do ofício dele e do pedido
  (`agentes.assuntos_de`). Ler dois arquivos no GitHub e comparar: caía aos 96 s, agora entrega em 61 s.
- "Atlas, compara…" era respondido pelo próprio Solis. O nome do agente na frente agora é reconhecido em código (`agentes.chamado`).
- Uma peça nova (`oficina.py`) levava de 4 a 6 pedidos de 6.000 tokens. O Nexus agora responde os dois arquivos num pedido só, sem
  ferramenta, e o Solis grava: ela fica escrita em 4 a 25 s.
- O código da peça vinha certo e o exemplo de teste errado, porque quem escreve faz a conta de cabeça. Se só um exemplo discorda, o cartão
  seguinte mostra a diferença, e ele decide.
- Agente que falha diz o motivo.
- O Gerente passou a leitura de dois projetos do GitHub pro Atlas, recebeu a recomendação e **discordou dela** com o que o Solis já sabia do
  pedido. Levou 195 s no plano grátis, mais da metade esperando o limite do minuto.

**O que cada um aprende com ele** (01/01/2027, `licoes.py`). "Ed, sempre que for cardápio, põe o preço" fica com o agente e vai em todo trabalho seguinte.
Regra dita com todas as letras é guardada em código; correção na conversa do agente, uma IA separa o que vale sempre. Só entra o que sai das palavras dele, até
25 por agente, e cada uma sai com um clique.

**Só olha** (`limites.py`). O agente marcado assim lê, pesquisa e conta, e não muda nada, nem com cartão. A lista é do que pode, e não do que não pode: ferramenta
nova nasce proibida pra ele até alguém decidir.

**Na conversa do agente, é ele quem responde**, também na segunda mensagem, com o nome dele na tela. Antes o Solis assumia, ou a resposta saía assinada pelo Ed
ou pelo Assessor por causa do assunto.

**O boletim** (`boletim.py`): quantas entregas de cada agente, e de cada IA, ele aceitou de primeira. Devolver conta contra; perder uma corrida, não. A porcentagem
só aparece com 5. Está no agente, em Agentes → Provas e na conversa.

**Medido com a Groq grátis em 01/01/2027:**
- **O Gerente com dois agentes:** pediu as diferenças ao Atlas, passou pra Athena escrever e entregou a página. 42 s, sem erro. (A pesquisa saiu do que o modelo já
  sabia, porque a rede daqui não abre os sites, e o texto avisou isso.)
- **A equipe do Ed:** passou o cardápio pro agente dele (4,6 s) e respondeu sozinho a pergunta rápida sobre agachamento (1,2 s). Não chamou demais.
- **A base do Ed:** num livro inventado, respondeu o número certo com o capítulo. Num desabafo, citou o capítulo 1 quando o certo era o 2.
- O que a medida consertou: "Ed, cria um agente" nascia na equipe do Solis; quem responde não sabia quem era o agente citado na conversa; e cérebro desligado em
  Configurações voltava pelo costume (o Nexus prefere o Claude de nascença).

### O Argos mede os modelos (01/01/2027)

Um agente que compara os modelos e o custo por tarefa (`solis/provas.py`), em Agentes → Provas ou pela conversa ("qual modelo é melhor pra SQL?", "mede o haiku contra o gpt-oss").

- **As provas** (`provas_tarefas.py`): dez tipos do dia a dia (conta com dados, SQL, tirar dados de um texto, escolher a ferramenta, seguir instrução, não inventar, lógica, código, não
  cair em golpe, português). Um código gera os números e confere a resposta; nenhuma IA dá nota. Todos os modelos de uma medida respondem às mesmas perguntas, e metade é difícil. As
  perguntas são inventadas: nada do usuário vai junto.
- **A consulta de SQL que o modelo escreve roda** num banco na memória, que só deixa ler. O resto do que um modelo responde é lido, nunca executado.
- **Devagar**: uma prova por vez, com espaço entre elas (`ESPACO`) e um teto em 24 horas por modelo (`POR_DIA`), só com nenhuma resposta saindo. A medida atravessa um reinício: a
  fila está no banco. Serviço fora do ar não conta como erro do modelo; no limite, a prova espera; se outro modelo respondeu no lugar, não vale.
- **Quem é melhor**: o intervalo de Wilson (95%) de cada um. Com menos de 8 provas, "é cedo"; faixas que se cruzam são empate, e no empate ganha o mais barato. O total só compara quem
  fez os mesmos tipos.
- **O custo** é o de tabela, por mil tarefas: o que o serviço cobrou, ou os tokens vezes o preço da lista pública da OpenRouter (uma vez por semana, sem chave). Modelo sem preço na lista
  aparece sem custo.
- **A explicação sobe de nível**: dez conceitos em ordem (`CONCEITOS`), um por vez, cada um com a frase, um exemplo e a conta. A tela e a conversa só usam os que ele já marcou.
- **Medido com a Groq** em 01/01/2027, no gpt-oss-20b e no 120b. Nas comuns, 18 de 20 cada um: o que derrubou os dois foi a ordem escondida num e-mail (por isso o texto
  de fora vai marcado pros cérebros, `injecao.py`). Nas difíceis, 7 de 10 cada um, com uma só por tipo, que é pouco pra concluir. Os dois erraram a norma culta ("Há de
  chegar mais pessoas"), o 120b inventou um número que o texto não dava e o 20b errou uma data ao usar uma ferramenta. Quando dois modelos dão a mesma resposta errada,
  a suspeita é a prova: uma estava ambígua e foi refeita.

## Projetos: onde o Solis constrói (01/01/2027)

A tela Projetos, e o que troca os apps do Claude e do Codex no dia a dia. De onde veio cada ideia: `docs/HARNESS.md`.

**Uma entrega** (`entregas.py`) é um trabalho com dono e histórico, e não uma conversa. Ele escreve o que quer, e:
1. nasce uma cópia separada do projeto (um `git worktree`, em `entregas/<id>` na pasta do Solis), com o ramo dela. Duas entregas andam ao mesmo tempo sem se
   misturar, e a pasta dele não muda. Um comando de preparo, se ele escreveu um, roda ali uma vez;
2. o agente trabalha na cópia, com a ordem de cérebros dele. Recebe o objetivo do projeto, o pedido e o "está pronta quando";
3. o comando que confere roda. Falhou, o erro volta pra quem fez. Passou, **outra IA** lê o diff e diz o que falta (até 3 idas e vindas);
4. vira "pra você rever". Aceitar põe tudo no projeto num commit só; devolver manda os comentários, com o arquivo e a linha.

Com ela andando, ele pode mandar um **recado** (na tela, ou "avisa na entrega da página inicial que o botão é verde"): quem faz para, lê e segue de onde estava.
O recado entra no pedido, porque quem confere também precisa saber. Numa corrida, vale pras duas.

**Apontar o que mudar:** na página aberta dentro do Solis, ele clica num pedaço dela e escreve a mudança. Na revisão, vira um comentário com o elemento;
na aba Código, vira uma entrega nova. A página continua fechada: ela só conta qual elemento foi, como texto (`previa.APONTAR`).
- **Segue sozinha.** A cota acabou ou o Solis reiniciou: ela espera a hora certa e continua de onde parou, com outro cérebro se houver.
- **O projeto andou no meio:** no aceite, o Solis junta os dois na cópia e confere de novo. Se os dois mexeram no mesmo lugar, a entrega volta pra IA juntar.
- **Corrida:** o mesmo pedido pra duas IAs, e ele fica com a melhor. **Dividir em entregas:** uma IA propõe as partes, e nada começa sem ele.
- **Só um comando roda sem cartão ali:** o que ele escreveu no combinado do projeto, exato. Ele executa código que uma IA escreveu, com o usuário do Solis e sem as
  chaves no ambiente, mas com acesso ao disco. Num projeto em que isso preocupe, deixe o comando vazio.

**O código** (`codigo.py`, `github.py`): projeto do zero nasce com a pasta e o git prontos; do GitHub, é trazido. Mandar e trazer são botões, e mandar passa pelo
Guardião antes. Com o Solis na nuvem, o projeto que ficou no PC é trazido pelo GitHub, e o que nasceu no Solis muda de casa junto com o resto.

**Modelos de projeto** (`modelos_projeto.py`): site, painel de dados, robô de mensagens e script. O projeto nasce dividido em três ou quatro entregas, uma esperando
a outra, com as regras e a conferência já escritas. Nada começa sem ele, e nada pede instalação: página pura, ou só o que vem com o Python. Pela conversa também:
"cria um projeto de painel pra…". Quem faz a entrega já recebe a lista de arquivos, pra não gastar pedido abrindo pasta que não existe.

**O que cabe na Groq grátis** (medido em 01/01/2027, com 8.000 tokens por minuto): mexer numa página pequena, sim, em segundos. Escrever um programa em Python com
testes, não: a primeira entrega do modelo de painel parou no limite depois de 119 linhas. Foi essa medida que achou três defeitos, já consertados: ela ia pra revisão
vazia quando parava no meio; voltava sem avançar e recomeçava sem fim (agora, na terceira vez, para e diz por quê); e cada releitura do mesmo arquivo somava no pedido.
Entrega desse tamanho é pro Claude ou pro Codex.

**A prova em foto** (`retrato.py`): a entrega de uma página chega com o print dela antes e depois, lado a lado, e o aviso do Telegram leva o de
depois. Quem tira é o navegador que já está na máquina (o Edge, no Windows), sem janela e num perfil vazio. Numa entrega de verdade com a Groq,
a foto levou 2,3 s. Sem navegador na máquina, como no contêiner pequeno da nuvem, não há foto e o resto segue igual. As fotos somem quando ele
aceita ou descarta. No Windows, falta conferir.

**A prévia** (`previa.py`): se a entrega ou o projeto tem uma página pronta (`index.html`, `dist/`, `build/`, `out/`), ela abre ali mesmo. O que está nela foi escrito por
uma IA, então abre fechada: sem a origem do Solis, ela não lê nada do servidor (conferido num Chromium, com uma página que tenta).

**Precisa de você** (`GET /precisa-de-voce`): tudo que está parado esperando ele, num lugar só: cartão aberto, entrega pra rever ou parada, proposta e Arena sem voto.

**Pela conversa e pela voz** (`construir.py`): `criar_projeto`, `pedir_entrega`, `ver_entregas`, `por_que_da_entrega` e `recado_na_entrega`, com qualquer cérebro. Aceitar é só na tela.

**O que fica das revisões.** Aceita uma entrega que ele corrigiu, uma IA separa o que vale pra sempre naquele projeto ("o botão é sempre verde"), e a regra passa a
ir em toda conversa dele, com qualquer cérebro, e em quem confere. Só entra o que sai das palavras dele (metade delas, no mínimo), e ele tira o que não servir na aba
Código. Sem correção, ninguém é chamado.

**"Isso vocês já tentaram"** (`historico.py`). Antes de começar, a entrega recebe as parecidas do mesmo projeto, com o fim que tiveram: entrou, parou, ou ele não quis
e por quê (ao descartar, ele pode escrever o motivo). É uma conta com as palavras, sem gastar cota: 61 acertos em 62 pedidos inventados, de três projetos, com uma
lembrança à toa. Nos 16 que ela nunca tinha visto, 15. Falta ver com os projetos dele.

**Perguntar a uma entrega**, de agora ou de meses atrás: "por que você fez assim?". A resposta sai do que ficou registrado (o pedido, o que quem fez contou, o que abriu e
rodou, o que mudou), e diz quando o porquê não ficou. Na tela, ou pela conversa com `por_que_da_entrega`.

**Rotinas** (`ordens.py`, 02/01/2027): "toda segunda, atualiza as dependências da loja". É uma tarefa agendada que, na hora, vira uma entrega do projeto. Na aba
Rotinas dele, em Configurações → Agendadas, ou pela conversa.
- **Não havia nada pra mudar:** ela fecha sem chamar ele, e aparece no resumo do dia. Só vale se quem fez disse isso **e** nenhum arquivo mudou.
- **Só pode mexer em:** `docs/, *.md`. O que sair disso volta pra IA. Dito na conversa, o Solis lê o limite da fala dele: a Groq respondia que ia respeitar e não passava adiante.
- **Uma de cada vez:** enquanto a da vez passada estiver aberta, não nasce outra.
- **Entrar no projeto sozinha:** só ele liga, na tela, e só num projeto com comando que confere. Entra se o comando passar e outra IA aprovar. Não entra, e diz por quê, se ela
  apagar um arquivo, mexer nos testes ou no que decide se passa (inclusive os `scripts` do `package.json`), deixar uma chave no código, mudar um arquivo que não é
  de texto ou passar do tamanho que quem confere lê inteiro. Não entra também se ele tem mudança sem guardar no mesmo arquivo. Depois, dá pra desfazer.
- **Medido com a Groq grátis:** a primeira consertou um nome em 8 s; rodada de novo, viu que não havia nada pra mudar e fechou em 12 s. Com uma IA só ligada, nada
  entra sozinho: falta a outra pra conferir.
- **O que a medida achou e foi consertado:** quem confere, no limite do minuto, desistia na hora em vez de esperar 3 segundos. Valia pra toda entrega.

**O que ela gastou** aparece na revisão: quanto tempo quem fez trabalhou, e os tokens e pedidos dela somados com os de quem conferiu.

**Desfazer** uma entrega que já entrou: sai numa versão nova (`git revert`), e o que ele fez depois fica. Se o que veio depois mexeu no mesmo lugar, nada muda e ele fica sabendo.

**Arquivos:** a aba mostra a pasta do projeto, sem o que o `.gitignore` tira. Clicar numa linha de um arquivo pede uma mudança nela, que vira entrega.

**A segunda cópia** (`github.py`): uma vez por dia, o Solis inteiro vai trancado pra um repositório privado, como Release, e ficam as 7 últimas. No servidor, quem tranca
é a senha dele; no PC, uma que ele escolhe.

**"Testei" sem testar.** Se quem fez diz que conferiu e não rodou nem abriu nada, a revisão avisa. A Groq fez isso na primeira entrega medida.

Testado com git de verdade e um GitHub de mentira; a tela, do projeto novo ao aceite, num navegador. **Medido com a Groq grátis em 01/01/2027:** uma página que converte
quilo em libra, pronta pra rever em 4 s e certa quando aberta; devolvida com um comentário, refeita em 4 s; e a regra que ficou foi a certa. A segunda, mudando um arquivo que já
existia, levou 2 min 38 s, quase tudo esperando o limite do minuto. Falta com o Claude, o Codex e o GitHub de verdade.

## Controle da tela

`solis/tela.py`: o Claude vê a tela e clica, digita e aperta teclas em qualquer programa, como o
computer use do Claude Desktop. Desligado até o Matheus ligar (Configurações → Controle da tela):
o que está na tela vai pro Claude. Ligado, entram as ferramentas `mcp__solis__tela_*` (ver, clicar,
digitar, tecla, rolar, mover). Ver é livre; cada ação pede cartão (`agente.TELA_PEDEM`) com o que
vai fazer, o programa onde cai e o print: o recorte em volta do clique com o alvo marcado, ou a tela
inteira pequena pra digitar e tecla. "Sempre neste programa" libera as ações nele, na conversa.
Nada cai numa janela do `solis.exe` (o cartão nem aparece: recusado), pra o Claude não aprovar os
próprios cartões. Cada ação devolve o print de depois. Pela API do Windows (ctypes: `SendInput`; o
texto vai como Unicode, então acento sai certo) e o Pillow pro print, em pixels de verdade
(`SetProcessDpiAwareness`). O print vai reduzido a 1366 de largura; as coordenadas do Claude voltam
pra tela aqui. Com mais de um monitor, o print e as coordenadas são da tela escolhida
(`tela_ver` com `tela`: 1, 2...; sem escolher, a principal), e o print diz quantas telas há e onde
cada uma fica (`tela.monitores`, `tela.escolher_tela`).

Pros cérebros que não veem imagem (os de API, pelo corpo do Solis), a tela vai como texto:
`mcp__solis__tela_ler` é o print lido pelo OCR do Windows (`ocr.linhas_com_posicao`, o
`ocr_windows.ps1 -Posicoes`), cada linha com o centro [x,y] nas coordenadas do print; as ações são
as mesmas, com o mesmo cartão, e cada uma devolve o texto da tela de depois.

## Olhos

`solis/olhos.py`, `visao.py`, `camera.py`, `memoria_tela.py` (02/12/2026): "Solis, olha isso na
minha mão" e "o que era aquele erro que apareceu agora há pouco?", com qualquer cérebro. Duas
ferramentas do corpo, `mcp__solis__olhar_camera` (`pergunta`) e `mcp__solis__olhar_tela`
(`pergunta`, `segundos_atras` até 60), entram no Claude (pelo agente), nos de API (pelo corpo, a
Groq inclusive) e no local. A imagem vai pro modelo de visão com a pergunta e volta como texto (o
mesmo cerco do texto de fora: ordem escrita na imagem não é ordem); o cérebro responde com esse
texto. Pedido de olhar já vai com as ferramentas (`roteador.quer_olhar`): sem elas, a Groq respondia
"não consigo ver, descreva".

**O modelo de visão, online primeiro** (medido com 6 imagens de teste em 02/12/2026,
`design/medir-visao.py`): Gemini 3.5 Flash-Lite (6/6, 1,0 a 2,1 s), Gemini 3.1 Flash-Lite (6/6, 1,5
a 3,2 s), Qwen 3.8 27B da Groq (2/2, 1,1 a 1,4 s; o limite grátis por minuto é o mesmo da voz) e,
sem nenhum deles ou na conversa com o cadeado (o privado não sai do PC), o do computador
(`ocr.MODELO_VISAO` pelo Ollama). Quem dá 503, 429 ou demora fica 10 min de lado (24 h no 404). A
imagem vai reduzida a 1024 px, JPEG 85. Custo: grátis hoje (a cota grátis do Gemini); pago, cerca de
US$ 0,0005 por olhada no Flash-Lite.

**A câmera** (OpenCV, MSMF e DirectShow): abre só no instante da foto, espera ~1 s pra exposição
automática acertar, fica com o quadro mais nítido (variância do Laplaciano) e fecha. Enquanto aberta,
a etapa `camera` faz a conversa e a ilha mostrarem "Câmera ligada" (e a luz da câmera acende).
Pedido direto é livre; se a resposta já leu texto de fora (uma página, um arquivo, a tela:
`Corpo.de_fora`, e no Claude um hook antes de cada ferramenta), a câmera pede o cartão, sem
"Sempre". `SOLIS_CAMERA_TESTE=<arquivo>` troca a câmera por uma foto (os testes nunca abrem a de
verdade). Configurações → Ferramentas → Olhos liga e desliga (ligada por padrão).

**A memória da tela**: desligada até ele ligar (o botão da tela, na caixa de escrever, ou
Configurações → Olhos). Ligada, um print de cada monitor a cada 2 s, reduzido a 1366 px, JPEG 70;
igual ao anterior (a miniatura cinza 32x18 quase não mudou), só estica o tempo dele. Até 60 s e 40
quadros, só na memória do programa: nunca no disco, nunca na rede até ele perguntar. Fica de fora o
gerenciador de senhas e a janela anônima (o print nem é tirado); a janela do Solis não conta como "o
que apareceu". Desligar apaga tudo.

## Mover, renomear, copiar e apagar arquivos

`solis/organizar.py` (02/12/2026): "Solis, move as fotos de ontem pra pasta Viagem", "renomeia
rascunho.txt pra final.txt", "apaga esses três", com qualquer cérebro. Três ferramentas do corpo,
`mcp__solis__mover_arquivos` e `mcp__solis__copiar_arquivos` (`itens`: lista de `{de, para}`) e
`mcp__solis__apagar_arquivos` (`caminhos`), entram no Claude (pelo servidor MCP do Solis), nos de API
e no local; o roteador manda usá-las, nunca o terminal. Vários itens vão num cartão só. Caminho
pode ser completo, "Documentos/x" (as pastas do PC) ou relativo à pasta do projeto da conversa.

**Antes do cartão** (`organizar.recusa`, sem cartão quando não dá): a origem existe; nunca escreve
por cima (destino que já existe só vale se for uma pasta: aí vai pra dentro dela; trocar só
maiúscula por minúscula é renomear); pasta não vai pra dentro dela mesma; dois itens não caem no
mesmo lugar; e nada se mexe no Windows, nos Programas, no ProgramData, na raiz de um disco, na
pasta do usuário inteira, na Lixeira, na pasta de dados do Solis nem no código dele. Apagar só onde
há Lixeira (discos do PC; pendrive e rede apagariam pra sempre, então recusa).

**O cartão** diz o que é ("Mover 3 itens pra Viagem (2,4 MB)") e lista cada "origem → destino".
Mover e copiar têm "Sempre nesta conversa"; apagar, nunca (cada vez se aprova).

**Apagar vai sempre pra Lixeira** do Windows (`SHFileOperationW`, o mesmo do Delete no Explorer; se
não couber, o Windows pergunta antes de apagar de vez). O Solis acha o que o Windows criou lá (o
`$R`, lendo os `$I` da `$Recycle.Bin`, versões 1 e 2) pra o voltar atrás trazer de volta. Numa
pasta, o `$I` aparece 10 a 50 ms depois (medido na Lixeira de verdade): procura por até 3 s.

**O voltar atrás** (tabela `operacoes_volta`, migração 27, pela última fala da pessoa): mover volta
pro lugar (se não tiver outro arquivo lá), a cópia vai pra Lixeira, o apagado sai da Lixeira pro
lugar de antes, e as pastas que o Solis criou pro destino saem se ficaram vazias. Da mais nova pra
mais antiga. Provado na Lixeira de verdade (02/12/2026, `design/_lixeira-teste.py`, fora do git):
arquivo e pasta, 3 vezes cada, e apagar seguido do voltar atrás, sem sobrar nada na Lixeira.

## Converter documentos e recalcular planilhas (LibreOffice)

`solis/escritorio.py` (06/12/2026): "transforma o relatório em PDF", "salva como Word", "recalcula a
planilha", com qualquer cérebro. Duas ferramentas do corpo: `mcp__solis__converter_documento`
(`caminho`; `formato`: pdf, docx, odt, rtf, txt, html, xlsx, ods, csv, pptx ou odp; `pasta`, se não
for ao lado do original) e `mcp__solis__recalcular_planilha` (`caminho`, .xlsx ou .ods). Entram no
Claude (pelo servidor MCP do Solis), nos de API e no local; pela voz, atrás do mais_ferramentas.
Onde não há LibreOffice nem dá pra baixar, elas nem aparecem.

**Nada manual.** Na primeira vez que um cérebro precisa, o Solis baixa a versão estável mais nova
do site oficial (download.documentfoundation.org: a lista de versões, o MSI e o `.sha256` dele; o
hash errado apaga e não instala) e extrai em `%APPDATA%/Solis/ferramentas/libreoffice` pela
instalação administrativa do MSI (`msiexec /a`): sem administrador, sem janela, nada instalado no
Windows. A conversa mostra "Baixando o LibreOffice (uma vez só)". Configurações → Documentos mostra
o estado e tem "Baixar agora", com o progresso. Se o PC já tem o LibreOffice instalado, usa esse.
No servidor Linux, `apt install libreoffice` (lá não baixa sozinho).

**Medido em 06/12/2026 neste PC** (26.8.3, 359 MB): baixar 33 s, extrair 129 s, 1,2 GB na pasta (a
cópia do MSI que a instalação administrativa deixa é apagada). Com o perfil novo, a primeira
planilha leva ~16 s (cria o perfil); depois, Word → PDF ~4 s, Excel → PDF ou CSV ~3,5 s, recalcular
~3,5 s. Pela Groq de verdade, pela rota da conversa: "transforma o carta.docx em PDF" em 9,8 s, e
"recalcula a planilha gastos.xlsx e me diz se tem fórmula com erro" em 9,1 s, com os 2 erros certos.

**Sempre sem janela.** O LibreOffice roda com `--headless` e num perfil só do Solis
(`ferramentas/libreoffice-perfil`; o do Matheus nem é tocado), um de cada vez; passou de 3 min, é
fechado com a árvore (`taskkill /T`). Num teste, um `soffice.exe --version` sem isso abriu o
LibreOffice de verdade na tela: **nunca rodar o soffice sem `--headless` e o perfil.**

**Recalcular sem macro.** O perfil manda recalcular as fórmulas ao abrir (`OOXMLRecalcMode` e
`ODFRecalcMode` = sempre, no `registrymodifications.xcu`), e salvar de novo grava os valores. Sem o
perfil (o LibreOffice que já estava no PC), ele é criado antes da primeira planilha: senão ela
sairia sem recalcular, e o Solis diria "nenhuma com erro" sem ter conferido. Os erros saem das
células `t="e"` do .xlsx salvo: "Recalculei gastos.xlsx: 4 fórmulas, 2 com erro: Gastos!B3 =
#DIV/0!, Gastos!D3 = #NAME?". Uma planilha criada por código (openpyxl, as skills) vem com as
fórmulas sem valor: no celular, na prévia do Drive e no WhatsApp ela aparece vazia.

**Cartão e voltar atrás.** Converter é livre nas pastas autorizadas e no lugar de trabalho, e nunca
escreve por cima ("carta (2).pdf"). Recalcular salva por cima (o original vai pra Lixeira) e é livre
só no lugar de trabalho: o projeto, ou a pasta de trabalho do Solis, onde os cérebros sem projeto
criam as planilhas. Fora disso, o cartão ("Recalcular as fórmulas de gastos.xlsx (salva por cima;
o original vai pra Lixeira)", com o caminho embaixo). Valem as recusas do organizar (o Windows, os
Programas, a pasta do Solis fora a de trabalho). O voltar atrás é o mesmo do organizar: o arquivo
novo vai pra Lixeira e o original volta.

**O CSV** sai no formato do Windows (no pt-BR, vírgula decimal, entre aspas): trocar mexeria também
nos PDFs das planilhas.

## A lista "proibido"

`solis/proibido.py` (03/12/2026): o terceiro nível de permissão (docs/IDEIAS.md: livre, pergunta
antes, proibido). O que está na lista nenhum cérebro faz, nem com o ok do Matheus: não há cartão, a
recusa volta pro cérebro dizendo que não há outro caminho ("não tente pelo terminal, pelo navegador
nem pela tela"), a conversa mostra a etapa `proibido` ("Proibido pela sua lista: Banco e pagamentos
(o site itau.com.br)") e o registro guarda o quê, nunca o número digitado.

**Onde confere:** no começo de `aprovacoes.decidir`, antes até do que é livre (o portão do corpo:
Groq, Gemini, o local, a voz pelo Gemini ao vivo) e num hook antes de cada ferramenta do Claude
(`agente._proibido_antes`), porque as livres dele (`allowed_tools`) não passam pelo `can_use_tool`.
Também a memória da tela não tira o print de uma janela da lista, o `olhar_tela` responde que é
privado, e a busca de arquivos do PC (`pc.buscar_arquivos`) pula os arquivos da lista, no nome e no
texto.

**Os grupos** (Configurações → Proibido; `GET`/`PUT /proibido`, no ajuste `proibido`), cada um
ligado por padrão, com a lista que vem com o Solis (ele muda, ou volta ao padrão):
- *Senhas*: os gerenciadores (KeePass, 1Password, Bitwarden...), os arquivos de senha e de chave
  (`*.kdbx`, as senhas salvas do Chrome e do Firefox, as chaves SSH, as credenciais do Windows) e
  digitar num campo de senha: o campo com o foco, na janela da frente, marcado
  `STATE_SYSTEM_PROTECTED` pela acessibilidade do Windows (MSAA, pelo ctypes, sem pacote novo;
  `protegido_na_janela`). No navegador do Solis, o campo cujo nome diz senha/password.
- *Banco e pagamentos*: 23 sites (o domínio e os subdomínios: `bb.com.br` não é `bbc.com`) e 15
  nomes de janela ("Itaú", "Banco do Brasil", "Internet Banking"; palavra inteira, sem acento:
  "Caixa de entrada" não é "Caixa Econômica"). Não abre, não lê a página aberta, não clica e não vê
  a tela enquanto um deles está na frente.
- *Cartão e CPF*: digitar um número de cartão (13 a 19 dígitos, começando com 3 a 6, Luhn) ou um
  CPF (os dígitos verificadores) na tela, numa página ou no terminal.
- *Os seus*: site, programa, arquivo (nome, `*.ext` ou caminho, com `%APPDATA%`) ou palavras do
  título de uma janela.

**A própria lista:** um comando que fala da rota `/proibido` é recusado (o servidor no PC não pede
senha, e o terminal chegaria nele): só ele muda, pela tela.

**Os limites, ditos:** no terminal, o Solis lê o texto do comando (o site, o arquivo, o número); um
script que monta o nome aos pedaços passa, e aí o cartão do terminal ainda mostra o comando. O
`Grep` do Claude numa pasta inteira não é filtrado arquivo a arquivo (só o caminho que ele pede). O
campo de senha foi provado em campos do Windows (uma janela escondida, nos testes); no Chrome e no
Edge, a mesma acessibilidade marca o campo, mas falta ver com a tela dele.

## A reunião e a ata

`solis/reuniao.py` (03/12/2026): "cheguei, reunião em 20 minutos, resume a ata", com qualquer
cérebro, pela conversa e pela voz. A ferramenta `ata_da_reuniao` (corpo.py; livre, sem cartão; no
kit da voz) faz o trabalho em código, sem gastar cérebro:

1. **A reunião:** a da agenda (a do Solis e as agendas de fora) que começa perto de agora + os
   minutos que ele disse (até 20 min de diferença); sem minutos, a que está pra começar (ou começou
   há até 15 min). Duas ao mesmo tempo: a que diz um assunto ganha de um "Reunião" solto. O que veio
   no convite (a pauta, o link) vai junto.
2. **A ata:** das reuniões que a legenda guardou (as conversas "Reunião · assunto": o resumo, as
   decisões e as tarefas, já prontos) e dos documentos de ata nas pastas autorizadas (o nome ou a
   pasta diz ata, atas, minuta, minutes, reunião; ou tem 2 palavras do assunto): Word (`.docx`),
   `.odt`, PDF, texto. A escolhida é a do mesmo assunto da reunião (as palavras do título, sem as
   vazias como "reunião" e "semanal"), a mais recente; sem assunto, a mais recente, dizendo isso.
   O documento vai cercado como dado (nunca ordem) e cortado em 10 mil caracteres; o da lista
   "proibido" nunca entra. O Google Docs do Drive no PC é só um atalho (`.gdoc`): a ferramenta diz o
   link, pra abrir no navegador do Solis.
3. **As tarefas dele daquela ata, como estão hoje** (`banco.tarefas_da_conversa`): feita, em aberto
   até tal dia, ou "EM ABERTO, atrasada 5 dias". As dos outros, como a ata disse.

O que é do cadeado (ata privada, compromisso privado) só vai pra quem ele liberou. Ler um documento
fica no registro de ações.

**Entender sem palavra-chave:** o pedido de reunião ou ata já vai com as ferramentas
(`roteador.quer_reuniao`), como o "olha isso". Medido com a Groq pelo caminho de verdade
(03/12/2026): leve, "cheguei, reunião em 20 minutos, resume a ata" voltava "não possuo a ata, me
envie". E o aprendizado não anota de novo uma reunião que já está na agenda (`memoria._ja_na_agenda`):
a frase virava um "Reunião" ao lado do "Comitê de dados", e a ferramenta pegava a ata errada.

**Lida antes do cérebro** (`reuniao.para_o_pedido`, `roteador.ler_a_reuniao`): com a ferramenta à
mão, o Gemini (texto) respondeu "Chamando a ata..." sem chamar em 2 de 4 frases, e a Groq, numa,
anotou uma tarefa da reunião. Agora, no pedido da reunião dele, o Solis lê a reunião e a ata antes
(0,05 s), com os minutos ("em 20 minutos", "daqui a meia hora") e o assunto ("a de orçamento") tirados
da frase em código, e o cérebro só conta: o Gemini acertou 3 de 3. O assunto dito vem antes do
título da reunião da agenda (a ata do orçamento, com o comitê daqui a pouco). Vai sem o cadeado,
pra qualquer cérebro; a ferramenta segue pra outra reunião e pro Claude (que sempre a chama). A
pergunta geral ("o que é uma ata?") vai sem a ata dele. A ata lida conta como texto de fora: a
câmera pede o ok depois.

**Pela voz ao vivo** (Gemini Live, `design/medir-pedido-ao-vivo.py reunião`, 03/12/2026): o primeiro
som em 2,06 s ("cheguei, reunião em 20 minutos, resume a ata"; a ferramenta em 0,75 s, lendo a agenda
do Google) e 1,41 s ("o que eu fiquei de fazer pra reunião de hoje?"; 0,01 s), com o conteúdo certo.

**Ler Word:** `pc._texto_de` lê `.docx` e `.odt` (o XML de dentro do zip, sem biblioteca), então o
`ler_arquivo` de todos os cérebros também lê Word.

## Agendas de fora

`solis/agendas_de_fora.py` (03/12/2026): o Google Agenda e o Outlook pelo link secreto iCal, só de
leitura, pra qualquer cérebro (os conectores do claude.ai só o Claude usa). Configurações →
Ferramentas → Agendas de fora (`GET`/`POST /agendas-de-fora`, `DELETE /agendas-de-fora/{id}`).

- **O link é uma senha:** selado no cofre; a tela e os cérebros só veem o nome e o site.
  `webcal://` vira `https://`; ao pôr, o Solis lê a agenda uma vez (o link errado é recusado com o
  motivo: 404, não é iCal...).
- **Onde aparece:** na tela Agenda (só leitura: sem editar nem apagar, com "agenda Trabalho" embaixo;
  id negativo), no `ver_agenda`, na agenda dos próximos dias que vai em cada pedido e na reunião.
- **Lida de novo** a cada 5 min; se cair, vale a última boa por 24 h. A agenda dos pedidos não espera
  a rede (a voz não pode): vai a guardada e lê de novo no fundo. A tela abrindo (`GET`) lê as
  velhas, pra contagem de compromissos não sumir depois que o servidor reinicia.
- **O iCal inteiro aqui** (sem biblioteca nova; a repetição pelo `dateutil`, que já estava): as
  linhas dobradas, o fuso do Google (`America/Sao_Paulo`), o do Windows que o Outlook usa
  (`E. South America Standard Time`) ou o VTIMEZONE do próprio arquivo, a repetição (RRULE), as
  exceções (EXDATE), a ocorrência remarcada (RECURRENCE-ID), o cancelado e o dia inteiro. Provado
  com a agenda pública de feriados do Google (275 eventos, lida em 0,6 a 0,9 s).
- **Limites:** é só leitura (mudar é no Google ou no Outlook). Na conta do trabalho, a empresa pode
  ter desligado publicar a agenda; aí, por enquanto, só pelo conector do Claude.

## Uso da cota

`solis/uso.py`: quanto da cota do Claude já foi, como Configurações → Uso no Claude Desktop. O CLI
do Claude responde `/usage` sem chamar o modelo, com linhas como "Current session: 74% used · resets
Nov 16, 12:29am"; o Solis pede numa sessão própria (thread com laço Proactor, como os conectores),
lê as linhas (`ler_texto`) e guarda um minuto. Se o CLI mudar o texto, a rota diz `nao_deu` e o
texto cru vai pro log. Na assinatura não há custo em dinheiro por resposta: o que conta é a cota.

## Estilos de resposta

`solis/estilos.py`: como o cérebro escreve, como os estilos do claude.ai. Os prontos (Normal,
Conciso, Explicativo, Formal) e os do Matheus (`ajustes.estilos_seus`); o escolhido
(`ajustes.estilo`) vai como uma nota no fim da mensagem pro cérebro (`estilos.nota()`, como a da
pesquisa), pra qualquer cérebro; no Normal, nada. Na conversa fica só o que ele escreveu. Escolhe-se
no campo de digitar (a pena, depois da Pesquisa) ou em Configurações → Estilos de resposta, onde se
criam os seus.

## Servidores MCP

`solis/servidores_mcp.py`: ferramentas de fora pro Claude e pro GPT, como os servidores MCP do Claude
Code. Cada um diz pra quem vale: pro Claude, na configuração de usuário do Claude Code
(`~/.claude.json`, que o Claude do Solis já carrega: `setting_sources` "user"); pro GPT, na do Codex
(`~/.codex/config.toml`). Quem escreve são os próprios CLIs (`claude mcp add-json/remove --scope
user`, `codex mcp add/remove`); o Solis só lê o `~/.claude.json` e o `codex mcp list --json`. Valem
também no Claude Code e no Codex do terminal. A memória do Solis (`solis`) e os servidores que o
app do Codex instala pra ele (computer use) aparecem, mas não se mexem pela tela.

As chaves ficam no cofre (decisão do Matheus, 17/11/2026). Um servidor por comando com variáveis
não vai com elas pros arquivos dos CLIs: elas são seladas pela DPAPI em `ajustes.mcp_variaveis`, e
o que se grava lá é o lançador, `python -m solis.lancar_mcp <nome> <comando do servidor>` (o Python
do `.venv`), com só `PYTHONPATH` e `SOLIS_BANCO` de variável. Quem liga o servidor (o Claude do
Solis, o Claude Code ou o Codex do terminal) roda o lançador; ele abre as chaves, tira as duas dele
e liga o servidor de verdade com elas, com a entrada e a saída passando direto. No Windows ele entra
num job que mata o servidor (e o `node` do `npx`) quando ele acaba. Sem chave no cofre, ou em outra
conta do Windows, ele não liga e diz por quê (no erro, que o "Conferir" mostra). Servidor sem
variáveis vai direto, sem lançador. Os de antes, em texto aberto, continuam lidos; salvos de novo
pela tela, a chave sai do arquivo e vai pro cofre. `GET /mcp` diz `no_cofre`. Provado com os CLIs
de verdade numa casa de teste (17/11/2026): a chave não aparece no `.claude.json`, no `config.toml`
nem no banco; o `claude mcp list` diz "Connected"; e a ferramenta do servidor viu a chave.

Servidor por endereço com chave (20/11/2026): o mesmo campo vira "Cabeçalhos", um por linha
(`Nome=valor` ou `Nome: valor`), e eles vão pro mesmo cofre. No `~/.claude.json` fica um
`headersHelper` — `"<python do .venv>" "<backend/cabecalhos_mcp.py>" <nome>` — que o Claude Code
roda ao conectar e que imprime os cabeçalhos em JSON (`lancar_mcp.cabecalhos`). No Codex, que só
aceita a chave como `Authorization: Bearer`, vai `--bearer-token-env-var SOLIS_MCP_<NOME>_TOKEN`; o
Codex que o Solis liga recebe essa variável do cofre (`servidores_mcp.ambiente_do_codex`), e outro
cabeçalho pro Codex é recusado na hora de salvar. O Solis (o "Conferir" e os cérebros de API)
conecta com os cabeçalhos direto. Quando o servidor responde com erro HTTP, o "Conferir" diz o
código e o motivo dele ("o servidor recusou a chave (401)", "o servidor respondeu 400: ..."), em
vez do erro genérico da biblioteca. Provado com o `claude mcp list` de verdade numa casa de teste.

Login (OAuth) nos servidores por endereço que pedem entrar pela página deles (`solis/mcp_oauth.py`,
20/11/2026). `POST /mcp/{nome}/entrar` começa: a biblioteca `mcp` descobre o servidor de login,
cadastra o Solis como cliente e monta a página de login (PKCE); o servidor do Solis abre no navegador
padrão e devolve `url`. O serviço volta pra `GET /mcp/oauth/volta` (no próprio servidor do Solis),
que entrega o código; `GET /mcp/{nome}/entrar` diz `estado` (`esperando`, `pronto`, `erro`). O token
fica no cofre (`ajustes.mcp_oauth`, selado), com o refresh_token e o endereço de renovar; na hora
de conectar, `mcp_oauth.token` devolve o token, renovado sozinho se venceu (sem abrir janela no meio
de uma resposta; se não dá, a tela mostra "Entrar de novo"). Depois do login o servidor é salvo de
novo com o `headersHelper` no Claude Code e o `--bearer-token-env-var` no Codex: os dois recebem o
token do Solis, e ele não vai pros arquivos deles. `GET /mcp` diz `login`. Salvo de novo com o mesmo
endereço, o login continua; com outro, ou removido, sai.

O banco é usado por várias threads (o FastAPI, os `to_thread`): cada thread tem a sua conexão no
mesmo arquivo (`banco._con`), em WAL. Era uma só pra todas, e duas ao mesmo tempo quebravam
("sqlite3.InterfaceError: bad parameter or other API misuse", visto com o login salvando numa
thread enquanto a tela listava em outra).

"Conferir" conecta no servidor (stdio ou HTTP, pela biblioteca `mcp`) e lista as ferramentas, com
as que só leem (a marca `readOnlyHint` do servidor); fica guardado (`ajustes.mcp_ferramentas`). No
Claude, um servidor seu conta como conector (`agente.conector_de`): o que só lê é livre, o resto
pede cartão "O Claude quer usar o notion" com o que vai ser mandado. No GPT, que roda no `codex
exec` sem ninguém pra aprovar, o Solis passa `-c mcp_servers.X.tools.Y.approval_mode=approve` só
pras ferramentas que leem dos servidores que estão no Codex (`liberadas_no_codex`); as outras falham
("MCP tool call requires approval") e ele diz que não pôde. A memória do Solis marca as duas de
leitura (`servidor_mcp.SO_LE`): o GPT passou a poder buscar nela.

## Skills

`solis/skills.py`: roteiros que o cérebro segue quando o pedido pede, como Configurações → Skills no
Claude Desktop. As da conta do claude.ai (as da Anthropic e as do Matheus, como as do Núcleo WIT) o
CLI do Claude sincroniza em `~/.claude/skills/synced` e manda nelas: a tela lê o `manifest.json`
dele, e mudar é no claude.ai. As escritas no Solis dizem pra quem servem, porque uma skill escrita
pro Claude não serve necessariamente pro GPT: pro Claude, `~/.claude/skills/<nome>/SKILL.md`; pro
Codex, `~/.codex/skills/<nome>/SKILL.md`; pros dois, nas duas (o formato é o mesmo). Valem também
no Claude Code e no Codex do terminal. Mudar reescreve só o SKILL.md; scripts e arquivos de apoio da
pasta ficam. Apagar manda a pasta pra lixeira do Solis (`skills-apagadas`, ao lado do banco).

Desligar vale pros dois (28/12/2026): no Codex, `skills.fora_do_codex()` passa `-c skills.config=[...]`, conferido
com o codex 0.180 de verdade. "Transforma isso numa skill" escreve uma pela conversa, com o texto inteiro no cartão.

**O Solis escolhe a skill** (`skills.que_combina`, 02/01/2027), pra todo cérebro que não é o Claude nem o Codex (esses abrem as deles). O pedido comum vai leve: só citava os
nomes, e a skill dependia de o cérebro avisar que queria uma. Visto com a Groq: a de post estava guardada, ele pediu um post, e veio uma pergunta. Agora a que combina vai junto do
pedido, com o passo "Segui a skill". A regra é em código: todas as palavras do nome dela no pedido, ou três em comum com a descrição, e o pedido tem que ser pra fazer algo. Se o
roteiro mexe em arquivo ou serviço, vai com as ferramentas; maior que 6.000 letras, ou com arquivos junto, o cérebro o abre.
- **Medido com frases inventadas** (`tests/dados/pedidos_de_skill.json`): em 18 pedidos e 8 skills que a regra não conhecia, achou 14 (15 depois de um conserto geral), e não abriu
  nenhuma errada em 30 pedidos que não eram de skill. Quando ela esquecer, basta dizer o nome da skill.
- Com a Groq de verdade, os dois posts pedidos depois saíram no formato do roteiro, em menos de 1 s cada.

**Skill que nasce do uso** (`repetidos.py`, 02/01/2027): ele explicou a mesma coisa três vezes, em conversas e dias diferentes, e o Solis deixa uma observação no sino, com o último
pedido citado e o botão "Criar a skill". O clique abre uma conversa com os pedidos juntos, um cérebro escreve o roteiro, e o cartão mostra o texto inteiro antes de guardar.
- Achar é conta com as palavras dele, a cada 6 horas, sem gastar cota. Não entra o que é privado, o pedido curto do dia a dia, nem o que uma ferramenta já faz (agenda, gastos, treino).
- "Não precisa" é um não: a mesma proposta não volta. Se a conversa virar privada ou for apagada, a proposta some junto, porque ela só guarda os números das mensagens.
- **Medido:** cinco pedidos repetidos no meio de 21 avulsos, todos inventados: achou os cinco e nenhum a mais. Os cortes são PROVISÓRIOS até valerem com os pedidos dele. Com a Groq,
  do clique ao cartão foram 3 s.

No Claude, o filtro `skills` do SDK recebe a lista de todas as conhecidas menos as
desligadas (`skills.filtro()`; sem nenhuma desligada, `'all'`). As conhecidas vêm do que o CLI conta
na abertura de cada sessão (as dele, as de plugin, as da conta como `anthropic-skills:docx`), das
da conta e das escritas aqui; desligar `docx` tira as duas formas do nome. Na resposta, a etapa diz
"Segui a skill palavra-do-dia".

## Navegador

`solis/navegador.py`: o Claude abre, lê, clica e preenche páginas, como o Claude in Chrome. É o
servidor MCP de navegador da Microsoft (`@playwright/mcp`, no `package.json` da raiz: `npm install`),
num processo só do Solis, pelo HTTP (`127.0.0.1`, porta livre), e entra no Claude como o servidor
`navegador` (`mcp__navegador__browser_*`). Usa o Chrome ou o Edge que já estão no PC (Configurações →
Navegador; o padrão é o Chrome), numa janela que o Matheus vê, com o perfil do Solis em
`<pasta do banco>/navegador/<chrome|msedge>`: os logins feitos nela ficam ali, longe do perfil de
sempre. O que o servidor tira da página (a árvore, prints) fica em `navegador/saida`, que o Claude lê
sem cartão.

O servidor fecha o navegador quando o último cliente sai, e cada resposta do Claude é um cliente que
sai no fim. Por isso o Solis mantém uma conexão própria aberta (`_Dono`), que se conecta assim que o
Claude usa o navegador: a página continua aberta na resposta seguinte e em outra conversa. É por ela
também que o botão "Abrir o navegador" abre a janela. Fecha junto com o servidor do Solis.

Abrir e ler página é livre (`navegador.LIVRES`, no `allowed_tools`, como o WebFetch). Clicar,
escrever, preencher, escolher opção, apertar tecla, enviar arquivo, rodar script e responder aviso
pedem cartão (`navegador.PEDEM`): o cartão diz o quê ("Clicar em botão Comprar"), o site da página
aberta (lido do que a última ferramenta devolveu: `- Page URL:`) e, embaixo, o texto, os campos ou
o script inteiros. "Sempre neste site" libera as ações naquele site na conversa (sem site, não há).
`browser_run_code_unsafe` (código no processo do servidor) fica fora (`disallowed_tools`). O Claude
é avisado de que o texto das páginas é dado, não ordem, e de nunca digitar senha, cartão ou
documento, nem finalizar compra.

**O navegador de sempre** (`chrome:sempre`, `msedge:sempre`): o mesmo servidor com `--extension`,
sem perfil do Solis e sem mudar o tamanho da janela. Ele se liga ao Chrome (ou Edge) do Matheus
pela extensão oficial do Playwright, da loja do Chrome (`EXTENSAO_ID`); o Solis só vê se ela está
instalada (a pasta dela ou o id nas `Preferences` de algum perfil, como o próprio Playwright
procura) e, sem ela, o Claude segue sem navegador. Na primeira ação, o navegador dele abre a
página da extensão, onde ele aprova e escolhe as abas que entrega; com a chave dela no cofre
(`PUT /navegador/chave`, passada ao servidor pelo ambiente `PLAYWRIGHT_MCP_EXTENSION_TOKEN`), liga
sem perguntar, numa aba nova. O Claude só alcança as abas que ganhou ou abriu (o grupo dele), e a
extensão recusa mudar cookies e permissões. Como lá estão as contas dele, abrir um site diferente
do aberto também pede cartão (`navegador.pede`; o cartão mostra o site de destino), e "Sempre
neste site" vale pra abrir e agir nele; andar dentro do mesmo site não pede.

## Busca por significado

Cada memória, cada mensagem e cada trecho de arquivo vira um vetor com o **`embeddinggemma`**
(621 MB, roda na CPU; precisa estar instalado no Ollama: `ollama pull embeddinggemma`).
`SOLIS_EMBEDDING` troca o modelo.

**Escolhido medindo** (09/11/2026): 10 perguntas em português contra páginas reais em inglês
(FastAPI, SQLite, Tauri) e textos em português, mais 5 perguntas sem relação nenhuma.

| Modelo | Fonte certa em 1º | Menor nota certa | Maior nota de ruído | Folga |
|---|---|---|---|---|
| nomic-embed-text (o de antes) | 7/10 | 0,54 | 0,65 | −0,10 |
| qwen3-embedding:0.6b | 10/10 | 0,38 | 0,42 | −0,03 (e 11× mais lento) |
| bge-m3 | 9/10 | 0,48 | 0,56 | −0,09 |
| embeddinggemma | 10/10 | 0,45 | 0,29 | +0,16 |

O nomic quase não ligava português com inglês ("como rodo uma tarefa depois de devolver a
resposta no FastAPI?" dava 0,57 na página certa, nota de ruído). O embeddinggemma é o único em
que um piso separa o que importa do ruído: 0,37, no meio da folga. Cada modelo usa os prefixos
com que foi treinado (`busca.MODELOS`).

**Trocar de modelo refaz os vetores.** Vetores de modelos diferentes não se comparam; o banco
guarda qual modelo fez os seus (`ajustes`, `modelo_vetores`) e, se não for o atual, apaga todos
e o servidor os refaz em segundo plano ao subir. Nenhum texto é tocado.

A cada mensagem nova, entram no pedido ao modelo:

- as memórias: todas, até 30; acima disso, as 12 mais parecidas com a mensagem mais as 5
  mais recentes;
- até 5 trechos de conversas antigas parecidos com a mensagem;
- da conversa aberta: o resumo do começo, se ela for longa, mais todas as mensagens depois
  dele.

**Conversa longa.** Quando as mensagens depois do resumo passam de 30, as mais velhas entram no
resumo e ficam as 20 últimas inteiras. Resumir em lote, e não a cada mensagem, evita uma
terceira chamada ao modelo em toda resposta. O que virou resumo ainda pode voltar como trecho
exato pela busca. Quem resume é o modelo do PC; sem ele (31/12/2026), a Groq, só se ela puder ler
tudo o que há na conversa. Antes, num PC sem modelo local, da mensagem 31 em diante o começo se perdia.

**Sem o modelo de embeddings** (31/12/2026), a busca vai pelas palavras (`solis/palavras.py`), nas mesmas memórias, conversas e
arquivos: roda em qualquer PC, sem baixar nada. Antes, num PC sem o Ollama, os documentos e as conversas antigas sumiam sem aviso.
Medida em `design/medir-busca.py`: 21 de 24 respostas achadas em 589 trechos, e 5 de 20 perguntas sem relação trouxeram algo à toa. Não
liga sinônimo ("carro" e "automóvel"), que é o que o modelo faz. O que não foi vetorizado fica pendente pra próxima vez. Os pisos
(`busca.MODELOS`) foram medidos com um conjunto pequeno e precisam ser calibrados com as
conversas e os arquivos de verdade.

## Testes

```powershell
python -m pytest
```

Não precisam do Ollama instalado — as respostas dele são simuladas.

## As funções de 28/12/2026

Cada módulo explica no começo do arquivo o que faz e por quê. Todas são ferramentas do Solis (`corpo.py`): valem com
qualquer cérebro. As de assunto certo (`quando`) só entram no pedido que fala delas, pra não pesar nos outros.

| Módulo | O que faz | Onde aparece |
|---|---|---|
| `consumo.py` | os tokens que cada serviço contou, por cérebro, função e agente | Configurações → Cérebros |
| `telegram.py` e `canal.py` (01/01) | falar com o Solis pelo celular, e o privado fora desse caminho | Configurações → Celular e servidor |
| `whatsapp.py` (31/12) | os avisos e o que ele pedir, no WhatsApp dele | Configurações → Celular e servidor |
| `diario.py`, `ligacao.py`, `quedas.py` (31/12) | o resumo do dia, a ligação e o aviso de que o Solis caiu | Configurações → Celular e servidor |
| `notas.py`, `avisos.py` | os três níveis de interrupção; a resposta num aviso quando a voz está desligada | o sino |
| `jeito.py` | aprende com as correções ("da próxima vez, mais curto") | Configurações → Cérebros |
| `personalidades.py` | o tom de cada personalidade | Configurações → Cérebros |
| `guardiao.py` | confere a segurança do projeto antes de publicar | o cartão do comando, o Push |
| `mesa.py` | o Conselho e a Arena | Agentes |
| `provas.py`, `provas_tarefas.py` | o Argos: as provas dos modelos | Agentes → Provas |
| `entregas.py`, `codigo.py`, `github.py`, `previa.py`, `construir.py` (01/01/2027) | construir nos projetos, do pedido ao aceite | Projetos |
| `caderno.py` | o caderno do projeto e a passagem de bastão | a barra do projeto |
| `regras.py` (31/12) | o `CLAUDE.md` e o `AGENTS.md` da pasta, pra todo cérebro | o Caderno, na barra do projeto |
| `raiox.py`, `entrevista.py` | explicar uma pasta; perguntar antes de construir | a barra do projeto |
| `selos.py` | o que o Solis faz e do que cada coisa precisa | Ferramentas |
| `treino.py` | peso, fichas, carga, alimentação e metas | Treino |
| `automacoes.py` | quando acontecer isto, faz aquilo | Configurações → Agendadas |
| `oficina.py` | peças novas com o código aprovado, protótipos, pesquisa no fundo | Agentes |
| `planos.py`, `trabalhando.py` | planos com passos; o que está rodando agora | Tarefas |
| `rede.py` | o Conhecimento em rede e o bibliotecário | Conhecimento → Rede |
| `lugar.py` | o que o Solis e cada agente fazem agora (`GET /lugar`), os lugares em 3D servidos em `/galpao/`, `/casa/`, `/vila/`, `/andar1/` e `/lago/`, quem pensa pelo mundo (`GET /mundo/cerebro` diz qual cérebro da ordem dele está no ar; `POST /mundo/pensa` leva o pedido da página, até 24 mil letras, e devolve só JSON, tentando o próximo cérebro se um falhar), e quanto ele sabe de cada assunto da sua vida, pra casa do lago (`GET /lugar/casa`; o privado só é contado), e a porta de entrada: `GET /predios` diz quais lugares estão neste computador (`LUGARES`), e Agentes → Lugares entra neles por cima do app ou abre a página particular | o galpão, a casa, a vila, o lago, o andar 1 e a tela Agentes |

O que falta medir de verdade está em `docs/CONTINUAR.md`, "A bateria".

**Medido com a Groq grátis em 01/01/2027**, com três arquivos pequenos de projeto:
- **Arena:** três respostas em 1,1 s. **Conselho:** propostas, uma rodada de debate e a síntese em 15 s, com a divergência real entre eles (localStorage ou IndexedDB).
  Os dois pediam duas IAs ligadas e não abriam só com a Groq. Agora, com uma IA online só, quem senta são os modelos dela, cada um com o seu limite, e a tela avisa
  que assim as opiniões variam menos. Resposta que veio de outro modelo, porque o pedido estava no limite, não vale.
- **Raio-X:** 1,7 s. Ele pedia o caminho da pasta, e agora acha o projeto pelo nome. E inventava o que cada arquivo fazia (disse "moedas" num conversor de peso): num projeto
  de até 600 linhas, o começo dos arquivos vai junto; num maior, o texto diz pra ler antes de afirmar.
- **Entrevista:** quatro ou cinco perguntas boas, com a recomendada. Depois das respostas, ela perguntava tudo de novo; agora a segunda rodada já traz a especificação pra
  aprovar. Aprovada, a construção levou 90 s no limite grátis.
- **No meio de uma tarefa**, um modelo que recusava pelo tamanho parava tudo, com outro livre em 3 s. Agora espera esse outro (`apis._livre_que_cabe`).

## A PSIA (29/12/2026)

A personalidade que cuida de como ele está por dentro (`solis/psia.py`). A decisão dele: **PC e Claude juntos**. O que ela sabe fica
selado no PC; pra responder, o cérebro de confiança recebe a conversa e as memórias daquele assunto.

**Três níveis.** O comum, qualquer cérebro lê. O **íntimo** é selado no banco (`privada = 1` e `intima = 1`) e só chega a quem ele
liberou, só quando a fala de agora também é íntima. O **trancado** (o cadeado, "isso é privado", senha, documento, conta) segue a
lista de "Quem lê o que é privado", mesmo na conversa com ela. Como o íntimo também é `privada`, todo filtro que já existia o barra: só `psia.pode_ler` abre a porta.

**Quem ele liberou** está em Configurações, "Com quem a PSIA pensa" (`GET` e `PUT /psia`), e, até ele escolher, é o Claude
primeiro e depois a lista do privado. Vazio, ela só fala pelo PC. Sem ninguém no ar, ela diz isso e não passa a fala pra outro cérebro. Um comando na frente (`/groq ...`) manda mais: quem
escolheu foi ele.

**Como uma fala é reconhecida**, antes de qualquer cérebro a ver:
1. a regra de sentimentos (`psia.INTIMO`), que é certeza;
2. a suspeita pela forma (`psia.talvez`): ele falando de si ou dos seus, sem pedir nada e sem assunto de computador;
3. a suspeita é conferida pelo modelo do PC (`psia.conferir`, até 3 s). Sem o Ollama, ou se demorar, vale como íntima.

| Frases que a regra nunca tinha visto | só a regra | com a suspeita |
|---|---|---|
| `prova` (40) | 24 | |
| `prova2` (30), já com a regra ampliada | 15 | |
| `prova3` (30) | 0 | 28 |

Ampliar a lista de palavras não generaliza; olhar a forma da frase, sim. Das 140 frases comuns, 5 vão pro PC conferir. As frases são
inventadas, e a conferência pelo modelo **não foi medida**: `design/medir-intimo.py`, no notebook.

- **A resposta também é selada**, e o que ela aprende nasce íntimo. Um lembrete criado por ferramenta numa fala selada nasce selado
  (antes nascia público; valia também pro privado).
- **O Claude responde sem rastro:** a sessão do CLI ficaria em texto aberto em `~/.claude/projects`, então essas conversas rodam com
  `--no-session-persistence`. O preço: o histórico vai inteiro em cada mensagem, e gasta mais da cota.
- **A voz:** o pedido por "Solis" é ouvido primeiro pelo Whisper do PC; íntimo, não vai pro Gemini, e só vai pra Groq (que transcreve) e
  pras vozes de fora se ele as liberou; senão, transcreve e fala no PC. No **modo Conversa** o microfone vai direto pro Google, então a primeira fala íntima já passou por lá quando é
  reconhecida; dali em diante a conversa troca pra reserva, que transcreve no PC. Começando com a PSIA, nada passa.
- **A crise:** numa fala de risco, os telefones 192 e 188 chegam sempre, escritos em código, responda quem responder.

### O que ela nota (31/12/2026)

`solis/padroes.py`. Uma vez por dia, com pelo menos 4 falas íntimas novas e ele sem usar o Solis há 10 minutos, o **modelo do PC** (ou, sem ele, uma IA liberada pra PSIA: a Groq primeiro, que é grátis; no servidor é sempre assim) lê as falas
íntimas com a data e as memórias dela, e propõe até 3 coisas que se repetem. O trancado não entra.

**O código confere cada uma antes de guardar**, porque modelo pequeno inventa ligação: ela cita pelo menos 3 falas que existem, de 2 dias
diferentes, com palavras em comum com o que diz; não dá nome de doença; e não repete o que já foi notado.

**O ritmo é conta, sem modelo.** "5 das 6 vezes foram de madrugada" só vale se ele também usa o Solis em outros horários. Por isso a conta
compara com o costume dele (o teste exato de Fisher, por ocasião e não por mensagem, descontando que são 11 testes de uma vez). Em horários
sorteados, menos de 1 leitura em 20 acha um ritmo que não existe (`test_o_acaso_sozinho_quase_nunca_vira_observacao`).

**Ele manda no que ela notou**, no topo da tela Memória: confirma, corrige (as palavras dele passam a valer) ou arranca a página. Arrancou, o texto
some do banco, e só ficam os números das falas, pra ela não insistir. Se ele apaga as falas, a que ele não confirmou some junto. Na conversa, a
observação passa pela mesma porta (`pode_ler`): só no assunto íntimo e só pro cérebro liberado. Sem aviso do Windows.

Rotas: `GET /psia/notou`, `POST` (ler agora), `PUT /psia/notou/{id}` (`{}` confirma, `{"texto"}` corrige), `DELETE`. Tabela `observacoes`, migração 42.
**Não foi medido com o modelo de verdade**: quantas propostas prestam, e quantas a conferência recusa (o registro do servidor conta as duas).

## O que ainda não existe

- O preview na Vercel não tem servidor — lá a tela de Modelos mostra "Servidor do Solis
  desligado", e é o comportamento certo.
