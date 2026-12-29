#!/usr/bin/env bash
# Single entry point for the pipeline. Airflow calls this too.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

# Settings from .env (simple KEY=value lines)
if [ -f .env ]; then set -a; . ./.env; set +a; fi

# Use the project's own virtualenv when present
if [ -x venv/bin/python ]; then export PATH="$PWD/venv/bin:$PATH"; fi

# dbt runs from dbt/, so make paths absolute
export OLIST_DATA_DIR="$(realpath -m "${OLIST_DATA_DIR:-data/raw}")"
export OLIST_DUCKDB_PATH="$(realpath -m "${OLIST_DUCKDB_PATH:-data/olist.duckdb}")"

dbt_cmd() { dbt "$@" --project-dir dbt --profiles-dir dbt --target dev; }

cmd="${1:-help}"
shift || true
case "$cmd" in
  backfill) python -m pipeline.ingest --until "${1:?usage: ./run.sh backfill YYYY-MM-DD}" ;;
  next)     python -m pipeline.ingest --days "${1:-1}" ;;
  dbt)      dbt_cmd build "$@" ;;
  publish)  python -m pipeline.publish ;;
  daily)    python -m pipeline.ingest --days 1; dbt_cmd build; python -m pipeline.publish ;;
  simulate) python -m pipeline.simulate_changes "$@" ;;
  docs)     dbt_cmd docs generate --static ;;
  status)   python -m pipeline.ingest --status ;;
  *) echo "usage: ./run.sh {backfill DATE | next [N] | dbt | publish | daily | simulate | docs | status}"; exit 1 ;;
esac
