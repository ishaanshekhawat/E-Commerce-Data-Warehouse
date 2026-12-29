select d.month_start, c.state,
       count(*)::integer as delivered_orders,
       sum(f.is_delivered_late::integer)::integer as late_orders,
       round(avg(f.delivery_days), 1)::decimal(6,1) as avg_delivery_days
from {{ ref('fact_orders') }} f
join {{ ref('dim_customers') }} c using (customer_key)
join {{ ref('dim_date') }} d on d.date_key = f.purchase_date_key
where f.delivered_at is not null
group by all
