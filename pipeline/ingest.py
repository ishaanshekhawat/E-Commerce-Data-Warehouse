"""Replay the Olist history into DuckDB, one business date at a time.

The CSVs are a finished snapshot. To behave like a live source system they are
turned into a feed:

* every order becomes a series of status events (created, approved, shipped, ...)
* a small, repeatable share of status updates arrives 1-5 days late
* a row is loaded only when the replay reaches its arrival date

Loading a date range is idempotent: rows for those dates are replaced.
"""
import argparse
import sys
from datetime import date, datetime, timedelta, timezone

import duckdb

from pipeline import config

FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "translation": "product_category_name_translation.csv",
}

DDL = """
CREATE SCHEMA IF NOT EXISTS raw;
CREATE TABLE IF NOT EXISTS raw.load_state (last_loaded_date DATE);
CREATE TABLE IF NOT EXISTS raw.order_events (
    order_id VARCHAR, customer_id VARCHAR, status VARCHAR, event_ts TIMESTAMP,
    estimated_delivery_ts TIMESTAMP, _load_date DATE, _ingested_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS raw.order_items (
    order_id VARCHAR, order_item_id INTEGER, product_id VARCHAR, seller_id VARCHAR,
    price DECIMAL(12,2), freight_value DECIMAL(12,2), _load_date DATE, _ingested_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS raw.payments (
    order_id VARCHAR, payment_sequential INTEGER, payment_type VARCHAR,
    payment_installments INTEGER, payment_value DECIMAL(12,2),
    _load_date DATE, _ingested_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS raw.reviews (
    review_id VARCHAR, order_id VARCHAR, review_score INTEGER,
    review_created_at TIMESTAMP, review_answered_at TIMESTAMP,
    _load_date DATE, _ingested_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS raw.customers (
    customer_id VARCHAR, customer_unique_id VARCHAR, zip_code_prefix VARCHAR,
    city VARCHAR, state VARCHAR, _load_date DATE, _ingested_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS raw.products (
    product_id VARCHAR, category_name VARCHAR, weight_g INTEGER, photos_qty INTEGER,
    updated_at TIMESTAMP);
CREATE TABLE IF NOT EXISTS raw.sellers (
    seller_id VARCHAR, zip_code_prefix VARCHAR, city VARCHAR, state VARCHAR);
CREATE TABLE IF NOT EXISTS raw.category_translation (
    category_name VARCHAR, category_name_english VARCHAR);
"""


def connect() -> duckdb.DuckDBPyConnection:
    config.DUCKDB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(config.DUCKDB_PATH))
    con.execute("SET memory_limit = '2GB'")
    con.execute("SET threads = 2")
    con.execute(DDL)
    return con


def register_sources(con) -> None:
    missing = [f for f in FILES.values() if not (config.DATA_DIR / f).exists()]
    if missing:
        sys.exit(f"Missing files in {config.DATA_DIR}: {', '.join(missing)}")
    for name, filename in FILES.items():
        path = str(config.DATA_DIR / filename).replace("'", "''")
        con.execute(
            f"""CREATE OR REPLACE TEMP VIEW src_{name} AS
                SELECT * FROM read_csv('{path}', header=true, all_varchar=true,
                                       delim=',', quote='"', escape='"')"""
        )


def build_event_feed(con) -> None:
    """One row per status change, with the date on which it reaches us."""
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE o AS
    SELECT order_id, customer_id, order_status,
           order_purchase_timestamp::TIMESTAMP        AS purchased_at,
           order_approved_at::TIMESTAMP               AS approved_at,
           order_delivered_carrier_date::TIMESTAMP    AS shipped_at,
           order_delivered_customer_date::TIMESTAMP   AS delivered_at,
           order_estimated_delivery_date::TIMESTAMP   AS estimated_at
    FROM src_orders;

    CREATE OR REPLACE TEMP TABLE feed AS
    WITH events AS (
        SELECT order_id, 'created' AS status, purchased_at AS event_ts FROM o
        UNION ALL
        SELECT order_id, 'approved', approved_at FROM o WHERE approved_at IS NOT NULL
        UNION ALL
        SELECT order_id, 'shipped', shipped_at FROM o WHERE shipped_at IS NOT NULL
        UNION ALL
        SELECT order_id, 'delivered', delivered_at FROM o WHERE delivered_at IS NOT NULL
        UNION ALL
        -- statuses with no timestamp of their own: one day after the last known step
        SELECT order_id, order_status,
               greatest(purchased_at, approved_at, shipped_at, delivered_at) + INTERVAL 1 DAY
        FROM o WHERE order_status IN ('invoiced', 'processing', 'canceled', 'unavailable')
    ),
    hashed AS (
        SELECT *, ('0x' || substr(md5(order_id || status), 1, 8))::BIGINT AS h
        FROM events
    )
    SELECT e.order_id, o.customer_id, e.status, e.event_ts, o.estimated_at, o.purchased_at,
           e.event_ts::DATE + CASE
               WHEN e.status <> 'created' AND e.h % 100 < {config.LATE_PERCENT}
               THEN (1 + (e.h // 100) % {config.MAX_LATE_DAYS})::INTEGER
               ELSE 0 END AS arrival_date
    FROM hashed e JOIN o USING (order_id);
    """)


def load_reference_once(con) -> None:
    """Products and sellers are master data: load them only into empty tables."""
    if con.execute("SELECT count(*) FROM raw.products").fetchone()[0] == 0:
        con.execute("""
            INSERT INTO raw.products
            SELECT product_id, product_category_name, product_weight_g::INTEGER,
                   product_photos_qty::INTEGER, TIMESTAMP '1900-01-01'
            FROM src_products""")
    if con.execute("SELECT count(*) FROM raw.sellers").fetchone()[0] == 0:
        con.execute("""
            INSERT INTO raw.sellers
            SELECT seller_id, seller_zip_code_prefix, seller_city, seller_state
            FROM src_sellers""")
    con.execute("DELETE FROM raw.category_translation")
    con.execute("""
        INSERT INTO raw.category_translation
        SELECT product_category_name, product_category_name_english FROM src_translation""")


def load_range(con, start: date, end: date) -> dict:
    ingested_at = datetime.now(timezone.utc).replace(tzinfo=None)
    window = [start, end]
    stamped = [ingested_at, start, end]

    con.execute("BEGIN")
    load_reference_once(con)
    for table in ("order_events", "order_items", "payments", "reviews", "customers"):
        con.execute(f"DELETE FROM raw.{table} WHERE _load_date BETWEEN ? AND ?", window)

    con.execute("""
        INSERT INTO raw.order_events
        SELECT order_id, customer_id, status, event_ts, estimated_at, arrival_date, ?
        FROM feed WHERE arrival_date BETWEEN ? AND ?""", stamped)

    con.execute("""
        INSERT INTO raw.order_items
        SELECT i.order_id, i.order_item_id::INTEGER, i.product_id, i.seller_id,
               i.price::DECIMAL(12,2), i.freight_value::DECIMAL(12,2),
               o.purchased_at::DATE, ?
        FROM src_items i JOIN o USING (order_id)
        WHERE o.purchased_at::DATE BETWEEN ? AND ?""", stamped)

    con.execute("""
        INSERT INTO raw.payments
        SELECT p.order_id, p.payment_sequential::INTEGER, p.payment_type,
               p.payment_installments::INTEGER, p.payment_value::DECIMAL(12,2),
               o.purchased_at::DATE, ?
        FROM src_payments p JOIN o USING (order_id)
        WHERE o.purchased_at::DATE BETWEEN ? AND ?""", stamped)

    con.execute("""
        INSERT INTO raw.reviews
        SELECT r.review_id, r.order_id, r.review_score::INTEGER,
               r.review_creation_date::TIMESTAMP, r.review_answer_timestamp::TIMESTAMP,
               greatest(r.review_creation_date::TIMESTAMP, o.purchased_at)::DATE, ?
        FROM src_reviews r JOIN o USING (order_id)
        WHERE greatest(r.review_creation_date::TIMESTAMP, o.purchased_at)::DATE
              BETWEEN ? AND ?""", stamped)

    con.execute("""
        INSERT INTO raw.customers
        SELECT c.customer_id, c.customer_unique_id, c.customer_zip_code_prefix,
               c.customer_city, c.customer_state, o.purchased_at::DATE, ?
        FROM src_customers c JOIN o USING (customer_id)
        WHERE o.purchased_at::DATE BETWEEN ? AND ?""", stamped)

    previous = con.execute("SELECT max(last_loaded_date) FROM raw.load_state").fetchone()[0]
    con.execute("DELETE FROM raw.load_state")
    con.execute("INSERT INTO raw.load_state VALUES (?)", [max(end, previous or end)])
    counts = {
        table: con.execute(
            f"SELECT count(*) FROM raw.{table} WHERE _load_date BETWEEN ? AND ?", window
        ).fetchone()[0]
        for table in ("order_events", "order_items", "payments", "reviews", "customers")
    }
    con.execute("COMMIT")
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--until", type=date.fromisoformat, help="load everything up to this date")
    mode.add_argument("--days", type=int, help="load the next N dates")
    mode.add_argument("--status", action="store_true", help="show how far the replay is")
    args = parser.parse_args()

    con = connect()
    last = con.execute("SELECT max(last_loaded_date) FROM raw.load_state").fetchone()[0]

    if args.status:
        print(f"Last loaded date: {last or 'nothing loaded yet'}")
        return

    register_sources(con)
    build_event_feed(con)
    first, final = con.execute("SELECT min(arrival_date), max(arrival_date) FROM feed").fetchone()

    if args.until:
        start, end = first, min(args.until, final)
        if end < start:
            sys.exit(f"Nothing to load: the data starts on {first}")
    else:
        if args.days < 1:
            sys.exit("--days must be 1 or more")
        if last is None:
            sys.exit("Nothing loaded yet. Run a backfill first: ./run.sh backfill 2018-05-31")
        if last >= final:
            print(f"Replay finished: all data up to {final} is loaded.")
            return
        start = last + timedelta(days=1)
        end = min(last + timedelta(days=args.days), final)

    counts = load_range(con, start, end)
    print(f"Loaded {start} to {end}: " + ", ".join(f"{k}={v}" for k, v in counts.items()))


if __name__ == "__main__":
    main()
