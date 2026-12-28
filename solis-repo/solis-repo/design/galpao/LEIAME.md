# O galpão

O andar 1 do lugar do Solis (`docs/ESCRITORIO.md`): a sala inteira feita por código, o quadro de filme e a versão em que
se anda. Os modelos e as texturas escaneadas são do [Poly Haven](https://polyhaven.com/license) (CC0) e as letras do Google
Fonts (OFL). Nada disso fica no git: `baixa.py` busca de novo a partir de `lista.txt`.

## Como funciona

A luz bonita é cara de calcular, então ela é calculada **uma vez**, no Blender, e guardada dentro da própria sala. Ao vivo,
a placa de vídeo só faz o que muda: o sol e a sombra dele, a poeira no ar, os reflexos, as telas, os anéis.

| O que | Onde é calculado | Como chega na placa |
|---|---|---|
| Luz que bate e rebate | Blender (Cycles) | um valor em cada um dos 1,9 milhão de vértices |
| A mesma luz no meio do ar, pra poeira e pro relevo | Blender | 55 mil sondas, uma a cada 32 cm, seis direções |
| O que o latão, o vidro e o piso refletem | Blender | três panoramas da sala, borrados em sete graus |
| Sol direto e sombra | ao vivo | um mapa de sombra de 4096 |
| A cor final (AgX, contraste médio-alto) | tabela 48³ tirada do Blender | a mesma película nos dois |

## Os arquivos

- **A sala:** `nucleo.py` (formas e materiais), `arq.py` (prédio e cidade), `pecas.py` e `moveis.py` (as peças), `desenhos.py`
  e `letreiro.py` (o que é pintado à mão), `luz.py`, e `cena.py`, que põe cada coisa no lugar.
- **O quadro:** `prova.py` monta e fotografa; `quadro.py` fotografa uma cena salva. As câmeras estão em `CAM`, no `prova.py`.
- **Do Blender pro ao vivo:** `exporta.py` (junta, recorta e assa), `panos.py`, `anda.py` (onde dá pra pisar), `lut.py`,
  `medidas.py`, `texturas.py`, `empacota.py`.
- **Ao vivo:** `vivo/src/` (`luz.js`, `materiais.js`, `andar.js`, `telas.js`, `som.js`, `cima.js`,
  `main.js`) e `ferramentas/`.

## Refazer do zero

Precisa de Python com `bpy`, `numpy` e `pillow`, e do Node. Em quatro núcleos sem placa de vídeo leva mais de uma hora,
quase toda na luz (`assa alvo`, que pede 7 GB de memória: não rodar mais nada junto). Pra um rascunho em minutos, troque 160
por 2 e empacote com `RUIDO=.9 PASSADAS=30`: a limpeza do `empacota.py` tira quase todas as manchas.

```bash
python baixa.py && python medidas.py && python desenhos.py && python letreiro.py
python exporta.py malha && python exporta.py base && python anda.py
python exporta.py assa alvo 1 sol && python exporta.py assa sondas 1 sol
python exporta.py assa alvo 160 && python exporta.py assa sondas 64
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
ali), `M` tira o som, `F` tela cheia.

## Conferir

- `node anda.test.mjs ..` anda pela sala só na conta: escada, mezanino, guarda-corpo, elevador. As três linhas `NAO` em cima de
  móvel ou de guarda-corpo são o esperado.
- `node usa.cjs` abre a página e usa de verdade, com teclado e mouse: entrar, andar, ver de cima, descer. Precisa do Playwright.

- `node foto.cjs saida_#.png 960x540 8 "" n k x` fotografa a versão ao vivo pelas mesmas câmeras do Blender, pra comparar.
- No endereço: `?gl` força o WebGL 2, `?leve` corta a poeira pela metade, `?e=0.7` fixa a resolução em 70%.

## O que ainda não foi medido

Os quadros por segundo na RTX 4060. A nuvem não tem placa de vídeo: aqui só se confere a imagem. A resolução se ajusta sozinha
pra segurar 60 quadros, e o número aparece no canto da tela.
