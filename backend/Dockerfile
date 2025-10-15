FROM python:3.11-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/app/.cache/hf

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY backend ./backend

RUN pip install --upgrade pip && pip install .

ENV OPENBOOK_PAPERS_DIR=/app/papers-html \
    OPENBOOK_DB=/app/data/chroma \
    OPENBOOK_TEXT_CACHE=/app/data/text-cache \
    OPENBOOK_COLLECTION=openbook-v1 \
    OPENBOOK_MODEL=all-MiniLM-L6-v2

EXPOSE 8000

CMD ["uvicorn", "openbook.api:app", "--host", "0.0.0.0", "--port", "8000"]

