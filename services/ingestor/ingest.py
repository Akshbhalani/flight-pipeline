import os, io, zipfile, sys, json
from pathlib import Path
import pandas as pd
import psycopg2
from kaggle.api.kaggle_api_extended import KaggleApi

# ---------- Config ----------
PG = dict(
    host=os.getenv("POSTGRES_HOST", "postgres"),
    port=os.getenv("POSTGRES_PORT", "5432"),
    user=os.getenv("POSTGRES_USER"),
    password=os.getenv("POSTGRES_PASSWORD"),
    dbname=os.getenv("POSTGRES_DB"),
)

# Leave blank in .env to avoid filtering out rows
YEARS = [s.strip() for s in os.getenv("FLIGHTS_YEARS", "").split(",") if s.strip()]
YEARS_INT = {int(y) for y in YEARS if y.isdigit()} if YEARS else set()
LIMIT_AP = set(a.strip() for a in os.getenv("FLIGHTS_LIMIT_AIRPORTS", "").split(",") if a.strip())

DATASET = "usdot/flight-delays"
CACHE = Path("/app/cache"); CACHE.mkdir(parents=True, exist_ok=True)
CHUNK = 100_000

def log(msg): print(msg, flush=True)

# ---------- DB ----------
def connect():
    return psycopg2.connect(**PG)

def test_db():
    log(f"DB connect test to {PG['host']}:{PG['port']} db={PG['dbname']} user={PG['user']}")
    with connect() as conn:
        with conn.cursor() as cur:
            cur.execute("select 1")
            cur.fetchone()
    log("DB connection OK")

def load_chunk(df: pd.DataFrame) -> int:
    cols = [
        "flight_date","op_carrier","origin","dest",
        "dep_time","arr_time","dep_delay","arr_delay",
        "canceled","cancel_code","air_time","distance"
    ]

    # Ensure canonical schema + remove duplicate-named columns
    for c in cols:
        if c not in df:
            df[c] = None
    # Drop duplicate columns that share the same name (pandas allows dup names)
    df = df.loc[:, ~df.columns.duplicated(keep="first")]
    df = df[cols]

    # coerce boolean for COPY
    df["canceled"] = df["canceled"].fillna(0).astype(bool)

    rows = len(df)
    if rows == 0:
        return 0

    with connect() as conn:
        with conn.cursor() as cur:
            buf = io.StringIO()
            df.to_csv(buf, index=False, header=False)
            buf.seek(0)
            cur.copy_expert(f"COPY raw_flights({','.join(cols)}) FROM STDIN WITH CSV", buf)
        conn.commit()
    return rows

# ---------- Helpers ----------
def build_flight_date(df: pd.DataFrame):
    if "flight_date" in df.columns:
        df["flight_date"] = pd.to_datetime(df["flight_date"], errors="coerce").dt.date
        return
    for cand in ["fl_date", "date", "flightdate"]:
        if cand in df.columns:
            df["flight_date"] = pd.to_datetime(df[cand], errors="coerce").dt.date
            return
    if {"year","month","day"}.issubset(df.columns):
        y = pd.to_numeric(df["year"], errors="coerce")
        m = pd.to_numeric(df["month"], errors="coerce")
        d = pd.to_numeric(df["day"], errors="coerce")
        df["flight_date"] = pd.to_datetime({"year": y, "month": m, "day": d}, errors="coerce").dt.date

def coalesce_time(df, preferred, fallback):
    # Return the first non-null string among preferred then fallback (both may be strings like "0005")
    if preferred in df.columns and fallback in df.columns:
        out = df[preferred].fillna(df[fallback])
    elif preferred in df.columns:
        out = df[preferred]
    elif fallback in df.columns:
        out = df[fallback]
    else:
        out = None
    return out

def consolidate_times(df: pd.DataFrame):
    # Build single dep_time and arr_time (prefer actual times, fallback to scheduled)
    df["dep_time"] = coalesce_time(df, "departure_time", "scheduled_departure")
    df["arr_time"] = coalesce_time(df, "arrival_time", "scheduled_arrival")
    # Drop the source time columns to avoid duplicates
    for c in ["scheduled_departure","departure_time","scheduled_arrival","arrival_time"]:
        if c in df.columns:
            df.drop(columns=[c], inplace=True)

def standardize_columns(df: pd.DataFrame) -> pd.DataFrame:
    df.columns = [c.lower() for c in df.columns]

    # Map Kaggle columns to our warehouse schema (keep distinct names first)
    rename_map = {
        # carrier
        "airline": "op_carrier",
        "op_carrier": "op_carrier",
        "carrier": "op_carrier",

        # airports
        "origin_airport": "origin",
        "destination_airport": "dest",
        "origin": "origin",
        "dest": "dest",

        # delays
        "departure_delay": "dep_delay",
        "arrival_delay": "arr_delay",
        "dep_delay": "dep_delay",
        "arr_delay": "arr_delay",

        # times (keep these distinct first; we'll consolidate later)
        "departure_time": "departure_time",
        "scheduled_departure": "scheduled_departure",
        "arrival_time": "arrival_time",
        "scheduled_arrival": "scheduled_arrival",
        "dep_time": "dep_time",
        "arr_time": "arr_time",

        # cancellation
        "cancelled": "canceled",
        "cancellation_reason": "cancel_code",
        "cancel_code": "cancel_code",

        # others
        "air_time": "air_time",
        "airtime": "air_time",
        "distance": "distance",
    }
    for src, dst in list(rename_map.items()):
        if src in df.columns and src != dst:
            df.rename(columns={src: dst}, inplace=True)

    # Build flight_date
    build_flight_date(df)

    # Consolidate times to exactly dep_time / arr_time
    consolidate_times(df)

    # Types
    for c in ["dep_delay","arr_delay","air_time","distance"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")

    # Ensure required columns exist
    needed = {"flight_date","op_carrier","origin","dest","dep_time","arr_time","dep_delay","arr_delay","canceled","cancel_code","air_time","distance"}
    for col in needed:
        if col not in df.columns:
            df[col] = None

    return df

def process_csv_filelike(fileobj, name: str) -> int:
    total = 0
    i = 0
    for chunk in pd.read_csv(fileobj, chunksize=CHUNK, dtype=str):
        i += 1
        chunk = standardize_columns(chunk)

        src_rows = len(chunk)

        # Optional filters (currently blank in .env, so inactive)
        if LIMIT_AP:
            chunk = chunk[chunk["origin"].isin(LIMIT_AP) | chunk["dest"].isin(LIMIT_AP)]
        if YEARS_INT and "flight_date" in chunk:
            years = pd.to_datetime(chunk["flight_date"], errors="coerce").dt.year
            chunk = chunk[years.isin(YEARS_INT)]

        # Keep only rows with the key fields
        chunk = chunk.dropna(subset=["flight_date","op_carrier","origin","dest"])

        loaded = load_chunk(chunk)
        total += loaded
        log(f"[{name}] chunk {i}: source_rows={src_rows} loaded={loaded} (running total {total})")
    return total

def process_member(z: zipfile.ZipFile, member: str) -> int:
    if member.lower().endswith(".csv"):
        with z.open(member) as f:
            return process_csv_filelike(f, member)
    elif member.lower().endswith(".zip"):
        data = z.read(member)
        with zipfile.ZipFile(io.BytesIO(data)) as inner:
            subtotal = 0
            for name in inner.namelist():
                if name.lower().endswith(".csv"):
                    with inner.open(name) as f:
                        subtotal += process_csv_filelike(f, f"{member}:{name}")
            return subtotal
    return 0

def main():
    log("=== Step 0: print env ===")
    env_preview = {k: os.getenv(k) for k in ["KAGGLE_USERNAME","POSTGRES_HOST","POSTGRES_DB","POSTGRES_USER","FLIGHTS_YEARS","FLIGHTS_LIMIT_AIRPORTS"]}
    log(json.dumps(env_preview, indent=2))

    test_db()

    log("=== Step 1: Kaggle auth ===")
    api = KaggleApi()
    api.authenticate()
    log("Kaggle auth OK")

    log("=== Step 2: Download dataset archive ===")
    api.dataset_download_files(DATASET, path=str(CACHE), quiet=False)
    files = list(CACHE.glob("*"))
    log(f"Cache dir contents: {[f.name for f in files]}")
    zips = [p for p in files if p.suffix.lower()==".zip"]
    if not zips:
        raise RuntimeError("No .zip found after Kaggle download.")
    archive = zips[0]
    log(f"Using archive: {archive.name}")

    log("=== Step 3: List archive entries ===")
    total_loaded = 0
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        log(f"Total members in archive: {len(names)}")
        for m in names:
            if m.lower().endswith((".csv",".zip")):
                log(f"Processing member: {m}")
                total_loaded += process_member(z, m)

    log(f"=== DONE. Total rows loaded: {total_loaded} ===")
    if total_loaded == 0:
        raise RuntimeError("Ingestion finished but loaded 0 rows. Check mapping & filters.")

if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        log(f"FATAL: {e}")
        sys.exit(2)
