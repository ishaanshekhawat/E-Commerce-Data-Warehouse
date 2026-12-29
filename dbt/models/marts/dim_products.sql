-- SCD Type 2 from the dbt snapshot
with versions as (
    select product_id, category, weight_g, photos_qty,
        case when row_number() over (partition by product_id order by dbt_valid_from) = 1
             then timestamp '1900-01-01' else dbt_valid_from end as valid_from
    from {{ ref('products_snapshot') }}
)
select md5(product_id || '|' || valid_from::varchar) as product_key,
       product_id, category, weight_g, photos_qty, valid_from,
       lead(valid_from) over w as valid_to,
       lead(valid_from) over w is null as is_current
from versions
window w as (partition by product_id order by valid_from)
