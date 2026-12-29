-- SCD Type 1: keep only the latest values
select md5(seller_id) as seller_key, seller_id, zip_code_prefix, city, state
from {{ ref('stg_sellers') }}
