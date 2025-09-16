import os
import pandas as pd
import psycopg2
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse, FileResponse

PG = dict(
    host=os.getenv("POSTGRES_HOST","postgres"),
    port=os.getenv("POSTGRES_PORT","5432"),
    user=os.getenv("POSTGRES_USER"),
    password=os.getenv("POSTGRES_PASSWORD"),
    dbname=os.getenv("POSTGRES_DB")
)

app = FastAPI(title="Flight Delay Delivery API")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/agg/airline/quarter")
def agg(carrier: str, start: str = None, end: str = None):
    q = """
      select op_carrier, airline_name, flight_quarter,
             dep_delay_avg, arr_delay_avg, dep_delay_p95,
             flights_n, canceled_n
      from agg_delay_by_airline_quarter
      where op_carrier = %s
    """
    params = [carrier]
    if start:
        q += " and flight_quarter >= %s"; params.append(start)
    if end:
        q += " and flight_quarter <= %s"; params.append(end)
    q += " order by flight_quarter"
    try:
        with psycopg2.connect(**PG) as conn:
            df = pd.read_sql(q, conn, params=params)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return JSONResponse(df.to_dict(orient="records"))

@app.get("/export/agg/airline/quarter")
def export(format: str = "parquet"):
    fmt = format.lower()
    if fmt not in {"parquet","csv"}:
        raise HTTPException(status_code=400, detail="format must be 'parquet' or 'csv'")
    path = f"/app/outputs/agg_delay_by_airline_quarter.{ 'parquet' if fmt=='parquet' else 'csv'}"
    try:
        with psycopg2.connect(**PG) as conn:
            df = pd.read_sql("select * from agg_delay_by_airline_quarter", conn)
        if fmt == "csv":
            df.to_csv(path, index=False)
        else:
            df.to_parquet(path, index=False)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    return FileResponse(path, filename=os.path.basename(path))
