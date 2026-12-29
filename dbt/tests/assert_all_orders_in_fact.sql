with expected as (
    select count(distinct order_id) as n from {{ ref('stg_order_events') }} where status = 'created'
),
actual as (select count(*) as n from {{ ref('fact_orders') }})
select * from expected, actual where expected.n <> actual.n
