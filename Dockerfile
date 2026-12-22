# =============================================================================
# AI Face Attendance System — Dockerfile
# =============================================================================
# Multi-stage build:
#   Stage 1 (builder): compile dlib and face_recognition with all build deps.
#   Stage 2 (runtime): copy compiled wheels into a slim image.
#
# Why multi-stage?
#   dlib has to be compiled with cmake and a C++ compiler. The runtime image
#   does not need those tools, so leaving them out keeps it smaller.
#
# The container runs the API and the dashboard. The desktop app (camera and
# window) runs directly on Windows/Linux, not in Docker.
#
# Build:
#   docker build -t attendance-system:latest .
#
# Run (FastAPI only):
#   docker run -p 8000:8000 --env-file .env attendance-system:latest
#
# Run (full stack via docker-compose):
#   docker-compose up
# =============================================================================

# ---- Stage 1: builder -------------------------------------------------------
FROM python:3.11-slim-bookworm AS builder

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        cmake \
        libopenblas-dev \
        liblapack-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /build

COPY requirements.txt .

# Server version of the requirements: OpenCV without window support, and no
# desktop or test packages.
RUN sed -e 's/^opencv-python==/opencv-python-headless==/' \
        -e '/^ttkbootstrap/d' -e '/^flask/d' -e '/^pytest/d' -e '/^httpx/d' \
        requirements.txt > requirements-docker.txt && \
    pip wheel --no-cache-dir --wheel-dir=/wheels -r requirements-docker.txt && \
    cp requirements-docker.txt /wheels/


# ---- Stage 2: runtime -------------------------------------------------------
FROM python:3.11-slim-bookworm AS runtime

LABEL maintainer="Mohamad Ali Sayed Ahmad" \
      description="AI Face Recognition Attendance System" \
      version="1.0.0"

# Runtime shared libraries needed by OpenCV and dlib
RUN apt-get update && apt-get install -y --no-install-recommends \
        libopenblas0 \
        liblapack3 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Non-root user for security
RUN useradd --create-home --shell /bin/bash attendance
WORKDIR /app

# Install from pre-built wheels (no compiler needed).
COPY --from=builder /wheels /wheels
RUN pip install --no-cache-dir --no-index --find-links=/wheels \
        -r /wheels/requirements-docker.txt \
    && rm -rf /wheels

# Copy application source (respect .dockerignore)
COPY --chown=attendance:attendance . .

# Writable folder for the database. A new named volume mounted here inherits
# this ownership, so the non-root user can write to it.
RUN mkdir -p /app/data && chown attendance:attendance /app/data

USER attendance

# FastAPI runs on 8000; Streamlit on 8501
EXPOSE 8000 8501

# Health check — probes the /health endpoint which runs a DB connectivity check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" \
    || exit 1

# Default command: FastAPI via uvicorn
# Override in docker-compose for the Streamlit container.
CMD ["python", "-m", "uvicorn", "api.main:app", \
     "--host", "0.0.0.0", "--port", "8000", \
     "--workers", "1", "--log-level", "info"]
