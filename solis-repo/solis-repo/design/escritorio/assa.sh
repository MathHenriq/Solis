cd $(dirname $0); while pgrep -f "finais.sh" >/dev/null; do sleep 3; done
for m in dia noite; do t=$(date +%s); v/bin/python asse.py $m 4096 48 > out/asse-$m.log 2>&1; v/bin/python revela.py $m >> out/asse-$m.log 2>&1; echo "assar $m $(( $(date +%s)-t )) s" >> out/tempos.txt; done
