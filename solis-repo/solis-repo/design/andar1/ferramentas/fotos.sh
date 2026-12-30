#!/bin/bash
# fotos.sh folha.png quadros 'params' 'c1|c2' 'c3|c4' ...  (cada grupo é uma página, todas ao mesmo tempo)
cd "$(dirname "$0")"; export NODE_PATH=$(npm root -g) ESPERA=${ESPERA:-100}; out=$1; n=$2; par=$3; shift 3; rm -f ../prova/f_*.png; i=0; for g in "$@"; do IFS='~' read -ra C <<< "$g"; (timeout ${LIM:-170} node foto.cjs ../prova/f_${i}_#.png ${TAM:-768x432} $n "$par" "${C[@]}" 2>&1 | cut -c1-${LARG:-900} | head -40) & i=$((i+1)); done; wait
/tmp/claude-0/s/869063752133/scratchpad/gal/v/bin/python - "$out" <<'P'
import sys,glob,os; from PIL import Image,ImageDraw
F=sorted(glob.glob('../prova/f_*.png')); 
if F:
    I=[Image.open(f).convert('RGB') for f in F]; w,h=I[0].size; c=1 if len(F)==1 else 2; o=Image.new('RGB',(w*c,h*((len(F)+c-1)//c))); d=ImageDraw.Draw(o)
    for k,(f,i) in enumerate(zip(F,I)): o.paste(i,(k%c*w,k//c*h)); d.text((k%c*w+6,k//c*h+4),os.path.basename(f)[4:-4],fill='white')
    o.save(sys.argv[1])
P
