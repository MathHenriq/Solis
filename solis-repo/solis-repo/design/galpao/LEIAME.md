# O galpão

O primeiro prédio do lugar do Solis (`docs/ESCRITORIO.md`): a sala inteira feita por código, o quadro de filme e a versão em que
se anda. Os modelos e as texturas escaneadas são do [Poly Haven](https://polyhaven.com/license) (CC0) e as letras do Google
Fonts (OFL). Nada disso fica no git: `baixa.py` busca de novo a partir de `lista.txt`. Em `quadros/` estão três fotos da versão de andar
(29/12/2026), tiradas dela ao vivo.

## Como funciona

A luz bonita é cara de calcular, então ela é calculada **uma vez**, no Blender, e guardada dentro da própria sala. Ao vivo,
a placa de vídeo só faz o que muda: o sol e a sombra dele, a poeira no ar, os reflexos, as telas, os anéis.

| O que | Onde é calculado | Como chega na placa |
|---|---|---|
| Luz que bate e rebate | Blender (Cycles) | um valor em cada um dos 2 milhões de vértices |
| A mesma luz no meio do ar, pra poeira e pro relevo | Blender | 55 mil sondas, uma a cada 32 cm, seis direções |
| O que o latão, o vidro e o piso refletem | Blender | três panoramas da sala, borrados em sete graus |
| Sol direto e sombra | ao vivo | um mapa de sombra de 4096 |
| A cor final (AgX, contraste médio-alto) | tabela 48³ tirada do Blender | a mesma película nos dois |

## Os arquivos

- **A sala:** `nucleo.py` (formas e materiais), `arq.py` (prédio e cidade), `pecas.py` e `moveis.py` (as peças), `desenhos.py`
  e `letreiro.py` (o que é pintado à mão), `luz.py`, e `cena.py`, que põe cada coisa no lugar.
- **A área de tecnologia:** `tec.py` (estação de trabalho, computador aberto, rack, impressora 3D, braço robótico, eletrônica).
- **O que está nos monitores:** `telas.py` tira do próprio repositório o código, a rede de módulos, os números e o registro. É um retrato do
  dia em que foi gerado, e a data aparece na tela. Ao vivo, por cima: o estado do Solis e a hora, no meio da ultrawide, e o tempo de cada
  quadro no osciloscópio (`vivo/src/telas.js`). As ventoinhas giram mais depressa quando o Solis pensa.
- **O quadro:** `prova.py` monta e fotografa; `quadro.py` fotografa uma cena salva. As câmeras estão em `CAM`, no `prova.py`.
- **Do Blender pro ao vivo:** `exporta.py` (junta, recorta e assa), `panos.py`, `anda.py` (onde dá pra pisar), `lut.py`,
  `medidas.py`, `texturas.py`, `empacota.py`.
- **O corpo do Atlas:** `escultura.py` (esculpir por fórmula), `cabeca.py`, `corpo.py`, `atlas.py` (junta tudo, veste o casaco
  com simulação de pano, prende nos 110 ossos), `exporta_agente.py`, e `ver_atlas.py` pra olhar no Blender.
- **Ao vivo:** `vivo/src/` e `ferramentas/`. A sala: `luz.js`, `materiais.js`, `andar.js`, `telas.js`, `som.js`, `cima.js`, `main.js`.
  Quem mora nela: `corpo.js` (ossos, passos, pano), `rota.js` (por onde andar), `vida.js` (o estado de verdade vira lugar e
  gesto), `solis.js` (a esfera).

## Quem mora aqui

**O corpo do Atlas está parado:** o Matheus não aprovou o personagem. A página abre só com o Solis na esfera; `?atlas` mostra o que existia,
e precisa do `atlas.bin` empacotado. O que está abaixo sobre agentes vale pra quando o personagem voltar.

A regra é "nada finge". O servidor do Solis conta em `GET /lugar` o que ele e cada agente estão fazendo, e o galpão pergunta
uma vez por segundo. Sem servidor, todos descansam. A tecla `E` abre a demonstração, que diz na tela que é demonstração.

| O que acontece no Solis | O que se vê |
|---|---|
| O agente não tem trabalho | senta no banco da janela e lê |
| Pesquisa na internet, ou mexe na máquina | vai aos monitores |
| Lê arquivo ou memória | sobe ao mezanino e pega um livro |
| Escreve | abre o mapa na bancada e desenha |
| Pensa, sem ferramenta | para diante da lousa |
| Chama outro agente | fala com o Solis, embaixo da esfera |
| Precisa do seu sim | vem até você com um envelope na mão |
| Terminou | deixa a pasta na bancada e volta pra janela |
| O Solis ouve, pensa, fala, espera | os anéis param alinhados, correm, a luz pulsa com a voz, pulsa devagar |
| O servidor caiu | a esfera apaga e a luz dela sai da sala |

Pedido privado aparece como trabalho, sem dizer qual é.

**Como ele anda.** Não há animação gravada. O caminho é achado no chão medido da sala; cada pé escolhe onde pisar e fica preso
ali até sair; o quadril, os joelhos e os cotovelos são calculados a partir dos pés e das mãos; o casaco, o cachecol e a bolsa
são correntes com peso, que batem nas pernas e no banco.

**Com o Solis de verdade.** Uma página de fora não alcança o servidor do PC, então é o servidor que mostra o galpão: ponha o
conteúdo de `vivo/` na pasta `galpao/`, ao lado do banco (ou aponte `SOLIS_GALPAO`), e abra `http://localhost:8765/galpao/`.

## Refazer do zero

Precisa de Python com `bpy`, `numpy`, `pillow`, `scipy` e `scikit-image`, e do Node. Em quatro núcleos sem placa de vídeo leva mais de uma hora,
quase toda na luz (`assa alvo`, que pede 7 GB de memória: não rodar mais nada junto). Pra um rascunho em minutos, troque 160
por 2 e empacote com `RUIDO=.9 PASSADAS=30`: a limpeza do `empacota.py` tira quase todas as manchas.

```bash
python baixa.py && python medidas.py && python desenhos.py && python letreiro.py && python telas.py
python exporta.py malha && python exporta.py base && python anda.py
python exporta.py assa alvo 1 sol && python exporta.py assa sondas 1 sol
python exporta.py assa alvo 160 && python exporta.py assa sondas 64
python exporta.py esfera alvo 64 && python exporta.py esfera sondas 64      # a luz do Solis sozinha, pra ela mudar ao vivo
python prova.py 0 0 0 out/final2.blend && python panos.py 64 && python lut.py
python texturas.py
cd ferramentas && npm install && cd ..
python empacota.py malha sondas reflexos copia
cd ferramentas
node semeval.mjs node_modules/three/examples/jsm/libs/basis/basis_transcoder.js ../vivo/lib/basis_transcoder.js
node ktx.mjs ../out/vivo/tex ../vivo/dados/tex 0 1 && node pack.mjs ../out/vivo ../vivo/dados
node tex.mjs ../vivo/dados/tex ../vivo/dados && node monta.mjs
```

Depois, servir a pasta `vivo/` e abrir no navegador (`dados/tex/` não precisa ir junto: já está em `tex0.bin`, `tex1.bin`...).

Teclas: `W A S D` anda, `Shift` apressa, o mouse olha, `V` vê de cima (arrastar gira, a roda aproxima, clicar no chão desce
ali), `M` tira o som, `F` tela cheia, `E` demonstração (e os números escolhem o estado).

## Conferir

- `node anda.test.mjs ..` anda pela sala só na conta: escada, mezanino, guarda-corpo, elevador. As três linhas `NAO` em cima de
  móvel ou de guarda-corpo são o esperado.
- `node usa.cjs` abre a página e usa de verdade, com teclado e mouse: entrar, andar, ver de cima, descer. Precisa do Playwright.
- `node rota.test.mjs ..` procura caminho entre todos os lugares: chega, não passa por cima de móvel, sobe a escada.
- `node vivo.test.cjs ../../../backend ../vivo` liga o servidor de verdade com um cérebro de mentira e confere que cada etapa
  do pedido muda o que se vê, até o servidor cair.
- `node tela.cjs saida_#.png 960x540 5,-.3,2.2,0,3.14` fotografa a página com a placa e a demonstração.
- `node foto.cjs saida_#.png 960x540 8 "" n k x` fotografa a versão ao vivo pelas mesmas câmeras do Blender, pra comparar.
- No endereço: `?gl` força o WebGL 2, `?leve` corta a poeira pela metade, `?e=0.7` fixa a resolução em 70%.

## O que ainda não foi medido

Os quadros por segundo na RTX 4060. A nuvem não tem placa de vídeo: aqui só se confere a imagem. A resolução se ajusta sozinha
pra segurar 60 quadros, e o número aparece no canto da tela.
