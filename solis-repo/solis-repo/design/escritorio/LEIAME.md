# O escritório dos agentes: os sete exemplos

De 28/12/2026. **Recusados pelo Matheus no mesmo dia** ("mais do mesmo"): o rumo novo está em
`docs/AGENTES.md`, seção 4. Ficam pela técnica. Não fazem parte do app: nada aqui é usado pelo
Solis, e a `three` ainda não é dependência dele. A página com as imagens, um escritório ao vivo, as
referências e a comparação: https://claude.ai/artifact/PQhJkcgqdhAunkyjuKnizV (só o Matheus abre).

Tudo é modelado por código, sem peça de terceiros. Os scripts ficam aqui pra dar pra refazer.

| Arquivo | O que faz |
|---|---|
| `kit.py`, `pal.py`, `telas.py` | formas, móveis, pessoas, cores e as telas dos monitores (`tex/`) |
| `predio.py`, `luzes.py` | o prédio da Maquete, Noite, Porcelana e Pixel, e as luzes de dia e de noite |
| `maquete.py` … `pixel.py` | um por estilo: `python maquete.py 1920 1280 56 out/maquete.png` |
| `preparo.py` → `asse.py` → `revela.py` | junta o prédio, calcula a luz (4096 px) e a guarda em textura |
| `sai_glb.py`, `gente_glb.py` | exportam o prédio e os agentes pro navegador |
| `vivo.js`, `pagina.html`, `conv.py`, `monta.py` | o escritório ao vivo e a página |

Precisa de Python com `bpy`, `numpy` e `Pillow`, das pastas `out/`, `tex/`, `vivo/`, `site/img/` e `site/vivo/`
ao lado, e do `@gltf-transform/cli` (`weld` e depois `quantize`) pra diminuir o `predio.glb` e o `gente.glb`.
Num computador de 4 núcleos sem placa de vídeo, cada imagem leva de 1 a 8 min, e cada luz (dia ou noite) uns 9 min.

O que ainda não foi medido: os quadros por segundo numa placa de vídeo de verdade.
