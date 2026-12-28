# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY agent/requirements.txt ./agent/requirements.txt
RUN pip install --upgrade pip && pip install -r agent/requirements.txt

COPY pyproject.toml ./pyproject.toml
COPY agent ./agent

# Pre-verify Silero VAD model loads at build time so cold starts stay low
RUN python -c "from livekit.plugins import silero; silero.VAD.load()"

CMD ["python", "-m", "agent.main", "start"]
