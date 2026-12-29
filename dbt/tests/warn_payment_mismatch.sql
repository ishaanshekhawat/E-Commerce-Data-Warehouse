-- source data quality check: payments should match items + freight
{{ config(severity='warn') }}
select order_id from {{ ref('fact_orders') }}
where item_count > 0 and abs(payment_value - items_value - freight_value) > 1
