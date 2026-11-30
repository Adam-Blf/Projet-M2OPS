# Image du pipeline : collecte, purge, et les etapes des TD suivants (meme image)
# -----------------------------------------------------------------
# Etage 1 : installation des dependances dans un prefixe isole
FROM docker.io/library/python:3.12-slim AS builder

WORKDIR /build
COPY requirements.txt ./
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# -----------------------------------------------------------------
# Etage 2 : image finale, sans outils de build ni tests
FROM docker.io/library/python:3.12-slim

# Mises a jour de securite du systeme (corrige les CVE corrigeables de l'image de
# base, ex. libzstd1), puis nettoyage des listes apt pour garder l'image petite.
RUN apt-get update \
    && apt-get upgrade -y \
    && rm -rf /var/lib/apt/lists/*

# Utilisateur non root, UID fixe (1000) pour ecrire dans le volume ./data
RUN useradd --uid 1000 --create-home --shell /usr/sbin/nologin appuser

WORKDIR /app
# version du code, inscrite dans chaque run (table runs) et chaque version du registre
ARG GIT_SHA=dev
ENV GIT_SHA=$GIT_SHA
COPY --from=builder /install /usr/local
COPY sources.csv ./
COPY migrations/ ./migrations/
COPY config/ ./config/
COPY src/ ./src/
RUN mkdir -p /app/data && chown appuser:appuser /app/data

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DATA_DIR=/app/data     FASTEMBED_CACHE_PATH=/app/data/models     HF_HOME=/app/data/models/hf

USER appuser

# Par defaut : la collecte. La purge : python -m src.purge
CMD ["python", "-m", "src.collect"]
