#!/bin/sh
# monta a vila em quatro pedaços ao mesmo tempo (30 s; num pedaço só passa de 2 minutos)
cd "$(dirname "$0")" && mkdir -p out
for p in "norte norte" "sul sul" "rua cabeceira,rua" "amb chao,lago,verde,mata"; do set -- $p; python prova.py out/v_$1.blend $2 > out/v_$1.log 2>&1 & done; wait
tail -qn 1 out/v_*.log
