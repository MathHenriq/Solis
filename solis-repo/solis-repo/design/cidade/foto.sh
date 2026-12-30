#!/bin/sh
# sh foto.sh largura altura amostras saida_#.png cameras fase
cd "$(dirname "$0")" && python quadro.py out/v_norte.blend,out/v_sul.blend,out/v_rua.blend,out/v_amb.blend "$@"
