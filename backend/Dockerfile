# Production Dockerfile for MingalarMate FastAPI Backend (Google Cloud Run)
FROM python:3.12-slim

# Prevent Python from writing .pyc files and enable unbuffered logs for Cloud Run
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

# Install Python dependencies first for better layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy only the FastAPI application source (never .env or local secrets)
COPY app ./app

# Run as a non-root user for container security
RUN adduser --disabled-password --gecos "" appuser && chown -R appuser:appuser /app
USER appuser

EXPOSE 8080

# Bind to 0.0.0.0 and dynamically use Google Cloud Run's $PORT (defaults to 8080)
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8080}"]
