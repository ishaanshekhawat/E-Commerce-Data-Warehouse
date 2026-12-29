{{ config(severity='warn') }}
select order_id from {{ ref('fact_orders') }} where delivered_at < purchased_at
