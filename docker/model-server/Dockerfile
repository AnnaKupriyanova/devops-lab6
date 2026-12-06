# syntax=docker/dockerfile:1
# ── Stage 1: зависимости ─────────────────────────────────────────────
FROM python:3.10-slim AS build
WORKDIR /app
COPY docker/model-server/requirements-server.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements-server.txt

# ── Stage 2: финальный образ ─────────────────────────────────────────
FROM python:3.10-slim
RUN useradd -r -u 10001 appuser
COPY --from=build /install /usr/local
COPY app/model_server /app/model_server
WORKDIR /app
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s \
  CMD python -c "import urllib.request;urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "model_server.server:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1"]
