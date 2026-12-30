# A vila

Onde moram os agentes principais (`docs/ESCRITORIO.md`, "A vila"): uma rua de tijolo com casas coladas, no jeito de um vilarejo londrino. O
galpão fica na cabeceira, e do outro lado sai a trilha até a casa do lago. Tudo é feito por código no Blender, no **mesmo mundo da casa da
PSIA** (`../casa/fora.py`), com o núcleo do galpão (`../galpao/`). Os modelos e as texturas escaneadas são do
[Poly Haven](https://polyhaven.com/license) (CC0). Nada disso fica no git. O desenho das casas, das flores, da cabine e do relógio é próprio.

Por enquanto são quadros parados. Ainda não dá pra andar nela.

## Os arquivos

- `vila.py`: o chão, a rua molhada, o galpão visto de fora, os postes, os varais, a trilha e a mata.
- `londres.py`: as casas (vitrine, porta com leque, janela de guilhotina, chaminé), as flores, a cabine, o correio, o relógio e o jardim. Cada
  casa é uma linha das listas `NORTE`, `SUL_A` e `SUL_B`: largura, parede, telhado, cor, frente, andares, janelas, número.
- `clima.py`: as fases do ciclo. Mexe só no céu, no sol, na neblina, na chuva, na água do chão e na força das lâmpadas; a cena é a mesma.
- `prova.py` monta; `quadro.py` fotografa (as câmeras estão em `CAM`); `brilho.py` põe o halo da lente em volta das lâmpadas.
- `planta.py`: escreve as legendas por cima da vista aérea, com a mesma câmera do `quadro.py`. Sai um `.html` pra fotografar em 1600×900.
- `quadros/`: os quadros prontos (30/12/2026). São a barra da versão de andar.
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
