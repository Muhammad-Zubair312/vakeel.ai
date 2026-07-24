FROM python:3.11-slim

WORKDIR /app

# Security: non-root user — -m creates /home/vakeel so libraries that cache
# to $HOME by default (sentence-transformers/huggingface_hub for the local
# embedding model) have a writable directory instead of erroring on one that
# was declared in /etc/passwd but never actually created.
RUN groupadd -r vakeel && useradd -r -m -g vakeel vakeel

# Install system deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libpq-dev curl && rm -rf /var/lib/apt/lists/*

# Install Python deps
COPY requirements.txt .
# sentence-transformers (used for local embeddings) pulls in torch as a
# transitive dependency with no version pin, so pip resolves it from PyPI's
# default index — which serves the full CUDA/GPU build (~500MB torch wheel
# + several more GB of nvidia-* CUDA packages) even though this container
# has no GPU and will only ever run on CPU. Installing the official
# CPU-only build first satisfies that dependency before requirements.txt
# is processed, so the CUDA wheels are never downloaded.
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Security: no .env files in image (enforced by .dockerignore)
RUN chown -R vakeel:vakeel /app
USER vakeel

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]