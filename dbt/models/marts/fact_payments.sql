-- Grain: one row per payment on an order
select p.order_id, p.payment_sequential, f.customer_key, f.purchase_date_key,
       p.payment_type, p.payment_installments, p.payment_value
from {{ ref('stg_payments') }} p
join {{ ref('fact_orders') }} f using (order_id)
