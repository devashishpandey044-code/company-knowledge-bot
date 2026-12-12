# syntax=docker/dockerfile:1
# The Cairn API: FastAPI + the embedding model, running as a non-root user.
# Build: docker build -t cairn-api backend

# ---------- Stage 1: install Python packages and download the model ----------
FROM python:3.12-slim AS build

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /build

# Dependencies first: this layer is reused until pyproject.toml changes (faster builds)
COPY pyproject.toml ./
RUN python -c "import tomllib; print('\n'.join(tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']))" > requirements.txt \
    && pip install -r requirements.txt

# Download the embedding model now, so the server never has to (and starts faster)
ARG EMBEDDING_MODEL=BAAI/bge-small-en-v1.5
RUN python -c "from fastembed import TextEmbedding; TextEmbedding('${EMBEDDING_MODEL}', cache_dir='/opt/fastembed')"

# ---------- Stage 2: the small image that actually runs ----------
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    EMBEDDING_CACHE_DIR=/opt/fastembed

# A normal user: if the app were ever compromised, the attacker isn't root
RUN useradd --create-home --uid 10001 cairn
WORKDIR /app

COPY --from=build /opt/venv /opt/venv
COPY --from=build --chown=cairn:cairn /opt/fastembed /opt/fastembed
COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app

USER cairn
EXPOSE 8000

# Docker restarts the container if this stops answering. It never touches the database,
# so it doesn't keep a scale-to-zero database (Neon) awake.
HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health', timeout=4)"]

# --proxy-headers: behind Caddy, read the visitor's real IP from X-Forwarded-For (rate limits
# need it). Safe because port 8000 is only reachable inside the Docker network.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]
