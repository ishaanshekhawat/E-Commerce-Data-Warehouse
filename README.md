# Olist Sales Data Warehouse

A daily e-commerce warehouse built from the [Olist Brazilian e-commerce dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce),
running on a free 2 OCPU / 12 GB Arm VM.

```mermaid
flowchart LR
    CSV[Olist CSVs] -->|replay one day at a time| RAW[(DuckDB raw)]
    RAW --> STG[dbt staging]
    STG --> SNAP[dbt snapshot]
    STG --> MARTS[Star schema + reports]
    SNAP --> MARTS
    MARTS -->|one transaction| PG[(Postgres)]
    PG --> MB[Metabase]
    AF[Airflow] -.schedules.-> RAW
```

## What it shows

| Skill | How |
|---|---|
| Star schema | 4 fact tables, 4 dimensions |
| Late-arriving updates | ~5% of status updates arrive 1-5 days late and are MERGEd into `fact_orders` |
| Incremental loading | Only orders with new events are rebuilt |
| Idempotency | Reloading a date range replaces its rows |
| SCD Type 2 | `dim_customers` (SQL window functions), `dim_products` (dbt snapshot) |
| Data quality | dbt tests for keys, relationships, fan-out and amounts |
| Orchestration | Airflow DAG: ingest, transform, publish |
| Safe publishing | Postgres tables are swapped in a single transaction |

## Model

| Table | Grain |
|---|---|
| `fact_orders` | order (accumulating snapshot) |
| `fact_order_items` | order item |
| `fact_payments` | payment |
| `fact_reviews` | review of an order |
| `dim_customers` | customer address version |
| `dim_products` | product version |
| `dim_sellers` | seller |
| `dim_date` | day |

## What is simulated

Olist is a finished snapshot, so two things are generated to mimic a live system:

- **Arrival dates:** orders are replayed day by day and some status updates are delayed.
- **Product changes:** `./run.sh simulate` moves a few products to another category.

Statuses without their own timestamp (canceled, invoiced, ...) are dated one day after the order's last known step.

## Run it

See [SETUP.md](SETUP.md). Short version:

```bash
python3 -m venv venv && venv/bin/pip install -r requirements.txt
cp .env.example .env          # set the Postgres password
# put the Olist CSVs in data/raw/
./run.sh backfill 2018-05-31  # history
./run.sh dbt                  # build and test
./run.sh publish              # copy to Postgres
./run.sh daily                # next day, end to end
```

No Kaggle download? `python tests/make_sample_data.py data/raw` creates fake data with the same columns.

## Design choices

- **DuckDB, not Spark:** the data is small and the machine has 12 GB of RAM.
- **Postgres for serving:** Metabase connects natively, and it avoids DuckDB file locks.
- **The geolocation file is not used.**

## Screenshots

### Metabase

<img width="1414" height="762" alt="image" src="https://github.com/user-attachments/assets/34827df6-9d32-4c60-804e-3960988a78ec" />
<img width="1432" height="764" alt="image" src="https://github.com/user-attachments/assets/10023a93-d410-4e83-93c8-44db686f4170" />


### Airflow Graph

<img width="1106" height="590" alt="image" src="https://github.com/user-attachments/assets/ca7f7e94-3900-4d6b-83b6-3e300ae91c71" />


### dbt Lineage Graph

<img width="1374" height="742" alt="image" src="https://github.com/user-attachments/assets/20cac478-9169-41bb-81e6-b743c2ff2a15" />
