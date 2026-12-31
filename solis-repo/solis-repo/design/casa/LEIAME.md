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
- `quadros/`: os quadros prontos (28/12/2026). São a barra da versão de andar. O de fora foi feito com o sol um grau mais baixo.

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

## A versão de andar

Uma página só (`vivo/`), em three.js, com a luz calculada no Blender e guardada em cada ponto da malha. O que muda sozinho é ao vivo: o sol
direto e a sombra dele, o fogo, a água, o vento, a poeira e os cadernos.

- **A luz em três partes.** O dia (o céu e o que o sol espalha), as lâmpadas e o fogo saem separados, porque cada um se mexe sozinho. O sol
  direto fica fora da conta do dia. Subtraí-lo depois não funciona: na sombra furada das folhas sobra luz.
- **Um céu só pra dentro e pra fora.** O sol está a 14 graus: baixo o bastante pro fim de tarde, alto o bastante pra entrar pela janela. O olho
  se acostuma: a exposição abre quando você entra e fecha quando sai.
- **A mata em dois pesos.** Até 15 metros de onde dá pra pisar, a árvore é inteira. Dali pra longe é uma placa virada pra quem olha, com a
  foto de doze lados (`placas.py`). O capim tem três pesos e rareia com a distância. O que está fora da vista não é desenhado, e de dentro da
  casa só conta o que passa pela porta e pelas janelas.
- **A sombra das árvores de longe** vem pronta (`leva.py mascara`), com a borda macia. A das de perto é um mapa feito uma vez, ao abrir.
- **A água** desenha a casa e a mata de novo, por uma câmera espelhada, na metade do tamanho e com as árvores todas em placa.
- **O fogo** é a presença de quem mora ali e segue o estado do Solis (`GET /lugar`): ouvindo ele aquieta, falando pulsa com a voz, e sem o
  servidor vira brasa.
- **O solzinho** acompanha você aqui também. O arquivo é um só, o da vila (`../cidade/LEIAME.md`).
- **Os cadernos** vêm de `GET /lugar/casa`. A régua é uma só pros doze vãos (um caderno vale 1, 2, 5, 10... memórias, o que couber) e está
  escrita na placa de quem chega perto. O baú mostra só quantas memórias são privadas. Sem servidor a estante fica vazia; a tecla `E` abre um
  exemplo, que diz na tela que é exemplo.
- **O caderno da mesa** guarda o que a PSIA notou nele (`GET /psia/notou`). É íntimo, então de longe só se vê quantas páginas são. De perto,
  `1` abre a página, e aberta `1` confirma e `2` duas vezes arranca. Sair de perto fecha. Corrigir é na tela Memória, onde dá pra escrever.

Os arquivos: `leva.py` (junta, recorta e calcula a luz), `plantas.py`, `materiais.py`, `anda.py` (onde dá pra pisar), `panos.py` (reflexos),
`lut.py` (a cor do Blender), `empacota.py`. Ao vivo, em `vivo/src/`: `luz`, `materiais`, `verde`, `mata`, `agua`, `fogo`, `cadernos`, `andar`,
`som` e `main`.

**Com o Solis de verdade.** O conteúdo de `vivo/` vai na pasta `casa/`, ao lado do banco (ou aponte `SOLIS_CASA`), e o endereço é
`http://localhost:8765/casa/`. São uns 130 MB, fora do git.

Teclas: `W A S D` anda, `Shift` apressa, o mouse olha, `E` exemplo (os números escolhem o estado do fogo), `M` tira o som, `F` tela cheia.

### Refazer

Usa o mesmo Python do galpão, 8 GB de memória livre e quatro núcleos por umas duas horas, quase tudo na luz.

```bash
python leva.py malha && python plantas.py && python leva.py plantas && python anda.py && python leva.py base
python leva.py efeitos && python leva.py mascara && python materiais.py && python lut.py && python placas.py 12
python leva.py assa sol alvo 24 && python leva.py assa sol sondas 1
for a in alvo sondas; do for l in dia fogo lamp; do python leva.py assa $l $a 64; done; done
python panos.py 64 && python empacota.py malha plantas sondas reflexos copia
cd ferramentas && npm install
node ktx.mjs ../out/vivo/tex ../out/vivo/ktx 0 1 && node pack.mjs ../out/vivo ../vivo/dados
node tex.mjs ../out/vivo/ktx ../vivo/dados && node monta.mjs
```

### Conferir

- `node anda.test.mjs ..` anda na conta: do píer ao jirau, e confere que água, parede, móvel e guarda-corpo seguram.
- `node usa.cjs` (`PARTE=1` ou `PARTE=2` roda só metade) abre a página e usa com teclado e mouse de verdade, e depois com um servidor fingido, em que a PSIA notou duas coisas. Precisa do Playwright.
- `node vivo.test.cjs ../../../backend ../vivo ../../galpao/ferramentas/servidor_falso.py` liga o servidor de verdade: a estante conta, o
  privado só aparece como número, a fileira engrossa quando ele aprende, e o fogo baixa quando o servidor cai.
- `node foto.cjs saida_#.png 960x540 8 "" p q i w` fotografa pelas mesmas câmeras do Blender, pra comparar com `quadros/`.
- **Fotografar nos dois motores**, com e sem `gl` no lugar do `""`: o Chrome usa WebGPU, e a sombra do sol já saiu errada só nele. Em WebGPU a
  largura da foto tem que ser múltipla de 64, senão ela sai listrada. A diferença média entre os dois fica abaixo de 0,3 em 255.
- `PASTA=../vivo node conta.cjs` conta os triângulos do verde em seis pontos de vista. O píer é o mais pesado: 4,5 milhões.
- No endereço: `?gl` força o WebGL 2, `?leve` corta a poeira, `?e=0.7` fixa a resolução, `?ver=sol` mostra só a sombra.

**O que ainda não foi medido:** os quadros por segundo numa placa de vídeo de verdade. A nuvem não tem uma. A resolução e a distância do
capim caem sozinhas pra segurar 60, e o número aparece no canto da tela.
