-- latest version of each product; history is kept by the snapshot
with latest as (
    select *
    from {{ source('raw', 'products') }}
    qualify row_number() over (partition by product_id order by updated_at desc) = 1
)
select p.product_id,
       coalesce(t.category_name_english, p.category_name, 'unknown') as category,
       p.weight_g, p.photos_qty, p.updated_at
from latest p
left join {{ source('raw', 'category_translation') }} t using (category_name)
