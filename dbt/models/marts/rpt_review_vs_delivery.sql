select case when f.is_delivered_late then 'late' else 'on time' end as delivery,
       count(*)::integer as reviews,
       round(avg(r.review_score), 2)::decimal(4,2) as avg_review_score
from {{ ref('fact_reviews') }} r
join {{ ref('fact_orders') }} f using (order_id)
where f.delivered_at is not null
group by all
