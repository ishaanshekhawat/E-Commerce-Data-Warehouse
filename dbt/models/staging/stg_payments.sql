select order_id, payment_sequential, payment_type, payment_installments, payment_value
from {{ source('raw', 'payments') }}
qualify row_number() over (partition by order_id, payment_sequential order by _ingested_at desc) = 1
