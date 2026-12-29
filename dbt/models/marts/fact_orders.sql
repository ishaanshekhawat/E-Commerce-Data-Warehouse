-- Accumulating snapshot: one row per order, updated as its status moves on.
-- Only orders with newly ingested events are rebuilt, then MERGEd.
{{ config(
    materialized='incremental',
    unique_key='order_id',
    incremental_strategy='merge'
) }}

with events as (
    select * from {{ ref('stg_order_events') }}
),

{% if is_incremental() %}
changed as (
    select distinct order_id from events
    where _ingested_at > (select coalesce(max(_ingested_at), timestamp '1900-01-01') from {{ this }})
),
{% endif %}

orders as (
    select order_id,
        any_value(customer_id) as customer_id,
        arg_max(status, status_rank) as order_status,
        min(event_ts) filter (where status = 'created') as purchased_at,
        min(event_ts) filter (where status = 'approved') as approved_at,
        min(event_ts) filter (where status = 'shipped') as shipped_at,
        min(event_ts) filter (where status = 'delivered') as delivered_at,
        any_value(estimated_delivery_ts) as estimated_delivery_at,
        count(*) filter (where arrived_late)::integer as late_update_count,
        max(_ingested_at) as _ingested_at
    from events
    {% if is_incremental() %}
    where order_id in (select order_id from changed)
    {% endif %}
    group by order_id
    having count(*) filter (where status = 'created') > 0
),

items as (
    select order_id, count(*)::integer as item_count,
           sum(price)::decimal(14,2) as items_value,
           sum(freight_value)::decimal(14,2) as freight_value
    from {{ ref('stg_order_items') }} group by order_id
),

payments as (
    select order_id, sum(payment_value)::decimal(14,2) as payment_value
    from {{ ref('stg_payments') }} group by order_id
)

select o.order_id,
    d.customer_key,
    cast(strftime(o.purchased_at, '%Y%m%d') as integer) as purchase_date_key,
    o.order_status,
    o.purchased_at, o.approved_at, o.shipped_at, o.delivered_at, o.estimated_delivery_at,
    coalesce(i.item_count, 0) as item_count,
    coalesce(i.items_value, 0) as items_value,
    coalesce(i.freight_value, 0) as freight_value,
    coalesce(p.payment_value, 0) as payment_value,
    date_diff('day', o.purchased_at, o.delivered_at)::integer as delivery_days,
    o.delivered_at::date > o.estimated_delivery_at::date as is_delivered_late,
    o.late_update_count,
    o._ingested_at
from orders o
join {{ ref('stg_customers') }} c using (customer_id)
join {{ ref('dim_customers') }} d
  on d.customer_unique_id = c.customer_unique_id
 and o.purchased_at >= d.valid_from
 and o.purchased_at < coalesce(d.valid_to, timestamp '9999-12-31')
left join items i using (order_id)
left join payments p using (order_id)
