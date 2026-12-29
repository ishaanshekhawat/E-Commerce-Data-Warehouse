select d.month_start, p.category,
       count(*)::integer as units,
       sum(i.price)::decimal(16,2) as revenue
from {{ ref('fact_order_items') }} i
join {{ ref('fact_orders') }} f using (order_id)
join {{ ref('dim_products') }} p using (product_key)
join {{ ref('dim_date') }} d on d.date_key = i.purchase_date_key
where f.order_status not in ('canceled', 'unavailable')
group by all
