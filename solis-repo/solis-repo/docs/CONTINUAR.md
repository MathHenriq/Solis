# Continuar daqui

O bastão entre sessões: o que foi feito por último, o próximo passo e o que só dá pra fazer no
notebook. **Quem abrir uma sessão nova começa por aqui**, e quem terminar uma etapa atualiza este
arquivo no mesmo commit. O repositório é público: nada pessoal, nem chave, nem token aqui.

Última atualização: 27/12/2026, numa sessão na nuvem.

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
  **Falta juntar no `main`**: está na branch `claude/eloquent-bardeen-u1p9v0`.

## O próximo passo

O Matheus mandou começar pelo item 1 em 27/12 ("Juntar e começar"); a ordem do resto é proposta. O
raciocínio: há mais coisa pronta que ele nunca usou do que coisa faltando, então primeiro o que faz o
Solis entrar no dia dele.

1. ~~Morar no Windows~~: feito; falta ele instalar e usar ("Conferir no notebook").
2. **Uma semana de uso dele**, com os testes de "Esperando você" no painel. É o que falta pra voz
   (só 2 chamadas reais guardadas até hoje) e diz o que construir depois.
3. **A voz** até o "pronto quando" do painel, agora treinada só pra voz e a casa dele.
4. **As câmeras**: falta ele dizer quais são e o que o Solis deve notar nelas. Hoje existe só a foto
   da webcam quando ele pede.
5. **Os agentes dele**: o Gerente e criar agente conversando (`docs/AGENTES.md`).
6. **O cérebro na nuvem**, pro celular e pros agentes trabalharem com o PC desligado. O despertador
   que acorda o PC já está pronto e voltou a valer.

Achado pra encaixar: **"Trabalha na Syngenta."** é o exemplo na instrução da extração de memórias, e
modelo pequeno às vezes copia o exemplo. Trocar só medindo: cada frase mudada ali muda os acertos.

## Depois, na frente do app

| O quê | Onde dá pra fazer |
|---|---|
| Os avisos com o nome e o ícone do Solis (hoje saem como "Windows PowerShell") | Escrever na nuvem; testar só no Windows |
| Clicar na ilha da chamada abre o app | Igual |
| Não disputar a placa de vídeo durante um jogo | No notebook |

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
