# QueryGate Dockerfile
# Multi-stage build for production

# Stage 1: Build
FROM python:3.12-slim as builder

WORKDIR /app

# Install build dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY pyproject.toml README.md ./
COPY src/ src/

# Build wheel
RUN pip install --no-cache-dir build && \
    python -m build --wheel --outdir /app/wheels

# Stage 2: Runtime
FROM python:3.12-slim as runtime

# Create non-root user
RUN groupadd -r querygate && useradd -r -g querygate -d /app -s /sbin/nologin querygate

WORKDIR /app

# Install dependencies only
COPY pyproject.toml ./
RUN pip install --no-cache-dir --no-deps /app/wheels/*.whl || true

# Copy application
COPY src/ src/
COPY --from=builder /app/wheels /app/wheels

# Install the package
RUN pip install --no-cache-dir /app/wheels/*.whl

# Set ownership
RUN chown -R querygate:querygate /app

# Switch to non-root user
USER querygate

# Environment variables
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    QUERYGATE_HOST=0.0.0.0 \
    QUERYGATE_PORT=8000

# Expose port
EXPOSE 8000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')" || exit 1

# Run
CMD ["uvicorn", "querygate.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
