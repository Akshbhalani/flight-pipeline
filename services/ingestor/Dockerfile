FROM python:3.11-slim
WORKDIR /app

# deps for postgres client and faster CSV
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev build-essential ca-certificates \
 && rm -rf /var/lib/apt/lists/*

RUN pip install --upgrade pip setuptools wheel
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY ingest.py .
ENV PYTHONUNBUFFERED=1
