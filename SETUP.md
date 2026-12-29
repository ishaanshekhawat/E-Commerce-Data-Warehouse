# Setup guide (Ubuntu VM with Postgres, Airflow 2 and Metabase already installed)

Run everything as `ubuntu`. Nothing here creates a new Oracle resource.

## 1. Copy the project to the VM

From your laptop:

    scp olist-warehouse.zip ubuntu@<VM_IP>:~/

On the VM (keeps any venv and data already in the folder):

    cd ~/github_repo
    python3 -m zipfile -e ~/olist-warehouse.zip .
    cd olist-warehouse
    chmod +x run.sh

## 2. Python environment

    python3 -m venv venv
    venv/bin/pip install --upgrade pip
    venv/bin/pip install -r requirements.txt
    venv/bin/dbt --version

## 3. Data

Download the zip from Kaggle, copy it to the VM, then:

    python3 -m zipfile -e ~/archive.zip data/raw/
    ls data/raw/        # 9 CSV files

## 4. Postgres

Pick two passwords (letters and numbers only) and replace them below.

    sudo -u postgres psql -c "CREATE ROLE olist LOGIN PASSWORD 'LOAD_PASSWORD';"
    sudo -u postgres psql -c "CREATE ROLE olist_reader LOGIN PASSWORD 'READ_PASSWORD';"
    sudo -u postgres createdb -O olist olist
    # if createdb says the database already exists:
    sudo -u postgres psql -c "ALTER DATABASE olist OWNER TO olist;"

    cp .env.example .env
    nano .env           # set OLIST_PG_PASSWORD to LOAD_PASSWORD
    chmod 600 .env

## 5. First load

    ./run.sh backfill 2018-05-31    # history up to May 2018
    ./run.sh dbt                    # build the star schema and run tests
    ./run.sh publish                # copy to Postgres

`dbt` should end with `ERROR=0`. A warning is fine: the real data may have some
payments that do not match order totals.

## 6. See history and late updates work

    ./run.sh simulate       # change the category of 20 products
    ./run.sh next 10        # load the next 10 days
    ./run.sh dbt
    ./run.sh publish

Check the results:

    PGPASSWORD=READ_PASSWORD psql -h localhost -U olist_reader -d olist

    -- products with two versions
    select product_id, category, valid_from, valid_to, is_current
    from marts.dim_products
    where product_id in (select product_id from marts.dim_products where not is_current)
    order by product_id, valid_from limit 10;

    -- orders that received late updates
    select order_status, count(*) as orders, sum(late_update_count) as late_updates
    from marts.fact_orders where late_update_count > 0 group by 1;

Type `\q` to leave.

## 7. Airflow

Find the dags folder:

    AF=~/github_repo/Stock-Market-Intelligence-Pipeline
    grep -E '^dags_folder' $AF/airflow_home/airflow.cfg
    systemctl cat airflow-scheduler | grep '^User='    # should be ubuntu

Link the DAG into it (use the folder printed above):

    ln -s ~/github_repo/olist-warehouse/airflow/dags/olist_warehouse_dag.py <DAGS_FOLDER>/

Wait up to 5 minutes. In the Airflow UI (port 8080) find `olist_warehouse`,
switch it on (one run starts by itself). All three tasks should
turn green. Each run loads one more day; the play button starts an extra run.

## 8. Metabase

1. Admin settings > Databases > Add database > PostgreSQL.
2. Display name `Olist`, host `localhost`, port `5432`, database `olist`,
   user `olist_reader`, password READ_PASSWORD.
3. New > SQL query > Olist. Paste one query from `metabase/dashboard_queries.sql`,
   choose the chart type named above it, and save.
4. New > Dashboard. Add the saved questions.

## 9. Push to GitHub

Create an empty repository on github.com named `olist-warehouse`, then:

    cd ~/github_repo/olist-warehouse
    git init -b main
    git add .
    git status          # .env, venv and data files must NOT be listed
    git commit -m "Olist sales data warehouse"
    git remote add origin https://github.com/<you>/olist-warehouse.git
    git push -u origin main

GitHub asks for a personal access token as the password.

## 10. Finish the README

Add screenshots of the Metabase dashboard, the Airflow graph and the dbt lineage
graph (`./run.sh docs` creates `dbt/target/static_index.html`; copy it to your
laptop and open it).

## Troubleshooting

| Problem | Fix |
|---|---|
| `Missing files in data/raw` | The CSVs must be directly in `data/raw/`, not in a subfolder |
| `password authentication failed` | The password in `.env` differs from step 4 |
| `Could not set lock on file` | Another run is using DuckDB; wait for it to finish |
| DAG not listed | `venv/bin/airflow dags list-import-errors` in the stock project, with `AIRFLOW_HOME` set |
| Start over | `rm data/olist.duckdb`, then repeat step 5 |

## Settings and limits

- Free tier: everything stays on the existing VM. Check space with `df -h /`.
- Airflow `parallelism` is 4, shared with your other DAGs.
