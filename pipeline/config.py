import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("OLIST_DATA_DIR", ROOT / "data" / "raw"))
DUCKDB_PATH = Path(os.getenv("OLIST_DUCKDB_PATH", ROOT / "data" / "olist.duckdb"))

# Share of status updates that arrive late, and by how many days at most
LATE_PERCENT = 5
MAX_LATE_DAYS = 5


def pg_params() -> dict:
    return {
        "host": os.getenv("OLIST_PG_HOST", "localhost"),
        "port": int(os.getenv("OLIST_PG_PORT", "5432")),
        "dbname": os.getenv("OLIST_PG_DB", "olist"),
        "user": os.getenv("OLIST_PG_USER", "olist"),
        "password": os.getenv("OLIST_PG_PASSWORD", ""),
    }
