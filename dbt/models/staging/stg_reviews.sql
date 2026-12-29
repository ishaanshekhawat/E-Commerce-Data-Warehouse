select review_id, order_id, review_score, review_created_at, review_answered_at
from {{ source('raw', 'reviews') }}
qualify row_number() over (partition by review_id, order_id order by _ingested_at desc) = 1
