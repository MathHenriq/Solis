# O Solis como servidor, num contêiner pequeno (31/12/2026): cabe em 512 MB de memória.
# Como usar, o que fica de fora e o que foi medido: solis-repo/solis-repo/backend/README.md, "Num contêiner".
#
# Precisa de um disco montado em /dados (o banco, a senha, a chave do cofre e os anexos). Sem SOLIS_TOKEN,
# ele cria a senha na primeira subida, em /dados/token.
FROM node:22-slim AS tela
WORKDIR /app
COPY solis-repo/solis-repo/package.json solis-repo/solis-repo/package-lock.json ./
RUN npm ci --no-audit --no-fund --loglevel=error
COPY solis-repo/solis-repo/ ./
RUN npm run build

FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1 \
    MALLOC_ARENA_MAX=2 TZ=America/Sao_Paulo \
    HOME=/dados SOLIS_SERVIDOR=1 SOLIS_BANCO=/dados/solis.db SOLIS_COFRE_ARQUIVO=/dados/chave/cofre.chave
RUN useradd --system --home-dir /dados --shell /usr/sbin/nologin solis
WORKDIR /solis/backend
COPY solis-repo/solis-repo/backend/requirements-nuvem.txt ./
RUN pip install -r requirements-nuvem.txt
COPY solis-repo/solis-repo/backend/ ./
RUN python -m compileall -q solis
COPY --from=tela /app/dist /solis/dist
CMD ["sh", "entrar.sh"]
