import os, io
import pandas as pd
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.encoders import jsonable_encoder
import psycopg2
from psycopg2.extras import RealDictCursor
from decimal import Decimal

# ---- env vars ----
PG_HOST = os.getenv("POSTGRES_HOST", "postgres")
PG_DB   = os.getenv("POSTGRES_DB", "de_warehouse")
PG_USER = os.getenv("POSTGRES_USER", "de_user")
PG_PASS = os.getenv("POSTGRES_PASSWORD", "de_pass")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))

app = FastAPI(title="Flight Pipeline Delivery API")

def get_conn():
    return psycopg2.connect(
        host=PG_HOST, dbname=PG_DB, user=PG_USER, password=PG_PASS, port=PG_PORT
    )

def table_columns(conn, table):
    sql = """select column_name from information_schema.columns
             where table_name=%s order by ordinal_position"""
    with conn.cursor() as cur:
        cur.execute(sql, (table,))
        return [r[0] for r in cur.fetchall()]

def select_list_with_optional_cancel(cols):
    # base fields always included
    base = [
        "op_carrier", "flight_quarter", "flights_n",
        "dep_delay_avg", "arr_delay_avg", "dep_delay_p95"
    ]
    # possible cancel column names
    cancel_candidates = ["canceled_rate", "cancel_rate", "cancellation_rate", "canceled_share"]
    selected = base[:]
    for c in cancel_candidates:
        if c in cols:
            selected.append(c + " AS canceled_rate")
            break
    return ", ".join(selected)

@app.get("/health")
def health():
    try:
        with get_conn() as conn:
            with conn.cursor() as cur:
                cur.execute("select 1;")
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/delays/quarterly")
def quarterly_delays(
    carrier: str | None = Query(None, description="IATA carrier code, e.g., DL"),
    quarter: str | None = Query(None, description="e.g., 2015Q1"),
    limit: int = Query(100, ge=1, le=10000),
):
    try:
        with get_conn() as conn:
            cols = table_columns(conn, "agg_delay_by_airline_quarter")
            select_list = select_list_with_optional_cancel(cols)

            base_sql = f"SELECT {select_list} FROM agg_delay_by_airline_quarter"
            where, params = [], []
            if carrier:
                where.append("op_carrier = %s"); params.append(carrier.upper())
            if quarter:
                where.append("flight_quarter = %s"); params.append(quarter)
            if where:
                base_sql += " WHERE " + " AND ".join(where)
            base_sql += " ORDER BY flights_n DESC LIMIT %s"
            params.append(limit)

            with conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(base_sql, params)
                rows = cur.fetchall()

        # safely serialize Decimals as floats
        payload = jsonable_encoder(rows, custom_encoder={Decimal: float})
        return JSONResponse(content=payload)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/export/quarterly.csv")
def export_quarterly_csv(carrier: str | None = None, quarter: str | None = None):
    try:
        with get_conn() as conn:
            cols = table_columns(conn, "agg_delay_by_airline_quarter")
            select_list = select_list_with_optional_cancel(cols)

            base_sql = f"SELECT {select_list} FROM agg_delay_by_airline_quarter"
            where, params = [], []
            if carrier:
                where.append("op_carrier = %s"); params.append(carrier.upper())
            if quarter:
                where.append("flight_quarter = %s"); params.append(quarter)
            if where:
                base_sql += " WHERE " + " AND ".join(where)
            base_sql += " ORDER BY flights_n DESC"

            df = pd.read_sql(base_sql, conn, params=params or None)

        buff = io.StringIO()
        df.to_csv(buff, index=False)
        buff.seek(0)
        headers = {
            "Content-Disposition": 'attachment; filename="agg_delay_by_airline_quarter.csv"'
        }
        return StreamingResponse(buff, media_type="text/csv", headers=headers)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
