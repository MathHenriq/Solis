# A comunidade do lago

A casa da PSIA numa margem, o prédio da equipe na outra, e cinco casas soltas em volta (`docs/ESCRITORIO.md`, "A comunidade do lago"). Pedido dele em 30/12/2026, no lugar da
rua londrina de `../cidade`, que ele achou cheia demais. **Aprovada por ele em 31/12/2026**, pra crescer: mais casas e um
prédio maior ("Crescer", no mesmo documento).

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

## O que custou achar

- **O morro atrás da casa do lago engolia o prédio** e deixava a água preta, porque ela refletia só mata. Os morros foram pra mais longe e o prédio ficou contra o céu.
- **Chão de mata nu numa ladeira mostra a textura se repetindo**, em riscos. Samambaia, muda e manchas largas de claro e escuro resolvem.
- **Céu vazando entre os troncos** parece janela acesa no meio da mata. A última fileira de árvores precisa ser mais fechada que as outras.
- **Janela de prédio pede três vezes a luz de uma sala.** Com a força das casas da vila, ele parecia fábrica abandonada.
- **A foto grande morria no fim da conta**, sem mensagem, por falta de memória. O peso eram as árvores, não as texturas: 14,6 milhões de faces, com uma de 2 milhões carregada
  duas vezes por estar em dois pedaços. Árvore agora só existe no pedaço `mata`, e o `quadro.py` liga a estrutura compacta do Cycles.
