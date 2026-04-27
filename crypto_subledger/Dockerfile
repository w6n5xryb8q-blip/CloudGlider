# ── Stage 1: build wheel ────────────────────────────────────────────────────
FROM python:3.12-slim AS builder
WORKDIR /build

COPY pyproject.toml .
COPY crypto_subledger/ ./crypto_subledger/

RUN pip install --upgrade pip build \
 && python -m build --wheel --outdir dist .

# ── Stage 2: runtime ────────────────────────────────────────────────────────
FROM python:3.12-slim AS runtime
WORKDIR /app

# Install wheel from builder stage
COPY --from=builder /build/dist/*.whl /tmp/
RUN pip install --no-cache-dir /tmp/*.whl \
 && rm /tmp/*.whl

# Non-root user for defence-in-depth
RUN addgroup --system appgroup && adduser --system --ingroup appgroup appuser
USER appuser

ENV PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["uvicorn", "crypto_subledger.api.app:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "2"]
