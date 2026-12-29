-- the dimension joins must neither drop nor duplicate items
with expected as (
    select count(*) as n from {{ ref('stg_order_items') }} i
    where i.order_id in (select order_id from {{ ref('fact_orders') }})
),
actual as (select count(*) as n from {{ ref('fact_order_items') }})
select * from expected, actual where expected.n <> actual.n
