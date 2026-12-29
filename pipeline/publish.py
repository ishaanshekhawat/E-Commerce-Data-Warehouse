"""Copy the finished marts from DuckDB to Postgres, where Metabase reads them.

All tables are replaced inside one transaction, so dashboards never see a
half-loaded warehouse.
"""
import os

import duckdb
import psycopg
from psycopg import sql

from pipeline import config

SCHEMA = "marts"


def pg_type(duck_type: str) -> str:
    if duck_type.startswith("DECIMAL"):
        return duck_type.replace("DECIMAL", "numeric")
    return {
        "VARCHAR": "text",
        "INTEGER": "integer",
        "BIGINT": "bigint",
        "HUGEINT": "numeric",
        "DOUBLE": "double precision",
        "BOOLEAN": "boolean",
        "DATE": "date",
        "TIMESTAMP": "timestamp",
    }[duck_type]


def main() -> None:
    duck = duckdb.connect(str(config.DUCKDB_PATH), read_only=True)
    tables = [
        r[0]
        for r in duck.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = ? ORDER BY table_name",
            [SCHEMA],
        ).fetchall()
    ]
    if not tables:
        raise SystemExit("No marts found. Run ./run.sh dbt first.")

    reader = os.getenv("OLIST_PG_READER", "")
    schema = sql.Identifier(SCHEMA)

    with psycopg.connect(**config.pg_params()) as pg, pg.cursor() as cur:
        cur.execute(sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(schema))
        for table in tables:
            columns = duck.execute(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position",
                [SCHEMA, table],
            ).fetchall()
            target = sql.Identifier(SCHEMA, table)
            definition = sql.SQL(", ").join(
                sql.SQL("{} {}").format(sql.Identifier(name), sql.SQL(pg_type(dtype)))
                for name, dtype in columns
            )
            cur.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(target))
            cur.execute(sql.SQL("CREATE TABLE {} ({})").format(target, definition))

            duck.execute(f'SELECT * FROM {SCHEMA}."{table}"')
            count = 0
            with cur.copy(sql.SQL("COPY {} FROM STDIN").format(target)) as copy:
                while batch := duck.fetchmany(10_000):
                    for row in batch:
                        copy.write_row(row)
                    count += len(batch)
            print(f"published {SCHEMA}.{table}: {count} rows")

        if reader and cur.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", [reader]
        ).fetchone():
            role = sql.Identifier(reader)
            cur.execute(sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(schema, role))
            cur.execute(
                sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(schema, role)
            )


if __name__ == "__main__":
    main()
