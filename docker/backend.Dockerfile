FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

COPY backend/requirements-core.txt backend/requirements.txt ./backend/
# CPU-only PyTorch keeps the image small; sentence-transformers then reuses it.
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install -r backend/requirements.txt

COPY backend ./backend
COPY data/test_datasets ./data/test_datasets
RUN useradd --create-home appuser && mkdir -p data/uploads data/reports data/cache \
    && chown -R appuser /app
USER appuser

WORKDIR /app/backend
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
