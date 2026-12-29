-- SCD Type 2 built in SQL: a new version each time a person's address changes.
-- Dates are business dates, so history is correct even after a bulk backfill.
with orders as (
    select order_id, customer_id, event_ts as purchased_at
    from {{ ref('stg_order_events') }}
    where status = 'created'
),
history as (
    select c.customer_unique_id, c.zip_code_prefix, c.city, c.state, o.purchased_at
    from {{ ref('stg_customers') }} c
    join orders o using (customer_id)
    qualify row_number() over (
        partition by c.customer_unique_id, o.purchased_at order by c.customer_id) = 1
),
flagged as (
    select *,
        case when (zip_code_prefix, city, state) is distinct from (
                 lag(zip_code_prefix) over w, lag(city) over w, lag(state) over w)
             then 1 else 0 end as is_change
    from history
    window w as (partition by customer_unique_id order by purchased_at)
),
versions as (
    select *,
        row_number() over (partition by customer_unique_id order by purchased_at) as version
    from flagged
    where is_change = 1
),
ranged as (
    select customer_unique_id, zip_code_prefix, city, state, version,
        case when version = 1 then timestamp '1900-01-01' else purchased_at end as valid_from
    from versions
)
select md5(customer_unique_id || '|' || valid_from::varchar) as customer_key,
       customer_unique_id, zip_code_prefix, city, state, valid_from,
       lead(valid_from) over w as valid_to,
       lead(valid_from) over w is null as is_current
from ranged
window w as (partition by customer_unique_id order by valid_from)
