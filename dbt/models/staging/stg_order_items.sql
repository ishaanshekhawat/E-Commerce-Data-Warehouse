select order_id, order_item_id, product_id, seller_id, price, freight_value
from {{ source('raw', 'order_items') }}
qualify row_number() over (partition by order_id, order_item_id order by _ingested_at desc) = 1
