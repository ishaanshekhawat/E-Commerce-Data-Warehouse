with per_customer as (
    select c.customer_unique_id, count(*) as orders, sum(f.items_value) as revenue
    from {{ ref('fact_orders') }} f
    join {{ ref('dim_customers') }} c using (customer_key)
    where f.order_status not in ('canceled', 'unavailable')
    group by c.customer_unique_id
)
select case when orders >= 3 then '3+ orders'
            when orders = 2 then '2 orders'
            else '1 order' end as segment,
       count(*)::integer as customers,
       sum(revenue)::decimal(16,2) as revenue
from per_customer
group by all
