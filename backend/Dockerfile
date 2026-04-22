FROM python:3.12-slim AS base

WORKDIR /app

# System dependencies for python-snap7 and psycopg
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    libsnap7-1 \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# ---- Development stage ----
FROM base AS development
COPY requirements-dev.txt .
RUN pip install --no-cache-dir -r requirements-dev.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# ---- Production stage ----
FROM base AS production
COPY . .
RUN addgroup --system imip && adduser --system --ingroup imip imip
USER imip
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
