# A casa do lago

A casa da PSIA (`docs/ESCRITORIO.md`), o segundo prédio da cidade: por fora e por dentro, com o lago, a mata e o píer. Tudo é feito
por código no Blender, com o mesmo núcleo do galpão (`../galpao/nucleo.py`, `luz.py`, `pecas.py`). Os modelos e as texturas escaneadas são do
[Poly Haven](https://polyhaven.com/license) (CC0); a letra é a Caveat (OFL). Nada disso fica no git.

O clima é o da casa de troncos de *Sword Art Online*. A planta, as peças e as espadas são desenho próprio.

## Os arquivos

- `fora.py`: a margem, o terreno, a água, as árvores, o capim e a serra. A outra margem do lago tem 7.800 abetos.
- `casa.py`: fundação e chaminé de pedra, paredes de tora encaixada, telhado de tábua com musgo, varanda, janelas e porta.
- `dentro.py`: lareira, sala, mesa da janela, parede de cadernos, cozinha, jirau, cortinas, o píer e a fumaça.
- `texturas.py`: a página do caderno e as etiquetas dos assuntos. Nada pessoal: a primeira página espera por ele.
- `placas.py` e `vivo/src/mata.js`: as árvores leves de longe, pra versão de andar.
- `prova.py` monta a cena; `quadro.py` fotografa uma cena salva. As câmeras estão em `CAM`, no `quadro.py`.
- `quadros/`: os quadros prontos (28/12/2026). São a barra da versão de andar: ao vivo tem que chegar perto disto.

## O que cada coisa quer dizer

A tabela está em `docs/ESCRITORIO.md`, "A casa do lago". O principal: a parede de cadernos tem um assunto por vão, e **a grossura da fileira é
o tanto que ela sabe daquilo**. Nos quadros essas quantidades são ilustração (`CH`, em `dentro.py`); na versão de andar vêm da memória dele.

## Refazer

Precisa do mesmo Python do galpão. Monta em 15 segundos (a primeira vez demora mais: prepara as plantas) e usa 10 GB de memória pra
fotografar, por causa da mata. Um quadro de 1600x900 leva uns 5 minutos em quatro núcleos.

```bash
cd design/galpao && python baixa.py ../casa/lista.txt && cd ../casa
mkdir -p out ../galpao/out && python texturas.py
python prova.py out/tudo.blend casa,dentro,chao,verde,mata
WB=5600 python quadro.py out/tudo.blend 1600 900 36 out/F_#.png p .7 235,13,6 88 kloppenheim_06_puresky .9 0 2.2          # por fora, fim de tarde
WB=5500 python quadro.py out/tudo.blend 1600 900 36 out/F_#.png ikmw 1.25 235,15,9 88 kloppenheim_06_puresky 1.8 .005 1.4  # por dentro
WB=4500 python quadro.py out/tudo.blend 1600 900 36 out/Fazul_#.png p 1.7 235,3,0 88 qwantani_dusk_1_puresky .22 0 4       # a hora azul
```

Os números depois das câmeras: exposição; direção, altura e força do sol; giro do céu; o céu; a força dele; a névoa; as lâmpadas.
`WB` é a temperatura do branco, como numa câmera.

## O que falta

A versão em que se anda. A casa passa pelo mesmo caminho do galpão: assar a luz, empacotar, andar. O problema novo é a mata, porque os 13
milhões de triângulos da cena de filme não cabem em 60 quadros por segundo.

A saída está provada: `placas.py` fotografa cada tipo de abeto de doze lados, já com o sol e o céu do lugar, e `vivo/src/mata.js` põe uma
placa por árvore, sempre virada pra quem olha, com a foto do lado certo. As 8.121 árvores viram 16 mil triângulos e uma folha de 3072x3072.
Perto da casa (uns 25 metros) elas continuam sendo árvores inteiras. Falta juntar as duas, a água e o capim. Os quadros por segundo só se
medem numa placa de vídeo de verdade.
