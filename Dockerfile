# ==============================================================================
# SEAPP 2026: Multimodal Video Retrieval Backend
# Production Dockerfile with NVIDIA CUDA & FFmpeg
# ==============================================================================

# Stage 1: Base Runtime Environment
FROM nvidia/cuda:12.1.1-runtime-ubuntu22.04 AS runtime-base

# Avoid interactive prompts during apt install
ENV DEBIAN_FRONTEND=noninteractive
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Install system dependencies: Python 3.10, FFmpeg, OpenCV runtime libs, curl
RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-dev \
    ffmpeg \
    libgl1 \
    libglib2.0-0 \
    curl \
    git \
    && rm -rf /var/lib/apt/lists/*

# Symlink python3 to python
RUN ln -sf /usr/bin/python3 /usr/bin/python

# Create working directory
WORKDIR /app

# Stage 2: Dependencies Installation
COPY requirements.txt /app/requirements.txt
RUN pip3 install --no-cache-dir --upgrade pip setuptools wheel && \
    pip3 install --no-cache-dir -r requirements.txt

# Stage 3: Application Code & Security Setup
COPY . /app

# Create non-root user for security compliance in enterprise environments
RUN useradd -m -u 1000 appuser && \
    mkdir -p /app/storage /app/milvus_data && \
    chown -R appuser:appuser /app

USER appuser

# Expose FastAPI application port
EXPOSE 9090

# Container Healthcheck Probe
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:9090/api/health || exit 1

# Production Entrypoint
CMD ["python3", "-m", "backend.server"]
