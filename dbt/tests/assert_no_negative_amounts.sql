select order_id from {{ ref('fact_order_items') }} where price < 0 or freight_value < 0
