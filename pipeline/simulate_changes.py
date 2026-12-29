"""Move a few products to another category, to demonstrate SCD Type 2.

Olist never changes its products, so this plays the part of a catalogue update.
Run ./run.sh dbt afterwards so the snapshot records the new versions.
"""
import argparse
import sys
from datetime import datetime, time

from pipeline.ingest import connect


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("-n", type=int, default=20, help="number of products to change")
    args = parser.parse_args()
    con = connect()

    has_snapshot = con.execute(
        """SELECT count(*) FROM information_schema.tables
           WHERE table_schema = 'snapshots' AND table_name = 'products_snapshot'"""
    ).fetchone()[0]
    if not has_snapshot:
        sys.exit("Run ./run.sh dbt first, so the original product versions are recorded.")

    last = con.execute("SELECT max(last_loaded_date) FROM raw.load_state").fetchone()[0]
    changed_at = datetime.combine(last, time.min)

    rows = con.execute(
        """
        INSERT INTO raw.products
        WITH latest AS (
            SELECT * FROM raw.products
            QUALIFY row_number() OVER (PARTITION BY product_id ORDER BY updated_at DESC) = 1
        ),
        categories AS (
            SELECT category_name, row_number() OVER (ORDER BY category_name) - 1 AS pos,
                   count(*) OVER () AS total
            FROM (SELECT DISTINCT category_name FROM latest WHERE category_name IS NOT NULL)
        )
        SELECT l.product_id, n.category_name, l.weight_g, l.photos_qty, ?::TIMESTAMP
        FROM latest l
        JOIN categories c ON c.category_name = l.category_name
        JOIN categories n ON n.pos = (c.pos + 1) % c.total
        WHERE l.updated_at < ?::TIMESTAMP
          AND l.product_id IN (SELECT product_id FROM raw.order_items)
        ORDER BY md5(l.product_id || ?::VARCHAR)
        LIMIT ?
        RETURNING product_id
        """,
        [changed_at, changed_at, changed_at, args.n],
    ).fetchall()
    print(f"Changed the category of {len(rows)} products, effective {changed_at.date()}.")


if __name__ == "__main__":
    main()
