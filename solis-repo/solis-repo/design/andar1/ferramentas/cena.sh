#!/bin/bash
# cena.sh folha quadros params grupo...: igual a fotos.sh, com os bichos postos no palco; roda solto e escreve em ../prova/<folha>.log
cd "$(dirname "$0")"; o=$1; q=$2; p=$3; shift 3; P="js:$(tr '\n' ' ' < palco.js)"; A=(); for g in "$@"; do A+=("$P~$g"); done; rm -f ../prova/$o.png; LARG=1500 LIM=${LIM:-240} ./fotos.sh ../prova/$o.png $q "$p" "${A[@]}" 2>&1 | grep -v "Unable to\|No target node" > ../prova/$o.log; echo fim >> ../prova/$o.log
