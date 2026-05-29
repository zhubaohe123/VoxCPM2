FROM python:3.11-slim

WORKDIR /app

# System deps
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential git ffmpeg libsndfile1 && \
    rm -rf /var/lib/apt/lists/*

# Copy platform
COPY platform/ /app/platform/
COPY VoxCPM/ /app/VoxCPM/

# Install dependencies
RUN pip install --no-cache-dir \
    fastapi uvicorn python-multipart soundfile numpy psutil py-cpuinfo && \
    pip install --no-cache-dir -e /app/VoxCPM/

# Create data dirs
RUN mkdir -p /app/platform/data/audio /app/platform/data/uploads /app/platform/data/models

# Expose port
EXPOSE 8000

# Health check
HEALTHCHECK --interval=30s --timeout=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/system/status')"

WORKDIR /app/platform
CMD ["python", "-m", "uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
