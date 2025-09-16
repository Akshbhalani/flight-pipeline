FROM python:3.11-slim
WORKDIR /app

# System deps for psycopg2
RUN apt-get update && apt-get install -y --no-install-recommends \
    libpq-dev build-essential ca-certificates \
 && rm -rf /var/lib/apt/lists/*

RUN pip install --upgrade pip setuptools wheel

COPY requirements.txt .
RUN pip install -r requirements.txt

# copy dbt project (also mounted by compose for live edits)
COPY . .
ENV DBT_PROFILES_DIR=/app
