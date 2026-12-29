-- Grain: one row per review of an order
select r.review_id, r.order_id, f.customer_key,
       cast(strftime(r.review_created_at, '%Y%m%d') as integer) as review_date_key,
       r.review_score, r.review_created_at, r.review_answered_at
from {{ ref('stg_reviews') }} r
join {{ ref('fact_orders') }} f using (order_id)
