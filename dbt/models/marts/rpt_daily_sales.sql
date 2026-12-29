select d.date_day,
       count(*)::integer as orders,
       sum(f.item_count)::integer as items,
       sum(f.items_value)::decimal(16,2) as revenue,
       sum(f.freight_value)::decimal(16,2) as freight,
       (sum(f.items_value) / count(*))::decimal(12,2) as avg_order_value
from {{ ref('fact_orders') }} f
join {{ ref('dim_date') }} d on d.date_key = f.purchase_date_key
where f.order_status not in ('canceled', 'unavailable')
group by d.date_day
