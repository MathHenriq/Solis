#!/bin/sh
# monta a comunidade em pedaços, ao mesmo tempo. Sem argumento, todos; com argumento, só os citados (predio casas praca chao psia verde mata)
cd "$(dirname "$0")" && mkdir -p out
for p in ${*:-predio casas praca chao psia verde mata}; do python prova.py out/l_$p.blend $p > out/l_$p.log 2>&1 & done; wait
for p in ${*:-predio casas praca chao psia verde mata}; do echo "$p: $(tail -n 1 out/l_$p.log)"; done
