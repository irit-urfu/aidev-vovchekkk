# TripFlow: образ для развёртывания (Render / любой Docker-хостинг).
# Собранный SPA (frontend/dist) уже в репозитории, поэтому Node на этапе сборки не нужен.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN pip install --no-cache-dir \
    "fastapi>=0.115" \
    "uvicorn[standard]>=0.30" \
    "pydantic>=2.11" \
    "psycopg[binary]>=3.2" \
    "psycopg-pool>=3.2" \
    "argon2-cffi>=23.1"

COPY backend ./backend
COPY db ./db
COPY frontend/dist ./frontend/dist

EXPOSE 8000

# Миграции идемпотентны (повторный запуск пропускает применённые).
CMD ["sh", "-c", "python -m db.migrate && uvicorn backend.app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
