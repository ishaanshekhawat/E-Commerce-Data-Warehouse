select seller_id, zip_code_prefix, lower(trim(city)) as city, state
from {{ source('raw', 'sellers') }}
