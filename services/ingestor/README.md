# ✈️ Flight Delay Data Pipeline (Kaggle → Postgres → dbt → Exports/API)

## 📌 Overview
This project demonstrates a **mini data engineering pipeline**:
- **Ingest** Kaggle US DOT Flight Delays (~5.8M rows) into Postgres
- **Transform** with dbt:
  - `stg_flights` → normalize and add year/quarter
  - `fct_flights` → clamp delays, add delayed_15 KPI
  - `agg_delay_by_airline_quarter` → KPIs by airline and quarter
- **Validate** data with dbt tests (`PASS=18, WARN=2, ERROR=0`)
- **Document** with dbt Docs (HTML + lineage graph)
- **Deliver** via:
  - Exports (`CSV`/`Parquet`)
  - Optional FastAPI API for live queries

---

## ⚙️ Setup

### 1. Requirements
- Docker Desktop installed (with WSL2 backend on Windows)
- Kaggle account + API credentials
- GitHub repo (for version control)

### 2. Clone & prepare
```bash
git clone <your-repo-url>
cd flight-pipeline
cp .env.example .env
