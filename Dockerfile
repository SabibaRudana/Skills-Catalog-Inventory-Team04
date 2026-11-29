# Image for Cloud Run: FastAPI backend + static frontend. Layout matches the
# repo (backend/ and frontend/ side by side) because main.py finds the
# frontend relative to itself.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend/app backend/app
COPY backend/scripts backend/scripts
COPY backend/schema.sql backend/schema.sql
COPY frontend frontend

WORKDIR /app/backend
# Cloud Run sets $PORT (8080).
CMD exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}
