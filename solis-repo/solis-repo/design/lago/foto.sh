#!/bin/sh
# sh foto.sh largura altura amostras saida_#.png câmeras fase: usa uns 9 GB, uma foto por vez
cd "$(dirname "$0")" && python quadro.py $(ls out/l_*.blend | paste -sd,) "$@"
