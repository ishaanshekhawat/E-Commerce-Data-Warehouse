"""Daily run: load the next day of orders, rebuild the warehouse, publish it."""
import os
from datetime import datetime, timedelta
from pathlib import Path

from airflow import DAG
from airflow.operators.bash import BashOperator

# resolve() follows the symlink placed in Airflow's dags folder
PROJECT = Path(os.getenv("OLIST_HOME", Path(__file__).resolve().parents[2]))
RUN = f"bash {PROJECT}/run.sh"

with DAG(
    dag_id="olist_warehouse",
    description="Olist sales warehouse: DuckDB + dbt, published to Postgres",
    start_date=datetime(2026, 1, 1),
    schedule="@daily",
    catchup=False,
    max_active_runs=1,  # DuckDB allows one writer at a time
    default_args={"retries": 1, "retry_delay": timedelta(minutes=2)},
    tags=["olist"],
) as dag:
    ingest = BashOperator(task_id="ingest_next_day", bash_command=f"{RUN} next 1 ")
    transform = BashOperator(task_id="dbt_build", bash_command=f"{RUN} dbt ")
    publish = BashOperator(task_id="publish_to_postgres", bash_command=f"{RUN} publish ")

    ingest >> transform >> publish
