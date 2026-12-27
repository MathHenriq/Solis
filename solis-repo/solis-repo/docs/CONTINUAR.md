# Continuar daqui

O bastão entre sessões: o que foi feito por último, o próximo passo e o que só dá pra fazer no
notebook. **Quem abrir uma sessão nova começa por aqui**, e quem terminar uma etapa atualiza este
arquivo no mesmo commit. O repositório é público: nada pessoal, nem chave, nem token aqui.

Última atualização: 27/12/2026, no notebook, antes de o Matheus seguir numa sessão na nuvem.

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

## O próximo passo

**A primeira abertura do cliente.** Hoje a tela diz "Olá, Matheus." pra qualquer pessoa
(`src/views/Conversa.tsx`), e o nome dele também aparece na navegação e pode estar em textos do
servidor. É código comum (front e servidor), dá pra fazer e testar inteiro na nuvem.

1. Achar todo lugar com o nome fixo (`git grep -n Matheus -- src backend/solis`), separando o que
   aparece pro cliente ou vai pro modelo do que é só comentário.
2. Guardar o nome da pessoa no banco (`ajustes`) e usar em todos esses lugares. Quem já usa o
   Solis não pode perder nada: o banco do Matheus continua com o nome dele.
3. Na primeira abertura: perguntar o nome e ligar um cérebro (online primeiro), sem comando
   nenhum. Uma tela só, na moldura do visual novo.
4. Testes do servidor, `npm run build` e a tela conferida no navegador.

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

Nada pendente de código da nuvem ainda. Do Matheus: os testes com microfone, câmera e chamada de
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
