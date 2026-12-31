# A vila

Onde moram os agentes principais (`docs/ESCRITORIO.md`, "A vila"): uma rua de tijolo com casas coladas, no jeito de um vilarejo londrino. O
galpão fica na cabeceira, e do outro lado sai a trilha até a casa do lago. Tudo é feito por código no Blender, no **mesmo mundo da casa da
PSIA** (`../casa/fora.py`), com o núcleo do galpão (`../galpao/`). Os modelos e as texturas escaneadas são do
[Poly Haven](https://polyhaven.com/license) (CC0). Nada disso fica no git. O desenho das casas, das flores, da cabine e do relógio é próprio.

Dá pra andar nela, do galpão à beira da casa do lago ("A versão de andar", abaixo). Dentro das casas ainda não se entra.

## Os arquivos

- `vila.py`: o chão, a rua molhada, o galpão visto de fora, os postes, os varais, a trilha e a mata.
- `londres.py`: as casas (vitrine, porta com leque, janela de guilhotina, chaminé), as flores, a cabine, o correio, o relógio e o jardim. Cada
  casa é uma linha das listas `NORTE`, `SUL_A` e `SUL_B`: largura, parede, telhado, cor, frente, andares, janelas, número.
- `clima.py`: as fases do ciclo. Mexe só no céu, no sol, na neblina, na chuva, na água do chão e na força das lâmpadas; a cena é a mesma.
- `prova.py` monta; `quadro.py` fotografa (as câmeras estão em `CAM`); `brilho.py` põe o halo da lente em volta das lâmpadas.
- `planta.py`: escreve as legendas por cima da vista aérea, com a mesma câmera do `quadro.py`. Sai um `.html` pra fotografar em 1600×900.
- `quadros/`: os quadros prontos, aprovados por ele em 30/12/2026. São a barra da versão de andar.
- `mapa.html` e `mapa.png`: o desenho anterior, com o lago de praça e um barco. **A vila tomou o lugar dele.**

## Refazer

Precisa do Python do galpão e dos materiais dos três lugares. Fotografar em 1600×900 usa uns 11 GB: **não montar e fotografar ao mesmo tempo**.

```bash
cd design/galpao && python baixa.py lista.txt && python baixa.py ../casa/lista.txt && python baixa.py ../cidade/lista.txt && cd ../cidade
sh ergue.sh                                          # quatro pedaços ao mesmo tempo, uns 30 segundos
sh foto.sh 1600 900 30 out/#.png r,v noite           # câmeras e fase: sol, tarde, chuva, noite, mapa
python brilho.py out/r_noite.png quadros/noite.jpg
python planta.py out/m_mapa.jpg out/planta.html PASTA_DAS_FONTES
```

## O que custou achar

- **Janela escura vista de lado.** O vidro é uma placa fina. Na face de trás, a conta do reflexo passa do ângulo limite, e a placa vira espelho
  inteiro. Só a face da frente reflete agora (`vidro`, em `../galpao/arq.py`).
- **O poste escaneado tem vidro opaco**, que prende a luz. O material é trocado por um que aparece aceso e deixa a luz passar.
- **As flores escaneadas são miúdas** e somem a dois metros. `tufo` faz as folhas e as pétalas soltas, em malhas que se repetem.
- **Montar em pedaços.** Achar os objetos novos fica mais lento a cada objeto que já existe: 26 mil num processo só passavam de dois minutos.
- **Onda de gota não é peça.** Anel modelado na poça parece arruela de metal. A gota agora mexe só no reflexo da água (`ondula`, em `clima.py`).

## A versão de andar

Uma página só (`vivo/`), em three.js, com o método da casa do lago (`../casa/LEIAME.md`): a luz calculada no Blender e guardada em cada ponto
da malha, e ao vivo só o que se mexe. O que esta tem de seu é o tempo que muda.

- **Um clima não é uma cópia da vila.** Guardar a luz pronta de cada clima triplicaria o peso, e a virada seria um corte. Aqui a luz é separada
  **pela origem**: o céu do dia, o céu da chuva, o da noite, os lampiões da rua e as lâmpadas de dentro das casas. A página soma as cinco com o
  peso da hora. A virada é só mexer nos pesos, e qualquer hora entre dois climas sai certa.
- **Cada casa tem a sua chave de luz.** As lâmpadas de dentro são calculadas todas juntas, e a página sabe de que casa é cada pedaço. É isso que
  vai deixar uma janela acender só quando o agente dela estiver trabalhando. Hoje ninguém mora ali: as janelas abrem acesas como **exemplo**,
  dito na tela, e a tecla `E` mostra a verdade, tudo apagado.
- **O sol direto é ao vivo**, com a sombra feita uma vez ao abrir. O dia é calculado com o sol e sem ele; a diferença é o que o sol espalha.
- **O chão molhado é um espelho de verdade**: a rua é desenhada de novo por uma câmera do outro lado do chão, e cada tijolo olha pra ela na
  direção que o relevo dele manda. A água entra pela altura do tijolo, com o mesmo desenho de poça dos quadros (`leva.py poca`).
- **Os reflexos em volta** (vidro, porta pintada, metal) são três fotos que a própria página tira ao abrir e refaz quando o tempo muda, uma
  face por quadro, pra não engasgar.
- **A chuva** são riscos em volta de quem anda, desenhados depois da acumulação no tempo, que os apagaria. Embaixo de telhado não chove.
- **O relógio da rua dá a hora de verdade** de quem está olhando.
- **O solzinho** (`vivo/src/solzinho.js`) é o Solis andando junto. Chamado, chega perto e escuta; pensando, gira; falando, os raios batem. O estado é
  o de verdade (`GET /lugar`, uma vez por segundo); no link, sem servidor, ele só acompanha. De noite ilumina o chão, as paredes e o capim em volta. O mesmo arquivo
  serve ao lago e à casa da PSIA: cada lugar diz só quanto ele brilha naquela hora e onde ele não cabe (de cara pra parede, encosta em você em vez de entrar nela).
  Ele não sai nas fotos de conferência; `?solzinho` no endereço põe ele na foto. No galpão não entra: lá o Solis já tem corpo, a esfera.
- **O ciclo** (`vivo/src/tempo.js`): sol, chuva e noite, 8 minutos cada, tirados do relógio do computador. **A duração é PROVISÓRIA**: decidir
  com ele. A virada leva 40 segundos, e cada coisa muda no seu tempo: o sol some antes de chover, e a rua demora a secar.
- **As portas**: chegando na do galpão ou no fim da trilha, `Enter` abre o outro lugar.

Os arquivos: `leva.py` (junta a cena, recorta o que se vê e calcula a luz), `visto.c` (acha o que nunca aparece pra quem anda), `materiais.py`,
`placas.py` (as árvores de longe), `anda.py` (onde dá pra pisar), `empacota.py`. Ao vivo, em `vivo/src/`: `luz`, `espelho`, `materiais`,
`verde`, `mata`, `tempo`, `chuva`, `agua`, `relogio`, `andar`, `som` e `main`.

**O motor serve a outros lugares.** O que é só da vila está em três arquivos, e o resto não sabe em que lugar está. A comunidade do lago
(`../lago`) já usa assim:

| O que é do lugar | Na vila | No lago |
|---|---|---|
| Onde se começa, o que reflete, as portas, as chaves de luz, a névoa | `vivo/src/lugar.js` | `../lago/vivo/src/lugar.js` |
| O que se mexe só ali | `vivo/src/extra.js` (o relógio da rua) | `../lago/vivo/src/extra.js` (o céu) |
| Os pedaços da malha, de onde se olha, a densidade da luz | os valores do começo do `leva.py` | `../lago/leva.py`, que troca só o que muda |

`LUGAR=../../lago/vivo node monta.mjs` junta a página do outro lugar: cada arquivo que existe em `src/` dele entra no lugar do da vila. Os
scripts de Python rodam por `../lago/como_vila.py`. `leva.py frente` é novo e só o lago usa: tira da malha o que está de costas pra todos os
pontos de onde se anda.

**Pra quem não tem placa de vídeo**: `vivo/fotos.js` abre um lugar em fotos de 360 graus e `ferramentas/passeio.cjs` tira as fotos. Só o lago tem as dele até
agora (`../lago/LEIAME.md`); pra outro lugar, falta escrever a lista de pontos e tirar as fotos.

**Com o Solis de verdade.** O conteúdo de `vivo/` vai na pasta `vila/`, ao lado do banco (ou aponte `SOLIS_VILA`), e o endereço é
`http://localhost:8765/vila/`.

Teclas: `W A S D` anda, `Shift` apressa, o mouse olha, `1` sol, `2` chuva, `3` noite, `4` deixa o tempo correr, `E` janelas, `M` tira o som,
`F` tela cheia.

### Refazer

A luz usa 12 GB de memória: **uma parte por vez, com mais nada aberto**. Cada rodada de 16 amostras de uma parte leva uns 10 minutos em quatro
núcleos, e as rodadas se somam (a segunda melhora a primeira, não a refaz).

```bash
for p in norte sul rua amb; do python leva.py malha $p; done && python leva.py junta && python leva.py visto && python leva.py vira && python leva.py plantas
python leva.py alvo && python leva.py poca && python materiais.py && python anda.py && python placas.py 8
python leva.py assa sol 1 1
for r in 1 2 3; do for p in chuva dia noite rua casa; do python leva.py assa $p 16 $r; done; done
python empacota.py ceus lut malha plantas sondas copia
cd ferramentas && npm install
node ktx.mjs ../out/vivo/tex ../out/vivo/ktx 0 1 && node pack.mjs ../out/vivo ../vivo/dados
node tex.mjs ../out/vivo/ktx ../vivo/dados && node monta.mjs
```

Mudou um pedaço pequeno da malha sem mudar a ordem dos pontos? `python leva.py assa chuva 48 0` (semente 0) refaz a luz só dos pontos listados
em `out/vivo/refaz.npy`, em menos de um minuto por parte.

### O que custou achar na versão de andar

- **Parede pelo avesso.** O Blender mostra os dois lados de uma parede; a página, só o da frente. Umas 180 peças (parede de quarto, batente de porta)
  tinham sido modeladas viradas: sumiam, e pela fresta aparecia o céu. `leva.py vira` atira raios de onde se anda, acha o que se vê pelo avesso
  e vira. O que é batida a menos de 70 cm não conta, porque o olho pode ter caído dentro de um vaso.
- **O pontilhado na sombra do sol** era a peça fazendo sombra nela mesma. O ponto precisa se afastar da parede mais do que o raio do borrão
  somado ao tamanho de um ponto do mapa de sombra.
- **O reflexo dos lampiões na rua** saía fraco porque a lâmpada do Blender é mais forte que o vidro que se vê. Só no que reflete, o vidro ganha
  parte da força da lâmpada.
- **A mata do fundo clara demais.** A foto de cada árvore é dela sozinha no campo, com o sol inteiro. Dentro da mata uma tapa a outra: a luz de cada
  lado, medida no lugar, entra ao quadrado (`lado`, no `empacota.py`). O expoente saiu da comparação com dois quadros do Blender (`quadro.py`, `g` e `t`).
- **Risco branco no lago.** No reflexo se olha de baixo pra cima, rente ao chão, e o céu passava por baixo das copas. Só ali o pé da mata é fechado.
- **Planta que rareia com a distância cresce pra compensar.** Serve pro capim. A samambaia ficava do tamanho de um banco: ela é leve, vai inteira.

### Conferir

- `node anda.test.mjs ..` anda na conta: do galpão ao jardim e ao fim da trilha, e confere que parede, grade e mato seguram.
- `node usa.cjs` abre a página e usa com teclado e mouse de verdade: anda, muda o tempo, apaga as janelas e chega nas portas.
- `node foto.cjs saida_#.png 960x540 8 "clima=chuva" r z` fotografa pelas câmeras do `quadro.py`, pra comparar com `quadros/`. Nos dois
  motores: `clima=chuva&gl` usa o WebGL 2.
- `python confere.py folha.jpg ../quadros/sol.jpg=saida_r.png ...` compara a foto da página com o quadro aprovado: exposição, cor, contraste, detalhe fino e o pedaço que mais
  diverge, com uma folha lado a lado. Os limites saíram da própria vila, que já está aprovada.
- `node conta.cjs` conta os triângulos de seis pontos da vila.
- No endereço: `?gl`, `?leve`, `?e=0.7` (fixa a resolução), `?clima=noite`, `?ver=sol` (ou `espelho`, `lago`, `reflexo`, `cor`).
