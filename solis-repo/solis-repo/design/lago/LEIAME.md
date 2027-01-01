# A comunidade do lago

A casa da PSIA numa margem, o prédio da equipe na outra, e cinco casas soltas em volta (`docs/ESCRITORIO.md`, "A comunidade do lago"). Pedido dele em 30/12/2026, no lugar da
rua londrina de `../cidade`, que ele achou cheia demais. **Aprovada por ele em 31/12/2026**, pra crescer: mais casas e um
prédio maior ("Crescer", no mesmo documento). Dá pra andar nela desde 31/12: https://claude.ai/artifact/P3jcWL8qSVvYi9zNtdJB9e (particular).

É feito por código no Blender, com as peças que já existiam: a casa e a mata de `../casa`, as casas de tijolo de `../cidade/londres.py`, o núcleo de `../galpao`. O mundo é
próprio e menor que o da vila, mas a casa da PSIA continua no mesmo ponto, então os desenhos dela servem aqui. Modelos e texturas escaneados do
[Poly Haven](https://polyhaven.com/license) (CC0), fora do git.

## Os arquivos

- `lago.py`: tudo. `PREDIO` e `CASAS` dizem quem fica onde: o ângulo em volta do lago, a distância da água e o tamanho do lote. O terreno, o caminho, o capim e as árvores se
  ajeitam sozinhos. `LISTA` tem a parede, o telhado e a cor de cada casa. `dentro_andar` é o que se vê pela janela de cada andar do prédio.
- `prova.py` monta um pedaço; `ergue.sh` monta os sete ao mesmo tempo, em cerca de um minuto; `quadro.py` fotografa (câmeras em `CAM`, horas em `FASES`).
- `planta.py` e `legendas.txt`: as legendas por cima da vista aérea.
- `quadros/`: os quadros mostrados a ele.

## Refazer

Precisa do Python e dos materiais dos três lugares (`../cidade/LEIAME.md`, "Refazer"). **Uma foto por vez, e nunca junto da montagem:** cada uma
usa 11,4 GB em 1600×900, medido.

```bash
sh ergue.sh                                    # ou só o que mudou: sh ergue.sh casas mata
sh foto.sh 720 405 10 r/#.png pier azul        # rascunho, uns 45 segundos
sh foto.sh 1600 900 64 r/#.png pier azul       # quadro final
python ../cidade/brilho.py r/pier_azul.png quadros/pier.jpg
```

## A versão de andar

O motor é o da vila (`../cidade/LEIAME.md`, "A versão de andar" e "O motor serve a outros lugares"). Aqui fica só o que é do lago:

- `leva.py`: os pedaços da malha, de onde se olha (a volta inteira, os píeres, a porta de cada casa), quanto detalhe de luz cada parte leva, e o capim que nunca
  apareceria de onde se pisa, que fica de fora.
- `anda.py`: onde dá pra pisar, em casas de 10 cm. Confere sozinho que o largo, os dois píeres e as sete portas se alcançam a pé a partir da varanda da PSIA.
- `como_vila.py`: roda um script da vila com o lago no lugar dela.
- `vivo/src/lugar.js` e `vivo/src/extra.js`: as portas, os reflexos, as treze chaves de luz e o castelo no céu.

**As treze chaves de luz.** Cada andar do prédio acende sozinho (0 a 6, do térreo à cobertura), cada uma das cinco casas também (7 a 11), e a casa da PSIA (12). Aberta pelo
servidor do Solis, a tecla `E` mostra quem está trabalhando agora (`GET /lugar`); no link, sem servidor, a verdade é tudo apagado.

**Uma casa a mais** é uma linha em `lago.py` (`CASAS`) e uma chave a mais em `QUANTAS` (`vivo/src/lugar.js`). Depois, refaz a luz: ela muda em volta da casa nova.

**Em PC sem placa de vídeo** (31/12/2026): o mesmo link abre em fotos de 360 graus, 18 pontos da volta em cada clima. A página escolhe sozinha: sem placa, ou se o
3D falhar, vai pras fotos (`../cidade/vivo/fotos.js`, sem biblioteca nenhuma). Os pontos e quem se liga a quem estão em `ferramentas/passeio.json`. São fotos: a
água não anda, o solzinho não aparece, e as janelas acesas são só exemplo. Cada foto pesa de 0,3 a 1,4 MB, e só baixa a do ponto onde se está e as vizinhas.

**O castelo no céu** é uma foto por hora, tirada do meio do lago, com nuvem ao vivo na frente e atrás. O modelo dele e o script da foto não ficam aqui (`docs/ESCRITORIO.md`,
"O castelo voador").

```bash
for p in predio casas praca chao psia; do python leva.py malha $p; done
python leva.py junta && python leva.py visto && python leva.py vira && python leva.py frente && python leva.py plantas
python anda.py && python leva.py alvo && python como_vila.py materiais && python como_vila.py placas 8
python leva.py assa sol 1 1                                                    # um minuto
for p in chuva dia noite rua casa; do python leva.py assa $p 16 1; done        # 52 minutos e 12,8 GB: uma por vez, com mais nada aberto. Outra rodada (… 16 2) soma na anterior
python como_vila.py empacota ceus lut malha plantas sondas copia
cd ../cidade/ferramentas
node ktx.mjs ../../lago/out/vivo/tex ../../lago/out/vivo/ktx 0 1 && node pack.mjs ../../lago/out/vivo ../../lago/vivo/dados
node tex.mjs ../../lago/out/vivo/ktx ../../lago/vivo/dados && LUGAR=../../lago/vivo node monta.mjs
```

Conferir: `PASTA=../vivo SERVIDOR=1 node ferramentas/usa.cjs` usa a página com teclado e mouse de verdade, com um servidor fingido em que o Atlas trabalha.
`PONTOS=../../lago/ferramentas/pontos.json PASTA=../../lago/vivo node conta.cjs`, na pasta de ferramentas da vila, conta os triângulos.

**Medido em 31/12/2026** (sem placa de vídeo; os quadros por segundo só no PC dele):

- **Peso:** 166 MB. A malha 70, as texturas 63, o verde e a mata 14, o resto (céus, chão que se pisa, luz do ar, castelo) 19.
- **Triângulos por ponto de vista:** de 1,7 a 3,1 milhões nas casas e no chão, de 3,9 a 10,1 milhões no verde. O mais pesado é a volta oeste, olhando pro sul.
- **Contra os quadros aprovados** (`../cidade/ferramentas/confere.py`, hora azul): a luz fica 0,21 a 0,24 ponto mais escura, a cor a no máximo 0,06, o contraste a 0,14, tudo dentro
  do limite. Dois cantos passam dele: no do prédio é o castelo, que o quadro não tinha; no das casas (−0,91, limite 0,90), as janelas de cima do prédio.
- **A luz é de uma rodada só**, de 16 amostras. Na altura de quem anda não se vê grão; mais rodadas só valem se aparecer.

**A porta de volta** existe desde 01/01/2027: do galpão e da casa da PSIA se volta ao lago a pé, saindo pela porta, e ele aparece do lado de fora de onde saiu.

## O que custou achar

- **O morro atrás da casa do lago engolia o prédio** e deixava a água preta, porque ela refletia só mata. Os morros foram pra mais longe e o prédio ficou contra o céu.
- **Chão de mata nu numa ladeira mostra a textura se repetindo**, em riscos. Samambaia, muda e manchas largas de claro e escuro resolvem.
- **Céu vazando entre os troncos** parece janela acesa no meio da mata. A última fileira de árvores precisa ser mais fechada que as outras.
- **Janela de prédio pede três vezes a luz de uma sala.** Com a força das casas da vila, ele parecia fábrica abandonada.
- **A foto grande morria no fim da conta**, sem mensagem, por falta de memória. O peso eram as árvores, não as texturas: 14,6 milhões de faces, com uma de 2 milhões carregada
  duas vezes por estar em dois pedaços. Árvore agora só existe no pedaço `mata`, e o `quadro.py` liga a estrutura compacta do Cycles.

Na versão de andar:

- **A luz de dentro vazava em volta das janelas coladas na parede.** O ponto da parede atrás da folha da janela não vê céu nenhum, mas pega a lâmpada inteira, e a claridade
  se espalha até o vizinho. O `tapa`, no `empacota.py` da vila, reconhece esses pontos pelo céu que falta e troca a luz deles pela dos vizinhos de fora.
- **A água ficava preta com neblina.** A neblina entra na imagem depois do espelho, então o reflexo não tinha a dele. A água soma a que existe entre ela e a outra margem.
- **Luz de lampião virava um pontinho na água.** De longe, cada ponto da tela pega muitas ondinhas de uma vez, e isso estica a luz (`VISTA.risco`).
- **O 5º andar parecia apagado.** A caixa escura que fecha o miolo do prédio acabava 25 cm abaixo do teto dele e o tapava. Quem mostrou foi o pior pedaço do `confere.py`: a
  média da imagem estava boa.
- **Pedra grande ficava preta**, porque a luz dela vinha do chão embaixo dela mesma. Agora vem do chão em volta.
- **O castelo tinha um contorno riscado**, forte na chuva: a borda da foto já vinha multiplicada pela transparência, e a página multiplicava de novo.
- **O relógio do prédio se desfazia de longe.** Começar a desenhar a 5 cm do olho gasta a precisão da profundidade; aqui começa a 11 cm (`VISTA.perto`).

As fotos do passeio, com a página já montada (sem placa de vídeo, de 1 a 3 minutos cada; dá pra parar e seguir, o que já existe não se refaz):

```bash
cd ../cidade/ferramentas
PASTA=../../lago/vivo LADO=1024 QUADROS=4 node passeio.cjs ../../lago/ferramentas/passeio.json ../../lago/vivo/fotos noite sol chuva
```
