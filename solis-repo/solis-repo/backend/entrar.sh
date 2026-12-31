#!/bin/sh
# O que o contêiner roda (Dockerfile, na raiz do repositório). O disco da hospedagem chega sendo do
# root: ele passa a ser do usuário solis, e o servidor roda como solis, sem poder nada no resto.
set -e
mkdir -p /dados/chave
chown -R solis:solis /dados
chmod 700 /dados/chave
exec setpriv --reuid=solis --regid=solis --init-groups \
  python -m uvicorn solis.main:app --host 0.0.0.0 --port "${PORT:-8765}" --no-access-log
