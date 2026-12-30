# O andar 1

O primeiro andar do mundo (`docs/ESCRITORIO.md`, "O mundo em andares"): um disco de 800 metros com a vila, o galpão e a casa do lago num canto, e em
volta dele o pouso, a mata, os campos, a ruína e a torre que sobe pro andar 2, que ainda está nascendo no céu. É o andar calmo: dá pra viver
nele sem brigar, e quem quiser brigar acha com quem.

O pedido, em uma linha: **um mundo vivo, sem regra pronta**. Ninguém ganha prêmio por fazer uma lista de coisas. O que você faz é visto (ou não), vira
lembrança em quem viu, anda de boca em boca, e volta pra você no preço da cama, no lobo que corre, no pedido que alguém faz e no que o mundo inventa.

## Os arquivos

- `terra.py`, `lugares.py`: o relevo, os caminhos, a torre, a ruína, a laje do andar 2 e as peças de mão, feitos em código no Blender. `lista.txt`: o que
  baixar do Poly Haven.
- `vivo/`: a página. Ela **veste o motor da vila** (`../cidade/vivo/src/main.js`): a vila continua funcionando sozinha, e aqui ganha o resto do mundo em volta.

| Arquivo de `vivo/src` | O que é |
|---|---|
| `entra.js` | carrega o relevo e liga o andar no motor da vila |
| `base.js`, `chao.js`, `arvores.js`, `luzfora.js`, `lugares.js`, `pouso.js` | o mundo que se vê |
| `vida.js` | **a cabeça do mundo**: bichos, gente, opinião, boato, preço, sujeira, fatos. Não conhece a tela, e por isso dá pra medir sozinha |
| `cardinal.js` | quem inventa: lê a crônica, pede a um cérebro, confere e põe no mundo |
| `improvisa.js` | quem inventa quando não há cérebro ligado |
| `cerebro.js` | acha um cérebro (o Solis no computador, ou o Claude da página) e guarda o mundo |
| `fala.js`, `olho.js`, `tela.js` | a conversa, o painel "olho do mundo" (Tab) e o que aparece por cima |
| `luta.js`, `mao.js`, `efeitos.js`, `cacos.js`, `sons.js` | o combate: postura, mão, espada, luz, estilhaço, som |
| `corpos.js`, `sol.js`, `espada.js`, `vive.js` | os corpos, o Solis que anda junto, a espada na pedra, e o que junta tudo |
| `ecos_vazio.js` | o lugar das referências particulares (abaixo) |

- `ferramentas/`: montar, fotografar, jogar por script, **medir** (`medir.mjs`) e provar o caminho do cérebro com um de mentira (`falso.cjs`: licença, criação,
  conversa, guardar e reabrir).

## Como o mundo decide

1. **Bicho aprende pelo corpo.** É a mente do bosque (`../mundo/mente.js`). Some a isso o cheiro: quem matou muitos lobos cheira a isso, e lobo que nunca viu
   essa pessoa já fica longe. Bicho também aprende o golpe que você repete e passa a pular pra trás na hora dele.
2. **Gente julga pelo que preza.** Cada pessoa tem o que importa pra ela (a Berta, o lugar e a palavra; o Olavo odeia lobo; o Davi os protege). O mesmo ato
   é bom pra um e ruim pra outro. Ela só sabe o que viu, o que lhe contaram ou o que você traz no ombro.
3. **Palavra pesa.** O que você conta fica guardado. Quando a verdade chega, por outra boca ou pela pele que você carrega, a confiança sobe ou despenca.
4. **O cardinal cria** quando o mundo surpreende: mede quanto o que aconteceu é raro ali (em bits) e só acorda acima de um tanto. Lê a crônica e
   escreve uma criatura, um item, um pedido, um boato, ou nada. Tudo tem que citar o que aconteceu de verdade.
5. **A outra metade confere** antes de existir: o fato citado aconteceu? dá pra chegar lá? a luta termina? Ajusta o número ou recusa, e mostra o que fez.
6. **O dono vê tudo e desfaz qualquer coisa** no Tab: o que foi criado, por quê, por qual cérebro, e o que cada um pensa dele.

### Medido

`medir.mjs`, com jogadores de mentira que ninguém avisa quem são (30/12/2026). A distância é a que o lobo começa a fugir de quem chega andando, sem arma na mão.

**A fama chega antes.** Um mundo onde nenhum lobo viu essa pessoa, 24 mundos por linha, 120 lobos cada: só o cheiro conta.

| Já matou, em outro lugar | O lobo foge a (mediana) | Metade fica entre | Vieram pra cima |
|---|---|---|---|
| nenhum | 8,3 m | 2,3 e 11,3 | 42 de 120 |
| 3 | 10,0 m | 6,6 e 14,7 | 35 de 120 |
| 10 | 14,2 m | 11,7 e 17,3 | 21 de 120 |
| 30 | 18,5 m | 15,1 e 21,1 | 7 de 120 |
| 100 | 19,3 m | 15,9 e 22,6 | 6 de 120 |

**Cada um é tratado de um jeito.** 8 mundos por jeito de jogar, 2 dias do mundo cada; o caçador volta com as peles no ombro. O preço é o de uma coisa de 20 moedas.

| Quem joga | Lobo foge a | Berta | Olavo | Davi | Tomé | Vigia |
|---|---|---|---|---|---|---|
| só passeia | 13,3 m | 20 | 20 | 20 | 20 | 20 |
| matou 3 lobos | 21,1 m | 20 | 15 | 25 | 20 | 20 |
| matou 10 lobos, calado | 12,9 m | 20 | 15 | 24 | 20 | 20 |
| matou 10 lobos e contou | 14,6 m | 17 | 14 | 21 | 18 | 17 |
| matou 10 lobos e jurou que não | 10,2 m | **29** | 19 | 33 | 26 | 27 |
| matou 8 corças | 10,8 m | 23 | 21 | 27 | 20 | 21 |
| limpou o pouso | 16,1 m | 12 | 18 | 20 | 15 | 20 |
| limpou o pouso e contou | 16,1 m | **10** | 16 | 18 | 14 | 20 |

- **Contar ou mentir, com o mesmo ato: 17 contra 29 moedas na Berta.** Ninguém escreveu essa regra: sai do quanto ela preza a verdade.
- **Quem viu foge mais do que quem só sente o cheiro.** Depois de 3 mortes, os que sobraram estavam lá. Depois de 10, quase todos os lobos são novos, nascidos ou
  chegados de longe, e a distância cai pra perto da linha dos 10 na primeira tabela. Aí são só 15 lobos: amostra pequena.
- **A primeira medida enganou.** Com 3 mundos, passear dava 3,3 m e caçar 16,2 m. Quem ataca entrava na média como distância zero, e a amostra era pouca.
- Quem limpa o pouso também assusta um pouco mais os lobos que quem passeia (16,1 contra 13,3), e isso não foi explicado. As faixas se cruzam: pode ser acaso.
- São jogadores de mentira, com mira perfeita. Com gente vai ser diferente.

## O combate

Inspirado no que faz o de *Sword Art Online* funcionar: a postura carrega o golpe, o golpe solta sozinho, e depois você fica parado um instante. Quem acerta
o tempo emenda; quem erra apanha. Um toque corta seguindo o mouse; segurar e puxar escolhe a postura; o botão direito guarda, e na hora certa apara.
`Q` troca com o Solis. **É a primeira versão, e o próprio dono disse que vai levar muito tempo de ajuste.**

## O que não está aqui

- **As referências do dono do mundo.** Ficam fora do repositório, que é público, e entram só na página particular: `ECOS=/caminho/ecos.js node monta.mjs`.
  Sem elas, `ecos_vazio.js` ocupa o lugar. São modeladas do zero: nada de arquivo, logo ou rosto de ninguém.
- **A malha, a luz e as texturas** (uns 60 MB, mais as da vila).

## Refazer

```bash
cd design/andar1 && python terra.py && python lugares.py         # Python do galpão, com o Blender dentro
cd ferramentas && node coisas.mjs ... && node corpos.mjs ... && node trastes.mjs ...      # o cabeçalho de cada um diz o que passar
node monta.mjs                                                   # junta tudo em vivo/andar.js
node medir.mjs PASTA_DO_TERRENO 3 2                               # o mundo, sem a tela
```

No Solis do computador a página abre em `/andar1/` (`backend/README.md`).

**O link particular** (https://claude.ai/artifact/8fGmxmTtGwiR5Zyb8cuKLa) tem a página montada, os 210 MB de arquivos e o fonte das referências em `fonte/ecos.js`. Lá, quem
pensa pelo mundo é o Claude da conta de quem joga, com um clique de licença, e o mundo fica guardado na conta.

**O que ninguém provou ainda:** nenhum cérebro de verdade pensou por este mundo, e o combate só foi lutado por um programa.

## O que custou achar

- **Lista de luzes que não acende.** O `uniformArray` do three refaz a lista a cada material montado, e os que já existiam ficam lendo a velha, zerada: a
  fogueira iluminava as folhas e não o chão. Cada luz virou um valor avulso.
- **A mão e o cabo.** A espada parecia flutuar: a mão era posta no pulso. Agora a pega é medida pelas juntas dos dedos.
- **Pose da vassoura** sai da inclinação do olhar, senão ela varre o ar.
- **Vermelho no corpo inteiro não assusta.** O chefe brilhava todo e virava um boneco aceso; com veias por todo lado, um holograma. Assusta o contrário: corpo
  escuro, poucas rachaduras e só o olho em brasa.
- **O mundo salvo pode não abrir a tempo.** Aí o novo não é gravado por cima dele, e a tela avisa (`cofre`, em `cerebro.js`).

## De quem são os corpos

Corpo pronto é ponto de partida, e o mundo vai trocando pelos nossos com o tempo. O que dá identidade (a torre, o andar que nasce, as armas, os poderes, as
criaturas criadas, as casas da vila) é feito aqui.

- **Gray Wolf**, por Animal Animator (CC BY). **Elk**, **Doe** e **Bear**, por WildMesh 3D (CC BY). **Boar**, por WildMesh 3D (**CC BY-NC**: serve pro uso pessoal;
  trocar se um dia o mundo for vendido).
- **.Fuse Civilian 1 e 2**, **.Fuse Woman 1**, **.Fuse Warrior**, por Leonardo Carvalho (CC BY); **Medieval Civilian 3**, do mesmo autor (licença padrão grátis do Sketchfab).
- **Sword Animations**, por plankusgankus, e **Worker talk animation**, por Bazsi1986 (CC BY).
- **Viking Hut**, por Vladi, **Medieval viking house**, por olofunot, e **Armored Guard Knight**, por DM-913 (CC BY).
- Texturas, árvores, barris e lanternas: [Poly Haven](https://polyhaven.com/license) (CC0).
