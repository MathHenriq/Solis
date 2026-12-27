# Continuar daqui

O bastão entre sessões: o que foi feito por último, o próximo passo e o que só dá pra fazer no
notebook. **Quem abrir uma sessão nova começa por aqui**, e quem terminar uma etapa atualiza este
arquivo no mesmo commit. O repositório é público: nada pessoal, nem chave, nem token aqui.

Última atualização: 27/12/2026, numa sessão na nuvem.

## Onde paramos

Frente em andamento: **O app instalado** (escolha do Matheus). O item 1, o instalador com o
servidor dentro, está feito e no `main`.

- `npm run instalador` gera um `.exe` de ~310 MB. O app liga o servidor escondido, religa se ele
  cair e o desliga com calma ao fechar. Como funciona e o que foi medido: `backend/README.md`,
  "O app instalado".
- Arquivos: `src-tauri/src/lib.rs`, `backend/solis/no_app.py`, `scripts/montar-servidor.py`,
  `scripts/instalador.mjs`, `src-tauri/instalador.nsh`, `src-tauri/tauri.instalador.conf.json`.
- Testado no notebook de ponta a ponta: instalar, abrir como cliente novo, derrubar o servidor,
  fechar, matar o app, instalar por cima e desinstalar.
  O último instalador gerado passou em tudo. Falta um Windows limpo, em outro PC.
- Decidido pelo Matheus: tudo dentro do instalador, grátis. Assinar fica pra depois.

**A primeira abertura do cliente** também está feita (27/12, na nuvem, na branch
`claude/eloquent-bardeen-u1p9v0`: falta juntar no `main`). Uma tela pergunta o nome e liga um
cérebro online (Groq ou Gemini, chave grátis colada). Como funciona: `backend/README.md`, "Quem
usa". O nome não fica mais no código, e um teste não deixa voltar. O banco do Matheus continua com
o nome dele (migração 28), e os prompts da extração, do título, do resumo e da ata saem idênticos
aos de antes.

## O próximo passo

**Iniciar com o Windows, ícone na bandeja e atalho global** (o primeiro da tabela). Os plugins do
Tauri são dependência nova: pedir o OK antes.

Achados da primeira abertura, menores, pra encaixar:
- **O Atlas do cliente.** O perfil do que interessa é o do Matheus (`pesquisador.PERFIL`), então no
  Solis de outra pessoa ele não roda. Falta montar o perfil de cada um.
- **Ligar um cérebro com menos passos.** Hoje o cliente cria a chave no site e cola. Ver se algum
  serviço deixa entrar com um clique (o OpenRouter tem login por OAuth; conferir na documentação).
- **"Trabalha na Syngenta."** é o exemplo na instrução da extração de memórias, e modelo pequeno às
  vezes copia o exemplo. Trocar só medindo: cada frase mudada ali muda os acertos.

## Depois, nesta frente

| O quê | Onde dá pra fazer |
|---|---|
| Iniciar com o Windows, ícone na bandeja e atalho global | Escrever na nuvem; testar só no Windows. Os plugins do Tauri são dependência nova: pedir o OK |
| Os avisos com o nome e o ícone do Solis (hoje saem como "Windows PowerShell") | Igual |
| Clicar na ilha da chamada abre o app | Igual |
| Baixar sozinho o melhor modelo local na instalação | O servidor, na nuvem; o teste real, no Windows |
| Não disputar a placa de vídeo durante um jogo | No notebook |
| Assinar o instalador (US$ 129 a 300/ano) | Decisão de dinheiro do Matheus, sem pressa |
| Testar o instalador num Windows limpo | Outro PC |

## Boas pra sessão na nuvem, se o Matheus preferir outra frente

Não dependem de Windows, microfone nem tela: compromisso que se repete ("toda terça às 19h"), o
painel de consumo das IAs, os três níveis de interrupção, o Telegram (a conta do bot é ele quem
cria), a reserva do modo Conversa. A lista inteira e o que espera decisão dele:
`docs/progresso.html`, "Tudo o que falta construir" e "Esperando você".

## Trabalhar na nuvem

```bash
cd solis-repo                        # o projeto fica nesta subpasta do repositório
npm install
cd backend && python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-dev.txt
.venv/bin/python -m pytest -q --deselect tests/test_corpo_ajudantes.py::test_varios_ajudantes_na_mesma_rodada_trabalham_juntos
```

- O notebook e o GitHub usam Python 3.14. No Linux, os testes que só valem no Windows são pulados.
- Cada push no `main` que toca o servidor ou o front roda a suíte num Linux do GitHub
  (`.github/workflows/servidor.yml`), e o resultado abre sem login na página Actions. Ficou
  vermelho de 03 a 27/12 sem ninguém ver: conferir depois de cada push.
- Não existe na nuvem: Windows, `.exe`, microfone, tela, câmera, Ollama, o banco e as chaves do
  Matheus. O que precisar de cérebro se testa com o cérebro falso dos testes. Não pedir chave no chat.
- O que for escrito sem testar no Windows sai marcado aqui, em "Conferir no notebook".

## Conferir no notebook

Da primeira abertura (27/12):
- abrir o Solis de sempre: continua "Olá, Matheus.", com as conversas e a ordem dos cérebros;
- num banco vazio, no app instalado: a tela aparece, "Criar uma chave grátis" abre o navegador, e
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

- **Nada manual pro cliente.** O Solis vai ser vendido: nenhuma função depende de o cliente rodar
  comando, instalar algo à mão ou configurar aparelho. No máximo um clique no app.
- **Toda escolha de ferramenta vem com 4 opções**: grátis boa, grátis média, paga boa, paga
  média, com o custo por mês no uso dele e pensando no custo por usuário. Grátis perto da paga:
  fica a grátis. Paga muito melhor e barata: vale pagar.
- **Dinheiro se decide depois.** Não travar a construção: construir o que não depende do
  pagamento e anotar a escolha em "Esperando você".
- **A Groq fica na conta grátis.** Não oferecer a paga de novo sem dado novo e medido.
- **Dependência nova e download pedem o OK dele.** Contas, quem cria é ele.
- **A ata de reunião só é guardada com o clique dele**, nunca sozinha.
- **Commits pequenos**, enviados pro GitHub. Entrega grande atualiza `docs/progresso.html` e o
  publica no endereço que está no `CLAUDE.md`.
