-- customer_id is unique per order; customer_unique_id is the real person
select customer_id, customer_unique_id, zip_code_prefix, lower(trim(city)) as city, state
from {{ source('raw', 'customers') }}
qualify row_number() over (partition by customer_id order by _ingested_at desc) = 1
