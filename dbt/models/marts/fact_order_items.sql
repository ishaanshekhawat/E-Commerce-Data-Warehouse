-- Grain: one row per item in an order
with orders as (
    select order_id, event_ts as purchased_at
    from {{ ref('stg_order_events') }}
    where status = 'created'
)
select i.order_id, i.order_item_id,
    p.product_key,
    s.seller_key,
    f.customer_key,
    cast(strftime(o.purchased_at, '%Y%m%d') as integer) as purchase_date_key,
    i.price, i.freight_value
from {{ ref('stg_order_items') }} i
join orders o using (order_id)
join {{ ref('fact_orders') }} f using (order_id)
join {{ ref('dim_products') }} p
  on p.product_id = i.product_id
 and o.purchased_at >= p.valid_from
 and o.purchased_at < coalesce(p.valid_to, timestamp '9999-12-31')
join {{ ref('dim_sellers') }} s on s.seller_id = i.seller_id
