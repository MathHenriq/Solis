# O bosque vivo

A primeira peça do mundo que se adapta (`docs/ESCRITORIO.md`, "O mundo em andares"): bichos que decidem quem é perigoso **pelo que
viveram**, e não por uma regra do tipo "cortou 10 árvores, é do mal". Visto de cima e com corpos desenhados, de propósito: aqui se prova a
mente. O corpo em 3D entra depois, e a mente é a mesma.

## Os arquivos

- `mente.js`: a cabeça de um bicho. Não conhece árvore nem machado. Recebe pistas (quem está perto, o que traz na mão, como anda, que lugar
  é este) e o que o corpo sente, e aprende a esperar uma coisa da outra.
- `mundo.js`: o bosque. Chão, sombra, comida, chuva, noite, sons, cheiro, nascimento e morte. Diz o que cada corpo percebe e sente.
- `perfis.js`: jogadores de mentira, pra medir. `medir.mjs`: a medição. `resultado.json`: o último resultado.
- `index.html`, `pagina.js`, `desenho.js`: a página. O bosque fica guardado no navegador e continua entre uma visita e outra.

```bash
python3 -m http.server -d design/mundo 8000      # abre em localhost:8000
node --test design/mundo/mente.test.mjs           # os testes
node design/mundo/medir.mjs 24 6                 # 24 bosques por perfil, 6 dias (uns 3 minutos)
```

## Como a cabeça aprende

1. **O corpo é o único professor.** Dor, susto, fome, canseira, comida e sombra viram um número só: como estou agora.
2. **A surpresa ensina.** A diferença entre o que senti e o que esperava é repartida entre as pistas presentes. É a regra de Rescorla e
   Wagner, a mesma usada pra descrever o condicionamento em animais. O que é sempre igual para de ensinar.
3. **A comida já explica o prazer de comer.** Só sobra crédito pra pessoa se algo veio a mais por causa dela.
4. **Cheiro fica.** Toco, muda e comida guardam o cheiro de quem mexeu. O bicho que volta pra sombra que tinha e acha um toco aprende sobre
   quem fez aquilo sem ter visto.
5. **O alarme ensina, mas menos que a pele.** Quem ouve o grito de outro leva um susto menor.
6. **Lembrança fraca se apaga logo; a forte demora muito mais pra sair do que levou pra entrar.** A gente em geral o bicho se acostuma.
7. **Do desconhecido se foge; a quem fez mal e ele sabe quem é, dá pra encarar**, se houver bando ou algo a defender. Sem rancor, só mãe com filhote
   encara. É o que os corvos fazem com quem os prendeu uma vez ([estudo](https://pmc.ncbi.nlm.nih.gov/articles/PMC3234554)).
8. **O que deu certo se repete:** fugir, encarar, e o jeito do lobo de caçar (ir direto, rodear, esperar).
9. **Filhote puxa os pais** no temperamento, com variação. As lembranças não passam pelo sangue.

**De nascença:** o que o corpo acha bom e ruim; gente e lobo assustam um pouco, e o que vem depressa assusta mais. Só isso.

## O que a medição mostrou

A medida é a **distância de fuga**, a mesma que biólogos usam: quão perto alguém de mãos vazias chega antes de o bicho correr. Os pesos foram acertados nos
bosques 1 a 20 e medidos nos 101 a 124, que a mente nunca tinha visto. Média e faixa de 95%:

| O que a pessoa fez em 6 dias | Você | Um desconhecido |
|---|---|---|
| só cuidou | 4,7 m (3,7 a 5,8) | 5,1 m |
| cortou 10 árvores, longe dos bichos | 6,8 m (6,0 a 7,6) | 6,0 m |
| nunca entrou | 6,3 m (5,7 a 6,9) | 6,3 m |
| cortou 10 árvores, no meio deles | 9,3 m (8,4 a 10,3) | 6,2 m |
| correu atrás e bateu | 9,2 m (7,9 a 10,7) | 6,2 m |

- **As mesmas 10 árvores:** perto em vez de longe, no mesmo bosque, dá 2,5 m a mais de fuga (1,4 a 3,6). Com o aprendizado desligado, −0,3 m (−1,1 a 0,6): nada.
- **A opinião mora na cabeça:** no bosque de quem só cuidou, com as cabeças de quem viveu com o machado, a fuga vai de 4,7 pra 9,6 m.
- **Atacam mais quem faz mal, mas pouco:** 1,5 ataque em 6 dias contra 0,4 de quem cuida. As faixas encostam: é a parte mais fraca.

**O que a medição corrigiu no caminho:** (1) quem derrubava árvore no meio deles ficava mais bem-vindo que um estranho, porque o bicho comia com a pessoa à vista
e dava a ela o crédito: daí a regra 3. (2) Perseguir não custava nada: daí a canseira. (3) Quem cuidava era atacado, porque o esforço de atacar virava culpa
da pessoa: agora o esforço escolhido não conta. (4) Eles não separavam você de um estranho: daí a regra 6.

Os jogadores da medida são de mentira. Falta gente de verdade.

## O que falta

- O corpo em 3D, no meio da vila. As pistas são distância, quem é, o que traz e como anda: nada muda na cabeça.
- Só três espécies, e gente ainda não. Pessoa do mundo precisa de fala, e aí entra um modelo de linguagem, por cima desta base.
- Um cardinal: quem lê os fatos do mundo de tempos em tempos e propõe o que muda. Pra qualquer cérebro do Solis, com o Matheus aprovando.
